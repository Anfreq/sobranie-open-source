"""Права записи API-ролей «Собрания» на изолированном PostgreSQL (рабочая база НЕ затрагивается).

Стенд = миграции 001–024 (состояние sobranie-test после 024) + заглушки Supabase (anon, authenticated, auth.uid()).

Почему это важно. PostgREST при Prefer: return=representation выполняет INSERT/UPDATE/DELETE ... RETURNING
по параметру select, а без него — RETURNING *. Для RETURNING нужно SELECT на каждую возвращаемую колонку.
В проекте SELECT по колонкам намеренно урезан (prayers.uid, meets.host/nick, profiles и др.), поэтому
RETURNING * там отказывает ДО проверки политики RLS: отказ выглядит как «доступ закрыт», хотя причина другая.

Проверки:
  S1. Приложение (src/): у каждой записи с representation RETURNING-колонки читаемы для роли, от имени которой идёт запрос.
  S2. HTTP-тест (test/rls_http_test.py, вызовы api.call): то же правило. Иначе отказ 403 может быть вызван
      правами колонок, и проверка «запись отклонена» пройдёт ложно.
  R1. Вставки помощника user_insert — реальным кодом помощника из rls_http_test.py, запрос воспроизводится в SQL
      так, как его выполнит PostgREST от имени пользователя. Все должны проходить.
  R2. Отказ политикой RLS отличается от отказа по правам колонок (подмена uid).

Запуск: python3 test/db_write_grants.py
"""
import glob, json, os, re, shutil, subprocess, sys, time
import pgenv

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'test'))
MIG = os.path.join(ROOT, 'migrations')
B = pgenv.pg_bin(); D = '/tmp/sob_wgrants'; PORT = '5494'
ROOT_USER = os.geteuid() == 0
L = '00000000-0000-0000-0000-0000000e0001'   # ведущий
M = '00000000-0000-0000-0000-0000000e0002'   # пишет (молитвы, сообщения, собрания)
X = '00000000-0000-0000-0000-0000000e0003'   # приглашаемый
res = {}


def ok(k, cond, note=''):
    res[k] = bool(cond)
    print(('✓ ' if cond else '✗ ') + k + (('  — ' + str(note)[:300]) if note and not cond else ''))


def as_pg(cmd):
    return subprocess.run(f"su postgres -c \"{cmd}\"" if ROOT_USER else cmd, shell=True, capture_output=True, text=True)


def psql(sql, role=None, uid=None, stop=True):
    pre = ''
    if role == 'anon':
        pre = "set role anon;\nset request.jwt.claim.sub = '';\n"
    elif role:
        pre = f"set role {role};\nset request.jwt.claim.sub = '{uid or ''}';\n"
    r = subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', 'wg', '-At', '-q', '-X', '-v', 'ON_ERROR_STOP=1'],
                       input=pre + sql, capture_output=True, text=True)
    if stop and r.returncode:
        raise RuntimeError(r.stderr.strip()[:300])
    return r.returncode, r.stdout.strip(), r.stderr.strip()


def pq(sql, role=None, uid=None):
    return psql(sql, role, uid)[1]


def lit(v):
    if v is None:
        return 'null'
    if isinstance(v, bool):
        return 'true' if v else 'false'
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, (list, dict)):
        v = json.dumps(v, ensure_ascii=False)
    return "'" + str(v).replace("'", "''") + "'"


def returning_cols(path, prefer):
    """RETURNING, который построит PostgREST: None (возврата нет), ['*'] или колонки из параметра select."""
    if 'return=representation' not in (prefer or ''):
        return None
    m = re.search(r'[?&]select=([^&\'`]+)', path or '')
    return m.group(1).split(',') if m else ['*']


def readable_problem(table, cols, role):
    """Колонки RETURNING, которые роль читать не может (пусто = RETURNING разрешён)."""
    if cols is None:
        return ''
    if cols == ['*']:
        return pq(f"""select coalesce(string_agg(a.attname, ','), '') from pg_attribute a
                      where a.attrelid = 'public.{table}'::regclass and a.attnum > 0 and not a.attisdropped
                        and not has_column_privilege('{role}', a.attrelid, a.attnum, 'select');""")
    bad = [c for c in cols if pq(f"select has_column_privilege('{role}', 'public.{table}', '{c}', 'select');") != 't']
    return ','.join(bad)


def postgrest_insert(table, payload, path, prefer, role='authenticated', uid=M):
    cols = returning_cols(path, prefer)
    ret = '' if cols is None else ' returning ' + ', '.join(cols)
    sql = f"insert into public.{table} ({', '.join(payload)}) values ({', '.join(lit(payload[c]) for c in payload)}){ret};"
    code, out, err = psql(sql, role, uid, stop=False)
    return code == 0, err


