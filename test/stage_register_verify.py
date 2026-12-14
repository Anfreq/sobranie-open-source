"""Регистрация по почте: подтверждение кода и вход без подтверждённой почты (регрессии 10.12).

Что воспроизводим (ошибки, найденные на настоящем iPhone в Deploy Preview):
  1. ссылка из письма вела на localhost: signup не передаёт redirect_to текущего адреса;
  2. ошибка неверного/просроченного кода показывалась английским текстом сервера;
  3. короткий код (меньше 6 цифр) уводил на вход без проверки кода;
  4. сессия с пользователем без email_confirmed_at принималась как вход по почте.

С 10.12.2026 код проверяет сервер защиты (/api/auth-otp/*, мок test/otp_server_mock.py): неверный код -> 400 wrong.
Вход по паролю для неподтверждённой почты -> 400 email_not_confirmed (как в настоящем Supabase).
Регистрация по почте больше не идёт через Supabase signup, поэтому пункт 3 проверяет серверный старт и отсутствие ссылки.
Для пункта 4 мок намеренно отдаёт сессию без подтверждения, чтобы проверить защиту клиента.

Запуск:  python3 test/stage_register_verify.py     (нужна сборка: python3 build.py)
"""
import json, os, re, subprocess, atexit, time, urllib.request as _u
from playwright.sync_api import sync_playwright
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from otp_server_mock import new_state, otp_route, OK_CODE as MOCK_OK

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8767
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
OK_CODE = MOCK_OK   # длина как у OTP_LEN в приложении (8)
OTP = new_state(EMAIL)
ML = "window.__C={lat:54.33,lng:10.14};window.__mv=[];window.maplibregl={Map:function(){this.on=(e,f)=>{if(e==='load')setTimeout(f,10)};this.once=()=>{};this.remove=()=>{};this.getCenter=()=>({lat:__C.lat,lng:__C.lng});this.flyTo=o=>{__C={lat:o.center[1],lng:o.center[0]}};this.addControl=()=>{};this.getZoom=()=>14;this.isMoving=()=>false;this.getStyle=()=>({layers:[]});this.getCanvas=()=>document.createElement('canvas');this.resize=()=>{};this.setStyle=()=>{};this.addSource=()=>{};this.addLayer=()=>{};this.getSource=()=>null;this.getLayer=()=>null;this.setFilter=()=>{};this.setPaintProperty=()=>{};this.setLayoutProperty=()=>{};this.fitBounds=()=>{};this.easeTo=()=>{};this.jumpTo=()=>{};this.project=()=>({x:0,y:0});this.unproject=()=>({lng:0,lat:0});this.queryRenderedFeatures=()=>[];this.hasImage=()=>false;this.addImage=()=>{};this.loaded=()=>true;this.getBearing=()=>0;this.getPitch=()=>0;this.setCenter=()=>{};this.setZoom=()=>{}}};window.maplibregl.NavigationControl=function(){};window.maplibregl.GeolocateControl=function(){};window.maplibregl.ScaleControl=function(){};window.maplibregl.AttributionControl=function(){};window.maplibregl.Marker=function(){this.setLngLat=()=>this;this.addTo=()=>this;this.remove=()=>{};this.getElement=()=>document.createElement('div')};window.maplibregl.Popup=function(){this.setLngLat=()=>this;this.setHTML=()=>this;this.setDOMContent=()=>this;this.addTo=()=>this;this.remove=()=>{}};"

# режим моков, меняется между сценариями
MODE = {'login': 'not_confirmed'}   # not_confirmed | unconfirmed_session
SIGNUPS = []                       # все POST /auth/v1/signup: полный адрес запроса (с redirect_to)
EMAIL_SIGNUPS = []                 # только регистрация по почте (в теле есть email)


def sess(confirmed):
    user = {"id": UID, "email": EMAIL, "user_metadata": {"full_name": "Тестовый Аккаунт"},
            "identities": [{"provider": "email"}], "app_metadata": {"provider": "email"},
            "email_confirmed_at": "2026-12-10T10:00:00Z" if confirmed else None}
    return {"access_token": "tok-" + UID, "refresh_token": "rt-1", "token_type": "bearer",
            "expires_in": 3600, "expires_at": int(time.time()) + 3600, "user": user}


def auth(r):
    u = r.request.url
    body = r.request.post_data or ''
    J = lambda d, s=200: r.fulfill(status=s, content_type='application/json', body=json.dumps(d))
    if u.split('?')[0].endswith('/signup') and r.request.method == 'POST':
        SIGNUPS.append(u)
        if '"email"' in body:
            EMAIL_SIGNUPS.append(u)   # публичная регистрация по почте: в приложении больше не используется
        return J({"code": 422, "msg": "signups by email go through auth-otp"}, 422)
    if 'grant_type=password' in u:
        if MODE['login'] == 'unconfirmed_session':
            return J(sess(False))   # «сервер» отдал сессию без подтверждения: клиент должен отказать
        return J({"code": 400, "error_code": "email_not_confirmed", "msg": "Email not confirmed"}, 400)
    if '/settings' in u:
        return J({"external": {"email": True, "google": False, "phone": False}, "mailer_autoconfirm": False})
    return J({})


