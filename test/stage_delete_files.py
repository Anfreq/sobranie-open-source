"""Удаление аккаунта: надёжное удаление личных файлов (повторы, постраничный список, проверка), честный отказ и «всё равно удалить».
Мок сервера и Storage; серверная часть — test/db_031_blocks_bans_purge.py и test/fn_purge_storage.test.mjs.
Запуск: python3 test/stage_delete_files.py (нужна сборка: SOB_NO_SRI=1 python3 build.py)"""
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
MEETS=[{"id":11,"uid":B,"t":"Молитва <img src=x onerror=window.__pwn=1>","type":"pray","category":"prayer","place_kind":"park","place_note":"у фонтана","capacity":10,"going":3,"lat":54.32,"lng":10.13,"area":"Центр","lang":"Русский","host":"Борис","nick":"boris","about":"","starts_at":iso(now-1800e3),"ends_at":iso(now+3600e3),"vis":"all"},
 {"id":12,"uid":B,"t":"Ячейка «Свет»","type":"home","category":"cell","place_kind":"home","capacity":2,"going":2,"lat":54.33,"lng":10.15,"area":"Гаарден","lang":"Русский","host":"Борис","nick":"boris","about":"","starts_at":iso(now+86400e3),"ends_at":iso(now+93600e3),"vis":"approved"},
 {"id":13,"uid":U,"t":"Разбор Иоанна","type":"book","category":"bible","place_kind":"cafe","going":1,"lat":54.31,"lng":10.12,"area":"Вик","lang":"Русский","host":"Антон","nick":"anton","about":"","starts_at":iso(now+2*86400e3),"ends_at":iso(now+2*86400e3+7200e3),"vis":"invite"}]
log=[];posts=[];XSS='<img src=x onerror=window.__pwn=1><b id=evil>B</b>'
DUP={'on':False}
REPS=[{"id":41,"uid":B,"kind":"message","ref":"1","who":"Борис","what":"грубое сообщение","excerpt":"Привет","status":"open","target_uid":B,"created_at":"2026-12-12T10:00:00Z"},
 {"id":42,"uid":B,"kind":"quiz","ref":"q1","who":"Борис","what":"спам","excerpt":"Викторина","status":"open","target_uid":B,"created_at":"2026-12-12T11:00:00Z"}]
def rest(r):
    path=r.request.url.split('/rest/v1/')[1];m=r.request.method;log.append(m+' '+path[:90]);J=lambda d,s=200:r.fulfill(status=s,content_type='application/json',body=json.dumps(d))
    if m=='POST':
        try:posts.append((path,json.loads(r.request.post_data or '{}')))
        except:pass
    if path.startswith('reports') and m=='POST':
        if DUP['on']:return J({"code":"23505","message":"duplicate key value violates unique constraint"},409)
        return J([{"id":77}])
    if path.startswith('reports?select=*'):return J(REPS)
    if path.startswith('rpc/submit_bug_report'):return J(5)
    if path.startswith('rpc/mod_close_bug'):return r.fulfill(status=200,body='')
    if path.startswith('bug_reports?select='):return J([{"id":9,"uid":B,"text":"Кнопка не нажимается","diag":{"platform":"ios","viewport":"390x664","build":"b1","errors":["TypeError: x"]},"status":"open","created_at":"2026-12-12T10:00:00Z"}])
    if path.startswith('rpc/is_mod'):return J(True)
    if path.startswith('rpc/mod_decide_report'):return r.fulfill(status=200,body='')
    if path.startswith('blocks') and m=='POST':return J([{"blocked":B}])
    if path.startswith('blocks?select=blocked'):return J([])
    if m=='POST':
        try:posts.append((path,json.loads(r.request.post_data or '{}')))
        except:pass
    if path.startswith('rpc/is_mod'):return J(True)
    if path.startswith('rpc/my_role_requests'):return J([{"id":1,"role":"pastor","status":"needs_info","info_request":"Пришли ссылку на сайт церкви","files":[],"created_at":"2026-11-27T10:00:00Z"},{"id":2,"role":"cell_leader","status":"approved","files":[],"created_at":"2026-11-20T10:00:00Z"}])
    if path.startswith('rpc/social_counts'):return J([{"followers":12,"following":7,"meetings":4,"requests":2,"i_follow":None,"follows_me":False}])
    if path.startswith('rpc/mod_list_roles'):return J([{"id":5,"uid":B,"name":"Борис","nick":"boris","role":"pastor","church_name":"Благодать","status":"pending","evidence":"https://blagodat.de/team","files":[B+"/1_letter.pdf"],"note":"Пастор с 2015","rec_church_name":"Благодать","created_at":"2026-11-27T10:00:00Z"}])
    if path.startswith('rpc/mod_review_role'):return J(None)
    if path.startswith('messages?select=*'):return J([{"id":1,"chat_id":7,"uid":B,"t":"Привет "+XSS,"created_at":"2026-12-01T10:00:00Z"}])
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
def ok(k,v,note=''):res[k]=bool(v);print(('✓ ' if v else '✗ ')+k+('' if v or not note else ' — '+str(note)[:200]))

