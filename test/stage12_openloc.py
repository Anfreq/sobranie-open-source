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
MEETS+=[{"id":14,"uid":B,"t":"Открытая домашняя молитва","type":"pray","category":"prayer","place_kind":"home","going":2,"lat":54.3301,"lng":10.1302,"area":"Вик","lang":"Русский","host":"Борис","starts_at":iso(now+3*3600e3),"ends_at":iso(now+5*3600e3),"vis":"all","loc_exact":True},{"id":15,"uid":B,"t":"Старая домашняя встреча","type":"home","category":"cell","place_kind":"home","going":1,"lat":54.33,"lng":10.15,"area":"Гаарден","lang":"Русский","host":"Борис","starts_at":iso(now+4*3600e3),"ends_at":iso(now+6*3600e3),"vis":"all"}]
MEETS+=[{"id":200+i,"uid":B,"t":"Тест "+c,"type":"cross","category":c,"place_kind":"church","going":1,"lat":54.30+i*0.004,"lng":10.10+i*0.006,"area":"Киль","lang":"Русский","host":"Борис","starts_at":iso(now+(i+1)*3600e3),"ends_at":iso(now+(i+2)*3600e3),"vis":"all"} for i,c in enumerate(['service', 'cell', 'prayer', 'bible', 'youth', 'worship', 'evangel', 'fellowship', 'charity', 'nature', 'conference', 'family', 'kids', 'other'])]
# после 012 сервер отдаёт loc_exact: открытое кафе без согласия организатора — на карте район, адрес после одобрения
MEETS+=[{"id":16,"uid":B,"t":"Кафе без точного места","type":"book","category":"bible","place_kind":"cafe","going":1,"lat":54.32025,"lng":10.12875,"area":"Вик","lang":"Русский","host":"Борис","starts_at":iso(now+4*3600e3),"ends_at":iso(now+6*3600e3),"vis":"all","loc_exact":False}]
log=[];posts=[];NO012=[False]
def rest(r):
    path=r.request.url.split('/rest/v1/')[1];m=r.request.method;log.append(m+' '+path[:90]);J=lambda d,s=200:r.fulfill(status=s,content_type='application/json',body=json.dumps(d))
    if m in('POST','PATCH'):
        try:posts.append((('PATCH ' if m=='PATCH' else '')+path,json.loads(r.request.post_data or '{}')))
        except:pass
    if path.startswith('rpc/is_mod'):return J(True)
    if path.startswith('rpc/my_role_requests'):return J([{"id":1,"role":"pastor","status":"needs_info","info_request":"Пришли ссылку на сайт церкви","files":[],"created_at":"2026-11-27T10:00:00Z"},{"id":2,"role":"cell_leader","status":"approved","files":[],"created_at":"2026-11-20T10:00:00Z"}])
    if path.startswith('rpc/social_counts'):return J([{"followers":12,"following":7,"meetings":4,"requests":2,"i_follow":None,"follows_me":False}])
    if path.startswith('rpc/mod_list_roles'):return J([{"id":5,"uid":B,"name":"Борис","nick":"boris","role":"pastor","church_name":"Благодать","status":"pending","evidence":"https://blagodat.de/team","files":[B+"/1_letter.pdf"],"note":"Пастор с 2015","rec_church_name":"Благодать","created_at":"2026-11-27T10:00:00Z"}])
    if path.startswith('rpc/mod_review_role'):return J(None)
    if path.startswith('rpc/'):return J([])
    if path.startswith('meet_private?select'):return J([{"addr":"Holtenauer Str. 5, Kiel","lat":54.3301,"lng":10.1302}])
    if path.startswith('cell_private?select'):return J([{"addr":"Feldstr. 10, Kiel","lat":54.3355,"lng":10.1311}])
    if path.startswith('cells') and m=='POST':return J([{"id":77}])
    if path.startswith('meets?select=id,uid'):return J(MEETS)  # контракт: клиент читает явный список колонок (MEET_COLS)
    if path.startswith('rpc/meet_hosts'):return J([{'id':m.get('id'),'host':m.get('host',''),'nick':m.get('nick','')} for m in MEETS])  # имя ведущего — только через RPC
    if path.startswith('meets?select=*'):return J(MEETS)
    if path.startswith('meets?select=place_photo'):return J([{"place_photo":None}])
    if path.startswith('notifications'):return J([{"id":1,"kind":"verification","title":"Нужны дополнительные сведения","body":"Пришли ссылку","ref":"role:1","read":False,"created_at":"2026-11-27T11:00:00Z"}])
    if path.startswith('cells?select=id'):return J([{"id":4,"name":"Моя ячейка","leader":U,"members":3,"access":"open","ckind":"permanent","lang":"Русский","area":"Вик","schedule":[{"d":(time.localtime().tm_wday+2)%7,"t":"19:00","n":"Встреча ячейки"}],"lat":54.335,"lng":10.13},{"id":3,"name":"Ячейка «Свет»","leader":B,"members":5,"access":"closed","ckind":"permanent","lang":"Русский","area":"Гаарден","schedule":[{"d":3,"t":"19:00","n":"Встреча"}],"lat":54.33,"lng":10.15}])
    if path.startswith('profiles_public?select=uid,name,nick,photo,kind,verified&uid=eq.'+B):return J([{"uid":B,"name":"Борис","nick":"boris","kind":"pastor","private":False}])
    if path.startswith('role_verifications?select=role,church_id'):return J([{"role":"pastor","church_id":7}])
    if path.startswith('meet_series') and m=='POST':return J([{"id":5}])
    if NO012[0] and m in('POST','PATCH') and re.search(r'home_addr_ok|loc_exact',r.request.post_data or ''):return J({"message":"Could not find the 'home_addr_ok' column of 'meets' in the schema cache"},400)
    if path.startswith('meets') and m=='POST':
        bd=json.loads(r.request.post_data or '{}');return J([{"id":100+i} for i in range(len(bd))] if isinstance(bd,list) else [{"id":99}])
    if (path.startswith('profiles_public?select=uid,name,nick,photo') and '&or=' in path):return J([{"uid":B,"name":"Борис","nick":"boris"}])
    return J([])
