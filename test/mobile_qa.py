"""Sobranie Mobile QA — постоянная мобильная проверка «Собрания» (локальная копия, Supabase и карта подменены).

Запуск:  python3 test/mobile_qa.py [--only=land]  — быстрый прогон (все устройства, обучение полностью на 2 устройствах)
         python3 test/mobile_qa.py --full     — обучение полностью на каждом устройстве и ориентации
Отчёт:   test/qa_out/REPORT.md, скриншоты каждого шага обучения: test/qa_out/<устройство>/<NN>_<шаг>.png

Проверяется не только наличие, но и РАСПОЛОЖЕНИЕ: элемент в видимой области, не перекрыт другим (elementFromPoint),
кнопки не меньше 44×44, окно подсказки не закрывает подсвеченный объект, подсветка совпадает с центром объекта.
Движок — Chromium с эмуляцией телефона (размер, касания, user agent iOS/Android). Настоящий WebKit (Safari) здесь
недоступен — сеть среды не даёт скачать браузер; запуск на WebKit включается флагом --webkit, если он установлен.
"""
import sys, os, re, json, time
HERE = os.path.dirname(os.path.abspath(__file__))
# общие заглушки сервера (REST/auth/карта) берём из stage6.py, чтобы не дублировать
_src = open(os.path.join(HERE, 'stage6.py'), encoding='utf-8').read().split('\nwith sync_playwright')[0]
exec(compile(_src, 'stage6_harness', 'exec'))
ML = ML.replace('(201+', '(innerWidth/2+').replace('(437-', '(innerHeight/2-').replace('this.flyTo=o=>{__C={lat:o.center[1],lng:o.center[0]};', 'this.flyTo=o=>{const f=o.offset||[0,0];__C={lat:o.center[1]+f[1]/4000,lng:o.center[0]-f[0]/2400};')
from playwright.sync_api import sync_playwright

FULL = '--full' in sys.argv
ONLY = next((a.split('=',1)[1] for a in sys.argv if a.startswith('--only=')), '')
ENGINE = 'webkit' if '--webkit' in sys.argv else 'chromium'
OUT = os.path.join(HERE, 'qa_out'); os.makedirs(OUT, exist_ok=True)

UA_IOS_SAFARI = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Mobile/15E148 Safari/604.1'
UA_IOS_CHROME = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/131.0 Mobile/15E148 Safari/604.1'
UA_ANDROID = 'Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36'
# видимая область браузера (без панелей): Chrome на iPhone съедает больше высоты, чем Safari
DEVICES = [
    ('iphone-se-chrome',   375, 553, UA_IOS_CHROME, False),
    ('iphone-15-chrome',   393, 664, UA_IOS_CHROME, True),
    ('iphone-15-safari',   393, 734, UA_IOS_SAFARI, False),
    ('iphone-15pm-pwa',    430, 932, UA_IOS_SAFARI, True),   # установленная PWA: на весь экран
    ('android-small',      360, 640, UA_ANDROID, False),
    ('android-pixel7',     412, 839, UA_ANDROID, True),
]
LANDSCAPE = [('iphone-15-chrome-land', 664, 393, UA_IOS_CHROME), ('android-pixel7-land', 839, 412, UA_ANDROID)]

report = []; fails = []
def ok(dev, name, cond, info=''):
    report.append((dev, name, bool(cond), info))
    if not cond: fails.append(f'{dev}: {name} {info}')
    print(('  ✓ ' if cond else '  ✗ ') + name + (f'  [{info}]' if info and not cond else ''))

VOICE_INIT = """(()=>{window.__plays=[];const P=HTMLMediaElement.prototype;P.play=function(){__plays.push(String(this.src).slice(0,70));return Promise.resolve()};P.pause=function(){};
 const vs=['Milena','Yuri'].map((n,i)=>({name:n,lang:'ru-RU',default:i==0}));window.__said=[];
 Object.defineProperty(window,'speechSynthesis',{value:{getVoices:()=>vs,speak:u=>__said.push([u.voice?u.voice.name:'DEFAULT',(u.text||'').slice(0,20)]),cancel:()=>{},speaking:false,addEventListener:()=>{},pause:()=>{},resume:()=>{}},configurable:true});
 window.SpeechSynthesisUtterance=function(t){this.text=t;this.voice=null};})();"""
