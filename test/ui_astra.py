"""Интерфейс Astra (этапы 1–2): переключатель, откат, нижняя панель, шторка пальцем, размытие, тёмная тема,
и снимки «было / стало» для Quality Center. Сервер и карта подменены (оснастка stage6), как в mobile_qa.

Проверяется:
  • по умолчанию — прежний интерфейс, ни одно правило Astra не действует (откат = выключение);
  • ?ui=astra включает новый, выбор сохраняется, ?ui=classic и переключатель в меню возвращают прежний;
  • все разделы (Карта, Сейчас, Чаты, Профиль) и окно собрания открываются, ошибок JS нет;
  • шторка: полоска вверх → высокая, вниз немного → обычная, вниз далеко → закрыта; пальцем из содержимого — закрыта;
  • под окном — размытие фона; тёмная тема — тёмные цвета Astra; функции (кнопки, заявка) на месте.
Снимки: test/.quality/ui_compare/<режим>-<экран>.jpg + index.json. Запуск: python3 test/ui_astra.py
"""
import json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
_src = open(os.path.join(HERE, 'stage6.py'), encoding='utf-8').read().split('\nwith sync_playwright')[0]
exec(compile(_src, 'stage6_harness', 'exec'))
from playwright.sync_api import sync_playwright
AUTH['mode'] = 'ok'   # оснастка stage6 по умолчанию отвечает «неверный пароль»

OUT = os.path.join(HERE, '.quality', 'ui_compare'); os.makedirs(OUT, exist_ok=True)
UA = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Mobile/15E148 Safari/604.1'
R = []
def t(name, cond, note=''):
    R.append(bool(cond)); print(('✓ ' if cond else '✗ ') + name + (f'  — {str(note)[:300]}' if note and not cond else ''))

def page(b, q=''):
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, user_agent=UA, is_mobile=True, has_touch=True, device_scale_factor=2,
                        geolocation={'latitude': 54.3233, 'longitude': 10.1228}, permissions=['geolocation'])
    pg = ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)[:200]))
    pg.route('**/maplibre-gl.js', lambda r: r.fulfill(status=200, content_type='application/javascript', body=ML))
    pg.route(re.compile(r'.*(leaflet(\.min)?\.js|\.css)$'), lambda r: r.fulfill(status=200, body=''))
    pg.route('**/rest/v1/**', rest); pg.route('**/auth/v1/**', auth); pg.route('**/storage/v1/**', lambda r: r.fulfill(status=200, body='{}'))
    pg.route(re.compile(r'https://(fonts|tiles|nominatim|photon).*'), lambda r: r.fulfill(status=200, body='[]'))
    pg.add_init_script("localStorage.setItem('sob_lang','\"ru\"');localStorage.setItem('sob_tour2_owner@example.test','true');localStorage.setItem('sob_privOk',JSON.stringify('owner@example.test'));localStorage.setItem('sob_t3done','true');")
    pg.goto('http://127.0.0.1:8765/sobranie.html' + q); pg.wait_for_timeout(1800)
    return ctx, pg, errs

def login(pg):
    if pg.locator('#aid').count() and pg.locator('#aid').is_visible():
        pg.fill('#aid', 'owner@example.test'); pg.fill('#apw', 'secret12'); pg.click('#ago'); pg.wait_for_timeout(2500)
    pg.evaluate("()=>{try{t3Stop&&t3Stop()}catch(e){}const t=document.getElementById('t3');if(t)t.remove()}")

def css(pg, sel, prop):
    return pg.evaluate("([s,p])=>{const e=document.querySelector(s);return e?getComputedStyle(e)[p]:null}", [sel, prop])

def go(pg, name):
    pg.evaluate("n=>{const b=document.querySelector('.tabbar [data-go=\"'+n+'\"]');if(b)b.click()}", name); pg.wait_for_timeout(700)

