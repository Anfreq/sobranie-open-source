"""Preview must not keep a session from the production project in browser storage.

Regression: before the preview isolation, the app stored its session under the
unprefixed key `sob_sbsess` on the same origin. The preview origin kept a
production refresh token there. On a preview build, legacy unprefixed `sob_*`
keys and the shared `sobranie` IndexedDB must be removed on start.
"""
import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
LIVE = 'zyxwvutsrqponmlkjihg'
TEST = 'abcdefghijklmnopqrst'
PREVIEW = 'https://deploy-preview-2--example-app.netlify.app/'
KEY = 'sb_publishable_' + 't' * 24
results = []


def check(label, passed):
    results.append(bool(passed))
    print(('✓ ' if passed else '✗ ') + label)


def b64(obj):
    return base64.urlsafe_b64encode(json.dumps(obj).encode()).decode().rstrip('=')


# A fake token issued by the LIVE project; the test never uses a real secret.
LIVE_TOKEN = '.'.join([b64({'alg': 'HS256'}), b64({'iss': f'https://{LIVE}.supabase.co/auth/v1', 'ref': LIVE, 'exp': 4102444800}), 'sig'])
LEGACY_SESSION = json.dumps({'at': LIVE_TOKEN, 'rt': 'legacy-refresh', 'exp': 4102444800, 'uid': 'live-user', 'email': 'x@example.invalid', 'saved': 1})

with tempfile.TemporaryDirectory() as tmp, sync_playwright() as playwright:
    root = Path(tmp)
    shutil.copy(ROOT / 'build.py', root)
    shutil.copytree(ROOT / 'src', root / 'src')
    subprocess.run([sys.executable, 'build.py'], cwd=root, check=True, stdout=subprocess.DEVNULL,
                   env={**os.environ, 'CONTEXT': 'deploy-preview',
                        'SOBRANIE_TEST_SUPABASE_URL': f'https://{TEST}.supabase.co',
                        'SOBRANIE_TEST_SUPABASE_ANON_KEY': KEY})
    browser = playwright.chromium.launch()
    ctx = browser.new_context(service_workers='block')
    ctx.add_init_script(f"""
        if (!sessionStorage.getItem('planted')) {{
            localStorage.setItem('sob_sbsess', {json.dumps(LEGACY_SESSION)});
            localStorage.setItem('sob_user', JSON.stringify({{email:'x@example.invalid'}}));
            sessionStorage.setItem('planted', '1');
        }}""")
    hosts = []

    def network(route):
        requested = urlparse(route.request.url)
        if requested.netloc == urlparse(PREVIEW).netloc:
            file = root / 'dist' / 'web' / (requested.path.lstrip('/') or 'index.html')
            return route.fulfill(path=file) if file.is_file() else route.fulfill(status=404, body='')
        if requested.netloc.endswith('.supabase.co'):
            hosts.append(requested.netloc)
            return route.fulfill(json={})
        return route.abort()

    ctx.route('**/*', network)
    page = ctx.new_page()
    page.goto(PREVIEW)
    page.wait_for_timeout(2500)
    storage = page.evaluate("Object.keys(localStorage)")
    check('legacy unprefixed sob_sbsess is removed on the preview', 'sob_sbsess' not in storage)
    check('legacy unprefixed sob_user is removed on the preview', 'sob_user' not in storage)
    names = page.evaluate("indexedDB.databases ? indexedDB.databases().then(d => d.map(x => x.name)) : []")
    check('legacy shared IndexedDB "sobranie" is removed on the preview', 'sobranie' not in (names or []))
    check('no request reached the production project', all(LIVE not in h for h in hosts))
    browser.close()

print(f'\nИТОГО {sum(results)} / {len(results)}')
sys.exit(0 if all(results) else 1)