PWA_INIT = """(()=>{const mm=window.matchMedia.bind(window);window.matchMedia=q=>/display-mode:\\s*standalone/.test(q)?{matches:true,media:q,addListener(){},removeListener(){},addEventListener(){},removeEventListener(){}}:mm(q);try{Object.defineProperty(navigator,'standalone',{get:()=>true})}catch(e){}})();"""
# расположение: виден ли элемент, не перекрыт ли, размер касания
GEOM = """(q)=>{const e=document.querySelector(q);if(!e)return {ok:false,why:'нет'};const r=e.getBoundingClientRect();const vw=innerWidth,vh=(window.visualViewport?visualViewport.height:innerHeight);
 if(!r.width||!r.height)return {ok:false,why:'нулевой размер'};if(r.left<-1||r.top<-1||r.right>vw+1||r.bottom>vh+1)return {ok:false,why:'за краем '+[r.left,r.top,r.right,r.bottom].map(Math.round)};
 const x=r.left+r.width/2,y=r.top+r.height/2;const t=document.elementFromPoint(x,y);if(!t||!(t===e||e.contains(t)))return {ok:false,why:'перекрыт '+(t&&(t.id||t.className||t.tagName))};
 return {ok:true,w:r.width,h:r.height}}"""

def login(pg):
    pg.fill('#aid', 'owner@example.test'); pg.fill('#apw', 'secret12'); pg.click('#ago'); pg.wait_for_timeout(2500)

def mk(b, w, h, ua, pwa=False, landscape=False):
    ctx = b.new_context(viewport={'width': w, 'height': h}, user_agent=ua, is_mobile=True, has_touch=True, device_scale_factor=2,
                        geolocation={'latitude': 54.3233, 'longitude': 10.1228}, permissions=['geolocation'])
    pg = ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.route('**/maplibre-gl.js', lambda r: r.fulfill(status=200, content_type='application/javascript', body=ML))
    pg.route(re.compile(r'.*(leaflet(\.min)?\.js|\.css)$'), lambda r: r.fulfill(status=200, body=''))
    pg.route('**/rest/v1/**', rest); pg.route('**/auth/v1/**', auth); pg.route('**/storage/v1/**', lambda r: r.fulfill(status=200, body='{}'))
    pg.route(re.compile(r'https://(fonts|tiles|nominatim).*'), lambda r: r.fulfill(status=200, body='[]'))
    pg.add_init_script("localStorage.setItem('sob_lang','\"ru\"');localStorage.setItem('sob_tour2_owner@example.test','true');localStorage.setItem('sob_privOk',JSON.stringify('owner@example.test'));" + VOICE_INIT + (PWA_INIT if pwa else ''))
    pg.goto('http://127.0.0.1:8765/sobranie.html'); pg.wait_for_timeout(1800)
    return ctx, pg, errs

def drag(pg, q, x0, y0, x1, y1):
    pg.evaluate("""([q,x0,y0,x1,y1])=>{const e=document.querySelector(q);const ev=(t,x,y)=>e.dispatchEvent(new PointerEvent(t,{bubbles:true,clientX:x,clientY:y,pointerId:1,pointerType:'touch',isPrimary:true}));
      ev('pointerdown',x0,y0);for(let i=1;i<=8;i++)ev('pointermove',x0+(x1-x0)*i/8,y0+(y1-y0)*i/8);ev('pointerup',x1,y1)}""", [q, x0, y0, x1, y1])

