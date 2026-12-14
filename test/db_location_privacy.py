"""Логика местоположения «Собрания» (решение Антона 02.12.2026) — изолированная проверка на локальном PostgreSQL 16.
Рабочая база НЕ используется. Схема: миграции 001–011 (как на сервере) + 012 (+ проект 013, если есть) с заглушками Supabase,
включая права по умолчанию, как в настоящем Supabase (новые таблицы public получают grant для anon/authenticated).

Правила:
  1. Организатор всегда видит точное подтверждённое место своего собрания / ячейки.
  2. Точная точка публично — только для открытого собрания/ячейки И с явным согласием организатора (loc_exact)
     для ЛЮБОГО типа места: кафе, парк, церковь, дом, ячейка (решение Антона 02.12.2026, 15:51).
  3. Закрытое: публично только приблизительная точка (центр квадрата ~500 м).
  4. Одобренные участники видят точный адрес; ожидающие и посторонние — нет.
  5. Точные координаты и приметы места не утекают через API (таблицы, функции, резервная схема, смену доступа).
Запуск: python3 test/db_location_privacy.py
"""
import subprocess, os, sys, json, shutil, time
import pgenv
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIG = os.path.join(ROOT, 'migrations')
B = pgenv.pg_bin(); D = '/tmp/sob_pgloc'; PORT = '5499'
H = '00000000-0000-0000-0000-0000000000a1'   # организатор / лидер
G = '00000000-0000-0000-0000-0000000000b2'   # посторонний вошедший пользователь
M = '00000000-0000-0000-0000-0000000000c3'   # одобренный участник
W = '00000000-0000-0000-0000-0000000000d4'   # участник, ожидающий одобрения
res = []
def ok(k, v, note=''):
    res.append(bool(v)); print(('✓ ' if v else '✗ ') + k + (('  — ' + str(note)) if note and not v else ''))
def sh(cmd): return subprocess.run(cmd, shell=True, capture_output=True, text=True)
ROOT_USER = os.geteuid() == 0
def as_pg(cmd): return sh(f"su postgres -c \"{cmd}\"") if ROOT_USER else sh(cmd)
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
def can(sql, who):
    """True — запрос прошёл и вернул хотя бы одну строку; False — отказ прав или пусто."""
    try: return psql(sql, who) not in ('', '0')
    except RuntimeError as e:
        if 'permission denied' in str(e) or 'row-level security' in str(e): return False
        raise

