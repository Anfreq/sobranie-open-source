import json,time,re,base64,sys
from playwright.sync_api import sync_playwright
# SRVSTART: страница по http, как на хостинге (file:// иногда теряет localStorage при перезагрузке)
import subprocess,atexit,os
def _sob_ready(port=8765):
    import time, urllib.request as _u
    for _ in range(150):
        try:
            _u.urlopen(f'http://127.0.0.1:{port}/sobranie.html', timeout=1); return
        except Exception:
            time.sleep(0.1)
_srv=subprocess.Popen(['python3','-m','http.server','8765','--bind','127.0.0.1'],cwd=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','dist'),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);atexit.register(_srv.kill);_sob_ready()
U='00000000-0000-0000-0000-00000000000a';B='00000000-0000-0000-0000-00000000000b'
def jwt(sub,email='owner@example.test',exp=None,anon=False):
    h=base64.urlsafe_b64encode(b'{"alg":"HS256"}').decode().rstrip('=');p=base64.urlsafe_b64encode(json.dumps({"sub":sub,"exp":exp or int(time.time())+3600,"is_anonymous":anon,"email":email}).encode()).decode().rstrip('=');return h+'.'+p+'.s'
ML="window.__C={lat:54.33,lng:10.14};window.__mv=[];window.maplibregl={Map:function(){this.on=(e,f)=>{if(e==='load')setTimeout(f,10)};this.once=()=>{};this.remove=()=>{};this.getCenter=()=>({lat:__C.lat,lng:__C.lng});this.flyTo=o=>{__C={lat:o.center[1],lng:o.center[0]};__mv.forEach(f=>f())};this.off=()=>{};this.on=(e,f)=>{if(e==='load')setTimeout(f,10);if(e==='moveend')__mv.push(f)};this.getZoom=()=>12;this.setStyle=()=>{};this.getStyle=()=>({layers:[]});this.addLayer=()=>{};this.getLayer=()=>null;this.fitBounds=()=>{}},Marker:function(o){this.el=o.element;this.el.style.position='absolute';this.setLngLat=p=>{this.el.style.left=(201+(p[0]-__C.lng)*2400)+'px';this.el.style.top=(437-(p[1]-__C.lat)*4000)+'px';return this};this.addTo=()=>{document.getElementById('map').appendChild(this.el);return this};this.remove=()=>this.el.remove()},LngLatBounds:function(){this.extend=()=>this}};"
now=int(time.time()*1000)
iso=lambda ms:time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime(ms/1000))
MEETS=[{"id":11,"uid":B,"t":"Молитва в парке","type":"pray","category":"prayer","place_kind":"park","place_note":"у фонтана","capacity":10,"going":3,"lat":54.32,"lng":10.13,"area":"Центр","lang":"Русский","host":"Борис","nick":"boris","about":"","starts_at":iso(now-1800e3),"ends_at":iso(now+3600e3),"vis":"all"},
 {"id":12,"uid":B,"t":"Ячейка «Свет»","type":"home","category":"cell","place_kind":"home","capacity":2,"going":2,"lat":54.33,"lng":10.15,"area":"Гаарден","lang":"Русский","host":"Борис","nick":"boris","about":"","starts_at":iso(now+86400e3),"ends_at":iso(now+93600e3),"vis":"approved"},
 {"id":13,"uid":U,"t":"Разбор Иоанна","type":"book","category":"bible","place_kind":"cafe","going":1,"lat":54.31,"lng":10.12,"area":"Вик","lang":"Русский","host":"Антон","nick":"anton","about":"","starts_at":iso(now+2*86400e3),"ends_at":iso(now+2*86400e3+7200e3),"vis":"invite"}]
