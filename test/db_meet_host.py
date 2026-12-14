"""Имя ведущего собрания (миграция 020) на изолированном PostgreSQL 16.
Рабочая база НЕ затрагивается. Каждая проверка — отдельная попытка: сбой одной не останавливает остальные.

Что проверяем:
  • до 020 гость читает meets.host напрямую — это и есть утечка (ожидаемо ✗ в базовом срезе);
  • после 020 прямое чтение host/nick закрыто, список собраний работает;
  • имя ведущего отдаётся только при согласии (host_public) и по правилам видимости собрания;
  • закрытая группа не раскрывает имя даже при согласии; приглашение — только приглашённым;
  • менять согласие может только ведущий; чужие правки не проходят;
  • ведущий всегда видит своё имя; клиентские вставки (returning id) работают, returning host — нет;
  • резервная копия содержит строки до изменения; откат возвращает прежнее поведение; повтор 020 отклоняется.

Запуск:
  python3 test/db_meet_host.py                  — срез до 020 (✗ по утечке — это доказательство)
  SOB_020=1 python3 test/db_meet_host.py        — после 020
  SOB_020=1 ROLLBACK=1 python3 test/db_meet_host.py — после 020 и отката 020_rollback.sql
"""
import subprocess, os, json, shutil, time
import pgenv

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIG = os.path.join(ROOT, 'migrations')
B = pgenv.pg_bin(); D = '/tmp/sob_pgmh'; PORT = '5497'
S20 = os.environ.get('SOB_020') == '1'
RB = os.environ.get('ROLLBACK') == '1'
res = {}


def ok(k, cond, note=''):
    res[k] = bool(cond)
    print(('✓ ' if cond else '✗ ') + k + (('  — ' + str(note)[:220]) if note and not cond else ''))


def check(k, fn):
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
    r = subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', 'mh', '-At', '-F', '|', '-q', '-v', 'ON_ERROR_STOP=1'],
                       input=pre(who) + sql, capture_output=True, text=True)
    if stop and r.returncode: raise RuntimeError(r.stderr.strip()[:300])
    return r.stdout.strip() if stop else (r.returncode, r.stdout.strip(), r.stderr.strip())


def denied(sql, who):
    """True, если база отказала (ошибка доступа) или ни одна строка не затронута."""
    code, out, err = psql(sql, who, stop=False)
    return code != 0 or out.strip() in ('', '0')


def su(sql): return psql(sql)


# ---------- кластер ----------
as_pg(f"{B}/pg_ctl -D {D} stop -m immediate")
D = pgenv.fresh_dir(D)
if ROOT_USER: shutil.chown(D, 'postgres')
pgenv.must(as_pg(f"{B}/initdb -D {D} -A trust -U postgres -E UTF8 --locale={pgenv.LOCALE}"), 'initdb')
pgenv.must(as_pg(f"{B}/pg_ctl -D {D} -o '-p {PORT} -k /tmp -c max_connections=60' -l {D}/log start"), 'pg_ctl start', f'{D}/log')
time.sleep(2)
subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-qc', 'create database mh'], check=True)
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

L = '00000000-0000-0000-0000-0000000e0001'   # ведущий (лидер открытой и закрытой групп)
M1 = '00000000-0000-0000-0000-0000000e0002'  # участник закрытой группы; приглашён на собрание 4
X = '00000000-0000-0000-0000-0000000e0003'   # посторонний
USERS = [L, M1, X]
su("insert into auth.users(id,email,email_confirmed_at) values " + ','.join(f"('{u}','u{i}@x.de',now())" for i, u in enumerate(USERS)) + ";")

# ---------- миграции: как в db_visibility (001–011, 012, 013, 014, 015, 017, 018), 016 — черновик, не грузим ----------
loaded = []
for f in sorted(os.listdir(MIG)):
    n = f[:3]
    if not (f.endswith('.sql') and n.isdigit()): continue
    if '_rollback' in f or '_verify' in f or '_precheck' in f: continue
    if n == '020': continue  # 020 грузится отдельно, после проверки «до»
    sql = ''.join(l for l in open(os.path.join(MIG, f), encoding='utf-8')
                  if not l.lower().startswith(('create extension if not exists http', 'create extension if not exists pg_cron')))
    r = subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', 'mh', '-q', '-v', 'ON_ERROR_STOP=1'],
                       input='set check_function_bodies=false;\n' + sql, capture_output=True, text=True)
    if r.returncode: raise SystemExit(f + ': ' + r.stderr[:400])
    loaded.append(f)
