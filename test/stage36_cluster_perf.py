"""Этап 5 ТЗ «Карта нового поколения» (04.12.2026): группировка меток при отдалении, производительность,
лишние запросы и утечки. Настоящие MapLibre 4.7.1 и 6.20.0 (test/vendor). Chromium + SwiftShader — НЕ проверка iPhone/Android.
Замеры до оптимизации (stage-пробник 04.12.2026): 8 небольших сдвигов карты → 6 запросов каталога и 12 пересозданных меток церквей."""
import sys, os, time, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from maph import *
from playwright.sync_api import sync_playwright
PORT = 8778
res = {}
def ok(k, v, extra=''):
    res[k] = bool(v); print(('✓ ' if v else '✗ ') + k + (('  ' + str(extra)) if extra and not v else ''))
CS = "__clu.state()"
def vis_pins(pg):
    return pg.evaluate("[...document.querySelectorAll('.bpin[data-mid]')].filter(e=>!e.classList.contains('clu-in')).length")
def overlaps(pg):   # видимые метки собраний, которые накрывают друг друга (центры ближе 30 px)
    return pg.evaluate("""(()=>{const r=[...document.querySelectorAll('.bpin[data-mid]:not(.clu-in) .bp-s'),...document.querySelectorAll('.bclu')].map(e=>{const b=e.getBoundingClientRect();return [b.x+b.width/2,b.y+b.height/2]});
      let n=0;for(let i=0;i<r.length;i++)for(let j=i+1;j<r.length;j++)if(Math.hypot(r[i][0]-r[j][0],r[i][1]-r[j][1])<30)n++;return n})()""")
