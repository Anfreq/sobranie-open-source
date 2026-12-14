"""Изолированная проверка миграции 012 и её отката на локальном PostgreSQL 16 (без доступа к настоящей базе).
Схема: миграции 001–008 (как сейчас на сервере для собраний и ячеек) + заглушки Supabase (роли, auth.uid()).
Сценарии: поведение текущей основной версии до и после 012, новая версия, откат.
Запуск: python3 test/db_012_compat.py   (нужен локальный postgres; кластер создаётся во временной папке)"""
import subprocess, os, sys, json, shutil, time
import pgenv
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIG = os.path.join(ROOT, 'migrations')
B = pgenv.pg_bin(); D = '/tmp/sob_pg012'; PORT = '5498'
H = '00000000-0000-0000-0000-0000000000a1'; G = '00000000-0000-0000-0000-0000000000b2'; M = '00000000-0000-0000-0000-0000000000c3'
res = {}
def ok(k, v, note=''):
    res[k] = bool(v); print(('✓ ' if v else '✗ ') + k + (('  — ' + note) if note and not v else ''))
def sh(cmd): return subprocess.run(cmd, shell=True, capture_output=True, text=True)
ROOT_USER = os.geteuid() == 0
def as_pg(cmd):
    # под root (песочница) — от имени postgres; в GitHub Actions (обычный пользователь) — от текущего пользователя
    return sh(f"su postgres -c \"{cmd}\"") if ROOT_USER else sh(cmd)
def psql(sql, who=None, stop=True):
    pre = ''
    if who == 'anon': pre = "set role anon; set request.jwt.claim.sub=''; set request.jwt.claims='{}';\n"
    elif who: pre = f"set role authenticated; set request.jwt.claim.sub='{who}'; set request.jwt.claims='{json.dumps({'sub': who, 'is_anonymous': False})}';\n"
    r = subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', 'sob', '-At', '-F', '|', '-q'] + (['-v', 'ON_ERROR_STOP=1'] if stop else []),
                       input=pre + sql, capture_output=True, text=True)
    if stop and r.returncode: raise RuntimeError(r.stderr.strip()[:400])
    return r.stdout.strip()
def runfile(f):
    r = subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', 'sob', '-q', '-v', 'ON_ERROR_STOP=1', '-f', f], capture_output=True, text=True)
    if r.returncode: raise RuntimeError(f + ': ' + r.stderr.strip()[:400])
    return r.stderr

# ---------- кластер ----------
as_pg(f"{B}/pg_ctl -D {D} stop -m immediate"); D = pgenv.fresh_dir(D)
if ROOT_USER: shutil.chown(D, 'postgres')
pgenv.must(as_pg(f"{B}/initdb -D {D} -A trust -U postgres -E UTF8 --locale={pgenv.LOCALE}"), 'initdb')
pgenv.must(as_pg(f"{B}/pg_ctl -D {D} -o '-p {PORT} -k /tmp' -l {D}/log start"), 'pg_ctl start', f'{D}/log'); time.sleep(2)
subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-qc', 'create database sob'], check=True)
STUBS = """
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
"""
psql(STUBS)
for n in ['001', '002', '003', '004', '005', '006', '007', '008']:
    runfile([os.path.join(MIG, f) for f in sorted(os.listdir(MIG)) if f.startswith(n + '_')][0])
psql(f"insert into auth.users(id,email,email_confirmed_at) values ('{H}','h@x.de',now()),('{G}','g@x.de',now()),('{M}','m@x.de',now());"
     f"insert into profiles(uid,name) values ('{H}','Ведущий'),('{G}','Гость'),('{M}','Участник') on conflict do nothing;")
print('схема 001–008 загружена (как на сервере сейчас для собраний и ячеек)')

T0 = "now()+interval '1 day'"; T1 = "now()+interval '1 day 2 hours'"
def ins_meet(t, pk, vis, lat, lng, extra=''):
    cols = "t,type,category,place_kind,lat,lng,area,host,starts_at,ends_at,vis" + (',' + extra.split('=')[0] if extra else '')
    vals = f"'{t}','home','cell','{pk}',{lat},{lng},'Вик','Ведущий',{T0},{T1},'{vis}'" + (',' + extra.split('=')[1] if extra else '')
    i = psql(f"insert into meets({cols}) values ({vals}) returning id;", H).splitlines()[-1]
    psql(f"insert into meet_private(meet_id,addr,lat,lng) values ({i},'Адрес {t}',{lat}5,{lng}5);", H)
    return int(i)
