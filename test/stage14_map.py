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
ML="window.__C={lat:54.33,lng:10.14};window.__mv=[];window.maplibregl={Map:function(){this.on=(e,f)=>{if(e==='load')setTimeout(f,10)};this.once=()=>{};this.remove=()=>{};this.getCenter=()=>({lat:__C.lat,lng:__C.lng});this.flyTo=o=>{__C={lat:o.center[1],lng:o.center[0]};__mv.forEach(f=>f())};this.off=()=>{};this.on=(e,f)=>{if(e==='load')setTimeout(f,10);if(e==='moveend')__mv.push(f)};this.getZoom=()=>12;this.setStyle=()=>{};this.getStyle=()=>({layers:[]});this.addLayer=()=>{};this.getLayer=()=>null;this.fitBounds=(b)=>{window.__fit=b};window.__ML=this;this.__src={};this.__lay={};this.isStyleLoaded=()=>true;this.getSource=id=>this.__src[id]?{setData:d=>{this.__src[id].data=d}}:undefined;this.addSource=(id,o)=>{this.__src[id]=o};this.removeSource=id=>{delete this.__src[id]};this.getLayer=id=>this.__lay[id];this.removeLayer=id=>{delete this.__lay[id]};this.addLayer=(l)=>{this.__lay[l.id]=l};this.setLayoutProperty=()=>{};this.setPaintProperty=()=>{};this.setTerrain=t=>{window.__terrain=t};this.easeTo=()=>{};this.getStyle=()=>({layers:[{id:'water',type:'fill'},{id:'label',type:'symbol'}]})},Marker:function(o){this.el=o.element;this.el.style.position='absolute';this.setLngLat=p=>{this.el.style.left=(201+(p[0]-__C.lng)*2400)+'px';this.el.style.top=(437-(p[1]-__C.lat)*4000)+'px';return this};this.addTo=()=>{document.getElementById('map').appendChild(this.el);return this};this.remove=()=>this.el.remove()},LngLatBounds:function(){this.extend=()=>this}};"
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
    if path.startswith('rpc/my_role_requests'):return J([{"id":1,"role":"pastor","status":"needs_info","info_request":"Пришли ссылку на сайт церкви","files":[],"created_at":"2026-11-27T10:00:00Z"},{"id":2,"role":"cell_leader","status":"approved","files":[],"created_at":"2026-11-20T10:00:00Z"}])
    if path.startswith('rpc/social_counts'):return J([{"followers":12,"following":7,"meetings":4,"requests":2,"i_follow":None,"follows_me":False}])
    if path.startswith('rpc/mod_list_roles'):return J([{"id":5,"uid":B,"name":"Борис","nick":"boris","role":"pastor","church_name":"Благодать","status":"pending","evidence":"https://blagodat.de/team","files":[B+"/1_letter.pdf"],"note":"Пастор с 2015","rec_church_name":"Благодать","created_at":"2026-11-27T10:00:00Z"}])
    if path.startswith('rpc/mod_review_role'):return J(None)
    if path.startswith('rpc/'):return J([])
    if path.startswith('church_catalog?select=id,name'):return J([{"id":501,"name":"Евангелическая церковь Берлина","denomination":"evangelical","lat":52.52,"lng":13.40,"street":"Unter den Linden","housenumber":"1","city":"Berlin"}] if 'Berlin' in r.request.url or '%D0%91%D0%B5%D1%80' in r.request.url else [])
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
        pg.goto('http://127.0.0.1:8765/sobranie.html');pg.wait_for_timeout(1800);return pg,errs


    import time as T
    EXT=[]
    def ext(r):
        u=r.request.url;EXT.append((T.time(),u));J=lambda d:r.fulfill(status=200,content_type='application/json',body=json.dumps(d),headers={'Access-Control-Allow-Origin':'*'})
        if 'photon' in u:return J({"features":[{"geometry":{"coordinates":[13.405,52.52]},"properties":{"name":"Берлин","type":"city","country":"Германия","osm_key":"place","osm_value":"city","extent":[13.08,52.67,13.76,52.33]}},{"geometry":{"coordinates":[13.41,52.51]},"properties":{"name":"Berliner Dom","type":"house","city":"Berlin","country":"Германия","osm_key":"amenity","osm_value":"place_of_worship"}}]})
        if 'nominatim' in u and '/search' in u and 'Holtenauer' not in u and 'Os%201' not in u:return J([{"lat":"-33.86","lon":"151.21","name":"Sydney","display_name":"Sydney, New South Wales, Australia","category":"place","type":"city","addresstype":"city","boundingbox":["-34.1","-33.5","150.5","151.4"]}])
        if 'routing.openstreetmap.de' in u:return J({"routes":[{"distance":1840.5,"duration":1320,"geometry":{"type":"LineString","coordinates":[[10.123,54.323],[10.125,54.321],[10.13,54.32]]}}]})
        return r.continue_()
    AUTH['mode']='good';pg,errs=page("Object.defineProperty(navigator,'hardwareConcurrency',{get:()=>8});localStorage.setItem('sob_notifs',JSON.stringify([{id:1,kind:'verification',title:'Тест',body:'',read:false,created_at:'2026-11-27T11:00:00Z'}]));localStorage.setItem('sob_pos','[54.323,10.123]');")
    print('   early errs',errs[:3],pg.evaluate("document.body.innerText.slice(0,200)"))
    pg.route(re.compile(r'https://(photon\.komoot\.io|nominatim\.openstreetmap\.org/search|routing\.openstreetmap\.de).*'),ext)
    pg.fill('#aid','owner@example.test');pg.fill('#apw','secret12');pg.click('#ago');pg.wait_for_timeout(2500)
    pg.context.grant_permissions(['geolocation']);pg.context.set_geolocation({'latitude':54.3233,'longitude':10.1228})
    pg.evaluate("show('map')");pg.wait_for_timeout(500)
    # --- колокольчик
    vis=lambda: pg.evaluate("(()=>{const b=document.getElementById('bell');if(!b)return false;const r=b.getBoundingClientRect();return getComputedStyle(b).display!=='none'&&r.width>0})()")
    ok('колокольчика нет на карте',not vis())
    pg.evaluate("show('feed')");pg.wait_for_timeout(500);ok('колокольчика нет в «Сейчас»',not vis())
    pg.evaluate("show('chats')");pg.wait_for_timeout(500);ok('колокольчика нет в «Чатах»',not vis())
    pg.evaluate("show('profile')");pg.wait_for_timeout(1200)
    ok('колокольчик в профиле справа вверху, рядом с поиском',vis() and pg.evaluate("document.getElementById('bell').closest('.pf-top')!==null") and pg.query_selector('#bell').bounding_box()['x']>pg.query_selector('#pfsearch').bounding_box()['x'])
    print('   bell',pg.evaluate("[document.getElementById('bell').innerHTML.slice(0,120),navigator.hardwareConcurrency,navigator.deviceMemory,localStorage.getItem('sob_map3d')]"))
    ok('колокольчик: счётчик непрочитанных',pg.evaluate("!!document.querySelector('.pf-top #bell .dot')"))
    pg.click('.pf-top #bell');pg.wait_for_timeout(800);ok('колокольчик открывает уведомления',"Уведомления" in pg.inner_text('#sheet'))
    pg.evaluate("closeSheet();show('map')");pg.wait_for_timeout(600)
    # --- поиск
    n0=len(EXT);pg.click('#msearch')
    for t in ['Бе','Бер','Берл','Берли','Берлин']:pg.fill('#msearch',t);pg.wait_for_timeout(80)
    pg.wait_for_timeout(1500);ph=[u for _,u in EXT[n0:] if 'photon' in u and 'lat=' in u]
    print('   photon:',ph[:2]);ok('подсказки при вводе: один запрос после паузы (debounce)',len(ph)==1)
    ok('поиск по всему миру с приоритетом рядом (lat/lon центра карты, округлено)','lat=54.3' in ph[0] and 'lon=10.1' in ph[0] if ph else False)
    t=pg.inner_text('#sres');print('   результат:',t.replace('\n',' | ')[:200])
    ok('результаты: церкви из нашего каталога',"церкви из каталога" in t.lower() and "Евангелическая церковь Берлина" in t)
    ok('результаты: места по всему миру (город, церковь OSM)',"места по всему миру" in t.lower() and "Берлин" in t and "Berliner Dom" in t)
    ok('видна атрибуция OpenStreetMap / Photon',"OpenStreetMap" in t and "Photon" in t)
    pg.fill('#msearch','');pg.wait_for_timeout(100);n1=len(EXT);pg.fill('#msearch','Берлин');pg.wait_for_timeout(1200)
    ok('кэш: повторный запрос не идёт в сеть',not [u for _,u in EXT[n1:] if 'photon' in u])
    pg.fill('#msearch','Бе');pg.wait_for_timeout(700);ok('меньше 3 символов — внешний поиск не вызывается',not [u for _,u in EXT[n1:] if 'photon' in u])
    pg.fill('#msearch','Paris');pg.wait_for_timeout(600);pg.fill('#msearch','Pariss');pg.wait_for_timeout(2500)
    ts=[tt for tt,u in EXT if 'photon' in u];ok('не чаще 1 запроса в секунду к Photon',all(b-a>=0.98 for a,b in zip(ts,ts[1:])))
    n2=len(EXT);pg.fill('#msearch','Сидней');pg.wait_for_timeout(100);pg.press('#msearch','Enter');pg.wait_for_timeout(2500)
    nm=[u for _,u in EXT[n2:] if 'nominatim' in u];print('   nominatim:',nm[:1])
    ok('Nominatim — только по Enter («Искать везде»), с языком пользователя',len(nm)==1 and 'accept-language=ru' in nm[0])
    ok('найден город на другом континенте',"Sydney" in pg.inner_text('#sres'))
    pg.fill('#msearch','Берлин');pg.wait_for_timeout(1200)
    pg.click('#sres [data-sr]');pg.wait_for_timeout(800)
    ok('выбор города — карта летит туда (fitBounds по границам)',pg.evaluate("!!window.__fit") or abs(pg.evaluate("__C.lat")-52.52)<0.2)
    # --- рельеф
    # 04.12.2026: рельеф включается в режиме «3D-город» (меню вида карты вместо кнопки 2D/3D); здесь — на подменённой карте
    pg.evaluate("__mapx.apply('city',false)");tr=pg.evaluate("window.__terrain");print('   terrain:',tr)
    ok('3D-рельеф: AWS Terrain Tiles (terrarium) с атрибуцией',tr and tr.get('source')=='dem' and pg.evaluate("__ML.__src.dem&&__ML.__src.dem.encoding==='terrarium'&&/Tilezen/.test(__ML.__src.dem.attribution)"))
    pg.evaluate("try{__mapx.apply('flat',false)}catch(e){map3d=false;applyTerrain()}");pg.wait_for_timeout(300);ok('в 2D рельеф выключается',pg.evaluate("window.__terrain")==None)
    # --- маршрут
    pg.evaluate("openMeet(meets.find(m=>m.srv&&m.cat==='prayer').id)");pg.wait_for_timeout(1300)
    if pg.query_selector('#tripme'):pg.click('#tripme');pg.wait_for_timeout(1200)
    # с 03.12.2026 (просьба Антона): одна кнопка «Маршрут» — линия на нашей карте, без Карт телефона и без «Навигации»
    ok('в карточке: кнопка «Маршрут» на нашу карту, без ссылок в Карты телефона',pg.query_selector('#trip [data-rtgo]') and 'маршрут на карте' in pg.inner_text('#trip') and pg.evaluate("[...document.querySelectorAll('#trip a[href*=maps]')].every(a=>a.innerText.trim()==='Открыть в Google Картах')"))
    pg.context.grant_permissions(['geolocation']);pg.context.set_geolocation({'latitude':54.323,'longitude':10.123})
    n3=len(EXT);pg.click('#trip [data-rtgo]');pg.wait_for_timeout(2500)
    rq=[u for _,u in EXT[n3:] if 'routing' in u];print('   osrm:',rq[:1])
    ok('маршрут строится через FOSSGIS OSRM (пешком, долгота,широта)',rq and 'routed-foot' in rq[0] and '10.12' in rq[0].split('/foot/')[1].split(',')[0])
    ok('линия маршрута на карте',pg.evaluate("!!(__ML.__src.route&&__ML.__lay['route-line'])"))
    bar=pg.inner_text('#rtbar') if pg.query_selector('#rtbar') else '';print('   панель:',bar.replace('\n',' | '))
    ok('панель: расстояние, время, переключатель способа; без перехода в другие приложения','1,8 км' in bar and '22 мин' in bar and pg.query_selector('#rtmode') and pg.query_selector('#rtbar a') is None)
    pg.click('#rtx');pg.wait_for_timeout(300);ok('маршрут убирается',not pg.evaluate("!!__ML.__src.route") and pg.query_selector('#rtbar') is None)
    print('errors',errs[:3]);ok('нет ошибок JavaScript',not errs)
    pg2,e2=page("Object.defineProperty(navigator,'deviceMemory',{get:()=>2});localStorage.setItem('sob_pos','[54.323,10.123]');")
    pg2.evaluate("applyTerrain()");ok('слабый телефон: рельеф не включается (плавность)',pg2.evaluate("window.__terrain")==None)
    b.close()
print('ИТОГО',sum(res.values()),'/',len(res))
