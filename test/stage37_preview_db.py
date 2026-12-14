"""Netlify Preview uses only its configured database, even with old browser settings."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
LIVE = 'zyxwvutsrqponmlkjihg.supabase.co'
TEST = 'abcdefghijklmnopqrst.supabase.co'
PREVIEW = 'https://deploy-preview-2--example-app.netlify.app/'
KEY = 'sb_publishable_' + 't' * 24
results = []


def check(label, passed):
    results.append(bool(passed))
    print(('✓ ' if passed else '✗ ') + label)


with tempfile.TemporaryDirectory() as tmp, sync_playwright() as playwright:
    root = Path(tmp)
    shutil.copy(ROOT / 'build.py', root)
    shutil.copytree(ROOT / 'src', root / 'src')
    browser = playwright.chromium.launch()

    def run(context, url='', key='', origin=PREVIEW, try_login=False):
        subprocess.run([sys.executable, 'build.py'], cwd=root, check=True, stdout=subprocess.DEVNULL,
                       env={**os.environ, 'CONTEXT': context, 'SOBRANIE_TEST_SUPABASE_URL': url,
                            'SOBRANIE_TEST_SUPABASE_ANON_KEY': key})
        outbound = []
        ctx = browser.new_context(service_workers='block')
        ctx.add_init_script(f"""localStorage.setItem('sob_sb', JSON.stringify({{
            url:'https://{LIVE}',key:'sb_publishable_old_key_on_this_device'}}))""")

        def network(route):
            requested = urlparse(route.request.url)
            if requested.netloc == urlparse(origin).netloc:
                file = root / 'dist' / 'web' / (requested.path.lstrip('/') or 'index.html')
                return route.fulfill(path=file) if file.is_file() else route.fulfill(status=404, body='')
            if requested.path.startswith(('/auth/v1/', '/rest/v1/', '/storage/v1/')):
                headers = route.request.headers
                outbound.append((requested.netloc, requested.path, headers.get('apikey'), headers.get('authorization')))
                if requested.path == '/auth/v1/token':
                    return route.fulfill(status=400, json={'error_description': 'Invalid login credentials'})
                return route.fulfill(json={'external': {'email': True}})
            return route.abort()

        ctx.route('**/*', network)
        page = ctx.new_page()
        page.goto(origin)
        error = page.get_by_role('alert').filter(has_text='Тестовая база').count()
        if try_login and not error:
            page.fill('#aid', 'qa@example.invalid')
            page.fill('#apw', 'synthetic-password')
            page.click('#ago')
            # ждём запрос входа по состоянию, а не фиксированные 400 мс (под нагрузкой запрос может прийти позже)
            for _ in range(100):
                if any(path == '/auth/v1/token' for _, path, _, _ in outbound):
                    break
                page.wait_for_timeout(100)
        if not error:
            page.wait_for_timeout(400)
        ctx.close()
        return bool(error), outbound

    for label, url, key in [
        ('нет настроек', '', ''),
        ('указана рабочая база', 'https://' + LIVE, KEY),
        ('указан серверный ключ', 'https://' + TEST, 'sb_secret_' + 's' * 24),
        ('нет публичного ключа', 'https://' + TEST, ''),
        ('публичный ключ неполный', 'https://' + TEST, 'sb_publishable_x'),
    ]:
        error, requests = run('deploy-preview', url, key)
        check(f'Preview: {label} — понятная ошибка и ни одного запроса к базе', error and not requests)
    error, requests = run('deploy-preview', 'https://' + TEST, KEY, try_login=True)
    check('Preview: только тестовый проект, сохранённый рабочий адрес проигнорирован',
          not error and bool(requests) and all(host == TEST and key == KEY for host, _, key, _ in requests))
    check('вход: публичный ключ в apikey, токен пользователя в этом запросе отсутствует',
          (TEST, '/auth/v1/token', KEY, None) in requests)
    error, requests = run('branch-deploy')
    check('веточный деплой без настроек не обращается к рабочему проекту', error and not requests)
    error, requests = run('production')
    check('даже обычная сборка на hostname Preview не подключается к рабочему проекту', error and not requests)
    error, requests = run('production', origin='https://example-app.netlify.app/')
    # 10.12: сохранённый рабочий адрес больше не используется ни на одном hostname (изоляция окружений).
    check('у обычной сборки на основном hostname сохранённый рабочий адрес игнорируется: ни одного запроса к рабочей базе',
          not any(host == LIVE for host, _, _, _ in requests))
    browser.close()

print(f'ИТОГО {sum(results)} / {len(results)}')
sys.exit(0 if all(results) else 1)
