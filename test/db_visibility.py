"""Видимость публикаций (017) и защита домашних групп (018) на изолированном PostgreSQL 16.
Рабочая база НЕ затрагивается. Каждая проверка — отдельная попытка: сбой одной не останавливает остальные.

Запуск:
  python3 test/db_visibility.py                       — базовый срез до 017 (ожидаются ✗: это доказательство утечки)
  SOB_017=1 python3 test/db_visibility.py             — после 017
  SOB_017=1 SOB_018=1 python3 test/db_visibility.py   — после 017 и 018
"""
import subprocess, os, json, shutil, time, sys
import pgenv
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIG = os.path.join(ROOT, 'migrations')
B = pgenv.pg_bin(); D = '/tmp/sob_pgvis'; PORT = '5498'
S17 = os.environ.get('SOB_017') == '1'; S18 = os.environ.get('SOB_018') == '1'; S21 = os.environ.get('SOB_021') == '1'
res = {}

def ok(k, cond, note=''):
    res[k] = bool(cond); print(('✓ ' if cond else '✗ ') + k + (('  — ' + str(note)[:220]) if note and not cond else ''))

def check(k, fn):
    """Одна проверка: исключение = ✗ (не останавливает прогон)."""
    try:
        cond, note = fn()
    except Exception as e:
        cond, note = False, 'исключение: ' + str(e)[:200]
    ok(k, cond, note)

def sh(cmd): return subprocess.run(cmd, shell=True, capture_output=True, text=True)
ROOT_USER = os.geteuid() == 0
def as_pg(cmd): return sh(f"su postgres -c \"{cmd}\"") if ROOT_USER else sh(cmd)
def pre(who):
    if who == 'anon': return "set role anon; set request.jwt.claim.sub=''; set request.jwt.claims='{}';\n"
    if who: return f"set role authenticated; set request.jwt.claim.sub='{who}'; set request.jwt.claims='{json.dumps({'sub': who, 'is_anonymous': False})}';\n"
    return ''
def psql(sql, who=None, stop=True):
    r = subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', 'vis', '-At', '-F', '|', '-q', '-v', 'ON_ERROR_STOP=1'],
                       input=pre(who) + sql, capture_output=True, text=True)
    if stop and r.returncode: raise RuntimeError(r.stderr.strip()[:300])
    return r.stdout.strip() if stop else (r.returncode, r.stdout.strip(), r.stderr.strip())
def denied(sql, who):
    """Попытка: True, если база отказала (ошибка доступа или 0 затронутых строк)."""
    code, out, err = psql(sql, who, stop=False)
    return code != 0 or out.strip() in ('', '0')
def su(sql): return psql(sql)
def ids(who, sql='select id from posts order by id'):
    out = psql(sql, who)
    return sorted(int(x) for x in out.split('\n') if x.strip())

