"""Конкурентная запись на изолированном PostgreSQL (рабочая база НЕ затрагивается).

Проверка: мероприятие с вместимостью 2, шесть пользователей одновременно записываются (meet_reqs, статус ok).
Ожидание: не больше 2 подтверждённых мест. Внутри транзакции после вставки пауза, чтобы окно гонки
было широким и результат воспроизводился, а не зависел от случая.

Стенд: миграции 001–024 + заглушки Supabase, как в db_write_grants.py. Порт 5497, каталог /tmp/sob_conc.
Запуск: python3 test/db_concurrency_test.py
"""
import glob, os, subprocess, sys, time, shutil
import pgenv

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIG = os.path.join(ROOT, 'migrations')
B = pgenv.pg_bin(); D = '/tmp/sob_conc'; PORT = '5477'
ROOT_USER = os.geteuid() == 0
res = []
def ok(k, cond, note=''):
    res.append(bool(cond)); print(('✓ ' if cond else '✗ ') + k + (('  — ' + str(note)[:300]) if note and not cond else ''))

def as_pg(cmd):
    return subprocess.run(f"su postgres -c \"{cmd}\"" if ROOT_USER else cmd, shell=True, capture_output=True, text=True)

def psql(sql, db='cc'):
    return subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', db, '-X', '-q', '-v', 'ON_ERROR_STOP=1'],
                          input='set check_function_bodies=false;\n' + sql, capture_output=True, text=True)

def pq(sql, db='cc'):
    r = subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', db, '-At', '-X', '-v', 'ON_ERROR_STOP=1'], input=sql, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stderr[:300])
    return r.stdout.strip()

if os.path.exists(D):
    as_pg(f"{B}/pg_ctl -D {D} stop -m immediate")
    shutil.rmtree(D, ignore_errors=True)
pgenv.must(as_pg(f"{B}/initdb -D {D} -A trust -U postgres -E UTF8 --locale={pgenv.LOCALE}"), 'initdb')
pgenv.must(as_pg(f"{B}/pg_ctl -D {D} -o '-p {PORT} -k /tmp -c max_connections=80' -l {D}/log start"), 'pg_ctl start', f'{D}/log')
time.sleep(2)
try:
    subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-qXc', 'create database cc'], check=True)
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
    # миграции 001–024 (как в db_write_grants); 019 — Библия, 025 не применяется; 026 — исправление гонки (если есть)
    loaded = []
    for f in sorted(os.listdir(MIG)):
        num = f[:3]
        if not (f.endswith('.sql') and num.isdigit()):
            continue
        if any(k in f for k in ('_rollback', '_verify', '_precheck', '_backup', '_export')):
            continue
        if num == '019' or num >= '025':
            continue
        if f.startswith(('020_', '021_')):
            bk = os.path.join(ROOT, 'tools', ('backup_020_policies.sql' if f.startswith('020_') else 'backup_021_policies.sql'))
            rb = subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', 'cc', '-X', '-q', '-v', 'ON_ERROR_STOP=1', '-f', bk], capture_output=True, text=True)
            if rb.returncode:
                raise SystemExit(os.path.basename(bk) + ': ' + rb.stderr[:300])
        sql = ''.join(l for l in open(os.path.join(MIG, f), encoding='utf-8')
                      if not l.lower().startswith(('create extension if not exists http', 'create extension if not exists pg_cron')))
        r = psql(sql)
        if r.returncode:
            raise SystemExit(f + ': ' + r.stderr[:300])
        loaded.append(f)
    print('миграции 001–024: загружено', len(loaded))

    # 026: исправление (если файл существует, он применяется к стенду — но не к рабочей базе)
    fix = os.path.join(MIG, '026_meet_capacity_lock.sql')
    if os.path.exists(fix):
        r = psql(open(fix, encoding='utf-8').read())
        if r.returncode:
            raise SystemExit('026: ' + r.stderr[:300])
        print('026_meet_capacity_lock.sql: применён к стенду')

    OWNER = '00000000-0000-0000-0000-0000000c0001'
    USERS = [f'00000000-0000-0000-0000-0000000c01{i:02d}' for i in range(1, 7)]
    psql(f"insert into auth.users(id,email,email_confirmed_at) values ('{OWNER}','o@x.de',now())" +
         ''.join(f",('{u}','u{i}@x.de',now())" for i, u in enumerate(USERS)) + ';')
    psql(f"insert into cells(name,leader,access,about,rules,schedule,lat,lng,area) values ('Кл','{OWNER}','open','о','п','[]',54.3,10.1,'Центр');")
    cell = pq("select id from cells where name='Кл';")
    psql(f"insert into meets(uid,t,type,lat,lng,starts_at,vis,host,nick,cell_id,capacity,loc_exact) values ('{OWNER}','Вместимость 2','home',54.3,10.1,'2030-01-01T10:00:00Z','all','В','в',{cell},2,true);")
    meet = pq("select id from meets where t='Вместимость 2';")

    # параллельные записи: каждая в своей транзакции, между вставкой и фиксацией пауза 1 с
    procs = []
    for u in USERS:
        sql = (f"begin; set local role authenticated; set local request.jwt.claim.sub = '{u}';"
               f"insert into meet_reqs(meet_id, uid) values ({meet}, '{u}');"
               f"select pg_sleep(1); commit;")
        procs.append(subprocess.Popen(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', 'cc', '-X', '-q', '-v', 'ON_ERROR_STOP=0'],
                                      stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True))
    for p, u in zip(procs, USERS):
        p.stdin.write(f"""set check_function_bodies=false;
begin; set local role authenticated; set local request.jwt.claim.sub = '{u}';
insert into meet_reqs(meet_id, uid) values ({meet}, '{u}');
select pg_sleep(1);
commit;
""")
        p.stdin.close()
    outs = [p.communicate() for p in procs]
    for (o, e), u in zip(outs, USERS):
        if e.strip(): print('  stderr', u[-4:], e.strip()[:200])
    # ждём, чтобы все фиксации завершились
    time.sleep(0.5)
    taken = int(pq(f"select count(*) from meet_reqs where meet_id={meet} and status='ok';"))
    print('  занято мест по данным БД:', taken, '| всего заявок:', pq(f"select count(*) from meet_reqs where meet_id={meet};"))
    rejected = sum(1 for _, e in outs if 'Мест больше нет' in (e or ''))
    ok('одновременные записи: подтверждённых мест ровно 2 (не больше вместимости)', taken == 2,
       f'занято {taken} мест при вместимости 2 из {len(USERS)} заявок, отказов {rejected}')
    ok('одновременные записи: остальные 4 получили отказ «Мест больше нет»', rejected == 4,
       f'отказов {rejected}, занято {taken}')

    # после заполнения новая запись должна быть отклонена (проверка без гонки)
    seq = subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', 'cc', '-X', '-q', '-v', 'ON_ERROR_STOP=1'],
                         input=(f"begin; set local role authenticated; set local request.jwt.claim.sub = '{OWNER}';"
                                f"insert into meet_reqs(meet_id, uid) values ({meet}, '{OWNER}'); commit;"),
                         capture_output=True, text=True)
    ok('последовательная запись после заполнения отклоняется', seq.returncode != 0 and 'Мест больше нет' in seq.stderr,
       seq.stderr[:200] or 'запись прошла')
finally:
    as_pg(f"{B}/pg_ctl -D {D} stop -m immediate")

print(f'ИТОГО {sum(res)} / {len(res)}')
sys.exit(0 if res and all(res) else 1)
