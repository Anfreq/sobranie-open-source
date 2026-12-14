#!/usr/bin/env python3
"""Проверка прав доступа через HTTP API ТЕСТОВОГО Supabase (sobranie-test). Только stdlib.

Запуск на ноутбуке (ключи и строка владельца из переменных окружения, в файлы и вывод не попадают):
  export SOBRANIE_TEST_SUPABASE_URL=https://abcdefghijklmnopqrst.supabase.co
  export SOBRANIE_TEST_SUPABASE_ANON_KEY=...     # anon тестового проекта
  export SOBRANIE_TEST_SERVICE_KEY=...           # service_role тестового проекта (только для Auth API)
  export SOBRANIE_TEST_DB_URL=...                # строка владельца sobranie-test (psql), только для фикстур и очистки
  python3 test/rls_http_test.py
Офлайн-проверка самого скрипта (без сети и без базы):  python3 test/rls_http_test.py --selftest

Правила:
- Данные для проверок создаёт сам пользователь обычными запросами приложения (его токен, ключ anon).
- service_role используется ТОЛЬКО для создания и удаления тестовых аккаунтов через Auth API.
  В таблицы service_role не обращается: у него нет прав на таблицы, выдавать их тест не должен.
- Временные роли администратора, модератора и PRO выдаёт владелец через psql (SOBRANIE_TEST_DB_URL),
  и только пользователям, созданным этим прогоном. Существующие пользователи не трогаются.
- Очистка удаляет только строки тестовых пользователей этого прогона. Каскадное удаление проверяется
  фактическими остатками после удаления; состав auth.users сверяется до и после прогона.
- Ошибка сети, HTTP 429 и 5xx никогда не засчитываются как пройденная проверка (статус ERR).
- Пропущенная проверка (SKIP) означает, что этап НЕ завершён.
"""
import base64, json, os, re, secrets, socket, subprocess, sys, urllib.error, urllib.parse, urllib.request

TEST_REF = 'abcdefghijklmnopqrst'     # sobranie-test
WORK_REF = 'zyxwvutsrqponmlkjihg'     # рабочая база: запрещена
RESULTS = []
CREATED = {'users': [], 'rows': []}   # users: [{'id'}]; rows: [(table, filter)] — удаляются сервисным ключом

class SetupError(Exception):
    pass

SECRET_MARKS = []   # значения ключей: в любых сообщениях об ошибках заменяются на <ключ>

def redact(text):
    s = str(text)
    for v in SECRET_MARKS:
        if v:
            s = s.replace(v, '<ключ>')
    return re.sub(r'eyJ[\w-]+\.[\w-]+\.[\w-]+', '<токен>', s)

def error_text(body):
    """Код и сообщение ошибки из ответа PostgREST или Auth API. Поле details не выводится:
    в нём может быть содержимое строки. Ключи и JWT заменяются."""
    if not isinstance(body, dict):
        return 'без описания ошибки'
    code = body.get('code') or body.get('error_code') or body.get('error') or '—'
    msg = body.get('message') or body.get('msg') or body.get('error_description') or ''
    text = f'код ошибки {code}: {redact(msg)[:160]}'.rstrip(': ')
    hint = body.get('hint') or ''
    if hint:
        text += f' (подсказка: {redact(hint)[:120]})'
    return text

def make_headers(key, token=None, prefer=None):
    """Сервисный вызов: apikey и Authorization = service_role. Вызов пользователя: apikey = anon, Authorization = его токен."""
    h = {'apikey': key, 'Authorization': 'Bearer ' + (token or key), 'Content-Type': 'application/json'}
    if prefer:
        h['Prefer'] = prefer
    return h

def jwt_claims(key):
    try:
        part = key.split('.')[1]
        part += '=' * (-len(part) % 4)
        return json.loads(base64.urlsafe_b64decode(part))
    except Exception:
        return {}

def guard(url, anon, service):
    host = url.split('://', 1)[-1].split('/', 1)[0].lower()
    if host != TEST_REF + '.supabase.co':
        return 'адрес не совпадает с sobranie-test'
    if WORK_REF in url.lower():
        return 'рабочая база в адресе запрещена'
    a, s = jwt_claims(anon), jwt_claims(service or '')
    if a.get('ref') != TEST_REF or a.get('role') != 'anon':
        return 'ключ anon не принадлежит sobranie-test'
    if not service or s.get('ref') != TEST_REF or s.get('role') != 'service_role':
        return 'ключ service_role не принадлежит sobranie-test'
    return None

def record(status, name, detail=''):
    RESULTS.append((status, name, detail))
    mark = {'PASS': '✓', 'FAIL': '✗', 'ERR': '!', 'SKIP': '–'}[status]
    print(f"{mark} {status}: {name}" + (f"  ({detail})" if detail else ''))

def klass(code):
    """error: сеть, 429, 5xx — проверка не засчитывается; missing: таблицы нет; denied: отказ; ok: 2xx."""
    if code is None or code == 429 or code >= 500:
        return 'error'
    if code == 404:
        return 'missing'
    if code in (401, 403):
        return 'denied'
    if 400 <= code < 500:
        # 400/409/422 и прочие: запрос не по той причине, которую проверяем (опечатка, не тот параметр) — не отказ доступа
        return 'error'
    return 'ok'

def ids_of(body):
    return [r['id'] for r in body if isinstance(r, dict) and 'id' in r] if isinstance(body, list) else []

def extract_user_id(body):
    """Supabase Auth: регистрация без автоподтверждения возвращает сам объект пользователя (id на верхнем уровне);
    с автоподтверждением — сессию с полем user. Поддерживаем оба формата."""
    if isinstance(body, dict):
        if isinstance(body.get('user'), dict) and body['user'].get('id'):
            return body['user']['id']
        if body.get('id'):
            return body['id']
    return None

class Api:
    def __init__(self, base, anon, service):
        self.base, self.anon, self.service = base, anon, service

    def call(self, method, path, key, token=None, body=None, prefer=None):
        headers = make_headers(key, token, prefer)
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=25) as r:
                raw, code = r.read(), r.status
        except urllib.error.HTTPError as e:
            raw, code = e.read(), e.code
        except (urllib.error.URLError, socket.timeout, OSError):
            return None, None
        try:
            out = json.loads(raw) if raw else None
        except ValueError:
            out = raw.decode('utf-8', 'replace')
        return code, out

# --- проверки; тела ответов не печатаются
def read_must_be_empty(name, code, body):
    k = klass(code)
    if k == 'error':
        return record('ERR', name, f'код {code}: проверка не засчитана')
    if k == 'missing':
        return record('SKIP', name, 'таблица не найдена (миграция не применена)')
    if k == 'denied':
        return record('PASS', name, f'отказ {code}')
    if isinstance(body, list) and not body:
        return record('PASS', name, 'строк не видно')
    if isinstance(body, list):
        return record('FAIL', name, f'видно строк: {len(body)}')
    return record('ERR', name, f'неожиданный ответ, код {code}')

def control_visible(name, api, tok, path):
    """Контроль фильтра: владелец строки обязан видеть её тем же запросом. Иначе пустой ответ
    в негативной проверке ничего не доказывает (неверный фильтр, опечатка в колонке)."""
    code, body = api.call('GET', path, api.anon, tok)
    if klass(code) != 'ok' or not isinstance(body, list) or not body:
        record('ERR', f'контроль фильтра: {name}', f'владелец не видит свою строку (код {code}): проверка не засчитана')
        return False
    return True

