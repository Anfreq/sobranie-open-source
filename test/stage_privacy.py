"""Возраст 16+, согласие на религиозные данные (с отзывом), экспорт данных (клиент, моки сервера).
Серверные правила — test/db_032_consents_export.py. Запуск: python3 test/stage_privacy.py (нужна сборка dist)."""
import json, os, re, subprocess, atexit, time, sys, urllib.request as _u
from playwright.sync_api import sync_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from otp_server_mock import new_state, otp_route
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8771
_srv = subprocess.Popen(['python3', '-m', 'http.server', str(PORT), '--bind', '127.0.0.1'], cwd=os.path.join(ROOT, 'dist'), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
atexit.register(_srv.kill)
for _ in range(150):
    if _srv.poll() is not None: raise RuntimeError(f'порт {PORT} занят другим процессом')
    try: _u.urlopen(f'http://127.0.0.1:{PORT}/sobranie.html', timeout=1); break
    except Exception: time.sleep(0.1)
EMAIL = 'privacy.tester@example.de'; UID = '00000000-0000-0000-0000-0000000000f1'
ML = "window.maplibregl={Map:function(){this.on=(e,f)=>{if(e==='load')setTimeout(f,10)};this.once=()=>{};this.remove=()=>{};this.getCenter=()=>({lat:54.33,lng:10.14});this.flyTo=()=>{}},Marker:function(){this.setLngLat=()=>this;this.addTo=()=>this;this.remove=()=>{};this.getElement=()=>document.createElement('div')},NavigationControl:function(){},AttributionControl:function(){}};"
DB = {}      # состояние «сервера»: consent, calls, flags
def reset():
    DB.clear(); DB.update({'consent': None, 'calls': [], 'rate': False, 'deny_prayers': False, 'start': []})
def sess():
    return {"access_token": "tok", "refresh_token": "rt-1", "token_type": "bearer", "expires_in": 3600, "expires_at": int(time.time()) + 3600,
            "user": {"id": UID, "email": EMAIL, "email_confirmed_at": "2026-12-10T10:00:00Z", "user_metadata": {"full_name": "Тест"}, "identities": [{"provider": "email"}], "app_metadata": {"provider": "email"}}}
def auth(r):
    u = r.request.url; J = lambda d, s=200: r.fulfill(status=s, content_type='application/json', body=json.dumps(d))
    if 'grant_type=password' in u: return J(sess())
    if '/settings' in u: return J({"external": {"email": True}, "mailer_autoconfirm": False})
    return J({})
def rest(r):
    u = r.request.url; m = r.request.method; body = r.request.post_data or ''
    J = lambda d, s=200: r.fulfill(status=s, content_type='application/json', body=json.dumps(d))
    if '/rest/v1/user_consents' in u: return J([DB['consent']] if DB['consent'] else [])
    if '/rpc/record_consent' in u:
        a = json.loads(body or '{}'); DB['calls'].append(('record', a)); now = '2026-12-14T09:00:00Z'
        c = DB['consent'] or {}; c.update({'age16_at': now}); 
        if a.get('religious'): c.update({'religious_at': now, 'religious_withdrawn_at': None})
        DB['consent'] = c; return r.fulfill(status=204, body='')
    if '/rpc/withdraw_religious_consent' in u:
        DB['calls'].append(('withdraw', json.loads(body or '{}'))); DB['consent']['religious_withdrawn_at'] = '2026-12-14T10:00:00Z'
        return J({"withdrawn": True})
    if '/rpc/export_my_data' in u:
        DB['calls'].append(('export', {}))
        if DB['rate']: return J({"message": "rate_limited"}, 400)
        DB['rate'] = True; return J({"format": "sobranie-export-1", "account": {"id": UID, "email": EMAIL}, "data": {"profiles": [{"uid": UID, "name": "Тест"}]}})
    if m == 'POST' and re.search(r'/rest/v1/prayers', u) and DB['deny_prayers']: return J({"message": "consent_required", "code": "42501"}, 403)
    if '/rpc/is_creator' in u or '/rpc/is_mod' in u: return J(False)
    return J([])
res = {}
def ok(k, v, note=''):
    res[k] = bool(v); print(('✓ ' if v else '✗ ') + k + ((' — ' + str(note)[:300]) if note and not v else ''))
OTP_START = []
def otp_start_logger(r):
    if r.request.url.endswith('/signup/start'): OTP_START.append(1)
    return otp_route(new_state(EMAIL))(r)
def new_page(b, init=''):
    pg = b.new_page(viewport={'width': 390, 'height': 780}, accept_downloads=True); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.route('**/maplibre-gl.js', lambda r: r.fulfill(status=200, content_type='application/javascript', body=ML))
    pg.route(re.compile(r'.*(leaflet(\.min)?\.js|\.css)$'), lambda r: r.fulfill(status=200, body=''))
    pg.route('**/rest/v1/**', rest); pg.route('**/api/auth-otp/**', otp_start_logger); pg.route('**/auth/v1/**', auth)
    pg.route('**/storage/v1/**', lambda r: r.fulfill(status=200, body='{}'))
    pg.route(re.compile(r'https://(fonts|tiles|nominatim|photon).*'), lambda r: r.fulfill(status=200, body='[]'))
    pg.add_init_script("localStorage.setItem('sob_lang','\"ru\"');localStorage.setItem('sob_tour2_" + EMAIL + "','true');localStorage.setItem('sob_tour3_" + EMAIL + "','true');" + init)
    pg.goto(f'http://127.0.0.1:{PORT}/sobranie.html'); pg.wait_for_timeout(1200); return pg, errs
def login(pg):
    pg.fill('#aid', EMAIL); pg.fill('#apw', 'secret12'); pg.click('#ago'); pg.wait_for_timeout(1500)
def sheet_text(pg): return pg.inner_text('#sheet') if pg.evaluate("document.getElementById('sheet').classList.contains('on')") else ''
def store_get(pg, k): return pg.evaluate("k=>{try{return JSON.parse(localStorage.getItem('sob_'+k))}catch(e){return null}}", k)

with sync_playwright() as p:
    b = p.chromium.launch()
    # --- 1. форма регистрации
    reset(); pg, errs = new_page(b)
    pg.click('#tup')
    ok('регистрация: две отметки — возраст 16+ и отдельное согласие (не отмечены заранее)', pg.locator('#aage').count() == 1 and pg.locator('#arel').count() == 1 and not pg.is_checked('#aage') and not pg.is_checked('#arel'))
    txt = pg.inner_text('#authf')
    ok('регистрация: текст согласия называет религиозные убеждения, добровольность и отзыв', 'религиозных убеждениях' in txt and 'По желанию' in txt and 'Отозвать' in txt)
    pg.fill('#aname', 'Тест'); pg.fill('#anick', 'priv_test'); pg.fill('#aid', EMAIL); pg.fill('#apw', 'secret12'); pg.fill('#apw2', 'secret12')
    OTP_START.clear(); pg.click('#ago')
    try: pg.wait_for_function("()=>(document.getElementById('aerr')||{}).textContent&&document.getElementById('aerr').textContent.includes('16 лет')", timeout=15000)
    except Exception: pass   # условие, а не пауза: под нагрузкой текст появляется позже
    pg.wait_for_timeout(300)
    ok('без отметки «16 лет» регистрация не начинается (письмо не отправлено)', not OTP_START and '16 лет' in pg.inner_text('#aerr'), pg.inner_text('#aerr'))
    pg.check('#aage'); pg.click('#ago'); pg.wait_for_timeout(1200)
    pc = store_get(pg, 'pendingConsent')
    ok('только 16+ (без галочки согласия): запомнено religious=false', OTP_START and pc and pc.get('religious') is False and pc.get('age16') is True, pc)
    pg.close()
    reset(); pg, errs = new_page(b); pg.click('#tup')
    pg.fill('#aname', 'Тест'); pg.fill('#anick', 'priv_test2'); pg.fill('#aid', EMAIL); pg.fill('#apw', 'secret12'); pg.fill('#apw2', 'secret12')
    pg.check('#aage'); pg.check('#arel'); pg.click('#ago'); pg.wait_for_timeout(1200)
    pc = store_get(pg, 'pendingConsent')
    ok('отметка согласия сохраняется отдельно от возраста: religious=true', pc and pc.get('religious') is True and pc.get('email') == EMAIL, pc)
    pg.close()

    # --- 2. перенос выбора на сервер после входа
    reset(); pg, errs = new_page(b, f"localStorage.setItem('sob_pendingConsent',JSON.stringify({{age16:true,religious:true,email:'{EMAIL}'}}));")
    login(pg); pg.wait_for_timeout(5000)
    rec = [a for k, a in DB['calls'] if k == 'record']
    ok('после входа выбор из регистрации записан на сервер (16+, согласие, версия)', rec and rec[0].get('age16') is True and rec[0].get('religious') is True and rec[0].get('ver'), DB['calls'])
    ok('очередь «pendingConsent» очищена, повторного вопроса нет', store_get(pg, 'pendingConsent') is None and 'Согласия' not in sheet_text(pg))
    pg.close()

    # --- 3. старый аккаунт без записи: один раз спрашиваем
    reset(); pg, errs = new_page(b); login(pg); pg.wait_for_timeout(5000)
    st = sheet_text(pg)
    ok('старый аккаунт без записи: появляется окно с возрастом и согласием', 'Согласия' in st and pg.locator('#pvage').count() == 1, st[:120])
    pg.click('#pvok'); pg.wait_for_timeout(300)
    ok('без отметки возраста окно не сохраняется и объясняет почему', DB['calls'] == [] and '16 лет' in pg.inner_text('#pverr'))
    pg.check('#pvage'); pg.click('#pvok'); pg.wait_for_timeout(800)
    rec = [a for k, a in DB['calls'] if k == 'record']
    ok('возраст без согласия: на сервер уходит religious=false, окно закрыто', rec and rec[0]['age16'] is True and rec[0]['religious'] is False and not sheet_text(pg), DB['calls'])
    pg.reload(); pg.wait_for_timeout(6000)
    ok('после ответа вопрос больше не повторяется', 'Согласия' not in sheet_text(pg) and len([1 for k, a in DB['calls'] if k == 'record']) == 1, DB['calls'])
    ok('ошибок скрипта нет', not errs, errs)

    # --- 4. раздел в профиле: дать, отозвать, экспорт
    pg.evaluate("document.querySelector('.tab[data-go=profile]').click()"); pg.wait_for_timeout(800)
    ok('в профиле есть «Согласия и мои данные»', pg.locator('#privbtn').count() == 1)
    pg.evaluate("document.getElementById('privbtn').click()"); pg.wait_for_timeout(1200)
    st = sheet_text(pg)
    ok('раздел: показывает подтверждённый возраст и отсутствие согласия', 'Подтверждено' in st and 'Согласия нет' in st, st[:200])
    pg.click('#pvgive'); pg.wait_for_timeout(300)
    ok('«Дать согласие» без галочки не отправляется', len([1 for k, a in DB['calls'] if k == 'record']) == 1 and 'Отметь' in pg.inner_text('#pverr'))
    pg.check('#pvrel2'); pg.click('#pvgive'); pg.wait_for_timeout(1500)
    st = sheet_text(pg)
    ok('согласие записано (religious=true) и показано с датой', DB['calls'][-1][0] == 'record' and DB['calls'][-1][1]['religious'] is True and 'Согласие дано' in st and pg.locator('#pvwd').count() == 1, st[:200])
    pg.click('#pvwd'); pg.wait_for_timeout(300)
    ok('отзыв: подтверждение объясняет последствия, удаление данных отмечено по умолчанию', 'Отозвать согласие?' in sheet_text(pg) and pg.is_checked('#pverase'))
    pg.uncheck('#pverase'); pg.click('#pvyes'); pg.wait_for_timeout(1500)
    wd = [a for k, a in DB['calls'] if k == 'withdraw']
    ok('отзыв без удаления: сервер получил erase=false; в окне видно «Согласие отозвано»', wd and wd[-1]['erase'] is False and 'Согласие отозвано' in sheet_text(pg), wd)
    pg.check('#pvrel2'); pg.click('#pvgive'); pg.wait_for_timeout(1200); pg.click('#pvwd'); pg.wait_for_timeout(300); pg.click('#pvyes'); pg.wait_for_timeout(1200)
    wd = [a for k, a in DB['calls'] if k == 'withdraw']
    ok('повторное согласие и отзыв с удалением: erase=true', len(wd) == 2 and wd[-1]['erase'] is True, wd)
    with pg.expect_download(timeout=8000) as dl:
        pg.click('#pvexp')
    d = dl.value; data = json.load(open(d.path(), encoding='utf-8'))
    ok('экспорт: скачан файл sobranie-moi-dannye-*.json с данными аккаунта', re.match(r'sobranie-moi-dannye-\d{4}-\d{2}-\d{2}\.json$', d.suggested_filename) and data.get('format') == 'sobranie-export-1' and data['account']['email'] == EMAIL, d.suggested_filename)
    pg.click('#pvexp'); pg.wait_for_timeout(1200)
    ok('повторный экспорт сразу: понятное сообщение «подожди минуту»', 'минуту' in pg.inner_text('#pverr'), pg.inner_text('#pverr'))
    pg.close()

    # --- 5. сервер отклонил публикацию без согласия
    reset(); DB['consent'] = {'age16_at': '2026-12-14T09:00:00Z', 'religious_at': None}; DB['deny_prayers'] = True
    pg, errs = new_page(b, "localStorage.setItem('sob_privOk',JSON.stringify('%s'));" % EMAIL); login(pg); pg.wait_for_timeout(1500)
    pg.evaluate("document.querySelector('.tab[data-go=feed]').click()"); pg.wait_for_timeout(800)
    pg.evaluate("document.getElementById('padd').click()"); pg.wait_for_timeout(500)
    pg.fill('#ptx', 'Помолитесь, пожалуйста, о здоровье'); pg.click('#psend'); pg.wait_for_timeout(2500)
    st = sheet_text(pg)
    ok('отказ сервера consent_required открывает окно согласия с пояснением', 'Чтобы публиковать' in st and pg.locator('#pvrel2').count() == 1, st[:200])
    pg.close()

    # --- 6. гость не видит раздел
    reset(); pg, errs = new_page(b); pg.click('#lguest'); pg.wait_for_timeout(800)
    pg.evaluate("document.querySelector('.tab[data-go=profile]').click()"); pg.wait_for_timeout(600)
    ok('гость: раздела согласий нет, запросов к серверу нет', pg.locator('#privbtn').count() == 0 and DB['calls'] == [])
    pg.close(); b.close()
print(f'ИТОГО {sum(res.values())} / {len(res)}'); sys.exit(0 if all(res.values()) else 1)
