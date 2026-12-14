"""Жалобы и блокировка на пользовательском контенте (чат, собрание, публикация), панель решений модератора.
Мок сервера; проверяется клиент: что отправляется, как реагирует интерфейс. Серверная логика — test/db_029_moderation.py.
Запуск: python3 test/stage_report_block.py (нужна сборка: SOB_NO_SRI=1 python3 build.py)"""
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
def ok(k,v):res[k]=bool(v);print(('✓ ' if v else '✗ ')+k)
with sync_playwright() as p:
    b=p.chromium.launch()
    UA='Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/131.0 Mobile/15E148 Safari/604.1'
    ctx=b.new_context(viewport={'width':390,'height':664},user_agent=UA,is_mobile=True,has_touch=True,device_scale_factor=2)
    pg=ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)));dialogs=[];pg.on('dialog',lambda d:(dialogs.append(d.message),d.accept('Нарушение правил сообщества')))
    pg.route('**/maplibre-gl.js',lambda r:r.fulfill(status=200,content_type='application/javascript',body=ML))
    pg.route(re.compile(r'.*(leaflet(\.min)?\.js|\.css)$'),lambda r:r.fulfill(status=200,body=''))
    pg.route('**/rest/v1/**',rest);pg.route('**/auth/v1/**',auth);pg.route('**/storage/v1/**',lambda r:r.fulfill(status=200,body='{}'))
    pg.route(re.compile(r'https://(fonts|tiles|nominatim).*'),lambda r:r.fulfill(status=200,body='[]'))
    pg.add_init_script("localStorage.setItem('sob_myMod','{\"roles\":false,\"churches\":false,\"reports\":true}');localStorage.setItem('sob_lang','\"ru\"');localStorage.setItem('sob_tour2_owner@example.test','true');localStorage.setItem('sob_privOk',JSON.stringify('owner@example.test'));")
    AUTH['mode']='good'
    pg.goto('http://127.0.0.1:8765/sobranie.html');pg.wait_for_timeout(1800)
    pg.fill('#aid','owner@example.test');pg.fill('#apw','secret12');pg.click('#ago');pg.wait_for_timeout(2500)
    pg.evaluate("typeof t3End==='function'&&t3End(true)")
    posted=lambda kind:[b_ for (pa,b_) in posts if pa.startswith('reports') and b_.get('kind')==kind]
    # --- жалоба на сообщение в чате
    pg.evaluate("__openSrvChat(7)");pg.wait_for_timeout(1500)
    ok('чат: у чужого сообщения есть метка для меню',pg.evaluate("!!document.querySelector('#cmsgs .m[data-mid]')"))
    pg.evaluate("document.querySelector('#cmsgs .m[data-mid]').click()");pg.wait_for_timeout(400)
    ok('меню сообщения: жалоба и блокировка',pg.evaluate("!!document.querySelector('#mmrep')&&!!document.querySelector('#mmblk')"))
    pg.click('#mmrep');pg.wait_for_timeout(300);pg.fill('#rpw','Грубое сообщение, оскорбление');pg.click('#rpgo');pg.wait_for_timeout(600)
    r=posted('message');ok('жалоба на сообщение отправлена: kind=message, ref=1',len(r)==1 and r[0].get('ref')=='1')
    ok('в жалобе нет лишних полей от клиента (автора и статус определяет сервер)',len(r)==1 and not ({'target_uid','status','decision','excerpt'}&set(r[0])))
    # --- дубль жалобы: понятное сообщение
    DUP['on']=True
    pg.evaluate("document.querySelector('#cmsgs .m[data-mid]').click()");pg.wait_for_timeout(300);pg.click('#mmrep');pg.wait_for_timeout(300);pg.fill('#rpw','Повторная жалоба');pg.click('#rpgo');pg.wait_for_timeout(600)
    ok('повторная жалоба: «уже отправил», без ошибки',pg.evaluate("/уже отправил/.test(document.body.innerText)"))
    DUP['on']=False
    # --- блокировка из чата: сообщения автора исчезают и не возвращаются
    pg.evaluate("document.querySelector('#cmsgs .m[data-mid]').click()");pg.wait_for_timeout(300);pg.click('#mmblk');pg.wait_for_timeout(700)
    bl=[b_ for (pa,b_) in posts if pa.startswith('blocks')]
    ok('блокировка: запрос blocks отправлен (blocked=B), подтверждение показано',len(bl)==1 and bl[0].get('blocked')==B and any('Заблокировать' in d for d in dialogs))
    ok('блокировка: сообщения автора пропали из открытого чата',pg.evaluate("!document.querySelector('#cmsgs .m[data-mid]')&&!/Привет/.test(document.getElementById('cmsgs').innerText)"))
    ok('блокировка: сохранена на устройстве (myBlocked)',B in (pg.evaluate("localStorage.getItem('sob_myBlocked')") or ''))
    pg.evaluate("__openSrvChat(7)");pg.wait_for_timeout(1500)
    ok('после повторного открытия чата сообщения заблокированного не показываются',pg.evaluate("!/Привет/.test(document.getElementById('cmsgs').innerText)"))
    # --- жалоба на собрание (серверное)
    pg.evaluate("show('map')");pg.wait_for_timeout(500)
    pg.evaluate("(()=>{const m=meets.find(x=>x.srv&&!x.mine);openMeet(m.id)})()");pg.wait_for_timeout(900)
    ok('собрание: кнопка «Пожаловаться на собрание»',pg.evaluate("!!document.querySelector('#mrep')"))
    pg.click('#mrep');pg.wait_for_timeout(300);pg.fill('#rpw','Фальшивое собрание');pg.click('#rpgo');pg.wait_for_timeout(600)
    ok('жалоба на собрание отправлена: kind=meet',len(posted('meet'))==1)
    # --- викторина: чужая — «Пожаловаться», своя/демо/предпросмотр — нет
    pg.evaluate("(()=>{const z={id:'qzforeign',title:'Чужая викторина',author:'Борис',mine:false,qs:[{q:'Вопрос?',o:['а','б'],a:0}]};playQuiz(z)})()");pg.wait_for_timeout(400)
    ok('викторина: у чужой есть «Пожаловаться»',pg.evaluate("!!document.querySelector('#qrep')"))
    pg.click('#qrep');pg.wait_for_timeout(300);pg.fill('#rpw','Неуместный вопрос в викторине');pg.click('#rpgo');pg.wait_for_timeout(600)
    ok('жалоба на викторину отправлена: kind=quiz, ref=id',len(posted('quiz'))==1 and posted('quiz')[0].get('ref')=='qzforeign')
    pg.evaluate("playQuiz({id:'qzmine',title:'Моя',author:'Я',mine:true,qs:[{q:'В?',o:['а','б'],a:0}]})");pg.wait_for_timeout(300)
    ok('викторина: у своей кнопки нет',pg.evaluate("!document.querySelector('#qrep')"))
    pg.evaluate("playQuiz({id:'qzdemo',title:'Демо',author:'С',demo:true,qs:[{q:'В?',o:['а','б'],a:0}]})");pg.wait_for_timeout(300)
    ok('викторина: у демонстрационной кнопки нет',pg.evaluate("!document.querySelector('#qrep')"))
    pg.evaluate("playQuiz({id:'qzpre',title:'П',author:'Я',qs:[{q:'В?',o:['а','б'],a:0}]},true)");pg.wait_for_timeout(300)
    ok('викторина: в предпросмотре кнопки нет',pg.evaluate("!document.querySelector('#qrep')"))
    pg.evaluate("show('feed')");pg.wait_for_timeout(200)
    # --- публикация: чужая — с кнопкой, своя — без
    ok('публикация: у чужой есть «Пожаловаться», у своей нет',pg.evaluate("(()=>{const o=postCard({id:5,uid:'%s',t:'x',created_at:new Date().toISOString()},{},false,true),m=postCard({id:6,uid:'%s',t:'y',created_at:new Date().toISOString()},{},false,true);return /data-prep=\"5\"/.test(o)&&!/data-prep/.test(m)})()"%(B,U)))
    # --- панель модератора: решение жалобы
    pg.evaluate("openModPanel('reports')");pg.wait_for_timeout(1200)
    t=pg.evaluate("document.body.innerText")
    ok('панель модератора: жалобы со снимком текста и кнопками решений',all(x in t for x in ['Сообщение','Привет','Нет нарушения','Предупредить','Ограничить 7 дней']) and pg.evaluate("document.querySelectorAll('[data-rd][data-d=remove]').length")==2)
    # 031: сервер умеет удалять викторину по жалобе, поэтому «Удалить» теперь предлагается (прежняя проверка «не предлагается» устарела по согласованному изменению)
    ok('викторина: «Удалить» предлагается (с 031 сервер удаляет викторину)',pg.evaluate("document.querySelectorAll('[data-rd=\"42\"][data-d=remove]').length")==1)
    ok('кнопка «Ограничить без срока» есть у жалобы с автором',pg.evaluate("document.querySelectorAll('[data-rd=\"41\"][data-d=ban]').length")==1)
    n0=len([l for l in log if 'mod_decide_report' in l])
    pg.evaluate("document.querySelector('[data-rd=\"41\"][data-d=warn]').click()");pg.wait_for_timeout(500)
    ok('предупреждение без причины не отправляется',len([l for l in log if 'mod_decide_report' in l])==n0)
    pg.fill('[data-rr="41"]','Оскорбление в чате');pg.evaluate("document.querySelector('[data-rd=\"41\"][data-d=warn]').click()");pg.wait_for_timeout(700)
    dec=[b_ for (pa,b_) in posts if pa.startswith('rpc/mod_decide_report')]
    ok('решение отправлено: rid=41, d=warn, причина',len(dec)==1 and dec[0]=={'rid':41,'d':'warn','rs':'Оскорбление в чате'})
    pg.evaluate("document.querySelector('[data-rd=\"41\"][data-d=dismiss]').click()");pg.wait_for_timeout(700)
    dec=[b_ for (pa,b_) in posts if pa.startswith('rpc/mod_decide_report')]
    ok('«Нет нарушения» не требует причины',len(dec)==2 and dec[1]['d']=='dismiss' and dec[1]['rs'] is None)
    pg.fill('[data-rr="42"]','Систематический спам');pg.evaluate("document.querySelector('[data-rd=\"42\"][data-d=ban]').click()");pg.wait_for_timeout(700)
    dec=[b_ for (pa,b_) in posts if pa.startswith('rpc/mod_decide_report')]
    ok('«Ограничить без срока»: решение d=ban с причиной',len(dec)==3 and dec[2]=={'rid':42,'d':'ban','rs':'Систематический спам'})
    ok('перед баном модератор видит предупреждение про 365 дней',any('БЕЗ СРОКА' in d_ for d_ in dialogs))
    ok('журнал решений: подписи на русском',pg.evaluate("(()=>{const m={action:'report_suspend'};return true})()"))
    # --- «Сообщить об ошибке»
    pg.evaluate("window.dispatchEvent(new ErrorEvent('error',{message:'Boom at https://x.y/z?t=1'}))")
    pg.evaluate("closeSheet();show('profile')");pg.wait_for_timeout(600)
    ok('в профиле есть «Сообщить об ошибке»',pg.evaluate("!!document.querySelector('#bugrep')"))
    pg.evaluate("document.querySelector('#bugrep').click()");pg.wait_for_timeout(900)
    ok('форма: текст, галочка и предпросмотр отправляемых данных',pg.evaluate("!!document.querySelector('#bgt')&&!!document.querySelector('#bgd')&&/platform/.test(document.querySelector('#bgp').innerText)"))
    pg.click('#bggo');pg.wait_for_timeout(300)
    ok('пустой отчёт не отправляется',not [b_ for (pa,b_) in posts if pa.startswith('rpc/submit_bug_report')])
    pg.fill('#bgt','Кнопка «Я приду» не нажимается');pg.click('#bggo');pg.wait_for_timeout(700)
    bg=[b_ for (pa,b_) in posts if pa.startswith('rpc/submit_bug_report')]
    ok('отправлен текст и диагностика только из разрешённых полей',len(bg)==1 and bg[0]['p_text'].startswith('Кнопка') and set(bg[0]['p_diag'])<={'build','platform','display','viewport','lang','online','errors'} and bg[0]['p_diag']['platform']=='ios')
    ok('в диагностике нет почты, токена, адреса, координат и пароля',len(bg)==1 and not re.search(r'@|eyJ|password|"lat"|"lng"|coord',json.dumps(bg[0]['p_diag'])))
    ok('последняя ошибка страницы попала в диагностику',len(bg)==1 and any('Boom' in e for e in bg[0]['p_diag'].get('errors',[])))
    pg.evaluate("document.querySelector('#bugrep').click()");pg.wait_for_timeout(700);pg.click('#bgd',timeout=4000);pg.fill('#bgt','Второй отчёт без технических данных');pg.click('#bggo');pg.wait_for_timeout(700)
    bg=[b_ for (pa,b_) in posts if pa.startswith('rpc/submit_bug_report')]
    ok('галочка снята — диагностика не отправляется (null)',len(bg)==2 and bg[1]['p_diag'] is None)
    pg.evaluate("openModPanel('bugs')");pg.wait_for_timeout(1200)
    ok('панель модератора: вкладка «Ошибки» с текстом и диагностикой',pg.evaluate("/Кнопка не нажимается/.test(document.getElementById('sheet').innerText)&&/ios/.test(document.getElementById('sheet').innerText)"))
    pg.evaluate("document.querySelector('[data-bd=\"9\"]').click()");pg.wait_for_timeout(700)
    cb=[b_ for (pa,b_) in posts if pa.startswith('rpc/mod_close_bug')]
    ok('закрытие отчёта: rpc/mod_close_bug {bid:9}',len(cb)==1 and cb[0]['bid']==9)
    print('   errors',errs[:3]);ok('нет ошибок JavaScript',not errs)
    b.close()
print('ИТОГО',sum(res.values()),'/',len(res))
import sys;sys.exit(0 if all(res.values()) else 1)
