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
    vis=lambda q:pg.evaluate("q=>{const e=document.querySelector(q);if(!e)return false;const s=getComputedStyle(e);return s.display!=='none'&&s.visibility!=='hidden'}",q)
    def center(q):return pg.evaluate("q=>{const e=document.querySelector(q);if(!e)return null;const r=e.getBoundingClientRect();return [r.left+r.width/2,r.top+r.height/2]}",q)
    def go_to(sid):
        for _ in range(14):
            s=pg.evaluate("__T3()")
            if s and s['id']==sid and not s['busy']:return True
            if s and not s['busy'] and s['id']!=sid:pg.tap('#t3n')
            pg.wait_for_timeout(1500)
        return False
    for who in ('acc','guest'):
        AUTH['mode']='good';pg,errs=page("")
        if who=='acc':pg.fill('#aid','owner@example.test');pg.fill('#apw','secret12');pg.click('#ago')
        else:
            pg.click('#lguest')
        pg.wait_for_timeout(2500)
        pg.evaluate("t3Start()");pg.wait_for_timeout(900);pg.tap('#t3n');pg.wait_for_timeout(300)
        ok(f'[{who}] шаг «карта» открыт',go_to('map'));pg.wait_for_timeout(1600)
        pg.evaluate("(()=>{const r=document.querySelector('.cpin.tutcell').getBoundingClientRect();__C={lat:__C.lat-((r.top+r.height/2)-250)/4000,lng:__C.lng};drawPins()})()");pg.wait_for_timeout(300)  # макет карты: метка над окном Ихти, как при сдвиге камеры
        c=center('.cpin.tutcell')
        ok(f'[{who}] домик учебной ячейки виден в подсветке',c is not None and pg.evaluate("([x,y])=>{const h=document.querySelector('#t3 .t3-hole').getBoundingClientRect();return x>h.left&&x<h.right&&y>h.top&&y<h.bottom}",c))
        top=pg.evaluate("([x,y])=>{const e=document.elementFromPoint(x,y);return e&&e.closest('.lpin')?'pin':(e&&(e.id+'.'+e.className+' < '+(e.parentElement&&e.parentElement.id+'.'+e.parentElement.className)))}",c) if c else None;print('   под пальцем:',top,c,pg.evaluate("[...document.querySelectorAll('#t3 .t3-block')].map(b=>b.style.cssText)"))
        ok(f'[{who}] касание в точке домика попадает в метку, а не в затемнение (было: .t3-block)',top=='pin')
        if c:pg.touchscreen.tap(c[0],c[1])
        pg.wait_for_timeout(1300)
        ok(f'[{who}] нажатие на домик открывает карточку ячейки',pg.evaluate("document.getElementById('sheet').classList.contains('on')") and 'учебн' in pg.inner_text('#sheet').lower()+' '+('учебн' if 'Свет' in pg.inner_text('#sheet') else ''))
        ok(f'[{who}] пока карточка открыта, обучение не мешает',not vis('#t3 .t3-bub'))
        for wdt in (390,320):
            pg.set_viewport_size({'width':wdt,'height':844});pg.wait_for_timeout(400)
            ovf=pg.evaluate("(()=>{const sh=document.getElementById('sheet');const r=sh.getBoundingClientRect();const bad=[...sh.querySelectorAll('*')].filter(e=>{const q=e.getBoundingClientRect();return q.width&&q.right>r.right+1&&!e.closest('.pf-aw-row,[style*=overflow]')}).map(e=>(e.className||e.tagName)+':'+(e.textContent||'').trim().slice(0,30)+':'+Math.round(e.getBoundingClientRect().right)+'/'+Math.round(r.right)).slice(0,4);return {sw:sh.scrollWidth,cw:sh.clientWidth,bad}})()")
            print('   ширина',wdt,ovf)
            ok(f'[{who}] карточка ячейки не выходит за экран ({wdt}px)',ovf['sw']<=ovf['cw']+1 and not ovf['bad'])
        pg.set_viewport_size({'width':390,'height':844})
        pg.evaluate("closeSheet()");pg.wait_for_timeout(700)
        ok(f'[{who}] после закрытия карточки обучение на том же шаге',vis('#t3 .t3-bub') and pg.evaluate("__T3().id")=='map')
        # вкладки во время живого шага не уводят из обучения
        tb=center('.tab[data-go=feed]')
        pg.evaluate("document.querySelector('.tab[data-go=feed]').click()");pg.wait_for_timeout(600)
        ok(f'[{who}] вкладка под картой не срабатывает на шаге «карта»',pg.evaluate("!document.querySelector('#s-feed.on')") and pg.evaluate("__T3().id")=='map')
        # нажатие на подсвеченную кнопку = «Далее»
        pg.tap('#t3n');pg.wait_for_timeout(2200);s1=pg.evaluate("__T3().id")
        h=center('#t3 .t3-hit') if vis('#t3 .t3-hit') else None
        if h:pg.touchscreen.tap(h[0],h[1])
        pg.wait_for_timeout(2200);s2=pg.evaluate("__T3().id")
        ok(f'[{who}] касание подсвеченной кнопки ведёт дальше ({s1}→{s2})',h is not None and s2!=s1)
        # все шаги до конца — по касаниям подсвеченных элементов
        seen=['map',s1,s2]
        for _ in range(14):
            s=pg.evaluate("__T3()")
            if not s:break
            if s['busy']:pg.wait_for_timeout(500);continue
            if s['id'] not in seen:seen.append(s['id'])
            h=center('#t3 .t3-hit') if vis('#t3 .t3-hit') else None
            if h:pg.touchscreen.tap(h[0],h[1])
            else:pg.tap('#t3n')
            pg.wait_for_timeout(1800)
        ids=pg.evaluate("T3.filter(s=>"+("!s.guest" if who=='acc' else "!s.acc")+").map(s=>s.id)")
        print('  ',who,'шаги:',seen,'ожидалось:',ids)
        ok(f'[{who}] все {len(ids)} шагов пройдены, обучение закрылось',set(ids[1:])<=set(seen) and not pg.query_selector('#t3'))
        ok(f'[{who}] шаг «календарь» теперь в профиле (#pfcal)','cal' in seen)
        ok(f'[{who}] в «Сейчас» нет кнопки «Календарь»',pg.evaluate("show('feed'),!document.querySelector('#tocal')"))
        pg.evaluate("show('profile')");pg.wait_for_timeout(600)
        ok(f'[{who}] календарь в профиле открывается',pg.query_selector('#pfcal') is not None and (pg.evaluate("document.getElementById('pfcal').click(),document.getElementById('s-cal').classList.contains('on')")))
        print('   errors',errs[:3]);ok(f'[{who}] нет ошибок JavaScript',not errs)
        pg.close()
    b.close()
print('ИТОГО',sum(res.values()),'/',len(res))