def snap():
    return psql("select id,lat,lng,vis,place_kind from meets order by id;") + '\n' + psql("select id,lat,lng,access from cells order by id;") + '\n' + psql("select meet_id,addr,lat,lng from meet_private order by meet_id;")
def sees(mid, who):
    try: return psql(f"select count(*) from meet_private where meet_id={mid};", who) == '1'
    except RuntimeError as e:
        if 'permission denied' in str(e): return False
        raise
def req_status(mid, who):
    try: s = psql(f"insert into meet_reqs(meet_id,uid,name) values ({mid},'{who}','x') returning status;", who).splitlines()[-1]
    except RuntimeError as e: return 'error: ' + str(e)[:80]
    psql(f"delete from meet_reqs where meet_id={mid} and uid='{who}';"); return s
def pub(mid): return tuple(map(float, psql(f"select lat,lng from meets where id={mid};").split('|')))

# ---------- A: сейчас (008), действия основной версии ----------
m_open = ins_meet('Кафе открыто', 'cafe', 'all', 54.32001, 10.13001)          # основная версия: открытое не дома — точно
m_home_all = ins_meet('Дом для всех (старое)', 'home', 'all', 54.33012, 10.15012)
m_home_ap = ins_meet('Дом по заявке', 'home', 'approved', 54.33112, 10.15112)
m_park_ap = ins_meet('Парк по заявке', 'park', 'approved', 54.31001, 10.12001)
c_open = psql("insert into cells(name,access,lat,lng) values ('Открытая ячейка','open',54.3355,10.1311) returning id;", H).splitlines()[-1]
c_closed = psql("insert into cells(name,access,lat,lng) values ('Закрытая ячейка','closed',54.3366,10.1322) returning id;", H).splitlines()[-1]
A = {m: (sees(m, G), req_status(m, G), pub(m)) for m in (m_open, m_home_all, m_home_ap, m_park_ap)}
anon_open_A = sees(m_open, 'anon')
S0 = snap()
R0 = psql("select count(*) from meets;") + '|' + psql("select count(*) from meet_reqs;") + '|' + psql("select count(*) from cells;")
ADDR0 = psql("select meet_id,addr from meet_private where addr is not null order by 1;")
print('до 012:', {k: v[:2] for k, v in A.items()}, 'гость видит адрес открытого:', anon_open_A)

# ---------- B: применяем 012 ----------
runfile(os.path.join(MIG, '012_open_locations.sql'))
ok('012 применяется без ошибок', True)
v = psql(open(os.path.join(MIG, '012_verify.sql')).read()).splitlines()
ok('012_verify.sql: все проверки «true»', v and all(x.endswith('|t') for x in v), str(v))
# Логика 012 изменена решением Антона 02.12.2026 15:51: согласие на публичную точную точку обязательно для ЛЮБОГО
# типа места. Прежняя проверка «012 не меняет ни одной строки / старые собрания ведут себя как раньше» устарела —
# заменена проверкой новой утверждённой логики: данные не теряются, точное публично только с согласием.
def rows(): return psql("select count(*) from meets;") + '|' + psql("select count(*) from meet_reqs;") + '|' + psql("select count(*) from cells;")
ok('012: ни одна строка не удалена и не добавлена (собрания, заявки, ячейки)', rows() == R0, f'{R0} → {rows()}')
ok('012: адреса в meet_private не изменены', psql("select meet_id,addr from meet_private where addr is not null order by 1;") == ADDR0)
ok('012: закрытые собрания — публичная точка не изменилась', all(pub(m) == A[m][2] for m in (m_home_all, m_home_ap, m_park_ap)))
ok('резервная копия: таблицы и определения функций в backup_20261202_012',
   psql("select (select count(*) from backup_20261202_012.meets)=(select count(*) from meets) and (select count(*) from backup_20261202_012.meet_private)=(select count(*) from meet_private) and (select count(*) from backup_20261202_012.functions_def)=5;") == 't')
ok('резервная копия закрыта от приложения (anon/authenticated)', 'permission denied' in subprocess.run(['psql','-h','/tmp','-p',PORT,'-U','postgres','-d','sob','-At'], input="set role authenticated; select count(*) from backup_20261202_012.meets;", capture_output=True, text=True).stderr)
ok('старое открытое кафе (без согласия) — публично стало приблизительным (центр квадрата)',
   psql(f"select lat=coarse_lat(lat) and lng=coarse_lng(lng) from meets where id={m_open};") == 't' and pub(m_open) != A[m_open][2])
