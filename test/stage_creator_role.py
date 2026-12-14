"""Права создателя и PRO: только серверная проверка is_creator (app_admins по auth.uid()).
Адрес владельца в клиенте не используется; подмена localStorage, отказ сервера,
отсутствие сессии и отзыв прав не дают и не сохраняют права. Каждый сценарий
проверяет, что запрос к серверу действительно был сделан (или не был)."""
import json,time,base64,subprocess,atexit,os,re,sys
from playwright.sync_api import sync_playwright
ROOT=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..')
res={}
def ok(k,v):
    res[k]=bool(v);print(('✓ ' if v else '✗ ')+k)

# ---- статика ----
src=open(os.path.join(ROOT,'src','app.js'),encoding='utf-8').read()
ok('статика: адреса владельца нет в src/app.js',"owner-example" not in src)
ok('статика: константы CREATOR нет',not re.search(r'\bCREATOR\b',src))
ok('статика: права создателя и PRO читаются с сервера (rpcBool is_creator, is_pro)',"rpcBool('is_creator')" in src and "rpcBool('is_pro')" in src and "rpc/'+name" in src)
ok('статика: isCreator опирается только на ROLE из ответа сервера',"isCreator=()=>!!(ROLE.creator" in src)
ok('статика: PRO отделён от роли: isPro читает только ROLE.pro',"!!ROLE.pro" in src and "store.get('pro_'" not in src)

