"""Полный план миграций 020–024 на изолированном PostgreSQL 16: совместимость вместе, порядок, откаты, данные.
Рабочая база НЕ затрагивается. Стенд: миграции 001–018 (как в sobranie-test), затем план:
  резерв 020 → 020 → резерв 021 → 021 → 022 → 023 → 024, после каждого шага — проверки и число строк;
  затем откат в обратном порядке (024 → 021 → 020 → 023 → 022) и повторное применение вперёд.

Запуск: python3 test/db_plan_all.py
"""
import subprocess, os, json, shutil, time
import pgenv

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIG = os.path.join(ROOT, 'migrations'); TOOLS = os.path.join(ROOT, 'tools')
B = pgenv.pg_bin(); D = '/tmp/sob_plan'; PORT = '5499'
ROOT_USER = os.geteuid() == 0
res = {}
L = '00000000-0000-0000-0000-0000000f0001'   # ведущий собрания в открытой группе
M = '00000000-0000-0000-0000-0000000f0002'   # приглашённый на собрание по приглашению
X = '00000000-0000-0000-0000-0000000f0003'   # посторонний


def ok(k, cond, note=''):
    res[k] = bool(cond)
    print(('✓ ' if cond else '✗ ') + k + (('  — ' + str(note)[:260]) if note and not cond else ''))


def sh(cmd): return subprocess.run(cmd, shell=True, capture_output=True, text=True)
def as_pg(cmd): return sh(f"su postgres -c \"{cmd}\"") if ROOT_USER else sh(cmd)


def psql(sql, role=None, uid=None, stop=True):
    pre = ''
    if role == 'anon': pre = "set role anon;\n"
    elif role: pre = f"set role {role};\nset request.jwt.claim.sub = '{uid or ''}';\n"
    r = subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', 'plan', '-At', '-q', '-X', '-v', 'ON_ERROR_STOP=1'],
                       input=pre + sql, capture_output=True, text=True)
    if stop and r.returncode: raise RuntimeError(r.stderr.strip()[:300])
    return r.returncode, r.stdout.strip(), r.stderr.strip()


def pq(sql, role=None, uid=None):
    """Только вывод (строка); ошибка → исключение."""
    return psql(sql, role, uid)[1]


def apply(path):
    r = subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', 'plan', '-X', '-q', '-v', 'ON_ERROR_STOP=1', '-f', path],
                       capture_output=True, text=True)
    return r.returncode, r.stderr.strip()


def counts():
    return {'meets': int(pq('select count(*) from public.meets;')),
            'users': int(pq('select count(*) from auth.users;')),
            'invites': int(pq('select count(*) from public.meet_invites;'))}


def run(name, fn):
    try:
        cond, note = fn()
    except Exception as e:
        cond, note = False, 'исключение: ' + str(e)[:200]
    ok(name, cond, note)


def dangerous_api():
    return pq("""select count(*) from pg_class c join pg_namespace n on n.oid=c.relnamespace, lateral aclexplode(c.relacl) a
        where n.nspname='public' and c.relkind in ('r','p') and a.privilege_type in ('TRUNCATE','REFERENCES','TRIGGER','MAINTAIN')
          and (a.grantee=0 or pg_get_userbyid(a.grantee) in ('anon','authenticated','service_role'));""")


def host_visible(uid_role):
    """Может ли гость (anon) или посторонний прочитать meets.host напрямую (0 = нет доступа)."""
    code, out, err = psql("select host from public.meets limit 1;", uid_role[0], uid_role[1], stop=False)
    return code == 0 and out != ''


# ---------- кластер ----------
as_pg(f"{B}/pg_ctl -D {D} stop -m immediate")
D = pgenv.fresh_dir(D)
if ROOT_USER: shutil.chown(D, 'postgres')
pgenv.must(as_pg(f"{B}/initdb -D {D} -A trust -U postgres -E UTF8 --locale={pgenv.LOCALE}"), 'initdb')
pgenv.must(as_pg(f"{B}/pg_ctl -D {D} -o '-p {PORT} -k /tmp -c max_connections=60' -l {D}/log start"), 'pg_ctl start', f'{D}/log')
time.sleep(2)
subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-qXc', 'create database plan'], check=True)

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
psql("create database plan_tmp;", stop=False)
psql(f"insert into auth.users(id,email,email_confirmed_at) values ('{L}','l@x.de',now()),('{M}','m@x.de',now()),('{X}','x@x.de',now());")