as_pg(f"{B}/pg_ctl -D {D} stop -m immediate"); D = pgenv.fresh_dir(D)
if ROOT_USER: shutil.chown(D, 'postgres')
pgenv.must(as_pg(f"{B}/initdb -D {D} -A trust -U postgres -E UTF8 --locale={pgenv.LOCALE}"), 'initdb')
pgenv.must(as_pg(f"{B}/pg_ctl -D {D} -o '-p {PORT} -k /tmp' -l {D}/log start"), 'pg_ctl start', f'{D}/log'); time.sleep(2)
subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-qc', 'create database sob'], check=True)
psql("""
create role anon nologin; create role authenticated nologin; create role service_role nologin bypassrls;
grant usage on schema public to anon, authenticated, service_role;
-- как в настоящем Supabase: всё новое в public автоматически доступно ролям API (защищает только RLS и явные revoke)
alter default privileges in schema public grant all on tables to anon, authenticated, service_role;
alter default privileges in schema public grant all on functions to anon, authenticated, service_role;
alter default privileges in schema public grant all on sequences to anon, authenticated, service_role;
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
for f in sorted(os.listdir(MIG)):   # всё, что сейчас на рабочем сервере: 001–011 (как в db_security.py)
    if f[:3].isdigit() and f.endswith('.sql') and f[:3] <= '011' and '_rollback' not in f and '_verify' not in f:
        sql = ''.join(l for l in open(os.path.join(MIG, f), encoding='utf-8') if not l.lower().startswith(('create extension if not exists http', 'create extension if not exists pg_cron')))
        r = subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', 'sob', '-q', '-v', 'ON_ERROR_STOP=1'], input='set check_function_bodies=false;\n' + sql, capture_output=True, text=True)
        if r.returncode: raise SystemExit(f + ': ' + r.stderr[:400])
psql(f"insert into auth.users(id,email,email_confirmed_at) values ('{H}','h@x.de',now()),('{G}','g@x.de',now()),('{M}','m@x.de',now()),('{W}','w@x.de',now());"
     f"insert into profiles(uid,name) values ('{H}','Ведущий'),('{G}','Посторонний'),('{M}','Участник'),('{W}','Ждёт') on conflict do nothing;")
T0 = "now()+interval '1 day'"; T1 = "now()+interval '1 day 2 hours'"
EX0 = (54.33111, 10.13222)
PRE = int(psql(f"insert into meets(t,type,category,place_kind,lat,lng,area,host,starts_at,ends_at,vis) values "
               f"('До 012: открытый парк','home','cell','park',{EX0[0]},{EX0[1]},'Вик','Ведущий',{T0},{T1},'all') returning id;", H).splitlines()[-1])
pre_pub = psql(f"select lat,lng from meets where id={PRE};", 'anon')
print('   до 012 открытый парк публично:', pre_pub)
# предпроверка: в базе без нужных функций 012 должна остановиться и ничего не изменить
psql("alter function public.is_cell_staff(bigint) rename to is_cell_staff_x;")
r = subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', 'sob', '-q', '-v', 'ON_ERROR_STOP=1', '-f', os.path.join(MIG, '012_open_locations.sql')], capture_output=True, text=True)
ok('012: предпроверка останавливает миграцию на неподходящей схеме', r.returncode != 0 and 'is_cell_staff' in r.stderr, r.stderr[:200])
ok('012: после остановки ничего не изменено (нет loc_exact, нет резервной схемы)',
   psql("select count(*) from information_schema.columns where table_name='meets' and column_name='loc_exact';") == '0'
   and psql("select count(*) from pg_namespace where nspname like 'backup_20261202%';") == '0')
psql("alter function public.is_cell_staff_x(bigint) rename to is_cell_staff;")
pc = psql(open(os.path.join(MIG, '012_013_precheck.sql')).read()).splitlines()
ok('012_013_precheck.sql (только чтение) на схеме до 012: все строки true', pc and all(x.endswith('|t') for x in pc), [x for x in pc if not x.endswith('|t')])
runfile(os.path.join(MIG, '012_open_locations.sql'))
v12 = psql(open(os.path.join(MIG, '012_verify.sql')).read()).splitlines()
ok('012_verify.sql: все проверки «true»', v12 and all(x.endswith('|t') for x in v12), [x for x in v12 if not x.endswith('|t')])
ok('012: открытое собрание до 012 без согласия — публично стало квадратом',
   psql(f"select loc_exact from meets where id={PRE};") == 'f' and
   all(abs(float(a) - (int(float(a) / st) * st + st / 2)) < 1e-7 for a, st in zip(psql(f"select lat,lng from meets where id={PRE};", 'anon').split('|'), (0.0045, 0.0075))))
ok('012: точная точка этого собрания сохранена для организатора в meet_private',
   psql(f"select lat||','||lng from meet_private where meet_id={PRE};", H) == f"{EX0[0]},{EX0[1]}")
ok('012: гость не видит сохранённую точку', not can(f"select count(*) from meet_private where meet_id={PRE};", 'anon'))
P013 = os.path.join(MIG, '013_private_place_details.sql')
# собрание, опубликованное ДО 013 (приметы лежат в публичной таблице) — 013 должна их перенести
OLD = int(psql(f"insert into meets(t,type,category,place_kind,lat,lng,area,host,starts_at,ends_at,vis,place_note,place_photo) values "
               f"('Старое закрытое','home','cell','home',54.3,10.1,'Вик','Ведущий',{T0},{T1},'approved','звонок «Шмидт»','data:image/png;base64,AAAA') returning id;", H).splitlines()[-1])
OLD_OPEN = int(psql(f"insert into meets(t,type,category,place_kind,lat,lng,area,host,starts_at,ends_at,vis,place_note) values "
               f"('Старое открытое','home','cell','park',54.3,10.1,'Вик','Ведущий',{T0},{T1},'all','у фонтана') returning id;", H).splitlines()[-1])
if os.path.exists(P013):
    runfile(P013); print('схема 001–011 + 012 + проект 013 (изолированно)')
    v = psql(open(os.path.join(MIG, '013_verify.sql')).read()).splitlines()
    ok('013_verify.sql: все проверки «true»', v and all(x.endswith('|t') for x in v), v)
    ok('013: старое закрытое собрание — приметы ушли из публичной таблицы',
       psql(f"select coalesce(place_note,'')||coalesce(place_photo,'') from meets where id={OLD};", 'anon') == '')
    ok('013: старое закрытое — приметы сохранены для организатора',
       psql(f"select note||'|'||photo from meet_place_private where meet_id={OLD};", H) == 'звонок «Шмидт»|data:image/png;base64,AAAA')
    ok('013: открытое без согласия на точное место — «Ориентир» тоже закрыт (точка не публична)',
       psql(f"select coalesce(place_note,'') from meets where id={OLD_OPEN};", 'anon') == '' and
       psql(f"select note from meet_place_private where meet_id={OLD_OPEN};", H) == 'у фонтана')
    psql(f"update meets set loc_exact=true where id={OLD_OPEN};", H)
    ok('013: организатор дал согласие — «Ориентир» снова публичен', psql(f"select coalesce(place_note,'') from meets where id={OLD_OPEN};", 'anon') == 'у фонтана',
       psql(f"select coalesce(place_note,'') from meets where id={OLD_OPEN};", 'anon'))
else: print('схема 001–011 + 012 (изолированно); проекта 013 нет')

EX = (54.32333, 10.12281)   # «точное» подтверждённое место, одно для всех сценариев
def coarse(v, step): import math; return math.floor(v / step) * step + step / 2
CO = (coarse(EX[0], 0.0045), coarse(EX[1], 0.0075))
def near(a, b, eps=1e-7): return a is not None and abs(a[0] - b[0]) < eps and abs(a[1] - b[1]) < eps
def meet(t, pk, vis, lx=False):
    i = int(psql(f"insert into meets(t,type,category,place_kind,lat,lng,area,host,starts_at,ends_at,vis,loc_exact,place_note) values "
                 f"('{t}','home','cell','{pk}',{EX[0]},{EX[1]},'Вик','Ведущий',{T0},{T1},'{vis}',{str(lx).lower()},'вход со двора, 3 этаж') returning id;", H).splitlines()[-1])
    psql(f"insert into meet_private(meet_id,addr,lat,lng) values ({i},'Feldstr. 10',{EX[0]},{EX[1]});", H); return i
def pub(i, who='anon'):
    r = psql(f"select lat,lng from meets where id={i};", who)
    return tuple(map(float, r.split('|'))) if r else None   # None — запись не видна вовсе (строже квадрата)
def hidden_or_coarse(p): return p is None or near(p, CO)
def priv(i, who): return can(f"select count(*) from meet_private where meet_id={i};", who)
def join(i, who):
    return psql(f"insert into meet_reqs(meet_id,uid,name) values ({i},'{who}','x') returning status;", who).splitlines()[-1]

# ---------- собрания ----------
m_closed_home = meet('Дом по заявке', 'home', 'approved')
m_open_park = meet('Парк для всех', 'park', 'all')
m_open_home = meet('Дом для всех без согласия', 'home', 'all')
m_open_home_ok = meet('Дом для всех с согласием', 'home', 'all', lx=True)
m_open_kinds_ok = {k: meet(f'{k} для всех с согласием', k, 'all', lx=True) for k in ('cafe', 'park', 'church')}
m_open_kinds_no = {k: meet(f'{k} для всех без согласия', k, 'all') for k in ('cafe', 'church')}
m_closed_ok = meet('Закрытое с флагом согласия', 'cafe', 'approved', lx=True)
m_invite = meet('По приглашению', 'cafe', 'invite')
for i in (m_closed_home,):
    join(i, M); psql(f"update meet_reqs set status='ok' where meet_id={i} and uid='{M}';", H); join(i, W)

print('\n— правило 1: организатор видит точное место всегда')
for i, n in ((m_closed_home, 'закрытое домашнее'), (m_open_home, 'домашнее без согласия'), (m_invite, 'по приглашению'), (m_open_park, 'открытое')):
    ok(f'организатор: точное место ({n}) в meet_private', priv(i, H) and near(tuple(map(float, psql(f"select lat,lng from meet_private where meet_id={i};", H).split('|'))), EX))

print('\n— правило 2: точная точка публично только с согласием организатора — для любого типа места')
ok('открытый парк без согласия — гость видит только квадрат', near(pub(m_open_park), CO), pub(m_open_park))
for k, i in m_open_kinds_no.items():
    ok(f'открытое ({k}) без согласия — гость видит только квадрат', near(pub(i), CO), pub(i))
    ok(f'открытое ({k}) без согласия — заявка гостя ждёт одобрения (адрес не выдаётся автоматически)', join(i, G) == 'wait')
    ok(f'открытое ({k}) без согласия — организатор видит точное место', near(tuple(map(float, psql(f"select lat,lng from meet_private where meet_id={i};", H).split('|'))), EX))
for k, i in m_open_kinds_ok.items():
    ok(f'открытое ({k}) с согласием — точная точка видна гостю', near(pub(i), EX), pub(i))
ok('закрытое собрание с флагом согласия — всё равно квадрат', near(pub(m_closed_ok), CO), pub(m_closed_ok))
ok('гость не может сам включить согласие в чужом собрании',
   psql(f"update meets set loc_exact=true where id={m_open_park} returning 1;", G, stop=False) == '' and near(pub(m_open_park), CO))
psql(f"update meets set loc_exact=true where id={m_open_park};", H)
ok('организатор включил согласие у открытого парка — точная точка видна', near(pub(m_open_park), EX), pub(m_open_park))
ok('открытое домашнее без согласия — гость видит только квадрат', near(pub(m_open_home), CO))
ok('открытое домашнее с согласием — точная точка видна гостю', near(pub(m_open_home_ok), EX))
psql(f"update meets set loc_exact=false where id={m_open_home_ok};", H)
ok('согласие отозвано — публичная точка сразу становится квадратом', near(pub(m_open_home_ok), CO))

print('\n— правило 3: закрытое — публично только приблизительно')
for i, n in ((m_closed_home, 'по заявке'), (m_invite, 'по приглашению')):
    ok(f'{n}: гость и посторонний видят только квадрат (или не видят вовсе)', hidden_or_coarse(pub(i)) and hidden_or_coarse(pub(i, G)), (pub(i), pub(i, G)))
    ok(f'{n}: точного адреса нет у гостя и постороннего', not priv(i, 'anon') and not priv(i, G))
psql(f"update meets set vis='approved' where id={m_open_park};", H)
ok('открытое стало закрытым — точная точка больше не публична', near(pub(m_open_park), CO))

print('\n— правило 4: одобренные участники')
ok('одобренный участник видит точный адрес', priv(m_closed_home, M))
ok('ожидающий одобрения адрес не видит', not priv(m_closed_home, W))

print('\n— ячейки')
def cell(name, access, exact):
    i = int(psql(f"insert into cells(name,access,lat,lng,loc_exact) values ('{name}','{access}',{EX[0]},{EX[1]},{str(exact).lower()}) returning id;", H).splitlines()[-1])
    psql(f"insert into cell_private(cell_id,addr,lat,lng) values ({i},'Feldstr. 10',{EX[0]},{EX[1]});", H); return i
c_closed = cell('Закрытая', 'closed', True)
c_open_ok = cell('Открытая с согласием', 'open', True)
c_open_no = cell('Открытая без согласия', 'open', False)
for u in (M, W): psql(f"insert into cell_members(cell_id,uid) values ({c_closed},'{u}');", u)      # заявка (как в приложении)
psql(f"update cell_members set status='ok' where cell_id={c_closed} and uid='{M}';", H)             # лидер одобрил одного
print('   статусы:', psql(f"select uid,status from cell_members where cell_id={c_closed} order by uid;").replace(chr(10), '; '))
cpub = lambda i, who='anon': tuple(map(float, psql(f"select lat,lng from cells where id={i};", who).split('|')))
cpriv = lambda i, who: can(f"select count(*) from cell_private where cell_id={i};", who)
ok('закрытая ячейка: публично только квадрат, даже с флагом точности', near(cpub(c_closed), CO))
ok('закрытая ячейка: лидер видит точный адрес', cpriv(c_closed, H))
ok('закрытая ячейка: одобренный участник видит, ожидающий и посторонние — нет',
   cpriv(c_closed, M) and not cpriv(c_closed, W) and not cpriv(c_closed, G) and not cpriv(c_closed, 'anon'),
   (cpriv(c_closed, M), cpriv(c_closed, W), cpriv(c_closed, G), cpriv(c_closed, 'anon')))
ok('открытая ячейка с согласием лидера — точная точка публично', near(cpub(c_open_ok), EX))
ok('открытая ячейка без согласия — квадрат', near(cpub(c_open_no), CO))
psql(f"update cells set access='closed' where id={c_open_ok};", H)
ok('открытая ячейка стала закрытой — точная точка больше не публична', near(cpub(c_open_ok), CO))

print('\n— правило 5: утечки через API')
for i, n in ((m_closed_home, 'закрытого домашнего'), (m_invite, 'по приглашению')):
    note = psql(f"select coalesce(place_note,'') from meets where id={i};", 'anon')
    ok(f'«Ориентир» {n} собрания не виден гостю в публичной таблице', note == '', f'гость видит «{note}»')
    ok(f'«Ориентир» {n} доступен организатору', 'вход со двора' in (psql(f"select coalesce(place_note,'') from meets where id={i};", H)
       + (psql(f"select coalesce(note,'') from meet_place_private where meet_id={i};", H) if os.path.exists(P013) else '')))
    if os.path.exists(P013):
        ok(f'«Ориентир» {n}: гость и посторонний не читают закрытую таблицу примет',
           not can(f"select count(*) from meet_place_private where meet_id={i};", 'anon') and not can(f"select count(*) from meet_place_private where meet_id={i};", G))
if os.path.exists(P013):
    ok('«Ориентир» закрытого: одобренный участник видит, ожидающий — нет',
       can(f"select count(*) from meet_place_private where meet_id={m_closed_home};", M) and not can(f"select count(*) from meet_place_private where meet_id={m_closed_home};", W))
    ok('записать приметы напрямую через API нельзя (только через собрание)',
       psql(f"insert into meet_place_private(meet_id,note) values ({m_open_home},'x') returning 1;", H, stop=False) == '')
    psql(f"update meets set place_note='новая примета' where id={m_closed_home};", H)
    ok('правка «Ориентира» закрытого собрания: в публичную таблицу не попадает, у организатора обновилась',
       psql(f"select coalesce(place_note,'') from meets where id={m_closed_home};", 'anon') == '' and
       psql(f"select note from meet_place_private where meet_id={m_closed_home};", H) == 'новая примета')
ok('посторонний не может изменить чужую точку или адрес',
   psql(f"update meet_private set lat=0 where meet_id={m_closed_home} returning 1;", G, stop=False) == '' and
   psql(f"update cells set lat=0 where id={c_closed} returning 1;", G, stop=False) == '')
for sch in ('backup_20261202_012', 'backup_20261202'):
    ok(f'резервная схема {sch} закрыта для гостя и пользователей',
       not can(f"select count(*) from {sch}.meets{'' if sch.endswith('012') else '_place'};", 'anon') and not can(f"select count(*) from {sch}.meets{'' if sch.endswith('012') else '_place'};", G))
nolrs = psql("select c.relname from pg_class c join pg_namespace n on n.oid=c.relnamespace where n.nspname='public' and c.relkind='r' and not c.relrowsecurity;")
ok('все таблицы public под RLS', nolrs == '', nolrs)
# Storage: приватный бакет evidence (миграции 001–011) — гость не читает объекты ни списком, ни по имени
psql("insert into storage.objects(bucket_id,name,owner) values ('evidence','x/1.png','" + H + "');")
ok('Storage: бакет evidence закрытый', psql("select coalesce(bool_or(public),false) from storage.buckets where id='evidence';") == 'f')
ok('Storage: гость не видит объекты evidence', not can("select count(*) from storage.objects where bucket_id='evidence';", 'anon'))
ok('Storage: посторонний пользователь не видит чужие объекты evidence', not can("select count(*) from storage.objects where bucket_id='evidence';", G))
ok('Storage: публичных бакетов нет', psql("select count(*) from storage.buckets where public;") == '0')
ok('фото места не хранится в Storage (data URL в таблице, закрыто 013)',
   psql("select count(*) from storage.buckets where id ilike '%place%' or id ilike '%photo%';") == '0')
# функции с правами владельца, которые читают закрытые таблицы, не должны отдавать строки или числа наружу
leaky = psql("""select p.proname||':'||format_type(p.prorettype,null) from pg_proc p join pg_namespace n on n.oid=p.pronamespace
  where n.nspname='public' and p.prosecdef and p.prosrc ~* '(meet_private|cell_private)'
    and format_type(p.prorettype,null) not in ('boolean','trigger','void');""")
ok('ни одна функция с правами владельца не возвращает данные закрытых таблиц', leaky == '', leaky)
ok('в meets и cells нет столбцов с адресом (адрес только в закрытых таблицах)',
   psql("select count(*) from information_schema.columns where table_schema='public' and table_name in ('meets','cells') and column_name in ('addr','address','street');") == '0')

if os.path.exists(P013):
    runfile(os.path.join(MIG, '013_rollback.sql'))
    ok('откат 013: приметы не возвращаются в публичную таблицу (без отдельного решения)',
       psql(f"select coalesce(place_note,'') from meets where id={OLD};", 'anon') == '' and
       psql(f"select note from meet_place_private where meet_id={OLD};", H) == 'звонок «Шмидт»')
    runfile(os.path.join(MIG, '012_rollback.sql'))   # полный откат: сначала 013, потом 012
    ok('полный откат 013 → 012: закрытое собрание публично в квадрате, приметы и адрес не публичны',
       hidden_or_coarse(pub(m_closed_home)) and not priv(m_closed_home, 'anon') and
       psql(f"select coalesce(place_note,'') from meets where id={m_closed_home};", 'anon') == '' and
       not can(f"select count(*) from meet_place_private where meet_id={m_closed_home};", 'anon'))
    ok('после полного отката организатор по-прежнему видит точный адрес', priv(m_closed_home, H))
    exact_pub = [i for i in [m_open_park, m_open_home_ok, *m_open_kinds_ok.values()] if near(pub(i), EX)]
    ok('полный откат: ни одной точной точки публично (в том числе у собраний с согласием)', exact_pub == [], exact_pub)
    ok('полный откат: открытые без согласия не выдают адрес гостю автоматически', join(m_open_kinds_ok['cafe'], W) == 'wait')
    ok('полный откат: адреса ячеек сохранены, видит лидер, не видят гость и посторонний',
       cpriv(c_open_no, H) and not cpriv(c_open_no, 'anon') and not cpriv(c_open_no, G) and cpriv(c_closed, M))
    ok('полный откат: ячейки публично только квадратом', near(cpub(c_open_no), CO) and near(cpub(c_closed), CO))
    r = subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', 'sob', '-q', '-v', 'ON_ERROR_STOP=1', '-f', os.path.join(MIG, '012_open_locations.sql')], capture_output=True, text=True)
    ok('повторное 012 без переименования старой копии — останавливается, копию не затирает', r.returncode != 0 and 'уже есть' in r.stderr, r.stderr[:200])
    psql("alter schema backup_20261202_012 rename to backup_20261202_012_old; alter schema backup_20261202 rename to backup_20261202_old;")
    runfile(os.path.join(MIG, '012_open_locations.sql')); runfile(P013)
    psql(f"update meets set vis='all', loc_exact=true where id={m_open_park};", H)   # выше его сделали закрытым
    ok('после повторного 012: согласие снова открывает подтверждённую точку', near(pub(m_open_park), EX), pub(m_open_park))
    pc2 = psql(open(os.path.join(MIG, '012_013_precheck.sql')).read()).splitlines()
    ok('precheck после применения сообщает «012 уже применена» (false)', any(x.startswith('012 ещё не применена') and x.endswith('|f') for x in pc2))
    ok('012 и 013 применяются повторно после отката', psql("select count(*) from pg_trigger where tgname in ('meet_place_guard','cell_geo_guard');") == '2')
ex = subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', 'sob', '-At', '-v', 'ON_ERROR_STOP=1', '-f', os.path.join(MIG, '012_013_backup_export.sql')], capture_output=True, text=True)
ok('резервная выгрузка 012_013_backup_export.sql выполняется и ничего не меняет', ex.returncode == 0 and ex.stdout.count('[') >= 5, ex.stderr[:200])
as_pg(f"{B}/pg_ctl -D {D} stop -m fast")
print(f'\nИТОГО {sum(res)} / {len(res)}'); sys.exit(0 if all(res) else 1)