MEETS+=[{"id":200+i,"uid":B,"t":"Тест "+c,"type":"cross","category":c,"place_kind":"church","going":1,"lat":54.30+i*0.004,"lng":10.10+i*0.006,"area":"Киль","lang":"Русский","host":"Борис","starts_at":iso(now+(i+1)*3600e3),"ends_at":iso(now+(i+2)*3600e3),"vis":"all"} for i,c in enumerate(['service', 'cell', 'prayer', 'bible', 'youth', 'worship', 'evangel', 'fellowship', 'charity', 'nature', 'conference', 'family', 'kids', 'other'])]
log=[];posts=[]
def rest(r):
    path=r.request.url.split('/rest/v1/')[1];m=r.request.method;log.append(m+' '+path[:90]);J=lambda d,s=200:r.fulfill(status=s,content_type='application/json',body=json.dumps(d))
    if m=='POST':
        try:posts.append((path,json.loads(r.request.post_data or '{}')))
        except:pass
    if path.startswith('rpc/is_mod'):return J(True)
    if path.startswith('rpc/is_creator'):return J(True)   # серверная проверка создателя (роль в localStorage не считается)
    if path.startswith('rpc/my_role_requests'):return J([{"id":1,"role":"pastor","status":"needs_info","info_request":"Пришли ссылку на сайт церкви","files":[],"created_at":"2026-11-27T10:00:00Z"},{"id":2,"role":"cell_leader","status":"approved","files":[],"created_at":"2026-11-20T10:00:00Z"}])
    if path.startswith('rpc/social_counts'):return J([{"followers":12,"following":7,"meetings":4,"requests":2,"i_follow":None,"follows_me":False}])
    if path.startswith('rpc/mod_list_roles'):return J([{"id":5,"uid":B,"name":"Борис","nick":"boris","role":"pastor","church_name":"Благодать","status":"pending","evidence":"https://blagodat.de/team","files":[B+"/1_letter.pdf"],"note":"Пастор с 2015","rec_church_name":"Благодать","created_at":"2026-11-27T10:00:00Z"}])
    if path.startswith('rpc/mod_review_role'):return J(None)
    if path.startswith('rpc/'):return J([])
    if path.startswith('profiles_public?select=uid&nick=eq.boris'):return J([{"uid":B}])
    if path.startswith('profiles_public?select=uid,name,nick,photo&uid=eq.'+B):return J([{"uid":B,"name":"Борис","nick":"boris","photo":None}])
    if path.startswith('meets?select=id,uid'):return J(MEETS)  # контракт: клиент читает явный список колонок (MEET_COLS)
    if path.startswith('rpc/meet_hosts'):return J([{'id':m.get('id'),'host':m.get('host',''),'nick':m.get('nick','')} for m in MEETS])  # имя ведущего — только через RPC
    if path.startswith('meets?select=*'):return J(MEETS)
    if path.startswith('meets?select=place_photo'):return J([{"place_photo":None}])
    if path.startswith('notifications'):return J([{"id":1,"kind":"verification","title":"Нужны дополнительные сведения","body":"Пришли ссылку","ref":"role:1","read":False,"created_at":"2026-11-27T11:00:00Z"}])
    if path.startswith('cells?select=id'):return J([{"id":4,"name":"Моя ячейка","leader":U,"members":3,"access":"open","ckind":"permanent","lang":"Русский","area":"Вик","schedule":[{"d":(time.localtime().tm_wday+2)%7,"t":"19:00","n":"Встреча ячейки"}],"lat":54.335,"lng":10.13},{"id":3,"name":"Ячейка «Свет»","leader":B,"members":5,"access":"closed","ckind":"permanent","lang":"Русский","area":"Гаарден","schedule":[{"d":3,"t":"19:00","n":"Встреча"}],"lat":54.33,"lng":10.15}])
    if path.startswith('profiles_public?select=uid,name,nick,photo,kind,verified&uid=eq.'+B):return J([{"uid":B,"name":"Борис","nick":"boris","kind":"pastor","private":False}])
    if path.startswith('role_verifications?select=role,church_id'):return J([{"role":"pastor","church_id":7}])
    if path.startswith('meet_series') and m=='POST':return J([{"id":5}])
    if path.startswith('meets') and m=='POST':
        bd=json.loads(r.request.post_data or '{}');return J([{"id":100+i} for i in range(len(bd))] if isinstance(bd,list) else [{"id":99}])
    if (path.startswith('profiles_public?select=uid,name,nick,photo') and '&or=' in path):return J([{"uid":B,"name":"Борис","nick":"boris"}])
    return J([])
