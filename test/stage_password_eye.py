"""Значок глаза в полях пароля: открытый глаз = пароль виден, перечёркнутый = скрыт, по умолчанию скрыт.

Формы: вход, регистрация, смена пароля (после письма восстановления). Восстановление само по себе
вводит только e-mail, поля пароля там нет. Проверяем состояние иконки (видимость SVG), aria-label и type поля.

Запуск:  python3 test/stage_password_eye.py     (нужна сборка: python3 build.py)
"""
import json, os, re, subprocess, atexit, time, urllib.request as _u
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8768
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
ML = "window.maplibregl={Map:function(){this.on=(e,f)=>{if(e==='load')setTimeout(f,10)};this.once=()=>{};this.remove=()=>{};this.getCenter=()=>({lat:54.33,lng:10.14});this.flyTo=()=>{};this.addControl=()=>{};this.getZoom=()=>14;this.isMoving=()=>false;this.getStyle=()=>({layers:[]});this.getCanvas=()=>document.createElement('canvas');this.resize=()=>{};this.setStyle=()=>{};this.addSource=()=>{};this.addLayer=()=>{};this.getSource=()=>null;this.getLayer=()=>null;this.setFilter=()=>{};this.setPaintProperty=()=>{};this.setLayoutProperty=()=>{};this.fitBounds=()=>{};this.easeTo=()=>{};this.jumpTo=()=>{};this.project=()=>({x:0,y:0});this.unproject=()=>({lng:0,lat:0});this.queryRenderedFeatures=()=>[];this.hasImage=()=>false;this.addImage=()=>{};this.loaded=()=>true;this.getBearing=()=>0;this.getPitch=()=>0;this.setCenter=()=>{};this.setZoom=()=>{}}};window.maplibregl.NavigationControl=function(){};window.maplibregl.GeolocateControl=function(){};window.maplibregl.ScaleControl=function(){};window.maplibregl.AttributionControl=function(){};window.maplibregl.Marker=function(){this.setLngLat=()=>this;this.addTo=()=>this;this.remove=()=>{};this.getElement=()=>document.createElement('div')};window.maplibregl.Popup=function(){this.setLngLat=()=>this;this.setHTML=()=>this;this.setDOMContent=()=>this;this.addTo=()=>this;this.remove=()=>{}};"


def user():
    return {"id": UID, "email": EMAIL, "user_metadata": {"full_name": "Тестовый Аккаунт"},
            "identities": [{"provider": "email"}], "app_metadata": {"provider": "email"},
            "email_confirmed_at": "2026-12-10T10:00:00Z"}


def auth(r):
    u = r.request.url.split('?')[0]
    J = lambda d, s=200: r.fulfill(status=s, content_type='application/json', body=json.dumps(d))
    if u.endswith('/user'):
        return J(user())
    if '/settings' in u:
        return J({"external": {"email": True, "google": False, "phone": False}, "mailer_autoconfirm": False})
    return J({"code": 400, "error_code": "email_not_confirmed", "msg": "Email not confirmed"}, 400)


def rest(r):
    r.fulfill(status=200, content_type='application/json', body='[]')


res = {}


def ok(k, v, note=''):
    res[k] = bool(v)
    print(('✓ ' if v else '✗ ') + k + ((' — ' + str(note)) if note and not v else ''))


def icon_state(pg, sel):
    """Какая иконка видна: 'open' (открытый глаз) или 'crossed' (перечёркнутый)."""
    return pg.evaluate("""(sel)=>{const b=document.querySelector(sel);if(!b)return 'none';
      const on=b.querySelector('.i-on'),off=b.querySelector('.i-off');
      const vis=e=>e&&parseFloat(getComputedStyle(e).opacity)>0.5;
      return vis(on)&&!vis(off)?'open':(vis(off)&&!vis(on)?'crossed':'unclear')}""", sel)


def pw_type(pg, sel):
    return pg.evaluate("(s)=>{const e=document.querySelector(s);return e?e.type:'none'}", sel)


def check_eye(pg, btn, inputs, label):
    ok(f'{label}: значок есть', pg.locator(btn).count() == 1)
    ok(f'{label}: по умолчанию пароль скрыт (поле type=password)', pw_type(pg, inputs[0]) == 'password', pw_type(pg, inputs[0]))
    ok(f'{label}: по умолчанию перечёркнутый глаз', icon_state(pg, btn) == 'crossed', icon_state(pg, btn))
    ok(f'{label}: по умолчанию aria-label «Показать пароль»',
       pg.locator(btn).get_attribute('aria-label') == 'Показать пароль')
    pg.click(btn)
    pg.wait_for_timeout(300)
    ok(f'{label}: после нажатия пароль виден', pw_type(pg, inputs[0]) == 'text', pw_type(pg, inputs[0]))
    ok(f'{label}: пароль виден — открытый глаз', icon_state(pg, btn) == 'open', icon_state(pg, btn))
    ok(f'{label}: aria-label «Скрыть пароль» при видимом пароле',
       pg.locator(btn).get_attribute('aria-label') == 'Скрыть пароль')
    pg.click(btn)
    pg.wait_for_timeout(300)
    ok(f'{label}: повторное нажатие снова скрывает пароль', pw_type(pg, inputs[0]) == 'password')
    ok(f'{label}: снова перечёркнутый глаз', icon_state(pg, btn) == 'crossed', icon_state(pg, btn))


with sync_playwright() as p:
    b = p.chromium.launch()

    def new_page(url_suffix=''):
        pg = b.new_page(viewport={'width': 390, 'height': 664})
        pg.route('**/maplibre-gl.js', lambda r: r.fulfill(status=200, content_type='application/javascript', body=ML))
        pg.route(re.compile(r'.*(leaflet(\.min)?\.js|\.css)$'), lambda r: r.fulfill(status=200, body=''))
        pg.route('**/rest/v1/**', rest)
        pg.route('**/auth/v1/**', auth)
        pg.route('**/storage/v1/**', lambda r: r.fulfill(status=200, body='{}'))
        pg.route(re.compile(r'https://(fonts|tiles|nominatim|photon).*'), lambda r: r.fulfill(status=200, body='[]'))
        pg.add_init_script("localStorage.setItem('sob_lang','\"ru\"');")
        pg.goto(f'http://127.0.0.1:{PORT}/sobranie.html{url_suffix}')
        pg.wait_for_timeout(1500)
        return pg

    # вход
    pg = new_page()
    pg.click('#tin')
    pg.wait_for_timeout(300)
    check_eye(pg, '#aeye', ['#apw'], 'вход')
    pg.close()

    # регистрация
    pg = new_page()
    pg.click('#tup')
    pg.wait_for_timeout(300)
    check_eye(pg, '#aeye', ['#apw', '#apw2'], 'регистрация')
    pg.close()

    # смена пароля: открыть через адрес восстановления из письма
    pg = new_page('#access_token=tok-' + UID + '&refresh_token=rt-1&type=recovery')
    pg.wait_for_timeout(800)
    ok('смена пароля: форма открыта', pg.locator('#np1').count() == 1)
    if pg.locator('#np1').count() == 1:
        check_eye(pg, '#npeye', ['#np1', '#np2'], 'смена пароля')
    pg.close()
    b.close()

print(f"ИТОГО {sum(res.values())} / {len(res)}")
raise SystemExit(0 if all(res.values()) else 1)