def write_must_fail(name, code, body, table, flt):
    k = klass(code)
    if k == 'error':
        return record('ERR', name, f'код {code}: проверка не засчитана')
    if k == 'missing':
        return record('SKIP', name, 'таблица не найдена (миграция не применена)')
    if k == 'denied':
        return record('PASS', name, f'отказ {code}')
    if isinstance(body, list) and body:
        CREATED['rows'].append((table, flt))
        for i in ids_of(body):
            CREATED['rows'].append((table, f'id=eq.{i}'))
        return record('FAIL', name, f'запись принята ({len(body)} шт.), сохранена для очистки')
    if isinstance(body, list):
        return record('PASS', name, 'строк не записано')
    if klass(code) == 'ok' and body is None:
        # return=minimal: запись принята, строк в ответе нет — это провал проверки, строку убираем по фильтру
        CREATED['rows'].append((table, flt))
        return record('FAIL', name, 'запись принята (ответ без строк), сохранена для очистки')
    return record('ERR', name, f'неожиданный ответ, код {code}')

def state_check(name, api, tok, path, table, must_be_empty=True, expected_rows=None):
    """Проверка состояния от имени владельца данных (не сервисным ключом)."""
    code, body = api.call('GET', path, api.anon, tok)
    k = klass(code)
    if k != 'ok':
        return record('ERR', name, f'состояние не прочитано, код {code}')
    if not isinstance(body, list):
        return record('ERR', name, 'неожиданный ответ')
    if must_be_empty:
        if not body:
            return record('PASS', name, 'записи нет')
        for i in ids_of(body):
            CREATED['rows'].append((table, f'id=eq.{i}'))
        return record('FAIL', name, f'запись найдена: {len(body)} шт., сохранена для очистки')
    if len(body) == expected_rows:
        return record('PASS', name, f'строк: {len(body)}')
    return record('FAIL', name, f'строк: {len(body)}, ожидалось {expected_rows}')

def rpc_expect(name, api, tok, fn, body_args, want):
    code, val = api.call('POST', f'/rest/v1/rpc/{fn}', api.anon, tok, body_args)
    k = klass(code)
    if k == 'error':
        return record('ERR', name, f'код {code}: проверка не засчитана')
    if k == 'missing':
        return record('SKIP', name, f'функция {fn} не найдена (миграция не применена)')
    if k == 'denied':
        return record('FAIL', name, f'функция отказала, код {code}')
    if val == want:
        return record('PASS', name)
    return record('FAIL', name, f'ответ {val}, ожидалось {want}')


