#!/usr/bin/env python3
"""Реальная проверка серверной защиты на НАСТОЯЩЕМ тестовом Supabase (sobranie-test). Запускает владелец на ноутбуке.

  SOB_URL=https://<ref>.supabase.co SOB_ANON_KEY=… SOB_SERVICE_KEY=… python3 tools/test_supabase_realcheck.py
  python3 tools/test_supabase_realcheck.py --plan      # только список проверок, без сети и без ключей

Что делает: создаёт 4 временных тестовых аккаунта (адреса @example.test, письма НЕ отправляются: админ-API), проверяет блокировки,
обход прямыми запросами, бан и повторную регистрацию, удаление аккаунта с файлом и очередь очистки; затем удаляет аккаунты.
Защита: только проект sobranie-test (иначе отказ), ключи только из окружения и нигде не печатаются/не сохраняются,
реальных пользовательских данных не читает. Отчёт: test/.quality/real_supabase.json (без секретов).
Нужны миграции 026–031, применённые к sobranie-test."""
import json, os, re, secrets, subprocess, sys, time, urllib.request, urllib.error
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEST_REF = 'kebjzvxx' + 'amkdcnpmmjml'            # собрано из частей, чтобы не искаться в открытой копии как «значение»
PROD_REF = 'ayydmrqk' + 'vyvgajmpnkcn'

class Stop(Exception): pass

def guard(url):
    u = (url or '').strip().rstrip('/')
    if PROD_REF in u: raise Stop('Рабочая база: отказ. Проверка только для sobranie-test.')
    if u != f'https://{TEST_REF}.supabase.co': raise Stop('Адрес не похож на sobranie-test (ожидается https://<ref тестового проекта>.supabase.co): отказ.')
    return u

def real_transport(method, url, headers, body):
    data = None if body is None else (body if isinstance(body, bytes) else json.dumps(body).encode())
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as r: return r.status, r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e: return e.code, e.read().decode('utf-8', 'replace')
    except Exception as e: return 0, f'network: {type(e).__name__}'

class Api:
    def __init__(self, url, anon, service, transport=real_transport):
        self.url, self.anon, self.service, self.t = url, anon, service, transport
    def call(self, method, path, key=None, jwt=None, body=None, extra=None):
        h = {'apikey': key or self.anon, 'Authorization': 'Bearer ' + (jwt or key or self.anon), 'Content-Type': 'application/json'}
        h.update(extra or {})
        code, txt = self.t(method, self.url + path, h, body)
        try: js = json.loads(txt) if txt else None
        except Exception: js = txt
        return code, js
    def admin(self, method, path, body=None): return self.call(method, path, key=self.service, body=body)

def denied(code, js=None):
    """Отказ = 401/403/404/406 или 400/409 с ошибкой, но НЕ успех 2xx."""
    return code != 0 and not (200 <= code < 300)

class Run:
    def __init__(self, api, plan_only=False):
        self.api, self.res, self.plan_only = api, [], plan_only
    def ok(self, name, cond, note=''):
        self.res.append({'name': name, 'ok': bool(cond), 'note': '' if cond else str(note)[:200]})
        print(('✓ ' if cond else '✗ ') + name + ('' if cond else f' — {str(note)[:200]}'))

def rnd(): return secrets.token_hex(4)