ST={'files':[],'fail':0,'dels':0,'lists':0,'dme':0,'left':0}
orig_rest=rest
def rest2(r):
    if '/rpc/delete_me' in r.request.url:
        ST['dme']+=1;return r.fulfill(status=200,content_type='application/json',body=json.dumps({"deleted":True,"files_queued":ST['left']}))
    return orig_rest(r)
def stor(r):
    u=r.request.url;m=r.request.method;J=lambda d,s=200:r.fulfill(status=s,content_type='application/json',body=json.dumps(d))
    if '/object/list/evidence' in u:
        ST['lists']+=1;bd=json.loads(r.request.post_data or '{}');off=bd.get('offset',0);lim=bd.get('limit',100)
        return J([{"name":n} for n in ST['files'][off:off+lim]])
    if m=='DELETE' and u.endswith('/object/evidence'):
        ST['dels']+=1
        if ST['fail']>0:ST['fail']-=1;return J({"message":"boom"},500)
        gone={x.split('/',1)[1] for x in json.loads(r.request.post_data or '{}').get('prefixes',[])};ST['files']=[n for n in ST['files'] if n not in gone];return J([])
    return J({})
def newpage(b):
    UA='Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/131.0 Mobile/15E148 Safari/604.1'
    ctx=b.new_context(viewport={'width':390,'height':664},user_agent=UA,is_mobile=True,has_touch=True,device_scale_factor=2)
    pg=ctx.new_page();pg.on('pageerror',lambda e:errs.append(str(e)))
    pg.route('**/maplibre-gl.js',lambda r:r.fulfill(status=200,content_type='application/javascript',body=ML))
    pg.route(re.compile(r'.*(leaflet(\.min)?\.js|\.css)$'),lambda r:r.fulfill(status=200,body=''))
    pg.route('**/rest/v1/**',rest2);pg.route('**/auth/v1/**',auth);pg.route('**/storage/v1/**',stor)
    pg.route(re.compile(r'https://(fonts|tiles|nominatim).*'),lambda r:r.fulfill(status=200,body='[]'))
    pg.add_init_script("localStorage.setItem('sob_lang','\"ru\"');localStorage.setItem('sob_tour2_owner@example.test','true');localStorage.setItem('sob_privOk',JSON.stringify('owner@example.test'));")
    AUTH['mode']='good';pg.goto('http://127.0.0.1:8765/sobranie.html');pg.wait_for_timeout(1800)
    pg.fill('#aid','owner@example.test');pg.fill('#apw','secret12');pg.click('#ago');pg.wait_for_timeout(2500)
    pg.evaluate("typeof t3End==='function'&&t3End(true)");return pg
def go(pg):
    pg.evaluate("deleteAccount()");pg.wait_for_timeout(300);pg.fill('#delw','УДАЛИТЬ');pg.click('#delyes')
