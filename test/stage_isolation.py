"""Изоляция во время работы: сборка без моков не отправляет запросы на рабочую базу.

Все запросы, кроме локальных (127.0.0.1), перехватываются и ОБРЫВАЮТСЯ — сеть не используется вообще.
Записываем хосты всех попыток. Проверяем: ни один не ведёт на рабочую базу; попытки входа и
регистрации уходят только на заглушку .invalid (которая в DNS не резолвится).

Запуск:  python3 test/stage_isolation.py     (нужна сборка: python3 build.py)
"""
import os, re, subprocess, atexit, time, urllib.request as _u
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8769
PROD = 'zyxwvutsrqponmlkjihg'
_srv = subprocess.Popen(['python3', '-m', 'http.server', str(PORT), '--bind', '127.0.0.1'],
                        cwd=os.path.join(ROOT, 'dist'), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
atexit.register(_srv.kill)
for _ in range(150):
    try:
        _u.urlopen(f'http://127.0.0.1:{PORT}/sobranie.html', timeout=1); break
    except Exception:
        time.sleep(0.1)

res = {}
ATTEMPTS = []   # все внешние попытки соединения (хост)


def ok(k, v, note=''):
    res[k] = bool(v)
    print(('✓ ' if v else '✗ ') + k + ((' — ' + str(note)) if note and not v else ''))


def guard(r):
    host = urlparse(r.request.url).hostname or ''
    if host in ('127.0.0.1', 'localhost'):
        return r.continue_()
    ATTEMPTS.append(host)
    return r.abort()


with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 390, 'height': 664})
    pg.route('**/*', guard)
    pg.add_init_script("localStorage.setItem('sob_lang','\"ru\"');")
    pg.goto(f'http://127.0.0.1:{PORT}/sobranie.html')
    pg.wait_for_timeout(1500)

    # вход по почте и паролю
    pg.click('#tin')
    pg.fill('#aid', 'isolation.test@example.de')
    pg.fill('#apw', 'secret12')
    pg.click('#ago')
    pg.wait_for_timeout(1500)

    # регистрация по почте
    pg.click('#tup')
    pg.fill('#aname', 'Изоляция')
    pg.fill('#aid', 'isolation.test@example.de')
    pg.fill('#apw', 'secret12')
    pg.fill('#apw2', 'secret12'); pg.check('#aage')
    pg.fill('#anick', 'isolation_t')
    pg.click('#ago')
    pg.wait_for_timeout(2000)
    b.close()

prod_hits = [h for h in ATTEMPTS if PROD in (h or '')]
ok('ни одна попытка не ведёт на рабочую базу', not prod_hits, prod_hits[:3])
AUTH = [h for h in ATTEMPTS if 'supabase' in (h or '') or (h or '').endswith('.invalid')]
ok('попытки входа/регистрации были и ушли только на заглушку .invalid',
   AUTH and all(h.endswith('.invalid') for h in AUTH), sorted(set(AUTH))[:5])
print('внешние попытки (хосты):', sorted(set(ATTEMPTS)) or 'нет')

print(f"ИТОГО {sum(res.values())} / {len(res)}")
raise SystemExit(0 if all(res.values()) else 1)
