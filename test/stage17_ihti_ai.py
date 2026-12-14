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
    AI={'mode':'ok','last':None}
    def api(r):
        J=lambda d,s=200:r.fulfill(status=s,content_type='application/json',body=json.dumps(d))
        if r.request.method=='GET':return J({'ok':True,'models':['openai/gpt-oss-120b']}) if AI['mode']=='ok' else J({'fallback':True,'reason':'nokey'},503)
        AI['last']=json.loads(r.request.post_data or '{}')
        if AI['mode']!='ok':return J({'fallback':True,'reason':'limit'},429)
        q=AI['last']['q']
        if 'молитв' in q:return J({'say':'Стена молитв — во вкладке «Сейчас». Нажми кнопку, чтобы попросить молитвы.','actions':[{'type':'highlight','target':'prayers','text':'Нажми здесь, чтобы попросить молитвы.'}],'model':'openai/gpt-oss-120b'})
        if 'Stuttgart' in q:return J({'say':'Показываю Штутгарт на карте.','actions':[{'type':'search','query':'Stuttgart'}],'model':'openai/gpt-oss-120b'})
        return J({'say':'Привет!','actions':[],'model':'openai/gpt-oss-120b'})
    AUTH['mode']='good';pg,errs=page("")
    pg.route('**/api/ihti',api)
    pg.route(re.compile(r'https://photon.*'),lambda r:r.fulfill(status=200,content_type='application/json',body='{"features":[]}',headers={'Access-Control-Allow-Origin':'*'}))
    pg.fill('#aid','owner@example.test');pg.fill('#apw','secret12');pg.click('#ago');pg.wait_for_timeout(2500)
    html=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','dist','sobranie.html'),encoding='utf-8').read()
    ok('в клиентском коде нет ключа Groq и адреса api.groq.com','gsk_' not in html and 'api.groq.com' not in html)
    pg.evaluate("openHelp()");pg.wait_for_timeout(900)
    ok('окно Ихти: поле вопроса и статус «ИИ подключён»',pg.query_selector('#ixq') is not None and 'подключён' in pg.inner_text('#ixst'))
    ok('прежние вопросы справки на месте',pg.evaluate("document.querySelectorAll('#sheet .hq').length")>=8)
    pg.fill('#ixq','Как попросить молитву?');pg.press('#ixq','Enter');pg.wait_for_timeout(2600)
    ok('в модель уходит экран и вопрос, без имени/почты пользователя',AI['last'] and AI['last'].get('screen') and 'owner-example' not in json.dumps(AI['last'],ensure_ascii=False) and 'Антон' not in json.dumps(AI['last'],ensure_ascii=False))
    ok('ИИ открыл «Сейчас» и подсветил кнопку молитвы',pg.evaluate("document.getElementById('s-feed').classList.contains('on')") and pg.query_selector('#ixg .ixhole') is not None)
    ok('подсказка: текст рядом с подсветкой','попросить молитвы' in pg.inner_text('#ixg'))
    said=pg.evaluate("JSON.stringify(window.__said||[])");plays=pg.evaluate("__plays")
    print('   голос:',said[:160],plays[-2:])
    ok('голос: мужской (не Milena)','Milena' not in said)
    pg.evaluate("document.getElementById('ixgx')&&document.getElementById('ixgx').click()");pg.wait_for_timeout(300)
    pg.evaluate("openHelp()");pg.wait_for_timeout(700)
    ok('история диалога сохраняется в окне',pg.evaluate("document.querySelectorAll('#ixlog .ixm').length")>=2)
    pg.fill('#ixq','Покажи Stuttgart');pg.press('#ixq','Enter');pg.wait_for_timeout(2800)
    ok('ИИ: поиск места на карте',pg.evaluate("!document.querySelector('.screen.on')") and pg.input_value('#msearch')=='Stuttgart')
    ok('история уходит в модель (последние реплики)',len(AI['last'].get('history',[]))>=2)
    # лимит / нет ИИ
    AI['mode']='limit';pg.evaluate("sessionStorage.clear();__ixai.state=null;__ixai.hist=[]");pg.evaluate("openHelp()");pg.wait_for_timeout(700)
    pg.fill('#ixq','Как создать ячейку?');pg.press('#ixq','Enter');pg.wait_for_timeout(1800)
    t=pg.inner_text('#ixai');print('   без ИИ:',t.replace('\n',' | ')[:220])
    ok('без ИИ: ответ из встроенной справки и пометка','ячейк' in t.lower() and 'встроенной справке' in t)
    ok('без ИИ: кнопка «Показать» ведёт по шагам',pg.query_selector('#ixlog .ixmb') is not None)
    ok('без ИИ: причина видна в статусе (лимит)','лимит' in pg.inner_text('#ixst'))
    pg.fill('#ixq','Привет');pg.press('#ixq','Enter');pg.wait_for_timeout(1500)
    last=pg.evaluate("[...document.querySelectorAll('#ixlog .ixm.ix')].pop().textContent")
    ok('без ИИ: на «Привет» — приветствие, а не приватность','Привет' in last and 'приватн' not in last.lower())
    pg.fill('#ixq','научи меня пользоваться');pg.press('#ixq','Enter');pg.wait_for_timeout(1500)
    ok('без ИИ: обучение запускается по просьбе',pg.evaluate("!!document.getElementById('t3')"))
    pg.evaluate("t3End&&t3End(true)");pg.wait_for_timeout(400)
    print('   errors',errs[:3]);ok('нет ошибок JavaScript',not errs)
    b.close()
print('ИТОГО',sum(res.values()),'/',len(res))
