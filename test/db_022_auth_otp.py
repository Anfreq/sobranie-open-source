"""Миграция 022 (коды подтверждения) на изолированном PostgreSQL 16. Рабочая база НЕ затрагивается.

Проверяет:
  1. таблица auth_otp включает RLS, у anon и authenticated нет прав на таблицу;
  2. anon и authenticated не читают и не пишут таблицу (permission denied);
  3. функция auth_otp_lookup: service_role может вызвать, anon и authenticated — нет;
  4. lookup возвращает id и признак подтверждения, без почты;
  5. откат 022_rollback.sql удаляет функцию и таблицу, повторное применение работает;
  6. в таблице нет колонок с открытой почтой или кодом (только хеши).

Запуск:  python3 test/db_022_auth_otp.py
"""
import os, shutil, subprocess, sys, time
import pgenv

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIG = os.path.join(ROOT, 'migrations')
B = pgenv.pg_bin()
D = '/tmp/sob_pg022'
PORT = '5498'
DB = 'rb022'
res = {}


def ok(k, cond, note=''):
    res[k] = bool(cond)
    print(('✓ ' if cond else '✗ ') + k + ((' — ' + str(note)) if note and not cond else ''))


def psql(sql, role=None, stop=True):
    pre = ('set role ' + role + ';') if role else ''
    r = subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', DB, '-At', '-q', '-v', 'ON_ERROR_STOP=1'],
                       input=pre + sql, capture_output=True, text=True)
    if r.returncode == 0:
        return r.stdout.strip()
    if stop and role is None:
        raise SystemExit('SQL: ' + r.stderr[:400])
    return 'ERR:' + r.stderr.strip()[:200]


def run_file(rel):
    r = subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', DB, '-q', '-v', 'ON_ERROR_STOP=1', '-f',
                        os.path.join(MIG, rel)], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(rel + ': ' + r.stderr[:400])


def sh_pg(cmd):
    # initdb и pg_ctl нельзя запускать от root: от root — через su postgres, иначе напрямую
    return pgenv.as_pg(cmd)


def start_cluster():
    global D
    import glob   # прежние каталоги (в т.ч. от аварийного прогона) гасим, иначе порт занят
    for old in glob.glob(D + '_*'): sh_pg(f'{B}/pg_ctl -D {old} stop -m immediate')
    D = pgenv.fresh_dir(D)   # новый каталог 0700 на каждый прогон: чужие права и остатки не мешают
    if os.geteuid() == 0: shutil.chown(D, 'postgres')
    r = sh_pg(f'{B}/initdb -D {D} -A trust -U postgres -E UTF8 --locale={pgenv.LOCALE}')
    if r.returncode:
        print('initdb недоступен:', r.stderr[:200]); raise SystemExit(2)
    r = sh_pg(f"{B}/pg_ctl -D {D} -o '-p {PORT} -k /tmp -c max_connections=30' -l {D}/log start")
    if r.returncode:
        print('pg_ctl не запустился:', r.stderr[:200]); raise SystemExit(2)
    time.sleep(1)
    subprocess.run(['createdb', '-h', '/tmp', '-p', PORT, '-U', 'postgres', DB], check=True)


def stop_cluster():
    sh_pg(f'{B}/pg_ctl -D {D} -m immediate stop')
    shutil.rmtree(D, ignore_errors=True)


def setup_supabase_like():
    # минимум Supabase: роли, схема auth с таблицей пользователей
    psql("""
create role anon nologin; create role authenticated nologin; create role service_role nologin bypassrls;
create schema auth; grant usage on schema auth to service_role;
create table auth.users (id uuid primary key, email text, email_confirmed_at timestamptz);
grant select on auth.users to service_role;
grant usage on schema public to anon, authenticated, service_role;
grant all on schema public to service_role;
insert into auth.users values ('00000000-0000-0000-0000-00000000a001','Anton@Example.test', now());
insert into auth.users values ('00000000-0000-0000-0000-00000000a002','new@example.test', null);
""")


def main():
    start_cluster()
    try:
        setup_supabase_like()
        run_file('022_auth_otp.sql')

        rls = psql("select relrowsecurity from pg_class where oid='public.auth_otp'::regclass;")
        ok('RLS включён на public.auth_otp', rls == 't', rls)

        # таблица пустая: service_role должен видеть её (проверка прав, а не данных)
        ok('service_role читает таблицу', psql("select count(*) from public.auth_otp;", role='service_role').isdigit())
        for who in ('anon', 'authenticated'):
            r = psql("select count(*) from public.auth_otp;", role=who, stop=False)
            ok(f'{who} не читает таблицу', r.startswith('ERR') and 'permission denied' in r, r)
            r = psql("insert into public.auth_otp (email_key,purpose,user_id,code_hash,expires_at,last_sent_at,day_start) "
                     "values ('x','signup','00000000-0000-0000-0000-00000000a001','h',now(),now(),now());",
                     role=who, stop=False)
            ok(f'{who} не пишет в таблицу', r.startswith('ERR') and 'permission denied' in r, r)

        cols = psql("select string_agg(column_name, ',') from information_schema.columns where table_schema='public' and table_name='auth_otp';")
        ok('в таблице нет открытой почты и кода (только хеши)',
           'email' not in cols.split(',') and 'code' not in cols.split(',') and 'email_key' in cols and 'code_hash' in cols, cols)

        lk = psql("select id, confirmed from public.auth_otp_lookup('ANTON@example.test');", role='service_role', stop=False)
        ok('lookup регистронезависим и отдаёт id и подтверждение', lk == '00000000-0000-0000-0000-00000000a001|t', lk)
        lk2 = psql("select id, confirmed from public.auth_otp_lookup('new@example.test');", role='service_role', stop=False)
        ok('lookup неподтверждённого аккаунта: confirmed = false', lk2 == '00000000-0000-0000-0000-00000000a002|f', lk2)
        lk3 = psql("select count(*) from public.auth_otp_lookup('nobody@example.test');", role='service_role', stop=False)
        ok('lookup неизвестной почты: пусто', lk3 == '0', lk3)

        for who in ('anon', 'authenticated'):
            r = psql("select * from public.auth_otp_lookup('new@example.test');", role=who, stop=False)
            ok(f'{who} не может вызвать lookup', r.startswith('ERR') and 'permission denied' in r, r)

        # откат
        run_file('022_rollback.sql')
        gone = psql("select count(*) from pg_proc where proname='auth_otp_lookup';")
        gone_t = psql("select to_regclass('public.auth_otp') is null;")
        ok('откат удаляет функцию и таблицу', gone == '0' and gone_t == 't', (gone, gone_t))
        run_file('022_auth_otp.sql')
        back = psql("select to_regclass('public.auth_otp') is not null;")
        ok('повторное применение после отката работает', back == 't', back)
    finally:
        stop_cluster()
    bad = [k for k, v in res.items() if not v]
    print(f'\nИТОГО {len(res) - len(bad)} / {len(res)}')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