errs=[]
def until(pg,f,sec=25):
    for _ in range(sec*10):
        try:
            if f():return True
        except Exception:pass
        pg.wait_for_timeout(100)
    return False
errtext=lambda pg:(pg.inner_text('#delerr') if pg.query_selector('#delerr') else '')
with sync_playwright() as p:
    b=p.chromium.launch()
    # 1. всё удаляется сразу (больше одной страницы списка: 1200 файлов)
    ST.update(files=[f'f{i}.jpg' for i in range(1200)],fail=0,dels=0,lists=0,dme=0,left=0)
    pg=newpage(b);go(pg);until(pg,lambda:ST['dme']==1)
    ok('1200 файлов: список постранично, все удалены, сервер вызван один раз',ST['files']==[] and ST['dme']==1 and ST['dels']>=12)
    ok('после удаления аккаунт вышел (экран входа)',pg.evaluate("!document.querySelector('#login').classList.contains('off')"))
    pg.context.close()
    # 2. два сбоя Storage подряд — повторы справляются, «всё равно удалить» не нужно
    ST.update(files=['a.jpg','b.jpg','c.jpg'],fail=2,dels=0,lists=0,dme=0,left=0)
    pg=newpage(b);go(pg);until(pg,lambda:ST['dme']==1)
    ok('сбои Storage: повторы удалили файлы, delete_me вызван',ST['files']==[] and ST['dme']==1 and ST['dels']>=3)
    ok('при успехе повторов нет предупреждения «всё равно удалить»','Всё равно' not in pg.evaluate("document.body.innerText"))
    pg.context.close()
    # 3. Storage недоступен совсем: аккаунт сразу не удаляется, честное сообщение, второй клик — удаляем и ставим в очередь
    ST.update(files=['a.jpg','b.jpg'],fail=99,dels=0,lists=0,dme=0,left=2)
    pg=newpage(b);go(pg);until(pg,lambda:errtext(pg)!='')
    msg=errtext(pg)
    ok('Storage недоступен: сервер НЕ вызван, файлы не потеряны из виду',ST['dme']==0 and len(ST['files'])==2)
    ok('показано число оставшихся файлов и что сервер доудалит сам',('2' in msg) and ('сервер' in msg),msg)
    ok('кнопка предлагает «Всё равно удалить аккаунт»',pg.inner_text('#delyes').startswith('Всё равно'))
    pg.click('#delyes');until(pg,lambda:ST['dme']==1)
    ok('второй клик: аккаунт удалён, остаток уходит в очередь сервера (delete_me)',ST['dme']==1)
    pg.context.close()
    # 4. не удалось даже получить список: не считаем это успехом
    ST.update(files=['a.jpg'],fail=0,dels=0,lists=0,dme=0,left=0)
    pg=newpage(b);pg.unroute('**/storage/v1/**');pg.route('**/storage/v1/**',lambda r:r.fulfill(status=500,body='{}'));go(pg);until(pg,lambda:errtext(pg)!='')
    msg=errtext(pg)
    ok('список недоступен: сервер не вызван, сообщение «не удалось проверить»',ST['dme']==0 and 'проверить' in msg,msg)
    pg.context.close()
    # 5. тексты ошибки регистрации
    pg=newpage(b)
    t=pg.evaluate("[authErr('Database error saving new user'),authErr('registration_restricted'),authErr('Invalid login credentials')]")
    ok('регистрация запрещённой почты: понятный русский текст без английского',all(re.search('[А-Яа-я]',x) for x in t[:2]) and 'Database' not in t[0] and 'restricted' not in t[1],t)
    ok('прежние тексты ошибок не изменились',t[2].startswith('Неверный e-mail'))
    ok('нет ошибок JavaScript',not errs,errs)
    b.close()
n=sum(res.values());print('\nИТОГО %d / %d'%(n,len(res)));sys.exit(0 if n==len(res) else 1)
