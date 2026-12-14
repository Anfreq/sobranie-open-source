"""Восстановление пароля по коду из письма (интерфейс): код и новый пароль проверяет сервер (мок /api/auth-otp/*).

Проверяем:
  • «Забыли пароль» отправляет почту на /api/auth-otp/recover/start, а не в Supabase recover;
  • неверный код показывает остаток попыток; короткий пароль отклоняется до проверки кода;
  • верный код и новый пароль: запрос уходит на сервер, вход паролем выполнен;
  • в запросе нет публичного /auth/v1/recover и /auth/v1/verify.
Запуск:  python3 test/stage_recover_otp.py     (нужна сборка: python3 build.py)
"""
import json, os, re, subprocess, atexit, time, urllib.request as _u
from playwright.sync_api import sync_playwright
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from otp_server_mock import new_state, otp_route, auth_route, OK_CODE, EMAIL

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8771
_srv = subprocess.Popen(['python3', '-m', 'http.server', str(PORT), '--bind', '127.0.0.1'],
                        cwd=os.path.join(ROOT, 'dist'), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
atexit.register(_srv.kill)
for _ in range(150):
    if _srv.poll() is not None:
        raise RuntimeError(f'локальный сервер на порту {PORT} не запустился (порт занят другим процессом)')
    try:
        _u.urlopen(f'http://127.0.0.1:{PORT}/sobranie.html', timeout=1); break
    except Exception:
        time.sleep(0.1)
else:
    raise RuntimeError(f'локальный сервер на порту {PORT} не поднялся за 15 с (сборка dist отсутствует?)')

ML = "window.maplibregl={Map:function(){this.on=(e,f)=>{if(e==='load')setTimeout(f,10)};this.once=()=>{};this.remove=()=>{};this.getCenter=()=>({lat:54.33,lng:10.14});this.flyTo=()=>{};this.addControl=()=>{};this.getZoom=()=>14;this.getBearing=()=>0;this.getPitch=()=>0;this.setPitch=()=>{};this.setBearing=()=>{};this.resize=()=>{};this.addSource=()=>{};this.addLayer=()=>{};this.getLayer=()=>null;this.getSource=()=>null;this.setFilter=()=>{};this.setPaintProperty=()=>{};this.setLayoutProperty=()=>{};this.setStyle=()=>{};this.getStyle=()=>({layers:[]});this.isStyleLoaded=()=>true;this.loaded=()=>true;this.project=()=>({x:0,y:0});this.unproject=()=>({lng:10.14,lat:54.33});this.getCanvas=()=>document.createElement('canvas');this.fitBounds=()=>{};this.easeTo=()=>{};this.jumpTo=()=>{};this.getContainer=()=>document.createElement('div')};window.maplibregl.NavigationControl=function(){};window.maplibregl.GeolocateControl=function(){};window.maplibregl.ScaleControl=function(){};window.maplibregl.AttributionControl=function(){};window.maplibregl.Marker=function(){this.setLngLat=()=>this;this.addTo=()=>this;this.remove=()=>{};this.getElement=()=>document.createElement('div')};window.maplibregl.Popup=function(){this.setLngLat=()=>this;this.setHTML=()=>this;this.setText=()=>this;this.addTo=()=>this;this.remove=()=>{}};window.maplibregl.LngLatBounds=function(){this.extend=()=>this;this.toArray=()=>[[0,0],[0,0]]};"
res = {}
state = new_state()
supa_hits = []


def ok(k, v, note=''):
    res[k] = bool(v)
    print(('✓ ' if v else '✗ ') + k + ((' — ' + str(note)) if note and not v else ''))


def auth_spy(r):
    if re.search(r'/auth/v1/(recover|verify)', r.request.url):
        supa_hits.append(r.request.url)
    return auth_route(state)(r)


def new_page(b):
    pg = b.new_page(viewport={'width': 390, 'height': 664})
    pg.route('**/maplibre-gl.js', lambda r: r.fulfill(status=200, content_type='application/javascript', body=ML))
    pg.route(re.compile(r'.*(leaflet(\.min)?\.js|\.css)$'), lambda r: r.fulfill(status=200, body=''))
    pg.route('**/rest/v1/**', lambda r: r.fulfill(status=200, content_type='application/json', body='[]'))
    pg.route('**/api/auth-otp/**', otp_route(state))
    pg.route('**/auth/v1/**', auth_spy)
    pg.route('**/storage/v1/**', lambda r: r.fulfill(status=200, body='{}'))
    pg.route(re.compile(r'https://(fonts|tiles|nominatim|photon).*'), lambda r: r.fulfill(status=200, body='[]'))
    pg.add_init_script("localStorage.setItem('sob_lang','\"ru\"');")
    pg.goto(f'http://127.0.0.1:{PORT}/sobranie.html')
    pg.wait_for_timeout(1200)
    return pg


def logged(pg):
    return pg.evaluate("(()=>{try{const s=JSON.parse(localStorage.getItem('sob_sbsess')||'null');return !!(s&&!s.anon&&s.rt)}catch(e){return false}})()")


with sync_playwright() as p:
    b = p.chromium.launch()
    state.update(new_state(EMAIL)); state['confirmed'] = True   # аккаунт уже подтверждён: восстановление имеет смысл
    pg = new_page(b)
    pg.fill('#aid', EMAIL)
    pg.click('#aforgot')
    pg.fill('#fpid', EMAIL)
    pg.click('#lok')
    pg.wait_for_timeout(900)
    ok('«Забыли пароль» идёт на сервер защиты кода', len(state['log']['recover_start']) == 1 and state['log']['recover_start'][0].get('email') == EMAIL,
       state['log']['recover_start'][:1])
    ok('форма кода и нового пароля открыта', pg.locator('#otp').count() == 1 and pg.locator('#np1').count() == 1)
    pg.fill('#otp', '00000000'); pg.fill('#np1', 'new-pass-1'); pg.fill('#np2', 'new-pass-1')
    pg.click('#lok')
    pg.wait_for_timeout(700)
    ok('неверный код: сообщение с остатком попыток', re.search(r'Неверный код.*Осталось попыток', pg.locator('body').inner_text()) is not None)
    ok('неверный код: сессии нет', not logged(pg))
    before = len(state['log']['recover_verify'])
    pg.fill('#otp', OK_CODE); pg.fill('#np1', '123'); pg.fill('#np2', '123')
    pg.click('#lok')
    pg.wait_for_timeout(700)
    ok('короткий пароль: сообщение о минимальной длине', re.search(r'минимум 6', pg.locator('body').inner_text(), re.I) is not None)
    ok('короткий пароль: на сервер не отправлен', len(state['log']['recover_verify']) == before)
    pg.fill('#np1', 'new-pass-1'); pg.fill('#np2', 'new-pass-1')
    pg.click('#lok')
    pg.wait_for_timeout(1200)
    ok('верный код и новый пароль: запрос на сервер', state['log']['recover_verify'] and state['log']['recover_verify'][-1].get('password') == 'new-pass-1')
    ok('верный код и новый пароль: вход выполнен', logged(pg))
    ok('публичные /auth/v1/recover и /auth/v1/verify не вызывались', not supa_hits, supa_hits[:2])
    pg.close()
    b.close()

print(f"ИТОГО {sum(res.values())} / {len(res)}")
raise SystemExit(0 if all(res.values()) else 1)