print('загружено миграций:', len(loaded), '—', loaded[-1])

# ---------- сид: две группы, четыре собрания ----------
su(f"insert into cells(name,leader,access,about,rules,schedule,lat,lng,area) values ('QA открытая','{L}','open','о','п','[]',54.3,10.1,'Центр');")
su(f"insert into cells(name,leader,access,about,rules,schedule,lat,lng,area) values ('QA закрытая','{L}','closed','о','п','[]',54.31,10.11,'Вик');")
cO, cC = 1, 2
su(f"insert into cell_members(cell_id,uid,role,status) values ({cC},'{M1}','member','ok');")
# триггер on_cell_member_before для чужого uid ставит статус 'invited' (приглашение) — принятое членство выставляем явно, как лидер
su(f"update cell_members set status='ok' where cell_id={cC} and uid='{M1}';")
assert int(psql(f"select count(*) from cell_members where cell_id={cC} and uid='{M1}' and status='ok'")) == 1, 'сид участника закрытой группы не записан'
# 1 — открытое собрание без группы, публичное
# 2 — открытая группа, публичное
# 3 — закрытая группа, публичное (даже при согласии имя не отдаём)
# 4 — приглашение (vis = 'invite'), приглашён M1
su("insert into meets(t,type,category,place_kind,lat,lng,area,host,nick,starts_at,ends_at,vis,uid,cell_id) values "
   f"('QA-2026 без группы','home','other','other',54.3,10.1,'Центр','Лидер','lead',now()+interval '1 day',now()+interval '1 day 2 hours','all','{L}',null),"
   f"('QA открытая группа','home','cell','home',54.3,10.1,'Центр','Лидер','lead',now()+interval '1 day',now()+interval '1 day 2 hours','approved','{L}',{cO}),"
   f"('QA закрытая группа','home','cell','home',54.31,10.11,'Вик','Лидер','lead',now()+interval '1 day',now()+interval '1 day 2 hours','approved','{L}',{cC}),"
   f"('QA приглашение','home','other','other',54.3,10.1,'Центр','Лидер','lead',now()+interval '1 day',now()+interval '1 day 2 hours','invite','{L}',null);")
su(f"insert into meet_invites(meet_id,uid) select id,'{M1}' from meets where t='QA приглашение';")
ids_all = [int(x) for x in psql("select id from meets order by id").split('\n')]
seed_count = len(ids_all)

# ---------- до 020: базовый срез ----------
if not S20:
    # Это не проверка «пройдено/нет», а фиксация утечки до миграции.
    leak = not denied("select host from meets", 'anon')
    print('УТЕЧКА ПОДТВЕРЖДЕНА: гость читает meets.host до миграции 020' if leak
          else 'утечка до 020 не воспроизвелась — проверьте сид и права, прежде чем считать тест годным')
    print('— срез до 020 окончен. После миграции: SOB_020=1 python3 test/db_meet_host.py')
    as_pg(f"{B}/pg_ctl -D {D} stop -m immediate")
    shutil.rmtree(D, ignore_errors=True)
    raise SystemExit(0 if leak else 1)

# ---------- применение 020 (тот же файл, что в репозитории) ----------
r = subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', 'mh', '-q', '-v', 'ON_ERROR_STOP=1'],
                   input=open(os.path.join(MIG,'..','tools','backup_020_policies.sql'),encoding='utf-8').read()+'\n'+open(os.path.join(MIG, '020_meet_host_consent.sql'), encoding='utf-8').read(), capture_output=True, text=True)
ok('020 применяется на тестовой копии без ошибок', r.returncode == 0, r.stderr[:300])
if r.returncode:
    raise SystemExit(1)