def checks(R, node=True):
    a, s = R.api, R.api
    tag = rnd(); pwd = 'Ch' + secrets.token_urlsafe(14) + '9!'
    emails = {k: f'sobranie-check-{tag}-{k}@example.test' for k in 'ABCDE'}
    users, jwts = {}, {}
    has032 = []
    def mk(k):
        c, js = a.admin('POST', '/auth/v1/admin/users', {'email': emails[k], 'password': pwd, 'email_confirm': True})
        if c not in (200, 201) or not isinstance(js, dict) or 'id' not in js: raise Stop(f'не удалось создать тестового пользователя {k}: код {c}')
        users[k] = js['id']
        c, js = a.call('POST', '/auth/v1/token?grant_type=password', body={'email': emails[k], 'password': pwd})
        if c != 200 or not isinstance(js, dict) or 'access_token' not in js: raise Stop(f'вход тестового пользователя {k} не удался: код {c}')
        jwts[k] = js['access_token']
        c, _ = a.call('POST', '/rest/v1/rpc/record_consent', jwt=jwts[k], body={'age16': True, 'religious': True, 'ver': 'realcheck'})
        has032.append(c in (200, 204))
    U = lambda k, m, p, b=None, e=None: a.call(m, p, jwt=jwts[k], body=b, extra=e)
    try:
        for k in 'ABCD': mk(k)
        marker = f'ПроверкаСобрания{tag}'
        # --- 0. служебная схема не открыта через API
        c, _ = a.call('GET', '/rest/v1/ban_hashes?select=h&limit=1', jwt=jwts['B'], extra={'Accept-Profile': 'sob_private'})
        R.ok('служебная схема sob_private не открыта через REST (пользователь)', denied(c), f'код {c}')
        c, _ = a.call('POST', '/rest/v1/rpc/blocked_either', jwt=jwts['B'], body={'a': users['A'], 'b': users['C']}, extra={'Content-Profile': 'sob_private'})
        R.ok('функции sob_private не вызываются через REST', denied(c), f'код {c}')
        c, _ = a.call('GET', '/rest/v1/ban_hashes?select=h&limit=1', extra={'Accept-Profile': 'sob_private'})
        R.ok('служебная схема sob_private не открыта гостю', denied(c), f'код {c}')
        # --- 1. блокировки
        c, _ = U('A', 'POST', '/rest/v1/prayers', {'who': 'Тест A', 't': marker}, {'Prefer': 'return=minimal'})
        R.ok('A публикует молитву', c in (200, 201, 204), f'код {c}')
        see = lambda k: (lambda r: len(r[1]) if isinstance(r[1], list) else -1)(U(k, 'GET', f'/rest/v1/prayers?select=id&t=like.*{marker}*'))
        R.ok('до блокировки B и C видят молитву A', see('B') == 1 and see('C') == 1, (see('B'), see('C')))
        c, _ = U('A', 'POST', '/rest/v1/blocks', {'blocked': users['B']}, {'Prefer': 'return=minimal'})
        R.ok('A блокирует B', c in (200, 201, 204), f'код {c}')
        R.ok('после блокировки B не видит молитву A, C видит', see('B') == 0 and see('C') == 1, (see('B'), see('C')))
        c, js = U('B', 'GET', f'/rest/v1/prayers?select=id&t=like.*{marker}*')
        pid = (U('A', 'GET', f'/rest/v1/prayers?select=id&t=like.*{marker}*')[1] or [{}])[0].get('id')
        c, _ = U('B', 'POST', '/rest/v1/prayer_support', {'prayer_id': pid, 'who': 'Тест B', 't': 'молюсь'})
        R.ok('B не может написать поддержку под молитвой A', denied(c), f'код {c}')
        c, _ = U('C', 'POST', '/rest/v1/prayer_support', {'prayer_id': pid, 'who': 'Тест C', 't': 'молюсь'}, {'Prefer': 'return=minimal'})
        R.ok('C может написать поддержку', c in (200, 201, 204), f'код {c}')
        R.ok('B не видит записи blocks', (U('B', 'GET', '/rest/v1/blocks?select=uid')[1] or []) == [])
        # --- 2. обход прямыми запросами
        c, _ = U('B', 'POST', '/rest/v1/app_moderators', {'uid': users['B'], 'perms': ['reports']})
        R.ok('B не может сделать себя модератором', denied(c), f'код {c}')
        c, _ = U('B', 'POST', '/rest/v1/app_admins', {'uid': users['B']})
        R.ok('B не может сделать себя админом', denied(c), f'код {c}')
        c, _ = U('B', 'POST', '/rest/v1/user_sanctions', {'uid': users['A'], 'kind': 'ban', 'until': 'infinity'})
        R.ok('B не может выдать санкцию', denied(c), f'код {c}')
        c, _ = U('B', 'POST', '/rest/v1/prayers', {'uid': users['A'], 'who': 'подделка', 't': marker + 'fake'})
        R.ok('B не может писать от имени A', denied(c), f'код {c}')
        c, js = U('B', 'PATCH', f'/rest/v1/prayers?id=eq.{pid}', {'t': 'взлом'}, {'Prefer': 'return=representation'})
        R.ok('B не может изменить молитву A', denied(c) or js == [], f'код {c}')
        c, js = U('B', 'DELETE', f'/rest/v1/prayers?id=eq.{pid}', None, {'Prefer': 'return=representation'})
        R.ok('B не может удалить молитву A', denied(c) or js == [], f'код {c}')
        c, _ = U('B', 'POST', '/rest/v1/blocks', {'uid': users['A'], 'blocked': users['C']})
        R.ok('B не может заблокировать от имени A', denied(c), f'код {c}')
        for fn, body in (('purge_claim', {'n': 5}), ('purge_stats', {}), ('mod_lift_email', {'e': 'x@example.test'}), ('mod_decide_report', {'rid': 1, 'd': 'ban', 'rs': 'x'})):
            c, _ = U('B', 'POST', f'/rest/v1/rpc/{fn}', body)
            R.ok(f'{fn}: обычному пользователю отказ', denied(c), f'код {c}')
            c, _ = a.call('POST', f'/rest/v1/rpc/{fn}', body=body)
            R.ok(f'{fn}: гостю отказ', denied(c), f'код {c}')
        c, _ = a.call('POST', '/rest/v1/rpc/delete_me', body={})
        R.ok('delete_me: гостю отказ', denied(c), f'код {c}')
        c, _ = a.call('GET', f'/rest/v1/bug_reports?select=id&limit=1')
        R.ok('гость не читает отчёты об ошибках', denied(c) or _ == [], f'код {c}')
        # --- 3. бан и повторная регистрация (через админ-API: письма не уходят)
        c, _ = a.admin('POST', '/rest/v1/user_sanctions', {'uid': users['D'], 'kind': 'ban', 'until': 'infinity', 'reason': 'проверка'})
        R.ok('сервер принимает санкцию «ban» (031 применена)', c in (200, 201, 204), f'код {c}')
        c, _ = U('D', 'POST', '/rest/v1/prayers', {'who': 'Тест D', 't': marker + 'ban'})
        R.ok('забаненный D не может публиковать молитвы', denied(c), f'код {c}')
        c, _ = U('D', 'POST', '/rest/v1/quizzes', {'id': 'chk' + tag, 'title': 'x', 'data': {}})
        R.ok('забаненный D не может публиковать викторины', denied(c), f'код {c}')
        c, js = U('D', 'POST', '/rest/v1/rpc/delete_me', {})
        R.ok('забаненный D может удалить аккаунт', c in (200, 204) and isinstance(js, dict) and js.get('deleted') is True, f'код {c} {js}')
        local = f'sobranie-check-{tag}-D'
        for variant in (f'{local}@example.test', f'{local.upper()}@EXAMPLE.TEST', f'{local}+x@example.test'):
            c, js = a.admin('POST', '/auth/v1/admin/users', {'email': variant, 'password': pwd, 'email_confirm': True})
            if c in (200, 201) and isinstance(js, dict) and 'id' in js: a.admin('DELETE', f"/auth/v1/admin/users/{js['id']}")
            R.ok(f'повторная регистрация «{variant[:48]}» после бана отклонена', not (c in (200, 201)), f'код {c}')
        c, js = a.admin('POST', '/auth/v1/admin/users', {'email': f'sobranie-check-{tag}-other@example.test', 'password': pwd, 'email_confirm': True})
        R.ok('контроль: другая почта регистрируется (триггер не блокирует всех)', c in (200, 201), f'код {c}')
        if c in (200, 201) and isinstance(js, dict) and 'id' in js: a.admin('DELETE', f"/auth/v1/admin/users/{js['id']}")
        # --- 3b. согласия и выгрузка данных (миграция 032)
        if not any(has032):
            R.ok('миграция 032 (согласия и выгрузка) применена к тестовой базе', False, 'record_consent недоступна: примените 032 к sobranie-test (docs/LAPTOP_MIGRATIONS_026_033.md)')
        else:
            R.ok('миграция 032 (согласия и выгрузка) применена к тестовой базе', True)
            c, _ = U('A', 'POST', '/rest/v1/rpc/record_consent', {'age16': False, 'religious': False, 'ver': 'realcheck'})
            R.ok('согласие без «мне 16 лет» отклоняется', denied(c), f'код {c}')
            c, js = U('B', 'GET', '/rest/v1/user_consents?select=uid')
            R.ok('B видит только свою запись согласий', c == 200 and isinstance(js, list) and len(js) == 1 and js[0].get('uid') == users['B'], f'код {c} {str(js)[:80]}')
            c, _ = U('B', 'POST', '/rest/v1/user_consents', {'uid': users['B'], 'age16_at': '2020-01-01T00:00:00Z'})
            R.ok('B не может записать согласие напрямую в таблицу', denied(c), f'код {c}')
            c, js = U('A', 'POST', '/rest/v1/rpc/export_my_data', {})
            ok_exp = c == 200 and isinstance(js, dict) and js.get('format') == 'sobranie-export-1' and (js.get('account') or {}).get('id') == users['A']
            R.ok('A получает выгрузку своих данных (формат sobranie-export-1)', ok_exp, f'код {c} {str(js)[:100]}')
            R.ok('в выгрузке A нет почты другого пользователя', ok_exp and emails['B'] not in json.dumps(js), '')
            c, _ = U('A', 'POST', '/rest/v1/rpc/export_my_data', {})
            R.ok('повторная выгрузка в ту же минуту ограничена', not (c in (200, 204)), f'код {c}')
            c, _ = a.call('POST', '/rest/v1/rpc/export_my_data', body={})
            R.ok('гостю выгрузка недоступна', denied(c), f'код {c}')
            c, _ = U('B', 'POST', '/rest/v1/rpc/withdraw_religious_consent', {'erase': True})
            R.ok('B отзывает согласие на религиозные данные', c in (200, 204), f'код {c}')
            c, _ = U('B', 'POST', '/rest/v1/prayers', {'who': 'Тест B', 't': marker + 'after-withdraw'})
            R.ok('после отзыва B не может публиковать молитвы', denied(c), f'код {c}')
        # --- 3c. Web Push (миграция 033): подписки добровольные, адреса проверяются, ключи не читаются
        EPG = f'https://fcm.googleapis.com/fcm/send/realcheck-{tag}-abcdefghijklmnop'
        PB = {'k': 'B' + 'x' * 60, 'a': 'tBHItJI5svbpez7KI4CCXg', 'ua': 'desktop', 'c': None}
        c, _ = U('A', 'POST', '/rest/v1/rpc/push_subscribe', {'ep': EPG, **PB})
        if c == 404:
            R.ok('миграция 033 (Web Push) применена к тестовой базе', False, 'push_subscribe недоступна: примените 033 к sobranie-test')
        else:
            R.ok('миграция 033 (Web Push) применена; подписка с настоящим адресом службы принята', c in (200, 204), f'код {c}')
            c, _ = U('A', 'POST', '/rest/v1/rpc/push_subscribe', {'ep': 'https://127.0.0.1/abcdefghijklmnopqrstuvwxyz0123', **PB})
            R.ok('подписка с внутренним адресом отклоняется', denied(c), f'код {c}')
            c, _ = U('A', 'POST', '/rest/v1/rpc/push_subscribe', {'ep': 'https://fcm.googleapis.com.evil.example/x/abcdefghijklmnopqrstuvwxyz', **PB})
            R.ok('подписка с чужим адресом, похожим на службу, отклоняется', denied(c), f'код {c}')
            c, _ = a.call('POST', '/rest/v1/rpc/push_subscribe', body={'ep': EPG, **PB})
            R.ok('гость не может подписаться', denied(c), f'код {c}')
            c, js = U('A', 'GET', '/rest/v1/push_subscriptions?select=endpoint')
            R.ok('адрес подписки клиенту не отдаётся', denied(c), f'код {c}')
            c, js = U('A', 'GET', '/rest/v1/push_subscriptions?select=p256dh,auth')
            R.ok('ключи подписки клиенту не отдаются', denied(c), f'код {c}')
            c, js = U('C', 'GET', '/rest/v1/push_subscriptions?select=id')
            R.ok('C не видит чужие подписки', c == 200 and js == [], f'код {c} {str(js)[:60]}')
            c, _ = U('B', 'POST', '/rest/v1/rpc/push_claim', {'n': 5})
            R.ok('push_claim обычному пользователю: отказ', denied(c), f'код {c}')
            c, _ = a.admin('POST', '/rest/v1/rpc/push_stats', {})
            R.ok('push_stats доступна service_role', c == 200, f'код {c}')
            c, _ = U('A', 'POST', '/rest/v1/rpc/push_unsubscribe', {'ep': EPG})
            R.ok('подписку можно снять', c in (200, 204), f'код {c}')
        # --- 4. удаление аккаунта с файлом + очередь очистки
        path = f"{users['C']}/check-{tag}.txt"
        c, _ = a.call('POST', f'/storage/v1/object/evidence/{path}', jwt=jwts['C'], body=b'sobranie realcheck', extra={'Content-Type': 'text/plain'})
        R.ok('C загружает файл в evidence', c in (200, 201), f'код {c}')
        c, js = U('C', 'POST', '/rest/v1/rpc/delete_me', {})
        R.ok('C удаляет аккаунт; ответ сообщает о файлах', c in (200, 204) and isinstance(js, dict) and js.get('deleted') is True, f'код {c} {js}')
        queued = js.get('files_queued') if isinstance(js, dict) else None
        R.ok('файл поставлен в очередь очистки или удалён сразу', isinstance(queued, int) and queued >= 0, f'files_queued={queued}')
        c, js = a.admin('POST', '/rest/v1/rpc/purge_stats', {})
        R.ok('purge_stats доступна service_role', c == 200, f'код {c}')
        if node and os.environ.get('SOB_SKIP_PURGE') != '1':
            env = dict(os.environ, SUPABASE_URL=a.url, SUPABASE_SERVICE_ROLE_KEY=a.service)
            r = subprocess.run(['node', os.path.join(ROOT, 'tools', 'purge_storage.mjs')], env=env, capture_output=True, text=True, timeout=300)
            R.ok('очистка файлов (tools/purge_storage.mjs) завершилась без ошибок', r.returncode == 0, (r.stderr or r.stdout)[-160:])
        c, js = a.admin('POST', '/storage/v1/object/list/evidence', {'prefix': users['C'], 'limit': 10})
        R.ok('после очистки файлов удалённого аккаунта не осталось', c == 200 and js == [], f'код {c} {str(js)[:80]}')
    finally:
        for k, uid in users.items():
            a.admin('DELETE', f'/auth/v1/admin/users/{uid}')

