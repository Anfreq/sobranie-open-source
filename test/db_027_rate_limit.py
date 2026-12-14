"""Миграция 027 (общий счётчик запросов кодов) на изолированном PostgreSQL. Рабочая база НЕ затрагивается.

Проверки: доступ только service_role; RLS без политик; в таблице нет IP и почты (ключ — только 64 hex);
точный счёт при 60 параллельных соединениях (лимит 20 → ровно 20 разрешено); retry_after; сброс окна;
отклонённый запрос не сдвигает last_hit; очистка старых записей; search_path функций; откат и повторное применение.
Время не ждём: окно «старит» прямое изменение window_start (правила sobranie-test-stability).
Запуск: python3 test/db_027_rate_limit.py
"""
import os, shutil, subprocess, sys, time, hashlib
from concurrent.futures import ThreadPoolExecutor
import pgenv

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIG = os.path.join(ROOT, 'migrations')
B = pgenv.pg_bin(); D = '/tmp/sob_pg027'; PORT = '5478'; DB = 'rl027'
ROOT_USER = os.geteuid() == 0
res = []
def ok(k, c, note=''):
    res.append(bool(c)); print(('✓ ' if c else '✗ ') + k + ((' — ' + str(note)[:300]) if note and not c else ''))
def as_pg(cmd):
    return subprocess.run(f"su postgres -c \"{cmd}\"" if ROOT_USER else cmd, shell=True, capture_output=True, text=True)
def psql(sql, role=None):
    pre = f'set role {role};' if role else ''
    r = subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', DB, '-At', '-q', '-X', '-v', 'ON_ERROR_STOP=1'],
                       input=pre + sql, capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else 'ERR:' + r.stderr.strip()[:200]
def run_file(f):
    r = subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', DB, '-q', '-X', '-v', 'ON_ERROR_STOP=1', '-f', f], capture_output=True, text=True)
    return r.returncode, r.stderr
K = lambda s: hashlib.sha256(s.encode()).hexdigest()

if os.path.exists(D):
    as_pg(f"{B}/pg_ctl -D {D} stop -m immediate"); shutil.rmtree(D, ignore_errors=True)
