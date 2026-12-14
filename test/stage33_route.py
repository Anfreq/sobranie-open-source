"""Маршрут внутри «Собрания» (просьба Антона, 03.12.2026).
Было: «Маршрут» в карточке церкви/собрания уводил в Google Карты (или Карты телефона).
Нужно: метка → карточка → «Маршрут» → карточка закрывается, на НАШЕЙ карте линия пути (OSRM),
расстояние и время; адрес страницы не меняется, новых окон/вкладок нет. Без геопозиции или при
ошибке сервиса — понятное сообщение внутри приложения, без перехода в другое приложение.
Проверяется на настоящей MapLibre 4.7.1 (test/vendor, лицензия BSD-3) в обычном и 3D-режиме:
линия должна быть именно нарисована (queryRenderedFeatures), а не только добавлена в стиль.
"""
import json, time, re, base64, sys, os, subprocess, atexit
from playwright.sync_api import sync_playwright
from maph import MLCSS, MLJS, style, V6
HERE = os.path.dirname(os.path.abspath(__file__))
_srv = subprocess.Popen(['python3', '-m', 'http.server', '8771', '--bind', '127.0.0.1'], cwd=os.path.join(HERE, '..', 'dist'),
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); atexit.register(_srv.kill); time.sleep(0.8)
U = '00000000-0000-0000-0000-00000000000a'
def jwt(sub):
    h = base64.urlsafe_b64encode(b'{"alg":"HS256"}').decode().rstrip('=')
    p = base64.urlsafe_b64encode(json.dumps({"sub": sub, "exp": int(time.time()) + 3600, "is_anonymous": False, "email": "owner@example.test"}).encode()).decode().rstrip('=')
    return h + '.' + p + '.s'
CH = {"id": 501, "name": "Nikolaikirche", "denomination": "lutheran", "lat": 54.3226, "lng": 10.1374, "street": "Alter Markt", "housenumber": "1",
      "postcode": "24103", "city": "Kiel", "service_times": None, "opening_hours": None, "source": "OpenStreetMap"}
GEOM = {"type": "LineString", "coordinates": [[10.1230, 54.3233], [10.1280, 54.3240], [10.1330, 54.3228], [10.1374, 54.3226]]}
OS = {'mode': 'ok', 'n': 0, 'urls': [], 'pending': None}
def osrm(r):
    OS['n'] += 1; OS['urls'].append(r.request.url)
    if OS['mode'] == 'fail': return r.fulfill(status=503, body='busy')
    if OS['mode'] == 'hold':
        OS['pending'] = r
        return
    deliver_route(r)
def deliver_route(r):
    return r.fulfill(status=200, content_type='application/json',
                     body=json.dumps({"code": "Ok", "routes": [{"distance": 1107.6, "duration": 826.6, "geometry": GEOM}]}))
def rest(r):
    path = r.request.url.split('/rest/v1/')[1]; J = lambda d: r.fulfill(status=200, content_type='application/json', body=json.dumps(d))
    if path.startswith('rpc/catalog_bbox'): return J([CH])
    if path.startswith('rpc/catalog_grid'): return J([])
    if path.startswith('church_catalog?select=*'): return J([CH])
    if path.startswith('rpc/is_mod'): return J(False)
    return J([])
def auth(r):
    u = r.request.url; J = lambda d: r.fulfill(status=200, content_type='application/json', body=json.dumps(d))
    if 'grant_type=password' in u: return J({"access_token": jwt(U), "refresh_token": "r1", "user": {"email": "owner@example.test", "email_confirmed_at": "2026-12-10T10:00:00Z", "user_metadata": {"full_name": "Антон"}}})
    if '/settings' in u: return J({"external": {"email": True}, "mailer_autoconfirm": True})
    return J({})
res = {}
def ok(k, v, extra=''):
    res[k] = bool(v); print(('✓ ' if v else '✗ ') + k + (('  ' + str(extra)) if extra and not v else ''))
