"""Миграция 025 (постоянный PRO создателя через серверную функцию) на изолированном PostgreSQL 16.
Рабочая база НЕ затрагивается. Проверяем:
  • anon и authenticated не могут вызвать grant_creator_pro; service_role может;
  • выдача создает строку source = creator_permanent, expires_at = null, is_pro() = true для этого uid;
  • неизвестный uid отклоняется; повторный вызов не создаёт дубликат;
  • существующая покупка PRO переводится в постоянный PRO создателя;
  • PRO не зависит от app_admins: строка админа не нужна, а выдача её не меняет;
  • чужие аккаунты PRO не получают;
  • откат 025 убирает функцию и оставляет строку PRO.
Запуск: python3 test/db_025_creator_pro.py
"""
import subprocess, os, shutil, time
import pgenv

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIG = os.path.join(ROOT, 'migrations')
B = pgenv.pg_bin(); D = '/tmp/sob_p25'; PORT = '5497'
ROOT_USER = os.geteuid() == 0
res = {}
CREATOR = '00000000-0000-0000-0000-00000000c001'
OTHER = '00000000-0000-0000-0000-00000000c002'
BOUGHT = '00000000-0000-0000-0000-00000000c003'


def ok(k, cond, note=''):
    res[k] = bool(cond)
    print(('✓ ' if cond else '✗ ') + k + (('  — ' + str(note)[:260]) if note and not cond else ''))


def sh(cmd): return subprocess.run(cmd, shell=True, capture_output=True, text=True)
def as_pg(cmd): return sh(f"su postgres -c \"{cmd}\"") if ROOT_USER else sh(cmd)


def psql(sql, role=None, uid=None, stop=True):
    pre = (f"set request.jwt.claim.sub = '{uid}';\n" if uid else '') + (f"set role {role};\n" if role else '')
    r = subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', 'p25', '-At', '-q', '-X',
                        '-v', 'ON_ERROR_STOP=1'], input=pre + sql, capture_output=True, text=True)
    if stop and r.returncode:
        raise RuntimeError(r.stderr.strip()[:300])
    return r.returncode, r.stdout.strip(), r.stderr.strip()


def apply_file(name):
    return subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', 'p25', '-v', 'ON_ERROR_STOP=1',
                           '-q', '-X', '-f', os.path.join(MIG, name)], capture_output=True, text=True)


as_pg(f"{B}/pg_ctl -D {D} stop -m immediate")
D = pgenv.fresh_dir(D)
if ROOT_USER: shutil.chown(D, 'postgres')
pgenv.must(as_pg(f"{B}/initdb -D {D} -A trust -U postgres -E UTF8 --locale={pgenv.LOCALE}"), 'initdb')
pgenv.must(as_pg(f"{B}/pg_ctl -D {D} -o '-p {PORT} -k /tmp' -l {D}/log start"), 'pg_ctl start', f'{D}/log')
time.sleep(2)
subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-qXc', 'create database p25'], check=True)

# минимальная среда Supabase: роли, схема auth.users, auth.uid()
psql("""
create role anon nologin; create role authenticated nologin; create role service_role nologin bypassrls;
create schema auth; grant usage on schema auth to anon, authenticated, service_role;
create table auth.users(id uuid primary key, email text);
create function auth.uid() returns uuid language sql stable as $$ select nullif(current_setting('request.jwt.claim.sub', true), '')::uuid $$;
grant execute on function auth.uid() to anon, authenticated, service_role;
create table public.app_admins(uid uuid primary key);
grant usage on schema public to anon, authenticated, service_role;
""")
psql(f"insert into auth.users values ('{CREATOR}', 'c@x'), ('{OTHER}', 'o@x'), ('{BOUGHT}', 'b@x');")
psql(f"insert into public.app_admins values ('{CREATOR}');")

