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
    if path.startswith('rpc/'):return J([])
    if path.startswith('meets?select=id,uid'):return J(MEETS)  # контракт: клиент читает явный список колонок (MEET_COLS)
    if path.startswith('rpc/meet_hosts'):return J([{'id':m.get('id'),'host':m.get('host',''),'nick':m.get('nick','')} for m in MEETS])  # имя ведущего — только через RPC
    if path.startswith('meets?select=*'):return J(MEETS)
    if path.startswith('meets?select=place_photo'):return J([{"place_photo":None}])
    if path.startswith('notifications'):return J([{"id":1,"kind":"verification","title":"Нужны дополнительные сведения","body":"Пришли ссылку","ref":"role:1","read":False,"created_at":"2026-11-27T11:00:00Z"}])
    if path.startswith('cells?select=id'):return J([{"id":3,"name":"Ячейка «Свет»","leader":B,"members":5,"access":"closed","ckind":"permanent","lang":"Русский","area":"Гаарден","schedule":[{"d":3,"t":"19:00","n":"Встреча"}],"lat":54.33,"lng":10.15}])
    if path.startswith('profiles_public?select=uid,name,nick,photo,kind,verified&uid=eq.'+B):return J([{"uid":B,"name":"Борис","nick":"boris","kind":"pastor","private":False}])
    if path.startswith('role_verifications?select=role,church_id'):return J([{"role":"pastor","church_id":7}])
    if path.startswith('meet_series') and m=='POST':return J([{"id":5}])
    if path.startswith('meets') and m=='POST':
        bd=json.loads(r.request.post_data or '{}');return J([{"id":100+i} for i in range(len(bd))] if isinstance(bd,list) else [{"id":99}])
    if (path.startswith('profiles_public?select=uid,name,nick,photo') and '&or=' in path):return J([{"uid":B,"name":"Борис","nick":"boris"}])
    return J([])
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
        pg=b.new_page(viewport={'width':402,'height':874},color_scheme=theme);errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        pg.route('**/maplibre-gl.js',lambda r:r.fulfill(status=200,content_type='application/javascript',body=ML))
        pg.route(re.compile(r'.*(leaflet(\.min)?\.js|\.css)$'),lambda r:r.fulfill(status=200,body=''))
        pg.route('**/rest/v1/**',rest);pg.route('**/auth/v1/**',auth);pg.route('**/storage/v1/**',lambda r:r.fulfill(status=200,body='{}'))
        pg.route(re.compile(r'https://(fonts|tiles|nominatim).*'),lambda r:r.fulfill(status=200,body='[]'))
        pg.add_init_script("localStorage.setItem('sob_lang','\"ru\"');localStorage.setItem('sob_tour2_owner@example.test','true');localStorage.setItem('sob_privOk',JSON.stringify('owner@example.test'));"+init)
        if theme=='dark':pg.add_init_script('localStorage.setItem("sob_theme",JSON.stringify("dark"))')
        pg.goto('http://127.0.0.1:8765/sobranie.html');pg.wait_for_timeout(1800);return pg,errs
    # ===== Этап 8: обучение — устойчивость, полный перезапуск, учебные данные не уходят в базу =====
    AUTH['mode']='good'
    seed="localStorage.setItem('sob_going',JSON.stringify({'900000001':'wait','900000003':'ok'}));localStorage.setItem('sob_meets',JSON.stringify([{id:900000002,tut:true,t:'Воскресное богослужение',x:1,y:1,st:'soon',type:'cross'}]));"
    pg,errs=page(seed)
    ok('запуск: учебные данные из прошлого обучения убраны',pg.evaluate("!Object.keys(JSON.parse(localStorage.getItem('sob_going')||'{}')).some(k=>+k>=9e8&&+k<9e8+1e3)&&!(JSON.parse(localStorage.getItem('sob_meets')||'[]')).some(m=>m.tut)"))
    pg.fill('#aid','owner@example.test');pg.fill('#apw','secret12');pg.click('#ago');pg.wait_for_timeout(1500)
    ok('вход выполнен',pg.evaluate("document.getElementById('login').classList.contains('off')"))
    # Обучение заменено согласованным 10-шаговым T3 (99zz_tour3.js, утверждено Антоном). Проверки старого 37-шагового TOUR
    # переведены на T3 с тем же смыслом: все шаги без пропусков, двойное нажатие не перескакивает, перезапуск — с начала,
    # учебные данные не уходят в базу. Шага «Я приду» в новом обучении нет — вместо него проверяем, что обучение не
    # отправляет на сервер ни одного действия.
    A=pg.evaluate("T3.filter(s=>!s.guest).map(s=>s.id)")
    def run(pg,mode,stop_at=None):
        ids=[]
        for k in range(80):
            s=pg.evaluate("__T3()")
            if not s:break
            if s['busy']:pg.wait_for_timeout(400);continue
            if stop_at and s['id']==stop_at:return ids
            if not ids or ids[-1]!=s['id']:ids.append(s['id'])
            try:
                if mode=='dbl':pg.dblclick('#t3n',timeout=3000)
                else:pg.click('#t3n',timeout=3000)
            except Exception:pass
            pg.wait_for_timeout(900)
        return ids
    posts.clear()
    pg.evaluate("tourRestart()");pg.wait_for_timeout(1500)
    first=pg.evaluate("__T3()&&__T3().id");ok('перезапуск: начинается с приветствия',first=='hi')
    ids=run(pg,'click')
    miss=[a for a in A if a not in ids];print('   шаги:',ids,'нет:',miss)
    ok('обучение: все шаги по порядку, без пропусков',not miss and [i for i in ids if i in A]==A)
    tut_posts=[p for p in posts if re.search(r'\b9000000\d\d\b',json.dumps(p))]
    ok('учебные данные не отправлены в базу',not tut_posts)
    print('   запросы во время обучения:',[p[0] for p in posts][:12]);ok('обучение не отправляет на сервер ни одного действия',not [p for p in posts if not str(p[0]).startswith(('rpc/my_','rpc/social_counts','rpc/catalog_bbox','rpc/meet_hosts','rpc/notif','rpc/cell_detail','rpc/cells_map'))])   # rpc/cell_detail и rpc/cells_map — только чтение групп (018); rpc/meet_hosts — только чтение имён ведущих при согласии (020)   # это чтение через POST-RPC; запись (таблицы, rpc на изменение) — запрещена
    ok('в памяти телефона нет учебных собраний',pg.evaluate("!(JSON.parse(localStorage.getItem('sob_meets')||'[]')).some(m=>m.tut||m.id>=9e8&&m.id<9e8+1e3)"))
    pg.evaluate("endTour()");pg.wait_for_timeout(600)
    ok('после обучения учебный режим выключен',pg.evaluate("!__TUT&&!document.body.classList.contains('tutmode')&&!document.getElementById('t3')"))
    # двойные нажатия «Далее» не перескакивают через шаги
    pg.evaluate("tourRestart()");pg.wait_for_timeout(1500)
    ids2=run(pg,'dbl')
    miss2=[a for a in A if a not in ids2];print('   двойные нажатия:',ids2,'нет:',miss2)
    ok('двойное нажатие «Далее» не пропускает шаги',not miss2)
    pg.evaluate("endTour()");pg.wait_for_timeout(500)
    # перезапуск посреди обучения → снова всё с начала
    pg.evaluate("tourRestart()");pg.wait_for_timeout(1500);part=run(pg,'click',stop_at='feed')
    pg.evaluate("tourRestart()");pg.wait_for_timeout(1500)
    ok('перезапуск посреди обучения: снова с первого шага',pg.evaluate("__T3()&&__T3().id")=='hi')
    ids3=run(pg,'click');miss3=[a for a in A if a not in ids3];print('   после перезапуска:',ids3,'нет:',miss3)
    ok('после перезапуска показаны все шаги',not miss3)
    pg.evaluate("endTour()");pg.wait_for_timeout(400)
    # меню Ихти
    pg.evaluate("ixMenu()");pg.wait_for_timeout(400);ok('меню Ихти: «Показать всё обучение заново»',pg.query_selector('#ixtour') is not None)
    # бесплатно: нет Pro, нет рекламы, нет магазина
    pg.evaluate("closeSheet&&closeSheet();show('profile')");pg.wait_for_timeout(800);h=pg.inner_html('#s-profile')
    ok('профиль: нет Pro и платных опций','procard' not in h and 'Pro' not in pg.inner_text('#s-profile'))
    pg.evaluate("show('feed')");pg.wait_for_timeout(800);ok('«Сейчас»: нет магазина и рекламы','Магазин' not in pg.inner_text('#s-feed') and 'Реклама' not in pg.inner_text('#s-feed'))
    ok('монетизация выключена',pg.evaluate("typeof isPro==='function'?!isPro():true"))
    print('errors:',errs[:4]);ok('нет ошибок JavaScript',not errs)
    pg.close();b.close()
print('ИТОГО',sum(res.values()),'/',len(res))