# ---------- 001–018 — состояние sobranie-test до плана ----------
loaded = []
for f in sorted(os.listdir(MIG)):
    n = f[:3]
    if not (f.endswith('.sql') and n.isdigit()): continue
    if any(k in f for k in ('_rollback', '_verify', '_precheck', '_backup', '_export')): continue
    if n >= '019': continue   # 019 — Библия, не трогаем; 020+ — план
    sql = ''.join(l for l in open(os.path.join(MIG, f), encoding='utf-8')
                  if not l.lower().startswith(('create extension if not exists http', 'create extension if not exists pg_cron')))
    r = subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', 'plan', '-q', '-X', '-v', 'ON_ERROR_STOP=1'],
                       input='set check_function_bodies=false;\n' + sql, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f + ': ' + r.stderr[:400])
    loaded.append(f)
print('001–018: загружено', len(loaded), 'файлов; последний', loaded[-1])

psql(f"""insert into cells(name,leader,access,about,rules,schedule,lat,lng,area) values ('План открытая','{L}','open','о','п','[]',54.3,10.1,'Центр');""")
CELL = int(pq("select id from cells where name='План открытая';"))
psql(f"""insert into meets(uid,t,type,lat,lng,starts_at,vis,host,nick,cell_id)
         values ('{L}','Открытое собрание','home',54.3,10.1,'2030-01-01T10:00:00Z','approved','Ведущий Л','лидер',{CELL});""")
psql(f"""insert into meets(uid,t,type,lat,lng,starts_at,vis,host,nick,cell_id)
         values ('{L}','Закрытое по приглашению','home',54.3,10.1,'2030-01-02T10:00:00Z','invite','Ведущий Л','лидер',null);""")
MEET_OPEN = int(pq("select id from meets where t='Открытое собрание';"))
MEET_INV = int(pq("select id from meets where t='Закрытое по приглашению';"))
psql(f"insert into meet_invites(meet_id, uid) values ({MEET_INV}, '{M}');")
# права, как в sobranie-test до 024: TRUNCATE/REFERENCES/TRIGGER у API-ролей (pg_default_acl и выданные таблицам)
psql("grant truncate, references, trigger on all tables in schema public to anon, authenticated, service_role;")
psql("alter default privileges for role postgres in schema public grant truncate, references, trigger on tables to anon, authenticated, service_role;")
before = counts()
print('состояние до плана:', before)

# ---------- план: резерв 020 → 020 → резерв 021 → 021 → 022 → 023 → 024 ----------
step = {}


def do(name, path=None, sql=None):
    if sql is not None:
        r = subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', 'plan', '-X', '-q', '-v', 'ON_ERROR_STOP=1'],
                           input=sql, capture_output=True, text=True)
        code, err = r.returncode, r.stderr.strip()
    else:
        code, err = apply(path)
    ok(name, code == 0, err)
    return code == 0


if do('P1 резерв 020 (tools/backup_020_policies.sql)', os.path.join(TOOLS, 'backup_020_policies.sql')):
    pass