NOMI={'bounded':True,'requests':[]}
def nomi(r):
    u=r.request.url;J=lambda d:r.fulfill(status=200,content_type='application/json',body=json.dumps(d))
    NOMI['requests'].append(u)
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


    AUTH['mode']='good';pg,errs=page("localStorage.setItem('sob_pos','[54.323,10.123]');")
    pg.fill('#aid','owner@example.test');pg.fill('#apw','secret12');pg.click('#ago');pg.wait_for_timeout(2500)
    pg.context.grant_permissions(['geolocation']);pg.context.set_geolocation({'latitude':54.3233,'longitude':10.1228})
    pg.evaluate("meetForm()");pg.wait_for_timeout(500)
    ok('новое собрание: по умолчанию «Открыто всем»',pg.eval_on_selector('#fv','e=>e.value')=='all')
    ok('согласие на точное место: галочка есть и по умолчанию снята', pg.is_visible('#flx') and not pg.is_checked('#flx'))
    ok('без галочки: в форме объяснено, что на карте только район', 'только район' in pg.inner_text('#fvh'))
    pg.fill('#ft','Кафе без точки');pg.select_option('#fp','cafe');pg.fill('#fa','Holtenauer Str 5')
    dl=[];answer=['accept'];pg.on('dialog',lambda d:(dl.append(d.message),getattr(d,answer[0])()));n0=len(posts);pg.click('#fsave');pg.wait_for_timeout(2500)
    mp=[p for p in posts[n0:] if p[0].split('?')[0].split('?')[0]=='meets']
    ok('открытое кафе без галочки: без вопроса, на сервер уходит loc_exact=false', not dl and mp and mp[0][1]['vis']=='all' and mp[0][1].get('loc_exact') is False)
    pg.evaluate("closeSheet();meetDraft=null;meetForm()");pg.wait_for_timeout(400)
    pg.select_option('#fv','approved');ok('закрытое: галочки точного места нет', not pg.is_visible('#flx'))
    pg.select_option('#fv','all');pg.check('#flx')
    ok('открытое дома с галочкой: предупреждение в форме',"увидят все" in pg.inner_text('#fvh'))
    pg.fill('#ft','Домашняя молитва');pg.fill('#fa','Holtenauer Str 5')
    dl.clear();answer[0]='dismiss';n0=len(posts)
    pg.click('#fsave');pg.wait_for_timeout(1200)
    ok('домашний адрес + точное место: спрашиваем подтверждение',dl and 'увидят все' in dl[0])
    ok('без подтверждения — не публикуем',not any(p[0].startswith('meets') for p in posts[n0:]) and 'галочку' in pg.inner_text('#ferr'))
    # Дом может быть открыт участникам с согласия, но его адрес не уходит публичному геокодеру.
    n_geo=len(NOMI['requests']);pg.click('#fpick')
    pg.evaluate("mapGo(54.3301,10.1302,16)")
    pg.wait_for_timeout(2400);pg.click('#pkok')
    dl.clear();answer[0]='accept';n0=len(posts)
    pg.click('#fsave');pg.wait_for_timeout(2500)
    mp=[p for p in posts[n0:] if p[0].split('?')[0].split('?')[0]=='meets'];pp=[p for p in posts[n0:] if p[0]=='meet_private']
    print('   meets body:',mp and {k:mp[0][1].get(k) for k in ('lat','lng','vis','place_kind','loc_exact')})
    ok('с подтверждением — публикуем открытым и передаём согласие (loc_exact)',mp and mp[0][1]['vis']=='all' and mp[0][1].get('loc_exact') is True and 'home_addr_ok' not in mp[0][1])
    ok('точные координаты без смещения (54.3301 / 10.1302)',mp and mp[0][1]['lat']==54.3301 and mp[0][1]['lng']==10.1302)
    ok('точный адрес сохранён',pp and pp[0][1]['addr']=='Holtenauer Str 5' and pp[0][1]['lat']==54.3301)
    ok('дом: выбор точки и сохранение не вызывают публичный геокодер',len(NOMI['requests'])==n_geo)
    pg.evaluate("meetForm()");pg.wait_for_timeout(400);pg.select_option('#fv','approved');pg.fill('#ft','Закрытая ячейка');pg.fill('#fa','Holtenauer Str 5')
    n_geo=len(NOMI['requests']);n0=len(posts);pg.click('#fsave');pg.wait_for_timeout(2400)
    ok('закрытое место без точки: адрес не отправлен, форма просит выбрать точку',
       len(NOMI['requests'])==n_geo and not any(p[0].split('?')[0].split('?')[0]=='meets' for p in posts[n0:]) and 'точку' in pg.evaluate("document.getElementById('ferr')?.textContent||''"))
    if not pg.query_selector('#fpick'):pg.evaluate("meetForm()")
    pg.select_option('#fv','approved');pg.fill('#ft','Закрытая ячейка');pg.fill('#fa','Holtenauer Str 5')
    pg.click('#fpick');pg.evaluate("mapGo(54.3301,10.1302,16)");pg.wait_for_timeout(1200);pg.click('#pkok')
    dl.clear();n0=len(posts);pg.click('#fsave');pg.wait_for_timeout(2500)
    mp=[p for p in posts[n0:] if p[0].split('?')[0].split('?')[0]=='meets']
    ok('закрытое (выбор организатора): без лишнего вопроса, клиент тоже без сдвига',not dl and mp and mp[0][1]['vis']=='approved' and mp[0][1]['lat']==54.3301)
    ok('закрытое место не геокодируется и при выборе точки',len(NOMI['requests'])==n_geo)
    pg.evaluate("openMeet(meets.find(m=>m.sid===14).id)");pg.wait_for_timeout(1500)
    if pg.query_selector('#tripme'):pg.click('#tripme');pg.wait_for_timeout(1200)
    t=pg.evaluate("(document.getElementById('trip')||{}).innerText||''");a=pg.evaluate("(document.getElementById('maddr')||{}).innerText||''")
    print('   адрес:',a.replace('\n',' | '));print('   маршрут:',t.replace('\n',' | ')[:120])
    ok('открытое собрание дома: точный адрес виден всем',"Holtenauer" in a and "виден всем" in a)
    rg=pg.evaluate("(document.querySelector('#trip [data-rtgo]')||{dataset:{}}).dataset.rtgo||''")
    ok('открытое собрание дома: маршрут прямо к месту (не до района)','маршрут на карте' in t and rg=='54.3301,10.1302' and 'после одобрения' not in t)
    pg.evaluate("closeSheet()");pg.wait_for_timeout(300)
    pg.evaluate("openMeet(meets.find(m=>m.sid===12).id)");pg.wait_for_timeout(1200)
    ok('закрытое собрание: адрес только после одобрения',"после одобрения" in pg.evaluate("(document.getElementById('maddr')||{}).innerText||''"))
    pg.evaluate("closeSheet()");pg.wait_for_timeout(300)
    pg.evaluate("openMeet(meets.find(m=>m.sid===15).id)");pg.wait_for_timeout(1200)
    ok('старое домашнее «для всех» без согласия — остаётся закрытым',"после одобрения" in pg.evaluate("(document.getElementById('maddr')||{}).innerText||''"))
    pg.evaluate("closeSheet()");pg.wait_for_timeout(300)
    pg.evaluate("openMeet(meets.find(m=>m.sid===16).id)");pg.wait_for_timeout(1200)
    ok('открытое кафе без согласия (loc_exact=false) — адрес после одобрения',"после одобрения" in pg.evaluate("(document.getElementById('maddr')||{}).innerText||''"))
    pg.evaluate("closeSheet()");pg.wait_for_timeout(300)
    pg.evaluate("editMeet(meets.find(m=>m.sid===12),'one')");pg.wait_for_timeout(1200)
    ok('изменение собрания: можно сделать открытым',pg.query_selector('#evis') is not None)
    ok('изменение закрытого: галочка точного места скрыта', not pg.is_visible('#elx'))
    old_address=pg.input_value('#ea2');n_geo=len(NOMI['requests']);n0=len(posts)
    pg.fill('#ea2','Вымышленный закрытый адрес 91')
    pg.click('#esave');pg.wait_for_timeout(800)
    ok('правка закрытого адреса без точки не отправляет запросов',len(NOMI['requests'])==n_geo and
       not any(p[0].startswith('PATCH meets') for p in posts[n0:]) and 'точку' in pg.inner_text('#eerr'))
    pg.click('#epick');pg.evaluate("mapGo(54.3301,10.1302,16)");pg.wait_for_timeout(1200);pg.click('#pkok')
    pg.wait_for_selector('#ea2')
    ok('правка закрытого места сохраняет черновик без геокодирования',
       pg.input_value('#ea2')=='Вымышленный закрытый адрес 91' and len(NOMI['requests'])==n_geo)
    pg.fill('#ea2',old_address)
    pg.select_option('#evis','all');ok('выбрали «Открыто всем» — появилась галочка, снята', pg.is_visible('#elx') and not pg.is_checked('#elx'))
    pg.check('#elx');dl.clear();n0=len(log);pg.click('#esave');pg.wait_for_timeout(2000)
    pt=[x for x in log[n0:] if x.startswith('PATCH meets?id=eq.12')];pb=[p[1] for p in posts if p[0].startswith('PATCH meets?id=eq.12')]
    ok('открыть домашнее собрание — только после подтверждения',dl and 'увидят все' in dl[0] and pt)
    ok('при открытии домашнего на сервер уходит согласие и точная точка',pb and pb[-1].get('vis')=='all' and pb[-1].get('loc_exact') is True and pb[-1].get('lat')==54.3301)
    pg.evaluate("closeSheet()");pg.wait_for_timeout(300)
    pg.evaluate("editMeet(meets.find(m=>m.sid===14),'one')");pg.wait_for_timeout(1200)
    ok('изменение открытого с точным местом: галочка стоит', pg.is_checked('#elx'))
    pg.uncheck('#elx');dl.clear();n0=len(posts);pg.click('#esave');pg.wait_for_timeout(2000)
    pb=[p[1] for p in posts[n0:] if p[0].startswith('PATCH meets?id=eq.14')]
    ok('сняли галочку — без вопроса, на сервер уходит loc_exact=false', not dl and pb and pb[-1].get('loc_exact') is False and 'vis' not in pb[-1])
    pg.evaluate("closeSheet()");pg.wait_for_timeout(300)
    pg.evaluate("editCell(null)");pg.wait_for_timeout(500)
    ok('новая ячейка: по умолчанию открытая, есть поле адреса',pg.eval_on_selector('#cac','e=>e.value')=='open' and pg.query_selector('#cad'))
    pg.fill('#cnm','Ячейка Вик');pg.fill('#cad','Holtenauer Str 5');n_geo=len(NOMI['requests'])
    pg.click('#cpick');pg.evaluate("mapGo(54.3301,10.1302,16)");pg.wait_for_timeout(1200);pg.click('#pkok')
    dl.clear();n0=len(posts);pg.click('#cgo');pg.wait_for_timeout(2500)
    cp=[p for p in posts[n0:] if p[0].split('?')[0]=='cells'];cv=[p for p in posts[n0:] if p[0].startswith('cell_private')]
    print('   cells body:',cp and {k:cp[0][1].get(k) for k in ('lat','lng','access')})
    ok('открытая ячейка с адресом: спрашиваем подтверждение',dl and 'увидят все' in dl[0])
    ok('ячейка: точные координаты без смещения',cp and cp[0][1]['lat']==54.3301 and cp[0][1]['lng']==10.1302)
    ok('ячейка: согласие лидера на точную точку уходит на сервер (loc_exact)',cp and cp[0][1].get('loc_exact') is True)
    ok('ячейка: точный адрес сохранён в cell_private',cv and cv[0][1]['addr']=='Holtenauer Str 5')
    ok('организатор ячейки подтверждает точку без передачи публичному геокодеру',len(NOMI['requests'])==n_geo)
    pg.evaluate("closeSheet()");pg.wait_for_timeout(300)
    pg.evaluate("openCell(4)");pg.wait_for_timeout(1800)
    if pg.query_selector('#tripme'):pg.click('#tripme');pg.wait_for_timeout(1000)
    a=pg.evaluate("(document.getElementById('maddr')||{}).innerText||''");t=pg.evaluate("(document.getElementById('trip')||{}).innerText||''")
    ok('открытая ячейка: адрес, расстояние и маршрут','Feldstr' in a and 'маршрут на карте' in t and '≈' in t)
    ok('«Моё местоположение»: сначала точный GPS, без округления',"enableHighAccuracy:true,timeout:15000" in pg.evaluate("getPos.toString()").replace(' ',''))
    NO012[0]=True;pg.evaluate("closeSheet();meetDraft=null;meetForm()");pg.wait_for_timeout(400);pg.fill('#ft','Без миграции');pg.select_option('#fp','cafe');pg.fill('#fa','Holtenauer Str 5')
    n0=len(posts);pg.click('#fsave');pg.wait_for_timeout(2500);NO012[0]=False
    mp=[p for p in posts[n0:] if p[0].split('?')[0].split('?')[0]=='meets']
    ok('если на сервере ещё нет 012 — собрание всё равно создаётся (повтор без полей согласия)',len(mp)==2 and 'loc_exact' not in mp[1][1] and pg.query_selector('#sheet.on') is None)
    print('errors',errs[:3]);ok('нет ошибок JavaScript',not errs)
    b.close()
print('ИТОГО',sum(res.values()),'/',len(res))
