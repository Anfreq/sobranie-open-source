"""Мок серверной защиты кода (/api/auth-otp/*) для проверок интерфейса в браузере.

Повторяет контракт netlify/functions/auth-otp.mjs: ответы и коды ошибок. Правила сроков, кулдауна и
суточного лимита проверяются на сервере модульными тестами test/auth_otp.test.mjs, а здесь — поведение
приложения на эти ответы (сообщения, блокировки, одноразовый вход).

Состояние хранится в словаре, который передают тесты: confirmed, burned, fails, pending, log.
"""
import json, time

OK_CODE = '42424242'   # 8 цифр, как OTP_LEN в приложении
UID = '00000000-0000-0000-0000-00000000c0de'
EMAIL = 'otp.tester@example.de'


def new_state(email=EMAIL):
    return {'email': email, 'confirmed': False, 'pending': False, 'burned': False, 'fails': 0,
            'exists_confirmed': False, 'log': {'start': [], 'resend': [], 'verify': [], 'recover_start': [],
                                                 'recover_verify': []}}


def user(confirmed, email=EMAIL):
    return {"id": UID, "email": email, "user_metadata": {"full_name": "Тест"},
            "identities": [{"provider": "email"}], "app_metadata": {"provider": "email"},
            "email_confirmed_at": "2026-12-10T10:00:00Z" if confirmed else None}


def otp_route(state):
    """Обработчик маршрута '**/api/auth-otp/**' для page.route."""
    def handle(r):
        action = r.request.url.split('/api/auth-otp/')[-1].split('?')[0]
        body = json.loads(r.request.post_data or '{}') if r.request.post_data else {}
        J = lambda d, s=200: r.fulfill(status=s, content_type='application/json', body=json.dumps(d))
        if r.request.method != 'POST':
            return J({'error': 'method'}, 405)
        if action == 'signup/start':
            state['log']['start'].append(body)
            if state['exists_confirmed']:
                return J({'ok': True, 'retry_after': 60})   # как сервер: без раскрытия, что почта занята
            state['pending'] = True
            state['burned'] = False
            state['fails'] = 0
            return J({'ok': True, 'retry_after': 60})
        if action == 'signup/resend':
            state['log']['resend'].append(body)
            if not state['pending']:
                return J({'ok': True, 'retry_after': 60})   # без регистрации — тот же ответ, письма нет
            state['burned'] = False
            state['fails'] = 0
            return J({'ok': True, 'retry_after': 60})
        if action == 'signup/verify':
            state['log']['verify'].append(body.get('code'))
            if state['burned']:
                return J({'error': 'burned'}, 423)
            if not state['pending']:
                return J({'error': 'wrong', 'left': 5}, 400)   # нет кода — как неверный код
            if body.get('code') == OK_CODE:
                state['confirmed'] = True
                state['pending'] = False
                return J({'ok': True})
            state['fails'] += 1
            if state['fails'] >= 5:
                state['burned'] = True
                return J({'error': 'burned'}, 423)
            return J({'error': 'wrong', 'left': 5 - state['fails']}, 400)
        if action == 'recover/start':
            state['log']['recover_start'].append(body)
            return J({'ok': True, 'retry_after': 60})
        if action == 'recover/verify':
            state['log']['recover_verify'].append(body)
            if len(body.get('password') or '') < 6:
                return J({'error': 'password'}, 400)
            if body.get('code') == OK_CODE:
                state['confirmed'] = True
                return J({'ok': True})
            return J({'error': 'wrong', 'left': 4}, 400)
        return J({'error': 'route'}, 404)
    return handle


def auth_route(state):
    """Обработчик '**/auth/v1/**' — только вход паролем после подтверждения (как в Supabase)."""
    def handle(r):
        u = r.request.url.split('?')[0]
        J = lambda d, s=200: r.fulfill(status=s, content_type='application/json', body=json.dumps(d))
        if '/settings' in u:
            return J({"external": {"email": True, "google": False, "phone": False}, "mailer_autoconfirm": False})
        if u.endswith('/token') and r.request.method == 'POST':
            if state['confirmed']:
                return J({"access_token": "tok-" + UID, "refresh_token": "rt-1", "token_type": "bearer",
                          "expires_in": 3600, "expires_at": int(time.time()) + 3600, "user": user(True, state['email'])})
            return J({"code": 400, "error_code": "email_not_confirmed", "msg": "Email not confirmed"}, 400)
        if u.endswith('/signup') and r.request.method == 'POST':
            # публичная регистрация Supabase больше не используется приложением для почты
            state['log'].setdefault('supabase_signup', []).append(r.request.post_data or '')
            return J({"code": 422, "msg": "signups disabled for this test"}, 422)
        return J({"code": 400, "error_code": "email_not_confirmed", "msg": "Email not confirmed"}, 400)
    return handle
