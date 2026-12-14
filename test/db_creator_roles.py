"""Права создателя в базе: is_creator() из миграции 003 на изолированном PostgreSQL 16.
Рабочая база НЕ затрагивается. Администраторов в рабочей базе НЕ назначаем: здесь создаём
тестовую таблицу app_admins и выдаём права внутри одноразового кластера.

Проверяет:
  1. обычный пользователь (authenticated, uid не в app_admins) → false;
  2. администратор (uid в app_admins) → true;
  3. отзыв (строка удалена) → false;
  4. anon без uid → false;
  5. authenticated не может писать в app_admins (повышение прав самому себе запрещено);
  6. is_creator берётся из миграции 003 (текст функции сверяется с файлом).

Запуск:  python3 test/db_creator_roles.py
"""
import os, re, shutil, subprocess, sys, time
import pgenv

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = pgenv.pg_bin()
D = '/tmp/sob_creator_roles'
PORT = '5497'
DB = 'rbcr'
res = {}


def ok(k, cond):
    res[k] = bool(cond)
    print(('✓ ' if cond else '✗ ') + k)


def psql(sql, role=None, uid=None, expect_ok=True):
    pre = ''
    if role:
        pre += f"set role {role};"
    if uid is not None:
        pre += f"select set_config('request.jwt.claim.sub','{uid}',false);"
    full = pre + sql
    r = subprocess.run([f'{B}/psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', DB, '-tA', '-v', 'ON_ERROR_STOP=1', '-c', full],
                       capture_output=True, text=True)
    return r.returncode == 0, (r.stdout or '').strip().split('\n')[-1].strip(), r.stderr.strip()


def main():
    global D
    if not os.path.exists(f'{B}/initdb'):
        print('PostgreSQL 16 не найден'); sys.exit(2)
    import glob
    f = glob.glob(os.path.join(ROOT, 'migrations', '003*.sql'))
    mig = open(f[0], encoding='utf-8').read() if f else ''
    m = re.search(r"create or replace function public\.is_creator\(\).*?\$\$ select exists\(select 1 from app_admins where uid = auth\.uid\(\)\) \$\$;", mig, re.S)
    ok('6 is_creator определена в миграции 003 (текст найден)', m is not None)
    if not m:
        sys.exit(1)
    D = pgenv.fresh_dir(D)
    # initdb и pg_ctl нельзя запускать от root: выполняем от пользователя postgres (как в db_022_auth_otp.py)
    def sh_pg(cmd):
        return pgenv.as_pg(cmd)
    pgenv.must(sh_pg(f'{B}/initdb -D {D} -A trust -U postgres -E UTF8 --locale={pgenv.LOCALE}'), 'initdb')
    pgenv.must(sh_pg(f'{B}/pg_ctl -D {D} -o "-p {PORT} -k /tmp" -l {D}/log -w start'), 'pg_ctl start', f'{D}/log')
    try:
        subprocess.run([f'{B}/psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-c', f'create database {DB}'], check=True, capture_output=True)
        setup = """
        create role anon nologin; create role authenticated nologin;
        create schema auth;
        create function auth.uid() returns uuid language sql stable as
          $$ select nullif(current_setting('request.jwt.claim.sub', true), '')::uuid $$;
        create table public.app_admins (uid uuid primary key);
        grant usage on schema public, auth to anon, authenticated;
        grant select on public.app_admins to authenticated, anon;
        """
        subprocess.run([f'{B}/psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', DB, '-v', 'ON_ERROR_STOP=1', '-c', setup], check=True, capture_output=True)
        # функция из миграции 003, как есть
        r = subprocess.run([f'{B}/psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', DB, '-v', 'ON_ERROR_STOP=1', '-c', m.group(0)], capture_output=True, text=True)
        ok('функция is_creator создана из миграции 003', r.returncode == 0)
        ADMIN = '00000000-0000-0000-0000-00000000ad01'
        USER = '00000000-0000-0000-0000-0000000000b1'
        psql(f"insert into public.app_admins values ('{ADMIN}')")
        # 1. обычный пользователь
        okk, val, _ = psql('select public.is_creator()', role='authenticated', uid=USER)
        ok('1 обычный пользователь: is_creator = false', okk and val == 'f')
        # 2. администратор
        okk, val, _ = psql('select public.is_creator()', role='authenticated', uid=ADMIN)
        ok('2 администратор: is_creator = true', okk and val == 't')
        # 3. отзыв
        psql(f"delete from public.app_admins where uid = '{ADMIN}'")
        okk, val, _ = psql('select public.is_creator()', role='authenticated', uid=ADMIN)
        ok('3 после отзыва: is_creator = false', okk and val == 'f')
        psql(f"insert into public.app_admins values ('{ADMIN}')")
        # 4. anon без uid
        okk, val, _ = psql('select public.is_creator()', role='anon', uid=None)
        ok('4 anon без uid: is_creator = false', okk and val == 'f')
        # 5. authenticated не может писать в app_admins (повысить себя)
        okk, _, err = psql(f"insert into public.app_admins values ('{USER}')", role='authenticated', uid=USER)
        ok('5 authenticated не может добавить себя в app_admins', not okk and 'permission denied' in err)
        okk, _, err = psql(f"delete from public.app_admins", role='authenticated', uid=ADMIN)
        ok('5b authenticated не может удалить строки app_admins', not okk and 'permission denied' in err)
    finally:
        sh_pg(f'{B}/pg_ctl -D {D} -m immediate -w stop')
        shutil.rmtree(D, ignore_errors=True)
    bad = [k for k, v in res.items() if not v]
    print(f'ИТОГО {len(res)-len(bad)} / {len(res)}')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
