"""Этапы 3–4 ТЗ «Карта нового поколения» (04.12.2026): три режима карты — «Карта» (4.7.1), «3D-город» и «Глобус» (6.20).
Настоящие MapLibre 4.7.1 и 6.20.0 (test/vendor, BSD-3). Заменяет stage25_map_compare («Сравнение карт» убрано по ТЗ).
Проверяется: ленивая загрузка 6.20, одна карта на экране, камера/метки/карточка сохраняются при переключении,
объёмные здания с высотой из данных, глобус (проекция globe, вращение, приближение), маршрут и GPS в 3D и на глобусе,
возврат к обычной карте при сбое 6.20, повторный запуск в сохранённом режиме, тёмная тема, отсутствие ошибок WebGL.
Это Chromium с программным WebGL (SwiftShader) — НЕ проверка настоящего iPhone."""
import sys, os, time, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from maph import *
from playwright.sync_api import sync_playwright
PORT = 8776
res = {}
def ok(k, v, extra=''):
    res[k] = bool(v); print(('✓ ' if v else '✗ ') + k + (('  ' + str(extra)) if extra and not v else ''))
ST = "__mapx.state()"
CAM = "(()=>{const m=__mapgl();const c=m.getCenter();return {lat:c.lat,lng:c.lng,z:m.getZoom(),p:m.getPitch()}})()"
ONE = "document.querySelectorAll('#map canvas.maplibregl-canvas').length"
def glerr(pg):
    return [m for m in pg.__msgs if any(k in m for k in ('WebGL: INVALID', 'GL_INVALID', 'CONTEXT_LOST', 'Error: '))]
def mk(b, **kw):
    ctx, pg, errs, pops = open_app(b, PORT, **kw)
    pg.__msgs = []; pg.on('console', lambda m: pg.__msgs.append(m.text) if m.type == 'error' else None)
    v6req = []; ctx.on('request', lambda r: v6req.append(r.url) if 'maplibre-gl-6.20.0' in r.url else None)
    return ctx, pg, errs, pops, v6req
def choose(pg, mode):
    pg.click('#map3d'); pg.wait_for_selector('#mxmenu', timeout=5000); pg.click(f'#mxmenu [data-mx={mode}]')
    pg.wait_for_function(f"__mapx.state().mode==='{mode}'&&!__mapx.state().busy", timeout=40000); pg.wait_for_timeout(2600)

