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
import datetime as _dt
# Фиксированное время: вторник 08.12.2026 10:30 по Берлину (09:30 UTC). Расписание каталога (Mo-Su 00:00-23:59 и т.п.)
# зависит от часа; без фиксации проверки падали около полуночи (например, 23:59 — конец интервала).
FIXED_TS=_dt.datetime(2026,12,8,9,30,tzinfo=_dt.timezone.utc).timestamp()
U='00000000-0000-0000-0000-00000000000a';B='00000000-0000-0000-0000-00000000000b'
def jwt(sub,email='owner@example.test',exp=None,anon=False):
    h=base64.urlsafe_b64encode(b'{"alg":"HS256"}').decode().rstrip('=');p=base64.urlsafe_b64encode(json.dumps({"sub":sub,"exp":exp or int(time.time())+3600,"is_anonymous":anon,"email":email}).encode()).decode().rstrip('=');return h+'.'+p+'.s'
ML="window.__C={lat:54.33,lng:10.14};window.__mv=[];window.maplibregl={Map:function(){this.on=(e,f)=>{if(e==='load')setTimeout(f,10)};this.once=()=>{};this.remove=()=>{};this.getCenter=()=>({lat:__C.lat,lng:__C.lng});this.flyTo=o=>{__C={lat:o.center[1],lng:o.center[0]};__mv.forEach(f=>f())};this.off=()=>{};this.on=(e,f)=>{if(e==='load')setTimeout(f,10);if(e==='moveend')__mv.push(f)};this.getZoom=()=>window.__Z||12;this.setStyle=()=>{};this.getStyle=()=>({layers:[]});this.addLayer=()=>{};this.getLayer=()=>null;this.fitBounds=()=>{}},Marker:function(o){this.el=o.element;this.el.style.position='absolute';this.setLngLat=p=>{this.el.style.left=(201+(p[0]-__C.lng)*2400)+'px';this.el.style.top=(437-(p[1]-__C.lat)*4000)+'px';return this};this.addTo=()=>{document.getElementById('map').appendChild(this.el);return this};this.remove=()=>this.el.remove()},LngLatBounds:function(){this.extend=()=>this}};"
now=int(time.time()*1000)
iso=lambda ms:time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime(ms/1000))
MEETS=[{"id":11,"uid":B,"t":"Молитва в парке","type":"pray","category":"prayer","place_kind":"park","place_note":"у фонтана","capacity":10,"going":3,"lat":54.32,"lng":10.13,"area":"Центр","lang":"Русский","host":"Борис","nick":"boris","about":"","starts_at":iso(now-1800e3),"ends_at":iso(now+3600e3),"vis":"all"},
 {"id":12,"uid":B,"t":"Ячейка «Свет»","type":"home","category":"cell","place_kind":"home","capacity":2,"going":2,"lat":54.33,"lng":10.15,"area":"Гаарден","lang":"Русский","host":"Борис","nick":"boris","about":"","starts_at":iso(now+86400e3),"ends_at":iso(now+93600e3),"vis":"approved"},
 {"id":13,"uid":U,"t":"Разбор Иоанна","type":"book","category":"bible","place_kind":"cafe","going":1,"lat":54.31,"lng":10.12,"area":"Вик","lang":"Русский","host":"Антон","nick":"anton","about":"","starts_at":iso(now+2*86400e3),"ends_at":iso(now+2*86400e3+7200e3),"vis":"invite"}]
