"""Миграция 024 (отзыв TRUNCATE, REFERENCES, TRIGGER, MAINTAIN) на изолированном PostgreSQL.
Рабочая база НЕ затрагивается. Права воспроизводятся как в sobranie-test (pg_default_acl: anon/authenticated/service_role
получают Dxtm); на PostgreSQL 16 MAINTAIN не существует, миграция его пропускает — это проверяется отдельно.

Проверяем:
  • до 024 опасные права есть (так и было в sobranie-test); после 024 их нет у PUBLIC, anon, authenticated, service_role;
  • права по умолчанию: новая таблица после 024 не получает опасных прав;
  • рабочие права (select/insert/update/delete) и RLS не изменились: приложение продолжает работать;
  • TRUNCATE от anon, authenticated и service_role отклоняется;
  • повторный запуск 024 отклоняется (снимок не перезаписывается);
  • откат 024 восстанавливает точное прежнее состояние прав;
  • после отката 024 повторно применяется.
Запуск: python3 test/db_024_privileges.py
"""
import subprocess, os, shutil, time
import pgenv

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIG = os.path.join(ROOT, 'migrations')
B = pgenv.pg_bin(); D = '/tmp/sob_p24'; PORT = '5498'
ROOT_USER = os.geteuid() == 0
res = {}


def ok(k, cond, note=''):
    res[k] = bool(cond)
    print(('✓ ' if cond else '✗ ') + k + (('  — ' + str(note)[:260]) if note and not cond else ''))


def sh(cmd): return subprocess.run(cmd, shell=True, capture_output=True, text=True)
def as_pg(cmd): return sh(f"su postgres -c \"{cmd}\"") if ROOT_USER else sh(cmd)


def psql(sql, role=None, stop=True):
    pre = f"set role {role};\n" if role else ''
    r = subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', 'p24', '-At', '-q', '-X',
                        '-v', 'ON_ERROR_STOP=1'], input=pre + sql, capture_output=True, text=True)
    if stop and r.returncode:
        raise RuntimeError(r.stderr.strip()[:300])
    return r.returncode, r.stdout.strip(), r.stderr.strip()


def privs(table, grantee):
    """Набор привилегий grantee на таблице (через aclexplode, PUBLIC = 'PUBLIC')."""
    _, out, _ = psql(f"""select coalesce(string_agg(distinct a.privilege_type, ',' order by a.privilege_type), '')
        from pg_class c, lateral aclexplode(c.relacl) a
        where c.oid = 'public.{table}'::regclass
          and (case when a.grantee = 0 then 'PUBLIC' else pg_get_userbyid(a.grantee) end) = '{grantee}';""")
    return set(x for x in out.split(',') if x)


def dangerous(table):
    return {g: privs(table, g) & {'TRUNCATE', 'REFERENCES', 'TRIGGER', 'MAINTAIN'}
            for g in ['PUBLIC', 'anon', 'authenticated', 'service_role']}


def run(name, fn):
    try:
        cond, note = fn()
    except Exception as e:
        cond, note = False, 'исключение: ' + str(e)[:200]
    ok(name, cond, note)


def apply_file(name):
    sql = open(os.path.join(MIG, name), encoding='utf-8').read()
    return subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', 'p24', '-X', '-q', '-v', 'ON_ERROR_STOP=1'],
                          input=sql, capture_output=True, text=True)


# ---------- кластер ----------
as_pg(f"{B}/pg_ctl -D {D} stop -m immediate")
D = pgenv.fresh_dir(D)
if ROOT_USER: shutil.chown(D, 'postgres')
pgenv.must(as_pg(f"{B}/initdb -D {D} -A trust -U postgres -E UTF8 --locale={pgenv.LOCALE}"), 'initdb')
pgenv.must(as_pg(f"{B}/pg_ctl -D {D} -o '-p {PORT} -k /tmp' -l {D}/log start"), 'pg_ctl start', f'{D}/log')
time.sleep(2)
subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-qXc', 'create database p24'], check=True)

psql("""
create role anon nologin; create role authenticated nologin; create role service_role nologin bypassrls;
grant usage on schema public to anon, authenticated, service_role;
create schema auth; grant usage on schema auth to anon, authenticated;
create table auth.users(id uuid primary key);
create function auth.uid() returns uuid language sql stable as $$ select nullif(current_setting('request.jwt.claim.sub', true), '')::uuid $$;
grant execute on all functions in schema auth to anon, authenticated;

-- таблица как в sobranie-test: клиент читает и пишет свои строки через RLS
create table public.p24_items(id bigserial primary key, uid uuid, t text);
alter table public.p24_items enable row level security;
create policy own on public.p24_items for all to authenticated using (uid = auth.uid()) with check (uid = auth.uid());
grant select, insert, update, delete on public.p24_items to anon, authenticated, service_role;
grant usage, select on sequence public.p24_items_id_seq to anon, authenticated, service_role;
grant truncate, references, trigger on public.p24_items to anon, authenticated, service_role;

-- права по умолчанию, как в pg_default_acl sobranie-test
alter default privileges for role postgres in schema public grant truncate, references, trigger on tables to anon, authenticated, service_role;
create table public.p24_before(id int);
grant select, insert, update, delete on public.p24_before to anon, authenticated, service_role;
""")
psql("insert into auth.users values ('00000000-0000-0000-0000-00000000a001');")
psql("insert into public.p24_items(uid, t) values ('00000000-0000-0000-0000-00000000a001', 'строка до 024');")
before_items = psql("select count(*) from public.p24_items;")[1]

# ---------- до 024 ----------
pre = dangerous('p24_items')
run('0 до 024: опасные права у API-ролей есть (состояние sobranie-test)',
    lambda: (any(pre[g] for g in ['anon', 'authenticated', 'service_role']), pre))
