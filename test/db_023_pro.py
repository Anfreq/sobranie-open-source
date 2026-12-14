"""Миграция 023 (PRO отдельно от админских прав) на изолированном PostgreSQL 16.
Рабочая база НЕ затрагивается. Миграция применяется ТОЛЬКО в одноразовом кластере.

Проверяет:
  A. обычный пользователь: is_creator=false, is_pro=false;
  B. строка creator_permanent даёт PRO без админских прав (is_creator=false);
  C. админ без строки PRO: is_pro=false; после отзыва админских прав строка PRO не меняется;
  D. модератор (app_moderators) без строки PRO: is_pro=false;
  E. покупка PRO: is_pro=true, но is_creator=false (админских прав не даёт);
  F. истёкшая и неактивная строка PRO: is_pro=false;
  G. клиент (authenticated) не может вставить, изменить или удалить строку PRO (прямой запрос к API);
  H. клиент видит только свою строку (RLS), чужая строка не возвращается;
  I. anon: is_pro=false, запись запрещена;
  J. RLS включён, у authenticated нет INSERT/UPDATE/DELETE;
  K. откат 023_rollback.sql удаляет функцию, таблица переименовывается в архив и строки PRO сохраняются;
     архив закрыт от клиента; повторное применение работает.

Запуск:  python3 test/db_023_pro.py
"""
import glob, os, re, shutil, subprocess, sys
import pgenv

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = pgenv.pg_bin()
D = '/tmp/sob_023_pro'
PORT = '5496'
DB = 'rb023'
res = {}
CR = '00000000-0000-0000-0000-00000000c001'   # создатель (в app_admins)
MO = '00000000-0000-0000-0000-00000000d001'   # модератор
U1 = '00000000-0000-0000-0000-00000000a001'   # обычный пользователь / покупка
U2 = '00000000-0000-0000-0000-00000000a002'   # другой пользователь (проверка RLS)
U3 = '00000000-0000-0000-0000-00000000a003'   # истёкшая подписка
ANON = None


def ok(k, cond):
    res[k] = bool(cond)
    print(('✓ ' if cond else '✗ ') + k)


def sh_pg(cmd):
    return pgenv.as_pg(cmd)


def psql(sql, role=None, uid=None):
    pre = ''
    if role:
        pre += f'set role {role};'
    if uid is not None:
        pre += f"select set_config('request.jwt.claim.sub','{uid}',false);"
    r = subprocess.run([f'{B}/psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', DB, '-tA', '-v', 'ON_ERROR_STOP=1', '-c', pre + sql],
                       capture_output=True, text=True)
    last = (r.stdout or '').strip().split('\n')[-1].strip() if r.stdout else ''
    return r.returncode == 0, last, r.stderr.strip()


def apply_file(path):
    return subprocess.run([f'{B}/psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', DB, '-v', 'ON_ERROR_STOP=1', '-q', '-f', path],
                          capture_output=True, text=True)