pgenv.must(as_pg(f"{B}/initdb -D {D} -A trust -U postgres -E UTF8 --locale={pgenv.LOCALE}"), 'initdb')
pgenv.must(as_pg(f"{B}/pg_ctl -D {D} -o '-p {PORT} -k /tmp -c max_connections=120' -l {D}/log start"), 'pg_ctl start', f'{D}/log')
time.sleep(2)
try:
    subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-qXc', f'create database {DB}'], check=True)
    psql("create role anon nologin; create role authenticated nologin; create role service_role nologin bypassrls;"
         "grant usage on schema public to anon, authenticated, service_role;")
    rc, err = run_file(os.path.join(MIG, '027_otp_rate_limit.sql'))
    ok('027 применяется', rc == 0, err)
    psql("grant usage on schema sob_private to service_role;")   # как в Supabase: схема видна сервисной роли

    # доступ
    for role in ('anon', 'authenticated'):
        ok(f'{role}: чтение таблицы запрещено', 'permission denied' in psql('select * from sob_private.otp_rate;', role))
        ok(f'{role}: otp_rate_hit запрещён', 'permission denied' in psql(f"select * from public.otp_rate_hit('{K('a')}',5,60);", role))
        ok(f'{role}: otp_rate_peek запрещён', 'permission denied' in psql(f"select * from public.otp_rate_peek('{K('a')}');", role))
        ok(f'{role}: otp_rate_cleanup запрещён', 'permission denied' in psql("select public.otp_rate_cleanup();", role))
    ok('PUBLIC не имеет EXECUTE', psql("select bool_or(has_function_privilege('public', p.oid, 'EXECUTE')) from pg_proc p where proname like 'otp_rate_%';") == 'f')
    ok('RLS включён, политик нет', psql("select relrowsecurity::text || ':' || (select count(*) from pg_policy where polrelid = c.oid) from pg_class c where oid = 'sob_private.otp_rate'::regclass;") == 'true:0')
    ok('функции: SECURITY DEFINER и пустой search_path',
       psql("select bool_and(prosecdef and proconfig = array['search_path=\"\"']) from pg_proc where proname like 'otp_rate_%';") == 't')
    cols = psql("select string_agg(column_name, ',' order by ordinal_position) from information_schema.columns where table_schema='sob_private' and table_name='otp_rate';")
    ok('в таблице нет IP и почты (только ключ, окно, счётчик, время)', cols == 'key,window_start,hits,last_hit,updated_at', cols)
    ok('сырой IP вместо ключа отклоняется', 'bad key' in psql("select * from public.otp_rate_hit('203.0.113.5',5,60);", 'service_role'))
    ok('почта вместо ключа отклоняется', 'bad key' in psql("select * from public.otp_rate_hit('a@b.de',5,60);", 'service_role'))
    ok('недопустимый лимит отклоняется', 'bad limit' in psql(f"select * from public.otp_rate_hit('{K('x')}',0,60);", 'service_role'))

    # последовательный лимит
    k = K('seq')
    out = [psql(f"select allowed from public.otp_rate_hit('{k}',20,3600);", 'service_role') for _ in range(21)]
    ok('последовательно: 20 разрешено, 21-й отклонён', out[:20] == ['t'] * 20 and out[20] == 'f', out[-3:])
    ra = psql(f"select retry_after from public.otp_rate_hit('{k}',20,3600);", 'service_role')
    ok('retry_after у отклонённого > 0 и ≤ окна', ra.isdigit() and 0 < int(ra) <= 3600, ra)
    lh1 = psql(f"select last_hit from public.otp_rate_peek('{k}');", 'service_role')
    psql(f"select * from public.otp_rate_hit('{k}',20,3600);", 'service_role')
    ok('отклонённый запрос не сдвигает last_hit', psql(f"select last_hit from public.otp_rate_peek('{k}');", 'service_role') == lh1)

    # сброс окна без ожидания
    psql(f"update sob_private.otp_rate set window_start = now() - interval '2 hours' where key = '{k}';")
    r = psql(f"select allowed::text || ':' || hits from public.otp_rate_hit('{k}',20,3600);", 'service_role')
    ok('после конца окна счёт начинается заново', r == 'true:1', r)

    # параллельно: 60 соединений, лимит 20
    kp = K('par')
    def one(_):
        return psql(f"select allowed from public.otp_rate_hit('{kp}',20,3600);", 'service_role')
    with ThreadPoolExecutor(max_workers=60) as ex:
        outs = list(ex.map(one, range(60)))
    allowed = outs.count('t'); errors = [o for o in outs if o.startswith('ERR')]
    ok('параллельно 60 запросов при лимите 20: разрешено ровно 20', allowed == 20 and not errors, f'разрешено {allowed}, ошибок {len(errors)} {errors[:1]}')
    ok('параллельно: счётчик = 60 (ни один запрос не потерян)', psql(f"select hits from public.otp_rate_peek('{kp}');", 'service_role') == '60')

    # очистка
    psql(f"insert into sob_private.otp_rate values ('{K('old')}', now() - interval '3 days', 3, null, now() - interval '3 days');")
    n = psql("select public.otp_rate_cleanup();", 'service_role')
    ok('очистка удаляет записи старше 2 суток', n == '1' and psql(f"select count(*) from sob_private.otp_rate where key = '{K('old')}';") == '0', n)
    ok('очистка не трогает свежие записи', psql(f"select count(*) from sob_private.otp_rate where key = '{kp}';") == '1')

    # откат и повторное применение
    rc, err = run_file(os.path.join(MIG, '027_rollback.sql'))
    ok('откат удаляет таблицу и функции', rc == 0 and psql("select to_regclass('sob_private.otp_rate') is null and to_regproc('public.otp_rate_hit') is null;") == 't', err)
    rc, err = run_file(os.path.join(MIG, '027_otp_rate_limit.sql'))
    ok('повторное применение после отката', rc == 0, err)
    rc, err = run_file(os.path.join(MIG, '027_otp_rate_limit.sql'))
    ok('применение дважды подряд не падает', rc == 0, err)
finally:
    as_pg(f"{B}/pg_ctl -D {D} stop -m immediate")

print(f'ИТОГО {sum(res)} / {len(res)}')
sys.exit(0 if res and all(res) else 1)
