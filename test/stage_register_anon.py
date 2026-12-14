"""Регистрация по почте и паролю на тестовой базе, где анонимный вход ВЫКЛЮЧЕН (как в sobranie-test).

Что воспроизводим:
  • сборка при старте (ensureSess / nickStatus) шлёт POST /auth/v1/signup с пустым телом;
  • настоящий Supabase с выключенным анонимным входом отвечает 422 anonymous_provider_disabled;
  • регистрация по почте идёт через сервер защиты кода (/api/auth-otp/signup/start) и не зависит от этой ошибки.
С 10.12.2026 регистрация по почте не вызывает Supabase signup: проверяется, что форма кода открывается без ошибок.

В отличие от stage10, мок НЕ выдаёт анонимную сессию на пустой signup: это и скрывало проблему.

Запуск:  python3 test/stage_register_anon.py     (нужна сборка: python3 build.py)
"""
import json, os, re, subprocess, atexit, time, urllib.request as _u
from playwright.sync_api import sync_playwright
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from otp_server_mock import new_state, otp_route

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8766
_srv = subprocess.Popen(['python3', '-m', 'http.server', str(PORT), '--bind', '127.0.0.1'],
                        cwd=os.path.join(ROOT, 'dist'), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
atexit.register(_srv.kill)
# Ждём именно НАШ сервер: если порт занят чужим процессом, наш сервер сразу выходит, и тест останавливается с ясной ошибкой.
for _ in range(150):
    if _srv.poll() is not None:
        raise RuntimeError(f'локальный сервер на порту {PORT} не запустился (порт занят другим процессом)')
    try:
        _u.urlopen(f'http://127.0.0.1:{PORT}/sobranie.html', timeout=1); break
    except Exception:
        time.sleep(0.1)
else:
    raise RuntimeError(f'локальный сервер на порту {PORT} не поднялся за 15 с (сборка dist отсутствует?)')

EMAIL = 'nowy.tester@example.de'
UID = '00000000-0000-0000-0000-00000000c0de'
ML = "window.__C={lat:54.33,lng:10.14};window.__mv=[];window.maplibregl={Map:function(){this.on=(e,f)=>{if(e==='load')setTimeout(f,10)};this.once=()=>{};this.remove=()=>{};this.getCenter=()=>({lat:__C.lat,lng:__C.lng});this.flyTo=o=>{__C={lat:o.center[1],lng:o.center[0]};__mv.forEach(f=>f())};this.off=()=>{};this.on=(e,f)=>{if(e==='load')setTimeout(f,10);if(e==='moveend')__mv.push(f)};this.getZoom=()=>window.__Z||12;this.setStyle=()=>{};this.getStyle=()=>({layers:[]});this.addLayer=()=>{};this.getLayer=()=>null;this.fitBounds=()=>{}},Marker:function(o){this.el=o.element;this.el.style.position='absolute';this.setLngLat=p=>{this.el.style.left=(201+(p[0]-__C.lng)*2400)+'px';this.el.style.top=(437-(p[1]-__C.lat)*4000)+'px';return this};this.addTo=()=>{document.getElementById('map').appendChild(this.el);return this};this.remove=()=>this.el.remove()},LngLatBounds:function(){this.extend=()=>this}};"

signups = []  # журнал всех POST /auth/v1/signup: тело запроса
otp = new_state(EMAIL)  # состояние сервера защиты кода (мок)


def auth(r):
    u = r.request.url
    J = lambda d, s=200: r.fulfill(status=s, content_type='application/json', body=json.dumps(d))
    if u.split('?')[0].endswith('/signup') and r.request.method == 'POST':
        body = r.request.post_data or ''
        signups.append(body)
        try:
            data = json.loads(body) if body else {}
        except ValueError:
            data = {}
        if data.get('email'):      # регистрация по почте через публичный signup больше не используется приложением
            return J({"code": 422, "msg": "must use auth-otp"}, 422)
        # пустое тело = анонимный вход: в sobranie-test он выключен, Supabase отвечает 422
        return J({"code": 422, "error_code": "anonymous_provider_disabled", "msg": "Anonymous sign-ins are disabled"}, 422)
    if '/settings' in u:
        return J({"external": {"email": True, "google": False, "phone": False}, "mailer_autoconfirm": True})
    return J({})


def rest(r):
    J = lambda d, s=200: r.fulfill(status=s, content_type='application/json', body=json.dumps(d))
    return J([])


res = {}


def ok(k, v, note=''):
    res[k] = bool(v)
    print(('✓ ' if v else '✗ ') + k + ((' — ' + str(note)) if note and not v else ''))


with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 390, 'height': 664})
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.route('**/maplibre-gl.js', lambda r: r.fulfill(status=200, content_type='application/javascript', body=ML))
    pg.route(re.compile(r'.*(leaflet(\.min)?\.js|\.css)$'), lambda r: r.fulfill(status=200, body=''))
    pg.route('**/rest/v1/**', rest)
    pg.route('**/api/auth-otp/**', otp_route(otp))
    pg.route('**/auth/v1/**', auth)
    pg.route('**/storage/v1/**', lambda r: r.fulfill(status=200, body='{}'))
    pg.route(re.compile(r'https://(fonts|tiles|nominatim|photon).*'), lambda r: r.fulfill(status=200, body='[]'))
    pg.add_init_script("localStorage.setItem('sob_lang','\"ru\"');")
    pg.goto(f'http://127.0.0.1:{PORT}/sobranie.html')
    pg.wait_for_timeout(1800)

    pg.click('#tup')
    pg.fill('#aname', 'Тестовый Аккаунт')
    pg.fill('#aid', EMAIL)
    pg.fill('#apw', 'secret12')
    pg.fill('#apw2', 'secret12'); pg.check('#aage')
    pg.fill('#anick', 'tester_new')
    before_click = len(signups)
    pg.click('#ago')
    pg.wait_for_timeout(3000)

    err_text = pg.locator('#aerr').inner_text() if pg.locator('#aerr').count() else ''
    during = signups[before_click:]
    anon_during = [s for s in during if not s.strip() or s.strip() == '{}']
    anon_all = [s for s in signups if not s.strip() or s.strip() == '{}']
    start_posts = [x for x in otp['log']['start'] if x.get('email') == EMAIL]

    ok('регистрация по почте уходит на сервер защиты кода', len(start_posts) == 1, otp['log']['start'][:2])
    ok('регистрация по почте не показывает ошибку в форме', err_text.strip() == '', err_text)
    ok('после старта открыта форма ввода кода из письма', pg.locator('#otp').count() == 1)
    ok('аккаунт не сохранён до проверки кода', not pg.evaluate("(email)=>{const v=localStorage.getItem('sob_users');return !!v&&v.includes(email)}", EMAIL))
    ok('во время регистрации не уходит анонимный signup (пустое тело)', len(anon_during) == 0,
       f'{len(anon_during)} пустых signup во время регистрации')
    ok('анонимный вход, отключённый на сервере, не повторяется (не больше одной попытки за сессию)', len(anon_all) <= 1,
       f'{len(anon_all)} пустых signup всего')
    ok('страница без необработанных ошибок', not errs, errs[:2])
    # регрессия 12.12.2026: на предпросмотре каждый запуск давал в консоли 422 от /auth/v1/signup —
    # отказ сервера запоминался только до перезагрузки. Теперь запоминается на сутки.
    n_before = len([s for s in signups if not s.strip() or s.strip() == '{}'])
    pg.reload(); pg.wait_for_timeout(2000)
    n_after = len([s for s in signups if not s.strip() or s.strip() == '{}'])
    ok('после перезагрузки анонимный signup не повторяется (отказ сервера запомнен)', n_after == n_before, f'{n_after - n_before} новых')
    b.close()

print(f"ИТОГО {sum(res.values())} / {len(res)}")
raise SystemExit(0 if all(res.values()) else 1)
