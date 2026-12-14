"""Безопасность базы «Собрания» на изолированном PostgreSQL 16 (рабочая база НЕ затрагивается).
Схема = миграции 001–011 (как на сервере сейчас) + заглушки Supabase (роли anon/authenticated, auth.uid()).
Проверяет: повышение привилегий, чужие данные, приватность, анонимные молитвы, одновременную работу пользователей.
Запуск: python3 test/db_security.py"""
import subprocess, os, json, shutil, time, threading
import pgenv
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIG = os.path.join(ROOT, 'migrations')
B = pgenv.pg_bin(); D = '/tmp/sob_pgsec'; PORT = '5497'
A = '00000000-0000-0000-0000-0000000000a1'; V = '00000000-0000-0000-0000-0000000000b2'; C = '00000000-0000-0000-0000-0000000000c3'
res = {}
def ok(k, v, note=''):
    res[k] = bool(v); print(('✓ ' if v else '✗ ') + k + (('  — ' + str(note)[:200]) if note and not v else ''))
def sh(cmd): return subprocess.run(cmd, shell=True, capture_output=True, text=True)
ROOT_USER = os.geteuid() == 0
def as_pg(cmd):
    # под root (песочница) — от имени postgres; в GitHub Actions (обычный пользователь) — от текущего пользователя
    return sh(f"su postgres -c \"{cmd}\"") if ROOT_USER else sh(cmd)
def pre(who):
    if who == 'anon': return "set role anon; set request.jwt.claim.sub=''; set request.jwt.claims='{}';\n"
    if who: return f"set role authenticated; set request.jwt.claim.sub='{who}'; set request.jwt.claims='{json.dumps({'sub': who, 'is_anonymous': False})}';\n"
    return ''
def psql(sql, who=None, stop=True):
    r = subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', 'sob', '-At', '-F', '|', '-q', '-v', 'ON_ERROR_STOP=1'],   # код выхода ≠ 0 при любой ошибке SQL
                       input=pre(who) + sql, capture_output=True, text=True)
    if stop and r.returncode: raise RuntimeError(r.stderr.strip()[:400])
    return r.stdout.strip() if stop else (r.returncode, r.stdout.strip(), r.stderr.strip())
def attempt(sql, who):
    """Попытка атаки: True, если база её ОТКЛОНИЛА (ошибка доступа или 0 затронутых строк)."""
    code, out, err = psql(sql, who, stop=False)
    return code != 0 or out.strip() in ('', '0')
def su(sql): return psql(sql)

# ---------- изолированный кластер ----------
as_pg(f"{B}/pg_ctl -D {D} stop -m immediate"); D = pgenv.fresh_dir(D)
if ROOT_USER: shutil.chown(D, 'postgres')
pgenv.must(as_pg(f"{B}/initdb -D {D} -A trust -U postgres -E UTF8 --locale={pgenv.LOCALE}"), 'initdb')
pgenv.must(as_pg(f"{B}/pg_ctl -D {D} -o '-p {PORT} -k /tmp -c max_connections=60' -l {D}/log start"), 'pg_ctl start', f'{D}/log'); time.sleep(2)
subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-qc', 'create database sob'], check=True)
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
USERS = [A, V, C] + [f'00000000-0000-0000-0000-0000000001{i:02d}' for i in range(20)]
su("insert into auth.users(id,email,email_confirmed_at) values " + ','.join(f"('{u}','u{i}@x.de',now())" for i, u in enumerate(USERS)) + ";")
loaded = []
for f in sorted(os.listdir(MIG)):
    if f[:3].isdigit() and f.endswith('.sql') and (f[:3] <= '011' or f[:3] in ('014', '015') or (f[:3] == '016' and os.environ.get('SOB_016') == '1')) and '_rollback' not in f and '_verify' not in f:
        # внешние расширения Supabase (http, pg_cron) в изоляции недоступны: их строки пропускаются, тела функций не компилируются заранее
        sql = ''.join(l for l in open(os.path.join(MIG, f), encoding='utf-8') if not l.lower().startswith(('create extension if not exists http', 'create extension if not exists pg_cron')))
        r = subprocess.run(['psql', '-h', '/tmp', '-p', PORT, '-U', 'postgres', '-d', 'sob', '-q', '-v', 'ON_ERROR_STOP=1'], input='set check_function_bodies=false;\n' + sql, capture_output=True, text=True)
        if r.returncode: raise SystemExit(f + ': ' + r.stderr[:400])
        loaded.append(f[:3])
