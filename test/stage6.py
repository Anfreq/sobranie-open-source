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
    if path.startswith('rpc/is_creator'):return J(True)   # серверная проверка создателя (роль в localStorage не считается)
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
    def page(init,theme='light'):
        pg=b.new_page(viewport={'width':402,'height':874},color_scheme=theme);errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        pg.route('**/maplibre-gl.js',lambda r:r.fulfill(status=200,content_type='application/javascript',body=ML))
        pg.route(re.compile(r'.*(leaflet(\.min)?\.js|\.css)$'),lambda r:r.fulfill(status=200,body=''))
        pg.route('**/rest/v1/**',rest);pg.route('**/auth/v1/**',auth);pg.route('**/storage/v1/**',lambda r:r.fulfill(status=200,body='{}'))
        pg.route(re.compile(r'https://(fonts|tiles|nominatim).*'),lambda r:r.fulfill(status=200,body='[]'))
        pg.add_init_script("localStorage.setItem('sob_lang','\"ru\"');localStorage.setItem('sob_tour2_owner@example.test','true');localStorage.setItem('sob_privOk',JSON.stringify('owner@example.test'));"+init)
        if theme=='dark':pg.add_init_script('localStorage.setItem("sob_theme",JSON.stringify("dark"))')
        pg.goto('http://127.0.0.1:8765/sobranie.html');pg.wait_for_timeout(1800);return pg,errs
    # --- 1. вход: неверный пароль -> ошибка, без демо
    pg,e1=page("")
    pg.fill('#aid','owner@example.test');pg.fill('#apw','wrong12');pg.click('#ago');pg.wait_for_timeout(600)
    ok('вход: Google скрыт, т.к. не настроен на сервере',not pg.is_visible('#lgoogle'));ok('вход: статус «Сервер на связи»','на связи' in pg.inner_text('#lsb'))
    ok('вход: поле без «номера телефона»','телефон' not in pg.inner_text('#authf').lower())
    ok('вход: неверный пароль → понятная ошибка',('Неверный e-mail или пароль' in pg.inner_text('#aerr')));ok('вход: не переключился в демо',not pg.evaluate("!!JSON.parse(localStorage.getItem('sob_user'))"))
    ov=pg.evaluate("(()=>{const a=document.getElementById('aerr').getBoundingClientRect(),b=document.getElementById('aforgot').getBoundingClientRect();return !(a.bottom<=b.top||a.top>=b.bottom||a.right<=b.left||a.left>=b.right)})()");ok('ошибка не пересекается с «Забыли пароль?»',not ov);pg.screenshot(path='/tmp/p4_loginerr.png')
    AUTH['mode']='net';pg.click('#ago');pg.wait_for_timeout(600);ok('вход: нет сети → сообщение про связь','Нет связи' in pg.inner_text('#aerr'))
    AUTH['mode']='good';pg.click('#ago');pg.wait_for_timeout(1500)
    ok('вход: успешно, экран входа скрыт',pg.evaluate("document.getElementById('login').classList.contains('off')"));ok('вход: настоящая сессия',pg.evaluate("(()=>{const s=JSON.parse(localStorage.getItem('sob_sbsess'));return s&&!s.anon&&s.uid==='%s'})()"%U))
    pg.evaluate("show('profile')");pg.wait_for_timeout(1200);t=pg.inner_text('#s-profile');ok('профиль: нет плашки «демо»','без связи с сервером' not in t)
    ok('профиль: реальные счётчики из social_counts',pg.inner_text('#nfr')=='12' and pg.inner_text('#nfg')=='7' and pg.inner_text('#nfd')=='4')
    ok('профиль: запросы на подписку',pg.query_selector('#freq') is not None)
    ok('профиль: приватность',pg.query_selector('#pvpriv') is not None and pg.query_selector('#pvdm') is not None)
    ok('профиль: нет самоназначения «Пастор»','data-rl="pastor"' not in pg.inner_html('#s-profile'))
    # Карточка «Служение» по утверждённой раскладке профиля (этап 1) находится в меню профиля #pfmenu
    pg.wait_for_timeout(800);tm=pg.evaluate("(document.getElementById('pfmenu')||{}).textContent||''")
    ok('профиль: подтверждённая роль видна (меню профиля → Служение)','✔︎ Лидер ячейки' in tm);ok('профиль: «нужны сведения» с текстом проверяющего','Пришли ссылку на сайт церкви' in tm)
    pg.screenshot(path='/tmp/p_profile.png',full_page=False)
    # перезапуск: сессия восстанавливается
    pg.reload();pg.wait_for_timeout(3000);ok('перезапуск: остаётся вход',pg.evaluate("document.getElementById('login').classList.contains('off')"))
    # просроченная сессия + отказ обновления -> экран входа с сообщением (а не анонимное демо)
    pg.evaluate("(()=>{const s=JSON.parse(localStorage.getItem('sob_sbsess'));s.exp=1;localStorage.setItem('sob_sbsess',JSON.stringify(s))})()");
    pg.reload();pg.wait_for_timeout(3500);ok('истёкшая сессия → экран входа',not pg.evaluate("document.getElementById('login').classList.contains('off')"));print('AERR',pg.inner_text('#aerr'));ok('истёкшая сессия → пользователь вышел (не тихое демо)',pg.evaluate("!JSON.parse(localStorage.getItem('sob_user'))") and 'Сессия закончилась' in pg.inner_text('#aerr'))
    # старый «локальный» вход при включённом сервере -> просим войти
    pg2,e2=page("localStorage.setItem('sob_user',JSON.stringify({name:'Антон',email:'a@b.de',role:'user'}));")
    ok('старый демо-вход → просим войти по почте',not pg2.evaluate("document.getElementById('login').classList.contains('off')") and 'нужен вход' in pg2.inner_text('#aerr'))
    pg2.click('#lguest');pg2.wait_for_timeout(500);ok('гость входит только по кнопке',pg2.evaluate("JSON.parse(localStorage.getItem('sob_user')).guest===true"));pg2.close()
    # --- 2. залогиненный: экран «Сейчас», форма, ячейки, модерация
    init=f"localStorage.setItem('sob_user',JSON.stringify({{name:'Антон',email:'owner@example.test',role:'creator',sb:true}}));localStorage.setItem('sob_sbsess',JSON.stringify({{at:'{jwt(U)}',rt:'x',exp:{int(time.time())+3600},uid:'{U}',anon:false}}));"
    for theme in ['light','dark']:
        pg,e=page(init,theme);pg.evaluate("document.querySelector('[data-go=feed]').click()");pg.wait_for_timeout(1500)
        if theme=='light':
            ok('«Сейчас»: нет большой карусели',pg.query_selector('#deck') is None);ok('«Сейчас»: компактные «Скоро рядом»','Скоро рядом' in pg.inner_text('#s-feed'))
            ok('«Сейчас»: зона молитв (Heavenly)',pg.query_selector('#s-feed .pray-zone') is not None);ok('«Сейчас»: библейские вопросы сохранены',pg.query_selector('#s-feed .bible-zone') is not None)
            ok('«Сейчас»: церкви и ячейки','Церкви рядом' in pg.inner_text('#s-feed') and 'Ячейки' in pg.inner_text('#s-feed'))
        pg.screenshot(path=f'/tmp/p_feed_{theme}.png');pg.evaluate("document.querySelector('#s-feed .pray-zone').scrollIntoView()");pg.screenshot(path=f'/tmp/p_pray_{theme}.png')
        pg.evaluate("document.querySelector('[data-go=chats]').click()");pg.wait_for_timeout(700);pg.screenshot(path=f'/tmp/p_chats_{theme}.png')
        pg.evaluate("document.querySelector('[data-go=profile]').click()");pg.wait_for_timeout(1200);pg.screenshot(path=f'/tmp/p_prof_{theme}.png')
        if theme=='light':
            pg.evaluate("document.querySelector('[data-go=map]').click()");pg.wait_for_timeout(500)
            ok('карта: фильтры по 14 категориям',pg.evaluate("document.querySelectorAll('#chips [data-f]').length")>=16)
            pg.evaluate("openMeet(%d)"%(2e9+11));pg.wait_for_timeout(800);t=pg.inner_text('#sheet');ok('карточка: категория, место, ориентир, лимит','Молитвенное собрание' in t and 'Парк' in t and 'у фонтана' in t and 'из 10' in t)
            pg.evaluate("openMeet(%d)"%(2e9+12));pg.wait_for_timeout(800);ok('карточка: мест нет → кнопка заблокирована','Мест нет' in pg.inner_text('#sheet'))
            pg.evaluate("openMeet(%d)"%(2e9+13));pg.wait_for_timeout(900);ok('свое собрание по приглашению: блок «Пригласить»',pg.query_selector('#minv') is not None)
            pg.evaluate("closeSheet();document.getElementById('add').click()");pg.wait_for_timeout(500);t=pg.inner_text('#sheet')
            ok('форма: категория, место, доступ, лимит, ориентир, точка',all(x in pg.inner_html('#sheet') for x in ['id="fc"','id="fp"','id="fv"','id="fcap"','id="fn"','id="fpick"']))
            pg.fill('#ft','Тестовая встреча');pg.select_option('#fc','nature');pg.select_option('#fv','all');pg.fill('#fcap','15');pg.click('#fsave');pg.wait_for_timeout(1500)
            bd=[x[1] for x in posts if x[0].split('?')[0].split('?')[0]=='meets'];ok('форма: отправлено с категорией/местом/лимитом',bd and bd[-1].get('category')=='nature' and bd[-1].get('capacity')==15 and bd[-1].get('place_kind')=='park')
            pg.evaluate("openCell(3)");pg.wait_for_timeout(900);t=pg.inner_text('#sheet');ok('ячейка: страница и «Подать заявку»','Подать заявку' in t and 'Ячейка «Свет»' in t);pg.screenshot(path='/tmp/p_cell.png')
            pg.evaluate("openModPanel('roles')");pg.wait_for_timeout(900);t=pg.inner_text('#sheet');ok('панель проверки: заявка, доказательства, рекомендация, действия',all(x in t for x in ['Борис','Пастор','blagodat.de','Рекомендация','Подтвердить','Запросить сведения','Отклонить','Файл 1']));pg.screenshot(path='/tmp/p_mod.png')
            pg.click('[data-act=rejected]');pg.wait_for_timeout(300);ok('отклонение без причины не отправляется',not any(x[0].startswith('rpc/mod_review_role') for x in posts))
            pg.evaluate("openUser('%s')"%B);pg.wait_for_timeout(1200);t=pg.inner_text('#sheet');ok('чужой профиль: подтверждённая роль + счётчики + собрания','✔︎ Пастор' in t and 'собраний' in t);pg.screenshot(path='/tmp/p_user.png')
            ok('колокольчик уведомлений',pg.evaluate("!!document.getElementById('bell')&&document.getElementById('bell').style.display!=='none'"))
            pg.evaluate("openSearch()");pg.fill('#sq','бор');pg.wait_for_timeout(700);ok('поиск людей','Борис' in pg.inner_text('#sres'))
            # --- этап 6: выбор места, полное обучение, голос
            pg.evaluate("closeSheet();show('map');document.getElementById('add').click()");pg.wait_for_timeout(500)
            pg.fill('#ft','Встреча у фонтана');pg.select_option('#fp','park');pg.click('#fpick');pg.wait_for_timeout(600)
            ok('выбор места: форма не теряется, открыт режим с меткой по центру',pg.query_selector('#pickui .pk-pin') is not None and pg.query_selector('#pkok') is not None and pg.query_selector('#pkme') is not None and pg.query_selector('#pkq') is not None)
            pg.screenshot(path='/tmp/p6_pick.png')
            pg.evaluate("__C={lat:54.325,lng:10.15};__mv.forEach(f=>f())");pg.wait_for_timeout(1000)
            pg.click('#pkok');pg.wait_for_timeout(600)
            ok('выбор места: вернулись в форму с введёнными данными',pg.input_value('#ft')=='Встреча у фонтана' and 'изменить' in pg.inner_text('#fpick'))
            ok('выбор места: координаты точки сохранены',abs(pg.evaluate("__draft().lat")-54.325)<1e-6)
            pg.evaluate("closeSheet()")
            # обучение целиком
            # обучение целиком — согласованное 10-шаговое обучение T3 (старый 37-шаговый TOUR заменён по решению Антона)
            pg.evaluate("tourRestart()");pg.wait_for_timeout(1800)
            ids=[];prog=[];holes=0
            for k in range(80):
                st=pg.evaluate("__T3()")
                if not st:break
                if st['busy']:pg.wait_for_timeout(400);continue
                if not ids or ids[-1]!=st['id']:
                    ids.append(st['id']);prog.append(pg.evaluate("(document.querySelector('#t3 .t3-prog')||{}).textContent||''"))
                    if pg.evaluate("(()=>{const h=document.querySelector('#t3 .t3-hole');return !!h&&h.getBoundingClientRect().width>20})()"):holes+=1
                pg.click('#t3n');pg.wait_for_timeout(1100)
            A=pg.evaluate("(()=>{const g=!!(JSON.parse(localStorage.getItem('sob_user'))||{}).guest;return T3.filter(s=>!(s.acc&&g)&&!(s.guest&&!g)).map(s=>s.id)})()")
            miss=[a for a in A if a not in ids]
            print('   пройдено',len(ids),'из',len(A),'нет:',miss,'подсветок:',holes,prog[:2])
            ok('обучение: показаны все шаги по порядку',not miss and [x for x in ids if x in A]==A)
            ok('обучение: «Шаг N из M»',any(p.startswith('Шаг 1 из') for p in prog) and any(('из %d'%len(A)) in p for p in prog))
            ok('обучение: подсветка у большинства шагов',holes>=len(A)*0.7)
            pg.evaluate("endTour()");pg.wait_for_timeout(500)
            # голос
            v=pg.evaluate("""(()=>{const out=[];const mk=(names)=>{speechSynthesis.getVoices=()=>names.map((n,i)=>({name:n,lang:'ru-RU',default:i==0}))};
              window.SpeechSynthesisUtterance=function(t){this.text=t};const spoken=[];speechSynthesis.speak=u=>spoken.push(u.voice&&u.voice.name);speechSynthesis.cancel=()=>{};
              const say=()=>new Promise(r=>{spoken.length=0;ixSay('Проверка');setTimeout(()=>r(spoken.length?spoken[spoken.length-1]:0),200)});
              return (async()=>{mk(['Milena','Milena (Enhanced)','Yuri','Yuri (Enhanced)']);__voiceReset();out.push(await say());
                mk(['Pavel','Milena','Yuri (Enhanced)']);out.push(await say());
                mk(['Milena','Milena (Enhanced)','Google русский']);__voiceReset();out.push(await say());return out})()})()""")
            print('VOICE',v);ok('голос: один мужской (Yuri Enhanced), женский никогда, без переключения',v[0]=='Yuri (Enhanced)' and v[1]=='Yuri (Enhanced)' and v[2]==0)
        print(theme,'errors:',e[:4]);pg.close()
    pg,e=page("",'dark');pg.evaluate("document.getElementById('lskip')&&document.getElementById('lskip').click()");pg.wait_for_timeout(1500);pg.screenshot(path='/tmp/p_login_dark.png');pg.close();pg,e=page("");pg.evaluate("document.getElementById('lskip')&&document.getElementById('lskip').click()");pg.wait_for_timeout(1500);pg.screenshot(path='/tmp/p_login_light.png');pg.close()
    b.close()
print('ИТОГО',sum(res.values()),'/',len(res))
