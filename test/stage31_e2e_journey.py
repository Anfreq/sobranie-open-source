"""Сквозной (E2E) путь человека — как настоящий пользователь, двумя аккаунтами (Анна и Борис), с проверкой результата
на каждом уровне: интерфейс → сеть → «сервер» → база данных → отображение (в том числе после перезагрузки).
Сервер — test/e2e_backend.py: настоящий PostgreSQL со схемой рабочего сервера (миграции 001–011), её триггерами и RLS,
и слой, совместимый с Supabase (REST + Auth). Рабочая база НЕ используется.
Внешние сервисы (тайлы карты, MapLibre, Nominatim, Groq) здесь — имитация; настоящие проверяются отдельно в браузере.
Запуск: python3 test/stage31_e2e_journey.py"""
import json, time, re, os, sys, subprocess, atexit
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright
import e2e_backend as E
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
from e2e_static import serve
import socket, tempfile, base64
SLOW = os.environ.get('E2E_SLOW') == '1'
def _free():
    so = socket.socket(); so.bind(('127.0.0.1', 0)); port = so.getsockname()[1]; so.close(); return port
BRIDGE_PORT = _free(); MAIL_FILE = os.path.join(tempfile.mkdtemp(prefix='e2e_mail_'), 'mail.jsonl'); open(MAIL_FILE, 'w').close()
PEPPER = 'e2e-pepper-' + 'p' * 40
def _b64(d): return base64.urlsafe_b64encode(json.dumps(d).encode()).decode().rstrip('=')
SERVICE_KEY = _b64({'alg': 'HS256'}) + '.' + _b64({'role': 'service_role', 'iss': 'e2e'}) + '.e2e'   # служебный ключ стенда (не настоящий)
if SLOW:   # как Netlify: сборка dist/web со сжатием gzip
    serve(8782, os.path.join(ROOT, 'dist', 'web'), BRIDGE_PORT, compress=True)
    APP_URL = 'http://127.0.0.1:8782/index.html'
else:
    serve(8781, os.path.join(ROOT, 'dist'), BRIDGE_PORT)
    APP_URL = 'http://127.0.0.1:8781/sobranie.html'
db = E.DB(with_012=os.environ.get('E2E_012', '1') == '1'); be = E.Backend(db)   # по умолчанию схема 012+013: клиент читает loc_exact и др. (MEET_COLS); atexit.register(lambda: (be.stop(), db.stop()))
_br = subprocess.Popen(['node', os.path.join(ROOT, 'test', 'e2e_otp_bridge.mjs')], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
    env={**os.environ, 'BRIDGE_PORT': str(BRIDGE_PORT), 'E2E_MAIL_FILE': MAIL_FILE, 'E2E_SUPABASE_URL': be.url, 'E2E_SERVICE_KEY': SERVICE_KEY, 'E2E_PEPPER': PEPPER, 'NODE_TLS_REJECT_UNAUTHORIZED': '0'})
atexit.register(_br.kill)
for _ in range(100):
    try:
        socket.create_connection(('127.0.0.1', BRIDGE_PORT), timeout=0.2).close(); break
    except OSError:
        time.sleep(0.1)
q1 = lambda sql: db.sql(sql)
ML="window.__C={lat:54.33,lng:10.14};window.__mv=[];window.maplibregl={Map:function(){this.on=(e,f)=>{if(e==='load')setTimeout(f,10)};this.once=()=>{};this.remove=()=>{};this.getCenter=()=>({lat:__C.lat,lng:__C.lng});this.flyTo=o=>{__C={lat:o.center[1],lng:o.center[0]};__mv.forEach(f=>f())};this.off=()=>{};this.on=(e,f)=>{if(e==='load')setTimeout(f,10);if(e==='moveend')__mv.push(f)};this.getZoom=()=>12;this.setStyle=()=>{};this.getStyle=()=>({layers:[]});this.addLayer=()=>{};this.getLayer=()=>null;this.fitBounds=()=>{}},Marker:function(o){this.el=o.element;this.el.style.position='absolute';this.setLngLat=p=>{this.el.style.left=(201+(p[0]-__C.lng)*2400)+'px';this.el.style.top=(437-(p[1]-__C.lat)*4000)+'px';return this};this.addTo=()=>{document.getElementById('map').appendChild(this.el);return this};this.remove=()=>this.el.remove()},LngLatBounds:function(){this.extend=()=>this}};"
res = []; steps = []; LOADT = []
def ok(k, v, note=''):
    res.append(bool(v)); print(('✓ ' if v else '✗ ') + k + (('  — ' + str(note)[:300]) if note and not v else ''))