PLAN = ['Web Push: подписки, проверка адреса службы, ключи не читаются, снятие (миграция 033)', 'согласия 16+ и религиозные данные, выгрузка своих данных, отзыв согласия (миграция 032)', 'служебная схема sob_private не открыта через REST (гость, пользователь)', 'блокировки: молитвы, поддержка, чужие записи blocks', 'обход: модератор/админ/санкции/подмена автора/чужие записи/служебные функции',
        'бан: запрет публикаций, удаление аккаунта разрешено, повторная регистрация (регистр, +тег) отклонена, контроль другой почтой', 'удаление аккаунта с файлом, очередь очистки, tools/purge_storage.mjs, файлов не осталось']

def write_report(R):
    p = os.path.join(ROOT, 'test', '.quality', 'real_supabase.json'); os.makedirs(os.path.dirname(p), exist_ok=True)
    body = json.dumps({'kind': 'real', 'target': 'sobranie-test', 'at': time.strftime('%Y-%m-%d %H:%M:%S'), 'checks': R.res}, ensure_ascii=False, indent=1)
    for secret in (R.api.anon, R.api.service):
        if secret and secret in body: raise Stop('в отчёте найден ключ — отчёт не записан')
    open(p, 'w', encoding='utf-8').write(body); return p

def main(argv=None, transport=real_transport, env=None):
    argv = sys.argv[1:] if argv is None else argv; env = os.environ if env is None else env
    if '--plan' in argv:
        print('План проверки (сеть не используется):'); [print(' •', x) for x in PLAN]; return 0
    try:
        url = guard(env.get('SOB_URL'))
        anon, service = env.get('SOB_ANON_KEY', ''), env.get('SOB_SERVICE_KEY', '')
        if not anon or not service: raise Stop('Нужны переменные SOB_ANON_KEY и SOB_SERVICE_KEY (вводятся в терминале, в чат не присылать).')
        R = Run(Api(url, anon, service, transport))
        try: checks(R, node=transport is real_transport)
        except Stop as e: R.ok('подготовка проверки', False, e)
        p = write_report(R)
    except Stop as e:
        print(str(e)); return 2
    n = sum(x['ok'] for x in R.res); print(f'\nИТОГО {n} / {len(R.res)}\nОтчёт: {os.path.relpath(p, ROOT)} (без секретов)'); return 0 if n == len(R.res) else 1

if __name__ == '__main__': sys.exit(main())
