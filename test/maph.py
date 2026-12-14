"""Общая обвязка для тестов карты на НАСТОЯЩЕЙ MapLibre 4.7.1 (test/vendor): собрания всех категорий,
церкви из каталога, вход, геопозиция, OSRM. Сеть песочницы закрыта — внешние сервисы подменяются."""
import json, time, re, base64, os, subprocess, atexit
HERE = os.path.dirname(os.path.abspath(__file__))
MLJS = open(os.path.join(HERE, 'vendor', 'maplibre-gl-4.7.1', 'maplibre-gl.js'), encoding='utf-8').read()
V6 = os.path.join(HERE, 'vendor', 'maplibre-gl-6.20.0')
MLCSS = open(os.path.join(HERE, 'vendor', 'maplibre-gl-4.7.1', 'maplibre-gl.css'), encoding='utf-8').read()
U = '00000000-0000-0000-0000-00000000000a'; B = '00000000-0000-0000-0000-00000000000b'
def jwt(sub):
    h = base64.urlsafe_b64encode(b'{"alg":"HS256"}').decode().rstrip('=')
    p = base64.urlsafe_b64encode(json.dumps({"sub": sub, "exp": int(time.time()) + 3600, "is_anonymous": False, "email": "owner@example.test"}).encode()).decode().rstrip('=')
    return h + '.' + p + '.s'
def style(dark=False):
    bg, wa, rd = ('#161b22', '#173352', '#2a3240') if dark else ('#f3efe8', '#a9d3f5', '#ffffff')
    # без внешних плиток: фон + вода/дорога из GeoJSON, чтобы на снимках было видно, где линия
    water = {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [[[10.145, 54.30], [10.20, 54.30], [10.20, 54.36], [10.15, 54.36], [10.145, 54.30]]]}}
    roads = {"type": "FeatureCollection", "features": [{"type": "Feature", "geometry": {"type": "LineString", "coordinates": c}} for c in (
        [[10.10, 54.3233], [10.145, 54.3240]], [[10.123, 54.30], [10.125, 54.35]], [[10.10, 54.3300], [10.145, 54.3305]], [[10.135, 54.30], [10.138, 54.35]])]}
    # кварталы с высотой из OpenStreetMap (как render_height в плитках OpenFreeMap) — для проверки 3D-города
    import random; rnd = random.Random(7); blds = []
    for i in range(14):
        for j in range(10):
            x0, y0 = 10.116 + i * 0.0022, 54.316 + j * 0.0013; h = rnd.choice([9, 12, 15, 21, 30, 45, 70])
            blds.append({"type": "Feature", "properties": {"render_height": h, "render_min_height": 0},
                         "geometry": {"type": "Polygon", "coordinates": [[[x0, y0], [x0 + .0014, y0], [x0 + .0014, y0 + .0008], [x0, y0 + .0008], [x0, y0]]]}})
    return {"version": 8, "sources": {"w": {"type": "geojson", "data": water}, "r": {"type": "geojson", "data": roads}, "b": {"type": "geojson", "data": {"type": "FeatureCollection", "features": blds}}},
            "layers": [{"id": "bg", "type": "background", "paint": {"background-color": bg}},
                       {"id": "water", "type": "fill", "source": "w", "paint": {"fill-color": wa}},
                       {"id": "road", "type": "line", "source": "r", "paint": {"line-color": rd, "line-width": 6}},
                       {"id": "building-3d", "type": "fill-extrusion", "source": "b", "minzoom": 13, "paint": {"fill-extrusion-color": "#e0dbd3", "fill-extrusion-height": ["get", "render_height"], "fill-extrusion-base": 0, "fill-extrusion-opacity": .9}}]}