SCREENS = ['map', 'feed', 'chats', 'profile']
shots = {}
def shoot(pg, mode, name):
    p = os.path.join(OUT, f'{mode}-{name}.jpg'); pg.screenshot(path=p, type='jpeg', quality=72); shots.setdefault(name, {})[mode] = os.path.basename(p)

def open_meet(pg):
    # собрание берём из данных приложения, а не из разметки значков: значки на карте
    # разные у заглушки (DOM .pin) и у MapLibre (маркеры), а от способа сборки зависит, что из них будет
    mid = pg.evaluate("()=>{const m=(window.meets||[]).find(x=>!x.tut&&!x.demo)||(window.meets||[])[0];return m?m.id:null}")
    if mid: pg.evaluate("m=>openMeet(m)", mid); pg.wait_for_timeout(700)
    return mid

def drag_grab(pg, dy):
    # движение как у пальца: 10 шагов по 16 мс (скорость реальная, а не мгновенная)
    pg.evaluate("""async dy=>{const g=document.querySelector('#sheet .grab');const r=g.getBoundingClientRect();const x=r.left+r.width/2,y=r.top+r.height/2;
      const ev=(t,yy)=>g.dispatchEvent(new PointerEvent(t,{bubbles:true,clientX:x,clientY:yy,pointerId:7,pointerType:'touch',isPrimary:true}));
      const w=()=>new Promise(r=>setTimeout(r,16));ev('pointerdown',y);for(let i=1;i<=10;i++){await w();ev('pointermove',y+dy*i/10)}await w();ev('pointerup',y+dy)}""", dy)
    pg.wait_for_timeout(450)

def chat_probe(pg):
    # этап 5: образец разметки чата — та же, что строит openSrvChat (сообщения, поле, кнопка «Отправить»)
    pg.evaluate("closeSheet()"); pg.wait_for_timeout(300)
    pg.evaluate("""()=>{show('chat');const s=document.getElementById('s-chat');s.innerHTML='<button class="btn soft" id="back">‹ Чаты</button><h2>Анна</h2><div class="msgs" id="cmsgs"><div class="m">Привет!</div><div class="m me">Здравствуй</div></div><div class="compose"><input id="mt" placeholder="Сообщение"><button class="btn" id="ms">Отправить</button></div>'}""")
    pg.wait_for_timeout(1000)   # анимация появления экрана (reveal, 0,7 с)
    pg.evaluate("[...document.querySelectorAll('body > *')].filter(e=>e.textContent.startsWith('В карточке собрания')).forEach(e=>e.remove())")
    return pg.evaluate("""(()=>{const g=(s,p)=>getComputedStyle(document.querySelector(s))[p];return {inBg:g('#s-chat .m:not(.me)','backgroundColor'),meBg:g('#s-chat .m.me','backgroundColor'),
      meR:g('#s-chat .m.me','borderBottomRightRadius'),msW:g('#ms','width'),msR:g('#ms','borderTopLeftRadius'),msLabel:document.getElementById('ms').getAttribute('aria-label')||document.getElementById('ms').textContent}})()""")

def prof_state(pg):
    pg.wait_for_timeout(1200)
    return pg.evaluate("""(()=>{const P=document.getElementById('s-profile');const tx=P.textContent;
      return {counts:['собраний','подписчиков','подписок'].filter(w=>tx.includes(w)),
        badges:[...document.querySelectorAll('#awards .badge')].map(e=>e.textContent.trim()),
        tiles:[...document.querySelectorAll('#awards .ah-aw:not(.off)')].map(e=>e.dataset.aw),
        locked:[...document.querySelectorAll('#awards .ah-aw.off')].map(e=>[e.dataset.aw,!!e.querySelector('.bar em')]),
        buttons:[...P.querySelectorAll('button')].map(b=>(b.getAttribute('aria-label')||b.textContent).trim()).filter(Boolean).sort()}})()""")