MEETS+=[{"id":200+i,"uid":B,"t":"Тест "+c,"type":"cross","category":c,"place_kind":"church","going":1,"lat":54.30+i*0.004,"lng":10.10+i*0.006,"area":"Киль","lang":"Русский","host":"Борис","starts_at":iso(now+(i+1)*3600e3),"ends_at":iso(now+(i+2)*3600e3),"vis":"all"} for i,c in enumerate(['service', 'cell', 'prayer', 'bible', 'youth', 'worship', 'evangel', 'fellowship', 'charity', 'nature', 'conference', 'family', 'kids', 'other'])]
CAT=[{"id":1,"name":"Nikolaikirche","denomination":"lutheran","lat":54.3227,"lng":10.1376,"city":"Kiel","opening_hours":"Mo-Su 00:00-23:59","service_times":None,"claimed":None},
 {"id":2,"name":"St. Nikolaus","denomination":"catholic","lat":54.327,"lng":10.13,"city":"Kiel","opening_hours":None,"service_times":"Mo-Su 00:00-23:59","claimed":None},
 {"id":3,"name":"Baptistengemeinde","denomination":"baptist","lat":54.31,"lng":10.12,"city":"Kiel","opening_hours":None,"service_times":None,"claimed":7}]
RPCLOG=[]
log=[];posts=[]
def rest(r):
    path=r.request.url.split('/rest/v1/')[1];m=r.request.method;log.append(m+' '+path[:90]);J=lambda d,s=200:r.fulfill(status=s,content_type='application/json',body=json.dumps(d))
    if m=='POST':
        try:posts.append((path,json.loads(r.request.post_data or '{}')))
        except:pass
    if path.startswith('rpc/is_mod'):return J(True)
    if path.startswith('rpc/my_role_requests'):return J([{"id":1,"role":"pastor","status":"needs_info","info_request":"Пришли ссылку на сайт церкви","files":[],"created_at":"2026-11-27T10:00:00Z"},{"id":2,"role":"cell_leader","status":"approved","files":[],"created_at":"2026-11-20T10:00:00Z"}])
    if path.startswith('rpc/social_counts'):return J([{"followers":12,"following":7,"meetings":4,"requests":2,"i_follow":None,"follows_me":False}])
    if path.startswith('rpc/mod_list_roles'):return J([{"id":5,"uid":B,"name":"Борис","nick":"boris","role":"pastor","church_name":"Благодать","status":"pending","evidence":"https://blagodat.de/team","files":[B+"/1_letter.pdf"],"note":"Пастор с 2015","rec_church_name":"Благодать","created_at":"2026-11-27T10:00:00Z"}])
    if path.startswith('rpc/mod_review_role'):return J(None)
    if path.startswith('rpc/catalog_grid'):RPCLOG.append('grid');return J([{"lat":54.3,"lng":10.1,"n":412},{"lat":53.55,"lng":10.0,"n":1033}])
    if path.startswith('rpc/catalog_bbox'):RPCLOG.append('bbox');return J(CAT)
    if path.startswith('rpc/catalog_near'):RPCLOG.append('near:'+(r.request.post_data or ''));return J([dict(c,street='Alter Markt',housenumber='1',postcode='24103',km=0.8+i) for i,c in enumerate(CAT)])
    if path.startswith('church_public_contacts'):return J([{"name":"Anna Beispiel","role":"Pastorin","email":"pastorin@nikolai-kiel.de","phone":None,"source_url":"https://nikolai-kiel.de/team","checked_on":"2026-11-30"}] if 'catalog_id=eq.1' in path else [])
    if path.startswith('churches') and m=='POST':return J([{"id":55}])
    if path.startswith('rpc/catalog_claim'):return J(None,404) if False else J(7)
    if path.startswith('church_catalog?select=*'):cid=int(path.split('id=eq.')[1]);c=[x for x in CAT if x['id']==cid][0];return J([dict(c,street='Alter Markt',housenumber='1',postcode='24103',phone='+49 431 123',website='nikolai-kiel.de',source='OpenStreetMap',license='ODbL 1.0 — © участники OpenStreetMap',source_url='https://www.openstreetmap.org/way/1',updated_at='2026-11-30T03:17:00Z',claimed_church_id=c['claimed'])])
    if path.startswith('rpc/'):return J([])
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
        pg=b.new_page(viewport={'width':390,'height':664},color_scheme=theme);errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        pg.route('**/maplibre-gl.js',lambda r:r.fulfill(status=200,content_type='application/javascript',body=ML))
        pg.route(re.compile(r'.*(leaflet(\.min)?\.js|\.css)$'),lambda r:r.fulfill(status=200,body=''))
        pg.route('**/rest/v1/**',rest);pg.route('**/auth/v1/**',auth);pg.route('**/storage/v1/**',lambda r:r.fulfill(status=200,body='{}'))
        pg.route(re.compile(r'https://(fonts|tiles).*'),lambda r:r.fulfill(status=200,body='[]'));pg.route(re.compile(r'https://nominatim.*'),nomi)
        pg.add_init_script("localStorage.setItem('sob_lang','\"ru\"');localStorage.setItem('sob_tour2_owner@example.test','true');localStorage.setItem('sob_privOk',JSON.stringify('owner@example.test'));"+init)
        if theme=='dark':pg.add_init_script('localStorage.setItem("sob_theme",JSON.stringify("dark"))')
        pg.clock.set_fixed_time(FIXED_TS)
        pg.goto('http://127.0.0.1:8765/sobranie.html');pg.wait_for_timeout(1800);return pg,errs


    # ===== Этап 2: каталог церквей =====
    AUTH['mode']='good';pg,errs=page("")
    pg.fill('#aid','owner@example.test');pg.fill('#apw','secret12');pg.click('#ago');pg.wait_for_timeout(2500)
    # разбор часов и статусы (время Берлина)
    T=pg.evaluate("""(()=>{const st=(o,s,wd,h,m)=>churchStatus({opening_hours:o,service_times:s},{wd,min:h*60+m});return [
      st('Mo-Fr 09:00-18:00',null,1,10,0).k, st('Mo-Fr 09:00-18:00',null,6,10,0).k, st('Mo-Fr 09:00-18:00',null,1,8,30).k,
      st(null,'Su 10:00',0,10,20).k, st(null,'Su 10:00',0,9,15).k, st(null,'Su 10:00',3,12,0).k, st(null,null,1,10,0).k,
      st('Mo-Fr 09:00-18:00; Sa off',null,6,10,0).k, st('Apr-Oct Mo-Fr 10:00-17:00',null,1,11,0).k, st('24/7',null,2,3,0).k, st(null,'Su 10:00-11:30',0,11,10).k]})()""")
    print('   статусы:',T)
    ok('статусы: открыто / закрыто / скоро / идёт служба / неизвестно — по расписанию',T==['open','closed','soon','service','soon','unknown','unknown','closed','unknown','open','service'])
    ok('нет расписания — не показываем ложный статус («Расписание неизвестно»)',T[6]=='unknown' and T[8]=='unknown')
    # метки на карте: близко — церкви, далеко — группы
    pg.evaluate("window.__Z=14;catLoad()");pg.wait_for_timeout(900)
    n=pg.evaluate("document.querySelectorAll('.bpin.ch[data-cat]').length");ok('карта: реальные церкви в видимой области (не пустая без пользователей)',n==3)
    ok('карта: цвет метки по статусу (служба пульсирует)',pg.evaluate("!!document.querySelector('.bpin.ch.st-service')&&!!document.querySelector('.bpin.ch.st-open')&&!!document.querySelector('.bpin.ch.st-unknown')"))
    pg.evaluate("window.__Z=8;catLoad()");pg.wait_for_timeout(900)
    print('   кластеры:',pg.evaluate("[...document.querySelectorAll('.ccl')].map(e=>e.innerText)"));ok('отдаление: метки группируются (кластеры с числом)',pg.evaluate("document.querySelectorAll('.ccl').length")==2 and '1,0 тыс' in pg.evaluate("[...document.querySelectorAll('.ccl')].map(e=>e.innerText).join(' ')"))
    pg.evaluate("window.__Z=14;catLoad()");pg.wait_for_timeout(900)
    pg.evaluate("__setFilter('prayer')");pg.wait_for_timeout(900);ok('фильтр не «Все/Церкви» — каталог скрыт',pg.evaluate("document.querySelectorAll('.cpin2').length")==0)
    pg.evaluate("__setFilter('all')");pg.wait_for_timeout(900)
    # карточка
    pg.evaluate("openCatChurch(1)");pg.wait_for_timeout(1200);t=pg.inner_text('#sheet')
    ok('карточка: название, конфессия, адрес, статус',all(x in t for x in ['Nikolaikirche','Евангелическо-лютеранская','Alter Markt 1','Открыто сейчас']))
    ok('карточка: телефон, сайт, источник OpenStreetMap и дата обновления',all(x in t for x in ['Позвонить','Сайт','OpenStreetMap','обновлено']))
    ok('импортированная церковь: кнопки «Я представляю эту церковь» нет','Я представляю' not in t)
    ok('карточка: служители из официального источника (имя, должность, контакт, источник)',all(x in t for x in ['Anna Beispiel','Pastorin','pastorin@nikolai-kiel.de','nikolai-kiel.de','проверено']))
    pg.evaluate("openCatChurch(3)");pg.wait_for_timeout(1000);ok('подтверждённая церковь: открыть её страницу, без дубликата','Открыть страницу церкви' in pg.inner_text('#sheet'))
    pg.evaluate("openCatChurch(2)");pg.wait_for_timeout(1000);t=pg.inner_text('#sheet')
    ok('карточка: «Идёт богослужение» и ближайшие службы','Идёт богослужение' in t and 'Ближайшие' in t)
    pg.click('#ccal');pg.wait_for_timeout(800);ok('богослужения церкви добавляются в мой календарь',pg.evaluate("__cal.list().some(m=>String(m.id).startsWith('k2_'))"))
    pg.evaluate("closeSheet()");pg.wait_for_timeout(300)
    # церкви рядом
    pg.evaluate("openNearChurches()");pg.wait_for_timeout(1200);t=pg.inner_text('#sheet')
    ok('«Церкви рядом»: радиусы 5–1000 км и конфессии',all(f'{k} км' in t for k in [5,10,25,50,100,500,1000]) and 'Католические' in t)
    ok('«Церкви рядом»: список с расстоянием',t.count(' км')>=7 and 'Nikolaikirche' in t)
    pg.click('[data-nr="25"]');pg.wait_for_timeout(1000);ok('радиус уходит на сервер',any('"radius_km":25' in x for x in RPCLOG))
    pg.select_option('#nfden','catholic,roman_catholic');pg.wait_for_timeout(1000);ok('фильтр конфессии уходит на сервер',any('catholic,roman_catholic' in x for x in RPCLOG))
    pg.select_option('#nfden','');pg.wait_for_timeout(900);pg.click('#nfopen');pg.wait_for_timeout(1000);t=pg.inner_text('#nflist')
    ok('фильтр «Открыто сейчас»','Nikolaikirche' in t and 'Baptisten' not in t)
    pg.click('#nfopen');pg.wait_for_timeout(900);pg.click('#nftoday');pg.wait_for_timeout(1000);t=pg.inner_text('#nflist')
    ok('фильтр «Служба сегодня»','St. Nikolaus' in t and 'Baptisten' not in t)
    pg.click('#nftoday');pg.wait_for_timeout(600)
    # «Добавить церковь»: найденная в каталоге церковь связывается, а не дублируется
    pg.evaluate("closeSheet();editChurch()");pg.wait_for_timeout(800)
    pg.fill('#cn','Nikolaikirche');pg.click('#csave');pg.wait_for_timeout(1500)
    ok('«Добавить церковь» предлагает церковь из каталога (без дубликата)',pg.query_selector('[data-cp="1"]') is not None)
    pg.click('[data-cp="1"]');pg.wait_for_timeout(300);posts.clear();pg.click('#csave');pg.wait_for_timeout(2000)
    pc=[b for (pth,b) in posts if pth.startswith('churches')]
    ok('страница создаётся со ссылкой на каталог (catalog_id), связь — после проверки',pc and pc[0].get('catalog_id')==1)
    ok('после создания сразу открывается проверка полномочий','Подтверждение церкви' in pg.inner_text('#sheet'))
    print('errors',errs[:3]);ok('нет ошибок JavaScript',not errs)
    b.close()
print('ИТОГО',sum(res.values()),'/',len(res))