# ---------- кластер ----------
as_pg(f"{B}/pg_ctl -D {D} stop -m immediate"); D = pgenv.fresh_dir(D)
if ROOT_USER: shutil.chown(D, 'postgres')
pgenv.must(as_pg(f"{B}/initdb -D {D} -A trust -U postgres -E UTF8 --locale={pgenv.LOCALE}"), 'initdb')
pgenv.must(as_pg(f"{B}/pg_ctl -D {D} -o '-p {PORT} -k /tmp -c max_connections=60' -l {D}/log start"), 'pg_ctl start', f'{D}/log'); time.sleep(2)
subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-qc', 'create database vis'], check=True)
su("""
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

O = '00000000-0000-0000-0000-0000000d0001'   # автор, открытый профиль
K = '00000000-0000-0000-0000-0000000d0002'   # автор, закрытый профиль (церковный служитель)
F = '00000000-0000-0000-0000-0000000d0003'   # одобренный подписчик O и K
W = '00000000-0000-0000-0000-0000000d0004'   # подписка K в статусе wait
X = '00000000-0000-0000-0000-0000000d0005'   # без связи
M = '00000000-0000-0000-0000-0000000d0006'   # модератор
ADM = '00000000-0000-0000-0000-0000000d0007' # администратор (app_admins)
L = '00000000-0000-0000-0000-0000000d0008'   # лидер группы
M1 = '00000000-0000-0000-0000-0000000d0009'  # участник закрытой группы (ok)
W2 = '00000000-0000-0000-0000-0000000d000a'  # заявка в закрытую группу (wait)
USERS = [O, K, F, W, X, M, ADM, L, M1, W2]
su("insert into auth.users(id,email,email_confirmed_at) values " + ','.join(f"('{u}','u{i}@x.de',now())" for i, u in enumerate(USERS)) + ";")

# ---------- миграции: 001–011, 014, 015 всегда; 017 и 018 — по флагам ----------
loaded = []
for f in sorted(os.listdir(MIG)):
    n = f[:3]
    if not (f.endswith('.sql') and n.isdigit()): continue
    if '_rollback' in f or '_verify' in f or '_precheck' in f: continue
    want = n <= '011' or n in ('014', '015') or f in ('012_open_locations.sql', '013_private_place_details.sql') or (n == '017' and S17) or (n == '018' and S18) or (n == '021' and S21)
    if not want: continue
    sql = ''.join(l for l in open(os.path.join(MIG, f), encoding='utf-8')
                  if not l.lower().startswith(('create extension if not exists http', 'create extension if not exists pg_cron')))
    r = subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', 'vis', '-q', '-v', 'ON_ERROR_STOP=1'],
                       input='set check_function_bodies=false;\n' + sql, capture_output=True, text=True)
    if r.returncode: raise SystemExit(f + ': ' + r.stderr[:400])
    loaded.append(n)
print('миграции загружены:', ', '.join(loaded), '| 017:', S17, '| 018:', S18)
su("insert into profiles(uid,name) select id,'U'||left(id::text,4) from auth.users on conflict do nothing;")

# ---------- данные ----------
vis = (lambda v: f",visibility" if S17 else '')
def vis_val(v): return f",'{v}'" if S17 else ''
su(f"insert into role_verifications(uid,role,status,note) values ('{K}','pastor','approved','тест: одобренное служение');")
su(f"update profiles set private=true, kind='pastor' where uid='{K}';")
su(f"insert into churches(name,created_by) values ('Церковь Благодать','{O}');")
ch = su("select id from churches limit 1")
def post(uid, t, v, church=None):
    cols = "uid,who,nick,kind,t,church_id" + (",visibility" if S17 else '')
    vals = f"'{uid}','Автор','a','post','{t}',{church or 'null'}" + (f",'{v}'" if S17 else '')
    return int(su(f"insert into posts({cols}) values ({vals}) returning id;"))
pO_pub = post(O, 'Открытая публикация', 'public')
pO_fol = post(O, 'Для подписчиков', 'followers')
pO_priv = post(O, 'Только для меня', 'private')
pO_church = post(O, 'Объявление церкви', 'public', ch)
pK_fol = post(K, 'Закрытый профиль, подписчикам', 'followers')
pK_pub = post(K, 'Закрытый профиль, пытаются сделать public', 'public')   # 017: триггер должен превратить в followers
# подписка на закрытый профиль создаётся как 'wait' (триггер on_follow_before, 006); одобряет владелец — ставим 'ok'
su(f"insert into follows(follower,followee) values ('{F}','{O}'),('{F}','{K}'),('{W}','{K}');")
su(f"update follows set status='ok' where follower='{F}' and followee='{K}';")
su(f"insert into app_admins(uid) values ('{ADM}'); insert into app_moderators(uid,perms) values ('{M}', array['roles']);")
su(f"insert into post_done(post_id,uid) values ({pO_fol},'{F}'),({pO_pub},'{F}');")
print('— базовая линия: что видит каждый —')

# ожидаемые наборы (после 017; до 017 ожидания те же — их нарушение и есть утечка)
EXP_G = sorted([pO_pub, pO_church])
EXP_F = sorted([pO_pub, pO_church, pO_fol, pK_pub, pK_fol])
EXP_W = sorted([pO_pub, pO_church])
EXP_X = sorted([pO_pub, pO_church])
EXP_O = sorted([pO_pub, pO_fol, pO_priv, pO_church])
EXP_K = sorted([pO_pub, pO_church, pK_pub, pK_fol])  # открытые публикации видны всем, включая закрытого автора
EXP_STAFF = sorted([pO_pub, pO_church])  # модератор/админ: по умолчанию читают только открытое — решение продукта (см. план)

check('гость видит только публичные личные и церковные публикации', lambda: (ids('anon') == EXP_G, ids('anon')))
check('подписчик (ok) видит публикации открытого и закрытого автора для подписчиков', lambda: (ids(F) == EXP_F, ids(F)))
check('ожидающий одобрения (wait) не видит публикации для подписчиков', lambda: (ids(W) == EXP_W, ids(W)))
check('не подписан: не видит публикации для подписчиков', lambda: (ids(X) == EXP_X, ids(X)))
check('автор видит все свои публикации (кроме чужих)', lambda: (ids(O) == EXP_O, ids(O)))
check('закрытый автор видит свои публикации', lambda: (ids(K) == EXP_K, ids(K)))
check('модератор не читает скрытые публикации по умолчанию (решение продукта)', lambda: (ids(M) == EXP_STAFF, ids(M)))
check('администратор не читает скрытые публикации по умолчанию (решение продукта)', lambda: (ids(ADM) == EXP_STAFF, ids(ADM)))

if S17:
    print('— 017: публикации закрытого профиля и триггеры —')
    check('запись public у закрытого профиля сохраняется как followers', lambda: (su(f"select visibility from posts where id={pK_pub}") == 'followers', su(f"select visibility from posts where id={pK_pub}")))
    check('закрытый автор не может сам сделать публикацию public', lambda: (psql(f"update posts set visibility='public' where id={pK_fol} returning visibility;", K) == 'followers', 'ожидается followers'))
    check('закрытый автор: новая public-публикация сохраняется как followers', lambda: (psql(f"insert into posts(uid,who,nick,kind,t,visibility) values ('{K}','A','a','post','новая','public') returning visibility;", K) == 'followers', 'ожидается followers'))

    print('— 017: закрытие и повторное открытие профиля —')
    check('закрытие: профиль O становится закрытым (пользователь сам)', lambda: (psql(f"update profiles set private=true where uid='{O}' returning 1;", O) == '1', 'профиль не обновился'))
    check('закрытие: ранее открытая публикация O стала followers (в той же транзакции)', lambda: (su(f"select visibility from posts where id={pO_pub}") == 'followers', su(f"select visibility from posts where id={pO_pub}")))
    check('закрытие: гость больше не видит публикацию закрытого автора', lambda: (ids('anon') == sorted([pO_church]), ids('anon')))
    check('закрытие: подписчик F по-прежнему видит публикацию для подписчиков', lambda: (pO_pub in ids(F), ids(F)))
    check('закрытие: посторонний X не видит публикацию закрытого автора', lambda: (pO_pub not in ids(X), ids(X)))
    check('повторное открытие: публикация НЕ возвращается в public автоматически', lambda: (su(f"select visibility from posts where id={pO_pub}") == 'followers', ''))
    check('повторное открытие: гость по-прежнему не видит её', lambda: (pO_pub not in ids('anon'), ids('anon')))
    check('повторное открытие: профиль O можно снова открыть (пользователь сам)', lambda: (psql(f"update profiles set private=false where uid='{O}' returning 1;", O) == '1', ''))
    check('повторное открытие: автор сам выбирает public — гость видит', lambda: (psql(f"update posts set visibility='public' where id={pO_pub} returning 1;", O) == '1' and pO_pub in ids('anon'), ids('anon')))

    print('— 017: права обновления и чужие публикации —')
    check('автор не может менять текст своей публикации (только видимость)', lambda: (denied(f"update posts set t='изменено' where id={pO_fol} returning id;", O), 'ожидается отказ'))
    check('чужой не может менять видимость публикации', lambda: (denied(f"update posts set visibility='public' where id={pO_priv} returning id;", X), 'ожидается 0 строк'))
    check('чужой не может удалить публикацию', lambda: (denied(f"delete from posts where id={pO_pub} returning id;", X), 'ожидается 0 строк'))

    print('— 017: отметки выполнения (post_done) —')
    check('нельзя отметить скрытую публикацию (проверка существования не утекает)', lambda: (denied(f"insert into post_done(post_id) values ({pO_fol}) returning post_id;", X), 'ожидается отказ'))
    check('можно отметить видимую публикацию (контроль)', lambda: (psql(f"insert into post_done(post_id) values ({pO_church}) returning 1;", X) == '1', ''))
    check('гость не видит отметки скрытой публикации', lambda: (psql(f"select count(*) from post_done where post_id={pO_fol};", 'anon') == '0', ''))
    check('подписчик видит отметки видимой публикации (контроль)', lambda: (psql(f"select count(*) from post_done where post_id={pO_fol};", F) == '1', ''))
else:
    print('— до 017: проверки утечки (✗ — это текущее состояние) —')
    check('ДО 017: гость не должен видеть публикации для подписчиков', lambda: (ids('anon') == EXP_G, ids('anon')))

if S18:
    print('— 018: закрытые группы —')
    cO = int(su(f"insert into cells(name,leader,access,about,rules,schedule,lat,lng,area) values ('Открытая группа','{L}','open','О-открытая','П-открытая','[]',54.3,10.1,'Центр') returning id;"))
    cC = int(su(f"insert into cells(name,leader,access,about,rules,schedule,lat,lng,area) values ('Закрытая группа','{L}','closed','С-закрытая','П-закрытая','[]',54.31,10.11,'Вик') returning id;"))
    # заявка создаётся как wait (триггер on_cell_member_before); лидер одобряет — ставим ok только для M1
    su(f"insert into cell_members(cell_id,uid,role) values ({cC},'{M1}','member'),({cC},'{W2}','member');")
    su(f"update cell_members set status='ok' where cell_id={cC} and uid='{M1}';")
    su(f"insert into meets(t,type,category,place_kind,lat,lng,area,host,starts_at,ends_at,vis,uid,cell_id) values ('Собрание открытой','home','cell','home',54.3,10.1,'Центр','L',now()+interval '1 day',now()+interval '1 day 2 hours','approved','{L}',{cO});")
    su(f"insert into meets(t,type,category,place_kind,lat,lng,area,host,starts_at,ends_at,vis,uid,cell_id) values ('Собрание закрытой','home','cell','home',54.31,10.11,'Вик','L',now()+interval '1 day',now()+interval '1 day 2 hours','approved','{L}',{cC});")
    check('гость не читает описание группы (колонка закрыта)', lambda: (denied("select about from cells;", 'anon'), 'ожидается отказ'))
    check('гость не читает правила группы (колонка закрыта)', lambda: (denied("select rules from cells;", 'anon'), 'ожидается отказ'))
    check('гость видит список групп по публичным колонкам', lambda: (psql("select count(*) from cells;", 'anon') == '2', psql("select count(*) from cells;", 'anon')))
    check('карточка открытой группы: описание видно, правила скрыты от гостя', lambda: (psql(f"select about||'|'||coalesce(rules,'NULL') from cell_detail({cO});", 'anon') == 'О-открытая|NULL', psql(f"select about||'|'||coalesce(rules,'NULL') from cell_detail({cO});", 'anon')))
    check('карточка закрытой группы: гость не получает ничего', lambda: (psql(f"select count(*) from cell_detail({cC});", 'anon') == '0', ''))
    check('карточка закрытой группы: участник (ok) видит правила', lambda: (psql(f"select rules from cell_detail({cC});", M1) == 'П-закрытая', ''))
    check('карточка закрытой группы: заявка (wait) не видит правила', lambda: (psql(f"select count(*) from cell_detail({cC});", W2) == '0', ''))
    check('карточка закрытой группы: лидер видит правила', lambda: (psql(f"select rules from cell_detail({cC});", L) == 'П-закрытая', ''))
    check('собрания открытой группы видны гостю', lambda: (psql("select count(*) from meets where cell_id is not null and t like 'Собрание открытой';", 'anon') == '1', ''))
    check('собрания закрытой группы не видны гостю', lambda: (psql("select count(*) from meets where t like 'Собрание закрытой';", 'anon') == '0', ''))
    check('собрания закрытой группы видны участнику', lambda: (psql("select count(*) from meets where t like 'Собрание закрытой';", M1) == '1', ''))
    check('собрания закрытой группы не видны заявке (wait)', lambda: (psql("select count(*) from meets where t like 'Собрание закрытой';", W2) == '0', ''))
    check('лидер меняет правила (grant сохранён, return не нужен)', lambda: (psql(f"update cells set rules='П-новая' where id={cC} returning 1;", L) == '1', ''))
    check('запись в cells с return=representation требует SELECT по всем колонкам — для клиента это отказ (документируем)', lambda: (denied(f"insert into cells(name,leader,access) values ('Тест','{L}','open') returning *;", L), 'ожидается отказ: клиент должен слать return=minimal'))
    check('создание группы без return работает (контроль)', lambda: (psql(f"insert into cells(name,leader,access) values ('Без возврата','{L}','open') returning 1;", L) == '1', ''))
    # 018 заменил m_read на вариант только для групп и потерял условие приглашений (005: vis<>'invite' или приглашён/автор/создатель).
    # Регрессия: закрытое по приглашению собрание без группы не должно быть видно посторонним.
    mi = int(su(f"insert into meets(t,type,category,place_kind,lat,lng,area,host,starts_at,ends_at,vis,uid,cell_id) values ('Приглашение','home','cell','home',54.32,10.12,'Центр','L',now()+interval '2 days',now()+interval '2 days 2 hours','invite','{L}',null) returning id;"))
    su(f"insert into meet_invites(meet_id,uid) values ({mi},'{X}');")
    check('приглашение: гость не видит собрание по приглашению', lambda: (psql("select count(*) from meets where t='Приглашение';", 'anon') == '0', psql("select count(*) from meets where t='Приглашение';", 'anon')))
    check('приглашение: посторонний (без приглашения) не видит собрание', lambda: (psql("select count(*) from meets where t='Приглашение';", W) == '0', psql("select count(*) from meets where t='Приглашение';", W)))
    check('приглашение: приглашённый видит собрание (контроль)', lambda: (psql("select count(*) from meets where t='Приглашение';", X) == '1', ''))
    check('приглашение: автор видит собрание (контроль)', lambda: (psql("select count(*) from meets where t='Приглашение';", L) == '1', ''))
    # 021: публичные собрания остаются видимыми; приглашения внутри группы — только приглашённым, автору и администратору
    if S21:
        su(f"insert into meets(t,type,category,place_kind,lat,lng,area,host,starts_at,ends_at,vis,uid,cell_id) values ('Публичное','home','cell','home',54.32,10.12,'Центр','L',now()+interval '2 days',now()+interval '2 days 2 hours','all','{L}',null);")
        su(f"insert into meets(t,type,category,place_kind,lat,lng,area,host,starts_at,ends_at,vis,uid,cell_id) values ('Публичное открытая','home','cell','home',54.32,10.12,'Центр','L',now()+interval '2 days',now()+interval '2 days 2 hours','all','{L}',{cO});")
        su(f"insert into meets(t,type,category,place_kind,lat,lng,area,host,starts_at,ends_at,vis,uid,cell_id) values ('Публичное закрытая','home','cell','home',54.32,10.12,'Центр','L',now()+interval '2 days',now()+interval '2 days 2 hours','all','{L}',{cC});")
        su(f"insert into meets(t,type,category,place_kind,lat,lng,area,host,starts_at,ends_at,vis,uid,cell_id) values ('Групповое по приглашению','home','cell','home',54.32,10.12,'Вик','L',now()+interval '2 days',now()+interval '2 days 2 hours','invite','{L}',{cC});")
        gi = int(su("select id from meets where t='Групповое по приглашению';"))
        su(f"insert into meet_invites(meet_id,uid) values ({gi},'{X}');")
        before_adm = su(f"select count(*) from app_admins where uid='{ADM}';")
        su(f"insert into app_admins(uid) values ('{ADM}') on conflict do nothing;")
        check('021: публичное собрание видно гостю', lambda: (psql("select count(*) from meets where t='Публичное';", 'anon') == '1', ''))
        check('021: публичное собрание видно постороннему', lambda: (psql("select count(*) from meets where t='Публичное';", W) == '1', ''))
        check('021: публичное собрание открытой группы видно гостю', lambda: (psql("select count(*) from meets where t='Публичное открытая';", 'anon') == '1', ''))
        check('021: публичное собрание закрытой группы не видно гостю', lambda: (psql("select count(*) from meets where t='Публичное закрытая';", 'anon') == '0', ''))
        check('021: публичное собрание закрытой группы видно участнику', lambda: (psql("select count(*) from meets where t='Публичное закрытая';", M1) == '1', ''))
        check('021: групповое по приглашению: обычный участник группы НЕ видит', lambda: (psql("select count(*) from meets where t='Групповое по приглашению';", M1) == '0', psql("select count(*) from meets where t='Групповое по приглашению';", M1)))
        check('021: групповое по приглашению: заявка группы не видит', lambda: (psql("select count(*) from meets where t='Групповое по приглашению';", W2) == '0', ''))
        check('021: групповое по приглашению: приглашённый видит', lambda: (psql("select count(*) from meets where t='Групповое по приглашению';", X) == '1', ''))
        check('021: групповое по приглашению: автор видит', lambda: (psql("select count(*) from meets where t='Групповое по приглашению';", L) == '1', ''))
        check('021: групповое по приглашению: администратор видит', lambda: (psql("select count(*) from meets where t='Групповое по приглашению';", ADM) == '1', ''))
        check('021: групповое по приглашению: гость не видит', lambda: (psql("select count(*) from meets where t='Групповое по приглашению';", 'anon') == '0', ''))
        if before_adm == '0':
            su(f"delete from app_admins where uid='{ADM}';")
    check('обход через RPC: cell_detail не отдаёт закрытую группу гостю', lambda: (psql(f"select count(*) from cell_detail({cC});", 'anon') == '0', ''))
    # 018: cells_map — точки на карте только для открытых групп с согласием лидера и для участников закрытой
    check('cells_map: открытая группа без согласия (loc_exact=false) гостю не отдаётся', lambda: (psql(f"select count(*) from cells_map() where id={cO};", 'anon') == '0', ''))
    check('cells_map: закрытая группа гостю не отдаётся', lambda: (psql(f"select count(*) from cells_map() where id={cC};", 'anon') == '0', ''))
    check('cells_map: закрытая группа видна участнику (ok)', lambda: (psql(f"select count(*) from cells_map() where id={cC};", M1) == '1', ''))
    check('cells_map: закрытая группа не видна заявке (wait)', lambda: (psql(f"select count(*) from cells_map() where id={cC};", W2) == '0', ''))
    psql(f"update cells set loc_exact=true where id={cO};", L)
    check('cells_map: открытая группа с согласием лидера видна гостю', lambda: (psql(f"select count(*) from cells_map() where id={cO};", 'anon') == '1', ''))
    check('cells_map не выдаёт колонки кроме id, lat, lng (about недоступен через функцию)', lambda: (denied("select about from cells_map();", 'anon'), 'ожидается отказ'))
    check('cell_detail: точка открытой группы без согласия скрыта от гостя', lambda: (psql(f"select count(*) from cell_detail({cO}) where lat is null;", 'anon') == '0', ''))
    check('my_led_cells: лидер получает ровно свои группы', lambda: (psql("select count(*) from my_led_cells();", L) == su(f"select count(*) from cells where leader='{L}';"), ''))
    check('my_led_cells: гость не имеет права вызова', lambda: (denied("select * from my_led_cells();", 'anon'), 'ожидается отказ'))

# ---------- откат: 018_rollback, затем 017_rollback; состояние должно вернуться к исходному ----------
if os.environ.get('ROLLBACK') == '1' and S17:
    print('— откат (ROLLBACK=1): 018_rollback.sql, затем 017_rollback.sql —')
    for rb in ([ '018_rollback.sql'] if S18 else []) + ['017_rollback.sql']:
        r = subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', 'vis', '-q', '-v', 'ON_ERROR_STOP=1'],
                           input=open(os.path.join(MIG, rb), encoding='utf-8').read(), capture_output=True, text=True)
        check(f'откат выполняется без ошибок: {rb}', lambda r=r: (r.returncode == 0, r.stderr[:200]))
    check('после отката гость видит все публикации, как до миграций', lambda: (
        set([pO_pub, pO_fol, pO_priv, pO_church, pK_fol, pK_pub]) <= set(ids('anon'))
        and len(ids('anon')) == int(su("select count(*) from posts;")), ids('anon')))
    check('после отката колонка visibility удалена', lambda: (psql("select count(*) from information_schema.columns where table_schema='public' and table_name='posts' and column_name='visibility';") == '0', ''))
    if S18:
        check('после отката гость читает описание группы (как до 018)', lambda: (psql("select count(*) from cells where about is not null;", 'anon') == '2', psql("select count(*) from cells where about is not null;", 'anon')))
        check('после отката собрания закрытой группы снова видны гостю (как до 018)', lambda: (psql("select count(*) from meets where t like 'Собрание закрытой';", 'anon') == '1', ''))

print('ИТОГО', sum(1 for v in res.values() if v), '/', len(res))
as_pg(f"{B}/pg_ctl -D {D} stop -m fast")
sys.exit(0 if all(res.values()) else 1)
