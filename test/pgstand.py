"""Общий изолированный стенд PostgreSQL для тестов базы: заглушки Supabase + миграции 001–024 (+ выбранные).
Рабочая база не затрагивается: кластер в /tmp, сокет /tmp, свой порт.

    from pgstand import Stand
    with Stand(port='5470', name='cap', extra=['026_meet_capacity_lock.sql']) as st:
        st.sql("..."); st.q("select 1"); st.as_user(uid, "insert ...")
"""
import os, shutil, subprocess, time
import pgenv

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIG = os.path.join(ROOT, 'migrations')
STUBS = """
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
"""


class Stand:
    def __init__(self, port, name, extra=()):
        self.port, self.dir, self.db, self.extra = str(port), f'/tmp/sob_{name}', name, list(extra)
        self.bin = pgenv.pg_bin(); self.root_user = os.geteuid() == 0

    def _as_pg(self, cmd):
        return subprocess.run(f"su postgres -c \"{cmd}\"" if self.root_user else cmd, shell=True, capture_output=True, text=True)

    def __enter__(self):
        if os.path.exists(self.dir):
            self._as_pg(f"{self.bin}/pg_ctl -D {self.dir} stop -m immediate"); shutil.rmtree(self.dir, ignore_errors=True)
        pgenv.must(self._as_pg(f"{self.bin}/initdb -D {self.dir} -A trust -U postgres -E UTF8 --locale={pgenv.LOCALE}"), 'initdb')
        pgenv.must(self._as_pg(f"{self.bin}/pg_ctl -D {self.dir} -o '-p {self.port} -k /tmp -c max_connections=100' -l {self.dir}/log start"), 'pg_ctl start', f'{self.dir}/log')
        for _ in range(50):
            if subprocess.run(['pg_isready', '-h', '/tmp', '-p', self.port], capture_output=True).returncode == 0: break
            time.sleep(0.2)
        subprocess.run(['psql', '-h', '/tmp', '-p', self.port, '-U', 'postgres', '-qXc', f'create database {self.db}'], check=True, capture_output=True)
        self.must(STUBS, 'заглушки')
        self.loaded = []
        for f in sorted(os.listdir(MIG)):
            num = f[:3]
            if not (f.endswith('.sql') and num.isdigit()) or any(k in f for k in ('_rollback', '_verify', '_precheck', '_backup', '_export')):
                continue
            if num == '019' or num >= '025':
                continue
            if f.startswith(('020_', '021_')):
                bk = os.path.join(ROOT, 'tools', 'backup_020_policies.sql' if f.startswith('020_') else 'backup_021_policies.sql')
                self.must(open(bk, encoding='utf-8').read(), os.path.basename(bk))
            self._load(f)
        for f in self.extra:
            self._load(f)
        return self

    def _load(self, f):
        sql = ''.join(l for l in open(os.path.join(MIG, f), encoding='utf-8')
                      if not l.lower().startswith(('create extension if not exists http', 'create extension if not exists pg_cron')))
        self.must(sql, f); self.loaded.append(f)

    def __exit__(self, *a):
        self._as_pg(f"{self.bin}/pg_ctl -D {self.dir} stop -m immediate")

    def run(self, sql, stop=False):
        return subprocess.run(['psql', '-h', '/tmp', '-p', self.port, '-U', 'postgres', '-d', self.db, '-At', '-q', '-X', '-v', 'ON_ERROR_STOP=1'],
                              input='set check_function_bodies=false;\n' + sql, capture_output=True, text=True)

    def must(self, sql, what='SQL'):
        r = self.run(sql)
        if r.returncode:
            raise SystemExit(f'{what}: {r.stderr[:400]}')
        return r.stdout.strip()

    def q(self, sql):
        return self.must(sql)

    def as_user(self, uid, sql, sleep=0):
        """Выполнить SQL от имени пользователя (роль authenticated, auth.uid() = uid) в одной транзакции."""
        tail = f'select pg_sleep({sleep});' if sleep else ''
        return self.run(f"begin; set local role authenticated; set local request.jwt.claim.sub = '{uid}'; {sql} {tail} commit;")

    def parallel_as(self, jobs, sleep=1):
        """jobs: [(uid, sql)] — одновременно, каждая в своей транзакции с паузой до фиксации. Возвращает stderr каждой."""
        procs = [subprocess.Popen(['psql', '-h', '/tmp', '-p', self.port, '-U', 'postgres', '-d', self.db, '-X', '-q', '-v', 'ON_ERROR_STOP=1'],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for _ in jobs]
        for p, (uid, sql) in zip(procs, jobs):
            p.stdin.write(f"begin; set local role authenticated; set local request.jwt.claim.sub = '{uid}'; {sql}; select pg_sleep({sleep}); commit;\n")
            p.stdin.close()
        return [p.communicate()[1] for p in procs]

    def users(self, ids):
        self.must('insert into auth.users(id,email,email_confirmed_at) values ' + ','.join(f"('{u}','{u[-6:]}@x.de',now())" for u in ids) + ';')