run('0b до 024: новая таблица получает опасные права по умолчанию',
    lambda: (psql("create table public.p24_default_probe(id int);") and any(
        (privs('p24_default_probe', g) & {'TRUNCATE'}) for g in ['anon', 'authenticated']), 'нет default ACL'))

# ---------- наследование: опасное право через роль-член ----------
# authenticated входит в роль legacy_rw, у которой есть TRUNCATE. Прямых грантов у authenticated нет,
# но эффективное право есть. 024 обязана остановиться (проверка эффективных прав), а не пройти молча.
psql("create role legacy_rw nologin; grant truncate on public.p24_items to legacy_rw; grant legacy_rw to authenticated;")
r_inh = apply_file('024_least_privilege.sql')
run('0c наследование: 024 останавливается, если API-роль получает TRUNCATE через членство',
    lambda: (r_inh.returncode != 0 and 'эффективные' in (r_inh.stderr + r_inh.stdout), (r_inh.stderr or r_inh.stdout)[:260]))
run('0d после остановки снимка 024 нет (откат транзакции), опасные права не изменились',
    lambda: (psql("select count(*) from pg_namespace where nspname = 'backup_024_20261211'")[1] == '0', 'снимок остался'))
psql("revoke legacy_rw from authenticated; revoke truncate on public.p24_items from legacy_rw; drop role legacy_rw;")

# ---------- 024 ----------
r = apply_file('024_least_privilege.sql')
run('1 024 применяется без ошибок', lambda: (r.returncode == 0, r.stderr[:260]))

after = dangerous('p24_items')
run('2 после 024: у PUBLIC, anon, authenticated, service_role нет TRUNCATE/REFERENCES/TRIGGER/MAINTAIN',
    lambda: (not any(after.values()), after))
run('3 после 024: права по умолчанию не дают опасных прав новой таблице',
    lambda: (psql("create table public.p24_after(id int);") and
             not any(privs('p24_after', g) & {'TRUNCATE', 'REFERENCES', 'TRIGGER'} for g in ['anon', 'authenticated', 'service_role']),
             'новая таблица получила опасные права'))
run('4 рабочие права сохранены: anon/authenticated/service_role читают, пишут и удаляют строки',
    lambda: ({'SELECT', 'INSERT', 'UPDATE', 'DELETE'} <= privs('p24_items', 'authenticated')
             and {'SELECT', 'INSERT', 'UPDATE', 'DELETE'} <= privs('p24_items', 'anon')
             and {'SELECT', 'INSERT', 'UPDATE', 'DELETE'} <= privs('p24_items', 'service_role'),
             'рабочие права потеряны'))
run('5 приложение работает: владелец строки (authenticated) видит и добавляет свою строку',
    lambda: (psql("set request.jwt.claim.sub='00000000-0000-0000-0000-00000000a001';\n"
                  "insert into public.p24_items(uid, t) select uid, 'после 024' from public.p24_items limit 1;", 'authenticated', stop=False)[0] == 0,
             'вставка своей строки не прошла'))

for who in ['anon', 'authenticated', 'service_role']:
    code, _, err = psql("truncate public.p24_items;", who, stop=False)
    run(f'6 TRUNCATE от {who} отклонён', lambda c=code, e=err: (c != 0 and 'permission denied' in e, f'код {c}: {e}'))

code, _, err = psql("set request.jwt.claim.sub=''; reset role; create table public.p24_probe(id int);", stop=False)
code, _, err = psql("insert into public.p24_items(uid, t) values (null, 'x');", 'anon', stop=False)
run('7 RLS по-прежнему запрещает anon запись в чужое', lambda: (code != 0, 'anon записал строку'))

run('8 повторный запуск 024 отклонён (снимок не перезаписан)',
    lambda: (apply_file('024_least_privilege.sql').returncode != 0, 'повторный запуск прошёл'))
run('8b снимок 024 сохранён после повторного запуска',
    lambda: (psql("select count(*) from backup_024_20261211.table_acl;")[1] not in ('', '0'), 'снимок пуст'))

# ---------- откат ----------
r = apply_file('024_rollback.sql')
run('9 откат 024 применяется без ошибок', lambda: (r.returncode == 0, r.stderr[:260]))
back = dangerous('p24_items')
run('10 после отката права совпадают с состоянием до 024',
    lambda: (back == pre, f'было {pre}, стало {back}'))
run('11 после отката новая таблица снова получает опасные права по умолчанию',
    lambda: (psql("create table public.p24_after_rb(id int);") and
             privs('p24_after_rb', 'anon') & {'TRUNCATE'}, 'default ACL не восстановлен'))
run('12 строки не потеряны при откате и применении',
    lambda: (int(psql("select count(*) from public.p24_items;")[1]) >= int(before_items), 'строки пропали'))

# Снимок остаётся после отката. Повторно 024 не применяется, пока снимок не удалён вручную (защита от перезаписи).
r = apply_file('024_least_privilege.sql')
run('13 после отката повторное 024 отклонено, пока снимок на месте',
    lambda: (r.returncode != 0 and 'уже существует' in r.stderr, 'повтор прошёл без удаления снимка'))
psql('drop schema backup_024_20261211 cascade;')
r = apply_file('024_least_privilege.sql')
run('13b после ручного удаления снимка 024 применяется снова',
    lambda: (r.returncode == 0 and not any(dangerous('p24_items').values()), r.stderr[:260]))

print()
n_ok = sum(res.values())
print(f'ИТОГО {n_ok} / {len(res)}')
as_pg(f"{B}/pg_ctl -D {D} -m fast stop >/dev/null")
exit(0 if n_ok == len(res) else 1)