ok('старое открытое кафе — организатор видит прежнюю точную точку и адрес', sees(m_open, H) and psql(f"select addr from meet_private where meet_id={m_open};", H) == 'Адрес Кафе открыто')
ok('старое открытое кафе без согласия — гость адрес не видит, заявка ждёт одобрения', not sees(m_open, 'anon') and not sees(m_open, G) and req_status(m_open, G) == 'wait')
ok('старое «дома для всех» без согласия — остаётся закрытым', not sees(m_home_all, G) and req_status(m_home_all, G) == 'wait')
ok('гость не видит адрес домашнего/закрытого', not sees(m_home_all, 'anon') and not sees(m_home_ap, 'anon') and not sees(m_park_ap, 'anon'))
psql(f"update meets set loc_exact=true where id={m_open};", H)
EXP = tuple(map(float, psql(f"select lat,lng from meet_private where meet_id={m_open};").split('|')))   # подтверждённая точка организатора
ok('организатор дал согласие старому кафе — публична его подтверждённая точка из meet_private, запись сразу',
   pub(m_open) == EXP and sees(m_open, 'anon') and req_status(m_open, G) == 'ok', f'{pub(m_open)} vs {EXP}')

# основная версия после 012 (её запросы без loc_exact): открытые теперь приблизительно, пока организатор не даст согласие
n_home_ap = ins_meet('Основная: дом по заявке', 'home', 'approved', 54.34001, 10.16001)
n_home_all = ins_meet('Основная: дом для всех', 'home', 'all', 54.34101, 10.16101)
n_cafe = ins_meet('Основная: кафе для всех', 'cafe', 'all', 54.34201, 10.16201)
ok('основная версия: домашнее «по заявке» — точка огрублена, заявка ждёт', pub(n_home_ap) != (54.34001, 10.16001) and req_status(n_home_ap, G) == 'wait' and not sees(n_home_ap, G))
ok('основная версия: домашнее «для всех» — огрублено (без согласия)', pub(n_home_all) != (54.34101, 10.16101) and req_status(n_home_all, G) == 'wait' and not sees(n_home_all, G))
ok('основная версия: кафе «для всех» без согласия — огрублено, заявка ждёт (новое правило)', pub(n_cafe) != (54.34201, 10.16201) and req_status(n_cafe, G) == 'wait' and not sees(n_cafe, G))
mc = psql("insert into cells(name,access,lat,lng) values ('Основная: закрытая','closed',54.3377,10.1333) returning id;", H).splitlines()[-1]
ok('основная версия: закрытая ячейка — точка огрублена', psql(f"select lat<>54.3377 from cells where id={mc};") == 't')
psql(f"update cells set access='closed', loc_exact=true where id={mc};", H)
ok('закрытая ячейка огрубляется даже с флагом точности', psql(f"select lat<>54.3377 from cells where id={mc};") == 't')

