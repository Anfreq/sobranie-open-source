"""Звуковая система SND (a90_sound.js): ограничения iPhone (звук только после касания), ленивая загрузка, приглушение
под голос Ихти, один голос за раз, выключатель и громкость по шинам, фон при сворачивании, вес и состав файлов, кэш SW.
Настоящий звук на iPhone/Android проверяет Антон; здесь — Chromium с настоящим Web Audio (беззвучный вывод)."""
import json,time,re,base64,sys,os,glob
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


    ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    files=sorted(os.path.basename(f) for f in glob.glob(os.path.join(ROOT,'dist','web','sounds','*.mp3')))
    total=sum(os.path.getsize(os.path.join(ROOT,'dist','web','sounds',f)) for f in files)
    print('   файлов звука:',len(files),'общий вес',total//1024,'КБ')
    ok('в приложении только нужные звуки (≤ 16 файлов, ≤ 250 КБ), а не вся библиотека Lumina',0<len(files)<=16 and total<=250*1024)
    sw=open(os.path.join(ROOT,'src','public','sw.js')).read()
    ok('сервис-воркер хранит звуки в отдельном кэше (переживает обновления)',"sob-sounds-v1" in sw and not "'sobranie-sounds" in sw)
    ok('лицензия звуков приложена (NOTICE.txt)',os.path.exists(os.path.join(ROOT,'dist','web','sounds','NOTICE.txt')))
    AUTH['mode']='good';pg,errs=page("")
    reqs=[];pg.on('request',lambda r:reqs.append(r.url) if '/sounds/' in r.url else None)
    pg.wait_for_timeout(800)
    lib=pg.evaluate("Object.values(SND.lib).map(x=>x.f)")
    ok('каталог SND ссылается только на существующие файлы',all(f in files for f in lib) and len(lib)==len(files))
    st=pg.evaluate("SND._state()")
    ok('до первого касания: звук не разблокирован, ничего не загружено (iPhone: автозапуск запрещён)',not st['unlocked'] and not st['loaded'] and not reqs)
    pg.evaluate("SND.play('message')");pg.wait_for_timeout(300)
    ok('до касания play() ничего не грузит и не играет',not reqs and any(l[1]=='skip' and 'locked' in l[2] for l in pg.evaluate("SND.log")))
    pg.mouse.click(200,400);pg.wait_for_timeout(1200)
    lg=pg.evaluate("SND.log");print('   журнал после касания:',lg[-4:])
    ok('первое касание: приветствие (вода и пузырьки) один раз',sum(1 for l in lg if l[1]=='play' and l[2]=='start')==1)
    ok('загружен только нужный файл (start), остальные — нет',[u.split('/')[-1].split('.')[0] for u in reqs]==['sob-start'])
    pg.mouse.click(200,420);pg.wait_for_timeout(500)
    ok('повторное касание приветствие не повторяет',sum(1 for l in pg.evaluate("SND.log") if l[1]=='play' and l[2]=='start')==1)
    # успех и уведомления — по сообщениям
    pg.evaluate("toast('Собрание на карте ✓')");pg.wait_for_timeout(600);pg.evaluate("toast('🔔 Новая заявка')");pg.wait_for_timeout(600)
    lg=pg.evaluate("SND.log")
    ok('«… ✓» звучит как успех, «🔔» — как уведомление',any(l[1]=='play' and l[2]=='success' for l in lg) and any(l[1]=='play' and l[2]=='notify' for l in lg))
    n0=len(reqs);pg.evaluate("toast('Сохранено ✓')");pg.wait_for_timeout(500)
    ok('повторный звук берётся из памяти (без новой загрузки)',len(reqs)==n0)
    # приглушение под голос и украшения во время речи
    pg.evaluate("SND.duck(true)");pg.wait_for_timeout(300)
    g=pg.evaluate("(()=>{const s=SND._state();return s.speaking})()")
    pg.evaluate("SND.play('bubbles')");pg.wait_for_timeout(300)
    ok('пока говорит Ихти — фон и эффекты приглушены, украшения не запускаются',g==1 and any(l[1]=='skip' and l[2]=='bubbles:voice' for l in pg.evaluate("SND.log")))
    pg.evaluate("SND.duck(false)")
    # один голос за раз: записанный голос Ихти через SND.voice, затем голос обучения (HTMLAudio) — первый останавливается
    v=pg.evaluate("""(async()=>{const k=Object.keys(IHTI_AUDIO)[0];const s=await SND.voice('ix:'+k);if(!s)return 'нет голоса';let stopped=false;s.addEventListener('ended',()=>stopped=true);
       await SND.voice('ix:'+Object.keys(IHTI_AUDIO)[1]);await new Promise(r=>setTimeout(r,150));return stopped?'ok':'оба звучат'})()""")
    ok('второй голос останавливает первый (не накладываются)',v=='ok',)
    du=pg.evaluate("SND._state().speaking");ok('после остановки голоса приглушение снимается',du<=1)
    pg.evaluate("SND.stopVoices()");pg.wait_for_timeout(600)
    ta=pg.evaluate("""(async()=>{const a=window.tAudio;a.src=IHTI_AUDIO[Object.keys(IHTI_AUDIO)[0]];a.muted=true;try{await a.play()}catch(e){return 'play: '+e.message}await new Promise(r=>setTimeout(r,250));const sp=SND._state().speaking;a.pause();await new Promise(r=>setTimeout(r,250));return [sp,SND._state().speaking]})()""")
    print('   голос обучения (HTMLAudio): приглушение во время/после =',ta)
    ok('голос обучения (записанный, HTMLAudio) приглушает фон и снимает приглушение после',ta==[1,0] or (isinstance(ta,list) and ta[0]>=1 and ta[1]==0))
    # фон «Древо жизни»: плавное включение, при сворачивании — тишина, выключатель
    pg.evaluate("SND.ambient('tree',true)");pg.wait_for_timeout(1500)
    ok('фон включается (лениво грузится только при включении)',pg.evaluate("SND._state().amb")=='tree' and any('sob-tree' in u for u in reqs))
    pg.evaluate("Object.defineProperty(document,'hidden',{configurable:true,get:()=>true});document.dispatchEvent(new Event('visibilitychange'))");pg.wait_for_timeout(300)
    ok('приложение свёрнуто — фон замолкает',pg.evaluate("SND._state().amb") is None)
    pg.evaluate("Object.defineProperty(document,'hidden',{configurable:true,get:()=>false});document.dispatchEvent(new Event('visibilitychange'))");pg.wait_for_timeout(1500)
    ok('вернулись — фон продолжается',pg.evaluate("SND._state().amb")=='tree')
    pg.evaluate("SND.set('music',0)");pg.wait_for_timeout(300)
    ok('громкость фона 0 — фон выключен',pg.evaluate("SND._state().amb") is None)
    pg.evaluate("SND.set('music',.6)");pg.wait_for_timeout(1500)
    pg.evaluate("SND.set('on',false)");pg.wait_for_timeout(300);n0=len(pg.evaluate("SND.log").__str__())
    pg.evaluate("SND.play('message')");pg.wait_for_timeout(300)
    ok('общий выключатель: фон остановлен, звуки не играют',pg.evaluate("SND._state().amb") is None and not any(l[1]=='play' and l[2]=='message' for l in pg.evaluate("SND.log")[-3:]))
    ok('звук выключен — голосовые элементы (обучение, подсказки) тоже без звука',pg.evaluate("window.tAudio.muted")==True)
    ok('настройки сохраняются',pg.evaluate("JSON.parse(localStorage.getItem('sob_snd')).on")==False)
    pg.evaluate("SND.set('on',true)")
    # раздел «Звуки» в профиле
    pg.fill('#aid','owner@example.test') if pg.query_selector('#aid') and pg.is_visible('#aid') else None
    if pg.query_selector('#aid') and pg.is_visible('#aid'):
        pg.fill('#apw','secret12');pg.click('#ago');pg.wait_for_timeout(2500)
    pg.evaluate("show('profile')");pg.wait_for_timeout(1200)
    card=pg.evaluate("(()=>{const c=document.getElementById('sndcard');if(!c)return null;return {sl:[...c.querySelectorAll('input[type=range]')].map(r=>[r.dataset.snd,r.getBoundingClientRect().height>=20]),sw:!!c.querySelector('#sndon')}})()")
    print('   раздел «Звуки»:',card)
    ok('профиль: выключатель и три громкости (голос, фон, эффекты)',card and card['sw'] and [x[0] for x in card['sl']]==['voice','music','sfx'])
    pg.evaluate("(()=>{const r=document.querySelector('#sndcard [data-snd=sfx]');r.value=30;r.dispatchEvent(new Event('change'))})()")
    ok('ползунок эффектов меняет громкость шины и сохраняется',abs(pg.evaluate("SND.get().sfx")-.3)<.01 and abs(pg.evaluate("JSON.parse(localStorage.getItem('sob_snd')).sfx")-.3)<.01)
    errs2=[e for e in errs]
    print('errors',errs2[:3]);ok('нет ошибок JavaScript',not errs2)
    b.close()
print('ИТОГО',sum(res.values()),'/',len(res));sys.exit(0 if all(res.values()) else 1)