# ---------- разбор исходников: записи приложения и теста ----------
CLOUD = re.compile(r"(?:cloud|v4CloudForSeries)\(\s*['`]([a-z_]+)((?:\?[^'`]*)?)['`]\s*,\s*\{(.{0,300})", re.S)


def app_writes():
    out = []
    files = [os.path.join(ROOT, 'src', 'app.js')] + sorted(glob.glob(os.path.join(ROOT, 'src', 'modules', '*.js')))
    for f in files:
        t = open(f, encoding='utf-8').read()
        for m in CLOUD.finditer(t):
            head = m.group(3).split('body:')[0]
            meth = re.search(r"method:\s*'(\w+)'", head)
            pref = re.search(r"prefer:\s*'([^']*)'", head)
            method = meth.group(1) if meth else 'GET'
            if method != 'GET':
                out.append((os.path.basename(f), m.group(1), m.group(2), method, pref.group(1) if pref else ''))
    return out


TEST_CALL = re.compile(r"api\.call\(\s*'(POST|PATCH|DELETE)',\s*f?'/rest/v1/([a-z_]+)([^']*)',\s*api\.(anon|service),\s*(\w+)(.{0,260})", re.S)


def test_writes():
    t = open(os.path.join(ROOT, 'test', 'rls_http_test.py'), encoding='utf-8').read()
    out = []
    for m in TEST_CALL.finditer(t):
        method, table, query, key, token, tail = m.groups()
        if key == 'service':
            continue                       # служебные фикстуры сервисным ключом — вне правил приложения
        pref = re.search(r"'(return=\w+)'", tail)
        out.append((method, table, query, pref.group(1) if pref else '', 'anon' if token == 'None' else 'authenticated'))
    return out


# ---------- кластер и стенд 001–024 ----------
for old_dir in glob.glob(D + '_*'):
    as_pg(f"{B}/pg_ctl -D {old_dir} stop -m immediate")
D = pgenv.fresh_dir(D)
if ROOT_USER:
    shutil.chown(D, 'postgres')
pgenv.must(as_pg(f"{B}/initdb -D {D} -A trust -U postgres -E UTF8 --locale={pgenv.LOCALE}"), 'initdb')
pgenv.must(as_pg(f"{B}/pg_ctl -D {D} -o '-p {PORT} -k /tmp -c max_connections=60' -l {D}/log start"), 'pg_ctl start', f'{D}/log')
time.sleep(2)
subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-qXc', 'create database wg'], check=True)

psql("""
create role anon nologin; create role authenticated nologin; create role service_role nologin bypassrls;
grant usage on schema public to anon, authenticated, service_role;
create schema auth; grant usage on schema auth to anon, authenticated;
create table auth.users(id uuid primary key, email text, email_confirmed_at timestamptz, phone text, is_anonymous boolean default false, raw_user_meta_data jsonb default '{}', created_at timestamptz default now());
create function auth.uid() returns uuid language sql stable as $$ select nullif(current_setting('request.jwt.claim.sub', true), '')::uuid $$;
create function auth.jwt() returns jsonb language sql stable as $$ select coalesce(nullif(current_setting('request.jwt.claims', true), ''), '{}')::jsonb $$;
create function auth.role() returns text language sql stable as $$ select 'authenticated' $$;
grant execute on all functions in schema auth to anon, authenticated;
create schema storage; grant usage on schema storage to anon, authenticated;
create table storage.buckets(id text primary key, name text, public boolean default false, file_size_limit bigint, allowed_mime_types text[]);
create table storage.objects(id uuid default gen_random_uuid() primary key, bucket_id text, name text, owner uuid, created_at timestamptz default now());
alter table storage.objects enable row level security;
create function storage.foldername(name text) returns text[] language sql immutable as $$ select string_to_array(name, '/') $$;
create schema extensions;
create schema cron; create table cron.job(jobid int, jobname text);
create function cron.schedule(a text, b text, c text) returns int language sql as $$ select 1 $$;
create function cron.unschedule(a int) returns boolean language sql as $$ select true $$;
""")
psql(f"insert into auth.users(id,email,email_confirmed_at) values ('{L}','l@x.de',now()),('{M}','m@x.de',now()),('{X}','x@x.de',now());")

