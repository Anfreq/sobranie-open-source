"""Тёмная тема: читаемость листов и карточек (ошибка 02.12.2026: правила «.dark …» не работали — класс .dark нигде
не ставился; в тёмной теме лист «Новое собрание» был белым, заголовок светлым — не читался)."""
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


    CONTRAST=r"""(sel)=>{const el=document.querySelector(sel);if(!el)return null;
      const rgb=s=>{const m=s.match(/[\d.]+/g);return m?m.map(Number):null};
      const lum=([r,g,b])=>{const f=v=>{v/=255;return v<=.03928?v/12.92:Math.pow((v+.055)/1.055,2.4)};return .2126*f(r)+.7152*f(g)+.0722*f(b)};
      let n=el,bg=null;while(n&&n.nodeType===1){const c=rgb(getComputedStyle(n).backgroundColor);if(c&&(c[3]===undefined||c[3]>.5)){bg=c;break}n=n.parentElement}
      bg=bg||[255,255,255];const fg=rgb(getComputedStyle(el).color);const a=lum(fg),b=lum(bg);return Math.round(100*(Math.max(a,b)+.05)/(Math.min(a,b)+.05))/100}"""
    for theme in ['dark','light']:
        AUTH['mode']='good';pg,errs=page("localStorage.setItem('sob_pos','[54.323,10.123]');",theme)
        pg.fill('#aid','owner@example.test');pg.fill('#apw','secret12');pg.click('#ago');pg.wait_for_timeout(2800)
        dead=pg.evaluate(r"""(()=>{let n=0;const walk=rs=>{for(const r of rs){if(r.cssRules)walk(r.cssRules);if(r.selectorText&&/(^|[\s,])\.dark\b/.test(r.selectorText))n++}};for(const ss of document.styleSheets){try{walk(ss.cssRules)}catch(e){}}return document.querySelector('.dark')?0:n})()""")
        if theme=='dark':ok('нет «мёртвых» правил тёмной темы (.dark без класса на странице)',dead==0)
        res_t={}
        for name,js,sel in [('лист «Новое собрание»',"meetForm()",'#sheet h2'),('лист «Новая ячейка»',"closeSheet();editCell(null)",'#sheet h2'),('карточка собрания',"closeSheet();openMeet(meets.find(m=>m.sid===11).id)",'#sheet h2')]:
            pg.evaluate(js);pg.wait_for_timeout(900)
            bg=pg.evaluate("getComputedStyle(document.getElementById('sheet')).backgroundColor");c=pg.evaluate(CONTRAST,sel)
            print(f'   {theme}: {name}: фон {bg}, контраст заголовка {c}')
            ok(f'{theme}: {name} — заголовок читается (контраст ≥ 4.5)',c and c>=4.5)
            if theme=='dark':
                lumbg=pg.evaluate("(()=>{const m=getComputedStyle(document.getElementById('sheet')).backgroundColor.match(/[\\d.]+/g).map(Number);return (m[0]+m[1]+m[2])/3})()")
                ok(f'dark: {name} — тёмный фон листа',lumbg<80)
        pg.evaluate("closeSheet();meetForm()");pg.wait_for_timeout(700)
        c=pg.evaluate(CONTRAST,'#sheet label');ok(f'{theme}: подписи полей формы читаются (≥ 4.5)',c and c>=4.5)
        pg.evaluate("closeSheet();show('profile')");pg.wait_for_timeout(1200)
        cut=pg.evaluate("[...document.querySelectorAll('#awards .badge')].filter(b=>b.scrollWidth>b.clientWidth+1||b.scrollHeight>b.clientHeight+1).map(b=>b.textContent)")
        n=pg.evaluate("document.querySelectorAll('#awards .badge').length");print(f'   {theme}: наград {n}, обрезано: {cut}')
        ok(f'{theme}: «Плоды служения» — надписи наград не обрезаны',n>0 and not cut)
        print(theme,'errors',errs[:3]);ok(f'{theme}: нет ошибок JavaScript',not errs)
    b.close()
print('ИТОГО',sum(res.values()),'/',len(res));sys.exit(0 if all(res.values()) else 1)
