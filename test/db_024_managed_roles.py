"""Миграция 024 на управляемом сервере (как Supabase): владелец миграций — НЕ суперпользователь
и НЕ член роли supabase_admin, у supabase_admin есть права по умолчанию для таблиц public.
Раньше 024 падала: «permission denied to change default privileges» (ALTER DEFAULT PRIVILEGES FOR ROLE supabase_admin).
Проверяем: 024 проходит и не меняет права supabase_admin; неуправляемые права по умолчанию записаны в снимок;
будущие опасные права видны в диагностике; сбой 024 откатывает всё; откат 024 работает на том же сервере.
Изолированный кластер на порту 5493. Рабочая база не затрагивается. Запуск: python3 test/db_024_managed_roles.py
"""
import json, os, shutil, subprocess, sys, time
import pgenv

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIG = os.path.join(ROOT, 'migrations')
B = pgenv.pg_bin(); D = '/tmp/sob_p24m'; PORT = '5493'; DB = 'p24m'
ROOT_USER = os.geteuid() == 0
res = {}


def ok(k, cond, note=''):
    res[k] = bool(cond)
    print(('✓ ' if cond else '✗ ') + k + (('  — ' + str(note)[:300]) if note and not cond else ''))


def sh(cmd): return subprocess.run(cmd, shell=True, capture_output=True, text=True)
def as_pg(cmd): return sh(f"su postgres -c \"{cmd}\"") if ROOT_USER else sh(cmd)


def psql(sql, user='postgres'):
    r = subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', user, '-d', DB, '-At', '-q', '-X', '-v', 'ON_ERROR_STOP=1'],
                       input=sql, capture_output=True, text=True)
    return r.returncode, r.stdout.strip(), r.stderr.strip()


def file_as(path, user):
    return subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', user, '-d', DB, '-X', '-q', '-v', 'ON_ERROR_STOP=1', '-f', path],
                          capture_output=True, text=True)


def dangerous_effective():
    v = psql("show server_version_num")[1]
    privs = ['TRUNCATE', 'REFERENCES', 'TRIGGER'] + (['MAINTAIN'] if int(v) >= 170000 else [])
    sql = ("select count(*) from pg_class c join pg_namespace ns on ns.oid = c.relnamespace, "
           "unnest(array['anon','authenticated','service_role']) rl(name), unnest(array[" + ','.join(f"'{x}'" for x in privs) + "]) p(priv) "
           "where ns.nspname = 'public' and c.relkind in ('r','p') and has_table_privilege(rl.name, c.oid, p.priv)")
    rc, out, _ = psql(sql)
    return int(out) if rc == 0 else -1


# ---------- кластер ----------
as_pg(f"{B}/pg_ctl -D {D} stop -m immediate")
D = pgenv.fresh_dir(D)
if ROOT_USER: shutil.chown(D, 'postgres')
pgenv.must(as_pg(f"{B}/initdb -D {D} -A trust -U postgres -E UTF8 --locale={pgenv.LOCALE}"), 'initdb')
pgenv.must(as_pg(f"{B}/pg_ctl -D {D} -o '-p {PORT} -k /tmp' -l {D}/log start"), 'pg_ctl start', f'{D}/log')
time.sleep(2)
subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-qXc', f'create database {DB}'], check=True)

# роли и владелец миграций: как postgres в Supabase — владеет public, но не суперпользователь и не член supabase_admin
rc, _, err = psql("""
create role anon nologin; create role authenticated nologin; create role service_role nologin bypassrls;
create role supabase_admin nologin;
create role mig login nosuperuser nocreaterole;
alter database p24m owner to mig;
alter schema public owner to mig;
grant usage on schema public to anon, authenticated, service_role;
create schema auth; grant usage on schema auth to anon, authenticated;
create table auth.users(id uuid primary key);
create function auth.uid() returns uuid language sql stable as $$ select nullif(current_setting('request.jwt.claim.sub', true), '')::uuid $$;
grant execute on all functions in schema auth to anon, authenticated;
grant usage on schema auth to mig;
-- права по умолчанию, которые создал Supabase для supabase_admin: эту роль миграции не могут менять
grant create on schema public to supabase_admin;
alter default privileges for role supabase_admin in schema public grant select, insert, update, delete, truncate, references, trigger on tables to anon, authenticated, service_role;
""")
ok('M0 подготовка ролей', rc == 0, err)
# таблица приложения и права по умолчанию владельца миграций (управляемые)
rc, _, err = psql("""
set role mig;
create table public.p24m_items(id bigserial primary key, uid uuid, t text);
alter table public.p24m_items enable row level security;
create policy own on public.p24m_items for all to authenticated using (uid = auth.uid()) with check (uid = auth.uid());
grant select, insert, update, delete on public.p24m_items to anon, authenticated, service_role;
grant truncate, references, trigger on public.p24m_items to anon, authenticated, service_role;
alter default privileges in schema public grant truncate, references, trigger on tables to anon, authenticated, service_role;
""", user='mig')
ok('M0b таблица приложения и права владельца миграций созданы', rc == 0, err)