loaded = []
for f in sorted(os.listdir(MIG)):
    n = f[:3]
    if not (f.endswith('.sql') and n.isdigit()):
        continue
    if any(k in f for k in ('_rollback', '_verify', '_precheck', '_backup', '_export')):
        continue
    if n == '019' or n >= '025':      # 019 — Библия (не схема); 025 не применяется
        continue
    if f.startswith(('020_', '021_')):   # как в плане: резервная схема создаётся перед миграцией
        bk = os.path.join(ROOT, 'tools', ('backup_020_policies.sql' if f.startswith('020_') else 'backup_021_policies.sql'))
        rb = subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', 'wg', '-X', '-q', '-v', 'ON_ERROR_STOP=1', '-f', bk],
                            capture_output=True, text=True)
        if rb.returncode:
            raise SystemExit(os.path.basename(bk) + ': ' + rb.stderr[:400])
    sql = ''.join(l for l in open(os.path.join(MIG, f), encoding='utf-8')
                  if not l.lower().startswith(('create extension if not exists http', 'create extension if not exists pg_cron')))
    r = subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', 'wg', '-q', '-X', '-v', 'ON_ERROR_STOP=1'],
                       input='set check_function_bodies=false;\n' + sql, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f + ': ' + r.stderr[:400])
    loaded.append(f)
print('001–024: загружено', len(loaded), 'файлов; последний', loaded[-1])

psql(f"insert into cells(name,leader,access,about,rules,schedule,lat,lng,area) values ('Открытая','{L}','open','о','п','[]',54.3,10.1,'Центр');")
CELL = int(pq("select id from cells where name='Открытая';"))
psql(f"insert into meets(uid,t,type,lat,lng,starts_at,vis,host,nick,cell_id) values ('{L}','Открытое собрание','home',54.3,10.1,'2030-01-01T10:00:00Z','approved','Ведущий','лидер',{CELL});")
MEET_L = int(pq("select id from meets where t='Открытое собрание';"))
CHAT = int(pq(f"select id from chats where meet_id = {MEET_L};"))      # чат собрания создаёт триггер
psql(f"insert into chat_members(chat_id, uid) values ({CHAT}, '{M}');")
MEET_M = int(pq(f"insert into meets(uid,t,type,lat,lng,starts_at,vis,host,nick) values ('{M}','Собрание M','home',54.3,10.1,'2030-01-03T10:00:00Z','invite','Хост M','м') returning id;"))

# ---------- S1: записи приложения ----------
print('\nS1. Записи приложения (src/): RETURNING по роли authenticated')
app_rows = app_writes()
bad_app = []
for fname, table, query, method, pref in app_rows:
    if 'return=' in pref and 'return=representation' not in pref:
        continue                                          # return=minimal: RETURNING не выполняется
    problem = readable_problem(table, returning_cols(query, 'return=representation'), 'authenticated')
    if problem:
        bad_app.append(f'{fname}: {method} {table}{query} не читает: {problem}')
    print(f'   {fname:20} {method:6} {table}{query or "":18} RETURNING {"*" if not query else query}: {"ок" if not problem else "НЕТ"}')
ok('S1 приложение: RETURNING не требует колонок, которые authenticated читать не может', not bad_app, '; '.join(bad_app))

# ---------- S2: записи HTTP-теста ----------
print('\nS2. Записи HTTP-теста (api.call), роль — как в вызове')
bad_test = []
for method, table, query, pref, role in test_writes():
    if 'return=representation' not in pref:
        continue
    problem = readable_problem(table, returning_cols(query, pref), role)
    print(f'   {method:6} {table}{query or "":18} {role:13} RETURNING {"*" if not query else query}: {"ок" if not problem else "НЕТ: " + problem}')
    if problem:
        bad_test.append(f'{method} {table}{query} ({role}) не читает: {problem}')
ok('S2 HTTP-тест: отказ при записи может быть только политикой, а не правами колонок', not bad_test, '; '.join(bad_test))

# S2b: цикл проверок 10–11 пишет в таблицу из переменной (статически не разбирается) — с return=minimal,
# поэтому проверяем поведение: вставка своего uid от обычного пользователя должна быть отклонена
for t_name, pl in (('app_admins', {'uid': M}), ('app_moderators', {'uid': M, 'perms': ['reports']})):
    okx, errx = postgrest_insert(t_name, pl, f'/rest/v1/{t_name}', 'return=minimal')
    ok(f'S2b {t_name}: обычный пользователь не назначает себя (вставка отклонена)', not okx,
       'вставка прошла' if okx else errx[:160])

# ---------- S3: чтение (GET) приложения и теста: колонки select= должны быть читаемы для роли запроса ----------
TEST_GET = re.compile(r"api\.call\(\s*'GET',\s*f?'/rest/v1/([a-z_]+)([^']*)',\s*api\.(anon|service),\s*(\w+)", re.S)