print('миграции загружены:', ', '.join(loaded))
su("insert into profiles(uid,name) select id,'U'||left(id::text,4) from auth.users on conflict do nothing;")

# ---------- данные жертвы V ----------
mid = psql("insert into meets(t,type,category,place_kind,lat,lng,area,host,starts_at,ends_at,vis) values ('Закрытая встреча','home','cell','home',54.3,10.1,'Вик','V',now()+interval '1 day',now()+interval '1 day 2 hours','approved') returning id;", V).splitlines()[-1]
psql(f"insert into meet_private(meet_id,addr,lat,lng) values ({mid},'Секретный адрес 7',54.30123,10.10123);", V)
cid = psql("insert into cells(name,leader,access,lat,lng,area) values ('Закрытая ячейка','" + V + "','closed',54.3,10.1,'Вик') returning id;", V).splitlines()[-1]
pid = psql("insert into prayers(who,anon,t) values ('Аноним',true,'Помолитесь за мою семью') returning id;", V).splitlines()[-1]
rv = psql("insert into role_verifications(role,note) values ('pastor','прошу') returning id;", A).splitlines()[-1]
chat = su(f"insert into chats(kind,title) values ('dm','личный') returning id;").splitlines()[-1]
su(f"insert into chat_members(chat_id,uid) values ({chat},'{V}'),({chat},'{C}'); insert into messages(chat_id,uid,t) values ({chat},'{V}','Личное сообщение');")

su(f"insert into churches(name,created_by) values ('Церковь Благодать','{V}');")
print('— контроль: законные действия владельца работают (иначе «защита» могла бы пройти случайно) —')
ok('контроль: ведущий меняет своё собрание', psql(f"update meets set area='Вик-2' where id={mid} returning 1;", V) == '1')
ok('контроль: ведущий видит точный адрес своего собрания', psql(f"select count(*) from meet_private where meet_id={mid};", V) == '1')
ok('контроль: участник чата читает сообщения', psql(f"select count(*) from messages where chat_id={chat};", C) == '1')
ok('контроль: участник чата пишет в чат', psql(f"insert into messages(chat_id,t) values ({chat},'ответ') returning 1;", C) == '1')
ok('контроль: пользователь подаёт заявку на собрание', psql(f"insert into meet_reqs(meet_id) values ({mid}) returning status;", C) == 'wait')
ok('контроль: ведущий одобряет заявку', psql(f"update meet_reqs set status='ok' where meet_id={mid} and uid='{C}' returning 1;", V) == '1')
ok('контроль: одобренный участник видит точный адрес', psql(f"select count(*) from meet_private where meet_id={mid};", C) == '1')
print('— повышение привилегий —')
ok('нельзя сделать себя создателем (app_admins)', attempt(f"insert into app_admins(uid) values ('{A}');", A) and su(f"select count(*) from app_admins where uid='{A}'") == '0')
ok('нельзя сделать себя модератором', attempt(f"insert into app_moderators(uid) values ('{A}');", A) and su(f"select count(*) from app_moderators where uid='{A}'") == '0')
ok('нельзя одобрить собственную заявку на роль', attempt(f"update role_verifications set status='approved' where id={rv} returning 1;", A) and su(f"select status from role_verifications where id={rv}") == 'pending')
ok('нельзя вызвать проверку ролей (mod_review_role)', attempt(f"select mod_review_role({rv},'approved','');", A) and su(f"select status from role_verifications where id={rv}") == 'pending')
psql(f"update profiles set verified=true where uid='{A}';", A, stop=False)
ok('нельзя самому поставить «проверенный» профиль', su(f"select coalesce(verified,false) from profiles where uid='{A}'") in ('f', 'false'))
code, _, _ = psql(f"update profiles set roles='{{pastor}}' where uid='{A}';", A, stop=False)
ok('нельзя самому вписать себе роль «пастор»', 'pastor' not in su(f"select coalesce(roles::text,'') from profiles where uid='{A}'"))
ok('нельзя стать сотрудником чужой церкви', attempt(f"insert into church_staff(church_id,uid,is_admin) select id,'{A}',true from churches limit 1 returning 1;", A))
ok('нельзя вызвать notify() (рассылка уведомлений от чужого имени)', attempt(f"select notify('{V}','x','Взлом','','');", A) and su(f"select count(*) from notifications where title='Взлом'") == '0')
ok('нельзя создать уведомление другому человеку', attempt(f"insert into notifications(uid,kind,title) values ('{V}','x','спам') returning 1;", A))