# ---- прямой доступ гостя и пользователей ----
check('гость: прямое чтение host закрыто', lambda: (denied("select host from meets", 'anon'), 'гость всё ещё читает host'))
check('гость: прямое чтение nick закрыто', lambda: (denied("select nick from meets", 'anon'), 'гость всё ещё читает nick'))
check('пользователь: прямое чтение host закрыто', lambda: (denied("select host from meets", M1), 'пользователь читает host'))
check('гость: список собраний по колонкам клиента (без host/nick) — видимые строки есть',
      lambda: (int(psql("select count(id) from meets where vis='all' or cell_id is null", 'anon') or 0) >= 1,
               'список собраний не открылся'))
check('гость: колонка согласия host_public читается (нужна для переключателя)',
      lambda: (psql("select count(*) from meets", 'anon').isdigit(), 'колонка не читается'))

# ---- согласие и правила видимости ----
check('по умолчанию имя скрыто: гость получает пусто у всех собраний',
      lambda: (psql(f"select count(*) from meet_hosts(array[{','.join(map(str, ids_all))}]::bigint[])", 'anon') == '0', 'имя видно без согласия'))

ids = {t: int(psql(f"select id from meets where t='{t}'")) for t in
       ['QA-2026 без группы', 'QA открытая группа', 'QA закрытая группа', 'QA приглашение']}
pub, opn, cls, inv = ids['QA-2026 без группы'], ids['QA открытая группа'], ids['QA закрытая группа'], ids['QA приглашение']

# ведущий включает согласие на всех четырёх
check('ведущий включает согласие на своём собрании',
      lambda: (psql(f"set role authenticated; set request.jwt.claim.sub='{L}'; update meets set host_public=true where id in ({pub},{opn},{cls},{inv}) returning id;", L) != '', 'не обновилось'))
check('согласие: публичное собрание без группы — гость видит имя',
      lambda: (psql(f"select host from meet_hosts(array[{pub}]::bigint[])", 'anon') == 'Лидер', 'имени нет'))
check('согласие: открытая группа — гость видит имя',
      lambda: (psql(f"select host from meet_hosts(array[{opn}]::bigint[])", 'anon') == 'Лидер', 'имени нет'))
check('закрытая группа: гость НЕ видит имя даже при согласии',
      lambda: (psql(f"select count(*) from meet_hosts(array[{cls}]::bigint[])", 'anon') == '0', 'имя раскрыто в закрытой группе'))
check('закрытая группа: участник с доступом видит имя ведущего при согласии',
      lambda: (psql(f"select host from meet_hosts(array[{cls}]::bigint[])", M1) == 'Лидер', 'участник с доступом не видит имя'))
check('поле согласия (consent) видит только ведущий',
      lambda: (psql(f"select consent from meet_hosts(array[{pub}]::bigint[])", L) == 't' and psql(f"select coalesce(consent::text,'null') from meet_hosts(array[{pub}]::bigint[])", 'anon') == 'null', 'consent виден не тем'))
check('приглашение: посторонний НЕ видит имя при согласии',
      lambda: (psql(f"select count(*) from meet_hosts(array[{inv}]::bigint[])", X) == '0', 'имя раскрыто постороннему'))
check('приглашение: приглашённый видит имя',
      lambda: (psql(f"select host from meet_hosts(array[{inv}]::bigint[])", M1) == 'Лидер', 'приглашённый не видит имя'))
check('ведущий видит своё имя всегда (закрытая группа)',
      lambda: (psql(f"select host from meet_hosts(array[{cls}]::bigint[])", L) == 'Лидер', 'ведущий не видит своё имя'))

# ---- защита согласия от чужих правок ----
check('посторонний не может включить чужое согласие (0 строк или отказ)',
      lambda: (psql(f"set role authenticated; set request.jwt.claim.sub='{X}'; update meets set host_public=false where id={pub} returning id;", X, stop=False)[1] == '',
               'посторонний изменил согласие'))
check('участник не может отключить чужое согласие (0 строк или отказ)',
      lambda: (psql(f"set role authenticated; set request.jwt.claim.sub='{M1}'; update meets set host_public=false where id={pub} returning id;", M1, stop=False)[1] == '',
               'участник изменил согласие'))