now = int(time.time() * 1000)
iso = lambda ms: time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(ms / 1000))
CATS = ['service', 'cell', 'prayer', 'bible', 'youth', 'worship', 'evangel', 'fellowship', 'charity', 'nature', 'conference', 'family', 'kids', 'other']
MEETS = [{"id": 300 + i, "uid": B, "t": "Тест " + c, "type": "cross", "category": c, "place_kind": "church", "going": 1,
          "lat": 54.318 + (i // 5) * 0.004, "lng": 10.118 + (i % 5) * 0.005, "area": "Киль", "lang": "Русский", "host": "Борис",
          "starts_at": iso(now + ((-1800e3) if i == 2 else (i + 1) * 3600e3)), "ends_at": iso(now + (i + 2) * 3600e3), "vis": "all", "loc_exact": True}
         for i, c in enumerate(CATS)]
CH = [{"id": 501, "name": "Nikolaikirche", "denomination": "lutheran", "lat": 54.3226, "lng": 10.1374, "street": "Alter Markt", "housenumber": "1", "postcode": "24103", "city": "Kiel", "source": "OpenStreetMap"},
      {"id": 502, "name": "St. Heinrich", "denomination": "catholic", "lat": 54.3290, "lng": 10.1330, "city": "Kiel", "source": "OpenStreetMap", "opening_hours": "Mo-Su 08:00-20:00"}]
GEOM = {"type": "LineString", "coordinates": [[10.1230, 54.3233], [10.1280, 54.3240], [10.1330, 54.3228], [10.1374, 54.3226]]}
OS = {'mode': 'ok', 'n': 0, 'urls': [], 'ts': []}
def osrm(r):
    OS['n'] += 1; OS['urls'].append(r.request.url); OS['ts'].append(time.time())
    if OS['mode'] == 'fail': return r.fulfill(status=503, body='busy')
    car = 'routed-car' in r.request.url
    return r.fulfill(status=200, content_type='application/json',
                     body=json.dumps({"code": "Ok", "routes": [{"distance": 1490.0 if car else 1107.6, "duration": 300.0 if car else 826.6, "geometry": GEOM}]}))
APP_CH = []   # церкви со страницей в «Собрании» (для проверки двойных меток)
WRITES = []   # всё, что приложение пишет в базу (POST/PATCH/PUT) — проверка, что точная позиция туда не уходит
def rest(r):
    path = r.request.url.split('/rest/v1/')[1]; J = lambda d: r.fulfill(status=200, content_type='application/json', body=json.dumps(d))
    if r.request.method in ('POST', 'PATCH', 'PUT') and not path.startswith('rpc/catalog'): WRITES.append(path + ' ' + (r.request.post_data or ''))
    if path.startswith('rpc/catalog_bbox'): return J(CH)
    if path.startswith('church_catalog?select=*'):
        i = int(re.search(r'id=eq\.(\d+)', path).group(1)); return J([c for c in CH if c['id'] == i])
    if path.startswith('meets?select=id,uid'): return J(MEETS)  # контракт: явный список колонок (MEET_COLS)
    if path.startswith('rpc/meet_hosts'): return J([{'id': m.get('id'), 'host': m.get('host',''), 'nick': m.get('nick','')} for m in MEETS])
    if path.startswith('meets?select=*'): return J(MEETS)
    if path.startswith('churches?select=') and APP_CH: return J(APP_CH)
    if path.startswith('rpc/is_mod'): return J(False)
    return J([])
def auth(r):
    u = r.request.url; J = lambda d: r.fulfill(status=200, content_type='application/json', body=json.dumps(d))
    if 'grant_type=password' in u: return J({"access_token": jwt(U), "refresh_token": "r1", "user": {"email": "owner@example.test", "email_confirmed_at": "2026-12-10T10:00:00Z", "user_metadata": {"full_name": "Антон"}}})
    if '/settings' in u: return J({"external": {"email": True}, "mailer_autoconfirm": True})
    return J({})
_srv = {}
def serve(port):
    if port in _srv: return
    _srv[port] = subprocess.Popen(['python3', '-m', 'http.server', str(port), '--bind', '127.0.0.1'], cwd=os.path.join(HERE, '..', 'dist'),
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); atexit.register(_srv[port].kill); time.sleep(0.8)
GL_ARGS = ['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']
def open_app(b, port, w=390, h=844, geo=(54.3233, 10.1230), dark=False, map3d=False, extra_init='', reduce=False, mode=None):
    serve(port)
    ctx = b.new_context(viewport={'width': w, 'height': h}, has_touch=True, color_scheme='dark' if dark else 'light',
                        reduced_motion='reduce' if reduce else 'no-preference',
                        geolocation={'latitude': geo[0], 'longitude': geo[1], 'accuracy': 25} if geo else None,
                        permissions=['geolocation'] if geo else [])
    def v6(r):
        f = r.request.url.split('?')[0].rsplit('/', 1)[1]; ct = 'text/css' if f.endswith('.css') else 'text/javascript'
        try: body = open(os.path.join(V6, f), 'rb').read()
        except FileNotFoundError: return r.fulfill(status=404, body='')
        r.fulfill(status=200, content_type=ct, body=body, headers={'Access-Control-Allow-Origin': '*'})
    ctx.route(re.compile(r'.*/vendor/maplibre-gl-6\.20\.0/.*'), v6)
    pg = ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    pops = []; pg.on('popup', lambda x: pops.append(x.url))
    pg.route(re.compile(r'.*maplibre-gl@4\.7\.1/dist/maplibre-gl\.js$'), lambda r: r.fulfill(status=200, content_type='application/javascript', body=MLJS))
    pg.route(re.compile(r'.*(leaflet(\.min)?\.js|leaflet(\.min)?\.css)$'), lambda r: r.fulfill(status=200, body=''))
    pg.route(re.compile(r'.*maplibre-gl@4\.7\.1/dist/maplibre-gl\.css$'), lambda r: r.fulfill(status=200, content_type='text/css', body=MLCSS))
    pg.route(re.compile(r'https://(fonts|tiles)\..*'), lambda r: r.fulfill(status=200, body=''))   # общий — раньше, стиль — позже (побеждает поздний)
    pg.route(re.compile(r'https://tiles\.openfreemap\.org/styles/.*'), lambda r: r.fulfill(status=200, content_type='application/json', body=json.dumps(style('dark' in r.request.url))))
    pg.route(re.compile(r'https://routing\.openstreetmap\.de/.*'), osrm)
    pg.route(re.compile(r'https://s3\.amazonaws\.com/elevation-tiles-prod/.*'), lambda r: r.fulfill(status=404, body=''))   # рельеф в песочнице недоступен
    pg.route(re.compile(r'https://(maps\.apple\.com|www\.google\.com|maps\.google).*'), lambda r: (pops.append('ext:' + r.request.url), r.abort()))
    pg.route('**/rest/v1/**', rest); pg.route('**/auth/v1/**', auth); pg.route('**/storage/v1/**', lambda r: r.fulfill(status=200, body='{}'))
    pg.add_init_script("localStorage.setItem('sob_lang','\"ru\"');localStorage.setItem('sob_tour2_owner@example.test','true');localStorage.setItem('sob_privOk',JSON.stringify('owner@example.test'));"
                       "localStorage.setItem('sob_hintsDone','true');"
                       f"localStorage.setItem('sob_map3d','{str(map3d).lower()}');" + (f"localStorage.setItem('sob_mapMode','\"{mode}\"');" if mode else '') + (f"localStorage.setItem('sob_theme','\"dark\"');" if dark else '') +
                       "window.__opened=[];window.open=function(u){window.__opened.push(String(u));return null};" + extra_init)
    pg.goto(f'http://127.0.0.1:{port}/sobranie.html'); pg.wait_for_timeout(1500)
    if pg.query_selector('#aid'):
        pg.fill('#aid', 'owner@example.test'); pg.fill('#apw', 'secret12'); pg.click('#ago'); pg.wait_for_timeout(2000)
    pg.wait_for_function("window.__mapgl&&__mapgl()&&__mapgl().loaded()", timeout=25000)
    pg.evaluate("document.querySelectorAll('.toast,.ixnote,.hint-card').forEach(e=>e.remove())")
    return ctx, pg, errs, pops