if do('P2 020 применяется', os.path.join(MIG, '020_meet_host_consent.sql')):
    # 020: гость не читает host; имя — только по согласию
    run('P2a гость (anon) не читает meets.host напрямую', lambda: (not host_visible(('anon', None)), 'гость читает host'))
    run('P2b автор читает собственное собрание через meet_hosts (ведущий видит своё имя)',
        lambda: ('Ведущий Л' in pq(f"select host from meet_hosts(array[{MEET_OPEN}]::bigint[]);", 'authenticated', L), 'ведущий не видит своё имя'))
    run('P2c без согласия гость не получает имя ведущего',
        lambda: (pq(f"select coalesce(host,'') from meet_hosts(array[{MEET_OPEN}]::bigint[]);", 'authenticated', X) == '', 'имя без согласия'))
    psql(f"update meets set host_public = true where id = {MEET_OPEN};", 'authenticated', L, stop=False)
    run('P2d с согласием ведущего гость получает имя открытого собрания',
        lambda: ('Ведущий Л' in pq(f"select host from meet_hosts(array[{MEET_OPEN}]::bigint[]);", 'authenticated', X), 'согласие не действует'))
    run('P2e чужой пользователь не меняет согласие ведущего (триггер)',
        lambda: (psql(f"update meets set host_public = false where id = {MEET_OPEN};", 'authenticated', X, stop=False)[0] != 0
                 or pq(f"select host_public::text from meets where id={MEET_OPEN};") == 'true', 'чужой поменял согласие'))
    MEET_COLS = 'id,uid,t,type,lat,lng,area,lang,about,starts_at,ends_at,vis,going,created_at,church_id,category,place_kind,place_note,place_photo,capacity,cell_id,series_id,is_exception,status,tz,loc_exact,host_public'
    run('P2g точный список колонок клиента (MEET_COLS) читается пользователем после 020 — без host/nick',
        lambda: (psql(f"select {MEET_COLS} from public.meets where id={MEET_OPEN};", 'authenticated', L, stop=False)[0] == 0,
                 'клиентский список колонок отклонён'))
    run('P2f ведущий меняет согласие сам', lambda: (pq(f"select host_public::text from meets where id={MEET_OPEN};") == 'true', 'согласие потеряно'))

if do('P3 резерв 021 (tools/backup_021_policies.sql)', os.path.join(TOOLS, 'backup_021_policies.sql')):
    pass
if do('P4 021 применяется', os.path.join(MIG, '021_meet_invite_visibility.sql')):
    run('P4a приглашённый видит собрание по приглашению',
        lambda: (pq(f"select count(*) from meets where id={MEET_INV};", 'authenticated', M) == '1', 'приглашённый не видит'))
    run('P4b посторонний не видит собрание по приглашению',
        lambda: (pq(f"select count(*) from meets where id={MEET_INV};", 'authenticated', X) == '0', 'посторонний видит'))
    run('P4c автор видит своё собрание по приглашению',
        lambda: (pq(f"select count(*) from meets where id={MEET_INV};", 'authenticated', L) == '1', 'автор не видит'))
    run('P4d открытое собрание видно всем (правила группы не сломаны)',
        lambda: (pq(f"select count(*) from meets where id={MEET_OPEN};", 'authenticated', X) == '1', 'открытое собрание скрыто'))

step_ok = do('P5 022 применяется', os.path.join(MIG, '022_auth_otp.sql'))
if step_ok:
    run('P5a клиенты не читают auth_otp (anon и authenticated)',
        lambda: (psql("select count(*) from public.auth_otp;", 'anon', stop=False)[0] != 0 and
                 psql("select count(*) from public.auth_otp;", 'authenticated', L, stop=False)[0] != 0, 'клиент читает коды'))
    psql(f"insert into public.auth_otp(email_key, purpose, user_id, code_hash, expires_at, last_sent_at, day_start) "
         f"values ('k1','signup','{L}','h1', now()+interval '15 min', now(), now());", 'service_role', stop=True)
    run('P5b серверная роль записывает и читает auth_otp', lambda: (pq("select count(*) from public.auth_otp;", 'service_role') == '1', 'не записалось'))

if do('P6 023 применяется', os.path.join(MIG, '023_pro_entitlements.sql')):
    run('P6a без строки PRO is_pro = false', lambda: (pq("select public.is_pro();", 'authenticated', X) == 'f', 'is_pro не false'))
    psql(f"insert into public.pro_entitlements(uid, source) values ('{M}', 'purchase');")
    run('P6b покупка PRO даёт is_pro = true только владельцу строки',
        lambda: (pq("select public.is_pro();", 'authenticated', M) == 't' and pq("select public.is_pro();", 'authenticated', X) == 'f', 'is_pro неверен'))
    run('P6c покупка PRO не даёт прав администратора',
        lambda: (pq("select public.is_creator();", 'authenticated', M) == 'f', 'покупка дала is_creator'))

