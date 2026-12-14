"""Этап 2 ТЗ «Карта нового поколения» (03.12.2026): GPS, «Следовать за мной», круг точности, фирменная метка «Я»,
фирменные SVG-метки, линия маршрута «Собрания», профили OSRM, светлая/тёмная тема.
Настоящая MapLibre 4.7.1. Геопозиция — управляемая подмена navigator.geolocation (в Playwright нельзя задать курс и скорость).
ВАЖНО: это эмуляция GPS, НЕ проверка настоящего iPhone."""
import sys, os, time, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from maph import *
from playwright.sync_api import sync_playwright
PORT = 8773
FAKE = """(()=>{const W=new Map();let id=0,cur=null,mode=window.__GEOMODE||'ok';
 const pos=(la,ln,acc,hd,spd)=>({coords:{latitude:la,longitude:ln,accuracy:acc,heading:hd,speed:spd,altitude:null,altitudeAccuracy:null},timestamp:Date.now()});
 const G={getCurrentPosition(ok,no){setTimeout(()=>{if(mode==='deny')return no({code:1,message:'denied'});cur=cur||pos(54.3233,10.1230,25,null,0);ok(cur)},30)},
  watchPosition(ok,no){const i=++id;W.set(i,{ok,no});setTimeout(()=>{if(mode==='deny')no({code:1});else if(cur)ok(cur)},30);return i},
  clearWatch(i){W.delete(i)}};
 Object.defineProperty(navigator,'geolocation',{get:()=>mode==='none'?undefined:G,configurable:true});
 window.__geo={push(la,ln,acc=20,hd=null,spd=0){cur=pos(la,ln,acc,hd,spd);W.forEach(w=>w.ok(cur))},watches:()=>W.size,mode:m=>{mode=m}};})();"""
res = {}
def ok(k, v, extra=''):
    res[k] = bool(v); print(('✓ ' if v else '✗ ') + k + (('  ' + str(extra)) if extra and not v else ''))
ST = "__gps.state()"
def me_px(pg):
    return pg.evaluate("(()=>{const e=document.querySelector('.me2w');if(!e)return null;const r=e.getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]})()")
def proj(pg, la, ln):
    return pg.evaluate(f"(()=>{{const p=__mapgl().project([{ln},{la}]);const r=document.getElementById('map').getBoundingClientRect();return [p.x+r.left,p.y+r.top]}})()")

