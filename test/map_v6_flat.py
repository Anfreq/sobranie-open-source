"""Обновление MapLibre (12.12.2026, разрешение Антона): обычная 2D-карта на 6.20 (исправлена GHSA-jrc7-96c5-q579).
Настоящие MapLibre 4.7.1 и 6.20 из vendor в Chromium с программным WebGL (SwiftShader) — НЕ iPhone и НЕ настоящие плитки.
Проверяется: 6.20 берётся со своего сервера (не unpkg), ?map=v6 включает 2D на 6.20, вид сверху и камера, метки и карточка,
маршрут, «Моё местоположение», тёмная тема, одна карта на экране, ошибок WebGL нет, время загрузки записано;
?map=v4 — назад на 4.7.1; сбой загрузки 6.20 → прежняя 4.7.1 без перезагрузки. Запуск: python3 test/map_v6_flat.py"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from maph import *
from playwright.sync_api import sync_playwright
PORT = 8781
R = []
def ok(k, v, extra=''):
    R.append(bool(v)); print(('✓ ' if v else '✗ ') + k + (('  — ' + str(extra)[:250]) if extra and not v else ''))
ST = "__mapx.state()"
def wait_v6(pg):
    pg.wait_for_function("__mapx.state().engine.startsWith('6.20')&&!__mapx.state().busy&&__mapgl()&&__mapgl().loaded()", timeout=40000); pg.wait_for_timeout(1500)

with sync_playwright() as p:
    b = p.chromium.launch(args=GL_ARGS)
    # 1. включение ?map=v6 — через сохранённый выбор (адрес приложение очищает само)
    ctx, pg, errs, pops = open_app(b, PORT, extra_init="localStorage.setItem('sob_mapFlatV6','true');")
    reqs = []; ctx.on('request', lambda r: reqs.append(r.url))
    msgs = []; pg.on('console', lambda m: msgs.append(m.text) if m.type == 'error' else None)
    wait_v6(pg); s = pg.evaluate(ST)
    ok('2D на 6.20: движок 6.20, режим «Карта», вид сверху', s['engine'].startswith('6.20') and s['mode'] == 'flat' and pg.evaluate("__mapgl().getPitch()") == 0, s)
    ok('6.20 загружена со своего сервера (vendor), не с unpkg', not any('unpkg.com' in u for u in reqs) and pg.evaluate("[...document.querySelectorAll('link[data-mapx]')].every(l=>l.href.includes('/vendor/maplibre-gl-6.20.0/'))"))
    ok('на экране одна карта', pg.evaluate("document.querySelectorAll('#map canvas.maplibregl-canvas').length") == 1)
    ok('здания плоские в 2D', pg.evaluate("__mapgl().getLayoutProperty('building-3d','visibility')") == 'none')
    pg.evaluate("__mapgl().jumpTo({center:[10.1374,54.3226],zoom:15.4})"); pg.wait_for_timeout(1500)
    pg.wait_for_selector('.bpin[data-cat="501"]', timeout=10000)
    ok('метки собраний на месте, без дублей', pg.evaluate("(()=>{const a=[...document.querySelectorAll('.bpin[data-mid]')].map(e=>e.dataset.mid);return a.length>0&&a.length===new Set(a).size})()"))
    pg.click('.bpin[data-cat="501"]'); pg.wait_for_selector('#sheet.on', timeout=5000)
    ok('нажатие на метку открывает карточку церкви', 'Nikolaikirche' in pg.inner_text('#sheet'))
    pg.click('#sheet [data-rtgo]'); pg.wait_for_selector('#rtbar', timeout=20000); pg.wait_for_timeout(1500)
    ok('маршрут внутри приложения рисуется на 6.20', pg.evaluate("__mapgl().queryRenderedFeatures({layers:['route-line']}).length") > 0 and not pops)
    pg.evaluate("()=>{try{rtStop&&rtStop()}catch(e){}const x=document.querySelector('#rtbar [data-rtx],#rtx');if(x)x.click()}"); pg.wait_for_timeout(500)
    pg.click('#loc'); pg.wait_for_timeout(2500)
    c = pg.evaluate("(()=>{const c=__mapgl().getCenter();return [c.lat,c.lng]})()")
    ok('«Моё местоположение» на 6.20 ведёт к точке GPS', abs(c[0] - 54.3233) < 0.01 and abs(c[1] - 10.1230) < 0.01, c)
    # группировка меток при отдалении (как на 4.7.1, stage36)
    pg.evaluate("__mapgl().jumpTo({center:[10.128,54.322],zoom:15})"); pg.wait_for_timeout(1500)
    n_near = pg.evaluate("document.querySelectorAll('.bclu').length")
    pg.evaluate("__mapgl().zoomTo(10.5,{duration:0})"); pg.wait_for_timeout(1200)
    n_far = pg.evaluate("document.querySelectorAll('.bclu').length")
    ok('отдалил на 6.20: метки собрались в группы с числом', n_far > 0 and n_far >= n_near and pg.evaluate("[...document.querySelectorAll('.bclu')].every(e=>/\\d/.test(e.textContent))"), (n_near, n_far))
    # атрибуция на 6.20: источник с вредной подписью не выполняет код, подпись видна
    pg.evaluate("""(()=>{const m=__mapgl();m.addSource('xss-probe',{type:'geojson',data:{type:'FeatureCollection',features:[{type:'Feature',geometry:{type:'Point',coordinates:[10.128,54.322]},properties:{}}]},
      attribution:'© OpenStreetMap <img src=x onerror="window.__pwn=(window.__pwn||0)+1"><svg><animate onbegin="window.__pwn=(window.__pwn||0)+1" attributeName=x dur=1s></svg>'});
      m.addLayer({id:'xss-probe',type:'circle',source:'xss-probe',paint:{'circle-radius':2}})})()"""); pg.wait_for_timeout(2500)
    attr = pg.evaluate("(()=>{const a=document.querySelector('.maplibregl-ctrl-attrib');return a?[a.textContent,[...a.querySelectorAll('*')].some(el=>[...el.attributes].some(x=>/^on/i.test(x.name))),window.__pwn||0]:null})()")
    ok('атрибуция на 6.20: подпись источника видна, вредный код не выполняется', bool(attr) and 'OpenStreetMap' in attr[0] and not attr[1] and attr[2] == 0, attr)
    pg.evaluate("(()=>{const m=__mapgl();m.removeLayer('xss-probe');m.removeSource('xss-probe')})()")
    st = pg.evaluate("__mapx.state().stats")
    ok('время перехода на 6.20 записано (v6_flat)', 'v6_flat' in st, st)
    print('   время загрузки, мс:', {k: v for k, v in st.items() if not k.endswith('_at')})
    pg.evaluate("setTheme('dark')"); pg.wait_for_timeout(3000)
    ok('тёмная тема на 6.20: стиль сменился, карта загружена', pg.evaluate("__mapgl().loaded()||__mapgl().isStyleLoaded()") and pg.evaluate("__mapx.state().engine").startswith('6.20'))
    gl = [m for m in msgs if any(k in m for k in ('WebGL: INVALID', 'GL_INVALID', 'CONTEXT_LOST'))]
    ok('ошибок WebGL и JS нет', not gl and not errs, (gl + errs)[:3])
    ctx.close()
    # 2. ?map=v4 — назад
    ctx, pg, errs, pops = open_app(b, PORT, extra_init="localStorage.setItem('sob_mapFlatV6','true');if(!location.search.includes('map='))history.replaceState(null,'',location.pathname+'?map=v4');")
    pg.wait_for_timeout(2500)
    ok('?map=v4 возвращает 2D на 4.7.1 и запоминает выбор', pg.evaluate(ST)['engine'] == '4.7.1' and not pg.evaluate("__mapx.flatV6()"), pg.evaluate(ST))
    ok('параметр map убран из адреса', 'map=' not in pg.url)
    ctx.close()
    # 3. сбой загрузки 6.20 → прежняя 4.7.1 без перезагрузки
    ctx, pg, errs, pops = open_app(b, PORT, extra_init="localStorage.setItem('sob_mapFlatV6','true');")
    ctx.route(re.compile(r'.*/vendor/maplibre-gl-6\.20\.0/.*'), lambda r: r.fulfill(status=503, body=''))
    pg.reload(); pg.wait_for_function("window.__mapgl&&__mapgl()&&__mapgl().loaded()", timeout=25000); pg.wait_for_timeout(5000)
    s = pg.evaluate(ST)
    ok('сбой загрузки 6.20 → карта остаётся на 4.7.1 и работает', s['engine'] == '4.7.1' and pg.evaluate("__mapgl().loaded()") and not s['busy'], s)
    ctx.close(); b.close()
print(f'ИТОГО {sum(R)} / {len(R)}'); sys.exit(0 if R and all(R) else 1)
