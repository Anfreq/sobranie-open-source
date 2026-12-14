"""Самопроверка tools/apply_plan.py на изолированном PostgreSQL 16 (sobranie-test не затрагивается).

Сценарии:
  A. только чтение: без --apply база не меняется, код 0;
  B. успешное применение 020–024 с проверками состояния, код 0, опасных прав нет;
  C. повторный запуск на уже применённом плане: предпроверка отказывает, код 2, база не меняется;
  D. ошибка на шаге 023 (искусственный конфликт имени функции): остановка, код 3,
     печатается порядок отката 022 → 021 → 020, применённые шаги остаются как есть (автоотката нет).

Запуск: python3 test/apply_plan_local_test.py
"""
import os, subprocess, shutil, sys, time
import pgenv

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIG = os.path.join(ROOT, 'migrations')
B = pgenv.pg_bin()
PORT = '5500'
ROOT_USER = os.geteuid() == 0
res = {}


def ok(k, cond, note=''):
    res[k] = bool(cond)
    print(('✓ ' if cond else '✗ ') + k + (('  — ' + str(note)[:260]) if note and not cond else ''))


def as_pg(cmd):
    return subprocess.run(f"su postgres -c \"{cmd}\"" if ROOT_USER else cmd, shell=True, capture_output=True, text=True)


def psql(sql):
    return subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', 'ap', '-At', '-q', '-X', '-v', 'ON_ERROR_STOP=1'],
                          input=sql, capture_output=True, text=True)


LAST_CLUSTER = [None]   # каталог последнего запущенного кластера: его и останавливаем перед новым


def cluster(d):
    import glob   # прежние кластеры (в т.ч. оставшиеся от аварийного прогона) гасим, иначе порт занят
    for old in glob.glob(d.rstrip('/') + '_*'):
        as_pg(f"{B}/pg_ctl -D {old} stop -m immediate")
    if LAST_CLUSTER[0]:
        as_pg(f"{B}/pg_ctl -D {LAST_CLUSTER[0]} stop -m immediate")
    d = pgenv.fresh_dir(d)
    LAST_CLUSTER[0] = d
    if ROOT_USER:
        shutil.chown(d, 'postgres')
    pgenv.must(as_pg(f"{B}/initdb -D {d} -A trust -U postgres -E UTF8 --locale={pgenv.LOCALE}"), 'initdb')
    pgenv.must(as_pg(f"{B}/pg_ctl -D {d} -o '-p {PORT} -k /tmp -c max_connections=60' -l {d}/log start"), 'pg_ctl start', f'{d}/log')
    time.sleep(2)
    subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-qXc', 'create database ap'], check=True)
    stub = open(os.path.join(ROOT, 'test', 'db_plan_all.py'), encoding='utf-8').read()
    start = stub.index('psql("""\ncreate role anon'); end = stub.index('""")', start) + 4
    subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', 'ap', '-q', '-X', '-v', 'ON_ERROR_STOP=1'],
                   input=stub[start + len('psql("""'):end - 4], capture_output=True, text=True, check=True)
    for f in sorted(os.listdir(MIG)):
        n = f[:3]
        if not (f.endswith('.sql') and n.isdigit()) or n >= '019':
            continue
        if any(k in f for k in ('_rollback', '_verify', '_precheck', '_backup', '_export')):
            continue
        sql = ''.join(l for l in open(os.path.join(MIG, f), encoding='utf-8')
                      if not l.lower().startswith(('create extension if not exists http', 'create extension if not exists pg_cron')))
        r = subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', 'ap', '-q', '-X', '-v', 'ON_ERROR_STOP=1'],
                           input='set check_function_bodies=false;\n' + sql, capture_output=True, text=True)
        if r.returncode:
            raise SystemExit(f + ': ' + r.stderr[:300])
    psql("insert into auth.users(id,email,email_confirmed_at) values ('00000000-0000-0000-0000-00000000c001','a@x.de',now());")
    psql("insert into cells(name,leader,access,about,rules,schedule,lat,lng,area) values "
         "('АП','00000000-0000-0000-0000-00000000c001','open','о','п','[]',54.3,10.1,'Центр');")


def plan(extra=()):
    env = {k: v for k, v in os.environ.items() if not k.startswith('PG')}
    env.update({'PGHOST': '/tmp', 'PGPORT': PORT, 'PGUSER': 'postgres', 'PGDATABASE': 'ap'})
    r = subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'apply_plan.py'), '--target-local', '--skip-local-gate', *extra],
                       input='ПРИМЕНИТЬ sobranie-test\n' if '--apply' in extra else '', capture_output=True, text=True, env=env, timeout=900)
    return r.returncode, r.stdout + r.stderr


def state_sql(expr):
    return psql(f"select {expr};").stdout.strip()


# ---------- A. только чтение ----------
cluster('/tmp/sob_ap')
code, out = plan()
ok('A1 без --apply код 0', code == 0, out[-300:])
ok('A2 без --apply миграции не применены', state_sql("to_regclass('public.auth_otp') is null") == 't' and
   state_sql("to_regclass('public.pro_entitlements') is null") == 't', 'база изменена')