NOMI={'bounded':True}
def nomi(r):
    u=r.request.url;J=lambda d:r.fulfill(status=200,content_type='application/json',body=json.dumps(d))
    if '/reverse' in u:return J({"address":{"suburb":"Вик","city":"Kiel"}})
    if 'bounded=1' in u:return J([{"lat":"54.3301","lon":"10.1302","address":{"suburb":"Вик","city":"Kiel"}}] if NOMI['bounded'] else [])
    return J([{"lat":"60.07","lon":"5.67","address":{"town":"Os"}}])
AUTH={'mode':'bad'}
def auth(r):
    u=r.request.url;J=lambda d,s=200:r.fulfill(status=s,content_type='application/json',body=json.dumps(d))
    if 'grant_type=password' in u:
        if AUTH['mode']=='bad':return J({"error":"invalid_grant","error_description":"Invalid login credentials"},400)
        if AUTH['mode']=='net':return r.abort()
        return J({"access_token":jwt(U),"refresh_token":"r1","user":{"email":"owner@example.test","email_confirmed_at":"2026-12-10T10:00:00Z","user_metadata":{"full_name":"Антон"}}})
    if 'grant_type=refresh_token' in u:return J({"error":"invalid_grant","error_description":"Invalid Refresh Token: Refresh Token Not Found"},400)
    if '/settings' in u:return J({"external":{"email":True,"google":False,"phone":False},"mailer_autoconfirm":True})
    if u.endswith('/signup'):return J({"access_token":jwt('ffffffff-0000-0000-0000-000000000000',anon=True,email=''),"refresh_token":"a"})
    return J({})
