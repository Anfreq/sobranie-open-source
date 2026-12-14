"""Самопроверка tools/test_supabase_realcheck.py на поддельном сервере в памяти (сеть и настоящий Supabase НЕ используются).
Проверяет: отказ для рабочей/чужой базы, отказ без ключей, отчёт без ключей, скрипт ловит «дырявый» сервер и пропускает «безопасный».
Это проверка САМОГО СКРИПТА, а не Supabase: настоящая проверка — на ноутбуке владельца. Запуск: python3 test/realcheck_selftest.py"""
import io, json, os, re, sys, contextlib, uuid
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import test_supabase_realcheck as rc
res = []
def ok(k, c, note=''):
    res.append(bool(c)); print(('✓ ' if c else '✗ ') + k + ((' — ' + str(note)[:300]) if note and not c else ''))
URL = f'https://{rc.TEST_REF}.supabase.co'; ANON, SVC = 'anon-' + 'k' * 20, 'svc-' + 's' * 20

def fake(leaky=None):
    leaky = leaky or set()
    S = dict(push=[], cons={}, exp=set(), users={}, tok={}, pray=[], blocks=[], sanc=[], banned=set(), files={})
    norm = lambda e: re.sub(r'\+[^@]*', '', e.strip().lower())
    def uid_of(h): return S['tok'].get(h.get('Authorization', '').replace('Bearer ', ''))
    def tr(method, url, h, body):
        p = url[len(URL):]; u = uid_of(h); svc = h.get('Authorization', '').endswith(SVC)
        js = (json.loads(body) if isinstance(body, bytes) and body[:1] in b'{[' else body) if body else None
        if body is not None and not isinstance(body, (dict, list, bytes)): js = body
        if isinstance(body, bytes) and body[:1] not in b'{[': js = None
        if p.startswith('/auth/v1/admin/users') and method == 'POST':
            if norm(js['email']) in S['banned'] and 'ban_bypass' not in leaky: return 500, '{"msg":"Database error creating new user"}'
            i = str(uuid.uuid4()); S['users'][i] = js['email']; return 200, json.dumps({'id': i})
        if p.startswith('/auth/v1/admin/users/') and method == 'DELETE': S['users'].pop(p.rsplit('/', 1)[1], None); return 200, '{}'
        if p.startswith('/auth/v1/token'):
            i = next((k for k, v in S['users'].items() if v == js['email']), None)
            if not i: return 400, '{}'
            t = 'jwt-' + i; S['tok'][t] = i; return 200, json.dumps({'access_token': t})
        if 'Accept-Profile' in h or 'Content-Profile' in h: return (200, '[]') if 'schema_open' in leaky else (406, '{}')
        if p.startswith('/rest/v1/rpc/push_subscribe'):
            if not u: return 401, '{}'
            if not js['ep'].startswith('https://fcm.googleapis.com/') and 'push_any_endpoint' not in leaky: return 400, '{"message":"bad_endpoint"}'
            S['push'].append(u); return 200, '{"id":1}'
        if p.startswith('/rest/v1/rpc/push_unsubscribe'): return 204, ''
        if p.startswith('/rest/v1/rpc/push_stats'): return (200, '{}') if svc else (403, '{}')
        if p.startswith('/rest/v1/push_subscriptions'):
            if 'select=id' in p: return 200, json.dumps([1] if u in S['push'] and 'push_all_visible' not in leaky else ([1] if 'push_all_visible' in leaky and S['push'] else []))
            return (200, '[]') if 'push_keys_open' in leaky else (403, '{}')
        if p.startswith('/rest/v1/rpc/record_consent'):
            if not u: return 401, '{}'
            if not js.get('age16'): return 400, '{"message":"age16_required"}'
            S['cons'][u] = bool(js.get('religious')); return 204, ''
        if p.startswith('/rest/v1/rpc/withdraw_religious_consent'):
            if not u: return 401, '{}'
            S['cons'][u] = False; return 204, ''
        if p.startswith('/rest/v1/rpc/export_my_data'):
            if not u: return 401, '{}'
            if u in S['exp'] and 'export_unlimited' not in leaky: return 429, '{}'
            S['exp'].add(u); return 200, json.dumps({'format': 'sobranie-export-1', 'account': {'id': u}, 'data': {}})
        if p.startswith('/rest/v1/user_consents'):
            if method == 'POST': return (201, '') if 'consent_write' in leaky else (403, '{}')
            return 200, json.dumps([{'uid': k} for k in S['cons']] if 'consent_open' in leaky else [{'uid': u}])
        if p.startswith('/rest/v1/prayers') and method == 'POST':
            if not u: return 401, '{}'
            if S['cons'].get(u) is False and 'consent_bypass' not in leaky and u in S['cons'] and S.get('w_'+u, True) and u in S['exp'] | set(S['cons']) and S['cons'][u] is False: return 403, '{}'
            if any(s['uid'] == u for s in S['sanc']) and 'ban_posting' not in leaky: return 403, '{}'
            if js.get('uid') and js['uid'] != u and 'spoof' not in leaky: return 403, '{}'
            S['pray'].append({'id': len(S['pray']) + 1, 'uid': js.get('uid') or u, 't': js['t']}); return 201, ''
        if p.startswith('/rest/v1/prayers') and method == 'GET':
            m = re.search(r'\*(.+?)\*', p).group(1); out = [{'id': x['id']} for x in S['pray'] if m in x['t'] and not any(b == (x['uid'], u) or b == (u, x['uid']) for b in S['blocks'])]
            return 200, json.dumps(out)
        if p.startswith('/rest/v1/prayers') and method in ('PATCH', 'DELETE'): return (200, '[{"id":1}]') if 'edit_foreign' in leaky else (200, '[]')
        if p.startswith('/rest/v1/blocks') and method == 'POST':
            if js.get('uid') and js['uid'] != u: return 403, '{}'
            S['blocks'].append((u, js['blocked'])); return 201, ''
        if p.startswith('/rest/v1/blocks'): return 200, '[]'
        if p.startswith('/rest/v1/prayer_support'):
            if any(b == (S['pray'][0]['uid'], u) for b in S['blocks']): return 403, '{}'
            return 201, ''
        if p.startswith('/rest/v1/app_moderators') or p.startswith('/rest/v1/app_admins'): return (201, '') if 'escalate' in leaky else (403, '{}')
        if p.startswith('/rest/v1/user_sanctions'):
            if svc: S['sanc'].append({'uid': js['uid']}); S['_pending_ban'] = js['uid']; return 201, ''
            return 403, '{}'
        if p.startswith('/rest/v1/quizzes'): return (201, '') if 'ban_posting' in leaky else (403, '{}')
        if p.startswith('/rest/v1/rpc/delete_me'):
            if not u: return 401, '{}'
            if any(s['uid'] == u for s in S['sanc']): S['banned'].add(norm(S['users'][u]))
            S['files']['x'] = u in ('',); return 200, json.dumps({'deleted': True, 'files_queued': 1})
        if p.startswith('/rest/v1/rpc/purge_stats'): return ((200, '{}') if svc else (403, '{}'))
        if p.startswith('/rest/v1/rpc/'): return (200, '{}') if 'rpc_open' in leaky else (403, '{}')
        if p.startswith('/rest/v1/bug_reports'): return 401, '{}'
        if p.startswith('/storage/v1/object/list'): return 200, '[]'
        if p.startswith('/storage/v1/object/'): return 200, '{}'
        return 404, '{}'
    return tr