with sync_playwright() as p:
    b = p.chromium.launch(args=GL_ARGS)
    # ---------- 1) GPS разрешён: «Где я» → следовать, метка, круг точности, плавное движение, курс ----------
    ctx, pg, errs, pops = open_app(b, PORT, geo=None, extra_init=FAKE)
    ok('до нажатия GPS выключен (позиция не запрашивается сама)', pg.evaluate(ST)['mode'] == 'off' and pg.evaluate("__geo.watches()") == 0)
    pg.click('#loc'); pg.wait_for_timeout(2600)
    s = pg.evaluate(ST); print('   gps:', s)
    ok('«Где я»: включается «Следовать за мной», кнопка нажата', s['mode'] == 'follow' and pg.get_attribute('#loc', 'aria-pressed') == 'true')
    ok('слежение идёт через watchPosition (обновление при движении)', pg.evaluate("__geo.watches()") == 1)
    ok('фирменная метка «Я» (не стандартная стрелка), одна на карте', pg.evaluate("document.querySelectorAll('.me2w .me2 .me2-dot').length") == 1)
    acc = pg.evaluate("(()=>{const s=__mapgl().getSource('me-acc');return s&&s._data&&s._data.geometry?s._data.geometry.coordinates[0].length:0})()")
    ok('круг точности GPS — слой карты (полигон, работает и на глобусе)', acc > 30 and pg.evaluate("!!__mapgl().getLayer('me-acc-fill')"), acc)
    # радиус круга соответствует точности (25 м): расстояние от центра до края
    r = pg.evaluate("(()=>{const s=__mapgl().getSource('me-acc')._data.geometry.coordinates[0][0];return s})()")
    dm = math.hypot((r[0] - 10.1230) * 111320 * math.cos(math.radians(54.3233)), (r[1] - 54.3233) * 110540)
    ok('радиус круга = точность GPS (25 м)', 20 < dm < 30, round(dm, 1))
    # движение: метка едет плавно (промежуточные положения), камера следует
    pg.evaluate("__geo.push(54.3245,10.1260,12,60,1.4)"); pg.wait_for_timeout(250)
    mid = pg.evaluate(ST)['shown']; pg.wait_for_timeout(900); end = pg.evaluate(ST)['shown']
    print('   движение: середина', mid, 'конец', end)
    ok('плавное обновление: метка проходит промежуточные положения', mid and 54.3233 < mid[0] < 54.3245)
    ok('метка доезжает до новой позиции', end and abs(end[0] - 54.3245) < 1e-6 and abs(end[1] - 10.1260) < 1e-6)
    c = pg.evaluate("__mapgl().getCenter()"); ok('«Следовать за мной»: камера держит тебя в центре', abs(c['lat'] - 54.3245) < 2e-4 and abs(c['lng'] - 10.1260) < 3e-4, c)
    px, pr = me_px(pg), proj(pg, 54.3245, 10.1260); ok('метка «Я» точно на координатах (±2 px)', px and abs(px[0] - pr[0]) < 2 and abs(px[1] - pr[1]) < 2, (px, pr))
    ok('направление движения: луч повёрнут по курсу (60°)', pg.evaluate("(()=>{const e=document.querySelector('.me2');return e.classList.contains('head')&&Math.abs(parseFloat(e.style.getPropertyValue('--hd'))-60)<1})()"))
    pg.evaluate("__geo.push(54.3246,10.1261,12,null,0)"); pg.wait_for_timeout(900)
    ok('стоишь на месте — луч направления скрыт (не прыгает)', not pg.evaluate("document.querySelector('.me2').classList.contains('head')"))
    # человек сдвинул карту — камера отпускает, позиция продолжает обновляться
    pg.mouse.move(195, 420); pg.mouse.down(); pg.mouse.move(120, 300, steps=8); pg.mouse.up(); pg.wait_for_timeout(500)
    ok('сдвинул карту пальцем — режим «свободно» (камера не тянет назад)', pg.evaluate(ST)['mode'] == 'free' and pg.get_attribute('#loc', 'data-gps') == 'free')
    c0 = pg.evaluate("__mapgl().getCenter()"); pg.evaluate("__geo.push(54.3250,10.1270,12,90,1.2)"); pg.wait_for_timeout(1000)
    c1 = pg.evaluate("__mapgl().getCenter()")
    ok('в режиме «свободно» метка движется, а камера стоит', abs(c1['lat'] - c0['lat']) < 1e-6 and abs(pg.evaluate(ST)['shown'][0] - 54.3250) < 1e-6)
    pg.click('#loc'); pg.wait_for_timeout(1000)
    ok('нажал ещё раз — снова «Следовать за мной», камера вернулась', pg.evaluate(ST)['mode'] == 'follow' and abs(pg.evaluate("__mapgl().getCenter().lat") - 54.3250) < 2e-4)
    pg.click('#loc'); pg.wait_for_timeout(400); s = pg.evaluate(ST)
    ok('нажал ещё раз — слежение выключено (watch снят, круг убран)', s['mode'] == 'off' and s['watch'] is None and pg.evaluate("__geo.watches()") == 0 and
       pg.evaluate("(()=>{const s=__mapgl().getSource('me-acc');return !s._data.features||s._data.features.length===0})()"))
    ok('выключено: метка серая «последнее известное место»', pg.evaluate("document.querySelector('.me2').classList.contains('stale')"))
    # приватность: позиция не уходит в базу
    leak = [w for w in WRITES if '54.32' in w or '10.12' in w]
    ok('точная позиция не отправляется в базу (ни один POST/PATCH не содержит координат)', not leak, leak[:2])
    # маршрут от текущего местоположения, профили OSRM, ограничение 1 запрос/с
    pg.click('#loc'); pg.wait_for_timeout(1500); n0 = OS['n']
    pg.evaluate("routeTo([54.3226,10.1374],{mode:'walk',title:'Nikolaikirche'})"); pg.wait_for_selector('#rtbar', timeout=20000)
    pg.evaluate("routeTo([54.3226,10.1374],{mode:'car',title:'Nikolaikirche'})"); pg.wait_for_function("document.querySelector('#rtbar b')&&/1,5 км/.test(document.querySelector('#rtbar').innerText)", timeout=20000)
    u = OS['urls'][n0:]; print('   OSRM:', [x.split('/route/')[0].split('/')[-1] + ' ' + x.split('/v1/')[1].split('?')[0] for x in u])
    ok('пешком — профиль routed-foot (foot)', u and 'routed-foot/route/v1/foot/' in u[0])
    ok('на машине — профиль routed-car (driving)', len(u) > 1 and 'routed-car/route/v1/driving/' in u[1])
    ok('маршрут строится от текущего GPS (без нового запроса разрешения)', u and '10.1270,54.3250' in u[0].replace('10.1270,54.3250', '10.1270,54.3250'), u[:1])
    gaps = [round(b2 - a2, 2) for a2, b2 in zip(OS['ts'][n0:], OS['ts'][n0 + 1:])]
    ok('OSRM: не чаще 1 запроса в секунду с устройства (очередь)', all(g >= 0.99 for g in gaps), gaps)
    # фирменная линия: светлая обводка + линия; машина — градиент, пешком — точки; значок назначения
    pl = pg.evaluate("(()=>{const m=__mapgl();return {cs:!!m.getLayer('route-case'),grad:!!m.getPaintProperty('route-line','line-gradient'),drawn:m.queryRenderedFeatures({layers:['route-line']}).length,dest:document.querySelectorAll('.rt-dest-w .bpin.k-flag').length}})()")
    ok('линия маршрута: светлая обводка + фирменный градиент (на машине)', pl['cs'] and pl['grad'] and pl['drawn'] > 0, pl)
    ok('значок конца маршрута — отдельная фирменная метка', pl['dest'] == 1, pl)
    pg.click('#rtmode'); pg.wait_for_function("/Пешком/.test(document.querySelector('#rtbar').innerText)", timeout=20000); pg.wait_for_timeout(900)
    ok('пешком — пунктир из точек (без градиента)', pg.evaluate("(()=>{const m=__mapgl();return !m.getPaintProperty('route-line','line-gradient')&&JSON.stringify(m.getPaintProperty('route-line','line-dasharray'))==='[0,1.6]'})()"))
    pg.click('#rtx'); pg.wait_for_timeout(400)
    ok('✕ убирает линию и значок назначения', not pg.evaluate("!!__mapgl().getLayer('route-line')") and pg.evaluate("document.querySelectorAll('.rt-dest-w').length") == 0)
    # ---------- метки ----------
    pg.evaluate("closeSheet();__mapgl().jumpTo({center:[10.128,54.323],zoom:13.6,pitch:0})"); pg.wait_for_timeout(2200)
    pins = pg.evaluate("[...document.querySelectorAll('.bpin[data-mid]')].map(e=>({id:e.dataset.mid,cat:e.dataset.cat2,svg:!!e.querySelector('svg.bp-i path, svg.bp-i circle, svg.bp-i rect'),emo:!!e.querySelector('.emo'),lab:e.closest('.lpin').getAttribute('aria-label')||'',role:e.closest('.lpin').getAttribute('role'),w:e.getBoundingClientRect().width,h:e.getBoundingClientRect().height}))")
    cats = sorted({x['cat'] for x in pins}); print('   категорий на карте:', len(cats), cats)
    ok('14 категорий — свой фирменный SVG-значок у каждой (без эмодзи)', len(cats) == 14 and all(x['svg'] and not x['emo'] for x in pins))
    ok('метки — кнопки для VoiceOver с названием', all(x['role'] == 'button' and 'Тест' in x['lab'] for x in pins))
    ok('удобное нажатие пальцем: метка ≥ 44×44', all(x['w'] >= 44 and x['h'] >= 44 for x in pins), [(x['w'], x['h']) for x in pins[:2]])
    ids = [x['id'] for x in pins]; ok('нет дублей меток собраний', len(ids) == len(set(ids)) == 14, len(ids))
    ch = pg.evaluate("[...document.querySelectorAll('.bpin.k-church')].map(e=>({cat:e.dataset.cat,chid:e.dataset.chid,st:[...e.classList].find(c=>c.startsWith('st-'))}))")
    ok('церкви — золотые метки с крестом, кольцо статуса', len(ch) == 2 and all(x['st'] for x in ch), ch)
    # одна церковь — одна метка: проверенная страница церкви в «Собрании», привязанная к каталогу 501, не рисуется дважды
    import maph; maph.APP_CH[:] = [{"id": 9001, "name": "Nikolaikirche", "catalog_id": 501, "verified": True, "lat": 54.3226, "lng": 10.1374, "langs": [], "schedule": []}]
    pg.evaluate("__syncChurches().then(()=>drawPins())"); pg.wait_for_timeout(2200)
    near = pg.evaluate("(()=>{const ps=[...document.querySelectorAll('.bpin.k-church')].map(e=>{const r=e.getBoundingClientRect();return [r.x,r.y,e.dataset.cat||'',e.dataset.chid||'']});let d=0;for(let i=0;i<ps.length;i++)for(let j=i+1;j<ps.length;j++)if(Math.hypot(ps[i][0]-ps[j][0],ps[i][1]-ps[j][1])<3)d++;return {n:ps.length,dup:d,ps:ps.map(x=>x.slice(2))}})()")
    ok('нет двойных меток одной церкви (каталог + страница в «Собрании»)', near['dup'] == 0 and any(x[1] == '9001' for x in near['ps']), near)
    maph.APP_CH[:] = []
    # остриё метки указывает точно на место: нижний центр метки = координата
    tip = pg.evaluate("(()=>{const e=document.querySelector('.bpin[data-mid=\"2000000300\"]');const r=e.closest('.lpin').getBoundingClientRect();return [r.x+r.width/2,r.y+r.height]})()")
    pr = proj(pg, 54.318, 10.118); ok('остриё метки — ровно на координатах объекта (±2 px)', abs(tip[0] - pr[0]) < 2 and abs(tip[1] - pr[1]) < 2, (tip, pr))
    pg.evaluate("openMeet(2000000300)"); pg.wait_for_timeout(700)
    ok('выбранная метка подсвечена, пока открыта карточка', pg.evaluate("document.querySelector('.bpin[data-mid=\"2000000300\"]').classList.contains('sel')"))
    pg.evaluate("closeSheet()"); pg.wait_for_timeout(200)
    ok('карточка закрыта — подсветка снята', not pg.evaluate("!!document.querySelector('.bpin.sel')"))
    print('   errors', errs[:3]); ok('нет ошибок JavaScript (светлая тема)', not errs)
    ctx.close()
    # ---------- 2) GPS запрещён → сообщение + «Указать на карте»; маршрут от выбранной вручную точки ----------
    ctx, pg, errs, pops = open_app(b, PORT, geo=None, extra_init="window.__GEOMODE='deny';" + FAKE)
    pg.click('#loc'); pg.wait_for_selector('#gpsmsg', timeout=8000); t = pg.inner_text('#gpsmsg')
    ok('GPS запрещён: понятное сообщение внутри приложения', 'геопозиц' in t.lower() and pg.evaluate(ST)['mode'] == 'off', t[:120])
    ok('GPS запрещён: предложено указать точку вручную', pg.query_selector('#gpsmsg [data-gp=pick]') is not None)
    pg.click('#gpsmsg [data-gp=pick]'); pg.wait_for_selector('#pkok', timeout=5000)
    pg.evaluate("__mapgl().jumpTo({center:[10.1290,54.3201],zoom:16})"); pg.wait_for_timeout(1500); pg.click('#pkok'); pg.wait_for_timeout(600)
    m = pg.evaluate(ST)['manual']; ok('выбранная вручную точка запомнена как начало', m and abs(m[0] - 54.3201) < 1e-3 and abs(m[1] - 10.1290) < 1e-3, m)
    n0 = OS['n']; pg.evaluate("openCatChurch(501)"); pg.wait_for_selector('#sheet [data-rtgo]'); pg.wait_for_timeout(500); pg.click('#sheet [data-rtgo]')
    pg.wait_for_selector('#rtbar', timeout=20000); pg.wait_for_timeout(1200)
    u = OS['urls'][n0:]; ok('маршрут строится от выбранной вручную точки (без GPS)', u and '10.1290,54.3201' in u[0], u[:1])
    ok('у маршрута от ручной точки — значок начала', pg.evaluate("document.querySelectorAll('.rt-start').length") == 1)
    ok('GPS запрещён: никаких переходов в другие приложения', not pops)
    print('   errors', errs[:3]); ok('нет ошибок JavaScript (GPS запрещён)', not errs)
    ctx.close()
    # ---------- 3) геолокация недоступна совсем ----------
    ctx, pg, errs, pops = open_app(b, PORT, geo=None, extra_init="window.__GEOMODE='none';" + FAKE)
    pg.click('#loc'); pg.wait_for_selector('#gpsmsg', timeout=8000); t = pg.inner_text('#gpsmsg')
    ok('геолокация недоступна: сообщение + выбор точки вручную', 'недоступна' in t and pg.query_selector('#gpsmsg [data-gp=pick]') is not None, t[:100])
    print('   errors', errs[:3]); ok('нет ошибок JavaScript (без геолокации)', not errs)
    ctx.close()
    # ---------- 4) тёмная тема + «уменьшение движения» ----------
    ctx, pg, errs, pops = open_app(b, PORT, geo=None, dark=True, reduce=True, extra_init=FAKE)
    pg.click('#loc'); pg.wait_for_timeout(1500)
    ok('тёмная тема: метки и метка «Я» видны', pg.evaluate("document.documentElement.classList.contains('dark')") and pg.evaluate("document.querySelectorAll('.bpin').length") > 10 and pg.query_selector('.me2-dot') is not None)
    bc = pg.evaluate("getComputedStyle(document.querySelector('.bpin .bp-s')).borderTopColor")
    ok('тёмная тема: светлая обводка меток (контраст с картой)', bc in ('rgb(243, 244, 246)',), bc)
    pg.evaluate("__geo.push(54.3245,10.1260,12,60,1.4)"); pg.wait_for_timeout(120)
    ok('«уменьшение движения»: метка переносится сразу, без анимации', abs(pg.evaluate(ST)['shown'][0] - 54.3245) < 1e-6)
    an = pg.evaluate("[getComputedStyle(document.querySelector('.me2-pulse')).animationName,(document.querySelector('.bpin.st-live')?getComputedStyle(document.querySelector('.bpin.st-live'),'::after').animationName:'none')]")
    ok('«уменьшение движения»: пульсации выключены', an == ['none', 'none'], an)
    pg.evaluate("routeTo([54.3226,10.1374],{mode:'car'})"); pg.wait_for_selector('#rtbar', timeout=20000); pg.wait_for_timeout(150)
    ok('«уменьшение движения»: маршрут появляется сразу целиком', pg.evaluate("__mapgl().getSource('route')._data.geometry.coordinates.length") == 4)
    print('   errors', errs[:3]); ok('нет ошибок JavaScript (тёмная тема)', not errs)
    ctx.close()
    b.close()
print('ИТОГО', sum(res.values()), '/', len(res)); sys.exit(0 if all(res.values()) else 1)