def reads():
    out = []
    for f in [os.path.join(ROOT, 'src', 'app.js')] + sorted(glob.glob(os.path.join(ROOT, 'src', 'modules', '*.js'))):
        for m in re.finditer(r"cloud\(\s*['`]([a-z_]+)((?:\?[^'`]*)?)['`]", open(f, encoding='utf-8').read()):
            head = open(f, encoding='utf-8').read()[m.end():m.end() + 200].split('body:')[0]
            if re.search(r"method:\s*'(POST|PATCH|DELETE)'", head):
                continue
            out.append(('app', os.path.basename(f), m.group(1), m.group(2), 'authenticated'))
    t = open(os.path.join(ROOT, 'test', 'rls_http_test.py'), encoding='utf-8').read()
    for m in TEST_GET.finditer(t):
        table, query, key, token = m.groups()
        if key == 'service':
            continue
        nxt = t[m.end():].split('\n', 2)
        # негативное чтение: строка после вызова — read_must_be_empty (отказ ожидается, в т.ч. по колонке)
        if len(nxt) > 1 and 'read_must_be_empty(' in nxt[1]:
            continue
        out.append(('test', 'rls_http_test.py', table, query, 'anon' if token == 'None' else 'authenticated'))
    return out


bad_reads = []
seen = set()
for src, fname, table, query, role in reads():
    sel = re.search(r'[?&]select=([^&\'`]+)', query or '')
    if not sel:
        continue                                     # без select приложение и тест не читают (проверено выше по S1/S2 для записей)
    cols = sel.group(1).split(',')
    if cols == ['*'] or '(' in sel.group(1):        # вложенные ресурсы и * разбираются отдельно
        continue
    key_ = (table, tuple(cols), role)
    if key_ in seen:
        continue
    seen.add(key_)
    problem = readable_problem(table, cols, role)
    if problem:
        bad_reads.append(f'{src}:{fname} {table}?select={sel.group(1)} ({role}) не читает: {problem}')
ok('S3 чтение: все колонки select= читаемы для роли запроса (приложение и HTTP-тест)', not bad_reads, '; '.join(bad_reads[:8]))

# ---------- R1: вставки помощника user_insert — реальный код теста ----------
import rls_http_test as H   # импорт без запуска проверок (main только под __main__)


class Recorder:
    anon = 'ANON'
    service = 'SERVICE'

    def __init__(self):
        self.calls = []

    def call(self, method, path, key, token=None, body=None, prefer=None):
        self.calls.append((method, path, prefer))
        return 201, [{'id': 1}]


H.CREATED['rows'] = []
INSERTS = [
    ('meets', {'uid': M, 't': 'R1 встреча', 'type': 'home', 'lat': 54.32, 'lng': 10.13, 'starts_at': '2030-01-02T10:00:00Z',
               'vis': 'invite', 'host': 'R1-HOST', 'nick': 'R1-NICK'}),
    ('messages', {'chat_id': CHAT, 'uid': M, 'who': 'R1', 'nick': 'R1', 't': 'R1-MSG'}),
    ('prayers', {'uid': M, 'who': 'R1', 't': 'R1-PRAYER'}),
    ('meet_invites', {'meet_id': MEET_M, 'uid': X}),
]
for table, payload in INSERTS:
    rec = Recorder()
    H.user_insert(rec, 'TOKEN', table, payload)           # тот же путь, что в run_checks
    _m, path, prefer = rec.calls[-1]
    okw, err = postgrest_insert(table, payload, path, prefer, role='authenticated', uid=M)
    ok(f'R1 user_insert {table} ({path}) проходит у пользователя', okw, err[:200])

# ---------- R2: отказ RLS отличается от отказа по правам колонок ----------
okp, errp = postgrest_insert('prayers', {'uid': L, 'who': 'подмена', 't': 'R2-SPOOF'}, '/rest/v1/prayers?select=id', 'return=representation')
ok('R2a подмена uid в молитве отклоняется политикой RLS (row-level security), не правами колонок',
   (not okp) and 'row-level security' in errp, f'получено: {errp[:200]}')
okm, errm = postgrest_insert('prayers', {'uid': L, 'who': 'подмена', 't': 'R2-SPOOF2'}, '/rest/v1/prayers', 'return=minimal')
ok('R2b тот же запрос с return=minimal отклоняется политикой RLS',
   (not okm) and 'row-level security' in errm, f'получено: {errm[:200]}')
left = pq("select count(*) from public.prayers where t like 'R2-SPOOF%';")
ok('R2c подложные молитвы не записаны', left == '0', left)

print(f'\nИТОГО {sum(res.values())} / {len(res)}')
sys.exit(0 if all(res.values()) else 1)
