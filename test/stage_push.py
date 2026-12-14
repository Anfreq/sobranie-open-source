"""Web Push, клиент (моки pushManager и сервера): добровольность, пустой сигнал, отключение, выход, iPhone, нет ключа.
Серверные правила — test/db_033_push.py, отправка — test/fn_push_send.test.mjs, сервис-воркер — test/sw_push.test.mjs.
Запуск: python3 test/stage_push.py (нужна сборка dist). Настоящие push на настоящих телефонах эти проверки НЕ заменяют."""
import json, os, re, subprocess, atexit, time, sys, urllib.request as _u
from playwright.sync_api import sync_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from otp_server_mock import new_state, otp_route
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8772
_srv = subprocess.Popen(['python3', '-m', 'http.server', str(PORT), '--bind', '127.0.0.1'], cwd=os.path.join(ROOT, 'dist'), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
atexit.register(_srv.kill)
for _ in range(150):
    if _srv.poll() is not None: raise RuntimeError(f'порт {PORT} занят другим процессом')
    try: _u.urlopen(f'http://127.0.0.1:{PORT}/sobranie.html', timeout=1); break
    except Exception: time.sleep(0.1)
EMAIL = 'push.tester@example.de'; UID = '00000000-0000-0000-0000-0000000000f2'
PUB = 'B' + 'A' * 86    # 87 символов base64url = 65 байт (тестовый ключ, не настоящий)
HTML = open(os.path.join(ROOT, 'dist', 'sobranie.html'), encoding='utf-8').read()
HTML_KEY = HTML.replace('const pushPub="";', f'const pushPub="{PUB}";', 1); assert HTML_KEY != HTML
ML = "window.maplibregl={Map:function(){this.on=(e,f)=>{if(e==='load')setTimeout(f,10)};this.once=()=>{};this.remove=()=>{};this.getCenter=()=>({lat:54.33,lng:10.14});this.flyTo=()=>{}},Marker:function(){this.setLngLat=()=>this;this.addTo=()=>this;this.remove=()=>{}},NavigationControl:function(){},GeolocateControl:function(){}};"
DB = {}
def reset(): DB.clear(); DB.update({'calls': [], 'reject': False})
def sess():
    return {"access_token": "tok", "refresh_token": "rt-1", "token_type": "bearer", "expires_in": 3600, "expires_at": int(time.time()) + 3600,
            "user": {"id": UID, "email": EMAIL, "email_confirmed_at": "2026-12-10T10:00:00Z", "user_metadata": {"full_name": "Тест"}, "identities": [{"provider": "email"}], "app_metadata": {"provider": "email"}}}
def auth(r):
    u = r.request.url; J = lambda d, s=200: r.fulfill(status=s, content_type='application/json', body=json.dumps(d))
    if 'grant_type=password' in u: return J(sess())
    if '/settings' in u: return J({"external": {"email": True}, "mailer_autoconfirm": False})
    return J({})
def rest(r):
    u = r.request.url; body = r.request.post_data or ''; J = lambda d, s=200: r.fulfill(status=s, content_type='application/json', body=json.dumps(d))
    m = re.search(r'/rpc/(push_\w+)', u)
    if m:
        DB['calls'].append((m.group(1), json.loads(body or '{}')))
        if m.group(1) == 'push_subscribe' and DB['reject']: return J({"message": "bad_endpoint"}, 400)
        return r.fulfill(status=204, body='') if m.group(1) != 'push_subscribe' else J({"id": 1})
    if '/rest/v1/user_consents' in u: return J([{"age16_at": "2026-12-10T00:00:00Z", "religious_at": "2026-12-10T00:00:00Z"}])
    if '/rpc/is_creator' in u or '/rpc/is_mod' in u: return J(False)
    return J([])
res = {}
def ok(k, v, note=''):
    res[k] = bool(v); print(('✓ ' if v else '✗ ') + k + ((' — ' + str(note)[:300]) if note and not v else ''))
STUB = """(()=>{const st={asked:0,subs:0,unsubs:0,opts:null,sub:null,grant:%s};window.__push=st;
const mk=()=>({endpoint:'https://fcm.googleapis.com/fcm/send/test-endpoint-0123456789',toJSON(){return{endpoint:this.endpoint,keys:{p256dh:'p256dh-test-key-0123456789',auth:'auth-test-0123'}}},async unsubscribe(){st.unsubs++;st.sub=null;return true}});
const reg={pushManager:{getSubscription:async()=>st.sub,subscribe:async o=>{st.subs++;st.opts=o;st.sub=mk();return st.sub}},showNotification:async()=>{},addEventListener(){},update:async()=>{}};
Object.defineProperty(navigator,'serviceWorker',{value:{ready:Promise.resolve(reg),register:async()=>reg,getRegistration:async()=>reg,getRegistrations:async()=>[reg],addEventListener(){},controller:null},configurable:true});
window.PushManager=function(){};
const N={permission:'default',requestPermission:async()=>{st.asked++;N.permission=st.grant?'granted':'denied';return N.permission}};window.Notification=N;
%s})();"""
def new_page(b, key=True, grant=True, ua='', standalone=True, pushon=False):
    pg = b.new_page(viewport={'width': 390, 'height': 780}); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.route('**/maplibre-gl.js', lambda r: r.fulfill(status=200, content_type='application/javascript', body=ML))
    pg.route(re.compile(r'.*(leaflet(\.min)?\.js|\.css)$'), lambda r: r.fulfill(status=200, body=''))
    pg.route('**/rest/v1/**', rest); pg.route('**/api/auth-otp/**', lambda r: otp_route(new_state(EMAIL))(r)); pg.route('**/auth/v1/**', auth)
    pg.route('**/storage/v1/**', lambda r: r.fulfill(status=200, body='{}'))
    pg.route(re.compile(r'https://(fonts|tiles|nominatim|photon).*'), lambda r: r.fulfill(status=200, body='[]'))
    if key: pg.route('**/sobranie.html', lambda r: r.fulfill(status=200, content_type='text/html; charset=utf-8', body=HTML_KEY))
    extra = (f"Object.defineProperty(navigator,'userAgent',{{get:()=>{json.dumps(ua)}}});" if ua else '') + ("Object.defineProperty(navigator,'standalone',{get:()=>false});" if (ua and not standalone) else '')
    pg.add_init_script("localStorage.setItem('sob_lang','\"ru\"');localStorage.setItem('sob_tour2_" + EMAIL + "','true');localStorage.setItem('sob_tour3_" + EMAIL + "','true');localStorage.setItem('sob_privOk',JSON.stringify('" + EMAIL + "'));" + ("localStorage.setItem('sob_pushOn',JSON.stringify('" + EMAIL + "'));" if pushon else ''))
    pg.add_init_script(STUB % ('true' if grant else 'false', extra))
    pg.goto(f'http://127.0.0.1:{PORT}/sobranie.html'); pg.wait_for_timeout(1200); return pg, errs
def login(pg):
    pg.fill('#aid', EMAIL); pg.fill('#apw', 'secret12'); pg.click('#ago'); pg.wait_for_timeout(1500)
    pg.evaluate("document.querySelector('.tab[data-go=profile]').click()"); pg.wait_for_timeout(800)
def sheet_text(pg): return pg.inner_text('#sheet') if pg.evaluate("document.getElementById('sheet').classList.contains('on')") else ''
def opn(pg): pg.evaluate("document.getElementById('pushbtn').click()"); pg.wait_for_timeout(900)
P = lambda pg, k: pg.evaluate(f"window.__push.{k}")
calls = lambda n: [a for k, a in DB['calls'] if k == n]

with sync_playwright() as p:
    b = p.chromium.launch()
    # --- 1. включение
    reset(); pg, errs = new_page(b); login(pg)
    ok('в профиле есть «Уведомления на этом телефоне»', pg.locator('#pushbtn').count() == 1)
    opn(pg); t = sheet_text(pg)
    ok('окно открыто, но разрешение браузера НЕ спрошено (только по нажатию)', 'Уведомления на этом телефоне' in t and P(pg, 'asked') == 0 and P(pg, 'subs') == 0)
    ok('честный текст: сигнал без текста, можно выключить, выключается при выходе', 'без текста' in t and 'по желанию' in t.lower() and 'выход' in t.lower())
    ok('пять категорий, все отмечены, кнопка «Включить» доступна', pg.locator('#pcats [data-c]').count() == 5 and pg.locator('#pcats [data-c]:checked').count() == 5 and pg.locator('#pushon:not([disabled])').count() == 1)
    pg.uncheck('#pcats [data-c=social]')
    pg.click('#pushon'); pg.wait_for_timeout(1200)
    ok('нажатие: разрешение спрошено один раз, подписка создана с userVisibleOnly и ключом сервера (65 байт)', P(pg, 'asked') == 1 and P(pg, 'subs') == 1 and P(pg, 'opts.userVisibleOnly') is True and P(pg, 'opts.applicationServerKey.length') == 65, pg.evaluate('JSON.stringify(window.__push)'))
    c = calls('push_subscribe')
    ok('на сервер уходят адрес, ключи, тип устройства и выбранные категории (без «Подписки»)', len(c) == 1 and c[0]['ep'].startswith('https://fcm.googleapis.com/') and c[0]['k'] and c[0]['a'] and c[0]['ua'] == 'desktop' and c[0]['c'] == 'meets,cells,verification,moderation', c)
    ok('в запросе нет почты, имени и других данных пользователя', not re.search(r'@|Тест|' + UID, json.dumps(c)))
    ok('после включения предлагается «Выключить»', pg.locator('#pushoff').count() == 1 and 'включены' in pg.inner_text('#toast') .lower() if pg.locator('#toast').count() else pg.locator('#pushoff').count() == 1)
    pg.check('#pcats [data-c=social]'); pg.wait_for_timeout(600)
    sc = calls('push_set_cats')
    ok('смена категории сразу уходит на сервер', sc and 'social' in sc[-1]['c'], sc)
    pg.click('#pushoff'); pg.wait_for_timeout(1000)
    ok('выключение: сервер получил отписку, подписка в браузере снята', len(calls('push_unsubscribe')) == 1 and P(pg, 'unsubs') == 1 and pg.locator('#pushon').count() == 1)
    ok('ошибок скрипта нет', not errs, errs)
    pg.close()
    # --- 2. отказ пользователя
    reset(); pg, errs = new_page(b, grant=False); login(pg); opn(pg); pg.click('#pushon'); pg.wait_for_timeout(1000)
    ok('отказ в разрешении: подписки и запросов к серверу нет', P(pg, 'subs') == 0 and calls('push_subscribe') == [], DB['calls'])
    pg.close()
    # --- 3. сервер отклонил
    reset(); DB['reject'] = True; pg, errs = new_page(b); login(pg); opn(pg); pg.click('#pushon'); pg.wait_for_timeout(1200)
    ok('сервер не принял подписку: подписка в браузере снята (не остаётся «в воздухе»)', P(pg, 'subs') == 1 and P(pg, 'unsubs') == 1 and pg.locator('#pushon').count() == 1)
    pg.close()
    # --- 4. iPhone без установки на «Домой»
    reset(); pg, errs = new_page(b, ua='Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 Version/17.4 Mobile/15E148 Safari/604.1', standalone=False); login(pg); opn(pg)
    ok('iPhone в Safari: объяснение про «На экран „Домой“», кнопка недоступна, разрешение не спрашивается', 'Домой' in sheet_text(pg) and pg.locator('#pushon[disabled]').count() == 1 and P(pg, 'asked') == 0)
    pg.close()
    # --- 5. ключ сервера не задан
    reset(); pg, errs = new_page(b, key=False); login(pg); opn(pg)
    ok('на сервере без ключа VAPID: «пока не настроены», кнопка недоступна', 'не настроены' in sheet_text(pg) and pg.locator('#pushon[disabled]').count() == 1)
    pg.close()
    # --- 6. выход из аккаунта отключает уведомления
    reset(); pg, errs = new_page(b, pushon=True); pg.evaluate("Notification.permission='granted';window.__push.sub={endpoint:'https://fcm.googleapis.com/fcm/send/test-endpoint-0123456789',toJSON(){return{endpoint:this.endpoint,keys:{p256dh:'p256dh-test-key-0123456789',auth:'auth-test-0123'}}},async unsubscribe(){window.__push.unsubs++;window.__push.sub=null;return true}}"); login(pg)
    pg.wait_for_timeout(5000)
    ok('при запуске включённые уведомления сверяются с сервером (подписка обновлена)', len(calls('push_subscribe')) >= 1, DB['calls'])
    pg.evaluate("document.getElementById('out').scrollIntoView();document.getElementById('out').click()"); pg.wait_for_timeout(1800)
    ok('выход: сначала отписка на сервере и в браузере, потом выход', len(calls('push_unsubscribe')) == 1 and P(pg, 'unsubs') == 1 and pg.locator('#login:not(.off)').count() == 1, DB['calls'])
    pg.close()
    # --- 7. гость
    reset(); pg, errs = new_page(b)
    ok('гость: настроек уведомлений нет, запросов нет', pg.locator('#pushbtn').count() == 0 and DB['calls'] == [])
fails = [k for k, v in res.items() if not v]
print(f'\nИТОГО {len(res) - len(fails)} / {len(res)}'); sys.exit(1 if fails else 0)