def rest(r):
    return r.fulfill(status=200, content_type='application/json', body='[]')


res = {}


def ok(k, v, note=''):
    res[k] = bool(v)
    print(('✓ ' if v else '✗ ') + k + ((' — ' + str(note)) if note and not v else ''))


def new_page(b):
    pg = b.new_page(viewport={'width': 390, 'height': 664})
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.route('**/maplibre-gl.js', lambda r: r.fulfill(status=200, content_type='application/javascript', body=ML))
    pg.route(re.compile(r'.*(leaflet(\.min)?\.js|\.css)$'), lambda r: r.fulfill(status=200, body=''))
    pg.route('**/rest/v1/**', rest)
    pg.route('**/api/auth-otp/**', otp_route(OTP))
    pg.route('**/auth/v1/**', auth)
    pg.route('**/storage/v1/**', lambda r: r.fulfill(status=200, body='{}'))
    pg.route(re.compile(r'https://(fonts|tiles|nominatim|photon).*'), lambda r: r.fulfill(status=200, body='[]'))
    pg.add_init_script("localStorage.setItem('sob_lang','\"ru\"');")
    pg.goto(f'http://127.0.0.1:{PORT}/sobranie.html')
    pg.wait_for_timeout(1500)
    return pg, errs


def is_logged(pg):
    return pg.evaluate("(()=>{try{const s=JSON.parse(localStorage.getItem('sob_sbsess')||'null');return !!(s&&!s.anon&&s.rt)}catch(e){return false}})()")


def start_registration(pg):
    pg.click('#tup')
    pg.fill('#aname', 'Тестовый Аккаунт')
    pg.fill('#aid', EMAIL)
    pg.fill('#apw', 'secret12')
    pg.fill('#apw2', 'secret12'); pg.check('#aage')
    pg.fill('#anick', 'tester_new')
    pg.click('#ago')
    pg.wait_for_timeout(1500)


with sync_playwright() as p:
    b = p.chromium.launch()

    # 1. неверный/просроченный код: сообщение по-русски, сессии нет
    MODE['login'] = 'not_confirmed'
    OTP.update(new_state(EMAIL))
    pg, errs = new_page(b)
    start_registration(pg)
    pg.fill('#otp', '00000000')
    pg.click('#lok')
    pg.wait_for_timeout(1500)
    body_txt = pg.locator('body').inner_text()
    ok('неверный код: сессии нет', not is_logged(pg))
    ok('неверный код: сообщение не на английском (нет слов сервера)',
       not re.search(r'expired|invalid|token', body_txt, re.I), body_txt[-300:])
    ok('неверный код: показано понятное сообщение по-русски о коде',
       re.search(r'код', body_txt, re.I) is not None and re.search(r'неверн|просроч', body_txt, re.I) is not None,
       body_txt[-300:])
    ok('страница без необработанных ошибок (неверный код)', not errs, errs[:2])
    pg.close()

    OTP.update(new_state(EMAIL))
    # 2. короткий код (6 цифр при длине 8): не переходить на вход, а попросить все 8 цифр
    pg, errs = new_page(b)
    start_registration(pg)
    pg.fill('#otp', '424242')
    pg.click('#lok')
    pg.wait_for_timeout(1000)
    body_txt = pg.locator('body').inner_text()
    ok('короткий код: сессии нет', not is_logged(pg))
    ok('короткий код: просят все 8 цифр (не уходят на вход без проверки)',
       re.search(r'все 8 цифр', body_txt) is not None, body_txt[-300:])
    pg.close()

    OTP.update(new_state(EMAIL))
    # 3. регистрация по почте: старт на сервере защиты кода, публичный signup с почтой не вызывается, ссылки нет
    pg, errs = new_page(b)
    EMAIL_SIGNUPS.clear()
    start_registration(pg)
    ok('регистрация: старт на сервере защиты кода', len(OTP['log']['start']) >= 1 and OTP['log']['start'][-1].get('email') == EMAIL)
    ok('регистрация: публичный signup с почтой не вызывается (нет ссылки подтверждения)', len(EMAIL_SIGNUPS) == 0, EMAIL_SIGNUPS[:1])
    pg.close()

    # 4. вход по паролю: сессия без подтверждённой почты не принимается
    MODE['login'] = 'unconfirmed_session'
    pg, errs = new_page(b)
    pg.fill('#aid', EMAIL)
    pg.fill('#apw', 'secret12')
    pg.click('#ago')
    pg.wait_for_timeout(1500)
    body_txt = pg.locator('body').inner_text()
    ok('вход без подтверждения почты: в приложение не пускаем', not is_logged(pg))
    ok('вход без подтверждения почты: сообщение по-русски о неподтверждённой почте',
       re.search(r'не подтвержд', body_txt) is not None, body_txt[-300:])
    pg.close()
    b.close()

print(f"ИТОГО {sum(res.values())} / {len(res)}")
raise SystemExit(0 if all(res.values()) else 1)