ok('A3 без --apply печатается план и «Ничего не применено»', 'Ничего не применено' in out and '020' in out, out[-300:])

# ---------- B. успешное применение ----------
code, out = plan(('--apply',))
ok('B1 --apply код 0', code == 0, out[-600:])
ok('B2 итог: план выполнен и проверен', 'план выполнен и проверен' in out, out[-400:])
ok('B3 все миграции на месте (020 колонка, 021 invite, 022 таблица, 023 PRO, 024 снимок)',
   state_sql("exists(select 1 from information_schema.columns where table_name='meets' and column_name='host_public')") == 't'
   and 'invite' in state_sql("pg_get_expr((select polqual from pg_policy where polname='m_read' and polrelid='public.meets'::regclass), 'public.meets'::regclass)")
   and state_sql("to_regclass('public.auth_otp') is not null") == 't'
   and state_sql("to_regclass('public.pro_entitlements') is not null") == 't'
   and state_sql("to_regnamespace('backup_024_20261211') is not null") == 't', 'не все на месте')
ok('B4 опасных прав у API-ролей нет',
   state_sql("count(*) from pg_class c join pg_namespace n on n.oid=c.relnamespace, lateral aclexplode(c.relacl) a "
             "where n.nspname='public' and c.relkind in ('r','p') and a.privilege_type in ('TRUNCATE','REFERENCES','TRIGGER','MAINTAIN') "
             "and (a.grantee=0 or pg_get_userbyid(a.grantee) in ('anon','authenticated','service_role'))") == '0', 'опасные права остались')

# ---------- C. повтор: предпроверка отказывает ----------
before = state_sql("count(*) from information_schema.tables where table_schema='public'")
code, out = plan(('--apply',))
ok('C1 повтор на применённом плане: код 2 (отказ предпроверки)', code == 2, f'код {code}: {out[-300:]}')
ok('C2 повтор не меняет базу', state_sql("count(*) from information_schema.tables where table_schema='public'") == before)

# ---------- D. ошибка на шаге 023 ----------
cluster('/tmp/sob_ap2')   # один порт: cluster() сам гасит предыдущий стенд (LAST_CLUSTER)
psql("create function public.is_pro() returns int language sql as $$ select 1 $$;")   # конфликт с 023
code, out = plan(('--apply',))
ok('D1 ошибка в 023: код 3', code == 3, f'код {code}: {out[-500:]}')
ok('D2 сообщение указывает на миграцию 023', '023_pro_entitlements' in out, out[-400:])
ok('D3 печатается порядок отката, начиная с 022', '022_rollback.sql' in out and '021_rollback.sql' in out and '020_rollback.sql' in out, out[-400:])
ok('D4 откат автоматически не выполнен: 020 и 022 остаются применёнными',
   state_sql("exists(select 1 from information_schema.columns where table_name='meets' and column_name='host_public')") == 't'
   and state_sql("to_regclass('public.auth_otp') is not null") == 't', 'откат выполнен без согласия')

# ---------- E. продолжение с первого невыполненного шага (--resume) ----------
# Состояние после D: 020–022 применены, 023 упала. Убираем конфликт и продолжаем с 023 без повторного
# применения 020–022 и без удаления резервных схем.
psql("drop function public.is_pro();")
bk_before = state_sql("count(*) from pg_namespace where nspname in ('backup_020_20261208','backup_021_20261208')")
code, out = plan(('--apply', '--resume'))
ok('E1 --resume --apply: код 0', code == 0, out[-500:])
ok('E2 020–022 пропущены как уже применённые, не выполнены повторно',
   out.count('уже применено и проверено') >= 3 and 'миграция 020 применена' not in out and 'миграция 021 применена' not in out
   and 'миграция 022 применена' not in out, out[-500:])
ok('E3 023 и 024 применены',
   state_sql("to_regclass('public.pro_entitlements') is not null") == 't'
   and state_sql("to_regnamespace('backup_024_20261211') is not null") == 't', 'не применено')
ok('E4 резервные схемы 020 и 021 сохранены (не удалены)', bk_before == '2' and state_sql("count(*) from pg_namespace where nspname in ('backup_020_20261208','backup_021_20261208')") == '2', bk_before)
ok('E5 итог: опасных прав нет', state_sql("(select count(*) from information_schema.role_table_grants where table_schema='public' and grantee in ('anon','authenticated','service_role') and privilege_type='TRUNCATE')") == '0', '')

if LAST_CLUSTER[0]:   # последний стенд останавливаем по реальному каталогу
    as_pg(f"{B}/pg_ctl -D {LAST_CLUSTER[0]} -m fast stop >/dev/null")
print()
n_ok = sum(res.values())
print(f'ИТОГО {n_ok} / {len(res)}')
sys.exit(0 if n_ok == len(res) else 1)