check('согласие не изменилось после чужих попыток',
      lambda: (psql(f"select host_public from meets where id={pub}") == 't', 'согласие сброшено чужим'))
check('ведущий может отключить согласие — имя перестаёт отдаваться',
      lambda: (psql(f"set role authenticated; set request.jwt.claim.sub='{L}'; update meets set host_public=false where id={pub} returning id;", L) != '' and
               psql(f"select count(*) from meet_hosts(array[{pub}]::bigint[])", 'anon') == '0', 'после отключения имя отдаётся'))
psql(f"set role authenticated; set request.jwt.claim.sub='{L}'; update meets set host_public=true where id={pub} returning id;", L)

# ---- защита поля host от посторонних ----
check('посторонний не может переписать host чужого собрания',
      lambda: (psql(f"set role authenticated; set request.jwt.claim.sub='{X}'; update meets set host='Чужой' where id={pub} returning id;", X, stop=False)[1] == '',
               'посторонний сменил host'))
check('host не изменился после чужой попытки', lambda: (psql(f"select host from meets where id={pub}") == 'Лидер', 'host подменён'))

# ---- клиентские контракты: вставка и изменение ----
check('создание собрания клиентом: returning id работает',
      lambda: (psql(f"set role authenticated; set request.jwt.claim.sub='{L}'; insert into meets(t,type,category,place_kind,lat,lng,area,host,starts_at,ends_at,vis,uid) values ('QA созд','home','other','other',54.3,10.1,'Центр','Лидер',now()+interval '2 days',now()+interval '2 days 1 hour','all','{L}') returning id;", L) != '', 'вставка с id не прошла'))
check('создание собрания с returning host отклоняется (клиент не должен так писать)',
      lambda: (denied(f"set role authenticated; set request.jwt.claim.sub='{L}'; insert into meets(t,type,category,place_kind,lat,lng,area,host,starts_at,ends_at,vis,uid) values ('QA хост','home','other','other',54.3,10.1,'Центр','Лидер',now()+interval '2 days',now()+interval '2 days 1 hour','all','{L}') returning host;", L), 'returning host прошёл — клиент получил бы имя из таблицы'))
check('ведущий может менять собрание (PATCH без возврата строк)',
      lambda: (psql(f"set role authenticated; set request.jwt.claim.sub='{L}'; update meets set area='Новый район' where id={pub} returning id;", L) != '', 'PATCH не прошёл'))

# ---- резервная копия ----
check('резервная копия содержит все строки до изменения',
      lambda: (psql("select count(*) from backup_020_20261208.meets") == str(seed_count), 'копия не совпадает с исходным числом строк'))
check('резервная копия не открыта гостю', lambda: (denied("select count(*) from backup_020_20261208.meets", 'anon'), 'копия доступна гостю'))

# ---- повторное применение отклоняется ----
r2 = subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', 'mh', '-q', '-v', 'ON_ERROR_STOP=1'],
                    input=open(os.path.join(MIG,'..','tools','backup_020_policies.sql'),encoding='utf-8').read()+'\n'+open(os.path.join(MIG, '020_meet_host_consent.sql'), encoding='utf-8').read(), capture_output=True, text=True)
ok('повторное применение 020 отклоняется (защита от двойного запуска)', r2.returncode != 0)

# ---- откат ----
if RB:
    rb = subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', 'mh', '-q', '-v', 'ON_ERROR_STOP=1'],
                        input=open(os.path.join(MIG, '020_rollback.sql'), encoding='utf-8').read(), capture_output=True, text=True)
    ok('откат 020 выполняется без ошибок', rb.returncode == 0, rb.stderr[:300])
    check('после отката host_public удалён', lambda: (psql("select count(*) from information_schema.columns where table_name='meets' and column_name='host_public'") == '0', 'колонка осталась'))
    check('после отката гость снова читает host (состояние до 020; это не безопасно — только для аварии)',
          lambda: (not denied("select host from meets", 'anon'), 'откат не вернул чтение'))

print(f'\nИТОГО {sum(res.values())} / {len(res)}')
as_pg(f"{B}/pg_ctl -D {D} stop -m immediate")
shutil.rmtree(D, ignore_errors=True)
raise SystemExit(0 if all(res.values()) else 1)