print('— чужие данные —')
ok('нельзя изменить чужое собрание', attempt(f"update meets set t='взлом' where id={mid} returning 1;", A) and su(f"select t from meets where id={mid}") == 'Закрытая встреча')
ok('нельзя удалить чужое собрание', attempt(f"delete from meets where id={mid} returning 1;", A))
ok('нельзя изменить чужой профиль', attempt(f"update profiles set name='взлом' where uid='{V}' returning 1;", A))
ok('точный адрес закрытого собрания не виден без одобрения', psql(f"select count(*) from meet_private where meet_id={mid};", A, stop=False)[1] in ('0', ''))
ok('нельзя самому одобрить свою заявку на чужое собрание', attempt(f"insert into meet_reqs(meet_id,status) values ({mid},'ok') returning 1;", A) or su(f"select coalesce(max(status),'') from meet_reqs where meet_id={mid} and uid='{A}'") != 'ok')
psql(f"insert into meet_reqs(meet_id) values ({mid});", A, stop=False)
ok('нельзя одобрить заявку на чужое собрание', attempt(f"update meet_reqs set status='ok' where meet_id={mid} and uid='{A}' returning 1;", A) and su(f"select status from meet_reqs where meet_id={mid} and uid='{A}'") == 'wait')
psql(f"insert into cell_members(cell_id,uid,role,status) values ({cid},'{A}','leader','ok');", A, stop=False)
row = su(f"select role||'/'||status from cell_members where cell_id={cid} and uid='{A}'")
ok('вступая в закрытую ячейку, нельзя сразу стать лидером или участником', row in ('', 'member/wait'), row)
ok('нельзя изменить закрытую ячейку, не будучи лидером', attempt(f"update cells set name='взлом' where id={cid} returning 1;", A))
ok('чужие личные сообщения не видны', psql(f"select count(*) from messages where chat_id={chat};", A, stop=False)[1] in ('0', ''))
ok('нельзя добавить себя в чужой чат', attempt(f"insert into chat_members(chat_id,uid) values ({chat},'{A}') returning 1;", A))
ok('нельзя написать в чужой чат', attempt(f"insert into messages(chat_id,t) values ({chat},'взлом') returning 1;", A))
ok('жалобы видят только модераторы', psql("select count(*) from reports;", A, stop=False)[1] in ('0', ''))
ok('журнал модерации закрыт', psql("select count(*) from moderation_log;", A, stop=False)[1] in ('0', ''))
ok('таблица пользователей auth.users закрыта', attempt("select count(*) from auth.users;", A) or psql("select count(*) from auth.users;", A, stop=False)[0] != 0)

print('— приватность —')
code, out, err = psql(f"select uid from prayers where id={pid};", 'anon', stop=False)
ok('анонимная молитва: гость не видит, кто автор', code != 0 or out in ('', 'null') or V not in out, out or err)
code, out, err = psql(f"select uid from prayers where id={pid};", A, stop=False)
ok('анонимная молитва: другой пользователь не видит, кто автор', code != 0 or V not in out, out or err)
# Регрессия: клиент присылает своё имя в поле who и ник в nick вместе с anon=true — имя не должно сохраниться и утечь через API
an = psql("insert into prayers(who,nick,anon,t) values ('Виктор Имя','НикВиктора',true,'Тайная просьба') returning id;", V)
ok('анонимная молитва: имя, присланное клиентом, не сохраняется (who = Аноним)', su(f"select who from prayers where id={an};") == 'Аноним', su(f"select who from prayers where id={an};"))
ok('анонимная молитва: ник не сохраняется', su(f"select coalesce(nick,'NULL') from prayers where id={an};") == 'NULL')
code, out, err = psql(f"select who, nick from prayers where id={an};", A, stop=False)
ok('анонимная молитва: другой пользователь не видит имя и ник из API-выборки', code == 0 and 'Виктор' not in out and 'НикВиктора' not in out, out or err)
code, out, err = psql(f"select who, nick from prayers where id={an};", 'anon', stop=False)
ok('анонимная молитва: гость не видит имя и ник из API-выборки', code == 0 and 'Виктор' not in out and 'НикВиктора' not in out, out or err)
ok('автор может изменить свою анонимную молитву', psql(f"update prayers set answered='{{\"t\":\"ответ\"}}' where id={an} returning 1;", V) == '1')
ok('автор может удалить свою анонимную молитву', psql(f"delete from prayers where id={an} returning 1;", V) == '1')
code, out, err = psql("select email from profiles limit 1;", 'anon', stop=False)
ok('почта пользователей не хранится в открытом профиле', code != 0)