# 023 (таблица PRO) и 025
r23 = apply_file('023_pro_entitlements.sql')
ok('0 023 применяется в тестовой среде', r23.returncode == 0, r23.stderr[:260])
psql(f"insert into public.pro_entitlements(uid, source, active, expires_at) values ('{BOUGHT}', 'purchase', true, now() + interval '30 days');")
r25 = apply_file('025_creator_pro_grant.sql')
ok('1 025 применяется без ошибок', r25.returncode == 0, r25.stderr[:260])

# права: вызов только service_role
code_anon, _, err_anon = psql(f"select public.grant_creator_pro('{CREATOR}');", role='anon', stop=False)
ok('2 anon не может вызвать grant_creator_pro', code_anon != 0 and 'permission denied' in err_anon, err_anon)
code_auth, _, err_auth = psql(f"select public.grant_creator_pro('{CREATOR}');", role='authenticated', uid=CREATOR, stop=False)
ok('3 authenticated (даже создатель) не может вызвать функцию', code_auth != 0 and 'permission denied' in err_auth, err_auth)
ok('4 PUBLIC не имеет права EXECUTE (проверка по ACL)',
   psql("select has_function_privilege('public', 'public.grant_creator_pro(uuid)', 'EXECUTE');")[1] == 'f')

# выдача через service_role
out = psql(f"select public.grant_creator_pro('{CREATOR}');", role='service_role')[1]
ok('5 service_role выдаёт постоянный PRO', out == 'creator_permanent', out)
row = psql(f"select source || '|' || active || '|' || coalesce(expires_at::text, 'null') from public.pro_entitlements where uid = '{CREATOR}';")[1]
ok('6 строка: creator_permanent, активна, без срока', row == 'creator_permanent|true|null', row)
ok('7 is_pro() истинно для создателя (сессия его uid)',
   psql("select public.is_pro();", role='authenticated', uid=CREATOR)[1] == 't')

# без админской роли PRO остаётся; выдача не трогает app_admins
psql(f"delete from public.app_admins where uid = '{CREATOR}';")
ok('8 после снятия админ-роли PRO создателя сохраняется',
   psql("select public.is_pro();", role='authenticated', uid=CREATOR)[1] == 't')
ok('9 выдача PRO не создаёт строк в app_admins',
   psql("select count(*) from public.app_admins;")[1] == '0')

# повторный вызов идемпотентен
psql('select 1;', stop=False)
psql(f"select public.grant_creator_pro('{CREATOR}');", role='service_role')
ok('10 повторный вызов не создаёт дубликат',
   psql(f"select count(*) from public.pro_entitlements where uid = '{CREATOR}';")[1] == '1')

# покупка переводится в постоянный PRO создателя
psql(f"select public.grant_creator_pro('{BOUGHT}');", role='service_role')
ok('11 существующая покупка переводится в creator_permanent без срока',
   psql(f"select source || '|' || coalesce(expires_at::text, 'null') from public.pro_entitlements where uid = '{BOUGHT}';")[1] == 'creator_permanent|null')

# неизвестный uid и чужие аккаунты
code_unk, _, err_unk = psql("select public.grant_creator_pro('00000000-0000-0000-0000-0000000000ff');", role='service_role', stop=False)
ok('12 неизвестный uid отклоняется', code_unk != 0 and 'аккаунт не найден' in err_unk, err_unk)
ok('13 чужой аккаунт не получает PRO',
   psql(f"select count(*) from public.pro_entitlements where uid = '{OTHER}';")[1] == '0')

# откат 025
r_rb = apply_file('025_rollback.sql')
ok('14 откат 025 применяется', r_rb.returncode == 0, r_rb.stderr[:260])
ok('15 откат убирает функцию', psql("select to_regprocedure('public.grant_creator_pro(uuid)') is null;")[1] == 't')
ok('16 откат оставляет уже выданный PRO', psql(f"select count(*) from public.pro_entitlements where uid = '{CREATOR}';")[1] == '1')

passed = sum(res.values())
print(f'\nИТОГО {passed} / {len(res)}')
as_pg(f"{B}/pg_ctl -D {D} -m fast stop >/dev/null")
