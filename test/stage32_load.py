"""Скорость первой загрузки (02.12.2026): на медленной сети приложение открывалось ~30 с — до первого экрана браузер
обязан был скачать 0,9 МБ (сжатыми): голос Ихти (28 фраз) и фото баннеров лежали внутри assets.js в base64.
Проверки: (1) блокирующие ресурсы первого экрана ≤ 330 КБ в gzip; (2) голос Ихти догружается фоном и полностью;
(3) фото баннеров — отдельные кэшируемые файлы и показываются; (4) подсказка до загрузки голоса не ломается;
(5) сервис-воркер и версия (?v=) не мешают получить новую сборку."""
import os, re, sys, gzip, json, time, subprocess, atexit
from playwright.sync_api import sync_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); W = os.path.join(ROOT, 'dist', 'web')
res = []
def ok(k, v, note=''):
    res.append(bool(v)); print(('✓ ' if v else '✗ ') + k + (('  — ' + str(note)[:300]) if note and not v else ''))
html = open(os.path.join(W, 'index.html'), encoding='utf-8').read()
blocking = [f for f in re.findall(r'<script src="([^"?]+)[^"]*"></script>', html) + re.findall(r'<link rel="stylesheet" href="([^"?]+)', html) if not f.startswith('http')]
cdn = re.findall(r'<script src="(https?://[^"]+)"></script>', html); print('   внешние блокирующие скрипты (CDN, кэшируются браузером):', cdn)
gz = lambda f: len(gzip.compress(open(os.path.join(W, f), 'rb').read(), 9))
total = gz('index.html') + sum(gz(f) for f in blocking)
print('   блокирующие ресурсы:', blocking, '— всего', total // 1024, 'КБ gzip')
ok('первый экран: блокирующие ресурсы ≤ 330 КБ (gzip)', total <= 330 * 1024, f'{total//1024} КБ')
srv = subprocess.Popen(['python3', '-m', 'http.server', '8793', '--bind', '127.0.0.1'], cwd=W, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); atexit.register(srv.kill); time.sleep(0.8)
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 390, 'height': 844}); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.route(re.compile(r'^https?://(?!127\.0\.0\.1).*'), lambda r: r.abort())
    t0 = time.time(); pg.goto('http://127.0.0.1:8793/index.html'); pg.wait_for_selector('#login', state='attached'); t_first = time.time() - t0
    early = pg.evaluate("typeof IHTI_AUDIO!=='undefined'?Object.keys(IHTI_AUDIO).length:-1")
    try: pg.evaluate("typeof tSay==='function'&&tSay('Проверка до загрузки голоса','map')")
    except Exception as e: errs.append('tSay: ' + str(e))
    pg.wait_for_function("typeof IHTI_AUDIO!=='undefined'&&Object.keys(IHTI_AUDIO).length>=28", timeout=15000)
    n = pg.evaluate("Object.keys(IHTI_AUDIO).length"); ok('голос Ихти догружен фоном полностью (28 фраз)', n == 28, n)
    ok('голос Ихти — записанные MP3 (data:audio/mpeg)', pg.evaluate("Object.values(IHTI_AUDIO).every(v=>v.startsWith('data:audio/mpeg'))"))
    ph = pg.evaluate("Object.values(BN_PHOTO)")
    ok('фото баннеров — отдельные файлы, а не base64 в скрипте', ph and all(not u.startswith('data:') for u in ph), ph[:2])
    pg.wait_for_timeout(1500)
    loaded = pg.evaluate("Promise.all(Object.values(BN_PHOTO).map(u=>new Promise(r=>{const i=new Image();i.onload=()=>r(i.naturalWidth);i.onerror=()=>r(0);i.src=u})))")
    ok('все фото баннеров загружаются', loaded and all(w > 0 for w in loaded), loaded)
    ok('подсказка с голосом до загрузки голоса не ломает приложение', not errs, errs[:2])
    print('   первая отрисовка:', round(t_first, 2), 'с; фраз голоса в момент первой отрисовки:', early)
    sw = open(os.path.join(W, 'sw.js')).read(); bv = json.load(open(os.path.join(W, 'version.json')))['version']
    ok('сервис-воркер и index.html несут номер этой сборки (обновление не застрянет в кэше)', bv in sw and ('?v=' + bv) in html)
    b.close()
print('ИТОГО', sum(res), '/', len(res)); sys.exit(0 if all(res) else 1)