def tutorial(dev, pg, shots, h):
    pg.evaluate("window.IXV=Object.fromEntries(T3.map(s=>[s.id,(s=>{let h=5381;for(const ch of String(s))h=((h<<5)+h+ch.codePointAt(0))>>>0;return h.toString(36)})(s.t)]))")
    pg.evaluate("t3Start()"); pg.wait_for_timeout(800)
    vis = lambda q: pg.evaluate("q=>{const e=document.querySelector(q);if(!e)return false;const s=getComputedStyle(e);return s.display!=='none'&&s.visibility!=='hidden'&&+s.opacity>0}", q)
    ok(dev, 'обучение: обычный Ихти, полоска и «Стих дня» скрыты', not vis('#ihelp') and not vis('#ixstrip') and not vis('#verse'))
    pg.tap('#t3n'); pg.wait_for_timeout(150)
    ok(dev, 'звук разблокирован в нажатии «Начать»', pg.evaluate("__plays.some(x=>x.startsWith('data:audio'))"))
    total = pg.evaluate("__T3().n"); seen = []; probs = []; dyn_done = False
    for k in range(60):
        st = None
        for w in range(30):
            st = pg.evaluate("__T3()")
            if st and not st['busy']: break
            pg.wait_for_timeout(150)
        if not st or st['id'] in seen: break
        seen.append(st['id']); pg.wait_for_timeout(800)
        g = pg.evaluate("""(()=>{const s=__T3();const st=T3.find(x=>x.id===s.id);const bub=document.querySelector('#t3 .t3-bub').getBoundingClientRect();const vh=visualViewport?visualViewport.height:innerHeight;
          const res={bub_in:bub.top>=-1&&bub.bottom<=vh+1&&bub.left>=-1&&bub.right<=innerWidth+1,text:!!document.querySelector('#t3 .t3-t').textContent.trim()};
          const btn=document.getElementById('t3n').getBoundingClientRect();const t=document.elementFromPoint(btn.left+btn.width/2,btn.top+btn.height/2);res.next_ok=!!t&&(t.id==='t3n'||t.closest('#t3n'));res.next_size=Math.min(btn.width,btn.height);
          if(s.el){const el=st.pin?document.querySelector('.pin[data-mid="'+st.pin+'"]'):[...document.querySelectorAll(st.sel)].find(e=>e.getBoundingClientRect().width>0);
            if(el){const a=el.getBoundingClientRect(),h=document.querySelector('#t3 .t3-hole').getBoundingClientRect();res.off=Math.round(Math.hypot((a.left+a.width/2)-(h.left+h.width/2),(a.top+a.height/2)-(h.top+h.height/2)));const o=document.getElementById('t3').getBoundingClientRect();res.diag=`el ${a.left|0},${a.top|0},${a.width|0}x${a.height|0} hole ${h.left|0},${h.top|0},${h.width|0}x${h.height|0} t3 ${o.left|0},${o.top|0},${o.width|0}x${o.height|0} sy ${scrollY|0} vv ${visualViewport?(visualViewport.offsetTop|0)+'/'+(visualViewport.height|0):'-'} ih ${innerHeight} кадр ${s.lf}мс назад таймер ${s.wdn} ошибок ${s.nerr} ${s.lerr}`;
              const big=a.width*a.height>innerWidth*vh*.5;res.cover=!big&&!(bub.right<=a.left||bub.left>=a.right||bub.bottom<=a.top||bub.top>=a.bottom);res.target_in=a.bottom>0&&a.top<vh}}
          return res})()""")
        bad = [n for n, c in [('окно за краем', not g['bub_in']), ('нет текста', not g['text']), ('«Далее» перекрыта', not g['next_ok']),
                              ('«Далее» меньше 44', g['next_size'] < 43.5), ('подсветка мимо' + (f" ({g.get('off')} px; {g.get('diag')})" if g.get('off', 0) > 3 else ''), g.get('off', 0) > 3),
                              ('окно закрывает объект', g.get('cover')), ('объект вне экрана', g.get('target_in') is False)] if c]
        if bad: probs.append(f"{st['id']}: {', '.join(bad)}")
        if shots: pg.screenshot(path=os.path.join(OUT, dev, f"{len(seen):02d}_{st['id']}.png"))
        # динамическая панель браузера: высота меняется на ходу — подсветка должна догнать объект
        if not dyn_done and st['id'] == 'live':
            dyn_done = True; vp = pg.viewport_size; pg.set_viewport_size({'width': vp['width'], 'height': vp['height'] - 70}); pg.wait_for_timeout(700)
            off = pg.evaluate("""(()=>{const el=document.querySelector('.pin[data-mid="900000001"]');const h=document.querySelector('#t3 .t3-hole');if(!el)return 99;const a=el.getBoundingClientRect(),b=h.getBoundingClientRect();return Math.round(Math.hypot((a.left+a.width/2)-(b.left+b.width/2),(a.top+a.height/2)-(b.top+b.height/2)))})()""")
            ok(dev, 'панель браузера меняет высоту — подсветка остаётся на объекте', off <= 3, f'{off}px')
            pg.set_viewport_size(vp); pg.wait_for_timeout(500)
        if st['id'] == 'end': break
        pg.tap('#t3n')
    ok(dev, f'обучение: все {total} шагов пройдены', len(seen) == total - 1, f'{len(seen)+1}/{total}')
    ok(dev, 'обучение: расположение на каждом шаге (окно, кнопки ≥44, подсветка, не закрывает объект)', not probs, '; '.join(probs[:6]))
    plays = pg.evaluate("__plays"); miss = [i for i in seen if not any(f'voice/ixti/{i}.mp3' in x for x in plays)]
    ok(dev, 'озвучка: каждый шаг — своя мужская запись', not miss, ','.join(miss[:6]))
    ok(dev, 'озвучка: женский голос не звучал', not [x for x in pg.evaluate("__said") if x[1].strip() and x[0] != 'Yuri'])
    pg.evaluate("t3End(true)"); pg.wait_for_timeout(800)
    ok(dev, 'после обучения: учебные метки убраны, интерфейс восстановлен', pg.evaluate("!document.querySelector('#t3')&&!document.querySelector('.pin[data-mid=\"900000001\"]')&&!document.body.classList.contains('t3on')"))