ROUTE_STATE = """(()=>{const m=window.__mapgl&&__mapgl();if(!m)return {gl:false};let drawn=0;
 try{drawn=m.getLayer('route-line')?m.queryRenderedFeatures({layers:['route-line']}).length:0}catch(e){}
 const bar=document.getElementById('rtbar');return {gl:true,layer:!!m.getLayer('route-line'),drawn,pitch:Math.round(m.getPitch()),
 sheet:document.getElementById('sheet').classList.contains('on'),bar:bar?bar.innerText:'',href:location.href,opened:(window.__opened||[]).length}})()"""

with sync_playwright() as p:
    b = p.chromium.launch(args=['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
    def page(geo=True, map3d=False):
        ctx = b.new_context(viewport={'width': 390, 'height': 844}, has_touch=True,
                            geolocation={'latitude': 54.3233, 'longitude': 10.1230} if geo else None,
                            permissions=['geolocation'] if geo else [])
        # Treat ESM, the worker and CSS as cross-origin CDN resources, as in production.
        def maplibre6(route):
            name = route.request.url.split('?', 1)[0].rsplit('/', 1)[1]
            filename = os.path.join(V6, name)
            if not os.path.isfile(filename):
                return route.fulfill(status=404, body='')
            content_type = 'text/css' if name.endswith('.css') else 'text/javascript'
            route.fulfill(path=filename, content_type=content_type, headers={'Access-Control-Allow-Origin': '*'})
        ctx.route(re.compile(r'.*/vendor/maplibre-gl-6\.20\.0/.*'), maplibre6)
        pg = ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        pops = []; pg.on('popup', lambda x: pops.append(x.url)); ctx.on('page', lambda x: pops.append('page'))
        pg.route(re.compile(r'.*maplibre-gl@4\.7\.1/dist/maplibre-gl\.js$'), lambda r: r.fulfill(status=200, content_type='application/javascript', body=MLJS))
        pg.route(re.compile(r'.*maplibre-gl@4\.7\.1/dist/maplibre-gl\.css$'), lambda r: r.fulfill(status=200, content_type='text/css', body=MLCSS))
        pg.route(re.compile(r'https://s3\.amazonaws\.com/elevation-tiles-prod/.*'), lambda r: r.fulfill(status=404, body=''))
        pg.route(re.compile(r'.*(leaflet(\.min)?\.js|leaflet(\.min)?\.css)$'), lambda r: r.fulfill(status=200, body=''))
        # в Playwright побеждает маршрут, зарегистрированный ПОЗЖЕ: сначала общий, потом стиль карты
        pg.route(re.compile(r'https://(fonts|tiles)\..*'), lambda r: r.fulfill(status=200, body=''))
        pg.route(re.compile(r'https://tiles\.openfreemap\.org/styles/.*'), lambda r: r.fulfill(status=200, content_type='application/json', body=json.dumps(style())))
        pg.route(re.compile(r'https://routing\.openstreetmap\.de/.*'), osrm)
        pg.route(re.compile(r'https://(maps\.apple\.com|www\.google\.com|maps\.google).*'), lambda r: (pops.append('ext:' + r.request.url), r.abort()))
        pg.route('**/rest/v1/**', rest); pg.route('**/auth/v1/**', auth); pg.route('**/storage/v1/**', lambda r: r.fulfill(status=200, body='{}'))
        pg.add_init_script("localStorage.setItem('sob_lang','\"ru\"');localStorage.setItem('sob_tour2_owner@example.test','true');localStorage.setItem('sob_privOk',JSON.stringify('owner@example.test'));"
                           "window.__opened=[];const _o=window.open;window.open=function(u){window.__opened.push(String(u));return null};")
        pg.goto('http://127.0.0.1:8771/sobranie.html'); pg.wait_for_timeout(1500)
        if pg.query_selector('#aid'):
            pg.fill('#aid', 'owner@example.test'); pg.fill('#apw', 'secret12'); pg.click('#ago'); pg.wait_for_timeout(2000)
        pg.wait_for_function("window.__mapgl&&__mapgl()&&__mapgl().loaded()", timeout=20000)
        if map3d:
            pg.click('#map3d')
            pg.click('#mxmenu [data-mx=city]')
            pg.wait_for_function("window.__mapx && __mapx.state().mode==='city' && __mapx.state().engine.startsWith('6') && !__mapx.state().busy && __mapgl().getPitch()>30", timeout=40000)
        return pg, errs, pops

    def full_path(pg, pops, label):
        url0 = pg.url
        # 1) метка церкви на карте (каталог) → карточка
        pg.evaluate("__mapgl().jumpTo({center:[10.1374,54.3226],zoom:15})"); pg.wait_for_timeout(1500)
        pg.wait_for_selector('[data-cat="501"]', timeout=10000)
        pg.click('[data-cat="501"]'); pg.wait_for_selector('#sheet.on', timeout=5000); pg.wait_for_timeout(900)
        btn = pg.query_selector('#sheet [data-rtgo]')
        ok(f'{label}: в карточке церкви есть кнопка «Показать маршрут на карте»', btn and 'Показать маршрут на карте' in btn.inner_text() and btn.evaluate("e=>e.tagName")=='BUTTON')
        # ТЗ 03.12.2026: Google Карты — только отдельная необязательная ссылка с понятной подписью
        gl = pg.evaluate("[...document.querySelectorAll('#sheet a')].filter(a=>/google\\.com\\/maps|maps\\.apple\\.com/.test(a.href)).map(a=>a.innerText.trim())")
        ok(f'{label}: Google Карты — только отдельная ссылка «Открыть в Google Картах»', gl == ['Открыть в Google Картах'], gl)
        ok(f'{label}: в карточке сказано, что геопозиция уходит в OSRM', 'OSRM' in pg.inner_text('#sheet'))
        n0 = OS['n']; btn.click()
        try: pg.wait_for_function("!!document.getElementById('rtbar')", timeout=25000)
        except Exception: print('   нет панели маршрута:', pg.evaluate("({err:(document.querySelector('.rt-err')||{}).innerText,btn:(document.querySelector('[data-rtgo]')||{}).outerHTML,n:%d})" % OS['n']))
        pg.wait_for_timeout(1800)
        st = pg.evaluate(ROUTE_STATE); print('  ', label, {k: v for k, v in st.items() if k != 'bar'}, '| панель:', st['bar'].replace('\n', ' | '))
        ok(f'{label}: маршрут запрошен у FOSSGIS OSRM (наш сервис)', OS['n'] > n0 and 'routing.openstreetmap.de' in OS['urls'][-1])
        ok(f'{label}: карточка закрылась', not st['sheet'])
        ok(f'{label}: линия маршрута нарисована на нашей карте', st['layer'] and st['drawn'] > 0, st)
        ok(f'{label}: на панели расстояние и время', '1,1 км' in st['bar'] and '14 мин' in st['bar'], st['bar'])
        ok(f'{label}: адрес страницы не изменился', pg.url == url0 and st['href'] == url0, pg.url)
        ok(f'{label}: никаких переходов в другие приложения/окна', not pops and st['opened'] == 0, pops)
        return st

    # --- обычный режим (2D)
    pg, errs, pops = page(geo=True, map3d=False)
    st = full_path(pg, pops, '2D')
    ok('2D: карта без наклона', st['pitch'] == 0, st['pitch'])
    # смена способа: пешком ↔ на машине — тоже внутри приложения
    mb = pg.query_selector('#rtmode')
    ok('панель: можно переключить пешком/на машине', mb is not None)
    if mb:
        n0 = OS['n']; mb.click(); pg.wait_for_timeout(1500)
        ok('переключение способа — новый запрос к OSRM, линия на месте',
           OS['n'] > n0 and pg.evaluate(ROUTE_STATE)['drawn'] > 0 and not pops)
    pg.click('#rtx'); pg.wait_for_timeout(400)
    ok('маршрут убирается кнопкой ✕', pg.query_selector('#rtbar') is None and not pg.evaluate("!!__mapgl().getLayer('route-line')"))
    # Провайдер отвечает уже после закрытия маршрута: заставляем пересчёт ждать ответа.
    pg.context.set_geolocation({'latitude': 54.3247, 'longitude': 10.1267})
    pg.evaluate("openCatChurch(501)")
    pg.click('#sheet [data-rtgo]')
    pg.wait_for_selector('#rtbar')
    OS['mode'] = 'hold'
    with pg.expect_request(lambda r: 'routing.openstreetmap.de' in r.url):
        pg.click('#rtmode')
    pg.click('#rtx')
    assert OS['pending'] is not None
    with pg.expect_response(lambda r: 'routing.openstreetmap.de' in r.url):
        deliver_route(OS['pending'])
    OS.update(mode='ok', pending=None)
    pg.wait_for_timeout(800)
    ok('после ✕ поздний ответ OSRM не возвращает панель и линию',
       pg.query_selector('#rtbar') is None and not pg.evaluate("!!__mapgl().getLayer('route-line')"))
    # --- сервис маршрутов не ответил: сообщение в карточке, карточка не закрылась, никуда не уводит
    OS['mode'] = 'fail'
    pg.context.set_geolocation({'latitude': 54.3301, 'longitude': 10.1302})   # другой старт: готовый маршрут из кэша не подойдёт
    pg.evaluate("closeSheet();openCatChurch(501)"); pg.wait_for_selector('#sheet [data-rtgo]', timeout=5000)
    pg.wait_for_timeout(11000)  # после ошибки OSRM приложение 10 с не дёргает сервис (общая защита osmFetch)
    pg.click('#sheet [data-rtgo]'); pg.wait_for_selector('.rt-err', timeout=20000)
    msg = pg.inner_text('.rt-err'); print('   ошибка OSRM:', msg.replace('\n', ' | '))
    ok('OSRM не ответил — понятное сообщение внутри «Собрания»', 'маршрут' in msg.lower() and pg.evaluate("document.getElementById('sheet').classList.contains('on')"))
    ok('OSRM не ответил — есть «Повторить», переходов нет', 'Повторить' in msg and not pops and pg.evaluate("window.__opened.length") == 0)
    OS['mode'] = 'ok'
    print('   errors', errs[:3]); ok('2D: нет ошибок JavaScript', not errs)

    pg.context.close()
    # --- 3D-режим
    pg3, errs3, pops3 = page(geo=True, map3d=True)
    st3 = full_path(pg3, pops3, '3D')
    ok('3D: карта наклонена', st3['pitch'] > 30, st3['pitch'])
    print('   errors', errs3[:3]); ok('3D: нет ошибок JavaScript', not errs3)
    pg3.context.close()

    # --- геопозиция выключена
    pg4, errs4, pops4 = page(geo=False)
    pg4.evaluate("openCatChurch(501)"); pg4.wait_for_selector('#sheet [data-rtgo]', timeout=5000); pg4.wait_for_timeout(600)
    n0 = OS['n']; pg4.click('#sheet [data-rtgo]'); pg4.wait_for_selector('.rt-err', timeout=20000)
    msg = pg4.inner_text('.rt-err'); print('   без геопозиции:', msg.replace('\n', ' | ')[:160])
    ok('без геопозиции — сообщение внутри приложения, карточка открыта', 'геопозиц' in msg.lower() and pg4.evaluate("document.getElementById('sheet').classList.contains('on')"))
    ok('без геопозиции — OSRM не запрашивается, переходов нет', OS['n'] == n0 and not pops4 and pg4.evaluate("window.__opened.length") == 0)
    print('   errors', errs4[:3]); ok('без геопозиции: нет ошибок JavaScript', not errs4)
    # --- другие кнопки «Маршрут» тоже ведут на нашу карту
    src = open(os.path.join(HERE, '..', 'dist', 'sobranie.html'), encoding='utf-8').read()
    ok('в приложении больше нет ссылок «Маршрут» в Google Карты', 'google.com/maps/dir' not in src and 'Маршрут в Google' not in src)
    b.close()
print('ИТОГО', sum(res.values()), '/', len(res)); sys.exit(0 if all(res.values()) else 1)