res={}
def ok(k,v):res[k]=bool(v);print(('✓ ' if v else '✗ ')+k)
with sync_playwright() as p:
    b=p.chromium.launch()
    def page(init,theme='light'):
        pg=b.new_page(viewport={'width':393,'height':760},device_scale_factor=2,is_mobile=True,has_touch=True,color_scheme=theme);errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        pg.route('**/maplibre-gl.js',lambda r:r.fulfill(status=200,content_type='application/javascript',body=ML))
        pg.route(re.compile(r'.*(leaflet(\.min)?\.js|\.css)$'),lambda r:r.fulfill(status=200,body=''))
        pg.route('**/rest/v1/**',rest);pg.route('**/auth/v1/**',auth);pg.route('**/storage/v1/**',lambda r:r.fulfill(status=200,body='{}'))
        pg.route(re.compile(r'https://(fonts|tiles).*'),lambda r:r.fulfill(status=200,body='[]'));pg.route(re.compile(r'https://nominatim.*'),nomi)
        pg.add_init_script("localStorage.setItem('sob_lang','\"ru\"');localStorage.setItem('sob_tour2_owner@example.test','true');localStorage.setItem('sob_privOk',JSON.stringify('owner@example.test'));"+init)
        if theme=='dark':pg.add_init_script('localStorage.setItem("sob_theme",JSON.stringify("dark"))')
        pg.goto('http://127.0.0.1:8765/sobranie.html');pg.wait_for_timeout(1800);return pg,errs


    import cv2,numpy as np,base64 as b64
    AUTH['mode']='good';pg,errs=page("localStorage.setItem('sob_pos','[54.323,10.123]');")
    # --- вход: глаз пароля
    e=pg.query_selector('#aeye');bb=e.bounding_box();ib=pg.query_selector('#apw').bounding_box()
    ok('пароль: иконка-глаз по вертикальному центру поля',abs((bb['y']+bb['height']/2)-(ib['y']+ib['height']/2))<1)
    ok('пароль: SVG Eye/EyeOff вместо эмодзи','👁' not in pg.inner_text('#authf') and pg.query_selector('#aeye svg.i-on') and pg.query_selector('#aeye svg.i-off'))
    print('   глаз:',bb);ok('пароль: зона нажатия ≥ 40 px',bb['width']>=40 and bb['height']>=40)
    e.click();pg.wait_for_timeout(300);t1=pg.eval_on_selector('#apw','e=>e.type');on=pg.eval_on_selector('#aeye',"e=>e.classList.contains('on')")
    e.click();pg.wait_for_timeout(300);t2=pg.eval_on_selector('#apw','e=>e.type')
    ok('пароль: показ/скрытие и смена иконки (скрыт — глаз, виден — перечёркнутый)',t1=='text' and on and t2=='password')
    # 04.12.2026: под нагрузкой (полный прогон) 300 мс не хватало — «глаз» нажимался до появления второго поля; ждём само поле
    pg.click('#tup');pg.wait_for_selector('#apw2',state='visible',timeout=5000);pg.evaluate("document.getElementById('apw').dataset.mark='1'");pg.query_selector('#aeye').click()
    try: pg.wait_for_function("document.getElementById('apw').type==='text'&&document.getElementById('apw2').type==='text'",timeout=3000);eye_ok=True
    except Exception: eye_ok=False
    ok('регистрация: глаз открывает оба поля пароля',eye_ok)
    if not eye_ok:   # редкий сбой 02.12.2026 (1 из 5 прогонов) — причина не найдена; сохраняем улики
        print('   УЛИКИ:',pg.evaluate("JSON.stringify({same:document.getElementById('apw').dataset.mark==='1',apw:document.getElementById('apw').type,apw2:(document.getElementById('apw2')||{}).type||null,up:document.getElementById('tup').classList.contains('on'),eye:document.getElementById('aeye').className,pressed:document.getElementById('aeye').getAttribute('aria-pressed'),login:document.getElementById('login').className,active:(document.activeElement||{}).id,sheet:(document.getElementById('sheet')||{}).className})"))
    pg.click('#tin');pg.wait_for_timeout(300)
    ok('вход: золотая рыбка без квадратной подложки',pg.query_selector('#login .gfish') and not pg.query_selector('#login rect.lbadge'))
    pg.fill('#aid','owner@example.test');pg.fill('#apw','secret12');pg.click('#ago');pg.wait_for_timeout(2500)
    pg.evaluate("show('profile')");pg.wait_for_timeout(1500)
    pg.screenshot(path='/tmp/p13_profile.png',full_page=False)
    ok('профиль: баннера нет',pg.query_selector('#s-profile .pcover') is None)
    tb=[pg.query_selector(s).bounding_box() for s in ('#pfmenub','#pfsearch','.pf-top #bell')]
    ok('профиль: сверху меню слева, поиск и уведомления справа (≥44 px)',tb[0]['x']<100 and tb[1]['x']>250 and tb[2]['x']>tb[1]['x'] and all(b['width']>=44 for b in tb))
    av=pg.query_selector('#pfava').bounding_box();nm=pg.query_selector('.pf-name h1').bounding_box()
    ok('профиль: круглая аватарка слева, имя справа',av['x']<nm['x'] and pg.eval_on_selector('#pfava',"e=>getComputedStyle(e).borderRadius")=='50%')
    lab=pg.evaluate("[...document.querySelectorAll('.pf-stats>button')].sort((a,b)=>a.getBoundingClientRect().x-b.getBoundingClientRect().x).map(b=>b.innerText.split('\\n').pop().trim())")
    print('   статистика:',lab);ok('профиль: статистика собрания · подписчики · подписки',len(lab)==3 and 'собран' in lab[0] and 'подписчик' in lab[1] and 'подпис' in lab[2])
    order=pg.evaluate("['.pf-top','.pf-head','.pf-info','.pf-awards','.pf-acts','#pfcal','#pfpriv','#pfix'].map(s=>{const e=document.querySelector('#s-profile '+s);return e?Math.round(e.getBoundingClientRect().top+document.getElementById('s-profile').scrollTop):-1})")
    print('   порядок:',order);ok('профиль: порядок блоков как в ТЗ',all(x>=0 for x in order) and order==sorted(order))
    ok('профиль: любимый стих в информации',"Любимый стих" in pg.inner_text('.pf-info'))
    ok('плоды служения: горизонтальная лента',pg.eval_on_selector('.pf-aw-row',"e=>getComputedStyle(e).flexWrap==='nowrap'&&getComputedStyle(e).overflowX==='auto'"))
    ok('кнопки «Редактировать» и «Поделиться»',[b.strip() for b in pg.evaluate("[...document.querySelectorAll('.pf-acts .btn')].map(b=>b.innerText)")]==['Редактировать','Поделиться'])
    ok('«Скрыть меня на карте» убрана',pg.query_selector('#hide') is None)
    ok('нерабочие переключатели уведомлений убраны из профиля',pg.query_selector('input[aria-label="Стих дня"]') is None)
    pg.click('#pfpriv .pf-coll-h');pg.wait_for_timeout(500)
    ok('приватность: раскрывающийся блок с прежними настройками',pg.query_selector('#pfpriv.open #pvpriv') and pg.query_selector('#pfpriv #pvlist') and pg.query_selector('#pfpriv #pvdm') and pg.query_selector('#pfpriv #pvblk'))
    pg.click('#pfix .pf-coll-h');pg.wait_for_timeout(500)
    ok('Ихти: показ, голос, подсказки, обучение, позвать',all(pg.query_selector('#pfix '+s) for s in ('#pixs','#pixv','#pixt','#pfixtour','#pfixcall')))
    pg.click('#pfmenub');pg.wait_for_timeout(500)
    ok('меню «Настройки и действия» открывается',pg.eval_on_selector('#pfmenu',"e=>e.classList.contains('on')"))
    miss=[s for s in ('#rvreq','#admin','#invite','#out','#delacc') if not pg.query_selector('#pfmenu '+s)];print('   нет в меню:',miss)
    ok('меню: служение, тип аккаунта, панель создателя, пригласить, выйти, удалить — на месте',not miss)
    pg.screenshot(path='/tmp/p13_menu.png');pg.click('#pfmback');pg.wait_for_timeout(450)
    ok('меню закрывается',not pg.eval_on_selector('#pfmenu',"e=>e.classList.contains('on')"))
    pg.click('#pfcal');pg.wait_for_timeout(1500)
    ok('«Мой календарь собраний» — существующий календарь с фильтром «Мои»',pg.evaluate("document.getElementById('s-cal').classList.contains('on')") and pg.evaluate("!!document.querySelector('#s-cal [data-cf=mine].on,#s-cal [data-cf=mine].act,#s-cal [data-cf=mine][aria-pressed=true]')||calF==='mine'"))
    pg.evaluate("show('profile')");pg.wait_for_timeout(900)
    # --- аватар: фото, просмотр, QR, удаление
    img=pg.evaluate("(()=>{const c=document.createElement('canvas');c.width=600;c.height=400;const g=c.getContext('2d');g.fillStyle='#3a7';g.fillRect(0,0,600,400);g.fillStyle='#fd4';g.beginPath();g.arc(300,200,120,0,7);g.fill();return c.toDataURL('image/jpeg',.9)})()")
    pg.evaluate("src=>cropPhoto(src)",img);pg.wait_for_timeout(700);pg.screenshot(path='/tmp/p13_crop.png')
    pg.evaluate("document.getElementById('avcz').value=2;document.getElementById('avcz').dispatchEvent(new Event('input'))");pg.wait_for_timeout(200)
    pg.click('#avcok');pg.wait_for_timeout(900)
    ph=pg.evaluate("prof().photo||''");ok('кадрирование: фото 480×480 сохранено',ph.startswith('data:image/jpeg') and pg.evaluate("src=>new Promise(r=>{const i=new Image();i.onload=()=>r(i.width+'x'+i.height);i.src=src})",ph)=='480x480')
    ok('аватар в профиле обновился',pg.query_selector('#pfava img') is not None)
    pg.click('#pfava');pg.wait_for_timeout(700);pg.screenshot(path='/tmp/p13_avatar.png')
    ok('просмотр аватарки: размытие фона, большое круглое фото',pg.eval_on_selector('.avv-bg',"e=>(getComputedStyle(e).backdropFilter||getComputedStyle(e).webkitBackdropFilter||'').includes('blur')") and pg.query_selector('.avv-photo').bounding_box()['width']>=280)
    ok('просмотр: карандаш и 4 круглые кнопки (свой профиль)',pg.query_selector('.avv-pen') and len(pg.query_selector_all('.avv-acts button'))==4)
    pg.click('.avv-acts [data-a=qr]');pg.wait_for_timeout(600);pg.screenshot(path='/tmp/p13_qr.png')
    data=pg.evaluate("document.querySelector('#avqr canvas').toDataURL('image/png')");arr=np.frombuffer(b64.b64decode(data.split(',')[1]),np.uint8);im=cv2.imdecode(arr,cv2.IMREAD_GRAYSCALE)
    d,_,_=cv2.QRCodeDetector().detectAndDecode(im);print('   QR:',d);ok('QR-код читается и ведёт на профиль',d.endswith('#u=anton') or '#u=' in d)
    pg.click('#avqr .avv-x');pg.wait_for_timeout(400)
    pg.click('.avv-x');pg.wait_for_timeout(500);ok('просмотр закрывается',pg.query_selector('#avv') is None)
    pg.click('#pfava');pg.wait_for_timeout(600);pg.mouse.click(30,700);pg.wait_for_timeout(500);ok('закрытие нажатием вне фото',pg.query_selector('#avv') is None)
    pg.evaluate("photoMenu()");pg.wait_for_timeout(400);ok('меню фото: галерея, камера, кадр, удалить',all(pg.query_selector(s) for s in ('#phg','#phc','#phz','#phd')))
    pg.click('#phd');pg.wait_for_timeout(300);ok('удаление спрашивает подтверждение',pg.query_selector('#phyes') is not None and prof_ok(pg) if False else pg.query_selector('#phyes') is not None)
    pg.click('#phyes');pg.wait_for_timeout(700);ok('после удаления — первая буква имени',pg.evaluate("!prof().photo") and pg.inner_text('#pfava').strip()[:1].isalpha())
    # --- чужой профиль
    pg.evaluate("openUser('"+B+"')");pg.wait_for_timeout(1800)
    a=pg.query_selector('#sheet [data-avv]');ok('чужой профиль: аватарка открывает просмотр',a is not None)
    if a:a.click();pg.wait_for_timeout(600)
    ok('чужой профиль: без карандаша и без редактирования фото',pg.query_selector('#avv') and not pg.query_selector('.avv-pen') and len(pg.query_selector_all('.avv-acts button'))==3)
    pg.evaluate("document.getElementById('avv')&&document.getElementById('avv').remove();closeSheet()")
    pg.evaluate("localStorage.removeItem('sob_hint_meet');openMeet(meets.find(m=>m.srv).id)");pg.wait_for_timeout(1500)
    # подсказка Ихти не показывается, пока открыт туториал: ждём, когда туториал закроется, затем саму подсказку
    pg.wait_for_function("!document.body.classList.contains('t3on') && !document.getElementById('t3')",timeout=15000)
    # подсказка появляется по таймеру ПОСЛЕ конца туториала; флаг sob_hint_meet ставится в момент показа.
    # Не стираем флаг вручную: иначе второй таймер (от повторного открытия) покажет подсказку повторно.
    pg.wait_for_selector('#ixhint',state='attached',timeout=15000)
    ok('подсказка Ихти при первом открытии собрания',pg.query_selector('#ixhint') is not None and 'Я приду' in pg.inner_text('#ixhint'))
    pg.click('#ixhok');pg.wait_for_timeout(400);pg.evaluate("closeSheet();openMeet(meets.find(m=>m.srv).id)");pg.wait_for_timeout(1500)
    ok('подсказка показывается только один раз',pg.query_selector('#ixhint') is None)
    pg.evaluate("closeSheet();localStorage.removeItem('sob_hint_near')");pg.wait_for_timeout(300);pg.evaluate("document.getElementById('nearch')&&document.getElementById('nearch').click()");pg.wait_for_timeout(1400)
    if pg.query_selector('#ixhoff'):pg.click('#ixhoff');pg.wait_for_timeout(400)
    ok('«Больше не показывать» отключает подсказки',pg.evaluate("localStorage.getItem('sob_ixTips')")=='false')
    pg.evaluate("closeSheet()")
    print('errors',errs[:3]);ok('нет ошибок JavaScript',not errs)
    # --- ссылка на профиль
    pg.evaluate("closeSheet();location.hash='u=boris'");pg.wait_for_timeout(4000)
    print('   log:',[l for l in log if 'nick=eq' in l][-2:])
    ok('ссылка #u=ник открывает профиль человека',"Борис" in pg.inner_text('#sheet') if pg.query_selector('#sheet') else False)
    b.close()
print('ИТОГО',sum(res.values()),'/',len(res))