def screen_checks(dev, pg, landscape=False):
    gm = lambda q: pg.evaluate(GEOM, q)
    pg.evaluate("show('map')"); pg.wait_for_timeout(700)
    for q, name in [('#loc', 'кнопка «Где я»'), ('#add', 'кнопка «+»'), ('#map3d', '2D/3D'), ('.tab[data-go=feed]', 'вкладка «Сейчас»'), ('.tab[data-go=profile]', 'вкладка «Профиль»'), ('#ixstrip', 'полоска вызова Ихти')]:
        g = gm(q); ok(dev, f'карта: {name} видна и не перекрыта', g.get('ok'), g.get('why', ''))
        if g.get('ok') and q != '#ixstrip': ok(dev, f'карта: {name} — область касания ≥44', min(g['w'], g['h']) >= 43.5, f"{round(g['w'])}×{round(g['h'])}")
    ov = pg.evaluate("""(()=>{const Q=['#loc','#map3d','#add','.top','#chips','.tabs','#ixstrip','#theme'];const R=Q.map(q=>[q,document.querySelector(q)]).filter(([q,e])=>e&&e.offsetParent!==null).map(([q,e])=>[q,e.getBoundingClientRect()]);const out=[];
      for(let i=0;i<R.length;i++)for(let j=i+1;j<R.length;j++){const a=R[i][1],b=R[j][1];if(R[i][0]==='.top'&&(R[j][0]==='#chips'||R[j][0]==='#theme'))continue;const w=Math.min(a.right,b.right)-Math.max(a.left,b.left),h=Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top);if(w>2&&h>2)out.push(R[i][0]+'×'+R[j][0])}return out})()""")
    ok(dev, 'карта: кнопки интерфейса не накладываются друг на друга', not ov, ', '.join(ov))
    # жесты: вызвать, нажать, перетащить, спрятать
    r = pg.evaluate("(()=>{const r=document.getElementById('ixstrip').getBoundingClientRect();return [r.left+r.width/2,r.top+r.height/2]})()")
    drag(pg, '#ixstrip', r[0], r[1], r[0] - 140, r[1]); pg.wait_for_timeout(800)
    ok(dev, 'свайп от края вызывает Ихти', pg.evaluate("IXD.state") == 'on')
    g = gm('#ihelp'); ok(dev, 'вызванный Ихти виден и не закрывает кнопки', g.get('ok'), g.get('why', ''))
    c = pg.evaluate("(()=>{const r=document.getElementById('ihelp').getBoundingClientRect();return [r.left+r.width/2,r.top+r.height/2]})()")
    drag(pg, '#ihelp', c[0], c[1], c[0], c[1]); pg.wait_for_timeout(700)
    ok(dev, 'нажатие на Ихти — меню помощника', 'Ихти' in pg.inner_text('#sheet'))
    pg.evaluate("closeSheet()"); pg.wait_for_timeout(400)
    W = pg.viewport_size['width']; drag(pg, '#ihelp', c[0], c[1], W - 2, c[1]); pg.wait_for_timeout(800)
    ok(dev, 'обратный свайп прячет Ихти', pg.evaluate("IXD.state") == 'away')
    # геолокация
    pg.tap('#loc'); pg.wait_for_timeout(1500); ok(dev, 'геолокация: точка «Я здесь» на карте', pg.evaluate("!!document.querySelector('.me2 .me2-dot')"))
    # клавиатура: поле поиска остаётся видимым, когда клавиатура занимает ~40% экрана
    vp = pg.viewport_size; pg.focus('.top input, #q, input[type=search]') if pg.query_selector('.top input, #q, input[type=search]') else None
    pg.set_viewport_size({'width': vp['width'], 'height': int(vp['height'] * 0.6)}); pg.wait_for_timeout(500)
    q = '.top input' if pg.query_selector('.top input') else 'input'
    g = gm(q); ok(dev, 'клавиатура: поле ввода видно', g.get('ok'), g.get('why', ''))
    pg.set_viewport_size(vp); pg.wait_for_timeout(400)
    # лента и календарь: вкладки не перекрывают содержимое последнего блока
    pg.evaluate("show('cal')"); pg.wait_for_timeout(1200)
    ok(dev, 'календарь: открыт на сегодня, кнопки периода доступны', pg.evaluate("__cal.today()") and gm('[data-cv="month"]').get('ok'))
    pg.screenshot(path=os.path.join(OUT, dev, 'cal.png'))
    pg.evaluate("show('map')"); pg.wait_for_timeout(500)