def run(leaky=None, env=None):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = rc.main([], transport=fake(leaky), env=env or {'SOB_URL': URL, 'SOB_ANON_KEY': ANON, 'SOB_SERVICE_KEY': SVC})
    return code, out.getvalue()

out = io.StringIO()
with contextlib.redirect_stdout(out): c1 = rc.main([], env={'SOB_URL': f'https://{rc.PROD_REF}.supabase.co', 'SOB_ANON_KEY': 'a', 'SOB_SERVICE_KEY': 'b'})
ok('рабочая база: отказ (код 2), ничего не вызывается', c1 == 2 and 'Рабочая база' in out.getvalue())
out = io.StringIO()
with contextlib.redirect_stdout(out): c2 = rc.main([], env={'SOB_URL': 'https://example.supabase.co', 'SOB_ANON_KEY': 'a', 'SOB_SERVICE_KEY': 'b'})
ok('чужой проект: отказ', c2 == 2)
out = io.StringIO()
with contextlib.redirect_stdout(out): c3 = rc.main([], env={'SOB_URL': URL})
ok('без ключей: отказ и понятное сообщение', c3 == 2 and 'SOB_ANON_KEY' in out.getvalue())
out = io.StringIO()
with contextlib.redirect_stdout(out): c4 = rc.main(['--plan'], env={})
ok('--plan работает без ключей и сети', c4 == 0 and 'sob_private' in out.getvalue())
import subprocess
for u, nm in ((f'https://{rc.PROD_REF}.supabase.co', 'рабочая база'), ('https://abc.supabase.co', 'чужой проект'), ('', 'пустой адрес')):
    r = subprocess.run(['node', os.path.join(ROOT, 'tools', 'purge_storage.mjs')], env=dict(os.environ, SUPABASE_URL=u, SUPABASE_SERVICE_ROLE_KEY='x'), capture_output=True, text=True)
    ok(f'tools/purge_storage.mjs: {nm} — отказ (код 2), сеть не используется', r.returncode == 2, r.stderr)
code, txt = run()
ok('«безопасный» сервер: все проверки проходят', code == 0 and 'ИТОГО' in txt, txt[-300:])
rep = open(os.path.join(ROOT, 'test', '.quality', 'real_supabase.json'), encoding='utf-8').read()
ok('отчёт не содержит ключей', ANON not in rep and SVC not in rep and ANON not in txt and SVC not in txt)
ok('отчёт помечен как реальный и для sobranie-test', json.loads(rep)['kind'] == 'real' and json.loads(rep)['target'] == 'sobranie-test')
for hole, what in (('escalate', 'повышение прав'), ('spoof', 'подмена автора'), ('schema_open', 'открытая служебная схема'), ('rpc_open', 'открытые служебные функции'),
                   ('push_any_endpoint', 'подписка с любым адресом'), ('push_keys_open', 'чтение ключей подписки'), ('push_all_visible', 'чужие подписки видны'), ('consent_open', 'чужие записи согласий'), ('consent_write', 'запись согласия напрямую'), ('export_unlimited', 'выгрузка без ограничения'), ('consent_bypass', 'публикация после отзыва согласия'),
                   ('edit_foreign', 'правка чужого'), ('ban_posting', 'публикации под баном'), ('ban_bypass', 'обход бана повторной регистрацией')):
    code, txt = run({hole})
    ok(f'«дырявый» сервер ({what}) обнаруживается: код ≠ 0 и есть ✗', code == 1 and '✗' in txt, txt[-200:])
os.remove(os.path.join(ROOT, 'test', '.quality', 'real_supabase.json'))   # отчёт самопроверки не должен выдаваться за реальный
print('\nИТОГО %d / %d' % (sum(res), len(res))); sys.exit(0 if all(res) else 1)