ACL_SQL = "select string_agg(defaclrole::regrole::text || ':' || defaclacl::text, ';' order by defaclrole::regrole::text) from pg_default_acl"
ACL_TBL = "select string_agg(relname || ':' || coalesce(relacl::text,''), ';' order by relname) from pg_class c join pg_namespace n on n.oid=c.relnamespace where nspname='public' and relkind='r'"

# ---------- сбой внутри 024: откат всей транзакции ----------
# legacy-роль с TRUNCATE подключена к authenticated: шаг проверки эффективных прав должен остановить 024
psql("create role legacy_rw nologin; grant truncate on public.p24m_items to legacy_rw; grant legacy_rw to authenticated;")
acl_before = psql(ACL_SQL)[1]; tbl_before = psql(ACL_TBL)[1]
r_fail = file_as(os.path.join(MIG, '024_least_privilege.sql'), 'mig')
snap_after_fail = psql("select count(*) from pg_namespace where nspname='backup_024_20261211'")[1]
ok('M1 сбой 024 (эффективное право через legacy_rw) → ненулевой код', r_fail.returncode != 0, r_fail.stderr[-300:])
ok('M2 после сбоя снимка нет (транзакция откатилась целиком)', snap_after_fail == '0', snap_after_fail)
ok('M3 после сбоя права по умолчанию и таблиц не изменились',
   psql(ACL_SQL)[1] == acl_before and psql(ACL_TBL)[1] == tbl_before, 'права изменились без снимка')
psql("revoke legacy_rw from authenticated; revoke truncate on public.p24m_items from legacy_rw; drop role legacy_rw;")

# ---------- основной прогон 024 на управляемом сервере ----------
r = file_as(os.path.join(MIG, '024_least_privilege.sql'), 'mig')
ok('M4 024 проходит на управляемом сервере (supabase_admin не меняется)', r.returncode == 0, (r.stderr or r.stdout)[-400:])
ok('M5 эффективных опасных прав у API-ролей после 024 нет', dangerous_effective() == 0, dangerous_effective())
ok('M6 снимок создан', psql("select count(*) from pg_namespace where nspname='backup_024_20261211'")[1] == '1', '')
rc, out, _ = psql("select count(*) from backup_024_20261211.unmanaged_default_acl where for_role = 'supabase_admin'")
ok('M7 неуправляемые права supabase_admin записаны в снимок', rc == 0 and out != '0', out)
psql("set role mig; create table public.p24m_new(id int);", user='mig')
ok('M8 новая таблица владельца миграций после 024 не получает опасных прав по умолчанию',
   not psql("select has_table_privilege('anon','public.p24m_new','TRUNCATE') or has_table_privilege('authenticated','public.p24m_new','REFERENCES')")[1].startswith('t'), '')

# будущий риск: таблица, созданная supabase_admin, получает опасные права по умолчанию — диагностика обязана это показать
psql("set role supabase_admin; create table public.p24m_sa_probe(id int);")
state_path = os.path.join(ROOT, 'tools', 'db_risk_readonly.sql')
rc_s = subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'mig', '-d', DB, '-At', '-q', '-X', '-f', state_path], capture_output=True, text=True)
try:
    st = json.loads(rc_s.stdout.strip().splitlines()[-1])
except Exception:
    st = {}
future = st.get('будущие_опасные_права_по_умолчанию', None)
ok('M9 диагностика показывает будущий риск (неуправляемые права по умолчанию)',
   isinstance(future, list) and any(x.get('управляемо') is False and x.get('роль') == 'supabase_admin' for x in future),
   future if future is not None else (rc_s.returncode, rc_s.stderr[-300:], rc_s.stdout[-200:]))
eff = st.get('эффективные_опасные_права') or []
ok('M10 диагностика: управляемые таблицы чисты, опасные права есть только у будущей таблицы supabase_admin',
   [x for x in eff if x.get('таблица') != 'p24m_sa_probe'] == [] and any(x.get('таблица') == 'p24m_sa_probe' for x in eff), eff)
ok('M10b диагностика: владельцы таблиц public перечислены', isinstance(st.get('владельцы_таблиц_public'), list) and len(st.get('владельцы_таблиц_public')) >= 1, st.get('владельцы_таблиц_public'))

# ---------- откат 024 на том же сервере ----------
r_rb = file_as(os.path.join(MIG, '024_rollback.sql'), 'mig')
ok('M11 откат 024 проходит (неуправляемые роли пропускаются)', r_rb.returncode == 0, (r_rb.stderr or r_rb.stdout)[-400:])
ok('M12 после отката права supabase_admin не изменены', psql("select count(*) from pg_default_acl where defaclrole = 'supabase_admin'::regrole")[1] == '1', '')
r_again = file_as(os.path.join(MIG, '024_least_privilege.sql'), 'mig')
ok('M13 повторный 024 отклоняется, пока снимок не удалён вручную', r_again.returncode != 0 and 'уже существует' in r_again.stderr, r_again.stderr[-200:])

print()
as_pg(f"{B}/pg_ctl -D {D} -m immediate stop >/dev/null")
n_ok = sum(res.values())
print(f'ИТОГО {n_ok} / {len(res)}')
sys.exit(0 if n_ok == len(res) else 1)
