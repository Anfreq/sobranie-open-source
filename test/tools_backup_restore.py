"""Проверка tools/backup_and_verify.sh на изолированном PostgreSQL (рабочая база не используется).
«Рабочая» база здесь — локальный кластер с паролем и схемой, как в Supabase: заглушки auth/storage, миграции 001–011
(+012/013), тестовые пользователи, собрания, заявки, ячейки, адреса.
Сценарии:
  1. копия + восстановление → «ВОССТАНОВЛЕНИЕ ПРОВЕРЕНО», код 0, число строк и RLS совпадают;
  2. пароль не попадает ни в файлы копии, ни в вывод, временный .pgpass удалён;
  3. к «рабочей» базе — только чтение: ни одна строка не изменилась;
  4. испорченный файл копии обнаруживается (контрольная сумма / pg_restore);
  5. pg_dump старше сервера — скрипт останавливается (проверка версии на поддельном pg_dump).
Запуск: python3 test/tools_backup_restore.py"""
import subprocess, os, sys, shutil, time, tempfile, glob
import pgenv
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIG = os.path.join(ROOT, 'migrations'); SCRIPT = os.path.join(ROOT, 'tools', 'backup_and_verify.sh')
B = pgenv.pg_bin(); D = '/tmp/sob_pgbak'; PORT = '5496'; PW = 'Sup3r:Secret@Pass/word'
res = []
def ok(k, v, note=''):
    res.append(bool(v)); print(('✓ ' if v else '✗ ') + k + (('  — ' + str(note)[:300]) if note and not v else ''))
ROOT_USER = os.geteuid() == 0
def sh(cmd): return subprocess.run(cmd, shell=True, capture_output=True, text=True)
def as_pg(cmd): return sh(f"su postgres -c \"{cmd}\"") if ROOT_USER else sh(cmd)
def psql(sql):
    r = subprocess.run(['psql', '-h', '127.0.0.1', '-p', PORT, '-U', 'postgres', '-d', 'postgres', '-At', '-v', 'ON_ERROR_STOP=1', '-q'],
                       input='set check_function_bodies=false;\n' + sql, capture_output=True, text=True, env={**os.environ, 'PGPASSWORD': PW})
    if r.returncode: raise RuntimeError(r.stderr[:400])
    return r.stdout.strip()