def run_device(b, dev, w, h, ua, pwa, shots, landscape=False):
    print(f'\n== {dev} ({w}×{h}{", PWA" if pwa else ""})'); os.makedirs(os.path.join(OUT, dev), exist_ok=True)
    AUTH['mode'] = 'good'; ctx, pg, errs = mk(b, w, h, ua, pwa, landscape)
    if landscape: pg.evaluate("document.getElementById('ago').scrollIntoView({block:'center'})"); pg.wait_for_timeout(300)
    g = pg.evaluate(GEOM, '#ago'); ok(dev, 'вход: кнопка «Войти» видна без прокрутки' if not landscape else 'вход: кнопка «Войти» доступна', g.get('ok'), g.get('why', ''))
    ok(dev, 'вход: золотая рыбка ΙΧΘΥΣ (голова слева)', pg.evaluate("!!document.querySelector('.ichthys.gfish .gtext')"))
    pg.wait_for_timeout(2600); pg.screenshot(path=os.path.join(OUT, dev, 'login.png'))
    login(pg); pg.screenshot(path=os.path.join(OUT, dev, 'map.png'))
    if pwa: ok(dev, 'PWA-режим распознан', pg.evaluate("matchMedia('(display-mode: standalone)').matches"))
    screen_checks(dev, pg, landscape)
    if shots or FULL: tutorial(dev, pg, True, h)
    ok(dev, 'нет ошибок JavaScript', not errs, '; '.join(errs[:2]))
    ctx.close()

with sync_playwright() as p:
    b = getattr(p, ENGINE).launch()
    for dev, w, h, ua, shots in DEVICES:
        if ONLY in dev: run_device(b, dev, w, h, ua, dev.endswith('pwa'), shots)
    for dev, w, h, ua in LANDSCAPE:
        if ONLY in dev: run_device(b, dev, w, h, ua, False, FULL, landscape=True)
    b.close()

n_ok = sum(1 for r in report if r[2])
with open(os.path.join(OUT, 'REPORT.md'), 'w', encoding='utf-8') as f:
    f.write(f'# Sobranie Mobile QA — {time.strftime("%Y-%m-%d %H:%M")}\n\nДвижок: {ENGINE} (эмуляция телефонов). Пройдено {n_ok} из {len(report)}.\n\n')
    for d in dict.fromkeys(r[0] for r in report):
        f.write(f'## {d}\n'); [f.write(f"- {'✓' if c else '✗'} {n}{' — '+i if i and not c else ''}\n") for dd, n, c, i in report if dd == d]; f.write('\n')
    f.write('## Не проверяется здесь — нужно на настоящих устройствах\n- Звук на iPhone/Android (реальный динамик, беззвучный режим)\n- Настоящий Safari/WebKit и Chrome на iOS\n- Системные жесты краёв экрана iOS/Android\n- Точная геолокация и реальная карта MapLibre\n')
print(f'\nИТОГО {n_ok} / {len(report)}')
if fails: print('ПРОБЛЕМЫ:\n' + '\n'.join(fails[:40]))