with sync_playwright() as p:
    b = p.chromium.launch(args=GL_ARGS)
    ctx, pg, errs, pops = open_app(b, PORT)
    reqs = []; pg.on('request', lambda r: reqs.append(r.url.split('?')[0]))
    pg.evaluate("""window.__mk=0;const O=maplibregl.Marker.prototype.addTo;maplibregl.Marker.prototype.addTo=function(){window.__mk++;return O.apply(this,arguments)};0""")
    # ---------- группировка ----------
    pg.evaluate("__mapgl().jumpTo({center:[10.128,54.322],zoom:15})"); pg.wait_for_timeout(1500)
    s = pg.evaluate(CS); ok('близко: все 14 меток видны по отдельности, групп нет', vis_pins(pg) == 14 and not s['groups'], s)
    pg.evaluate("__mapgl().zoomTo(11.5,{duration:0})"); pg.wait_for_timeout(900); s = pg.evaluate(CS); print('   z11.5:', s)
    ok('отдалил: метки собрались в группы с числом', s['groups'] and sum(s['groups']) + vis_pins(pg) == 14 and sum(s['groups']) == s['hidden'])
    ok('отдалил: видимые метки и группы не накрывают друг друга', overlaps(pg) == 0, overlaps(pg))
    lab = pg.evaluate("[...document.querySelectorAll('.bclu')].map(e=>e.closest('.lpin').getAttribute('aria-label'))")
    ok('группа — кнопка для VoiceOver с числом собраний', lab and all('рядом' in x for x in lab) and pg.evaluate("[...document.querySelectorAll('.bclu')].every(e=>e.closest('.lpin').getAttribute('role')==='button')"), lab[:2])
    ok('группа с идущим сейчас собранием отмечена', pg.evaluate("!!document.querySelector('.bclu.live')"))
    # плавность: скрытые метки уезжают к центру группы (transform + прозрачность), а не исчезают рывком
    tr = pg.evaluate("(()=>{const e=document.querySelector('.bpin.clu-in');const c=getComputedStyle(e);return [c.transitionProperty,c.transitionDuration,c.opacity]})()")
    ok('плавная анимация: метки втягиваются в группу (transform + opacity, ~0,3 с)', 'transform' in tr[0] and '0.34s' in tr[1] and tr[2] == '0', tr)
    pg.evaluate("__mapgl().zoomTo(6,{duration:0})"); pg.wait_for_timeout(900); s = pg.evaluate(CS)
    ok('сильно отдалил: одна группа на весь город', s['groups'] == [14] and vis_pins(pg) == 0, s)
    pg.click('.bclu'); pg.wait_for_timeout(1500); z = pg.evaluate("__mapgl().getZoom()")
    ok('нажатие на группу приближает карту к её меткам', z > 12, z)
    pg.wait_for_timeout(700); s = pg.evaluate(CS); ok('после приближения метки разлетелись', vis_pins(pg) >= 10, (s, vis_pins(pg)))
    # одна церковь — несколько собраний в одной точке: список, а не бесконечное приближение
    import maph
    pg.evaluate("""(()=>{const base=meets.find(m=>m.srv);const extra=[1,2].map(i=>Object.assign({},base,{id:base.id+900000+i,sid:(base.sid||base.id)+900000+i,t:'Та же церковь '+i}));meets.push(...extra);drawPins()})()""")
    pg.evaluate("__mapgl().jumpTo({center:[10.118,54.318],zoom:17.8})"); pg.wait_for_timeout(1200)
    pg.click('.bclu'); pg.wait_for_selector('#sheet.on', timeout=5000)
    ok('собрания в одном месте: по нажатию — список, из него открывается карточка', 'собраний в этом месте' in pg.inner_text('#sheet') and len(pg.query_selector_all('[data-clm]')) >= 3)
    pg.click('[data-clm]'); pg.wait_for_timeout(600); ok('из списка открывается карточка собрания', 'Тест' in pg.inner_text('#sheet') or 'Та же' in pg.inner_text('#sheet'))
    pg.evaluate("closeSheet();meets.splice(meets.findIndex(m=>String(m.t).startsWith('Та же')),2);drawPins()")
    # ---------- лишние запросы и пересоздание меток ----------
    pg.evaluate("__mapgl().jumpTo({center:[10.128,54.322],zoom:14.5})"); pg.wait_for_timeout(2500)
    reqs.clear(); pg.evaluate("__mk=0")
    for i in range(8):
        pg.mouse.move(200, 400); pg.mouse.down(); pg.mouse.move(200 + 30 * (1 if i % 2 else -1), 385, steps=5); pg.mouse.up(); pg.wait_for_timeout(300)
    pg.wait_for_timeout(2000)
    cat = sum(1 for u in reqs if 'catalog_bbox' in u or 'catalog_grid' in u); mk = pg.evaluate("__mk")
    print('   8 сдвигов: запросов каталога', cat, '| создано меток', mk, '(до оптимизации: 6 и 12)')
    ok('8 небольших сдвигов: каталог не перезапрашивается (область загружена с запасом)', cat == 0, cat)
    ok('8 небольших сдвигов: метки не пересоздаются', mk == 0, mk)
    pg.evaluate("__mapgl().jumpTo({center:[10.40,54.40],zoom:14.5})")
    # ждём состояние, а не фиксированную паузу: каталог новой области запрошен и карта перестала двигаться.
    # Иначе под нагрузкой запрос каталога приходит после паузы и попадает в окно «простоя» (CI-прогон 09.12, 22/24)
    _t0 = time.time()
    while not any('catalog_bbox' in u for u in reqs) and time.time() - _t0 < 20: pg.wait_for_timeout(100)
    pg.wait_for_function("!__mapgl().isMoving()", timeout=20000)
    ok('уехал далеко: каталог загружается заново (кэш не мешает)', sum(1 for u in reqs if 'catalog_bbox' in u) == 1)
    reqs.clear(); pg.evaluate("__mk=0"); pg.wait_for_timeout(30000)
    idle = collections.Counter(u.split('/rest/v1/')[-1] for u in reqs); print('   простой 30 с:', dict(idle), '| меток создано', pg.evaluate("__mk"))
    ok('простой 30 с: метки не пересоздаются, нет запросов каталога', pg.evaluate("__mk") == 0 and not any('catalog' in u for u in idle))
    ok('простой 30 с: не больше 4 запросов к базе (обычная синхронизация)', sum(idle.values()) <= 4, dict(idle))
    # ---------- память: переключение режимов не копит карты, метки и слушатели ----------
    h0 = pg.evaluate("performance.memory.usedJSHeapSize")
    for mode in ('city', 'globe', 'flat', 'city', 'flat'):
        pg.evaluate(f"__mapx.set('{mode}')"); pg.wait_for_function(f"__mapx.state().mode==='{mode}'&&!__mapx.state().busy", timeout=40000); pg.wait_for_timeout(2200)
    pg.evaluate("__mapgl().jumpTo({center:[10.128,54.322],zoom:14.5})"); pg.wait_for_timeout(2500)
    st = pg.evaluate("({canv:document.querySelectorAll('canvas.maplibregl-canvas').length,mk:document.querySelectorAll('.maplibregl-marker').length,lp:document.querySelectorAll('.lpin').length,me:document.querySelectorAll('.me2w').length})")
    print('   после 5 переключений:', st)
    ok('после 5 переключений режимов: на экране одна карта', st['canv'] == 1)
    ok('после переключений: меток ровно столько, сколько объектов (14 собраний + 2 церкви ± группы), без накопления', 16 <= st['mk'] <= 16 + 6, st)
    pg.evaluate("window.gc&&gc()"); h1 = pg.evaluate("performance.memory.usedJSHeapSize")
    print('   память JS: до', round(h0 / 1e6, 1), 'МБ, после', round(h1 / 1e6, 1), 'МБ')
    ok('память JS после 5 переключений не выросла больше чем на 25 МБ', h1 - h0 < 25e6, round((h1 - h0) / 1e6, 1))
    print('   errors', errs[:3]); ok('нет ошибок JavaScript', not errs)
    ctx.close()
    # ---------- медленная сеть и слабый процессор: 3D-город загружается, обычная карта работает сразу ----------
    ctx, pg, errs, pops = open_app(b, PORT)
    cdp = ctx.new_cdp_session(pg)
    cdp.send('Network.enable'); cdp.send('Network.emulateNetworkConditions', {'offline': False, 'latency': 400, 'downloadThroughput': 160 * 1024, 'uploadThroughput': 80 * 1024})
    cdp.send('Emulation.setCPUThrottlingRate', {'rate': 4})
    # подменённый сервер отдаёт 6.20 мгновенно, поэтому индикатор проверяем сразу после нажатия, в том же шаге
    t0 = time.time(); ind = pg.evaluate("(()=>{__mapx.set('city');return [__mapx.state().busy,__mapgl().loaded(),!!document.querySelector('#map3d .mx-spin')]})()")
    ok('медленная сеть: пока грузится 3D, видна обычная карта и индикатор на кнопке', ind == [True, True, True], ind)
    pg.wait_for_function("!__mapx.state().busy", timeout=60000); dt = time.time() - t0; pg.wait_for_timeout(3000); s = pg.evaluate("__mapx.state()")
    print('   медленная сеть (~1,3 Мбит/с, CPU ×4): 3D-город за', round(dt, 1), 'с →', s['mode'], s['engine'], s['why'])
    ok('медленная сеть: 3D-город загрузился или честно вернулась обычная карта (не пустой экран)', (s['mode'] == 'city' and s['engine'].startswith('6')) or (s['mode'] == 'flat' and s['why']))
    ok('медленная сеть: карта не пустая', pg.evaluate("__mapgl().loaded()&&document.querySelectorAll('.bpin').length>5"))
    print('   errors', errs[:3]); ok('медленная сеть: нет ошибок JavaScript', not errs)
    ctx.close()
    b.close()
print('ИТОГО', sum(res.values()), '/', len(res)); sys.exit(0 if all(res.values()) else 1)