# --- общие константы владельца
FP = {}                 # снимок состава пользователей и признак наличия pro_entitlements
UUID_RE = re.compile(r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$')
DB_HOST_RE = re.compile(r'^(db\.' + TEST_REF + r'\.supabase\.co|[a-z0-9-]+\.pooler\.supabase\.com)$')

# --- владелец тестовой базы (psql, строка SOBRANIE_TEST_DB_URL): ТОЛЬКО фикстуры временных ролей,
# снимок и сверка каскадного удаления, очистка своих строк. Сервисный ключ к таблицам не обращается.
OWNER_URL = ''
OWNER_RUN = None     # функция(sql) -> stdout; в main — psql, в самотесте — заглушка

def owner_guard(url):
    """Строка владельца — только sobranie-test. Рабочая база, чужой хост и чужой пользователь отклоняются до подключения."""
    if not url:
        return 'не задана SOBRANIE_TEST_DB_URL (нужна для фикстур временных ролей и проверки очистки)'
    if WORK_REF in url.lower():
        return 'строка подключения указывает на рабочую базу'
    try:
        parts = urllib.parse.urlsplit(url)
        host = (parts.hostname or '').lower()
        user = urllib.parse.unquote(parts.username or '')
    except ValueError:
        return 'строка подключения не разобрана'
    if not DB_HOST_RE.match(host):
        return 'хост строки подключения не относится к sobranie-test'
    if host.startswith('db.') and user != 'postgres':
        return 'пользователь строки подключения не соответствует sobranie-test'
    if host.endswith('.pooler.supabase.com') and user != 'postgres.' + TEST_REF:
        return 'пользователь строки подключения не соответствует sobranie-test'
    return None

def db_password(url):
    try:
        return urllib.parse.unquote(urllib.parse.urlsplit(url).password or '')
    except ValueError:
        return ''

def psql_run(sql):
    parts = urllib.parse.urlsplit(OWNER_URL)
    env = {k: v for k, v in os.environ.items() if not k.startswith('PG')}
    env.update({'PGHOST': parts.hostname or '', 'PGPORT': str(parts.port or 5432),
                'PGUSER': urllib.parse.unquote(parts.username or ''), 'PGPASSWORD': db_password(OWNER_URL),
                'PGDATABASE': (parts.path or '/postgres').lstrip('/') or 'postgres', 'PGSSLMODE': 'require'})
    try:
        r = subprocess.run(['psql', '-X', '-q', '-At', '-v', 'ON_ERROR_STOP=1', '-f', '-'],
                           input='begin;\n' + sql + '\ncommit;\n', capture_output=True, text=True,
                           env=env, timeout=120)
    except FileNotFoundError:
        raise SetupError('psql не найден на этом компьютере')
    except subprocess.TimeoutExpired:
        raise SetupError('владелец: время ожидания psql истекло')
    if r.returncode != 0:
        raise SetupError('владелец: SQL не выполнен: ' + redact((r.stderr or '')[:200]))
    return r.stdout

def owner(sql):
    if OWNER_RUN is None:
        raise SetupError('владелец не подключён')
    return OWNER_RUN(sql)

def owner_json(sql):
    out = owner(sql).strip()
    try:
        return json.loads(out)
    except ValueError:
        raise SetupError('владелец: ответ не разобран')

def uuid_one(i):
    if not UUID_RE.match(str(i)):
        raise SetupError('uid не в формате UUID')
    return f"'{i}'::uuid"

def uuid_list(ids):
    if not ids:
        return "'{}'::uuid[]"
    return 'array[' + ','.join(uuid_one(i) for i in ids) + ']::uuid[]'

def int_list(vals):
    for v in vals:
        if not isinstance(v, int) or isinstance(v, bool):
            raise SetupError('id не целое число')
    if not vals:
        return "'{}'::bigint[]"
    return 'array[' + ','.join(str(v) for v in vals) + ']::bigint[]'

def owner_fingerprint():
    """Состав auth.users: число и хэш идентификаторов. Сравнивается до создания и после очистки."""
    return owner_json("select json_build_object('n', count(*), "
                      "'h', md5(coalesce(string_agg(id::text, ',' order by id), ''))) from auth.users;")

def pro_table_exists():
    return bool(owner_json("select json_build_object('ok', to_regclass('public.pro_entitlements') is not null);")['ok'])

def owner_role(kind, user):
    """Временная тестовая роль — только для пользователя, созданного этим прогоном. Существующих пользователей не трогает."""
    if user['id'] not in [u['id'] for u in CREATED['users']]:
        raise SetupError('фикстура роли: пользователь не создан этим прогоном')
    uid = uuid_one(user['id'])
    if kind == 'admin':
        sql = f"insert into public.app_admins(uid) values ({uid});"
    elif kind == 'moderator':
        sql = f"insert into public.app_moderators(uid, perms) values ({uid}, array['reports']::text[]);"
    elif kind == 'pro':
        sql = f"insert into public.pro_entitlements(uid, source, active) values ({uid}, 'purchase', true);"
    elif kind == 'profile':
        sql = (f"insert into public.profiles(uid, name) values ({uid}, 'RLS B') "
               "on conflict (uid) do update set name = excluded.name;")
    else:
        raise SetupError('неизвестный тип фикстуры')
    owner(sql)

def cascade_snapshot(ids):
    """Что связано с собраниями тестовых пользователей до удаления (только идентификаторы)."""
    u = uuid_list(ids)
    return owner_json(
        "select json_build_object("
        f"'meets', (select coalesce(json_agg(id), '[]'::json) from public.meets where uid = any({u})), "
        f"'chats', (select coalesce(json_agg(c.id), '[]'::json) from public.chats c "
        f"join public.meets m on m.id = c.meet_id where m.uid = any({u})), "
        f"'mpp', (select coalesce(json_agg(p.meet_id), '[]'::json) from public.meet_place_private p "
        f"join public.meets m on m.id = p.meet_id where m.uid = any({u})))")

ZERO_KEYS = ['meets', 'chats', 'meet_place_private', 'chat_members', 'messages', 'prayers',
             'profiles', 'meet_reqs', 'app_admins', 'app_moderators']

def cascade_leftovers(snap, ids, has_pro):
    """Сколько строк осталось после удаления пользователей: по фактическим связям базы, без предположений."""
    u = uuid_list(ids); m = int_list(snap['meets']); c = int_list(snap['chats']); p = int_list(snap['mpp'])
    pro = f", 'pro_entitlements', (select count(*) from public.pro_entitlements where uid = any({u}))" if has_pro else ''
    return owner_json(
        "select json_build_object("
        f"'meets', (select count(*) from public.meets where id = any({m}) or uid = any({u})), "
        f"'chats', (select count(*) from public.chats where id = any({c})), "
        f"'meet_place_private', (select count(*) from public.meet_place_private where meet_id = any({p})), "
        f"'chat_members', (select count(*) from public.chat_members where uid = any({u})), "
        f"'messages', (select count(*) from public.messages where uid = any({u})), "
        f"'prayers', (select count(*) from public.prayers where uid = any({u})), "
        f"'profiles', (select count(*) from public.profiles where uid = any({u})), "
        f"'meet_reqs', (select count(*) from public.meet_reqs where uid = any({u})), "
        f"'app_admins', (select count(*) from public.app_admins where uid = any({u})), "
        f"'app_moderators', (select count(*) from public.app_moderators where uid = any({u}))"
        + pro + ");")

def cascade_sweep(snap, ids, has_pro):
    """Удаляет только строки, принадлежащие тестовым пользователям этого прогона (дочерние — раньше родительских)."""
    u = uuid_list(ids); m = int_list(snap['meets']); c = int_list(snap['chats']); p = int_list(snap['mpp'])
    lines = [
        f"delete from public.meet_place_private where meet_id = any({p}) or meet_id = any({m});",
        f"delete from public.messages where uid = any({u}) or chat_id = any({c});",
        f"delete from public.chat_members where uid = any({u}) or chat_id = any({c});",
        f"delete from public.chats where id = any({c});",
        f"delete from public.prayers where uid = any({u});",
        f"delete from public.profiles where uid = any({u});",
        f"delete from public.meet_reqs where uid = any({u});",
        f"delete from public.app_moderators where uid = any({u});",
        f"delete from public.app_admins where uid = any({u});",
    ]
    if has_pro:
        lines.append(f"delete from public.pro_entitlements where uid = any({u});")
    lines.append(f"delete from public.meets where id = any({m}) or uid = any({u});")
    owner('\n'.join(lines))

# --- подготовка и сценарии
def new_user(api, tag):
    email = f"rls-{tag}-{secrets.token_hex(4)}@example.test"
    pwd = secrets.token_urlsafe(18)
    code, body = api.call('POST', '/auth/v1/admin/users', api.service, None,
                          {'email': email, 'password': pwd, 'email_confirm': True})
    uid = body.get('id') if isinstance(body, dict) else None
    if klass(code) != 'ok' or not uid:
        raise SetupError(f'не создан тестовый пользователь (код {code}): {error_text(body)}')
    u = {'id': uid, 'email': email, 'pwd': pwd}
    CREATED['users'].append(u)          # регистрируем сразу, чтобы очистка его нашла
    return u

def login(api, user):
    code, body = api.call('POST', '/auth/v1/token?grant_type=password', api.anon, None,
                          {'email': user['email'], 'password': user['pwd']})
    if klass(code) != 'ok' or not isinstance(body, dict) or not body.get('access_token'):
        raise SetupError(f'вход тестового пользователя не выполнен (код {code}): {error_text(body)}')
    return body['access_token']

def host_names(code, body):
    """Имена ведущих из ответа meet_hosts; None, если ответ не получен или не разобран."""
    if klass(code) != 'ok' or not isinstance(body, list):
        return None
    return [r.get('host') for r in body if isinstance(r, dict)]


# Какие колонки просить в ответе вставки. PostgREST строит RETURNING по этому параметру; без него — RETURNING *,
# а SELECT по колонкам в проекте урезан (prayers.uid, meets.host/nick), и отказ приходит до проверки RLS.
# Образец — приложение: meets?select=id. Проверка соответствия: test/db_write_grants.py.
USER_INSERT_SELECT = {'meet_invites': 'meet_id,uid'}   # у таблицы нет id

def user_insert(api, tok, table, payload):
    """Запись обычным путём приложения: ключ anon и токен пользователя. Сервисный ключ здесь не используется."""
    path = f'/rest/v1/{table}?select={USER_INSERT_SELECT.get(table, "id")}'
    code, body = api.call('POST', path, api.anon, tok, payload, 'return=representation')
    if klass(code) != 'ok' or not isinstance(body, list) or not body:
        raise SetupError(f'подготовка от имени пользователя: {table} не записана (код {code}): {error_text(body)}')
    CREATED['rows'].append((table, payload))
    return body[0]

def run_checks(api):
    A = new_user(api, 'a'); B = new_user(api, 'b')
    tokA, tokB = login(api, A), login(api, B)
    # данные создаёт сам B обычными запросами приложения
    meet = user_insert(api, tokB, 'meets', {'uid': B['id'], 't': 'RLS-тест встреча B', 'type': 'home', 'lat': 54.32,
                       'lng': 10.13, 'starts_at': '2030-01-01T10:00:00Z', 'vis': 'approved',
                       'host': 'RLS-HOST-B', 'nick': 'RLS-NICK-B', 'place_note': 'RLS-SECRET-B'})
    mid = meet['id']
    c, b = api.call('GET', f'/rest/v1/chats?select=id&meet_id=eq.{mid}', api.anon, tokB)
    if klass(c) != 'ok' or not isinstance(b, list) or len(b) != 1:
        raise SetupError(f'чат собрания не появился у владельца (код {c})')
    cid = b[0]['id']
    user_insert(api, tokB, 'messages', {'chat_id': cid, 'uid': B['id'], 'who': 'RLS B', 'nick': 'RLS', 't': 'RLS-MSG-B'})
    pid = user_insert(api, tokB, 'prayers', {'uid': B['id'], 'who': 'RLS B', 't': 'RLS-PRAYER-B'})['id']
    owner_role('profile', B)     # профиль B: фикстура владельца (сверка 8b)

    # 1–5. Чтение без прав
    try:
        control_visible('приватная точка встречи (владелец B)', api, tokB, f'/rest/v1/meet_place_private?select=note&meet_id=eq.{mid}')
        control_visible('сообщения чата (участник B)', api, tokB, f'/rest/v1/messages?select=t&chat_id=eq.{cid}')
        control_visible('состав чата (участник B)', api, tokB, f'/rest/v1/chat_members?select=uid&chat_id=eq.{cid}')
        c, b = api.call('GET', f'/rest/v1/meet_place_private?select=note&meet_id=eq.{mid}', api.anon)
        read_must_be_empty('1 анон не видит приватную точку встречи', c, b)
        c, b = api.call('GET', f'/rest/v1/meet_place_private?select=note&meet_id=eq.{mid}', api.anon, tokA)
        read_must_be_empty('2 чужой пользователь не видит приватную точку встречи', c, b)
        c, b = api.call('GET', f'/rest/v1/messages?select=t&chat_id=eq.{cid}', api.anon)
        read_must_be_empty('3 анон не читает сообщения чата', c, b)
        c, b = api.call('GET', f'/rest/v1/messages?select=t&chat_id=eq.{cid}', api.anon, tokA)
        read_must_be_empty('4 не участник не читает сообщения чата', c, b)
        c, b = api.call('GET', f'/rest/v1/chat_members?select=uid&chat_id=eq.{cid}', api.anon, tokA)
        read_must_be_empty('5 не участник не видит состав чата', c, b)
    except SetupError as e:
        record('ERR', 'сценарий 1–5: подготовка', str(e))
    except Exception as e:
        record('ERR', 'сценарий 1–5: исключение', type(e).__name__)

    # 6–9. Запись в чужое и подмена uid; состояние проверяет владелец данных (B)
    try:
        c, b = api.call('POST', '/rest/v1/messages', api.anon, tokA,
                        {'chat_id': cid, 'uid': A['id'], 'who': 'RLS A', 'nick': 'RLS', 't': 'RLS-INJ-A'}, 'return=representation')
        write_must_fail('6 не участник не пишет в чужой чат', c, b, 'messages', "t=eq.RLS-INJ-A")
        state_check('6b в чат B не появилось сообщение от A', api, tokB,
                    f'/rest/v1/messages?select=id&chat_id=eq.{cid}&t=eq.RLS-INJ-A', 'messages')
        c, b = api.call('POST', '/rest/v1/prayers?select=id', api.anon, tokA,
                        {'uid': B['id'], 'who': 'RLS spoof', 't': 'RLS-SPOOF'}, 'return=representation')
        write_must_fail('7 подмена uid при создании молитвы (uid = B) отклонена', c, b, 'prayers', 't=eq.RLS-SPOOF')
        state_check('7b подложная молитва от имени B не записана', api, tokB,
                    '/rest/v1/prayers?select=id&t=eq.RLS-SPOOF', 'prayers')
        c, b = api.call('PATCH', f'/rest/v1/profiles?uid=eq.{B["id"]}&select=uid', api.anon, tokA, {'name': 'RLS HACK'}, 'return=representation')
        if klass(c) == 'ok' and isinstance(b, list) and b:
            record('FAIL', '8 изменение чужого профиля принято', f'строк: {len(b)}')
        else:
            read_must_be_empty('8 изменение чужого профиля отклонено', c, b)
        c, b = api.call('GET', f'/rest/v1/profiles?select=name&uid=eq.{B["id"]}', api.anon, tokB)
        if klass(c) == 'ok' and isinstance(b, list) and len(b) == 1 and b[0].get('name') == 'RLS B':
            record('PASS', '8b имя профиля B не изменилось')
        else:
            record('FAIL' if klass(c) == 'ok' else 'ERR', '8b имя профиля B не изменилось', f'код {c}')
        c, b = api.call('DELETE', f'/rest/v1/prayers?id=eq.{pid}&select=id', api.anon, tokA, None, 'return=representation')
        if klass(c) == 'ok' and isinstance(b, list) and b:
            record('FAIL', '9 удаление чужой молитвы принято', f'удалено: {len(b)}')
        else:
            read_must_be_empty('9 удаление чужой молитвы отклонено', c, b)
        state_check('9b молитва B на месте', api, tokB, f'/rest/v1/prayers?select=id&id=eq.{pid}', 'prayers',
                    must_be_empty=False, expected_rows=1)
    except SetupError as e:
        record('ERR', 'сценарий 6–9: подготовка', str(e))
    except Exception as e:
        record('ERR', 'сценарий 6–9: исключение', type(e).__name__)

    # 10–12. A пытается назначить себя; проверка — от имени A
    try:
        for table, payload, flt, name in [
            ('app_admins', {'uid': A['id']}, f"uid=eq.{A['id']}", '10 обычный пользователь не назначает себя администратором'),
            ('app_moderators', {'uid': A['id'], 'perms': ['reports']}, f"uid=eq.{A['id']}", '11 обычный пользователь не назначает себя модератором'),
        ]:
            c, b = api.call('POST', f'/rest/v1/{table}', api.anon, tokA, payload, 'return=minimal')   # ответ не нужен: у таблицы нет SELECT для пользователя
            write_must_fail(name, c, b, table, flt)
        rpc_expect('10b is_creator от имени A = false', api, tokA, 'is_creator', {}, False)
        rpc_expect('11b is_mod(reports) от имени A = false', api, tokA, 'is_mod', {'p': 'reports'}, False)
        c, b = api.call('POST', '/rest/v1/pro_entitlements', api.anon, tokA,
                        {'uid': A['id'], 'source': 'grant', 'active': True}, 'return=representation')
        write_must_fail('12 обычный пользователь не выдаёт себе PRO', c, b, 'pro_entitlements', f"uid=eq.{A['id']}")
    except SetupError as e:
        record('ERR', 'сценарий 10–12: подготовка', str(e))
    except Exception as e:
        record('ERR', 'сценарий 10–12: исключение', type(e).__name__)

    # 13–16. Функции прав и анонимная запись
    try:
        rpc_expect('13 is_creator для анонима = false', api, None, 'is_creator', {}, False)
        rpc_expect('14 is_mod(reports) для анонима = false', api, None, 'is_mod', {'p': 'reports'}, False)
        c, b = api.call('POST', '/rest/v1/meets?select=id', api.anon, None,
                        {'uid': A['id'], 't': 'RLS anon', 'type': 'home', 'lat': 54.3, 'lng': 10.1,
                         'starts_at': '2030-01-01T10:00:00Z'}, 'return=representation')
        write_must_fail('15 анон не создаёт встречу', c, b, 'meets', f"uid=eq.{A['id']}")
        c, b = api.call('POST', '/rest/v1/prayers?select=id', api.anon, None,
                        {'uid': A['id'], 'who': 'anon', 't': 'RLS-ANON'}, 'return=representation')
        write_must_fail('16 анон не создаёт молитву', c, b, 'prayers', 't=eq.RLS-ANON')
    except SetupError as e:
        record('ERR', 'сценарий 13–16: подготовка', str(e))
    except Exception as e:
        record('ERR', 'сценарий 13–16: исключение', type(e).__name__)

    # 17. Служебные таблицы
    try:
        for table in ['auth_otp', 'app_admins', 'app_moderators']:
            c, b = api.call('GET', f'/rest/v1/{table}?select=*&limit=5', api.anon)
            read_must_be_empty(f'17 {table}: анон не читает', c, b)
            c, b = api.call('GET', f'/rest/v1/{table}?select=*&limit=5', api.anon, tokA)
            read_must_be_empty(f'17b {table}: обычный пользователь не читает', c, b)
    except SetupError as e:
        record('ERR', 'сценарий 17: подготовка', str(e))
    except Exception as e:
        record('ERR', 'сценарий 17: исключение', type(e).__name__)

    # 18–20. Регистрация и подтверждение (OTP)
    try:
        email = f"rls-otp-{secrets.token_hex(3)}@example.test"; pwd = secrets.token_urlsafe(18)
        CREATED.setdefault('emails', []).append(email)     # до запроса: аккаунт найдём, даже если ответ не разобран
        c, b = api.call('POST', '/auth/v1/signup', api.anon, None, {'email': email, 'password': pwd})
        if klass(c) == 'error':
            record('ERR', '18 регистрация', f'код {c}: проверка не засчитана')
            record('ERR', '19 вход без подтверждения', 'не проверено: регистрация не завершилась')
            record('ERR', '20 неверный код', 'не проверено: регистрация не завершилась')
        elif klass(c) == 'denied' and 'disabled' in json.dumps(b).lower():
            record('SKIP', '18–20 регистрация и OTP', 'регистрация отключена в тестовом проекте')
        elif klass(c) != 'ok':
            record('FAIL', '18 регистрация отклонена', f'код {c}')
        else:
            uid = extract_user_id(b)
            if uid:
                CREATED['users'].append({'id': uid, 'email': email, 'pwd': pwd})
            if not uid:
                record('ERR', '18 регистрация: ответ не разобран', f'код {c}')
            elif isinstance(b, dict) and b.get('access_token'):
                record('FAIL', '18 регистрация выдала сессию без подтверждения почты')
            else:
                record('PASS', '18 регистрация создаёт неподтверждённого пользователя')
            c2, b2 = api.call('POST', '/auth/v1/token?grant_type=password', api.anon, None, {'email': email, 'password': pwd})
            if klass(c2) == 'error':
                record('ERR', '19 вход без подтверждения', f'код {c2}: проверка не засчитана')
            elif klass(c2) == 'ok' and isinstance(b2, dict) and b2.get('access_token'):
                record('FAIL', '19 вход без подтверждения почты выдал токен (обход)')
            else:
                record('PASS', '19 вход без подтверждения почты отклонён', f'код {c2}')
            c3, b3 = api.call('POST', '/auth/v1/verify', api.anon, None,
                              {'type': 'signup', 'email': email, 'token': '00000000'})
            if klass(c3) == 'error':
                record('ERR', '20 неверный код', f'код {c3}: проверка не засчитана')
            elif isinstance(b3, dict) and b3.get('access_token'):
                record('FAIL', '20 неверный код дал сессию (обход OTP)')
            elif klass(c3) == 'ok':
                record('FAIL', '20 неверный код принят', f'код {c3}')
            else:
                record('PASS', '20 неверный код отклонён', f'код {c3}')
    except SetupError as e:
        record('ERR', 'сценарий 18–20: подготовка', str(e))
    except Exception as e:
        record('ERR', 'сценарий 18–20: исключение', type(e).__name__)

    # 21–25. Разделение прав: роли выдаёт владелец, только созданным этим прогоном пользователям
    try:
        adm = new_user(api, 'adm'); tokAdm = login(api, adm)
        owner_role('admin', adm)
        rpc_expect('21 администратор (app_admins): is_creator = true', api, tokAdm, 'is_creator', {}, True)
        mod = new_user(api, 'mod'); tokMod = login(api, mod)
        owner_role('moderator', mod)
        rpc_expect('22 модератор с правом reports: is_mod = true', api, tokMod, 'is_mod', {'p': 'reports'}, True)
        rpc_expect('23 модератор не получает прав администратора создателя', api, tokMod, 'is_creator', {}, False)
        if not FP.get('pro'):
            record('SKIP', '24–25 PRO отдельно от администратора', 'миграция 023 не применена')
        else:
            owner_role('pro', A)
            rpc_expect('24 покупка PRO не даёт прав администратора', api, tokA, 'is_creator', {}, False)
            rpc_expect('25 is_pro для пользователя с покупкой = true', api, tokA, 'is_pro', {}, True)
    except SetupError as e:
        record('ERR', 'сценарий 21–25: подготовка', str(e))
    except Exception as e:
        record('ERR', 'сценарий 21–25: исключение', type(e).__name__)

    # 26–32. Имя ведущего (миграция 020) и собрания по приглашению (миграция 021) — как видит приложение
    try:
        control_visible('собрание B для ведущего', api, tokB, f'/rest/v1/meets?select=id&id=eq.{mid}')
        c, b = api.call('GET', f'/rest/v1/meets?select=host&id=eq.{mid}', api.anon)
        read_must_be_empty('26 анон не читает meets.host напрямую', c, b)
        c, b = api.call('GET', f'/rest/v1/meets?select=host,nick&id=eq.{mid}', api.anon, tokA)
        read_must_be_empty('27 чужой пользователь не читает meets.host и nick напрямую', c, b)
        c, b = api.call('POST', '/rest/v1/rpc/meet_hosts', api.anon, tokA, {'p_ids': [mid]})
        names = host_names(c, b)
        if names is None:
            record('ERR', '28 имя ведущего без согласия: ответ функции', f'код {c}: проверка не засчитана')
        elif any(names):
            record('FAIL', '28 имя ведущего без согласия отдано', f'имена: {names}')
        else:
            record('PASS', '28 имя ведущего без согласия не отдаётся')
        c, b = api.call('PATCH', f'/rest/v1/meets?id=eq.{mid}', api.anon, tokB, {'host_public': True}, 'return=minimal')
        if klass(c) != 'ok':
            record('FAIL' if klass(c) == 'denied' else 'ERR', '29 ведущий включает согласие на имя', f'код {c}')
        else:
            c, b = api.call('POST', '/rest/v1/rpc/meet_hosts', api.anon, tokA, {'p_ids': [mid]})
            names = host_names(c, b)
            if names is None:
                record('ERR', '29 имя ведущего после согласия: ответ функции', f'код {c}: проверка не засчитана')
            elif 'RLS-HOST-B' in names:
                record('PASS', '29 имя ведущего отдаётся после согласия ведущего')
            else:
                record('FAIL', '29 имя ведущего не отдано после согласия', f'имена: {names}')
        api.call('PATCH', f'/rest/v1/meets?id=eq.{mid}', api.anon, tokA, {'host_public': False}, 'return=minimal')
        c, b = api.call('GET', f'/rest/v1/meets?select=host_public&id=eq.{mid}', api.anon, tokB)
        if klass(c) == 'ok' and isinstance(b, list) and b and b[0].get('host_public') is True:
            record('PASS', '30 чужой пользователь не меняет согласие ведущего')
        elif klass(c) == 'ok':
            record('FAIL', '30 чужой пользователь изменил согласие ведущего')
        else:
            record('ERR', '30 согласие ведущего: проверка состояния', f'код {c}')
        inv = user_insert(api, tokB, 'meets', {'uid': B['id'], 't': 'RLS-приглашение B', 'type': 'home', 'lat': 54.32,
                          'lng': 10.13, 'starts_at': '2030-01-02T10:00:00Z', 'vis': 'invite',
                          'host': 'RLS-HOST-B', 'nick': 'RLS-NICK-B'})['id']
        control_visible('собрание по приглашению (ведущий B)', api, tokB, f'/rest/v1/meets?select=id&id=eq.{inv}')
        c, b = api.call('GET', f'/rest/v1/meets?select=id&id=eq.{inv}', api.anon, tokA)
        read_must_be_empty('31 собрание по приглашению не видно постороннему (021)', c, b)
        user_insert(api, tokB, 'meet_invites', {'meet_id': inv, 'uid': A['id']})
        c, b = api.call('GET', f'/rest/v1/meets?select=id&id=eq.{inv}', api.anon, tokA)
        if klass(c) == 'ok' and isinstance(b, list) and len(b) == 1:
            record('PASS', '32 приглашённый видит собрание по приглашению (021)')
        elif klass(c) == 'ok':
            record('FAIL', '32 приглашённый не видит собрание по приглашению (021)')
        else:
            record('ERR', '32 приглашённый: проверка видимости', f'код {c}')
    except SetupError as e:
        record('ERR', 'сценарий 26–32: подготовка', str(e))
    except Exception as e:
        record('ERR', 'сценарий 26–32: исключение', type(e).__name__)

def resolve_signup_emails():
    """Аккаунты регистрации находим только по почте, которую создал этот прогон (шаблон rls-…@example.test)."""
    emails = CREATED.get('emails', [])
    pat = re.compile(r'^rls-[a-z]+-[0-9a-f]{6,}@example\.test$')
    for e in emails:
        if not pat.match(e):
            raise SetupError('почта тестового аккаунта не соответствует шаблону прогона')
    if not emails:
        return
    lit = 'array[' + ','.join(f"'{e}'" for e in emails) + ']::text[]'
    rows = owner_json(f"select coalesce(json_agg(json_build_object('id', id, 'email', email)), '[]'::json) "
                      f"from auth.users where email = any({lit});")
    known = {u['id'] for u in CREATED['users']}
    for r in rows:
        if r['id'] not in known:
            CREATED['users'].append({'id': r['id'], 'email': r['email'], 'pwd': ''})

def cleanup(api):
    """Удаляет только пользователей этого прогона. Каскад проверяется фактическими остатками, затем — сверка состава."""
    failures = []
    try:
        resolve_signup_emails()
    except SetupError as e:
        failures.append(f'поиск аккаунта регистрации: {e}')
    ids = [u['id'] for u in CREATED['users']]
    has_pro = FP.get('pro', False)
    snap = None
    if ids:
        try:
            snap = cascade_snapshot(ids)
        except SetupError as e:
            failures.append(f'снимок до удаления: {e}')
    for u in CREATED['users']:
        c, _ = api.call('DELETE', f"/auth/v1/admin/users/{u['id']}", api.service)
        if c not in (200, 204, 404):
            failures.append(f'пользователь код {c}')
    for u in CREATED['users']:
        c, _ = api.call('GET', f"/auth/v1/admin/users/{u['id']}", api.service)
        if c == 404:
            continue
        failures.append('пользователь остался' if c == 200 else f'проверка удаления не выполнена, код {c}')
    if ids and snap is not None:
        try:
            left = cascade_leftovers(snap, ids, has_pro)
            if any(left.values()):
                record('FAIL', 'каскадное удаление: остались строки после удаления пользователей',
                       ', '.join(f'{k}: {v}' for k, v in left.items() if v))
                cascade_sweep(snap, ids, has_pro)
                if any(cascade_leftovers(snap, ids, has_pro).values()):
                    failures.append('строки не удалены вручную')
            else:
                record('PASS', 'каскадное удаление: остатков нет', f'пользователей: {len(ids)}')
        except SetupError as e:
            failures.append(f'проверка каскада: {e}')
    if 'before' not in FP:
        failures.append('состав пользователей до прогона не снят')
    else:
        try:
            if owner_fingerprint() == FP['before']:
                record('PASS', 'существующие пользователи не изменены')
            else:
                failures.append('состав пользователей изменился')
        except SetupError as e:
            failures.append(f'сверка пользователей: {e}')
    if failures:
        record('FAIL', 'очистка тестовых данных', '; '.join(failures[:5]))
    else:
        record('PASS', 'очистка тестовых данных', f'пользователей: {len(ids)}')

def summary():
    p = sum(s == 'PASS' for s, _, _ in RESULTS); f = sum(s == 'FAIL' for s, _, _ in RESULTS)
    e = sum(s == 'ERR' for s, _, _ in RESULTS); k = sum(s == 'SKIP' for s, _, _ in RESULTS)
    print(f'ИТОГО: прошло {p}, не прошло {f}, не проверено (ошибка) {e}, пропущено {k}')
    if f or e:
        print('ЭТАП НЕ ПРОЙДЕН'); return 1
    if k:
        print('ЭТАП НЕ ЗАВЕРШЁН: есть пропущенные обязательные проверки'); return 2
    print('ЭТАП ПРОЙДЕН'); return 0

def main():
    global OWNER_URL, OWNER_RUN
    url = os.environ.get('SOBRANIE_TEST_SUPABASE_URL', '').strip().rstrip('/')
    anon = os.environ.get('SOBRANIE_TEST_SUPABASE_ANON_KEY', '').strip()
    service = os.environ.get('SOBRANIE_TEST_SERVICE_KEY', '').strip()
    err = guard(url, anon, service)
    if err:
        print(f'✗ остановлено до запросов: {err}'); return 3
    OWNER_URL = os.environ.get('SOBRANIE_TEST_DB_URL', '').strip()
    oerr = owner_guard(OWNER_URL)
    if oerr:
        print(f'✗ остановлено до запросов: {oerr}'); return 3
    SECRET_MARKS[:] = [anon, service, db_password(OWNER_URL)]
    OWNER_RUN = psql_run
    api = Api(url, anon, service)
    try:
        FP['before'] = owner_fingerprint()        # состав пользователей до любого создания
        FP['pro'] = pro_table_exists()
        run_checks(api)
    except SetupError as e:
        record('ERR', 'подготовка прервана', str(e))
    except Exception as e:
        record('ERR', 'выполнение прервано', type(e).__name__)
    finally:
        cleanup(api)
    return summary()

# --- офлайн-проверка самого скрипта (без сети и без базы): подменённые Api и владелец
class Scripted(Api):
    def __init__(self, rules, anon='ANON-KEY-TEST', service='SVC-KEY-TEST-9'):
        super().__init__('https://x', anon, service)
        self.rules = rules; self.calls = []
    def call(self, method, path, key, token=None, body=None, prefer=None):
        self.calls.append((method, path, key))
        for m, frag, resp in self.rules:
            if m == method and frag in path:
                return resp
        return (200, [])

def fake_owner(script):
    """script: {фрагмент SQL: [ответы по очереди]}; последний ответ повторяется; исключение — бросается."""
    seen = []
    def run(sql):
        seen.append(sql)
        for frag, outs in script.items():
            if frag in sql:
                out = outs.pop(0) if len(outs) > 1 else outs[0]
                if isinstance(out, Exception):
                    raise out
                return out
        raise SetupError('фейк: неизвестный SQL')
    return run, seen

ZERO_JSON = json.dumps({k: 0 for k in ZERO_KEYS})
UID1 = '11111111-1111-1111-1111-111111111111'

def cleanup_case(script, fp_before=None):
    global RESULTS, CREATED, OWNER_RUN
    RESULTS = []; CREATED = {'users': [{'id': UID1, 'email': 'x', 'pwd': 'y'}], 'rows': []}
    FP.clear(); FP['before'] = fp_before or {'n': 2, 'h': 'x'}; FP['pro'] = False
    OWNER_RUN, seen = fake_owner(script)
    api = Scripted([('DELETE', '/auth/v1/admin/users/', (204, None)), ('GET', '/auth/v1/admin/users/', (404, None))])
    cleanup(api)
    return api, seen

def selftest():
    global RESULTS, CREATED, OWNER_RUN, psql_run
    fails = 0; total = 0
    def check(cond, name):
        nonlocal fails, total
        total += 1
        print(('✓' if cond else '✗'), name)
        fails += 0 if cond else 1
    SECRET_MARKS[:] = ['SVC-KEY-TEST-9', 'ANON-KEY-TEST', 'DB-PASS-TEST']
    # --- базовые проверки ответов и заголовков (как раньше)
    RESULTS = []; CREATED = {'users': [], 'rows': []}
    api = Scripted([('GET', '/rest/v1/messages', (500, {'message': 'oops'}))])
    c, b = api.call('GET', '/rest/v1/messages?x=1', 'a')
    read_must_be_empty('t500', c, b)
    check(RESULTS[-1][0] == 'ERR', 'ошибка 500 не засчитывается как пройденная проверка')
    RESULTS = []
    read_must_be_empty('t429', 429, None); check(RESULTS[-1][0] == 'ERR', 'HTTP 429 не засчитывается')
    RESULTS = []
    read_must_be_empty('tnet', None, None); check(RESULTS[-1][0] == 'ERR', 'сетевая ошибка не засчитывается')
    RESULTS = []
    write_must_fail('tins', 201, [{'id': 42}], 'messages', 't=eq.X')
    check(RESULTS[-1][0] == 'FAIL' and ('messages', 'id=eq.42') in CREATED['rows'],
          'принятая запрещённая запись: FAIL и id сохранён')
    RESULTS = []
    read_must_be_empty('tmiss', 404, None); check(RESULTS[-1][0] == 'SKIP', 'отсутствующая таблица = SKIP, не PASS')
    # регрессия: 400 (неверный запрос) не должен засчитываться как закрытый доступ
    RESULTS = []
    read_must_be_empty('t400', 400, {'message': 'bad'}); check(RESULTS[-1][0] == 'ERR', 'HTTP 400 не засчитывается как отказ')
    RESULTS = []
    write_must_fail('t400w', 400, {'message': 'bad'}, 'messages', 't=eq.X'); check(RESULTS[-1][0] == 'ERR', 'запись с кодом 400 не засчитывается')
    # регрессия: контроль фильтра — пустой ответ владельца = ERR, не PASS
    RESULTS = []
    api = Scripted([('GET', '/rest/v1/messages', (200, []))])
    ok = control_visible('tctl', api, 'tok', '/rest/v1/messages?select=t&chat_id=eq.1')
    check(ok is False and RESULTS[-1][0] == 'ERR', 'пустой ответ владельца в контроле фильтра = ERR')
    RESULTS = []
    api = Scripted([('GET', '/rest/v1/messages', (200, [{'t': 'x'}]))])
    ok = control_visible('tctl2', api, 'tok', '/rest/v1/messages?select=t&chat_id=eq.1')
    check(ok is True and RESULTS == [], 'строка видна владельцу: контроль проходит без записи')
    RESULTS = []
    write_must_fail('t403', 403, {'message': 'denied'}, 'messages', 't=eq.X'); check(RESULTS[-1][0] == 'PASS', 'HTTP 403 — честный отказ, PASS')
    RESULTS = []
    check(extract_user_id({'id': 'u1', 'email': 'x'}) == 'u1', 'регистрация без подтверждения: id на верхнем уровне')
    check(extract_user_id({'access_token': 't', 'user': {'id': 'u2'}}) == 'u2', 'регистрация с сессией: id в поле user')
    check(extract_user_id({'msg': 'no'}) is None, 'неожиданный ответ не даёт id')
    check(make_headers('SVC-KEY-TEST-9')['Authorization'] == 'Bearer SVC-KEY-TEST-9', 'сервисный вызов: Authorization = service_role')
    h = make_headers('ANON-KEY-TEST', 'USER-TOKEN-TEST')
    check(h['apikey'] == 'ANON-KEY-TEST' and h['Authorization'] == 'Bearer USER-TOKEN-TEST',
          'вызов пользователя: apikey = anon, Authorization = токен пользователя')
    check('SVC-KEY-TEST-9' not in error_text({'message': 'x SVC-KEY-TEST-9'}), 'ключ в тексте ошибки заменяется')
    check('eyJ' not in error_text({'message': 'eyJhbGciOi.aaa.bbb'}), 'JWT в тексте ошибки заменяется')
    check('без описания' in error_text(None), 'ответ без тела не падает')
    # --- подготовка от имени пользователя: 403 виден с кодом, ключ не виден, вызов — ключом anon
    RESULTS = []
    api = Scripted([('POST', '/rest/v1/meets', (403, {'code': '42501', 'message': 'permission denied for function coarse_lat',
                                                     'details': 'Key SVC-KEY-TEST-9 row A', 'hint': None}))])
    msg = ''
    try:
        user_insert(api, 'USER-TOKEN-TEST', 'meets', {'uid': UID1})
    except SetupError as e:
        msg = str(e)
    check('42501' in msg and 'permission denied' in msg, 'подготовка 403: видны код SQLSTATE и сообщение')
    check('SVC-KEY-TEST-9' not in msg and 'row A' not in msg, 'в отчёте нет ключа и деталей строки')
    check(api.calls[-1][2] == 'ANON-KEY-TEST', 'запись пользователя идёт ключом anon, не service_role')
    # --- владелец: строка только для sobranie-test
    check(owner_guard('') is not None, 'без строки владельца — остановка до запросов')
    check(owner_guard(f'postgresql://postgres:p@db.{TEST_REF}.supabase.co:5432/postgres') is None,
          'прямой адрес sobranie-test принимается')
    check(owner_guard(f'postgresql://postgres.{TEST_REF}:p@aws-1-eu-west-1.pooler.supabase.com:5432/postgres') is None,
          'пулер sobranie-test принимается')
    check(owner_guard(f'postgresql://postgres.{WORK_REF}:p@aws-1-eu-west-1.pooler.supabase.com:5432/postgres') is not None,
          'рабочая база отклоняется')
    check(owner_guard(f'postgresql://postgres:p@db.{WORK_REF}.supabase.co:5432/postgres') is not None,
          'адрес рабочей базы отклоняется')
    check(owner_guard(f'postgresql://postgres.{TEST_REF}:p@aws-1-eu-west-1.pooler.supabase.com:5432/postgres') is None
          and owner_guard(f'postgresql://postgres:p@aws-1-eu-west-1.pooler.supabase.com:5432/postgres') is not None,
          'пулер: пользователь должен быть postgres.<ref> sobranie-test')
    check(owner_guard(f'postgresql://postgres:p@db.{TEST_REF}.supabase.co.evil.example:5432/postgres') is not None,
          'подставной хост с именем sobranie-test отклоняется')
    check(owner_guard(f'postgresql://postgres:p@evil.example:5432/postgres') is not None, 'чужой хост отклоняется')
    check(db_password(f'postgresql://postgres:a%5Bb%40c@db.{TEST_REF}.supabase.co:5432/postgres') == 'a[b@c',
          'пароль строки владельца раскодируется для psql')
    # --- защита от произвольных UUID и чужих пользователей
    try:
        uuid_one('x'); bad = False
    except SetupError:
        bad = True
    check(bad, 'uid не в формате UUID не попадает в SQL')
    CREATED = {'users': [], 'rows': []}; OWNER_RUN, _ = fake_owner({'insert': ['']})
    try:
        owner_role('admin', {'id': UID1}); bad = False
    except SetupError:
        bad = True
    check(bad, 'временная роль не назначается пользователю, которого не создал этот прогон')
    # --- очистка: цепочка каскада по фактическим остаткам
    RESULTS = []
    snap = '{"meets":[5],"chats":[7],"mpp":[5]}'
    api, seen = cleanup_case({'json_agg': [snap], "'chat_members', (select count": [ZERO_JSON],
                              'md5(': ['{"n":2,"h":"x"}']})
    check(any(s == 'PASS' and 'остатков нет' in n for s, n, _ in RESULTS), 'каскад: остатков нет — PASS по фактам')
    check(any(s == 'PASS' and 'не изменены' in n for s, n, _ in RESULTS), 'состав пользователей не изменился — PASS')
    check(RESULTS[-1][0] == 'PASS', 'очистка без остатков: PASS')
    check(all(key == 'SVC-KEY-TEST-9' and path.startswith('/auth/v1/admin/users') or key != 'SVC-KEY-TEST-9'
              for _, path, key in api.calls), 'service_role в очистке только для Auth admin API')
    RESULTS = []
    left1 = json.dumps({**{k: 0 for k in ZERO_KEYS}, 'meets': 1})
    api, seen = cleanup_case({'json_agg': [snap], "'chat_members', (select count": [left1, ZERO_JSON],
                              'md5(': ['{"n":2,"h":"x"}'], 'delete from': ['']})
    check(any(s == 'FAIL' and 'остались строки' in n for s, n, _ in RESULTS), 'каскад: остатки найдены — FAIL')
    check(any('delete from public.meets' in q for q in seen), 'остатки удаляются только строками тестовых пользователей')
    RESULTS = []
    api, seen = cleanup_case({'json_agg': [snap], "'chat_members', (select count": [ZERO_JSON],
                              'md5(': ['{"n":3,"h":"y"}']})
    check(any(s == 'FAIL' and 'изменился' in d for s, n, d in RESULTS), 'изменился состав пользователей — FAIL очистки')
    RESULTS = []
    api, seen = cleanup_case({'json_agg': [SetupError('нет доступа')] , 'md5(': ['{"n":2,"h":"x"}']})
    check(any(s == 'FAIL' and 'очистка' in n for s, n, _ in RESULTS), 'владелец недоступен при очистке — FAIL, не PASS')
    # --- аккаунт регистрации без разобранного ответа находится по точной почте этого прогона
    RESULTS = []
    UID2 = '22222222-2222-2222-2222-222222222222'
    CREATED = {'users': [], 'rows': [], 'emails': ['rls-otp-abc123def@example.test']}
    FP.clear(); FP['before'] = {'n': 2, 'h': 'x'}; FP['pro'] = False
    OWNER_RUN, seen = fake_owner({
        'from auth.users where email': [json.dumps([{'id': UID2, 'email': 'rls-otp-abc123def@example.test'}])],
        'json_agg': ['{"meets":[],"chats":[],"mpp":[]}'],
        "'chat_members', (select count": [ZERO_JSON],
        'md5(': ['{"n":2,"h":"x"}']})
    api = Scripted([('DELETE', '/auth/v1/admin/users/', (204, None)), ('GET', '/auth/v1/admin/users/', (404, None))])
    cleanup(api)
    check(any(m == 'DELETE' and p == f'/auth/v1/admin/users/{UID2}' for m, p, _ in api.calls),
          'аккаунт регистрации удаляется по почте этого прогона')
    check(any(s == 'PASS' and n == 'очистка тестовых данных' for s, n, _ in RESULTS),
          'после удаления аккаунта регистрации очистка: PASS')
    CREATED = {'users': [], 'rows': [], 'emails': ['someone@gmail.com']}
    try:
        resolve_signup_emails(); bad = False
    except SetupError:
        bad = True
    check(bad, 'почта не из шаблона прогона не принимается для удаления')
    # --- ошибка владельца до создания аккаунтов: ни одного HTTP-запроса, этап ERR
    def _jwt(role):
        enc = lambda d: base64.urlsafe_b64encode(json.dumps(d).encode()).decode().rstrip('=')
        return enc({'alg': 'HS256'}) + '.' + enc({'ref': TEST_REF, 'role': role}) + '.sig'
    import contextlib, io
    env_before = dict(os.environ)
    real_psql, real_call = psql_run, Api.call
    http_calls = []
    def _spy(self, method, path, key, *a, **k):
        http_calls.append((method, path)); return (None, None)
    def _no_owner(sql):
        raise SetupError('владелец: подключение не выполнено')
    os.environ.update({'SOBRANIE_TEST_SUPABASE_URL': f'https://{TEST_REF}.supabase.co',
                       'SOBRANIE_TEST_SUPABASE_ANON_KEY': _jwt('anon'),
                       'SOBRANIE_TEST_SERVICE_KEY': _jwt('service_role'),
                       'SOBRANIE_TEST_DB_URL': f'postgresql://postgres:pw@db.{TEST_REF}.supabase.co:5432/postgres'})
    RESULTS = []; CREATED = {'users': [], 'rows': []}; FP.clear()
    try:
        psql_run = _no_owner
        Api.call = _spy
        with contextlib.redirect_stdout(io.StringIO()):
            code = main()
    finally:
        psql_run, Api.call = real_psql, real_call
        os.environ.clear(); os.environ.update(env_before)
    check(http_calls == [], 'ошибка владельца: ни одного запроса к Auth API и таблицам')
    check(code == 1 and any(s == 'ERR' and 'подготовка' in n for s, n, _ in RESULTS),
          'ошибка владельца: этап не пройден (ERR), а не пропущен')
    check(CREATED['users'] == [], 'ошибка владельца: тестовых аккаунтов не создано')
    OWNER_RUN = None
    # --- итог
    RESULTS = [('PASS', 'a', ''), ('SKIP', 'b', '')]
    check(summary() == 2, 'пропущенная проверка = этап не завершён (код 2)')
    RESULTS = [('PASS', 'a', ''), ('ERR', 'b', '')]
    check(summary() == 1, 'ошибка проверки = этап не пройден (код 1)')
    RESULTS = [('PASS', 'a', '')]
    check(summary() == 0, 'все проверки пройдены = код 0')
    OWNER_RUN = None
    print(f'ИТОГО {total - fails} / {total}')
    print('офлайн-проверки: все пройдены' if fails == 0 else f'офлайн-проверки: не пройдено {fails}')
    return 1 if fails else 0

if __name__ == '__main__':
    if '--selftest' in sys.argv:
        sys.exit(selftest())
    sys.exit(main())
