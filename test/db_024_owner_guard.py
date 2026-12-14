"""024 не должна проходить, если существующая таблица public принадлежит неуправляемой роли (supabase_admin)
и на ней есть эффективные опасные права: REVOKE не владельца не действует, поэтому миграция обязана остановиться
и откатить транзакцию целиком (снимок не создан, права не изменены). Изолированный кластер, порт 5492."""
import os, shutil, subprocess, sys, time
import pgenv

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = pgenv.pg_bin(); D = '/tmp/sob_p24og'; PORT = '5492'; DB = 'p24og'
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


as_pg(f"{B}/pg_ctl -D {D} stop -m immediate")
D = pgenv.fresh_dir(D)
if ROOT_USER: shutil.chown(D, 'postgres')
pgenv.must(as_pg(f"{B}/initdb -D {D} -A trust -U postgres -E UTF8 --locale={pgenv.LOCALE}"), 'initdb')
pgenv.must(as_pg(f"{B}/pg_ctl -D {D} -o '-p {PORT} -k /tmp' -l {D}/log start"), 'pg_ctl start', f'{D}/log')
time.sleep(2)
subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-qXc', f'create database {DB}'], check=True)

rc, _, err = psql("""
create role anon nologin; create role authenticated nologin; create role service_role nologin bypassrls;
create role supabase_admin nologin; create role mig login nosuperuser nocreaterole;
alter database p24og owner to mig; alter schema public owner to mig;
grant usage on schema public to anon, authenticated, service_role;
create schema auth; grant usage on schema auth to anon, authenticated, mig;
create table auth.users(id uuid primary key);
create function auth.uid() returns uuid language sql stable as $$ select nullif(current_setting('request.jwt.claim.sub', true), '')::uuid $$;
grant execute on all functions in schema auth to anon, authenticated;
grant create on schema public to supabase_admin;
alter default privileges for role supabase_admin in schema public grant select, insert, update, delete, truncate, references, trigger on tables to anon, authenticated, service_role;
-- существующая таблица, принадлежащая supabase_admin, с опасными правами API-ролей
set role supabase_admin;
create table public.sa_existing(id int);
grant truncate, references, trigger on public.sa_existing to anon, authenticated, service_role;
""")
ok('G0 подготовка', rc == 0, err)
rc, _, err = psql("create table public.app_t(id int); grant select on public.app_t to anon;", user='mig')
ok('G0b таблица владельца миграций создана', rc == 0, err)

acl_before = psql("select relacl::text from pg_class where relname='sa_existing'")[1]
mig_path = os.path.join(ROOT, 'migrations', '024_least_privilege.sql')
r = subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'mig', '-d', DB, '-X', '-q', '-v', 'ON_ERROR_STOP=1', '-f', mig_path],
                   capture_output=True, text=True)
ok('G1 024 останавливается (код ≠ 0): таблица чужой роли с опасными правами', r.returncode != 0, (r.stderr or r.stdout)[-300:])
ok('G2 сообщение указывает на эффективные опасные права', 'эффективные' in (r.stderr + r.stdout), (r.stderr + r.stdout)[-300:])
ok('G3 снимок не создан (транзакция откатилась)', psql("select count(*) from pg_namespace where nspname='backup_024_20261211'")[1] == '0', '')
ok('G4 права таблицы чужой роли не изменились', psql("select relacl::text from pg_class where relname='sa_existing'")[1] == acl_before, '')

# чужая таблица без опасных эффективных прав не блокирует 024: владелец сам снял права
psql("set role supabase_admin; revoke truncate, references, trigger on public.sa_existing from anon, authenticated, service_role;")
r2 = subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'mig', '-d', DB, '-X', '-q', '-v', 'ON_ERROR_STOP=1', '-f', mig_path],
                    capture_output=True, text=True)
ok('G5 чужая таблица без опасных прав: 024 проходит', r2.returncode == 0, (r2.stderr or r2.stdout)[-300:])
n_unm = psql("select count(*) from backup_024_20261211.unmanaged_default_acl where for_role='supabase_admin'")[1]
ok('G6 снимок создан, неуправляемые права supabase_admin записаны', n_unm not in ('', '0'), n_unm)

as_pg(f"{B}/pg_ctl -D {D} -m immediate stop >/dev/null")
print(); n_ok = sum(res.values()); print(f'ИТОГО {n_ok} / {len(res)}')
sys.exit(0 if n_ok == len(res) else 1)