def rt_check(pg, where):
    # регрессия (найдено на настоящем предпросмотре 12.12.2026): ошибка маршрута с двумя кнопками
    # сжимала текст в узкую колонку по 1–2 слова. Текст должен занимать почти всю ширину плашки.
    rt = pg.evaluate("""()=>{const near=document.querySelector('#sheet .btn')||document.querySelector('#sheet *');
      rtMsg(near,'Маршрут не построен. Разреши доступ к геопозиции в настройках браузера для этого сайта Можно указать начальную точку вручную.',()=>{});
      const e=document.querySelector('.rt-err');if(!e)return null;
      if(!e.querySelector('[data-rtpick]'))e.insertAdjacentHTML('beforeend','<button class="btn soft" type="button" data-rtpick="1">Указать начало</button>');
      const b=e.getBoundingClientRect(),g=e.querySelector('.grow').getBoundingClientRect();
      const bs=[...e.querySelectorAll('.btn')].map(x=>x.getBoundingClientRect());
      const r=[+(g.width/b.width).toFixed(2),Math.round(g.height),bs.every(x=>x.top>=g.bottom-1)];e.remove();return r}""")
    t(f'{where}: ошибка маршрута — текст во всю ширину, кнопки под ним', bool(rt) and rt[0] > 0.8 and rt[2], rt)