with sync_playwright() as p:
    b = p.chromium.launch(args=GL_ARGS)
    ctx, pg, errs, pops, v6req = mk(b)
    s = pg.evaluate(ST); print('   старт:', {k: s[k] for k in ('engine', 'mode', 'projection')})
    ok('старт: обычная карта на MapLibre 4.7.1, вид сверху', s['engine'] == '4.7.1' and s['mode'] == 'flat' and pg.evaluate(CAM)['p'] == 0)
    ok('старт: тяжёлая 6.20 не загружается без выбора (первый экран не тяжелее)', not v6req, v6req[:1])
    ok('старт: здания плоские (3D-слой скрыт)', pg.evaluate("__mapgl().getLayoutProperty('building-3d','visibility')") == 'none')
    pg.click('#map3d'); pg.wait_for_selector('#mxmenu')
    it = pg.evaluate("[...document.querySelectorAll('#mxmenu [role=menuitemradio]')].map(e=>[e.dataset.mx,e.getAttribute('aria-checked'),e.innerText.split('\\n')[0]])")
    ok('меню вида: «Карта», «3D-город», «Глобус» (VoiceOver: пункты меню с отметкой)', [x[0] for x in it] == ['flat', 'city', 'globe'] and it[0][1] == 'true', it)
    pg.keyboard.press('Escape'); pg.wait_for_timeout(200); ok('Esc закрывает меню', pg.query_selector('#mxmenu') is None)
    # выбранная церковь и камера до переключения
    pg.evaluate("__mapgl().jumpTo({center:[10.1374,54.3226],zoom:15.4})"); pg.wait_for_timeout(1500)
    pg.wait_for_selector('.bpin[data-cat="501"]', timeout=10000); pg.click('.bpin[data-cat="501"]'); pg.wait_for_selector('#sheet.on'); pg.wait_for_timeout(500)
    c0 = pg.evaluate(CAM); n0 = pg.evaluate("document.querySelectorAll('.bpin[data-mid]').length")
    pg.evaluate("closeSheet()")
    # ---------- 3D-город ----------
    choose(pg, 'city'); s = pg.evaluate(ST); c1 = pg.evaluate(CAM)
    print('   3D-город:', {k: s[k] for k in ('engine', 'mode', 'projection')}, c1)
    ok('3D-город: MapLibre 6.20 загружена по выбору', s['engine'].startswith('6.20') and v6req)
    ok('3D-город: на экране одна карта (старая удалена, WebGL освобождён)', pg.evaluate(ONE) == 1, pg.evaluate(ONE))
    ok('3D-город: наклон ≥ 55° и приближение к улицам', c1['p'] >= 55 and c1['z'] >= 15.5, c1)
    ok('3D-город: место на карте сохранено', abs(c1['lat'] - c0['lat']) < 2e-3 and abs(c1['lng'] - c0['lng']) < 2e-3, (c0, c1))
    bl = pg.evaluate("(()=>{const m=__mapgl();return {vis:m.getLayoutProperty('building-3d','visibility'),h:JSON.stringify(m.getPaintProperty('building-3d','fill-extrusion-height')),drawn:m.queryRenderedFeatures({layers:['building-3d']}).length,sky:!!(m.getSky&&m.getSky())}})()")
    ok('3D-город: объёмные здания с высотой из данных (render_height) нарисованы', bl['vis'] in (None, 'visible') and 'render_height' in bl['h'] and bl['drawn'] > 20, bl)
    ok('3D-город: небо и дымка у горизонта', bl['sky'])
    n1 = pg.evaluate("document.querySelectorAll('.bpin[data-mid]').length")
    ok('3D-город: метки собраний на месте, без дублей', n1 == n0 and n1 == len(set(pg.evaluate("[...document.querySelectorAll('.bpin[data-mid]')].map(e=>e.dataset.mid)"))), (n0, n1))
    pg.click('.bpin[data-cat="501"]'); pg.wait_for_selector('#sheet.on', timeout=5000)
    ok('3D-город: нажатие на метку открывает карточку церкви', 'Nikolaikirche' in pg.inner_text('#sheet'))
    pg.click('#sheet [data-rtgo]'); pg.wait_for_selector('#rtbar', timeout=20000); pg.wait_for_timeout(1500)
    ok('3D-город: маршрут внутри приложения рисуется', pg.evaluate("__mapgl().queryRenderedFeatures({layers:['route-line']}).length") > 0 and not pops)
    pg.click('#loc'); pg.wait_for_timeout(2500)
    ok('3D-город: GPS — метка «Я» и круг точности', pg.query_selector('.me2w .me2-dot') is not None and pg.evaluate("!!__mapgl().getLayer('me-acc-fill')"))
    pg.click('#loc'); pg.click('#rtx'); pg.wait_for_timeout(400)
    # вращение и наклон жестами (правой кнопкой мыши = двумя пальцами)
    b0 = pg.evaluate("__mapgl().getBearing()"); pg.mouse.move(200, 400); pg.mouse.down(button='right'); pg.mouse.move(280, 380, steps=10); pg.mouse.up(button='right'); pg.wait_for_timeout(500)
    ok('3D-город: камеру можно вращать', abs(pg.evaluate("__mapgl().getBearing()") - b0) > 3)
    # ---------- глобус ----------
    choose(pg, 'globe'); s = pg.evaluate(ST); g = pg.evaluate(CAM); print('   глобус:', s['projection'], g)
    ok('глобус: сферическая проекция MapLibre (globe)', s['projection'] == 'globe' and s['mode'] == 'globe')
    ok('глобус: одна карта, движок не перезапускался', pg.evaluate(ONE) == 1)
    shot = pg.screenshot(path='/tmp/globe_test.png')
    from PIL import Image; import io
    im = Image.open(io.BytesIO(shot)).convert('RGB'); W, H = im.size
    corner = im.getpixel((8, H // 2)); center = im.getpixel((W // 2, H // 2 - 60))
    print('   пиксели: край', corner, 'центр', center)
    ok('глобус: Земля видна целиком — вокруг космос, в центре планета', sum(corner) < 160 and sum(center) > 400, (corner, center))
    pg.mouse.move(200, 380); pg.mouse.down(); pg.mouse.move(320, 380, steps=10); pg.mouse.up(); pg.wait_for_timeout(700)
    g2 = pg.evaluate(CAM); ok('глобус: вращается пальцем', abs(g2['lng'] - g['lng']) > 5, (g['lng'], g2['lng']))
    pg.evaluate("__mapgl().easeTo({center:[10.1374,54.3226],zoom:15.4,duration:0})"); pg.wait_for_timeout(2500)
    ok('глобус: приближение к городу — подробная карта, метки церквей и собраний', pg.evaluate("document.querySelectorAll('.bpin[data-mid]').length") == n0 and pg.query_selector('.bpin[data-cat="501"]') is not None)
    pg.click('.bpin[data-cat="501"]'); pg.wait_for_selector('#sheet.on', timeout=5000)
    ok('глобус: карточка церкви открывается', 'Nikolaikirche' in pg.inner_text('#sheet'))
    pg.click('#sheet [data-rtgo]'); pg.wait_for_selector('#rtbar', timeout=20000); pg.wait_for_timeout(1500)
    ok('глобус: маршрут рисуется при приближении', pg.evaluate("__mapgl().queryRenderedFeatures({layers:['route-line']}).length") > 0)
    pg.click('#rtx'); pg.wait_for_timeout(300)
    # ---------- назад к обычной ----------
    choose(pg, 'flat'); s = pg.evaluate(ST); print('   flat:', s['projection'], pg.evaluate(CAM), pg.evaluate("__mapgl().getLayoutProperty('building-3d','visibility')"))
    ok('«Карта»: снова вид сверху, плоская проекция, здания плоские', s['projection'] == 'mercator' and pg.evaluate(CAM)['p'] == 0 and pg.evaluate("__mapgl().getLayoutProperty('building-3d','visibility')") == 'none')
    ok('«Карта»: без перезапуска движка, одна карта', pg.evaluate(ONE) == 1)
    print('   errors', errs[:3]); ok('нет ошибок JavaScript', not errs)
    ge = glerr(pg); ok('нет критических ошибок WebGL', not ge, ge[:3])
    ctx.close()
    # ---------- запуск в сохранённом режиме ----------
    ctx, pg, errs, pops, v6req = mk(b, mode='globe')
    pg.wait_for_function("__mapx.state().mode==='globe'&&__mapx.state().engine.startsWith('6')&&!__mapx.state().busy", timeout=40000); pg.wait_for_timeout(2500)
    ok('повторный запуск: открывается в сохранённом режиме «Глобус»', pg.evaluate(ST)['projection'] == 'globe' and pg.evaluate(ONE) == 1)
    ok('повторный запуск: карта не пустая (загружена, высота экрана)', pg.evaluate("__mapgl().loaded()&&document.getElementById('map').getBoundingClientRect().height>500"))
    print('   errors', errs[:3]); ok('повторный запуск: нет ошибок JavaScript', not errs)
    ctx.close()
    # ---------- 6.20 не загрузилась → обычная карта, без пустого экрана и перезагрузки ----------
    ctx, pg, errs, pops, v6req = mk(b)
    ctx.route(re.compile(r'.*/vendor/maplibre-gl-6\.20\.0/.*'), lambda r: r.fulfill(status=503, body=''))
    pg.evaluate("window.__noReload=1;window.addEventListener('beforeunload',()=>{window.__noReload=0})")
    pg.click('#map3d'); pg.wait_for_selector('#mxmenu'); pg.click('#mxmenu [data-mx=city]')
    pg.wait_for_function("!__mapx.state().busy&&__mapx.state().mode==='flat'", timeout=40000); pg.wait_for_timeout(800)
    s = pg.evaluate(ST); print('   сбой 6.20:', s['why'], s['engine'])
    ok('сбой 6.20: остаётся обычная карта 4.7.1 и понятная причина', s['engine'] == '4.7.1' and s['why'] and pg.evaluate("__mapgl().loaded()"))
    ok('сбой 6.20: без перезагрузки страницы и без пустого экрана', pg.evaluate("window.__noReload") == 1 and pg.evaluate(ONE) == 1 and pg.evaluate("document.querySelectorAll('.bpin').length") > 5)
    ctx.close()
    # ---------- тёмная тема в 3D-городе и на глобусе ----------
    ctx, pg, errs, pops, v6req = mk(b, dark=True)
    choose(pg, 'city'); ok('тёмная тема: 3D-город загружен', pg.evaluate(ST)['engine'].startswith('6.20') and pg.evaluate("document.documentElement.classList.contains('dark')"))
    choose(pg, 'globe'); ok('тёмная тема: глобус', pg.evaluate(ST)['projection'] == 'globe')
    print('   errors', errs[:3]); ok('тёмная тема: нет ошибок JavaScript', not errs)
    ge = glerr(pg); ok('тёмная тема: нет критических ошибок WebGL', not ge, ge[:3])
    ctx.close()
    b.close()
print('ИТОГО', sum(res.values()), '/', len(res)); sys.exit(0 if all(res.values()) else 1)