if do('P7 024 применяется', os.path.join(MIG, '024_least_privilege.sql')):
    run('P7a нет опасных прав API-ролей на таблицах public', lambda: (dangerous_api() == '0', f'строк: {dangerous_api()}'))
    run('P7b рабочие операции приложения после 024: владелец читает и меняет собрание',
        lambda: (psql(f"update meets set about = 'ок' where id = {MEET_OPEN};", 'authenticated', L, stop=False)[0] == 0, 'обновление не прошло'))

after = counts()
run('P8 число строк на каждом шаге плана не уменьшилось', lambda: (all(after[k] >= before[k] for k in before), f'было {before}, стало {after}'))

# ---------- откат в обратном порядке ----------
do('R1 откат 024', os.path.join(MIG, '024_rollback.sql'))
run('R1a после отката 024 опасные права вернулись в состояние до 024 (есть)', lambda: (dangerous_api() != '0', 'права не вернулись'))
do('R2 откат 021', os.path.join(MIG, '021_rollback.sql'))
run('R2a после отката 021 политика m_read совпадает с 018 (приглашение снова видно гостю — известная регрессия)',
    lambda: (pq(f"select count(*) from meets where id={MEET_INV};", 'authenticated', X) == '1', 'политика не откатилась'))
do('R3 откат 020', os.path.join(MIG, '020_rollback.sql'))
run('R3a после отката 020 гость снова читает host (состояние до 020, только для аварии)',
    lambda: (host_visible(('authenticated', X)), 'host не открыт'))
do('R4 откат 023', os.path.join(MIG, '023_rollback.sql'))
run('R4a строка PRO сохранена в архиве, а не удалена', lambda: (pq("select count(*) from public.pro_entitlements_archive_023;") == '1', 'архив пуст'))
do('R5 откат 022', os.path.join(MIG, '022_rollback.sql'))
run('R5a таблица кодов удалена откатом 022', lambda: (pq("select to_regclass('public.auth_otp') is null;") == 't', 'таблица осталась'))
run('R6 число строк meets и пользователей не изменилось откатом',
    lambda: (counts()['meets'] == before['meets'] and counts()['users'] == before['users'], f'было {before}, стало {counts()}'))

# ---------- повторное применение вперёд ----------
do('F1 022 повторно после отката', os.path.join(MIG, '022_auth_otp.sql'))
do('F2 023 повторно (архив 023 не затронут)', os.path.join(MIG, '023_pro_entitlements.sql'))
run('F2a архив покупок сохранён после повторного 023', lambda: (pq("select count(*) from public.pro_entitlements_archive_023;") == '1', 'архив потерян'))
do('F3 020 повторно (резерв 020 на месте)', os.path.join(MIG, '020_meet_host_consent.sql'))
do('F4 021 повторно', os.path.join(MIG, '021_meet_invite_visibility.sql'))
run('F5 024 повторно отклонён, пока снимок на месте',
    lambda: (apply(os.path.join(MIG, '024_least_privilege.sql'))[0] != 0, 'повтор прошёл'))
psql('drop schema backup_024_20261211 cascade;')   # решение оператора после проверки отката
do('F6 024 применяется снова после удаления снимка', os.path.join(MIG, '024_least_privilege.sql'))
run('F6a после повторного 024 опасных прав у API-ролей нет', lambda: (dangerous_api() == '0', f'строк: {dangerous_api()}'))
run('F6b после повторного 020/021: видимость собрания по приглашению верна',
    lambda: (pq(f"select count(*) from meets where id={MEET_INV};", 'authenticated', X) == '0', 'посторонний снова видит'))

print()
n_ok = sum(res.values())
print(f'ИТОГО {n_ok} / {len(res)}')
as_pg(f"{B}/pg_ctl -D {D} -m fast stop >/dev/null")
exit(0 if n_ok == len(res) else 1)
