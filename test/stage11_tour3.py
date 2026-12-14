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
    AUTH['mode']='good';pg,errs=page("")
    pg.fill('#aid','owner@example.test');pg.fill('#apw','secret12');pg.click('#ago');pg.wait_for_timeout(2500)
    vis=lambda q:pg.evaluate("q=>{const e=document.querySelector(q);if(!e)return false;const s=getComputedStyle(e);return s.display!=='none'&&s.visibility!=='hidden'&&+s.opacity>0}",q)
    ok('до обучения: Ихти спрятан, у края — полоска вызова',not vis('#ihelp') and vis('#ixstrip'))
    pg.evaluate("t3Start()");pg.wait_for_timeout(900)
    ok('обучение: обычный Ихти, полоска и «Стих дня» скрыты',not vis('#ihelp') and not vis('#ixstrip') and not vis('#verse'))
    ok('обучение: на экране один Ихти (в окне подсказки)',pg.evaluate("[...document.querySelectorAll('.mascot')].filter(m=>{const r=m.getBoundingClientRect();return r.width&&getComputedStyle(m.closest('#ihelp')||m).display!=='none'&&!m.closest('#ihelp')}).length")==1)
    ok('кнопки: Далее/Начать, Назад, Пропустить, Закрыть, голос, повтор',all(pg.query_selector(q) for q in ['#t3n','#t3b','#t3s','#t3x','#t3v','#t3r']))
    pg.tap('#t3n');pg.wait_for_timeout(200)
    ok('звук разблокирован прямо в нажатии «Начать» (беззвучный клип)',pg.evaluate("__plays.length>0&&__plays[0].startsWith('data:audio')"))
    bad=[];played=[];seen=[];mis=[]
    for k in range(60):
        pg.wait_for_timeout(300)
        st=None
        for w in range(30):
            st=pg.evaluate("__T3()")
            if st and not st['busy']:break
            pg.wait_for_timeout(150)
        if not st:break
        if st['id'] in seen:break
        seen.append(st['id'])
        if not st['text'] or st['busy']:bad.append(st['id'])
        pg.wait_for_timeout(900)
        d=pg.evaluate("""(()=>{const s=__T3();const h=document.querySelector('#t3 .t3-hole');if(!s||!s.el)return null;const st=T3.find(x=>x.id===s.id);
            const el=st.pin?document.querySelector('.pin[data-mid="'+st.pin+'"]'):[...document.querySelectorAll(st.sel)].find(e=>e.getBoundingClientRect().width>0);
            if(!el)return 'noel';const a=el.getBoundingClientRect(),b=h.getBoundingClientRect();return Math.hypot((a.left+a.width/2)-(b.left+b.width/2),(a.top+a.height/2)-(b.top+b.height/2))})()""")
        if d=='noel' or (isinstance(d,(int,float)) and d>3):mis.append((st['id'],d))
        if st['id']=='end':break
        pg.tap('#t3n')
    plays=pg.evaluate("__plays")
    print('   шаги:',len(seen),seen[-4:],'без текста:',bad,'подсветка мимо:',mis)
    allids=pg.evaluate("T3.filter(s=>!s.guest).map(s=>s.id)")
    ok('все шаги по порядку с текстом',seen==allids[1:] and not bad)
    ok('подсветка совпадает с центром объекта (≤3 px)',not mis)
    miss=[i for i in seen if not any(('voice/ixti/'+i+'.mp3') in x for x in plays)]
    print('   без озвучки:',miss)
    ok('каждый шаг озвучен своей мужской записью',not miss)
    # назад
    pg.evaluate("t3Start()");pg.wait_for_timeout(700);pg.tap('#t3n');pg.wait_for_timeout(1800);pg.tap('#t3n');pg.wait_for_timeout(2200);a=pg.evaluate("__T3().id")
    pg.tap('#t3b');pg.wait_for_timeout(2200);ok('«Назад» возвращает на предыдущий шаг',pg.evaluate("__T3().id")=='map' and a=='search')
    # перезапуск посреди
    for _ in range(5):pg.tap('#t3n');pg.wait_for_timeout(1700)
    pg.evaluate("t3Start()");pg.wait_for_timeout(900);s3=pg.evaluate("__T3()")
    ok('повторный запуск — с самого начала, все шаги',s3['i']==0 and s3['n']==len(allids))
    ok('при перезапуске нет остатков (одно окно обучения)',pg.evaluate("document.querySelectorAll('#t3').length")==1)
    # закрыть
    pg.tap('#t3x');pg.wait_for_timeout(900)
    ok('после закрытия: учебные метки и окно исчезли, интерфейс восстановлен',pg.evaluate("!document.querySelector('#t3')&&!document.querySelector('.pin[data-mid=\"900000001\"]')&&!document.body.classList.contains('t3on')") and vis('#ixstrip') and vis('#verse'))
    ok('после закрытия: учебные данные не сохранились',pg.evaluate("!(JSON.parse(localStorage.getItem('sob_meets')||'[]')).some(m=>m.tut)"))
    # вызов Ихти свайпом от края
    r=pg.evaluate("(()=>{const r=document.getElementById('ixstrip').getBoundingClientRect();return [r.left+r.width/2,r.top+r.height/2]})()")
    def drag(el,x0,y0,x1,y1):
        pg.evaluate("""([q,x0,y0,x1,y1])=>{const e=document.querySelector(q);const ev=(t,x,y)=>e.dispatchEvent(new PointerEvent(t,{bubbles:true,clientX:x,clientY:y,pointerId:1,pointerType:'touch',isPrimary:true}));
          ev('pointerdown',x0,y0);for(let i=1;i<=8;i++)ev('pointermove',x0+(x1-x0)*i/8,y0+(y1-y0)*i/8);ev('pointerup',x1,y1)}""",[el,x0,y0,x1,y1])
    drag('#ixstrip',r[0],r[1],r[0]-140,r[1]);pg.wait_for_timeout(800)
    ok('свайп от правого края к центру вызывает Ихти',pg.evaluate("IXD.state")=='on' and vis('#ihelp') and not vis('#ixstrip'))
    c=pg.evaluate("(()=>{const r=document.getElementById('ihelp').getBoundingClientRect();return [r.left+r.width/2,r.top+r.height/2]})()")
    drag('#ihelp',c[0],c[1],c[0],c[1]);pg.wait_for_timeout(700)
    ok('нажатие на Ихти открывает меню помощника','Ихти' in pg.inner_text('#sheet'))
    pg.evaluate("closeSheet()");pg.wait_for_timeout(400)
    drag('#ihelp',c[0],c[1],c[0]-150,c[1]-120);pg.wait_for_timeout(700);c2=pg.evaluate("(()=>{const r=document.getElementById('ihelp').getBoundingClientRect();return [r.left+r.width/2,r.top+r.height/2]})()")
    ok('Ихти можно перетащить',abs(c2[0]-(c[0]-150))<20 and pg.evaluate("IXD.state")=='on')
    drag('#ihelp',c2[0],c2[1],389,c2[1]);pg.wait_for_timeout(800)
    ok('обратный свайп к краю прячет Ихти, остаётся полоска',pg.evaluate("IXD.state")=='away' and vis('#ixstrip'))
    pg.evaluate("show('profile')");pg.wait_for_timeout(800);pg.evaluate("const s=document.getElementById('pixs');if(s&&!s.checked){s.click()}else if(s){s.click();s.click()}");pg.wait_for_timeout(900)
    ok('вызов через профиль остаётся',pg.evaluate("IXD.state")=='on')
    print('errors',errs[:3]);ok('нет ошибок JavaScript',not errs)
    pg.close()
    # без записей: мужской голос системы; если его нет — без звука (не женский)
    pg,errs=page("",hashes=False,voices="['Milena','Yuri']");pg.fill('#aid','owner@example.test');pg.fill('#apw','secret12');pg.click('#ago');pg.wait_for_timeout(2500)
    pg.evaluate("t3Start()");pg.wait_for_timeout(800);pg.tap('#t3n');pg.wait_for_timeout(2500)
    said=pg.evaluate("__said.filter(x=>x[1].trim())");ok('нет записи — говорит мужской голос системы (Yuri)',said and all(x[0]=='Yuri' for x in said))
    pg.close()
    pg,errs=page("",hashes=False,voices="['Milena']");pg.fill('#aid','owner@example.test');pg.fill('#apw','secret12');pg.click('#ago');pg.wait_for_timeout(2500)
    pg.evaluate("t3Start()");pg.wait_for_timeout(800);pg.tap('#t3n');pg.wait_for_timeout(2500)
    said=pg.evaluate("__said.filter(x=>x[1].trim())");ok('только женский голос на устройстве — молчим и пишем об этом, женский не звучит',not said and 'не найден' in pg.inner_text('#t3'))
    # Регрессия CI WebKit 02.12.2026 (шаг «cal», подсветка мимо на 4 px): браузер перестал вызывать requestAnimationFrame,
    # кадры шли только от таймера-страховки раз в ~200 мс со сглаживанием — подсветка отставала от сдвинутой кнопки.
    pg,errs=page("",hashes=False);pg.fill('#aid','owner@example.test');pg.fill('#apw','secret12');pg.click('#ago');pg.wait_for_timeout(2500)
    pg.evaluate("t3Start()");pg.wait_for_timeout(800);pg.tap('#t3n');pg.wait_for_timeout(2500)
    pg.evaluate("window.requestAnimationFrame=()=>0");pg.wait_for_timeout(400)   # как в WebKit без кадров
    off=pg.evaluate("""(()=>{const s=__T3(),st=T3.find(x=>x.id===s.id);const el=st&&st.sel&&[...document.querySelectorAll(st.sel)].find(e=>e.getBoundingClientRect().width>0);if(!el)return -1;window.__tel=el;return 0})()""")
    # сдвигаем кнопку и ловим ПЕРВОЕ обновление подсветки после сдвига: оно должно быть точным (раньше — 2–4 px позади)
    d=pg.evaluate("""new Promise(res=>{const el=window.__tel,hole=document.querySelector('#t3 .t3-hole');const y0=hole.getBoundingClientRect().top;el.style.transform='translateY(52px)';
      const t0=performance.now();const iv=setInterval(()=>{const h=hole.getBoundingClientRect();if(Math.abs(h.top-y0)>0.5||performance.now()-t0>1500){clearInterval(iv);const a=el.getBoundingClientRect();
        res(Math.round(10*Math.hypot((a.left+a.width/2)-(h.left+h.width/2),(a.top+a.height/2)-(h.top+h.height/2)))/10)}},5)})""")
    print('   без кадров браузера: сдвиг кнопки 52 px → первое обновление подсветки мимо на',d,'px')
    ok('браузер не рисует кадры: первое же обновление подсветки после сдвига кнопки — точно (≤ 1 px)',off==0 and d<=1)
    # Регрессия CI WebKit 04.12.2026 (android-pixel7, «Молитвы»): кадров нет, элемент сдвинулся при прокрутке.
    # Разделено на три проверки. Миллисекунды не измеряются: они зависят от загрузки машины (см. docs в .claude/skills/sobranie-test-stability).
    # 1) ПРАВИЛЬНОСТЬ: каждое событие прокрутки пересчитывает подсветку синхронно — результат виден в том же вызове.
    syncok=pg.evaluate("""(()=>{const el=window.__tel,hole=document.querySelector('#t3 .t3-hole');
      el.style.transform='translateY(0px)';document.dispatchEvent(new Event('scroll'));
      el.style.transform='translateY(52px)';document.dispatchEvent(new Event('scroll'));
      const h=hole.getBoundingClientRect(),a=el.getBoundingClientRect();
      return Math.abs((h.top+h.height/2)-(a.top+a.height/2))<=1})()""")
    ok('правильность: прокрутка обновляет подсветку сразу, в том же вызове (≤ 1 px)', syncok)
    # 2) ПРАВИЛЬНОСТЬ без прокрутки: страховка таймера в конце концов догоняет (проверяется состояние, а не время)
    caught=pg.evaluate("""new Promise(res=>{const el=window.__tel,hole=document.querySelector('#t3 .t3-hole');
      el.style.transform='translateY(0px)';const t0=performance.now();
      const iv=setInterval(()=>{const h=hole.getBoundingClientRect(),a=el.getBoundingClientRect();
        if(Math.abs((h.top+h.height/2)-(a.top+a.height/2))<=1){clearInterval(iv);res(true)}
        else if(performance.now()-t0>1500){clearInterval(iv);res(false)}},20)})""")
    ok('правильность: без кадров и без прокрутки подсветка догоняет (страховка таймера, в пределах 1.5 с)', caught)
    # 3) ПРОИЗВОДИТЕЛЬНОСТЬ (счётчики, не часы): одна прокрутка — ровно один кадр; страховка не чаще своего интервала 40 мс
    f0=pg.evaluate("(__T3()||{}).nf||0")
    pg.evaluate("for(let k=0;k<60;k++)document.dispatchEvent(new Event('scroll'))")
    f1=pg.evaluate("(__T3()||{}).nf||0")
    ok(f'производительность: 60 событий прокрутки — ровно 60 кадров (было {f1-f0})', f1-f0==60)
    f2=pg.evaluate("(__T3()||{}).nf||0");pg.wait_for_timeout(1000);f3=pg.evaluate("(__T3()||{}).nf||0")
    ok(f'производительность: страховка без прокрутки — не больше 30 кадров в секунду (было {f3-f2})', 0<=f3-f2<=30)
    b.close()
print('ИТОГО',sum(res.values()),'/',len(res))