print('— несколько пользователей одновременно —')
cap = psql("insert into meets(t,type,category,place_kind,lat,lng,area,host,starts_at,ends_at,vis,capacity) values ('Открытая','pray','prayer','park',54.3,10.1,'Центр','V',now()+interval '1 day',now()+interval '1 day 1 hour','all',100) returning id;", V).splitlines()[-1]
errs = []
def join(u):
    c, o, e = psql(f"insert into meet_reqs(meet_id) values ({cap}) on conflict do nothing;", u, stop=False)
    if c: errs.append(e[:120])
th = [threading.Thread(target=join, args=(u,)) for u in USERS[3:]] + [threading.Thread(target=join, args=(USERS[3],)) for _ in range(5)]
[t.start() for t in th]; [t.join() for t in th]
n = su(f"select count(*) from meet_reqs where meet_id={cap}")
ok('20 человек записываются одновременно — 20 заявок, без дублей и ошибок', n == '20' and not errs, f'{n} заявок; ошибки: {errs[:2]}')
chat2 = su("insert into chats(kind,title) values ('meet','общий') returning id;").splitlines()[-1]
su(f"insert into chat_members(chat_id,uid) select {chat2},id from auth.users;")
def send(u):
    for k in range(5):
        c, o, e = psql(f"insert into messages(chat_id,t) values ({chat2},'msg {k}');", u, stop=False)
        if c: errs.append(e[:120])
th = [threading.Thread(target=send, args=(u,)) for u in USERS[3:13]]; [t.start() for t in th]; [t.join() for t in th]
n = su(f"select count(*) from messages where chat_id={chat2}")
ok('10 человек пишут в чат одновременно — все 50 сообщений сохранены', n == '50' and not errs, f'{n}; {errs[:2]}')
hits = [threading.Thread(target=lambda u=u: psql(f"insert into prayer_hits(prayer_id) values ({pid}) on conflict do nothing;", u, stop=False)) for u in USERS[3:13] for _ in range(2)]
[t.start() for t in hits]; [t.join() for t in hits]
n = su(f"select count(*) from prayer_hits where prayer_id={pid}")
ok('«Помолился» от 10 человек (по 2 нажатия) — ровно 10', n == '10', n)

# ---------- приватность профиля, шаг 1 (миграция 015): profiles_public и my_profile ----------
su(f"update profiles set city='Киль', about='секрет', church='Тест' where uid='{A}';")
cols = su("select string_agg(column_name, ',' order by column_name) from information_schema.columns where table_schema='public' and table_name='profiles_public';")
ok('profiles_public: только белый список столбцов (uid,name,nick,photo,kind,verified)', cols == 'kind,name,nick,photo,uid,verified', cols)
ok('гость читает открытые поля через profiles_public', (psql("select count(*) from profiles_public;", 'anon') or '0') != '0')
ok('гость не может выбрать city через profiles_public', attempt("select city from profiles_public;", 'anon'))
ok('гость не может выбрать about через profiles_public', attempt("select about from profiles_public;", 'anon'))
ok('гость не может изменить profiles_public', attempt(f"update profiles_public set name='взлом' where uid='{A}';", 'anon'))
ok('пользователь не может изменить profiles_public', attempt(f"update profiles_public set name='взлом' where uid='{A}';", A))
ok('гость не вызывает my_profile()', attempt("select * from my_profile();", 'anon'))
ok('my_profile(): владелец получает свои закрытые поля (city)', psql("select city from my_profile();", A) == 'Киль')
ok('my_profile(): чужой пользователь получает только свою строку', psql("select uid from my_profile();", V) == V and psql("select count(*) from my_profile();", V) == '1')
if os.environ.get('SOB_016') != '1':
    ok('my_profile(): SECURITY INVOKER (не DEFINER, RLS действует) — до миграции 016', su("select prosecdef from pg_proc where proname='my_profile'") in ('f', 'false'))
