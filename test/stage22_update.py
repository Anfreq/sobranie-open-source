"""Регрессия 01.12.2026: после «Обновить сейчас» окно обновления появлялось снова и снова (телефон брал старый app.js
из кэша сервис-воркера). Проверка на настоящем сервис-воркере: версия v1 → публикуем v2 → «Обновить сейчас» →
загружена v2, окно больше не появляется. Отдельный локальный сервер, копия dist/web во временной папке."""
import os, sys, subprocess, shutil, tempfile, time, atexit
from playwright.sync_api import sync_playwright
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
res = {}
def ok(k, v): res[k] = bool(v); print(('✓ ' if v else '✗ ') + k)
def build(ver, dest):
    env = dict(os.environ, APP_BUILD=ver); p = subprocess.run([sys.executable, 'build.py'], cwd=R, env=env, capture_output=True, text=True); assert p.returncode == 0, p.stderr
    for f in os.listdir(os.path.join(R, 'dist', 'web')):
        s = os.path.join(R, 'dist', 'web', f); d = os.path.join(dest, f)
        shutil.copytree(s, d, dirs_exist_ok=True) if os.path.isdir(s) else shutil.copy(s, d)
site = tempfile.mkdtemp(prefix='upd_')
build('qa-v1', site)
srv = subprocess.Popen([sys.executable, '-m', 'http.server', '8766', '--bind', '127.0.0.1'], cwd=site, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); atexit.register(srv.kill); time.sleep(0.8)
try:
    with sync_playwright() as p:
        b = p.chromium.launch(); c = b.new_context(); pg = c.new_page()
        pg.goto('http://localhost:8766/'); pg.wait_for_timeout(3000); pg.reload(); pg.wait_for_timeout(2000)
        ok('версия 1 загружена и управляется сервис-воркером', pg.evaluate("window.APP_BUILD") == 'qa-v1' and pg.evaluate("!!navigator.serviceWorker.controller"))
        # как на iPhone: новая версия уже на сайте, а сервис-воркер ещё не обновился (sw.js оставляем от версии 1)
        sw1 = open(os.path.join(site, 'sw.js'), encoding='utf-8').read()
        build('qa-v2', site); open(os.path.join(site, 'sw.js'), 'w', encoding='utf-8').write(sw1)
        pg.evaluate("checkUpdate(true)"); pg.wait_for_timeout(2500)
        ok('вышла версия 2 — окно «Доступно обновление»', pg.query_selector('#updm') is not None)
        pg.click('#updn'); pg.wait_for_timeout(7000)
        ok('после «Обновить сейчас» загружена версия 2', pg.evaluate("window.APP_BUILD") == 'qa-v2')
        pg.evaluate("checkUpdate(false)"); pg.wait_for_timeout(2500)
        ok('окно обновления больше не появляется', pg.query_selector('#updm') is None)
        pg.reload(); pg.wait_for_timeout(2500)
        ok('после перезагрузки — по-прежнему версия 2', pg.evaluate("window.APP_BUILD") == 'qa-v2' and pg.query_selector('#updm') is None)
        # Найдено на настоящей тестовой ссылке 02.12.2026: страница уже новой версии (index.html всегда из сети),
        # а новый сервис-воркер «ждал» до закрытия всех вкладок — старые кэши не удалялись, новые правила (кэш звуков)
        # не работали. Страница уже новая → новый воркер включается тихо, без окна и без перезагрузки.
        build('qa-v3', site); pg.reload(); pg.wait_for_timeout(1500); pg.evaluate("window.__mark=1")
        # ждём состояние (воркер активировался, старые кэши удалены), а не фиксированные 6 с:
        # активация сервис-воркера зависит от скорости машины (после перезапуска среды 09.12 падало 6/7)
        _SW = """(async()=>{const r=await navigator.serviceWorker.getRegistration();return {build:window.APP_BUILD,mark:window.__mark||0,waiting:!!r.waiting,
            caches:(await caches.keys()).filter(k=>k.startsWith('sobranie-')),banner:!!document.getElementById('updm')}})()"""
        _t0 = time.time()
        while time.time() - _t0 < 30:
            st = pg.evaluate(_SW)
            if st['build'] == 'qa-v3' and not st['waiting'] and st['caches'] == ['sobranie-qa-v3']:
                break
            pg.wait_for_timeout(250)
        st = pg.evaluate(_SW)
        print('   v3:', st)
        ok('страница уже новой версии: новый сервис-воркер включился сам (не ждёт закрытия вкладок)', st['build'] == 'qa-v3' and not st['waiting'] and st['caches'] == ['sobranie-qa-v3'])
        ok('…без окна обновления и без перезагрузки страницы', not st['banner'] and st['mark'] == 1)
        b.close()
finally:
    srv.kill(); shutil.rmtree(site, ignore_errors=True)
    subprocess.run([sys.executable, 'build.py'], cwd=R, capture_output=True)   # вернуть обычную сборку для остальных тестов
print('ИТОГО', sum(res.values()), '/', len(res))
