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
with sync_playwright() as p:
    b=p.chromium.launch()
    UA='Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/131.0 Mobile/15E148 Safari/604.1'
    def page(init,hashes=True,voices="['Milena','Yuri']"):
        ctx=b.new_context(viewport={'width':390,'height':664},user_agent=UA,is_mobile=True,has_touch=True,device_scale_factor=2)
        pg=ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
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
    # Регрессия CI WebKit 01.12.2026: при редких кадрах подсветка обучения отставала от кнопки на 40–370 px,
    # а кнопка «Попросить молитву» оставалась за экраном. Здесь кадры принудительно редкие (4 в секунду).
    # редкие кадры: requestAnimationFrame срабатывает раз в 250 мс; cancelAnimationFrame работает как настоящий
    SLOW="(()=>{let n=0;const m=new Map();window.requestAnimationFrame=f=>{const id=++n;m.set(id,setTimeout(()=>{m.delete(id);f(performance.now())},250));return id};window.cancelAnimationFrame=id=>{clearTimeout(m.get(id));m.delete(id)}})();"
    for who in ('acc','guest'):
        AUTH['mode']='good';pg,errs=page(SLOW,hashes=False)
        if who=='acc':pg.fill('#aid','owner@example.test');pg.fill('#apw','secret12');pg.click('#ago')
        else:pg.click('#lguest')
        pg.wait_for_timeout(2500)
        # «Сейчас» длинный: добавим высоты, чтобы кнопка молитвы точно была ниже экрана
        pg.evaluate("t3Start()");pg.wait_for_timeout(1500)
        bad=[];seen=[]
        for k in range(40):
            st=pg.evaluate("__T3()")
            if not st:break
            if st['busy']:pg.wait_for_timeout(300);continue
            if st['id'] in seen:pg.click('#t3n');pg.wait_for_timeout(600);continue
            seen.append(st['id']);pg.wait_for_timeout(900)
            if st['id'] in ('prof','profg'):   # профиль перерисовался (догрузились данные) — подсветка должна найти новый элемент
                pg.evaluate("drawProfile()");pg.wait_for_timeout(900)
            if st['id']=='feed':pg.evaluate("(()=>{const f=document.getElementById('s-feed');const d=document.createElement('div');d.style.height='1600px';d.id='__pad';const p=document.getElementById('padd');(p?p.parentElement:f).before(d)})()")
            r=pg.evaluate("""(()=>{const s=__T3();const st=T3.find(x=>x.id===s.id);if(st.pin||st.center||!st.sel)return null;const vh=innerHeight;
              const el=[...document.querySelectorAll(st.sel)].find(e=>e.getBoundingClientRect().width>0);if(!el)return null;const a=el.getBoundingClientRect(),h=document.querySelector('#t3 .t3-hole').getBoundingClientRect();
              return {off:Math.round(Math.hypot((a.left+a.width/2)-(h.left+h.width/2),(a.top+a.height/2)-(h.top+h.height/2))),inview:a.bottom>0&&a.top<vh}})()""")
            if r and (r['off']>3 or not r['inview']):bad.append((st['id'],r))
            pg.click('#t3n');pg.wait_for_timeout(600)
        print('  ',who,'шаги',seen,'проблемы',bad)
        ok(f'[{who}] при 4 кадрах в секунду подсветка совпадает с кнопкой и кнопка на экране',len(seen)>=8 and not bad)
        ok(f'[{who}] нет ошибок JavaScript',not errs)
        pg.close()
    # Регрессия CI WebKit 02.12.2026 (197/198, шаг «профиль»): подсветка застыла 11×10 px между прошлой целью и центром.
    # Покадровый цикл планировал следующий кадр в самом конце — одна ошибка внутри кадра останавливала подсветку навсегда.
    # Здесь на каждом шаге один кадр намеренно падает (ошибка в getBoundingClientRect подсвеченного объекта) — подсветка должна жить дальше.
    BOOM="(()=>{const g=Element.prototype.getBoundingClientRect;window.__boom=null;window.__booms=0;Element.prototype.getBoundingClientRect=function(){if(window.__boom&&this.matches&&this.matches(window.__boom)){window.__boom=null;window.__booms++;throw new Error('тестовый сбой кадра')}return g.call(this)}})();"
    AUTH['mode']='good';pg,errs=page(BOOM,hashes=False)
    pg.fill('#aid','owner@example.test');pg.fill('#apw','secret12');pg.click('#ago');pg.wait_for_timeout(2500)
    pg.evaluate("t3Start()");pg.wait_for_timeout(1500)
    bad=[];seen=[]
    for k in range(40):
        st=pg.evaluate("__T3()")
        if not st:break
        if st['busy']:pg.wait_for_timeout(300);continue
        if st['id'] in seen:pg.click('#t3n');pg.wait_for_timeout(600);continue
        seen.append(st['id']);pg.wait_for_timeout(700)
        sel=pg.evaluate("(()=>{const s=__T3();const st=T3.find(x=>x.id===s.id);return st.pin?'.pin[data-mid=\"'+st.pin+'\"]':(st.center||!st.sel?null:st.sel)})()")
        if sel:pg.evaluate("s=>{window.__boom=s}",sel);pg.wait_for_timeout(400)
        pg.click('#t3n');pg.wait_for_timeout(300)
        for w in range(30):
            q=pg.evaluate("__T3()")
            if not q or not q['busy']:break
            pg.wait_for_timeout(150)
        pg.wait_for_timeout(800)
        r=pg.evaluate("""(()=>{const s=__T3();if(!s)return null;const st=T3.find(x=>x.id===s.id);if(st.pin||st.center||!st.sel)return null;
          const el=[...document.querySelectorAll(st.sel)].find(e=>e.getBoundingClientRect().width>0);if(!el)return null;const a=el.getBoundingClientRect(),h=document.querySelector('#t3 .t3-hole').getBoundingClientRect();
          return {id:s.id,off:Math.round(Math.hypot((a.left+a.width/2)-(h.left+h.width/2),(a.top+a.height/2)-(h.top+h.height/2)))}})()""")
        if r and r['off']>3:bad.append(r)
    booms=pg.evaluate("window.__booms")
    print('   шаги',seen,'сбоев кадра',booms,'проблемы',bad)
    ok('сбой одного кадра не останавливает подсветку: на следующих шагах она совпадает с объектом',booms>=3 and len(seen)>=8 and not bad)
    ok('сбой кадра перехвачен, необработанных ошибок нет',not [e for e in errs if 'тестовый сбой' in e])
    pg.close()
    # Регрессия CI WebKit 02.12.2026 (диагностика: «кадр 1480 мс назад, ошибок 0»): WebKit переставал вызывать
    # requestAnimationFrame, хотя страница работала, — подсветка застывала на полпути. Здесь кадры полностью останавливаются
    # на каждом переходе между шагами; подсветка должна всё равно дойти до объекта.
    NORAF="(()=>{const r=window.requestAnimationFrame.bind(window);window.__noraf=false;window.requestAnimationFrame=f=>r(t=>{if(window.__noraf){const w=()=>window.__noraf?setTimeout(w,50):f(performance.now());setTimeout(w,50)}else f(t)})})();"
    AUTH['mode']='good';pg,errs=page(NORAF,hashes=False)
    pg.fill('#aid','owner@example.test');pg.fill('#apw','secret12');pg.click('#ago');pg.wait_for_timeout(2500)
    pg.evaluate("t3Start()");pg.wait_for_timeout(1500)
    bad=[];seen=[]
    for k in range(40):
        st=pg.evaluate("__T3()")
        if not st:break
        if st['busy']:pg.wait_for_timeout(300);continue
        if st['id'] in seen:pg.evaluate("window.__noraf=false");pg.click('#t3n');pg.wait_for_timeout(600);continue
        seen.append(st['id'])
        r=pg.evaluate("""(()=>{const s=__T3();if(!s)return null;const st=T3.find(x=>x.id===s.id);if(st.pin||st.center||!st.sel)return null;
          const el=[...document.querySelectorAll(st.sel)].find(e=>e.getBoundingClientRect().width>0);if(!el)return null;const a=el.getBoundingClientRect(),h=document.querySelector('#t3 .t3-hole').getBoundingClientRect();
          return {id:s.id,off:Math.round(Math.hypot((a.left+a.width/2)-(h.left+h.width/2),(a.top+a.height/2)-(h.top+h.height/2)))}})()""") if k else None
        pg.wait_for_timeout(1000)
        r=pg.evaluate("""(()=>{const s=__T3();if(!s)return null;const st=T3.find(x=>x.id===s.id);if(st.pin||st.center||!st.sel)return null;
          const el=[...document.querySelectorAll(st.sel)].find(e=>e.getBoundingClientRect().width>0);if(!el)return null;const a=el.getBoundingClientRect(),h=document.querySelector('#t3 .t3-hole').getBoundingClientRect();
          return {id:s.id,off:Math.round(Math.hypot((a.left+a.width/2)-(h.left+h.width/2),(a.top+a.height/2)-(h.top+h.height/2)))}})()""")
        if r and r['off']>3:bad.append(r)
        pg.evaluate("window.__noraf=true");pg.click('#t3n');pg.wait_for_timeout(300)   # кадры стоят на всё время перехода
    print('   шаги',seen,'проблемы',bad)
    ok('кадры браузера остановились (WebKit) — подсветка всё равно доходит до объекта',len(seen)>=8 and not bad)
    ok('[без кадров] нет ошибок JavaScript',not errs)
    pg.close()
    b.close()
print('ИТОГО',sum(res.values()),'/',len(res))
