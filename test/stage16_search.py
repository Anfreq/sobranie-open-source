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
ML="window.__C={lat:54.33,lng:10.14};window.__mv=[];window.maplibregl={Map:function(){this.on=(e,f)=>{if(e==='load')setTimeout(f,10)};this.once=()=>{};this.remove=()=>{};this.getCenter=()=>({lat:__C.lat,lng:__C.lng});this.flyTo=o=>{__C={lat:o.center[1],lng:o.center[0]};__mv.forEach(f=>f())};this.off=()=>{};this.on=(e,f)=>{if(e==='load')setTimeout(f,10);if(e==='moveend')__mv.push(f)};this.getZoom=()=>12;this.setStyle=()=>{};this.getStyle=()=>({layers:[]});this.addLayer=()=>{};this.getLayer=()=>null;this.fitBounds=(b)=>{window.__fit=b};window.__ML=this;this.__src={};this.__lay={};this.isStyleLoaded=()=>true;this.getSource=id=>this.__src[id]?{setData:d=>{this.__src[id].data=d}}:undefined;this.addSource=(id,o)=>{this.__src[id]=o};this.removeSource=id=>{delete this.__src[id]};this.getLayer=id=>this.__lay[id];this.removeLayer=id=>{delete this.__lay[id]};this.addLayer=(l)=>{this.__lay[l.id]=l};this.setLayoutProperty=()=>{};this.setPaintProperty=()=>{};this.setTerrain=t=>{window.__terrain=t};this.easeTo=()=>{};this.getStyle=()=>({layers:[{id:'water',type:'fill'},{id:'label',type:'symbol'}]})},Marker:function(o){this.el=o.element;this.el.style.position='absolute';this.setLngLat=p=>{this.el.style.left=(201+(p[0]-__C.lng)*2400)+'px';this.el.style.top=(437-(p[1]-__C.lat)*4000)+'px';return this};this.addTo=()=>{document.getElementById('map').appendChild(this.el);return this};this.remove=()=>this.el.remove()},LngLatBounds:function(){this.extend=()=>this}};"
now=int(time.time()*1000)
iso=lambda ms:time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime(ms/1000))
MEETS=[{"id":11,"uid":B,"t":"Молитва в парке","type":"pray","category":"prayer","place_kind":"park","place_note":"у фонтана","capacity":10,"going":3,"lat":54.32,"lng":10.13,"area":"Центр","lang":"Русский","host":"Борис","nick":"boris","about":"","starts_at":iso(now-1800e3),"ends_at":iso(now+3600e3),"vis":"all"},
 {"id":12,"uid":B,"t":"Ячейка «Свет»","type":"home","category":"cell","place_kind":"home","capacity":2,"going":2,"lat":54.33,"lng":10.15,"area":"Гаарден","lang":"Русский","host":"Борис","nick":"boris","about":"","starts_at":iso(now+86400e3),"ends_at":iso(now+93600e3),"vis":"approved"},
 {"id":13,"uid":U,"t":"Разбор Иоанна","type":"book","category":"bible","place_kind":"cafe","going":1,"lat":54.31,"lng":10.12,"area":"Вик","lang":"Русский","host":"Антон","nick":"anton","about":"","starts_at":iso(now+2*86400e3),"ends_at":iso(now+2*86400e3+7200e3),"vis":"invite"}]