def main():
    global D
    if not os.path.exists(f'{B}/initdb'):
        print('PostgreSQL 16 не найден'); sys.exit(2)
    mig003 = glob.glob(os.path.join(ROOT, 'migrations', '003*.sql'))
    m = re.search(r"create or replace function public\.is_creator\(\).*?\$\$ select exists\(select 1 from app_admins where uid = auth\.uid\(\)\) \$\$;",
                  open(mig003[0], encoding='utf-8').read(), re.S) if mig003 else None
    if not m:
        print('is_creator не найдена в миграции 003'); sys.exit(1)
    D = pgenv.fresh_dir(D)
    pgenv.must(sh_pg(f'{B}/initdb -D {D} -A trust -U postgres -E UTF8 --locale={pgenv.LOCALE}'), 'initdb')
    pgenv.must(sh_pg(f'{B}/pg_ctl -D {D} -o "-p {PORT} -k /tmp" -l {D}/log -w start'), 'pg_ctl start', f'{D}/log')
    try:
        subprocess.run([f'{B}/psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-c', f'create database {DB}'], check=True, capture_output=True)
        base = """
        create role anon nologin; create role authenticated nologin;
        create schema auth;
        create table auth.users(id uuid primary key);
        create function auth.uid() returns uuid language sql stable as
          $$ select nullif(current_setting('request.jwt.claim.sub', true), '')::uuid $$;
        grant usage on schema public, auth to anon, authenticated;
        create table public.app_admins (uid uuid primary key);
        grant select on public.app_admins to authenticated, anon;
        create table public.app_moderators (uid uuid primary key, perms text[] not null default '{}');
        grant select on public.app_moderators to authenticated, anon;
        insert into auth.users values ('%s'),('%s'),('%s'),('%s'),('%s');
        """ % (CR, MO, U1, U2, U3)
        subprocess.run([f'{B}/psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', DB, '-v', 'ON_ERROR_STOP=1', '-q', '-c', base], check=True, capture_output=True)
        r = subprocess.run([f'{B}/psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', DB, '-v', 'ON_ERROR_STOP=1', '-q', '-c', m.group(0)], capture_output=True, text=True)
        ok('подготовка: is_creator из миграции 003', r.returncode == 0)
        subprocess.run([f'{B}/psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', DB, '-q', '-c',
                        f"insert into public.app_admins values ('{CR}'); insert into public.app_moderators(uid,perms) values ('{MO}', '{{cells}}');"],
                       capture_output=True)
        mig = os.path.join(ROOT, 'migrations', '023_pro_entitlements.sql')
        rb = os.path.join(ROOT, 'migrations', '023_rollback.sql')
        r = apply_file(mig)
        ok('023 применяется в изолированной базе', r.returncode == 0)
        # создатель с бессрочным PRO (строка вставляется тестом от суперпользователя, как это будет делать владелец)
        psql(f"insert into public.pro_entitlements(uid,source) values ('{CR}','creator_permanent')")
        ok_, v, _ = psql('select public.is_creator()', role='authenticated', uid=CR)
        ok_p, vp, _ = psql('select public.is_pro()', role='authenticated', uid=CR)
        ok('B строка creator_permanent: is_pro=true (бессрочно, expires_at пуст)', ok_p and vp == 't')
        # A. обычный пользователь
        _, va, _ = psql('select public.is_creator()', role='authenticated', uid=U1)
        _, pa, _ = psql('select public.is_pro()', role='authenticated', uid=U1)
        ok('A обычный пользователь: is_creator=false, is_pro=false', va == 'f' and pa == 'f')
        # C. отзыв админских прав не трогает PRO
        psql(f"delete from public.app_admins where uid='{CR}'")
        _, vc, _ = psql('select public.is_creator()', role='authenticated', uid=CR)
        _, pc, _ = psql('select public.is_pro()', role='authenticated', uid=CR)
        ok('C после отзыва админских прав: is_creator=false, is_pro остаётся true', vc == 'f' and pc == 't')
        psql(f"insert into public.app_admins values ('{CR}')")
        # C2. админ без строки PRO
        _, pa2, _ = psql('select public.is_pro()', role='authenticated', uid=U2)
        psql(f"insert into public.app_admins values ('{U2}')")
        _, pa3, _ = psql('select public.is_pro()', role='authenticated', uid=U2)
        ok('C2 админ без строки PRO: is_pro=false', pa2 == 'f' and pa3 == 'f')
        psql(f"delete from public.app_admins where uid='{U2}'")
        # D. модератор
        _, vm, _ = psql('select public.is_creator()', role='authenticated', uid=MO)
        _, pm, _ = psql('select public.is_pro()', role='authenticated', uid=MO)
        ok('D модератор без строки PRO: is_pro=false, is_creator=false', pm == 'f' and vm == 'f')
        # E. покупка даёт PRO, но не админские права
        psql(f"insert into public.pro_entitlements(uid,source) values ('{U1}','purchase')")
        _, pe, _ = psql('select public.is_pro()', role='authenticated', uid=U1)
        _, ve, _ = psql('select public.is_creator()', role='authenticated', uid=U1)
        ok('E покупка: is_pro=true, is_creator=false', pe == 't' and ve == 'f')
        # F. истёкшая и неактивная строка
        psql(f"insert into public.pro_entitlements(uid,source,expires_at) values ('{U3}','grant', now() - interval '1 day')")
        _, pf, _ = psql('select public.is_pro()', role='authenticated', uid=U3)
        psql(f"update public.pro_entitlements set active=false where uid='{U1}'")
        _, pinact, _ = psql('select public.is_pro()', role='authenticated', uid=U1)
        ok('F истёкшая строка и неактивная строка: is_pro=false', pf == 'f' and pinact == 'f')
        psql(f"update public.pro_entitlements set active=true where uid='{U1}'")
        # G. клиент не пишет PRO напрямую через API
        okk, _, e1 = psql(f"insert into public.pro_entitlements(uid,source) values ('{U2}','purchase')", role='authenticated', uid=U2)
        okk2, _, e2 = psql(f"update public.pro_entitlements set active=true where uid='{U1}'", role='authenticated', uid=U1)
        okk3, _, e3 = psql(f"delete from public.pro_entitlements where uid='{U1}'", role='authenticated', uid=U1)
        ok('G клиент не вставляет, не меняет и не удаляет PRO (permission denied)',
           (not okk) and (not okk2) and (not okk3) and all('permission denied' in e for e in (e1, e2, e3)))
        okk4, _, e4 = psql(f"insert into public.pro_entitlements(uid,source) values ('{U2}','purchase')", role='anon', uid=None)
        ok('G2 anon не записывает PRO', (not okk4) and 'permission denied' in e4)
        # H. RLS: чужая строка не видна
        _, own, _ = psql('select count(*) from public.pro_entitlements', role='authenticated', uid=U1)
        _, other, _ = psql(f"select count(*) from public.pro_entitlements where uid='{CR}'", role='authenticated', uid=U1)
        ok('H клиент видит только свою строку (чужая = 0)', own == '1' and other == '0')
        # I. anon
        _, pi, _ = psql('select public.is_pro()', role='anon', uid=None)
        ok('I anon: is_pro=false', pi == 'f')
        # J. RLS включён, прав записи у authenticated нет
        _, rls, _ = psql("select relrowsecurity::text from pg_class where oid='public.pro_entitlements'::regclass")
        _, wp, _ = psql("select (has_table_privilege('authenticated','public.pro_entitlements','INSERT') or has_table_privilege('authenticated','public.pro_entitlements','UPDATE') or has_table_privilege('authenticated','public.pro_entitlements','DELETE'))::text")
        ok('J RLS включён; у authenticated нет INSERT/UPDATE/DELETE', rls == 'true' and wp == 'false')
        # K. откат и повторное применение
        rr = apply_file(rb)
        _, tbl, _ = psql("select to_regclass('public.pro_entitlements') is null")
        _, fn, _ = psql("select count(*) from pg_proc where proname='is_pro'")
        _, arch, _ = psql("select count(*) from public.pro_entitlements_archive_023")
        _, arch_ok, _ = psql("select (count(*)=2)::text from public.pro_entitlements_archive_023 where uid in ('%s','%s')" % (CR, U1))
        _, live, _ = psql("select to_regclass('public.pro_entitlements') is null")
        ok('K откат: функция удалена, строки PRO сохранены в архиве (покупка и бессрочный PRO создателя)',
           rr.returncode == 0 and fn == '0' and live == 't' and arch_ok == 'true')
        _, aperm, _ = psql("select (has_table_privilege('authenticated','public.pro_entitlements_archive_023','SELECT'))::text")
        ok('K2 архив закрыт от клиента (authenticated не читает)', aperm == 'false')
        r2 = apply_file(mig)
        _, fn2, _ = psql("select count(*) from pg_proc where proname='is_pro'")
        ok('K3 повторное применение 023 после отката', r2.returncode == 0 and fn2 == '1')
    finally:
        sh_pg(f'{B}/pg_ctl -D {D} -m immediate -w stop')
        shutil.rmtree(D, ignore_errors=True)
    bad = [k for k, v in res.items() if not v]
    print(f'ИТОГО {len(res)-len(bad)} / {len(res)}')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