as_pg(f"{B}/pg_ctl -D {D} stop -m immediate"); D = pgenv.fresh_dir(D)
if ROOT_USER: shutil.chown(D, 'postgres')
pwf = '/tmp/sob_pgbak_pw'; open(pwf, 'w').write(PW); os.chmod(pwf, 0o644)
pgenv.must(as_pg(f"{B}/initdb -D {D} -A scram-sha-256 --pwfile={pwf} -U postgres -E UTF8 --locale={pgenv.LOCALE}"), 'initdb')
os.remove(pwf)
pgenv.must(as_pg(f"{B}/pg_ctl -D {D} -o '-p {PORT} -k /tmp -c listen_addresses=127.0.0.1' -l {D}/log -w start"), 'pg_ctl start', f'{D}/log')
psql("""
create role anon nologin; create role authenticated nologin; create role service_role nologin bypassrls;
grant usage on schema public to anon, authenticated, service_role;
alter default privileges in schema public grant all on tables to anon, authenticated, service_role;
alter default privileges in schema public grant all on functions to anon, authenticated, service_role;
alter default privileges in schema public grant all on sequences to anon, authenticated, service_role;
create schema auth; grant usage on schema auth to anon, authenticated;
create table auth.users(instance_id uuid, id uuid primary key, aud varchar(255), role varchar(255), email varchar(255), encrypted_password varchar(255),
  email_confirmed_at timestamptz, raw_app_meta_data jsonb, raw_user_meta_data jsonb default '{}', created_at timestamptz default now(), updated_at timestamptz,
  phone text unique, is_anonymous boolean not null default false, confirmed_at timestamptz generated always as (email_confirmed_at) stored);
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
for f in sorted(os.listdir(MIG)):
    if f[:3].isdigit() and f.endswith('.sql') and f[:3] <= '013' and '_rollback' not in f and '_verify' not in f and 'backup' not in f:
        sql = ''.join(l for l in open(os.path.join(MIG, f), encoding='utf-8') if not l.lower().startswith(('create extension if not exists http', 'create extension if not exists pg_cron')))
        psql(sql)
H = '00000000-0000-0000-0000-0000000000a1'; G = '00000000-0000-0000-0000-0000000000b2'
psql(f"""insert into auth.users(id,email,encrypted_password,email_confirmed_at) values ('{H}','h@x.de','$2a$10$hash',now()),('{G}','g@x.de','$2a$10$hash2',now());
insert into profiles(uid,name) values ('{H}','Ведущий'),('{G}','Гость') on conflict do nothing;
insert into storage.buckets(id,name,public) values ('evidence','evidence',false) on conflict do nothing;
insert into storage.objects(bucket_id,name,owner) values ('evidence','{H}/1.pdf','{H}');""")
for i in range(25):
    mid = psql(f"set role authenticated; set request.jwt.claim.sub='{H}'; insert into meets(t,type,category,place_kind,lat,lng,area,host,starts_at,ends_at,vis) values "
               f"('Собрание {i}','home','cell','{['home','cafe','park'][i%3]}',54.3{i:02d},10.1{i:02d},'Вик','Ведущий',now()+interval '1 day',now()+interval '1 day 2 hours','{['approved','all'][i%2]}') returning id;").splitlines()[-1]
    psql(f"set role authenticated; set request.jwt.claim.sub='{H}'; insert into meet_private(meet_id,addr,lat,lng) values ({mid},'Feldstr. {i}',54.3,10.1);")
    psql(f"set role authenticated; set request.jwt.claim.sub='{G}'; insert into meet_reqs(meet_id,uid,name) values ({mid},'{G}','г');")
before = psql("select string_agg(t||'='||n, ',' order by t) from (select 'meets' t, count(*)::text||max(xmin::text) n from meets union all select 'reqs', count(*)::text from meet_reqs union all select 'priv', count(*)::text from meet_private) x;")
print('«рабочая» база готова:', before)

URL = f"postgresql://postgres:{PW.replace(':', '%3A').replace('@', '%40').replace('/', '%2F')}@127.0.0.1:{PORT}/postgres?sslmode=disable"
OUTDIR = tempfile.mkdtemp(prefix='sobbak_')
env = {**os.environ, 'SOB_MODE': 'local', 'SOB_DB_URL': URL, 'SOB_BACKUP_DIR': OUTDIR, 'PGBIN': B}   # local: только 127.0.0.1 (тестовый стенд)
env.pop('PGPASSWORD', None)
# initdb не запускается от root: в песочнице скрипт выполняется от обычного пользователя (как на ноутбуке и в CI)
RUNSCRIPT = SCRIPT
if ROOT_USER:
    RUNSCRIPT = '/tmp/sob_backup_and_verify.sh'; shutil.copy(SCRIPT, RUNSCRIPT); os.chmod(RUNSCRIPT, 0o755)
def run(e, timeout=300):
    if ROOT_USER:
        for k in ('SOB_BACKUP_DIR',):
            if e.get(k): shutil.chown(e[k], 'postgres')
        if os.path.isdir(e['PGBIN']) and e['PGBIN'] != B: sh(f"chown -R postgres {e['PGBIN']}")
        keep = {k: e[k] for k in ('SOB_MODE', 'SOB_DB_URL', 'SOB_BACKUP_DIR', 'PGBIN') if k in e}
        return subprocess.run(['runuser', '-u', 'postgres', '--', 'env', 'HOME=/tmp', 'PATH=/usr/bin:/bin'] + [f'{k}={v}' for k, v in keep.items()] + ['bash', RUNSCRIPT],
                              capture_output=True, text=True, timeout=timeout, cwd='/tmp')
    return subprocess.run(['bash', RUNSCRIPT], capture_output=True, text=True, env=e, timeout=timeout)
r = run(env)
print(r.stdout[-1500:]); print(r.stderr[-800:])
ok('1. копия и пробное восстановление: «ВОССТАНОВЛЕНИЕ ПРОВЕРЕНО», код 0', r.returncode == 0 and 'ВОССТАНОВЛЕНИЕ ПРОВЕРЕНО' in r.stdout, r.stderr)
dirs = glob.glob(os.path.join(OUTDIR, '*')); out = dirs[0] if dirs else ''
files = sorted(os.listdir(out)) if out else []
ok('1. в папке копии есть дампы, контрольные суммы и отчёт', all(x in files for x in ['public.dump', 'auth_users.dump', 'SHA256SUMS', 'VERIFY.txt', 'live_counts.txt']), files)
ok('1. отчёт: result=ok', out and os.path.exists(os.path.join(out, 'VERIFY.txt')) and 'result=ok' in open(os.path.join(out, 'VERIFY.txt')).read())
ok('1. в журнале восстановления нет «already exists» (восстановление в чистую базу, без скрытых ошибок)', out and os.path.exists(os.path.join(out, 'restore_check.log')) and 'already exists' not in open(os.path.join(out, 'restore_check.log')).read() and 'restore_errors=0' in open(os.path.join(out, 'VERIFY.txt')).read())
cnt = open(os.path.join(out, 'live_counts.txt')).read() if out else ''
ok('1. посчитаны собрания, заявки, адреса и пользователи', 'public.meets|25' in cnt and 'public.meet_reqs|25' in cnt and 'auth.users|2' in cnt, cnt[:300])
leak = [f for f in files if PW.encode() in open(os.path.join(out, f), 'rb').read()]
ok('2. пароль не попал ни в один файл копии', not leak, leak)
ok('2. пароль не выведен на экран', PW not in r.stdout + r.stderr)
ok('2. каталог копии закрыт для других пользователей (700)', out and oct(os.stat(out).st_mode & 0o777) == '0o700')
after = psql("select string_agg(t||'='||n, ',' order by t) from (select 'meets' t, count(*)::text||max(xmin::text) n from meets union all select 'reqs', count(*)::text from meet_reqs union all select 'priv', count(*)::text from meet_private) x;")
ok('3. «рабочая» база не изменилась (только чтение)', before == after, (before, after))
leftovers = [p for p in glob.glob('/tmp/tmp*') if os.path.exists(os.path.join(p, 'pgpass'))]
ok('3. временный файл с паролем удалён', not leftovers, leftovers)
# 4. порча файла
if out:
    with open(os.path.join(out, 'public.dump'), 'r+b') as f: f.seek(200); f.write(b'\x00' * 64)
    c = subprocess.run(['sha256sum', '-c', '--quiet', 'SHA256SUMS'], cwd=out, capture_output=True, text=True)
    ok('4. испорченный дамп обнаруживается по контрольной сумме', c.returncode != 0)
# 5. pg_dump старше сервера
fake = tempfile.mkdtemp(prefix='oldpg_')
for t in ['psql', 'pg_restore', 'initdb', 'pg_ctl']: os.symlink(os.path.join(B, t), os.path.join(fake, t))
open(os.path.join(fake, 'pg_dump'), 'w').write('#!/bin/sh\necho "pg_dump (PostgreSQL) 14.9"\n'); os.chmod(os.path.join(fake, 'pg_dump'), 0o755)
r2 = run({**env, 'PGBIN': fake, 'SOB_BACKUP_DIR': tempfile.mkdtemp()}, 120)
ok('5. pg_dump старше сервера — остановка с понятной подсказкой', r2.returncode != 0 and 'старше сервера' in r2.stderr, r2.stderr[-300:])
r3 = run({**env, 'SOB_DB_URL': URL.replace(PW.replace(':', '%3A').replace('@', '%40').replace('/', '%2F'), 'wrong'), 'SOB_BACKUP_DIR': tempfile.mkdtemp()}, 120)
ok('5. неверный пароль — остановка, без копии и без пароля в выводе', r3.returncode != 0 and 'wrong' not in r3.stdout + r3.stderr)
# 6. база меняется во время копирования — скрипт не должен выдать «проверено»
import threading
stop = threading.Event()
def writer():
    while not stop.is_set():
        try: psql(f"set role authenticated; set request.jwt.claim.sub='{H}'; insert into meets(t,type,category,place_kind,lat,lng,area,host,starts_at,ends_at,vis) values ('Во время копии','home','cell','cafe',54.3,10.1,'Вик','В',now()+interval '1 day',now()+interval '1 day 1 hour','all');")
        except Exception: pass
        time.sleep(0.05)
th = threading.Thread(target=writer); th.start()
r4 = run({**env, 'SOB_BACKUP_DIR': tempfile.mkdtemp()}, 300); stop.set(); th.join()
ok('6. база меняется во время копирования — не «проверено», а просьба повторить', r4.returncode != 0 and 'менялись данные' in r4.stderr and 'ВОССТАНОВЛЕНИЕ ПРОВЕРЕНО' not in r4.stdout, (r4.stdout[-300:], r4.stderr[-300:]))
shutil.rmtree(OUTDIR, ignore_errors=True); shutil.rmtree(fake, ignore_errors=True)
as_pg(f"{B}/pg_ctl -D {D} stop -m fast")
print(f'\nИТОГО {sum(res)} / {len(res)}'); sys.exit(0 if all(res) else 1)