MEETS+=[{"id":200+i,"uid":B,"t":"Тест "+c,"type":"cross","category":c,"place_kind":"church","going":1,"lat":54.30+i*0.004,"lng":10.10+i*0.006,"area":"Киль","lang":"Русский","host":"Борис","starts_at":iso(now+(i+1)*3600e3),"ends_at":iso(now+(i+2)*3600e3),"vis":"all"} for i,c in enumerate(['service', 'cell', 'prayer', 'bible', 'youth', 'worship', 'evangel', 'fellowship', 'charity', 'nature', 'conference', 'family', 'kids', 'other'])]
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
    if path.startswith('church_catalog?select=id,name'):return J([{"id":501,"name":"Евангелическая церковь Берлина","denomination":"evangelical","lat":52.52,"lng":13.40,"street":"Unter den Linden","housenumber":"1","city":"Berlin"}] if 'Berlin' in r.request.url or '%D0%91%D0%B5%D1%80' in r.request.url else [])
    if path.startswith('meets?select=id,uid'):return J(MEETS)  # контракт: клиент читает явный список колонок (MEET_COLS)
    if path.startswith('rpc/meet_hosts'):return J([{'id':m.get('id'),'host':m.get('host',''),'nick':m.get('nick','')} for m in MEETS])  # имя ведущего — только через RPC
    if path.startswith('meets?select=*'):return J(MEETS)
    if path.startswith('meets?select=place_photo'):return J([{"place_photo":None}])
    if path.startswith('notifications'):return J([{"id":1,"kind":"verification","title":"Нужны дополнительные сведения","body":"Пришли ссылку","ref":"role:1","read":False,"created_at":"2026-11-27T11:00:00Z"}])
    if path.startswith('cells?select=id'):return J([{"id":4,"name":"Моя ячейка","leader":U,"members":3,"access":"open","ckind":"permanent","lang":"Русский","area":"Вик","schedule":[{"d":(time.localtime().tm_wday+2)%7,"t":"19:00","n":"Встреча ячейки"}],"lat":54.335,"lng":10.13},{"id":3,"name":"Ячейка «Свет»","leader":B,"members":5,"access":"closed","ckind":"permanent","lang":"Русский","area":"Гаарден","schedule":[{"d":3,"t":"19:00","n":"Встреча"}],"lat":54.33,"lng":10.15}])
    if path.startswith('profiles_public?select=uid,name,nick,photo,kind,verified&uid=eq.'+B):return J([{"uid":B,"name":"Борис","nick":"boris","kind":"pastor","private":False}])
    if path.startswith('role_verifications?select=role,church_id'):return J([{"role":"pastor","church_id":7}])
    if path.startswith('meet_series') and m=='POST':return J([{"id":5}])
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


    import time as T
    EXT=[];FAIL={'photon':False}
    def F(lon,lat,**p):return {"geometry":{"coordinates":[lon,lat]},"properties":p}
    # Макет Photon, повторяющий поведение настоящего сервиса: с сильной привязкой к центру карты (Киль)
    # первыми идут местные объекты с похожим названием, без привязки — значимые места мира.
    LOCAL={'Schleswig-Holstein':[F(10.13,54.32,name="Schleswig-Holstein-Straße",type="street",city="Kiel",osm_type="W",osm_id=1),F(9.8,54.2,name="Schleswig-Holstein",type="state",country="Deutschland",osm_type="R",osm_id=51529,extent=[7.86,55.06,11.31,53.36])],
      'California':[F(10.14,54.33,name="California",type="house",street="Holstenstraße",housenumber="2",city="Kiel",osm_key="amenity",osm_value="restaurant",osm_type="N",osm_id=7)],
      'Baden-Württemberg':[F(9.0,48.6,name="Baden-Württemberg",type="state",country="Deutschland",osm_type="R",osm_id=62611,extent=[7.5,49.79,10.5,47.53])],
      'Kiel':[F(10.13,54.32,name="Kiel",type="city",state="Schleswig-Holstein",country="Deutschland",osm_type="R",osm_id=27021,extent=[10.03,54.43,10.25,54.25])],
      'Stuttgart':[F(9.18,48.78,name="Stuttgart",type="city",state="Baden-Württemberg",country="Deutschland",osm_type="R",osm_id=2793104,extent=[9.03,48.87,9.32,48.69])],
      'London':[F(10.12,54.31,name="London-Bar",type="house",city="Kiel",osm_key="amenity",osm_value="bar",osm_type="N",osm_id=9),F(-0.1276,51.507,name="London",type="city",country="United Kingdom",osm_type="R",osm_id=65606,extent=[-0.51,51.69,0.33,51.28])],
      # реальный ответ Photon 01.12.2026 с привязкой к Килю: первыми идут дома/кафе «Kyiv», город — ниже
      'Kyiv':[F(2.60,46.35,name="Kyiv",type="house",city="Montluçon",osm_type="N",osm_id=91),F(22.29,48.62,name="Kyiv",type="house",city="Ужгород",osm_type="N",osm_id=92),F(30.52,50.45,name="Київ",type="city",country="Україна",osm_type="R",osm_id=421866,extent=[30.23,50.59,30.83,50.21])],
      'Київ':[F(30.52,50.45,name="Київ",type="city",country="Україна",osm_type="R",osm_id=421866,extent=[30.23,50.59,30.83,50.21]),F(29.9,50.0,name="Київська область",type="state",country="Україна",osm_type="R",osm_id=71248)],
      'Stuttgart':[F(9.18,48.78,name="Stuttgart",type="city",state="Baden-Württemberg",country="Deutschland",osm_type="R",osm_id=2793104,extent=[9.03,48.87,9.32,48.69])],
      'Arnold-Heller-Straße 3, 24105 Kiel':[F(10.1352,54.3305,type="house",street="Arnold-Heller-Straße",housenumber="3",postcode="24105",city="Kiel",osm_type="N",osm_id=11)],
      # реальный ответ: здания с этим индексом первыми, сам индекс третьим
      '24105 Kiel':[F(10.11,54.35,name="Christian-Albrechts-Universität zu Kiel",type="house",postcode="24105",city="Kiel",osm_type="W",osm_id=31),F(10.135,54.33,name="Universitätsklinikum Schleswig-Holstein - Campus Kiel",type="house",postcode="24105",city="Kiel",osm_type="W",osm_id=32),F(10.136,54.3325,name="24105",type="other",city="Kiel",osm_type="R",osm_id=33)]}
    WORLD={'Schleswig-Holstein':[F(9.8,54.2,name="Schleswig-Holstein",type="state",country="Deutschland",osm_type="R",osm_id=51529,extent=[7.86,55.06,11.31,53.36])],
      'California':[F(-119.27,37.27,name="California",type="state",country="United States",osm_type="R",osm_id=165475,extent=[-124.48,42.0,-114.13,32.53])],
      'London':[F(-0.1276,51.507,name="London",type="city",country="United Kingdom",osm_type="R",osm_id=65606,extent=[-0.51,51.69,0.33,51.28])]}
    from urllib.parse import urlparse,parse_qs
    def ext(r):
        u=r.request.url;EXT.append((T.time(),u));J=lambda d:r.fulfill(status=200,content_type='application/json',body=json.dumps(d),headers={'Access-Control-Allow-Origin':'*'})
        if 'photon' in u:
            if FAIL['photon']:return r.fulfill(status=503,body='busy',headers={'Access-Control-Allow-Origin':'*'})
            q=parse_qs(urlparse(u).query)['q'][0];biased='lat=' in u
            feats=(LOCAL if biased else WORLD).get(q, LOCAL.get(q,[]))
            if not biased and q not in WORLD:feats=[f for f in LOCAL.get(q,[]) if f['properties'].get('type') in ('state','country','city')]
            return J({"features":feats})
        if 'nominatim' in u and '/search' in u:
            q=parse_qs(urlparse(u).query).get('q',[''])[0]
            if '24105' in q:return J([{"lat":"54.3325","lon":"10.1360","name":"","display_name":"24105, Ravensberg, Kiel, Schleswig-Holstein, Deutschland","category":"boundary","type":"postal_code","addresstype":"postcode","boundingbox":["54.32","54.345","10.11","10.15"]}])
            if 'Arnold' in q:return J([{"lat":"54.33051","lon":"10.13521","name":"","display_name":"3, Arnold-Heller-Straße, Ravensberg, Kiel, 24105, Deutschland","category":"place","type":"house","addresstype":"place","boundingbox":["54.3304","54.3306","10.1351","10.1353"]}])
            if 'Kiel' in q:return J([{"lat":"54.32","lon":"10.13","name":"Kiel","display_name":"Kiel, Schleswig-Holstein, Deutschland","category":"boundary","type":"administrative","addresstype":"city","boundingbox":["54.25","54.43","10.03","10.25"]}])
            return J([])
        return r.continue_()
    AUTH['mode']='good';pg,errs=page("Object.defineProperty(navigator,'hardwareConcurrency',{get:()=>8});localStorage.setItem('sob_pos','[54.323,10.123]');")
    pg.route(re.compile(r'https://(photon\.komoot\.io|nominatim\.openstreetmap\.org/search).*'),ext)
    pg.fill('#aid','owner@example.test');pg.fill('#apw','secret12');pg.click('#ago');pg.wait_for_timeout(2500)
    pg.evaluate("show('map')");pg.wait_for_timeout(500)
    def search(q,wait=3200):
        pg.fill('#msearch','');pg.wait_for_timeout(50);pg.click('#msearch');pg.keyboard.type(q,delay=15);pg.wait_for_timeout(wait)
        return pg.inner_text('#sres')
    def first_place():
        return pg.evaluate("(()=>{const it=__mapSearch.items().find(x=>x.kind==='place'||x.kind==='osmchurch');return it&&{name:it.name,type:it.type,lat:it.lat,lng:it.lng}})()")
    def pick_first_place():
        i=pg.evaluate("__mapSearch.items().findIndex(x=>x.kind==='place'||x.kind==='osmchurch')")
        if i<0:return None
        pg.evaluate("window.__fit=null");pg.click(f'#sres [data-sr="{i}"]');pg.wait_for_timeout(1900)
        return pg.evaluate("window.__fit?[(window.__fit[0][1]+window.__fit[1][1])/2,(window.__fit[0][0]+window.__fit[1][0])/2]:[__C.lat,__C.lng]")
    CASES=[('Kiel','city',54.32,10.13),('Stuttgart','city',48.78,9.18),('Schleswig-Holstein','state',54.2,9.8),('Baden-Württemberg','state',48.6,9.0),
           ('California','state',37.27,-119.27),('Штутгарт','city',48.78,9.18),('Киев','city',50.45,30.52),('London','city',51.5,-0.12),('Kyiv','city',50.45,30.52),('Arnold-Heller-Straße 3, 24105 Kiel','house',54.3305,10.1352)]
    for q,ty,la,ln in CASES:
        t=search(q);fp=first_place();print('  ',q,'→',fp)
        ok(f'«{q}»: первым идёт нужное место ({ty})',fp and fp['type']==ty and abs(fp['lat']-la)<.6 and abs(fp['lng']-ln)<.6)
        c=pick_first_place()
        # для регионов и городов камера вписывает границы (fitBounds в макете центрирует), для адреса — полёт к точке
        ok(f'«{q}»: после выбора карта переместилась к месту',c and abs(c[0]-la)<2.5 and abs(c[1]-ln)<3.5)
    ph=[u for _,u in EXT if 'photon' in u]
    ok('Photon: мягкая привязка к карте (zoom + location_bias_scale=0.6)',any('location_bias_scale=0.6' in u and '&zoom=' in u for u in ph))
    ok('Photon: для названий стран/земель/городов — дополнительный запрос без привязки',any('lat=' not in u and 'California' in u for u in ph))
    ok('Photon: для адреса с номером дома второй запрос не делается',not any('lat=' not in u and 'Arnold' in u for u in ph))
    ts=sorted(t for t,u in EXT if 'photon' in u);gap=min([b-a for a,b in zip(ts,ts[1:])] or [9])
    ok(f'Photon: не чаще 1 запроса в секунду (мин. интервал {gap:.2f} с)',gap>=1.0)
    # почтовый индекс: Photon находит только город → предлагается точный поиск (Nominatim, по нажатию)
    t=search('24105 Kiel');fp=first_place();print('   индекс первым:',fp)
    ok('«24105 Kiel»: первым идёт сам индекс, а не здания',fp and fp['name']=='24105')
    ok('«24105 Kiel»: есть кнопка «Найти точный адрес»','Найти точный адрес' in t)
    n0=len([u for _,u in EXT if 'nominatim' in u]);ok('Nominatim не вызывается во время ввода (правило сервиса)',n0==0)
    pg.click('#sres [data-more]');pg.wait_for_timeout(2500);t=pg.inner_text('#sres');print('   индекс:',t.replace('\n',' | ')[:160])
    ok('«24105 Kiel»: точный поиск находит индекс','24105' in t)
    c=pick_first_place();ok('«24105 Kiel»: карта переместилась к индексу',c and abs(c[0]-54.33)<.05 and abs(c[1]-10.136)<.05)
    # Enter = точный поиск
    pg.fill('#msearch','');pg.click('#msearch');pg.keyboard.type('Arnold-Heller-Straße 3 Kiel');pg.keyboard.press('Enter');pg.wait_for_timeout(2600)
    ok('Enter запускает точный поиск адреса',any('nominatim' in u and 'Arnold' in u for _,u in EXT))
    # кириллица без перевода и без совпадений → кнопка «Найти точно» (Nominatim понимает русские названия)
    t=search('Нигдебург');ok('кириллица без совпадений: кнопка «Найти точно»','Найти точно' in t)
    ok('«Штутгарт» уходит в Photon как Stuttgart',any('q=Stuttgart' in u for _,u in EXT if 'photon' in u))
        # Photon недоступен
    FAIL['photon']=True;pg.evaluate("localStorage.removeItem('sob_geoCache')")
    t=search('Hamburg');print('   сбой:',t.replace('\n',' | ')[:200])
    ok('Photon недоступен: понятное сообщение и кнопка «Искать везде»','недоступны' in t and 'Искать везде' in t)
    pg.click('#sres [data-more]');pg.wait_for_timeout(2500);ok('резерв: поиск через Nominatim по нажатию работает',any('nominatim' in u and 'Hamburg' in u for _,u in EXT))
    FAIL['photon']=False
    print('   cache',[k for k in pg.evaluate("Object.keys(JSON.parse(localStorage.getItem('sob_geoCache')||'{}'))") if 'hamburg' in k.lower()]);ok('пустые/ошибочные ответы не кэшируются',not any('hamburg' in k.lower() and not k.startswith('cat') for k in pg.evaluate("Object.keys(JSON.parse(localStorage.getItem('sob_geoCache')||'{}'))")))
    # собрания и церкви из каталога — как раньше
    t=search('Берлин',2600);ok('церкви из каталога в результатах',"Церкви из каталога".lower() in t.lower())
    print('   errors',errs[:3]);ok('нет ошибок JavaScript',not errs)
    b.close()
print('ИТОГО',sum(res.values()),'/',len(res))