def nomi(r):
    u = r.request.url
    if '/reverse' in u: return r.fulfill(status=200, content_type='application/json', body=json.dumps({"address": {"suburb": "Вик", "city": "Kiel", "road": "Holtenauer Straße", "house_number": "5"}}))
    return r.fulfill(status=200, content_type='application/json', body=json.dumps([{"lat": "54.3301", "lon": "10.1302", "address": {"suburb": "Вик", "city": "Kiel"}}]))
IHTI = []
def ihti(r):
    if r.request.method == 'GET': return r.fulfill(status=200, content_type='application/json', body=json.dumps({"ok": True, "models": ["openai/gpt-oss-120b"]}))
    q = json.loads(r.request.post_data or '{}'); IHTI.append(q)
    return r.fulfill(status=200, content_type='application/json', body=json.dumps({"say": "Нажми «Сейчас» — там ближайшие собрания и «Стена молитв».", "actions": [{"type": "highlight", "target": "feed", "text": "Здесь"}], "model": "openai/gpt-oss-120b"}))
INIT = ("localStorage.setItem('sob_lang','\"ru\"');localStorage.setItem('sob_sb',JSON.stringify({url:'%s',key:'%s'}));"
        "window.__media=[];const _pl=HTMLMediaElement.prototype.play;HTMLMediaElement.prototype.play=function(){__media.push(String(this.currentSrc||this.src).slice(0,60));return _pl.apply(this,arguments).catch(()=>{})};"
        "window.__tts=[];if(window.speechSynthesis){const _sp=speechSynthesis.speak.bind(speechSynthesis);speechSynthesis.speak=u=>{__tts.push(u.text);try{return _sp(u)}catch(e){}}};") % (be.url, be.key)
def latest_code(email):
    mails = [json.loads(l) for l in open(MAIL_FILE, encoding='utf-8') if l.strip()]
    mine = [m for m in mails if m['to'] == email]
    if not mine: raise RuntimeError('письмо с кодом не пришло на ' + email)
    m = re.search(r'\b(\d{8})\b', mine[-1]['html'])
    if not m: raise RuntimeError('в письме нет 8-значного кода')
    return m.group(1)