# ---- сервер для браузера ----
_srv=subprocess.Popen(['python3','-m','http.server','8766','--bind','127.0.0.1'],cwd=os.path.join(ROOT,'dist'),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
atexit.register(_srv.kill);time.sleep(1)
U='00000000-0000-0000-0000-0000000000c1'
def jwt(email):
    e=lambda d:base64.urlsafe_b64encode(d).decode().rstrip('=')
    return e(b'{"alg":"HS256"}')+'.'+e(json.dumps({"sub":U,"exp":int(time.time())+3600,"email":email}).encode())+'.x'
CORS={'Access-Control-Allow-Origin':'*','Access-Control-Allow-Headers':'*','Access-Control-Allow-Methods':'GET,POST,OPTIONS'}
S={'mode':'false','calls':[],'pro':'false','pro_calls':[]}   # mode (is_creator): true | false | 403 | error; pro (is_pro): true | false | 404 | 500 | error
def rest(r):
    if r.request.method=='OPTIONS':return r.fulfill(status=204,headers=CORS,body='')
    path=r.request.url.split('/rest/v1/')[1]
    if path.startswith('rpc/is_creator'):
        S['calls'].append(r.request.headers.get('authorization',''))
        if S['mode']=='403':return r.fulfill(status=403,headers=CORS,content_type='application/json',body='{"message":"denied"}')
        if S['mode']=='error':return r.abort()
        return r.fulfill(status=200,headers=CORS,content_type='application/json',body='true' if S['mode']=='true' else 'false')
    if path.startswith('rpc/is_pro'):
        S['pro_calls'].append(r.request.headers.get('authorization',''))
        if S['pro']=='404':return r.fulfill(status=404,headers=CORS,content_type='application/json',body='{"message":"function not found"}')
        if S['pro']=='500':return r.fulfill(status=500,headers=CORS,content_type='application/json',body='{"message":"boom"}')
        if S['pro']=='error':return r.abort()
        return r.fulfill(status=200,headers=CORS,content_type='application/json',body='true' if S['pro']=='true' else 'false')
    return r.fulfill(status=200,headers=CORS,content_type='application/json',body='[]')
def mk_page(b,email,session=True,local_role='user',local_pro=False):
    pg=b.new_page(viewport={'width':393,'height':760},is_mobile=True,has_touch=True)
    pg.route('**/maplibre-gl.js',lambda r:r.fulfill(status=200,content_type='application/javascript',body='window.maplibregl={Map:function(){const n=()=>{};const o=new Proxy({},{get:(t,k)=>k==="getCenter"?()=>({lat:0,lng:0}):k==="getZoom"?()=>10:k==="getCanvas"?()=>({style:{}}):(k==="getSource"||k==="getLayer")?()=>null:n})};return o},NavigationControl:function(){},ScaleControl:function(){},GeolocateControl:function(){},AttributionControl:function(){}}'))
    pg.route(re.compile(r'.*(leaflet(\.min)?\.js|\.css)$'),lambda r:r.fulfill(status=200,body=''))
    pg.route('**/rest/v1/**',rest)
    pg.route('**/auth/v1/**',lambda r:r.fulfill(status=200,headers=CORS,content_type='application/json',body='{}'))
    pg.route(re.compile(r'https://(fonts|tiles|nominatim|photon|router).*'),lambda r:r.fulfill(status=200,body='[]'))
    init=("localStorage.setItem('sob_lang','\"ru\"');"
          f"localStorage.setItem('sob_user',JSON.stringify({{name:'Тест',email:'{email}',role:'{local_role}',pro:{'true' if local_pro else 'false'},sb:true}}));")
    if session:
        init+=(f"localStorage.setItem('sob_sbsess',JSON.stringify({{at:'{jwt(email)}',rt:'r1',exp:{int(time.time())+3600},uid:'{U}',anon:false,email:'{email}'}}));")
    pg.add_init_script(init)
    S['calls']=[];S['pro_calls']=[]
    pg.goto('http://127.0.0.1:8766/sobranie.html');pg.wait_for_timeout(1600)
    return pg
def profile(pg):
    pg.evaluate("show('profile')");pg.wait_for_timeout(700)
    txt=pg.inner_text('#s-profile') or ''
    return {'admin':pg.query_selector('#admin') is not None,'label':'Создатель приложения' in txt}
with sync_playwright() as p:
    b=p.chromium.launch()
    # A. обычный пользователь: сервер говорит нет
    S['mode']='false';pg=mk_page(b,'user@example.test');st=profile(pg)
    ok('A обычный пользователь: сервер опрошен с токеном сессии',len(S['calls'])>0 and S['calls'][0].startswith('Bearer '))
    ok('A обычный пользователь: панели создателя нет',not st['admin'] and not st['label'])
    pg.close()
    # B. администратор: сервер подтверждает
    S['mode']='true';pg=mk_page(b,'admin@example.test');st=profile(pg)
    ok('B администратор: сервер опрошен',len(S['calls'])>0)
    ok('B администратор: панель создателя видна',st['admin'] and st['label'])
    pg.close()
    # C. отказ сервера (403) при локальной роли creator: доступ закрыт
    S['mode']='403';pg=mk_page(b,'admin@example.test',local_role='creator',local_pro=True);st=profile(pg)
    ok('C отказ сервера 403 при подмене роли: сервер опрошен',len(S['calls'])>0)
    ok('C отказ сервера 403: панели создателя нет',not st['admin'] and not st['label'])
    pg.close()
    # D. сбой сети при подмене роли: доступ закрыт
    S['mode']='error';pg=mk_page(b,'admin@example.test',local_role='creator',local_pro=True);st=profile(pg)
    ok('D сбой сети: сервер опрошен',len(S['calls'])>0)
    ok('D сбой сети: панели создателя нет',not st['admin'] and not st['label'])
    pg.close()
    # E. нет сессии Supabase: сервер не опрашивается, права не выдаются
    S['mode']='true';pg=mk_page(b,'admin@example.test',session=False,local_role='creator',local_pro=True);st=profile(pg)
    ok('E нет сессии: запрос к is_creator не отправлялся',len(S['calls'])==0)
    ok('E нет сессии: панели создателя нет даже при подмене роли',not st['admin'] and not st['label'])
    pg.close()
    # F. подмена клиентского состояния при сервере false
    S['mode']='false';pg=mk_page(b,'user@example.test',local_role='creator',local_pro=True);st=profile(pg)
    ok('F подмена localStorage (creator, pro): сервер опрошен',len(S['calls'])>0)
    ok('F подмена localStorage: панели создателя нет',not st['admin'] and not st['label'])
    pg.close()
    # G. отзыв прав: сервер true, затем false; при возврате в приложение права сняты
    S['mode']='true';pg=mk_page(b,'admin@example.test');st=profile(pg)
    ok('G до отзыва: панель создателя есть',st['admin'])
    S['mode']='false';pg.evaluate("document.dispatchEvent(new Event('visibilitychange'))");pg.wait_for_timeout(1500)
    st=profile(pg)
    ok('G после отзыва на сервере: панель создателя исчезла',not st['admin'] and not st['label'])
    pg.close()
    # H. перезагрузка: права выдаются заново с сервера, не из памяти браузера
    S['mode']='true';pg=mk_page(b,'admin@example.test');pg.reload();pg.wait_for_timeout(1600);st=profile(pg)
    ok('H перезагрузка администратора: сервер опрошен снова',len(S['calls'])>0)
    ok('H перезагрузка администратора: панель создателя на месте',st['admin'])
    pg.close()
    # I. разделение: админ без PRO — панель есть, PRO не запрашивается как админский признак
    S['mode']='true';S['pro']='false';pg=mk_page(b,'admin@example.test');st=profile(pg)
    ok('I админ без PRO: панель создателя есть',st['admin'])
    ok('I админ без PRO: is_pro запрошен отдельно с токеном',len(S['pro_calls'])>0 and S['pro_calls'][0].startswith('Bearer '))
    pg.close()
    # J. сбой is_pro (404 нет функции, 500, сеть) не отзывает админские права и не падает
    for mode in ('404','500','error'):
        S['mode']='true';S['pro']=mode;pg=mk_page(b,'admin@example.test');st=profile(pg)
        ok(f'J is_pro={mode}: панель создателя остаётся (права отдельны от PRO)',st['admin'])
        ok(f'J is_pro={mode}: приложение живо, профиль открывается',pg.query_selector('#s-profile') is not None)
        pg.close()
    # K. PRO не выдаётся по локальному флагу: сервер говорит нет, в localStorage pro=true
    S['mode']='false';S['pro']='false';pg=mk_page(b,'user@example.test',local_pro=True);st=profile(pg)
    ok('K локальный флаг PRO при ответе is_pro=false: сервер опрошен',len(S['pro_calls'])>0)
    ok('K локальный флаг PRO: административных прав нет',not st['admin'])
    pg.close()
    # L. PRO-запрос сервера без сессии не отправляется
    S['mode']='true';S['pro']='true';pg=mk_page(b,'admin@example.test',session=False);st=profile(pg)
    ok('L без сессии: is_pro не отправлялся',len(S['pro_calls'])==0)
    pg.close()
    b.close()
bad=[k for k,v in res.items() if not v]
print(f"ИТОГО {len(res)-len(bad)} / {len(res)}")
sys.exit(1 if bad else 0)