ok('my_profile(): search_path зафиксирован', 'search_path' in su("select coalesce(array_to_string(proconfig,','),'') from pg_proc where proname='my_profile'"))
ok('profiles_public: security_barrier включён', 'security_barrier=true' in su("select coalesce(array_to_string(reloptions,','),'') from pg_class where relname='profiles_public'"))
ok('profiles_public: security_invoker=true (владелец не обходит RLS)', 'security_invoker=true' in su("select coalesce(array_to_string(reloptions,','),'') from pg_class where relname='profiles_public'"))
# ---------- шаг 3 (миграция 016, только при SOB_016=1): прямое чтение profiles закрыто ----------
if os.environ.get('SOB_016') == '1':
    ok('016: гость не читает закрытые поля напрямую (city)', attempt("select city from profiles;", 'anon'))
    ok('016: гость не читает закрытые поля напрямую (about)', attempt("select about from profiles;", 'anon'))
    ok('016: гость читает открытые поля напрямую (uid,name)', (psql("select count(*) from profiles;", 'anon') or '0') != '0' and psql("select name from profiles limit 1;", 'anon') != '')
    ok('016: пользователь не читает закрытые поля чужого профиля (city)', attempt(f"select city from profiles where uid='{V}';", A))
    ok('016: пользователь не читает закрытые поля чужого профиля через profiles_public', attempt("select city from profiles_public;", A))
    ok('016: profiles_public (security_invoker) работает для гостя', (psql("select count(*) from profiles_public;", 'anon') or '0') != '0')
    ok('016: profiles_public (security_invoker) работает для пользователя', (psql("select count(*) from profiles_public;", A) or '0') != '0')
    ok('016: my_profile() владельца возвращает закрытые поля', psql("select city from my_profile();", A) == 'Киль')
    ok('016: my_profile() чужого пользователя возвращает только его строку', psql("select uid from my_profile();", V) == V and psql("select count(*) from my_profile();", V) == '1')
    ok('016: my_profile() недоступна гостю', attempt("select * from my_profile();", 'anon'))
    ok('016: my_profile() — SECURITY DEFINER с фиксированным search_path', su("select prosecdef::text || ' ' || coalesce(array_to_string(proconfig,','),'') from pg_proc where proname='my_profile'").startswith('true') and 'search_path' in su("select coalesce(array_to_string(proconfig,','),'') from pg_proc where proname='my_profile'"))
    ok('016: запись своего профиля с return=minimal работает', psql(f"insert into profiles(uid,name) values ('{A}','Имя А') on conflict (uid) do update set name=excluded.name;", A, stop=False)[0] == 0)
    ok('016: запись своего профиля с return=representation отклоняется (поэтому приложение шлёт return=minimal)', attempt(f"insert into profiles(uid,name) values ('{A}','Имя А') on conflict (uid) do update set name=excluded.name returning *;", A))
    ok('016: чужой профиль записать нельзя', attempt(f"update profiles set name='взлом' where uid='{V}' returning 1;", A))
    ok('016: закрытые столбцы не читаются через join/подзапрос', attempt(f"select (select about from profiles where uid='{V}');", A))

# ---------- откат 016 (только при SOB_016=1): после отката состояние как после 015 ----------
if os.environ.get('SOB_016') == '1':
    rb = open(os.path.join(MIG, '016_rollback.sql'), encoding='utf-8').read()
    code, _, err = psql(rb, None, stop=False)
    ok('откат 016 выполняется без ошибок', code == 0, err)
    ok('после отката гость снова читает profiles.city (состояние 015)', (psql("select count(*) from profiles where city is not null;", 'anon') or '0') != '0')
    ok('после отката my_profile снова SECURITY INVOKER', su("select prosecdef from pg_proc where proname='my_profile'") in ('f', 'false'))

as_pg(f"{B}/pg_ctl -D {D} stop -m fast")
print('ИТОГО', sum(res.values()), '/', len(res))