with sync_playwright() as p:
    b = p.chromium.launch()
    def person(email):
        ctx = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, ignore_https_errors=True,
                            geolocation={'latitude': 54.3233, 'longitude': 10.1228}, permissions=['geolocation'], locale='ru-RU')
        pg = ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        if os.environ.get('E2E_SLOW') == '1':   # медленный телефон: процессор ×4, сеть «плохой 3G» (400 мс, ~400 кбит/с)
            cdp = ctx.new_cdp_session(pg); cdp.send('Emulation.setCPUThrottlingRate', {'rate': 4})
            cdp.send('Network.enable'); cdp.send('Network.emulateNetworkConditions', {'offline': False, 'latency': 400, 'downloadThroughput': 50000, 'uploadThroughput': 25000})
        pg.route('**/maplibre-gl.js', lambda r: r.fulfill(status=200, content_type='application/javascript', body=ML))
        pg.route(re.compile(r'.*(leaflet(\.min)?\.js|\.css)(\?.*)?$'), lambda r: r.fulfill(status=200, body='') if 'unpkg' in r.request.url or 'cdnjs' in r.request.url or 'fonts' in r.request.url else r.continue_())
        pg.route(re.compile(r'https://(fonts|tiles)\..*'), lambda r: r.fulfill(status=200, body='[]'))
        pg.route(re.compile(r'https://nominatim\..*'), nomi); pg.route(re.compile(r'https://photon\..*'), lambda r: r.fulfill(status=200, content_type='application/json', body='{"features":[]}'))
        pg.route('**/api/ihti', ihti)
        pg.add_init_script(INIT + f"localStorage.setItem('sob_tour2_{email}','true');")
        t0 = time.time(); pg.goto(APP_URL, timeout=90000, wait_until='commit'); pg.wait_for_function("(()=>{const l=document.getElementById('login');return l&&l.offsetHeight>0&&typeof show==='function'})()", timeout=90000); LOADT.append(round(time.time() - t0, 1)); pg.wait_for_timeout(1800)
        return ctx, pg, errs
    def register(pg, name, nick, email):
        pg.click('#tup'); pg.wait_for_timeout(300)
        pg.fill('#aname', name); pg.fill('#anick', nick); pg.fill('#aid', email); pg.fill('#apw', 'secret123'); pg.fill('#apw2', 'secret123'); pg.check('#aage')
        pg.click('#ago')
        pg.wait_for_selector('#otp', timeout=15000)   # шаг ввода кода из письма (сервер отправил письмо)
        code = latest_code(email)
        pg.fill('#otp', code); pg.click('#lok')
        try: pg.wait_for_function("document.getElementById('login').classList.contains('off')", timeout=15000)
        except Exception: pass
        pg.wait_for_timeout(1500)
        return pg.evaluate("document.getElementById('login').classList.contains('off')"), pg.evaluate("(document.getElementById('aerr')||{}).textContent||''")
    def dismiss(pg):   # всплывающие подсказки/обучение не должны мешать сценарию (их проверяют отдельные тесты)
        pg.evaluate("try{typeof t3End==='function'&&t3End(true)}catch(e){};document.querySelectorAll('#ixhint,.ixh,#updm,.a2hs').forEach(e=>e.remove())")

    # ---------- 1. Борис: регистрация ----------
    cB, B_, eB = person('boris@e2e.test')
    okB, err = register(B_, 'Борис', 'boris_e2e', 'boris@e2e.test')
    ok('1. Борис: регистрация через форму — вход выполнен', okB, err)
    uidB = q1("select id from auth.users where email='boris@e2e.test';")
    ok('1. база: пользователь Бориса создан в auth.users', bool(uidB))
    prof = q1(f"select coalesce(name,'')||'|'||coalesce(nick,'') from profiles where uid='{uidB}';")
    ok('1. база: профиль Бориса сохранён (имя, ник)', prof == 'Борис|boris_e2e', prof)
    dismiss(B_)
    # ---------- 2. Борис создаёт собрание ----------
    B_.evaluate("show('map');meetForm()"); B_.wait_for_timeout(700)
    B_.fill('#ft', 'E2E: Разбор Иоанна в кафе'); B_.select_option('#fp', 'cafe'); B_.fill('#fa', 'Holtenauer Str 5, Kiel')
    B_.select_option('#fv', 'all'); B_.wait_for_timeout(200)
    if B_.is_visible('#flx'): B_.check('#flx')
    B_.on('dialog', lambda d: d.accept())
    B_.click('#fsave'); B_.wait_for_timeout(4000)
    row = q1("select id||'|'||vis||'|'||place_kind||'|'||round(lat::numeric,4)||'|'||round(lng::numeric,4) from meets where t='E2E: Разбор Иоанна в кафе';")
    print('   база, собрание:', row)
    ok('2. Борис создал собрание через форму — оно в базе (открытое, кафе, координаты адреса)', row and row.split('|')[1:3] == ['all', 'cafe'] and row.split('|')[3] == '54.3301', row)
    mid = int(row.split('|')[0]) if row else 0
    ok('2. база: у собрания автоматически создан чат (триггер сервера)', q1(f"select count(*) from chats where meet_id={mid};") == '1')
    on_map = B_.evaluate("meets.some(m=>m.sid==%d)" % mid)
    ok('2. собрание появилось на карте у организатора', on_map)

    # ---------- 3. Анна: регистрация, местоположение, ближайшее собрание ----------
    cA, A, eA = person('anna@e2e.test')
    okA, err = register(A, 'Анна', 'anna_e2e', 'anna@e2e.test')
    ok('3. Анна: регистрация — вход выполнен', okA, err); dismiss(A)
    uidA = q1("select id from auth.users where email='anna@e2e.test';")
    A.evaluate("document.getElementById('loc')&&document.getElementById('loc').click()"); A.wait_for_timeout(1500)
    pos = A.evaluate("(JSON.parse(localStorage.getItem('sob_pos')||'null')||[]).map(v=>+(+v).toFixed(4))")
    ok('3. местоположение разрешено и получено (GPS)', pos == [54.3233, 10.1228], pos)
    A.evaluate("syncMeets&&syncMeets()"); A.wait_for_timeout(2500)
    seen = A.evaluate("(()=>{const m=meets.find(m=>m.sid==%d);return m?{t:m.t,lat:m.lat}:null})()" % mid)
    ok('3. Анна видит новое собрание Бориса (сервер → её карта)', seen and seen['t'].startswith('E2E'), seen)
    A.evaluate("show('feed')"); A.wait_for_timeout(1500)
    near = A.evaluate("[...document.querySelectorAll('#s-feed [data-m]')].map(b=>b.innerText.replace(/\\s+/g,' ').slice(0,80))")
    print('   «Сейчас» у Анны:', near[:4])
    ok('3. в «Сейчас» рядом показано собрание Бориса с расстоянием', any('E2E' in x and 'км' in x or 'E2E' in x and ' м' in x for x in near), near[:4])
    # ---------- 4. открыть и записаться ----------
    A.evaluate("openMeet(meets.find(m=>m.sid==%d).id)" % mid); A.wait_for_timeout(1500)
    ttl = A.evaluate("(document.querySelector('#sheet h2')||{}).textContent||''")
    ok('4. карточка собрания открылась', 'E2E' in ttl, ttl)
    A.click('#sheet #go'); A.wait_for_timeout(2500)
    st = q1(f"select status from meet_reqs where meet_id={mid} and uid='{uidA}';")
    ok('4. база: запись Анны сохранена (meet_reqs)', st in ('ok', 'wait'), st)
    print('   статус записи:', st)
    # ---------- 5. чат: Анна пишет, Борис получает ----------
    A.evaluate("closeSheet();openMeet(meets.find(m=>m.sid==%d).id)" % mid); A.wait_for_timeout(1200)
    has_chat = A.is_visible('#sheet #tochat')
    ok('5. после записи открыт «Чат группы»', has_chat, st)
    if has_chat:
        A.click('#sheet #tochat'); A.wait_for_timeout(2000)
        A.fill('#mt', 'Здравствуйте! Приду с другом 🙏'); A.press('#mt', 'Enter'); A.wait_for_timeout(1500)
    msg = q1("select uid||'|'||t from messages where t like 'Здравствуйте! Приду%';")
    ok('5. база: сообщение Анны сохранено от её имени', msg.startswith(uidA + '|'), msg)
    cid = q1(f"select id from chats where meet_id={mid};")
    B_.evaluate("syncChats&&syncChats()"); B_.wait_for_timeout(1500); B_.evaluate("__openSrvChat(%s)" % cid); B_.wait_for_timeout(3500)
    got = B_.evaluate("[...document.querySelectorAll('#cmsgs .m')].map(d=>d.textContent)")
    ok('5. Борис получил сообщение Анны в чате собрания', any('Приду с другом' in x for x in got), got[-3:])
    B_.fill('#mt', 'Ждём вас!'); B_.press('#mt', 'Enter'); B_.wait_for_timeout(4500)
    got = A.evaluate("[...document.querySelectorAll('#cmsgs .m')].map(d=>d.textContent)")
    ok('5. ответ Бориса пришёл Анне без перезагрузки (опрос чата)', any('Ждём вас' in x for x in got), got[-3:])
    # ---------- 6. стих дня → «Любимый стих» (сохранение в профиль) ----------
    A.evaluate("show('map')"); A.wait_for_timeout(600)
    A.click('#verse'); A.wait_for_timeout(700)
    vtxt = A.evaluate("(document.querySelector('#verse i')||{}).textContent||''"); vref = A.evaluate("(document.querySelector('#verse .vref')||{}).textContent||''")
    ok('6. «Стих дня» раскрывается полностью', A.evaluate("document.getElementById('verse').getAttribute('aria-expanded')") == 'true' and len(vtxt) > 10)
    A.evaluate("editProfile()"); A.wait_for_timeout(800)
    A.fill('#ev', vtxt.strip('«»')); A.fill('#evr', vref); A.click('#esave'); A.wait_for_timeout(2500)
    pv = q1(f"select coalesce(verse,'')||'|'||coalesce(vref,'') from profiles where uid='{uidA}';")
    ok('6. база: стих сохранён в профиле Анны (текст и ссылка)', pv.split('|')[1] == vref and len(pv.split('|')[0]) > 10, pv[:80])
    # ---------- 7. молитва ----------
    A.evaluate("closeSheet();show('feed')"); A.wait_for_timeout(1000); dismiss(A)
    A.evaluate("document.getElementById('padd').click()"); A.wait_for_timeout(700)
    A.fill('#ptx', 'E2E: помолитесь за нашу новую группу в Вике'); A.click('#psend'); A.wait_for_timeout(2500)
    pr = q1(f"select count(*) from prayers where t='E2E: помолитесь за нашу новую группу в Вике' and uid='{uidA}';")
    ok('7. база: молитва опубликована от имени Анны', pr == '1', [l for l in be.log if 'prayers' in l[1]][-2:])
    sid = A.evaluate("(()=>{const p=JSON.parse(localStorage.getItem('sob_prayers')||'[]').find(x=>x.t&&x.t.startsWith('E2E'));return p?p.sid||null:null})()")
    ok('7. приложение узнало номер своей молитвы на сервере (для «Бог ответил», удаления)', sid and str(sid) == q1("select max(id) from prayers;"), sid)
    if sid:
        A.evaluate("openPrayer(1e9+%s)" % sid); A.wait_for_timeout(800)
        if A.is_visible('#pans'):
            A.click('#pans'); A.wait_for_timeout(500); A.fill('#ptest', 'Пришли трое новых людей. Слава Богу!'); A.click('#ptok'); A.wait_for_timeout(2000)
    ans = q1(f"select coalesce(answered::text,'') from prayers where id={sid or 0};")
    ok('7. «Бог ответил» сохранено на сервере (изменение своей молитвы)', 'трое новых' in ans, ans[:80])
    B_.reload(); B_.wait_for_timeout(3500); dismiss(B_); B_.evaluate("closeSheet();show('feed')"); B_.wait_for_timeout(2500)
    ok('7. Борис видит молитву Анны на «Стене молитв»', 'новую группу в Вике' in B_.inner_text('#s-feed'))
    # ---------- 8. Ихти: вопрос и ответ ----------
    A.evaluate("closeSheet();openHelp()"); A.wait_for_timeout(1200)
    A.fill('#ixq', 'Где найти ближайшие собрания?'); A.press('#ixq', 'Enter'); A.wait_for_timeout(2500)
    log = A.evaluate("(document.getElementById('ixlog')||{}).innerText||''")
    ok('8. Ихти: вопрос ушёл на сервер, ответ показан', IHTI and 'ближайшие' in IHTI[-1].get('q', '') and 'Сейчас' in log, log[-160:])
    ok('8. личные данные не уходят в вопрос Ихти (почта)', IHTI and 'anna@e2e.test' not in json.dumps(IHTI[-1], ensure_ascii=False))
    # ---------- 9. голосовое обучение Ихти ----------
    A.evaluate("closeSheet();document.getElementById('ixg')&&document.getElementById('ixg').remove();window.__media.length=0;window.__tts.length=0")
    A.evaluate("t3Start()"); A.wait_for_timeout(800)
    for _ in range(4):
        if A.is_visible('#t3n'): A.tap('#t3n'); A.wait_for_timeout(2600)
    media = A.evaluate("__media"); tts = A.evaluate("__tts"); stp = A.evaluate("__T3&&__T3()")
    print('   обучение: шаг', stp and stp.get('id'), '; аудио:', media[:3], '; голос телефона:', [t[:30] for t in tts[:2]])
    ok('9. обучение идёт по шагам', stp and stp.get('i', 0) >= 2 if isinstance(stp, dict) else False, stp)
    sil = 'data:audio/mpeg;base64,SUQzBAAAAAAAI1RTU0UAAAAPAAADTGF2ZjYwL'   # беззвучный файл разблокировки (T3SIL)
    real = [m for m in media if m != sil and m.strip()]
    spoken = [t for t in tts if t.strip()]
    ok('9. звук обучения разблокирован касанием «Начать» (iPhone)', sil in media)
    have = A.evaluate("T3.filter(s=>(window.IXV||{})[s.id]).length")
    print(f'   записанных фраз для нового обучения: {have} из', A.evaluate("T3.length"), '; сыграно записей:', real[:2], '; голос телефона (текст):', [t[:30] for t in spoken[:2]])
    ok('9. неподходящая запись не звучит (запись — только если её текст совпадает с шагом)', all('/voice/ixti/' in m for m in real))
    A.evaluate("try{t3End(true)}catch(e){}")
    # ---------- 10. перезагрузка: всё на месте ----------
    A.reload(); A.wait_for_timeout(3500)
    ok('10. после перезагрузки Анна по-прежнему вошла', A.evaluate("document.getElementById('login').classList.contains('off')"))
    A.evaluate("syncMeets&&syncMeets()"); A.wait_for_timeout(2000)
    A.evaluate("openMeet(meets.find(m=>m.sid==%d).id)" % mid); A.wait_for_timeout(1500)
    ok('10. после перезагрузки запись на собрание видна (нет кнопки «Я приду»)', not A.is_visible('#sheet #go') and A.is_visible('#sheet #tochat'))
    A.evaluate("closeSheet();__openSrvChat(%s)" % cid); A.wait_for_timeout(2500)
    got = A.evaluate("[...document.querySelectorAll('#cmsgs .m')].map(d=>d.textContent)")
    ok('10. после перезагрузки переписка на месте', any('Приду с другом' in x for x in got) and any('Ждём вас' in x for x in got), got[-3:])
    A.evaluate("show('profile')"); A.wait_for_timeout(1500)
    ok('10. после перезагрузки любимый стих в профиле', vref in A.inner_text('#s-profile'))
    A.evaluate("show('feed')"); A.wait_for_timeout(2500)
    ok('10. после перезагрузки молитва на стене', 'новую группу в Вике' in A.inner_text('#s-feed'))
    # ---------- 11. безопасность в сценарии ----------
    leak = q1(f"select count(*) from meet_private where meet_id={mid};")
    errs_all = eA + eB
    rest_err = [l for l in be.log if l[2] >= 500]
    print('   запросов к серверу:', len(be.log), '; ошибок 5xx:', rest_err[:3], '; 4xx:', [l for l in be.log if 400 <= l[2] < 500][:6])
    ok('11. сервер не вернул ни одной ошибки 5xx', not rest_err)
    print('   время открытия приложения (до экрана входа), с:', LOADT)
    if SLOW: ok('медленный телефон: приложение открывается ≤ 20 с', LOADT and max(LOADT) <= 20, LOADT)
    print('errors', errs_all[:4]); ok('нет ошибок JavaScript у обоих пользователей', not errs_all)
    b.close()
print('ИТОГО', sum(res), '/', len(res)); sys.exit(0 if all(res) else 1)
