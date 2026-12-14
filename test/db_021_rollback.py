"""Откат миграции 021 на изолированном PostgreSQL 16 (рабочая база НЕ затрагивается).

Проверяет автоматически:
  1. до 021 политика m_read — определение 018 (снимок pg_policies);
  2. 021 меняет политику (снимок отличается);
  3. 021_rollback.sql выполняется без ошибок и возвращает политику ровно к снимку 018 (текст совпадает);
  4. поведение после отката совпадает с 018: приглашение без группы видно гостю (известная регрессия 018);
  5. повторное применение 021 возвращает исправление: гость не видит приглашение, автор видит;
  6. повторный откат снова даёт определение 018 (откат идемпотентен по определению политики).

Запуск:  python3 test/db_021_rollback.py
"""
import subprocess, os, shutil, time, sys
import pgenv

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIG = os.path.join(ROOT, 'migrations')
B = pgenv.pg_bin(); D = '/tmp/sob_pg021'; PORT = '5499'
res = {}


def ok(k, cond, note=''):
    res[k] = bool(cond)
    print(('✓ ' if cond else '✗ ') + k + ((' — ' + str(note)) if note and not cond else ''))


def sh(cmd): return subprocess.run(cmd, shell=True, capture_output=True, text=True)


def psql(sql, who=None, stop=True):
    pre = ''
    if who:
        role = 'anon' if who == 'anon' else 'authenticated'
        pre = f"set role {role};" + (f"set request.jwt.claim.sub = '{WHO[who]}';" if who in WHO else '')
    r = subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', 'rb021', '-At', '-F', '|', '-q',
                        '-v', 'ON_ERROR_STOP=1'], input=pre + sql, capture_output=True, text=True)
    if stop and r.returncode:
        raise SystemExit('SQL: ' + r.stderr[:400])
    return (r.stdout.strip() if r.returncode == 0 else "ERR:" + r.stderr.strip()[:200])


def file_psql(rel):
    return subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', 'rb021', '-q', '-v', 'ON_ERROR_STOP=1'],
                          input='set check_function_bodies=false;\n' + open(os.path.join(MIG, rel), encoding='utf-8').read(),
                          capture_output=True, text=True)


def load(rel):
    sql = ''.join(l for l in open(os.path.join(MIG, rel), encoding='utf-8')
                  if not l.lower().startswith(('create extension if not exists http', 'create extension if not exists pg_cron')))
    r = subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', 'rb021', '-q', '-v', 'ON_ERROR_STOP=1'],
                       input='set check_function_bodies=false;\n' + sql, capture_output=True, text=True)
    if r.returncode: raise SystemExit(rel + ': ' + r.stderr[:400])


def policy_def():
    return psql("select coalesce(qual,'')||' || '||coalesce(with_check,'') from pg_policies where schemaname='public' and tablename='meets' and policyname='m_read';")


WHO = {'anon': '00000000-0000-0000-0000-0000000e0001', 'author': '00000000-0000-0000-0000-0000000e0002'}

pgenv.as_pg(f"{B}/pg_ctl -D {D} stop -m immediate")
D = pgenv.fresh_dir(D)
if os.geteuid() == 0: sh(f"chown -R postgres {D} 2>/dev/null")
r = pgenv.as_pg(f"{B}/initdb -D {D} -A trust -U postgres -E UTF8 --locale={pgenv.LOCALE}")
if r.returncode:
    print('initdb недоступен:', r.stderr[:200]); raise SystemExit(2)
r = pgenv.as_pg(f"{B}/pg_ctl -D {D} -o '-p {PORT} -k /tmp -c max_connections=30' -l {D}/log start")
time.sleep(2)
subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-qc', 'create database rb021'], check=True)


def su(sql): return psql(sql)


su("""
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

# миграции до 021 — тот же порядок и набор, что в db_visibility.py с флагами 017 и 018
for f in sorted(os.listdir(MIG)):
    n = f[:3]
    if not (f.endswith('.sql') and n.isdigit()): continue
    if '_rollback' in f or '_verify' in f or '_precheck' in f: continue
    want = n <= '011' or n in ('014', '015') or f in ('012_open_locations.sql', '013_private_place_details.sql') or n in ('017', '018')
    if want: load(f)
su("insert into auth.users(id,email,email_confirmed_at) values "
   f"('{WHO['anon']}','a@x.de',now()),('{WHO['author']}','b@x.de',now());")
su("insert into profiles(uid,name) select id,'U'||left(id::text,4) from auth.users on conflict do nothing;")
AUTH = WHO['author']
su(f"insert into meets(t,type,category,place_kind,lat,lng,area,host,starts_at,ends_at,vis,uid,cell_id) values "
   f"('Приглашение','home','other','other',54.3,10.1,'Центр','A',now()+interval '1 day',now()+interval '1 day 2 hours','invite','{AUTH}',null);")

snap018 = policy_def()
ok('до 021: m_read присутствует', snap018 != '', snap018)
ok('до 021: гость видит собрание по приглашению без группы (регрессия 018)',
   psql("select count(*) from meets where t='Приглашение';", 'anon') == '1')

# 2. применить 021
r = file_psql('021_meet_invite_visibility.sql')
ok('021 применяется без ошибок', r.returncode == 0, r.stderr[:200])
snap021 = policy_def()
ok('021 меняет определение политики', snap021 != snap018)
ok('после 021: гость не видит приглашение', psql("select count(*) from meets where t='Приглашение';", 'anon') == '0')

# 3. откат 021
r = file_psql('021_rollback.sql')
ok('021_rollback.sql выполняется без ошибок', r.returncode == 0, r.stderr[:200])
ok('после отката определение m_read совпадает с 018 побайтно', policy_def() == snap018,
   'ожидалось: ' + snap018[:120])
ok('после отката гость снова видит приглашение (как 018)',
   psql("select count(*) from meets where t='Приглашение';", 'anon') == '1')
ok('после отката автор видит собрание', psql("select count(*) from meets where t='Приглашение';", 'author') == '1')

# 4. повторное применение 021 (регрессия отката)
r = file_psql('021_meet_invite_visibility.sql')
ok('повторное применение 021 без ошибок', r.returncode == 0, r.stderr[:200])
ok('после повторного 021 определение совпадает с первым применением', policy_def() == snap021)
ok('после повторного 021 гость не видит приглашение', psql("select count(*) from meets where t='Приглашение';", 'anon') == '0')

# 5. второй откат снова даёт 018
r = file_psql('021_rollback.sql')
ok('второй откат без ошибок', r.returncode == 0, r.stderr[:200])
ok('второй откат даёт определение 018', policy_def() == snap018)

pgenv.as_pg(f"{B}/pg_ctl -D {D} stop -m fast")
print(f"ИТОГО {sum(res.values())} / {len(res)}")
raise SystemExit(0 if all(res.values()) else 1)