with sync_playwright() as p:
    b = p.chromium.launch()
    # --- 1. прежний интерфейс по умолчанию ---
    ctx, pg, errs = page(b); login(pg)
    t('прежний интерфейс не загружает оформление Astra (первый экран не тяжелеет)', not pg.evaluate("!!document.getElementById('astra-css-link')"))
    t('по умолчанию прежний интерфейс (нет html.ui-astra)', not pg.evaluate("document.documentElement.classList.contains('ui-astra')"))
    t('прежняя нижняя панель — плавающая капля (скругление 36px)', css(pg, '#tabbar', 'borderTopLeftRadius') == '36px', css(pg, '#tabbar', 'borderTopLeftRadius'))
    for s in SCREENS:
        go(pg, s); shoot(pg, 'classic', s)
        if s == 'profile': prof_c = prof_state(pg)
    go(pg, 'map'); mid = open_meet(pg); shoot(pg, 'classic', 'meet')
    rt_check(pg, 'прежний интерфейс')
    cc = chat_probe(pg); shoot(pg, 'classic', 'chat'); t('прежний интерфейс: чат прежний (своё сообщение синее, кнопка «Отправить» с текстом)', cc['meBg'] != 'rgb(247, 236, 213)' and cc['msW'] != '46px', cc)
    pg.evaluate("show('map')"); open_meet(pg)
    btn_classic = pg.evaluate("[...document.querySelectorAll('#sheet button')].map(b=>b.textContent.trim()).filter(Boolean)")
    t('прежний интерфейс: фото-обложки Astra в карточке нет', not pg.evaluate("!!document.querySelector('#sheet .ah-hero')"))
    pg.evaluate("closeSheet()"); pg.wait_for_timeout(400)
    t('прежний интерфейс: шторка не тянется пальцем (перетаскивание только в новом)', not pg.evaluate("__sheetDrag.start(500,true)"))
    t('прежний интерфейс: вход выполнен (снимки не поверх экрана входа)', not pg.evaluate("()=>{const l=document.getElementById('login');return !!l&&getComputedStyle(l).display!=='none'&&l.getBoundingClientRect().height>0}"))
    t('прежний интерфейс: ошибок JS нет', not errs, errs[:3]); ctx.close()

    # --- 2. новый интерфейс ---
    ctx, pg, errs = page(b, '?ui=astra'); login(pg)
    t('новый интерфейс: вход выполнен', not pg.evaluate("()=>{const l=document.getElementById('login');return !!l&&getComputedStyle(l).display!=='none'&&l.getBoundingClientRect().height>0}"))
    t('новый интерфейс: оформление lazy/astra.css загружено, экран не скрыт', pg.evaluate("(()=>{const l=document.getElementById('astra-css-link');return !!l&&!!l.sheet&&l.sheet.cssRules.length>50&&!document.documentElement.classList.contains('astra-wait')})()"))
    t('?ui=astra включает новый интерфейс', pg.evaluate("document.documentElement.classList.contains('ui-astra')"))
    t('нижняя панель Astra: во всю ширину у нижнего края, без скругления', css(pg, '#tabbar', 'borderTopLeftRadius') == '0px'
      and pg.evaluate("()=>{const r=document.getElementById('tabbar').getBoundingClientRect();return r.left===0&&Math.abs(r.right-innerWidth)<1&&Math.abs(r.bottom-innerHeight)<1}"))
    t('золотая кнопка «+» (градиент) размером 49px', 'gradient' in (css(pg, '#add', 'backgroundImage') or '') and css(pg, '#add', 'width') == '49px', css(pg, '#add', 'backgroundImage'))
    t('шрифт Manrope, фон Astra #fcfbf8', 'Manrope' in (css(pg, 'body', 'fontFamily') or '') and css(pg, '.screen', 'backgroundColor') in ('rgb(252, 251, 248)',), css(pg, '.screen', 'backgroundColor'))
    for s in SCREENS:
        go(pg, s)
        vis = pg.evaluate("n=>{const m={feed:'#s-feed',chats:'#s-chats',profile:'#s-profile'};if(n==='map')return !!document.getElementById('map');const e=document.querySelector(m[n]);return !!e&&getComputedStyle(e).display!=='none'&&e.textContent.trim().length>0}", s)
        if s == 'profile':
            pa = prof_state(pg)
            t('этап 6: счётчики собраний, подписчиков и подписок на месте', pa['counts'] == ['собраний', 'подписчиков', 'подписок'] == prof_c['counts'], (prof_c['counts'], pa['counts']))
            t('этап 6: кнопки профиля те же, что в прежнем (редактирование, запросы, меню, поиск)', pa['buttons'] == prof_c['buttons'], set(prof_c['buttons']) ^ set(pa['buttons']))
            t('этап 6: «Плоды служения» — те же полученные награды, что в прежнем', prof_c['badges'] and pa['tiles'] == prof_c['badges'], (prof_c['badges'], pa['tiles']))
            t('этап 6: следующие цели показаны с прогрессом (место для будущих наград)', len(pa['locked']) >= 2 and all(x[1] for x in pa['locked']), pa['locked'])
        t(f'раздел «{s}» открывается в новом интерфейсе', vis); shoot(pg, 'astra', s)
    active = pg.evaluate("getComputedStyle(document.querySelector('.tabbar .tab.on')).color")
    t('активная вкладка — золотая', active in ('rgb(146, 97, 25)',), active)
    go(pg, 'map'); mid2 = open_meet(pg)
    t('окно собрания открывается (функция openMeet та же)', mid is not None and pg.evaluate("document.getElementById('sheet').classList.contains('on')") and mid2 == mid and pg.evaluate("window._mid") == mid)
    t('под окном размытие фона', 'blur' in (css(pg, '#scrim', 'backdropFilter') or ''), css(pg, '#scrim', 'backdropFilter'))
    t('шторка Astra: у нижнего края, скругление 26px сверху', css(pg, '#sheet', 'borderTopLeftRadius') == '26px' and css(pg, '#sheet', 'borderBottomLeftRadius') == '0px')
    rt_check(pg, 'новый интерфейс')
    # этап 3: обложка карточки собрания
    hero = pg.evaluate("(()=>{const f=document.querySelector('#sheet .ah-hero');if(!f)return null;const i=f.querySelector('img'),h=document.querySelector('#sheet h2');return [i.naturalWidth>0||i.src.length>30,f.textContent.includes('Иллюстрация'),!!(f.compareDocumentPosition(h)&Node.DOCUMENT_POSITION_FOLLOWING),getComputedStyle(f).borderTopLeftRadius]})()")
    t('этап 3: в карточке собрания фото-обложка с подписью «Иллюстрация», над названием, скругление 24px', bool(hero) and all(hero[:3]) and hero[3] == '24px', hero)
    btn_astra = pg.evaluate("[...document.querySelectorAll('#sheet button')].map(b=>b.textContent.trim()).filter(Boolean)")
    t('этап 3: в карточке те же кнопки, что в прежнем интерфейсе (функции не убраны)', btn_astra == btn_classic, (btn_classic, btn_astra))
    t('этап 3: метки карточки — золотые на светлом фоне Astra', css(pg, '#sheet .row .tag', 'backgroundColor') == 'rgb(247, 236, 213)', css(pg, '#sheet .row .tag', 'backgroundColor'))
    t('этап 3: строка времени под названием — золотая', pg.evaluate("(()=>{const n=document.querySelector('#sheet h2').nextElementSibling;return n?getComputedStyle(n).color:null})()") == 'rgb(146, 97, 25)')
    t('этап 3: заголовок карточки Astra (крупный, жирный)', css(pg, '#sheet h2', 'fontWeight') == '800', css(pg, '#sheet h2', 'fontSize'))
    # настоящее фото места заменяет иллюстрацию
    pg.evaluate("(()=>{const h=document.querySelector('#sheet h2');const im=document.createElement('img');im.id='mphoto';im.src='data:image/gif;base64,R0lGODlhAQABAAAAACw=';h.before(im)})()")
    t('этап 3: если есть настоящее фото места — иллюстрация скрыта', css(pg, '#sheet .ah-hero', 'display') == 'none')
    pg.evaluate("document.getElementById('mphoto').remove()")
    shoot(pg, 'astra', 'meet')
    h0 = pg.evaluate("document.getElementById('sheet').getBoundingClientRect().height")
    drag_grab(pg, -260)
    h1 = pg.evaluate("document.getElementById('sheet').getBoundingClientRect().height")
    t('полоска вверх → шторка выше (почти весь экран)', pg.evaluate("document.getElementById('sheet').classList.contains('tall')") and h1 > h0 and h1 >= 844 - 44 - 2, f'{h0:.0f} → {h1:.0f}')
    shoot(pg, 'astra', 'meet-tall')
    drag_grab(pg, 90)
    t('полоска вниз немного → обычная высота, окно открыто', not pg.evaluate("document.getElementById('sheet').classList.contains('tall')") and pg.evaluate("document.getElementById('sheet').classList.contains('on')"))
    drag_grab(pg, 520)
    t('полоска вниз далеко → окно закрыто, затемнение снято', not pg.evaluate("document.getElementById('sheet').classList.contains('on')") and not pg.evaluate("document.getElementById('scrim').classList.contains('on')"))
    open_meet(pg)
    t('новое окно открывается в обычной высоте (после «высокой»)', not pg.evaluate("document.getElementById('sheet').classList.contains('tall')") and pg.evaluate("getComputedStyle(document.getElementById('sheet')).transform") in ('none', 'matrix(1, 0, 0, 1, 0, 0)'))
    # пальцем из содержимого (прокрутка в начале) вниз → закрыть
    closed = pg.evaluate("""async()=>{const s=document.getElementById('sheet');s.scrollTop=0;const el=s.querySelector('h2,h3,p,div:not(.grab)')||s;const r=el.getBoundingClientRect();const x=r.left+10,y=r.top+5;
      const T=yy=>[new Touch({identifier:3,target:el,clientX:x,clientY:yy})];
      el.dispatchEvent(new TouchEvent('touchstart',{bubbles:true,cancelable:true,touches:T(y),changedTouches:T(y)}));
      for(let i=1;i<=10;i++)el.dispatchEvent(new TouchEvent('touchmove',{bubbles:true,cancelable:true,touches:T(y+50*i),changedTouches:T(y+50*i)}));
      el.dispatchEvent(new TouchEvent('touchend',{bubbles:true,cancelable:true,touches:[],changedTouches:T(y+500)}));
      await new Promise(r=>setTimeout(r,450));return !s.classList.contains('on')}""")
    t('пальцем из содержимого вниз (прокрутка в начале) → окно закрыто', closed)
    # кнопки окна собрания на месте
    open_meet(pg)
    # этап 5: чаты
    go(pg, 'chats'); pg.wait_for_timeout(900)
    t('этап 5: экран «Чаты» непрозрачный (карта не просвечивает)', css(pg, '#s-chats', 'backgroundColor') == 'rgb(252, 251, 248)' and pg.evaluate("getComputedStyle(document.getElementById('s-chats')).opacity") == '1', css(pg, '#s-chats', 'opacity'))
    cc = chat_probe(pg)
    t('этап 5: входящее — белый пузырь, своё — золотистый, хвостик справа внизу', cc['inBg'] == 'rgb(255, 255, 255)' and cc['meBg'] == 'rgb(247, 236, 213)' and cc['meR'] == '6px', cc)
    t('этап 5: «Отправить» — круглая кнопка 46px со стрелкой, подпись для VoiceOver сохранена', cc['msW'] == '46px' and cc['msR'] in ('50%', '23px'), cc)
    cb = pg.evaluate("document.querySelector('#s-chat .compose').getBoundingClientRect().bottom")
    t('этап 5: поле сообщения прижато к низу экрана (как в прежнем)', abs(cb - 844) <= 2, cb)
    t('этап 5: подпись кнопки «Отправить» доступна', 'Отправить' in (cc['msLabel'] or ''), cc)
    shoot(pg, 'astra', 'chat'); pg.evaluate("show('map')"); pg.wait_for_timeout(300)
    # этап 3: поиск — миниатюры у собраний
    pg.evaluate("closeSheet()"); pg.wait_for_timeout(400)
    q = pg.evaluate("(()=>{const m=meets.find(x=>!x.tut&&!x.demo)||meets[0];return (m.t||'').split(' ')[0]})()")
    pg.fill('#msearch', q); pg.wait_for_timeout(1500)
    th = pg.evaluate("[...document.querySelectorAll('#sres [data-sr][data-mid]')].map(b=>!!b.querySelector('.ah-th img'))")
    t('этап 3: в поиске у собраний миниатюры фото', bool(th) and all(th), (q, th))
    pg.fill('#msearch', ''); pg.wait_for_timeout(300)
    mid = open_meet(pg)
    t('кнопки окна собрания на месте (функции не заменены)', pg.evaluate("document.querySelectorAll('#sheet button').length") >= 2)
    pg.evaluate("closeSheet()"); pg.wait_for_timeout(300)
    # тёмная тема
    pg.evaluate("()=>{document.documentElement.dataset.theme='dark'}"); pg.wait_for_timeout(300)
    t('тёмная тема Astra: фон #181a1b', css(pg, '.screen', 'backgroundColor') == 'rgb(24, 26, 27)', css(pg, '.screen', 'backgroundColor'))
    go(pg, 'map'); shoot(pg, 'astra', 'map-dark'); go(pg, 'profile'); shoot(pg, 'astra', 'profile-dark')
    pg.evaluate("()=>{document.documentElement.dataset.theme='light'}")
    # переключатель в меню профиля
    go(pg, 'profile'); pg.evaluate("()=>{const b=document.getElementById('pfmenub');if(b)b.click()}"); pg.wait_for_timeout(500)
    t('переключатель «Новый интерфейс» есть в меню и включён', pg.evaluate("()=>{const c=document.getElementById('uiswitchcb');return !!c&&c.checked}"))
    shoot(pg, 'astra', 'menu')
    # этап 7: SOBRANIE PRO без оплаты
    t('этап 7: в меню карточка SOBRANIE PRO', pg.evaluate("!!document.getElementById('ahpro')"))
    reqs_pro = []; pg.on('request', lambda r: reqs_pro.append(r.url))
    pg.evaluate("document.getElementById('ahpro').click()"); pg.wait_for_timeout(700)
    pro = pg.evaluate("(()=>{const d=document.getElementById('apro');if(!d)return null;const c=document.getElementById('aprocta');return {t:d.textContent,dis:c.disabled,fish:!!d.querySelector('svg'),bg:getComputedStyle(d).backgroundImage.slice(0,15)}})()")
    t('этап 7: чёрно-золотой экран PRO со знаком ΙΧΘΥΣ', bool(pro) and 'SOBRANIE PRO' in pro['t'] and pro['fish'] and 'gradient' in pro['bg'], pro and {k: v for k, v in pro.items() if k != 't'})
    t('этап 7: оплаты нет — кнопка неактивна, цен нет, сказано «всё бесплатно»', bool(pro) and pro['dis'] and not re.search(r'[$€₽]|\d+[.,]\d\d', pro['t']) and 'бесплатн' in pro['t'], pro and pro['t'][:200])
    pg.evaluate("document.getElementById('aprocta').click()"); pg.wait_for_timeout(400)
    # экран грузится по требованию (lazy/pro.js с нашего сервера); других запросов — ни одного
    t('этап 7: экран PRO не делает сетевых запросов, кроме своей части экрана (никаких платёжных сервисов)', not [u for u in reqs_pro if not u.startswith('data:') and '/lazy/pro.js' not in u], reqs_pro[:3])
    t('этап 7: прежняя платная карточка Pro не появилась (деньги выключены)', not pg.evaluate("!!document.getElementById('procard')||!!document.getElementById('probuy')"))
    shoot(pg, 'astra', 'pro')
    pg.evaluate("document.querySelector('#apro .x').click()"); pg.wait_for_timeout(300)
    t('этап 7: экран PRO закрывается', not pg.evaluate("!!document.getElementById('apro')"))
    pg.evaluate("()=>{const c=document.getElementById('uiswitchcb');c.checked=false;c.dispatchEvent(new Event('change'))}"); pg.wait_for_timeout(300)
    t('переключатель выключает новый интерфейс сразу, без перезагрузки', not pg.evaluate("document.documentElement.classList.contains('ui-astra')") and css(pg, '#tabbar', 'borderTopLeftRadius') == '36px')
    pg.reload(); pg.wait_for_timeout(1800)
    t('выбор сохраняется после перезагрузки (прежний)', not pg.evaluate("document.documentElement.classList.contains('ui-astra')"))
    pg.goto('http://127.0.0.1:8765/sobranie.html?ui=astra'); pg.wait_for_timeout(1500)
    pg.reload(); pg.wait_for_timeout(1500)
    t('новый тоже сохраняется после перезагрузки', pg.evaluate("document.documentElement.classList.contains('ui-astra')"))
    t('новый интерфейс: ошибок JS нет', not errs, errs[:3]); ctx.close()
    b.close()

json.dump({'screens': shots, 'viewport': '390×844, Chromium, сервер и карта подменены'}, open(os.path.join(OUT, 'index.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx, pg, errs = page(b)
    ctx.route('**/lazy/astra.css*', lambda r: r.fulfill(status=503, body=''))
    pg.evaluate("localStorage.setItem('sob_uiMode','\"astra\"')"); pg.reload(); pg.wait_for_timeout(2600)
    t('если оформление Astra не загрузилось — экран всё равно виден (не дольше 2 с)', not pg.evaluate("document.documentElement.classList.contains('astra-wait')") and pg.evaluate("getComputedStyle(document.body).visibility") == 'visible')
    ctx.close(); b.close()
print(f'ИТОГО {sum(R)} / {len(R)}'); sys.exit(0 if R and all(R) else 1)
