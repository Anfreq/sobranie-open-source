"""Локальный «Supabase» для сквозных (E2E) тестов — без рабочей базы.
Настоящий PostgreSQL 16 со схемой рабочего сервера (миграции 001–011, по желанию 012+013), настоящими триггерами и RLS,
и тонкий HTTP-слой, совместимый с тем, что приложение вызывает у Supabase:
  /auth/v1: signup (почта/пароль и гость), token (password, refresh_token), user (GET/PUT), settings, logout
  /rest/v1: GET/POST/PATCH/DELETE таблиц (select, фильтры eq/neq/gt/gte/lt/lte/in/is/ilike/like/or, order, limit,
            Prefer: resolution=merge-duplicates + on_conflict, вложения rel(count) и rel(cols)), POST rpc/<функция>
  /storage/v1: заглушка
Каждый запрос выполняется в Postgres от роли anon/authenticated с request.jwt.claim.sub — права и RLS настоящие.
Отличия от настоящего Supabase (честно): нет подписи JWT, нет Realtime/почты/Storage, PostgREST-синтаксис — подмножество.
"""
import json, os, re, subprocess, shutil, time, uuid, base64, threading, urllib.parse as up
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIG = os.path.join(ROOT, 'migrations')
import pgenv
B = pgenv.pg_bin()
ROOT_USER = os.geteuid() == 0
STUBS = """
create role anon nologin; create role authenticated nologin; create role service_role nologin bypassrls;
grant usage on schema public to anon, authenticated, service_role;
alter default privileges in schema public grant all on tables to anon, authenticated, service_role;
alter default privileges in schema public grant all on functions to anon, authenticated, service_role;
alter default privileges in schema public grant all on sequences to anon, authenticated, service_role;
create schema auth; grant usage on schema auth to anon, authenticated;
create table auth.users(instance_id uuid, id uuid primary key, aud varchar(255), role varchar(255), email varchar(255), encrypted_password varchar(255),
  email_confirmed_at timestamptz, raw_app_meta_data jsonb default '{}', raw_user_meta_data jsonb default '{}', created_at timestamptz default now(), updated_at timestamptz,
  phone text, is_anonymous boolean not null default false);
create function auth.uid() returns uuid language sql stable as $$ select nullif(current_setting('request.jwt.claim.sub', true), '')::uuid $$;
create function auth.jwt() returns jsonb language sql stable as $$ select coalesce(nullif(current_setting('request.jwt.claims', true), ''), '{}')::jsonb $$;
create function auth.role() returns text language sql stable as $$ select coalesce(nullif(current_setting('request.jwt.claim.role', true), ''), 'anon') $$;
create function auth.email() returns text language sql stable as $$ select current_setting('request.jwt.claim.email', true) $$;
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

def _sh(cmd): return subprocess.run(cmd, shell=True, capture_output=True, text=True)
def _as_pg(cmd): return _sh(f"su postgres -c \"{cmd}\"") if ROOT_USER else _sh(cmd)

class DB:
    def __init__(self, port='5495', data='/tmp/sob_e2e_pg', with_012=False):
        import glob   # прежние кластеры этого теста останавливаем по всем каталогам, иначе порт занят
        for old_dir in glob.glob(data + '_*'): _as_pg(f"{B}/pg_ctl -D {old_dir} stop -m immediate")
        data = pgenv.fresh_dir(data)
        self.port, self.data = port, data   # после fresh_dir: stop() должен гасить именно этот каталог
        if ROOT_USER: shutil.chown(data, 'postgres')
        pgenv.must(_as_pg(f"{B}/initdb -D {data} -A trust -U postgres -E UTF8 --locale={pgenv.LOCALE}"), 'initdb')
        pgenv.must(_as_pg(f"{B}/pg_ctl -D {data} -o '-p {port} -k /tmp' -l {data}/log -w start"), 'pg_ctl start', f'{data}/log')
        subprocess.run(['psql', '-h', '/tmp', '-p', port, '-U', 'postgres', '-qc', 'create database sob'], check=True)
        self.sql(STUBS)
        for f in sorted(os.listdir(MIG)):
            if f[:3].isdigit() and f.endswith('.sql') and (f[:3] <= ('020' if with_012 else '011')) and (f[:3] != '019') and not f.startswith('016_') and (f[:3] <= '018' or f.startswith('020_meet_host_consent') or not with_012) and not any(x in f for x in ('_rollback', '_verify', 'backup', 'precheck')):
                src = ''.join(l for l in open(os.path.join(MIG, f), encoding='utf-8') if not l.lower().startswith(('create extension if not exists http', 'create extension if not exists pg_cron')))
                if f.startswith('020_'):  # порядок как в продакшен-процедуре: сначала резервная копия (tools/backup_020_policies.sql)
                    src = open(os.path.join(MIG, '..', 'tools', 'backup_020_policies.sql'), encoding='utf-8').read() + '\n' + src
                self.sql('set check_function_bodies=false;\n' + src)
        if with_012:   # защита кода входа (вариант A): таблица auth_otp и auth_otp_lookup
            self.sql('set check_function_bodies=false;\n' + open(os.path.join(MIG, '022_auth_otp.sql'), encoding='utf-8').read())
    def sql(self, q, raw=False):
        r = subprocess.run(['psql', '-h', '/tmp', '-p', self.port, '-U', 'postgres', '-d', 'sob', '-At', '-q', '-v', 'ON_ERROR_STOP=1'], input=q, capture_output=True, text=True)
        if r.returncode: raise RuntimeError(r.stderr.strip()[:600])
        return r.stdout if raw else r.stdout.strip()
    def stop(self): _as_pg(f"{B}/pg_ctl -D {self.data} stop -m fast")

def lit(v):
    if v is None: return 'null'
    return "'" + str(v).replace("'", "''") + "'"
IDENT = re.compile(r'^[a-z_][a-z0-9_]*$')
def ident(x):
    if not IDENT.match(x): raise ValueError('bad identifier ' + x)
    return '"' + x + '"'

def jwt(sub, email='', anon=False, exp=None):
    h = base64.urlsafe_b64encode(b'{"alg":"HS256","typ":"JWT"}').decode().rstrip('=')
    p = base64.urlsafe_b64encode(json.dumps({'sub': sub, 'email': email, 'role': 'authenticated', 'is_anonymous': anon, 'exp': exp or int(time.time()) + 3600}).encode()).decode().rstrip('=')
    return h + '.' + p + '.e2e'
def claims_of(tok):
    try:
        p = tok.split('.')[1]; p += '=' * (-len(p) % 4); return json.loads(base64.urlsafe_b64decode(p))
    except Exception: return None

class Backend:
    """Состояние «сервера»: пароли и refresh-токены (в Supabase они в auth); данные — в Postgres."""
    def __init__(self, db, port=54321):
        self.db, self.port = db, port; self.pw = {}; self.rt = {}; self.log = []; self.fail = {}   # fail: {'путь-подстрока': код} — имитация сбоев
        self.fk = {}; self.lock = threading.Lock()
        rows = db.sql("select c.conrelid::regclass::text, a.attname, c.confrelid::regclass::text, af.attname from pg_constraint c "
                      "join pg_attribute a on a.attrelid=c.conrelid and a.attnum=c.conkey[1] join pg_attribute af on af.attrelid=c.confrelid and af.attnum=c.confkey[1] "
                      "where c.contype='f' and c.connamespace='public'::regnamespace;")
        for line in rows.splitlines():
            t, col, rt, rcol = line.split('|'); self.fk.setdefault(t.replace('public.', ''), []).append((col, rt.replace('public.', ''), rcol))
        self.srv = ThreadingHTTPServer(('127.0.0.1', port), self._handler())
        # приложение требует https у Supabase: самоподписанный сертификат (браузер теста запускается с ignore_https_errors)
        import ssl, tempfile
        d = tempfile.mkdtemp(prefix='e2ecert_'); crt, key = os.path.join(d, 'c.pem'), os.path.join(d, 'k.pem')
        subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-keyout', key, '-out', crt, '-days', '2', '-subj', '/CN=127.0.0.1'], capture_output=True, check=True)
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.load_cert_chain(crt, key); self.srv.socket = ctx.wrap_socket(self.srv.socket, server_side=True)
        self.url = f'https://127.0.0.1:{port}'; self.key = 'e2e-anon-key-' + 'x' * 40
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
    def stop(self): self.srv.shutdown()

    # ---------- SQL-обёртка с ролью ----------
    def run(self, q, claims):
        pre = "begin;\n"
        if claims and claims.get('sub'):
            pre += f"set local role authenticated; set local request.jwt.claim.sub={lit(claims['sub'])}; set local request.jwt.claim.role='authenticated'; set local request.jwt.claims={lit(json.dumps(claims))};\n"
        elif claims and claims.get('role') == 'service_role':
            pre += "set local role service_role;\n"
        else:
            pre += "set local role anon; set local request.jwt.claim.sub=''; set local request.jwt.claims='{}';\n"
        out = self.db.sql(pre + q + ";\ncommit;", raw=True).strip()
        return out

    # ---------- PostgREST-подмножество ----------
    def cols(self, table, sel):
        parts, depth, cur = [], 0, ''
        for ch in sel:
            if ch == '(': depth += 1
            if ch == ')': depth -= 1
            if ch == ',' and depth == 0: parts.append(cur); cur = ''
            else: cur += ch
        if cur: parts.append(cur)
        out = []
        for p in parts:
            p = p.strip()
            if p == '*': out.append('t.*'); continue
            m = re.match(r'^([a-z_]+)\((.*)\)$', p)
            if m:
                rel, inner = m.group(1), m.group(2)
                if inner.strip() == 'count':     # rel(count): к-многим, по внешнему ключу rel → table
                    fk = next((c for c, rt, rc in self.fk.get(rel, []) if rt == table), None)
                    pk = next((rc for c, rt, rc in self.fk.get(rel, []) if rt == table), 'id')
                    out.append(f"(select json_build_array(json_build_object('count',count(*))) from {ident(rel)} x where x.{ident(fk)}=t.{ident(pk)}) as {ident(rel)}")
                else:                            # rel(cols): к-одному, по внешнему ключу table → rel
                    fk = next(((c, rc) for c, rt, rc in self.fk.get(table, []) if rt == rel), None)
                    ic = ','.join(ident(c.strip()) for c in inner.split(','))
                    out.append(f"(select row_to_json(x) from (select {ic} from {ident(rel)} r where r.{ident(fk[1])}=t.{ident(fk[0])}) x) as {ident(rel)}")
                continue
            if ':' in p: p = p.split(':')[0]
            out.append('t.' + ident(p))
        return ','.join(out) or 't.*'
    def cond(self, col, op_val):
        op, _, v = op_val.partition('.')
        neg = False
        if op == 'not': neg = True; op, _, v = v.partition('.')
        c = 't.' + ident(col)
        if op in ('eq', 'neq', 'gt', 'gte', 'lt', 'lte'):
            sym = {'eq': '=', 'neq': '<>', 'gt': '>', 'gte': '>=', 'lt': '<', 'lte': '<='}[op]; e = f"{c} {sym} {lit(v)}"
        elif op in ('like', 'ilike'): e = f"{c}::text {op} {lit(v.replace('*', '%'))}"
        elif op == 'in':
            items = [x.strip().strip('"') for x in v.strip('()').split(',') if x.strip()]
            e = f"{c} in ({','.join(lit(x) for x in items)})" if items else 'false'
        elif op == 'is': e = f"{c} is {dict(null='null', true='true', false='false')[v]}"
        elif op == 'cs': e = f"{c} @> {lit(v)}"
        else: raise ValueError('оператор не поддержан: ' + op)
        return f"not ({e})" if neg else e
    def where(self, q):
        ws = []
        for k, vals in q.items():
            if k in ('select', 'order', 'limit', 'offset', 'on_conflict', 'columns'): continue
            for v in vals:
                if k in ('or', 'and'):
                    inner = v.strip()[1:-1]; parts = re.split(r',(?![^()]*\))', inner)
                    sub = []
                    for p in parts:
                        col, _, rest = p.partition('.'); sub.append(self.cond(col, rest))
                    ws.append('(' + (' or ' if k == 'or' else ' and ').join(sub) + ')')
                else: ws.append(self.cond(k, v))
        return (' where ' + ' and '.join(ws)) if ws else ''
    def order(self, q):
        if 'order' not in q: return ''
        o = []
        for part in q['order'][0].split(','):
            bits = part.split('.'); s = 't.' + ident(bits[0])
            if 'desc' in bits: s += ' desc'
            if 'nullslast' in bits: s += ' nulls last'
            if 'nullsfirst' in bits: s += ' nulls first'
            o.append(s)
        return ' order by ' + ','.join(o)
    def rest(self, method, path, q, body, claims, prefer):
        table = path.split('/')[0]
        if table == 'rpc':
            fn = path.split('/')[1]; args = body or {}
            ret = self.db.sql(f"select proretset::int||'|'||coalesce(prorettype::regtype::text,'') from pg_proc where proname={lit(fn)} and pronamespace='public'::regnamespace limit 1;")
            if not ret: return 404, {'message': f'функция {fn} не найдена', 'code': 'PGRST202'}
            rs, rtype = ret.split('|')
            a = ','.join(f"{ident(k)} => {lit(json.dumps(v) if isinstance(v, (dict, list)) else ('true' if v is True else 'false' if v is False else v))}" for k, v in args.items())
            if rs == '1': qq = f"select coalesce(json_agg(t),'[]'::json) from public.{ident(fn)}({a}) t"
            elif rtype in ('void',): qq = f"select public.{ident(fn)}({a}) is null and false or null"
            else: qq = f"select to_json(public.{ident(fn)}({a}))"
            return 200, json.loads(self.run(qq, claims) or 'null')
        T = 'public.' + ident(table)
        if method == 'GET':
            lim = f" limit {int(q['limit'][0])}" if 'limit' in q else ''
            off = f" offset {int(q['offset'][0])}" if 'offset' in q else ''
            qq = f"select coalesce(json_agg(r),'[]'::json) from (select {self.cols(table, q.get('select', ['*'])[0])} from {T} t{self.where(q)}{self.order(q)}{lim}{off}) r"
            return 200, json.loads(self.run(qq, claims))
        if method in ('POST', 'PATCH'):
            have = set(self.db.sql(f"select string_agg(column_name, ',') from information_schema.columns where table_schema='public' and table_name={lit(table)};").split(','))
            for r in (body if isinstance(body, list) else [body or {}]):
                for k in r:
                    if k not in have: return 400, {'message': f"Could not find the '{k}' column of '{table}' in the schema cache", 'code': 'PGRST204'}
        if method == 'POST':
            rows = body if isinstance(body, list) else [body]
            keys = sorted({k for r in rows for k in r}); kc = ','.join(ident(k) for k in keys)
            src = f"select {kc} from json_populate_recordset(null::{T}, {lit(json.dumps(rows))})"
            conf = ''
            if 'resolution=merge-duplicates' in prefer:
                oc = q.get('on_conflict', [None])[0]
                if not oc:
                    oc = self.db.sql(f"select string_agg(a.attname, ',') from pg_index i join pg_attribute a on a.attrelid=i.indrelid and a.attnum=any(i.indkey) where i.indrelid='{T}'::regclass and i.indisprimary;")
                upd = ','.join(f"{ident(k)}=excluded.{ident(k)}" for k in keys if k not in oc.split(','))
                conf = f" on conflict ({','.join(ident(c) for c in oc.split(','))}) do " + (f"update set {upd}" if upd else 'nothing')
            if 'return=minimal' in prefer:
                self.run(f"insert into {T} as t ({kc}) {src}{conf}", claims); return 201, None
            # как PostgREST: select задаёт RETURNING (Prefer: return=representation + select=id вернёт только id)
            sel = (q.get('select') or ['*'])[0]
            if sel and sel != '*' and re.fullmatch(r'[a-z_][a-z0-9_]*(,[a-z_][a-z0-9_]*)*', sel):
                ret = ','.join('t.'+ident(c) for c in sel.split(','))
            else:
                ret = 't.*'
            qq = f"with r as (insert into {T} as t ({kc}) {src}{conf} returning {ret}) select coalesce(json_agg(r),'[]'::json) from r"
            return 201, json.loads(self.run(qq, claims))
        if method == 'PATCH':
            keys = list(body.keys())
            sets = ','.join(f"{ident(k)}=(j).{ident(k)}" for k in keys)
            if 'return=minimal' in prefer:
                self.run(f"with j as (select json_populate_record(null::{T}, {lit(json.dumps(body))}) j) update {T} t set {sets} from j{self.where(q)}", claims); return 204, None
            qq = (f"with j as (select json_populate_record(null::{T}, {lit(json.dumps(body))}) j), "
                  f"r as (update {T} t set {sets} from j{self.where(q).replace(' where ', ' where ', 1)} returning t.*) select coalesce(json_agg(r),'[]'::json) from r")
            return 200, json.loads(self.run(qq, claims))
        if method == 'DELETE':
            if 'return=minimal' in prefer:
                self.run(f"delete from {T} t{self.where(q)}", claims); return 204, None
            qq = f"with r as (delete from {T} t{self.where(q)} returning t.*) select coalesce(json_agg(r),'[]'::json) from r"
            return 200, json.loads(self.run(qq, claims))
        return 405, {'message': 'метод не поддержан'}

    # ---------- Auth ----------
    def session(self, uid, email, anon=False):
        rt = uuid.uuid4().hex; self.rt[rt] = (uid, email, anon)
        md = json.loads(self.db.sql(f"select coalesce(raw_user_meta_data,'{{}}')::text from auth.users where id={lit(uid)};") or '{}')
        return {'access_token': jwt(uid, email, anon), 'token_type': 'bearer', 'expires_in': 3600, 'expires_at': int(time.time()) + 3600, 'refresh_token': rt,
                'user': {'id': uid, 'email': email, 'is_anonymous': anon, 'user_metadata': md, 'aud': 'authenticated', 'role': 'authenticated', 'email_confirmed_at': ('2026-12-10T10:00:00Z' if email else None)}}
    def auth(self, method, path, q, body, claims):
        if path == 'settings': return 200, {'external': {'email': True, 'google': False, 'phone': False, 'anonymous_users': True}, 'mailer_autoconfirm': True, 'disable_signup': False}
        if path == 'signup':
            uid = str(uuid.uuid4()); email = (body or {}).get('email', ''); anon = not email
            md = (body or {}).get('data') or {}
            if email and self.db.sql(f"select 1 from auth.users where email={lit(email)};"): return 422, {'msg': 'User already registered', 'error_code': 'user_already_exists'}
            self.db.sql(f"insert into auth.users(id,email,email_confirmed_at,is_anonymous,raw_user_meta_data,aud,role) values ({lit(uid)},{lit(email or None)},{'now()' if email else 'null'},{str(anon).lower()},{lit(json.dumps(md))},'authenticated','authenticated');")
            if email: self.pw[email] = body.get('password', '')
            return 200, self.session(uid, email, anon)
        if path.startswith('token'):
            gt = q.get('grant_type', [''])[0]
            if gt == 'password':
                e = (body or {}).get('email', '')
                if self.pw.get(e) is None or self.pw[e] != body.get('password'): return 400, {'error': 'invalid_grant', 'error_description': 'Invalid login credentials'}
                uid = self.db.sql(f"select id from auth.users where email={lit(e)};"); return 200, self.session(uid, e)
            if gt == 'refresh_token':
                s = self.rt.pop((body or {}).get('refresh_token', ''), None)
                if not s: return 400, {'error': 'invalid_grant', 'error_description': 'Invalid Refresh Token: Refresh Token Not Found'}
                return 200, self.session(*s)
        if path == 'user':
            if not claims: return 401, {'msg': 'no token'}
            uid = claims['sub']
            if method == 'PUT' and body:
                if body.get('data'): self.db.sql(f"update auth.users set raw_user_meta_data=coalesce(raw_user_meta_data,'{{}}')||{lit(json.dumps(body['data']))}::jsonb where id={lit(uid)};")
                if body.get('password') and claims.get('email'): self.pw[claims['email']] = body['password']
            md = json.loads(self.db.sql(f"select coalesce(raw_user_meta_data,'{{}}')::text from auth.users where id={lit(uid)};") or '{}')
            return 200, {'id': uid, 'email': claims.get('email'), 'user_metadata': md, 'is_anonymous': claims.get('is_anonymous', False)}
        if path == 'admin/users' and method == 'POST' and body:
            email = body.get('email', ''); uid = str(uuid.uuid4())
            if self.db.sql(f"select 1 from auth.users where email={lit(email)};"): return 422, {'msg': 'User already registered', 'error_code': 'email_exists'}
            self.db.sql(f"insert into auth.users(id,email,email_confirmed_at,is_anonymous,aud,role) values ({lit(uid)},{lit(email)},{'now()' if body.get('email_confirm') else 'null'},false,'authenticated','authenticated');")
            self.pw[email] = body.get('password', '')
            return 200, {'id': uid, 'email': email}
        if path.startswith('admin/users/') and method == 'PUT' and body:
            uid = path[len('admin/users/'):]
            if body.get('email_confirm'): self.db.sql(f"update auth.users set email_confirmed_at=now() where id={lit(uid)};")
            if body.get('password'):
                em = self.db.sql(f"select email from auth.users where id={lit(uid)};").strip()
                if em: self.pw[em] = body['password']
            return 200, {'id': uid}
        if path == 'logout': return 204, None
        return 404, {'msg': 'не поддержано: ' + path}

    def _handler(self):
        be = self
        class H(BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def _cors(self):
                self.send_header('Access-Control-Allow-Origin', self.headers.get('Origin') or '*'); self.send_header('Access-Control-Allow-Credentials', 'true')
                self.send_header('Access-Control-Allow-Headers', 'apikey,authorization,content-type,prefer,x-client-info,range,accept-profile,content-profile')
                self.send_header('Access-Control-Allow-Methods', 'GET,POST,PATCH,PUT,DELETE,OPTIONS'); self.send_header('Access-Control-Expose-Headers', 'content-range')
            def do_OPTIONS(self): self.send_response(204); self._cors(); self.end_headers()
            def _go(self):
                u = up.urlsplit(self.path); q = up.parse_qs(u.query, keep_blank_values=True)
                n = int(self.headers.get('content-length') or 0); raw = self.rfile.read(n) if n else b''
                body = json.loads(raw) if raw else None
                tok = (self.headers.get('authorization') or '').replace('Bearer ', '')
                claims = claims_of(tok); claims = claims if claims and (claims.get('sub') or claims.get('role') == 'service_role') else None
                code, out = 500, {'message': 'ошибка'}
                for k, c in list(be.fail.items()):
                    if k in self.path: code, out = c, {'message': 'имитация сбоя'}; break
                else:
                    try:
                        if u.path.startswith('/rest/v1/'):
                            code, out = be.rest(self.command, u.path[len('/rest/v1/'):], q, body, claims, self.headers.get('prefer') or '')
                        elif u.path.startswith('/auth/v1/'):
                            code, out = be.auth(self.command, u.path[len('/auth/v1/'):], q, body, claims)
                        elif u.path.startswith('/storage/v1/'): code, out = 200, {}
                        elif u.path.startswith('/functions/') or u.path.startswith('/api/'): code, out = 404, {}
                        else: code, out = 404, {'message': 'нет пути'}
                    except RuntimeError as e:
                        m = str(e); code = 403 if ('row-level security' in m or 'permission denied' in m) else 400
                        el = next((l for l in m.splitlines() if 'ERROR:' in l), m.splitlines()[0] if m else '')
                        out = {'message': re.sub(r'^.*?ERROR:\s*', '', el), 'code': '42501' if code == 403 else 'P0001'}
                    except Exception as e: code, out = 400, {'message': str(e)}
                be.log.append((self.command, self.path[:160], code) + ((json.dumps(out, ensure_ascii=False)[:200],) if code >= 400 else ()))
                self.send_response(code); self._cors()
                if out is not None: self.send_header('Content-Type', 'application/json')
                self.end_headers()
                try:
                    if out is not None: self.wfile.write(json.dumps(out, ensure_ascii=False).encode())
                except (BrokenPipeError, ConnectionResetError): pass   # браузер закрыл соединение (перезагрузка страницы)
            do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _go
        return H