# новая версия (test) — с флажком согласия
x_home = ins_meet('Новая: дом открыто с согласием', 'home', 'all', 54.35001, 10.17001, 'loc_exact=true')
ok('новая версия: открытое домашнее с согласием — точная точка', pub(x_home) == (54.35001, 10.17001))
ok('новая версия: адрес виден всем (и гостям), запись сразу', sees(x_home, G) and sees(x_home, 'anon') and req_status(x_home, G) == 'ok')
x_church = ins_meet('Новая: церковь с согласием', 'church', 'all', 54.35201, 10.17201, 'loc_exact=true')
ok('новая версия: церковь с согласием — точная точка', pub(x_church) == (54.35201, 10.17201))
x_cl = ins_meet('Новая: закрытое', 'park', 'approved', 54.35101, 10.17101)
ok('новая версия: закрытое — точка огрублена, адрес только одобренным', pub(x_cl) != (54.35101, 10.17101) and not sees(x_cl, G))
psql(f"insert into meet_reqs(meet_id,uid,name) values ({x_cl},'{M}','m');", M); psql(f"update meet_reqs set status='ok' where meet_id={x_cl} and uid='{M}';", H)
ok('закрытое: одобренный участник видит точный адрес', sees(x_cl, M))
psql(f"update meets set vis='all', loc_exact=true where id={m_home_ap};", H)
ok('ведущий открыл старое домашнее с согласием — адрес виден, запись сразу', sees(m_home_ap, G) and req_status(m_home_ap, G) == 'ok')
psql(f"update meets set vis='approved', loc_exact=false where id={m_home_ap};", H)
ok('после закрытия обратно — снова огрублено', pub(m_home_ap) == A[m_home_ap][2])
mo = psql("insert into cells(name,access,lat,lng) values ('Основная: открытая','open',54.3399,10.1355) returning id;", H).splitlines()[-1]
ok('открытая ячейка без согласия — огрублена', psql(f"select lat<>54.3399 from cells where id={mo};") == 't')
xc_open = psql("insert into cells(name,access,lat,lng,loc_exact) values ('Новая: открытая','open',54.3388,10.1344,true) returning id;", H).splitlines()[-1]
ok('новая версия: открытая ячейка с согласием лидера — точная точка', psql(f"select lat=54.3388 and lng=10.1344 from cells where id={xc_open};") == 't')
psql(f"insert into cell_private(cell_id,addr,lat,lng) values ({xc_open},'Feldstr. 10',54.3388,10.1344),({c_closed},'Тайный адрес',54.3366,10.1322);", H)
ok('cell_private: адрес открытой ячейки с согласием видят все, закрытой — нет',
   psql(f"select count(*) from cell_private where cell_id={xc_open};", 'anon') == '1' and psql(f"select count(*) from cell_private where cell_id={c_closed};", G) == '0')
ok('cell_private: подавший заявку (ещё не одобрен) адрес закрытой не видит', (psql(f"insert into cell_members(cell_id,uid) values ({c_closed},'{M}');", M) or True) and psql(f"select count(*) from cell_private where cell_id={c_closed};", M) == '0')
psql(f"update cell_members set status='ok' where cell_id={c_closed} and uid='{M}';", H)
ok('cell_private: участник закрытой ячейки видит адрес', psql(f"select count(*) from cell_private where cell_id={c_closed};", M) == '1')
e = subprocess.run(['psql','-h','/tmp','-p',PORT,'-U','postgres','-d','sob','-At'], input=f"set role authenticated; set request.jwt.claim.sub='{G}'; set request.jwt.claims='{{\"sub\":\"{G}\"}}'; insert into cell_private(cell_id,addr) values ({c_open},'чужой');", capture_output=True, text=True)
ok('cell_private: чужой не может записать адрес ячейки', 'row-level security' in e.stderr or 'violates' in e.stderr)

# ---------- C: откат (не должен возвращать утечку) ----------
rows_before = psql("select count(*) from meets;") + '|' + psql("select count(*) from meet_private;") + '|' + psql("select count(*) from cells;")
runfile(os.path.join(MIG, '012_rollback.sql'))
ok('откат применяется без ошибок', True)
ok('откат: ни одна строка не удалена', rows_before == psql("select count(*) from meets;") + '|' + psql("select count(*) from meet_private;") + '|' + psql("select count(*) from cells;"))
ok('откат: адреса ячеек сохранены, видят лидер и участник, не видит гость',
   psql(f"select count(*) from cell_private where cell_id={c_closed};", M) == '1' and psql(f"select count(*) from cell_private where cell_id={xc_open};", H) == '1'
   and psql(f"select count(*) from cell_private where cell_id={xc_open};", 'anon') == '0')
ok('откат: ни одной точной точки публично (собрания и ячейки)',
   pub(x_home) != (54.35001, 10.17001) and pub(x_church) != (54.35201, 10.17201) and pub(m_open) != A[m_open][2]
   and psql(f"select lat<>54.3388 from cells where id={xc_open};") == 't')
ok('откат: адрес открытых не выдаётся гостю и автоматически по заявке', not sees(x_home, 'anon') and not sees(x_home, G) and req_status(x_church, G) == 'wait')
ok('откат: организатор видит свои адреса', sees(x_home, H) and sees(m_open, H))
ok('откат: закрытые собрания — как до 012', all(pub(m) == A[m][2] for m in (m_home_all, m_park_ap)))
psql("alter schema backup_20261202_012 rename to backup_20261202_012_old;")
ok('после отката 012 можно применить снова (старая копия переименована)', runfile(os.path.join(MIG, '012_open_locations.sql')) is not None)
as_pg(f"{B}/pg_ctl -D {D} stop -m fast")
print('ИТОГО', sum(res.values()), '/', len(res))
