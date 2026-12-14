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
log=[];posts=[];NET={'delay':0}
def rest(r):
    if NET['delay']:time.sleep(NET['delay'])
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
with sync_playwright() as p:
    b=p.chromium.launch()
    UA='Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/131.0 Mobile/15E148 Safari/604.1'
    def page(init,hashes=True,voices="['Milena','Yuri']"):
        ctx=b.new_context(viewport={'width':390,'height':664},user_agent=UA,is_mobile=True,has_touch=True,device_scale_factor=2)
        pg=ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)));pg._ctx=ctx
        pg.route('**/maplibre-gl.js',lambda r:r.fulfill(status=200,content_type='application/javascript',body=ML))
        pg.route(re.compile(r'.*(leaflet(\.min)?\.js|\.css)$'),lambda r:r.fulfill(status=200,body=''))
        pg.route('**/rest/v1/**',rest);pg.route('**/auth/v1/**',auth);pg.route('**/storage/v1/**',lambda r:r.fulfill(status=200,body='{}'))
        pg.route(re.compile(r'https://(fonts|tiles|nominatim).*'),lambda r:r.fulfill(status=200,body='[]'))
        pg.add_init_script("localStorage.setItem('sob_lang','\"ru\"');localStorage.setItem('sob_tour2_owner@example.test','true');localStorage.setItem('sob_privOk',JSON.stringify('owner@example.test'));"+init)
        # голос: записываем, что и как играет; системные голоса — по параметру
        pg.add_init_script("""(()=>{window.__plays=[];const P=HTMLMediaElement.prototype;P.play=function(){__plays.push(String(this.src).slice(0,60));return Promise.resolve()};P.pause=function(){};
          const vs=%s.map((n,i)=>({name:n,lang:'ru-RU',default:i==0}));window.__said=[];
          Object.defineProperty(window,'speechSynthesis',{value:{getVoices:()=>vs,speak:u=>__said.push([u.voice?u.voice.name:'DEFAULT',(u.text||'').slice(0,20)]),cancel:()=>{},speaking:false,addEventListener:()=>{},pause:()=>{},resume:()=>{}},configurable:true});
          window.SpeechSynthesisUtterance=function(t){this.text=t;this.voice=null};})();""" % voices)
        pg.goto('http://127.0.0.1:8765/sobranie.html');pg.wait_for_timeout(1800)
        if hashes:pg.evaluate("window.IXV=Object.fromEntries(T3.map(s=>[s.id,(s=>{let h=5381;for(const ch of String(s))h=((h<<5)+h+ch.codePointAt(0))>>>0;return h.toString(36)})(s.t)]))")
        return pg,errs
    # ===== Устойчивость: ошибки JS, утечки памяти, дубли обработчиков, бесконечные запросы, медленная сеть, обрыв и восстановление =====
    AUTH['mode']='good';pg,errs=page("",hashes=False)
    reqs=[];pg.on('request',lambda r:reqs.append((time.time(),r.url)))
    cerr=[];pg.on('console',lambda m:cerr.append(m.text) if m.type=='error' else None)
    pg.fill('#aid','owner@example.test');pg.fill('#apw','secret12');pg.click('#ago');pg.wait_for_timeout(2500)
    pg.evaluate("typeof t3End==='function'&&t3End(true)")
    cdp=pg._ctx.new_cdp_session(pg);cdp.send('Performance.enable')
    def heap():
        cdp.send('HeapProfiler.collectGarbage');m={x['name']:x['value'] for x in cdp.send('Performance.getMetrics')['metrics']};return m['JSHeapUsedSize'],m['Nodes'],m['JSEventListeners']
    # прогрев: каждый экран и окно по разу
    CYCLE="""(async()=>{const w=ms=>new Promise(r=>setTimeout(r,ms));for(const s of ['feed','chats','profile','map']){show(s);await w(120)}
      openHelp();await w(150);closeSheet();await w(120);if(typeof pfMenuOpen==='function'){show('profile');await w(80);pfMenuOpen();await w(120);pfMenuClose();await w(80)}
      const m=meets.find(x=>!x.tut);if(m){openMeet(m.id);await w(200);closeSheet();await w(120)}show('map');await w(100)})()"""
    pg.evaluate(CYCLE);pg.wait_for_timeout(1500)
    h0=heap()
    for k in range(15):pg.evaluate(CYCLE);pg.wait_for_timeout(1300)
    pg.wait_for_timeout(800);h1=heap()
    print('   память/узлы/обработчики: до',h0,'после 15 циклов',h1)
    ok('память: после 15 кругов по экранам рост JS-памяти < 40%',h1[0]<h0[0]*1.4)
    ok('DOM-узлы не накапливаются (рост < 25%)',h1[1]<h0[1]*1.25)
    ok('обработчики событий не накапливаются (рост < 25%)',h1[2]<h0[2]*1.25)
    # дубли обработчиков: окно Ихти открыто 6 раз → один вопрос = ровно один запрос
    api=[]
    pg.route('**/api/ihti',lambda r:(api.append(r.request.method),r.fulfill(status=200,content_type='application/json',body='{"say":"ок","actions":[],"model":"t"}' if r.request.method=='POST' else '{"ok":true,"models":["t"]}')))
    for k in range(6):pg.evaluate("openHelp()");pg.wait_for_timeout(250);pg.evaluate("closeSheet()");pg.wait_for_timeout(250)
    pg.evaluate("openHelp()");pg.wait_for_timeout(500);api.clear()
    pg.fill('#ixq','Привет');pg.press('#ixq','Enter');pg.wait_for_timeout(1500)
    ok('один вопрос Ихти после 7 открытий окна = ровно 1 запрос',api.count('POST')==1)
    ok('одно поле вопроса в окне (без дублей)',pg.evaluate("document.querySelectorAll('#ixai').length")==1)
    pg.evaluate("closeSheet()")
    # нет бесконечных запросов: 40 секунд без действий
    pg.wait_for_timeout(1000);t0=time.time();n0=len(reqs);pg.wait_for_timeout(40000)
    idle=[u for t,u in reqs[n0:]];per=len(idle)
    print('   запросов за 40 с простоя:',per,[u.split('/rest/v1/')[-1][:40] if '/rest/' in u else u[:50] for u in idle][:8])
    ok('в простое нет потока запросов (≤ 12 за 40 с)',per<=12)
    # медленная сеть: сервер отвечает через 3 с — интерфейс не зависает, ошибок нет
    NET['delay']=3;e0=len(errs)
    # время меряем внутри страницы: обработчик задержки в Python блокирует сам Playwright, это не задержка приложения
    dt=pg.evaluate("(()=>{const t=performance.now();show('feed');return (performance.now()-t)/1000})()");pg.wait_for_timeout(500)
    ok('медленная сеть: переход между экранами не ждёт сервер (< 1 с)',dt<1)
    pg.evaluate("show('profile')");pg.wait_for_timeout(4500);pg.evaluate("show('map')");pg.wait_for_timeout(500)
    ok('медленная сеть: без ошибок JavaScript',len(errs)==e0)
    NET['delay']=0
    # обрыв связи
    pg._ctx.set_offline(True);pg.wait_for_timeout(300);e0=len(errs)
    pg.evaluate("show('feed')");pg.wait_for_timeout(1200);pg.evaluate("show('chats')");pg.wait_for_timeout(1200);pg.evaluate("show('map')");pg.wait_for_timeout(600)
    pg.fill('#msearch','Kiel');pg.wait_for_timeout(2500)
    ok('без сети: экраны открываются, ошибок JavaScript нет',len(errs)==e0)
    st=pg.inner_text('#sres') if pg.query_selector('#sres') else ''
    ok('без сети: поиск показывает понятный ответ, а не зависает',('недоступн' in st) or ('Искать везде' in st) or ('Ничего не нашли' in st) or ('Ищу' not in st))
    pg._ctx.set_offline(False);pg.wait_for_timeout(800)
    # восстановление: после возврата сети данные снова грузятся
    n1=len(reqs);pg.evaluate("window.dispatchEvent(new Event('online'))");pg.evaluate("show('feed')");pg.wait_for_timeout(2500)
    ok('после восстановления связи приложение снова обращается к серверу',len(reqs)>n1)
    ok('после восстановления — без ошибок JavaScript',len(errs)==e0)
    print('   errors',errs[:3],'console',cerr[:3]);ok('за весь прогон нет ошибок JavaScript',not errs)
    b.close()
print('ИТОГО',sum(res.values()),'/',len(res))
