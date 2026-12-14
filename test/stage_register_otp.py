"""Регистрация по одноразовому коду из письма (без ссылки подтверждения) — поведение интерфейса.

С 10.12.2026 код проверяет сервер (netlify/functions/auth-otp.mjs). Здесь проверяем, как приложение
реагирует на ответы сервера (мок test/otp_server_mock.py, контракт тот же):
  • в форме нет ссылки; поле кода с автозаполнением; вставка 8 цифр не обрезается;
  • неверный код: «Осталось попыток»; после 5 неверных код сожжён — проверка заблокирована до нового кода;
  • блокировка сохраняется после перезагрузки страницы;
  • повторная отправка: таймер 60 с, запрос без пароля; обход кнопкой в DOM ничего не отправляет;
  • вход паролем только после подтверждения; аккаунт сохраняется после успешной проверки;
  • запрос регистрации не содержит пароля в виде кода, а публичный /auth/v1/signup не вызывается.

Что проверяют сервер и модульные тесты: срок 15 минут, одноразовость, суточный лимит, защита от перебора
(test/auth_otp.test.mjs). Здесь это не повторяется.

Запуск:  python3 test/stage_register_otp.py     (нужна сборка: python3 build.py)
"""
import json, os, re, subprocess, atexit, time, urllib.request as _u
from playwright.sync_api import sync_playwright
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from otp_server_mock import OK_CODE, UID, EMAIL, new_state, otp_route, auth_route, user

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8770
_srv = subprocess.Popen(['python3', '-m', 'http.server', str(PORT), '--bind', '127.0.0.1'],
                        cwd=os.path.join(ROOT, 'dist'), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
atexit.register(_srv.kill)
# Ждём именно НАШ сервер: если порт занят чужим процессом, наш сервер сразу выходит, и тест останавливается с ясной ошибкой
for _ in range(150):
    if _srv.poll() is not None:
        raise RuntimeError(f'локальный сервер на порту {PORT} не запустился (порт занят другим процессом)')
    try:
        _u.urlopen(f'http://127.0.0.1:{PORT}/sobranie.html', timeout=1); break
    except Exception:
        time.sleep(0.1)
else:
    raise RuntimeError(f'локальный сервер на порту {PORT} не поднялся за 15 с (сборка dist отсутствует?)')

PW = 'secret12'
ML = "window.maplibregl={Map:function(){this.on=(e,f)=>{if(e==='load')setTimeout(f,10)};this.once=()=>{};this.remove=()=>{};this.getCenter=()=>({lat:54.33,lng:10.14});this.flyTo=()=>{};this.addControl=()=>{};this.getZoom=()=>14;this.getBearing=()=>0;this.getPitch=()=>0;this.setPitch=()=>{};this.setBearing=()=>{};this.resize=()=>{};this.addSource=()=>{};this.addLayer=()=>{};this.getLayer=()=>null;this.getSource=()=>null;this.setFilter=()=>{};this.setPaintProperty=()=>{};this.setLayoutProperty=()=>{};this.setStyle=()=>{};this.getStyle=()=>({layers:[]});this.isStyleLoaded=()=>true;this.loaded=()=>true;this.project=()=>({x:0,y:0});this.unproject=()=>({lng:10.14,lat:54.33});this.getCanvas=()=>document.createElement('canvas');this.fitBounds=()=>{};this.easeTo=()=>{};this.jumpTo=()=>{};this.getContainer=()=>document.createElement('div')};window.maplibregl.NavigationControl=function(){};window.maplibregl.GeolocateControl=function(){};window.maplibregl.ScaleControl=function(){};window.maplibregl.AttributionControl=function(){};window.maplibregl.Marker=function(){this.setLngLat=()=>this;this.addTo=()=>this;this.remove=()=>{};this.getElement=()=>document.createElement('div')};window.maplibregl.Popup=function(){this.setLngLat=()=>this;this.setHTML=()=>this;this.setText=()=>this;this.addTo=()=>this;this.remove=()=>{}};window.maplibregl.LngLatBounds=function(){this.extend=()=>this;this.toArray=()=>[[0,0],[0,0]]};"

state = new_state()


def new_page(b, clock=False):
    pg = b.new_page(viewport={'width': 390, 'height': 664})
    if clock:
        pg.clock.install()
    pg.route('**/maplibre-gl.js', lambda r: r.fulfill(status=200, content_type='application/javascript', body=ML))
    pg.route(re.compile(r'.*(leaflet(\.min)?\.js|\.css)$'), lambda r: r.fulfill(status=200, body=''))
    pg.route('**/rest/v1/**', lambda r: r.fulfill(status=200, content_type='application/json', body='[]'))
    pg.route('**/api/auth-otp/**', otp_route(state))
    pg.route('**/auth/v1/**', auth_route(state))
    pg.route('**/storage/v1/**', lambda r: r.fulfill(status=200, body='{}'))
    pg.route(re.compile(r'https://(fonts|tiles|nominatim|photon).*'), lambda r: r.fulfill(status=200, body='[]'))
    pg.add_init_script("localStorage.setItem('sob_lang','\"ru\"');")
    pg.goto(f'http://127.0.0.1:{PORT}/sobranie.html')
    pg.wait_for_timeout(1200)
    return pg


def logged(pg):
    return pg.evaluate("(()=>{try{const s=JSON.parse(localStorage.getItem('sob_sbsess')||'null');return !!(s&&!s.anon&&s.rt)}catch(e){return false}})()")


def start(pg):
    pg.click('#tup')
    pg.fill('#aname', 'Тест Код')
    pg.fill('#aid', EMAIL)
    pg.fill('#apw', PW)
    pg.fill('#apw2', PW); pg.check('#aage')
    pg.fill('#anick', 'otp_tester')
    pg.click('#ago')
    pg.wait_for_timeout(1200)


def stored_user(pg):
    # проверяем именно сохранённый аккаунт (sob_users); состояние кодов (sob_otpst) содержит почту — это не аккаунт
    return pg.evaluate("(email)=>{const v=localStorage.getItem('sob_users');return !!v&&v.includes(email)}", EMAIL)


def reset():
    global state
    state = new_state()


res = {}


def ok(k, v, note=''):
    res[k] = bool(v)
    print(('✓ ' if v else '✗ ') + k + ((' — ' + str(note)) if note and not v else ''))


with sync_playwright() as p:
    b = p.chromium.launch()

    # 1. форма кода: без ссылки, автозаполнение, аккаунт не сохраняется до проверки
    reset()
    pg = new_page(b)
    start(pg)
    txt = pg.locator('body').inner_text()
    ok('форма кода: нет текста про ссылку из письма', not re.search(r'ссылк', txt, re.I), txt[-200:])
    ok('поле кода: autocomplete=one-time-code (автозаполнение из письма)',
       pg.locator('#otp').get_attribute('autocomplete') == 'one-time-code')
    ml = pg.locator('#otp').get_attribute('maxlength')
    ok('поле кода: цифровая клавиатура и не короче 8 знаков (вставка не обрезается)',
       pg.locator('#otp').get_attribute('inputmode') == 'numeric' and (ml is None or int(ml) >= 8), ml)
    ok('текст формы: говорит про 8-значный код', re.search(r'8-значн', pg.locator('body').inner_text()) is not None)
    # анонимный вход приложения (sb('signup',{}) без почты) остаётся; регистрация по почте в Supabase — нет
    mail_signups = [x for x in state['log'].get('supabase_signup', []) if 'email' in x]
    ok('регистрация уходит на сервер, а не в публичный /auth/v1/signup с почтой',
       len(state['log']['start']) == 1 and not mail_signups, mail_signups)
    ok('в запросе регистрации пароль передан только серверу (тело запроса)',
       PW in json.dumps(state['log']['start'][0]) and state['log']['start'][0].get('email') == EMAIL)
    ok('аккаунт не сохранён локально до проверки кода', not stored_user(pg))
    ok('повторная отправка: кнопка заблокирована таймером сразу после регистрации',
       pg.locator('#otpResend').is_disabled())

    # 2. неверный код: сообщение с числом попыток, сессии нет
    pg.fill('#otp', '00000000')
    pg.click('#lok')
    pg.wait_for_timeout(900)
    body_txt = pg.locator('body').inner_text()
    ok('неверный код: сессии нет', not logged(pg))
    ok('неверный код: сообщение с остатком попыток', re.search(r'Неверный код.*Осталось попыток: 4', body_txt) is not None, body_txt[-200:])
    ok('неверный код: аккаунт не сохранён', not stored_user(pg))
    pg.close()

    # 3. 5 неверных кодов сжигают код: сервер получил 5 проверок, шестая не уходит
    reset()
    pg = new_page(b)
    start(pg)
    state['log']['verify'].clear()
    for _ in range(5):
        pg.fill('#otp', '00000000')
        pg.click('#lok')
        pg.wait_for_timeout(500)
    n_before = len(state['log']['verify'])
    pg.fill('#otp', '00000000')
    pg.evaluate("document.querySelector('#lok').disabled=false")  # даже если кнопку включили вручную
    pg.click('#lok')
    pg.wait_for_timeout(700)
    ok('5 неверных попыток: сервер получил 5 проверок', n_before == 5, n_before)
    ok('после 5 неверных шестая попытка не уходит на сервер', len(state['log']['verify']) == n_before, len(state['log']['verify']))
    ok('после сжигания показано, что нужен новый код',
       re.search(r'Код сожжён.*Запроси новый код', pg.locator('body').inner_text()) is not None)
    # 3b. сожжённый код переживает перезагрузку; новым кодом блокировка снимается
    pg.reload(); pg.wait_for_timeout(1200)
    state['log']['verify'].clear()
    start(pg)
    ok('после перезагрузки проверка заблокирована (кнопка выключена)', pg.locator('#lok').is_disabled())
    pg.evaluate("document.querySelector('#lok').disabled=false")  # обход кнопкой в DOM
    pg.fill('#otp', OK_CODE)
    pg.click('#lok')
    pg.wait_for_timeout(700)
    ok('сожжённый код: даже верный код не уходит на сервер', len(state['log']['verify']) == 0, state['log']['verify'])
    pg.close()

    # 4. повторная отправка: таймер 60 с, тело только с почтой, обход кнопкой ничего не шлёт
    reset()
    pg = new_page(b, clock=True)
    state['log']['resend'].clear()
    start(pg)
    ok('таймер: до 60 с кнопка неактивна', pg.locator('#otpResend').is_disabled())
    pg.clock.run_for(61000)
    pg.wait_for_timeout(200)
    ok('через 60 с кнопка повторной отправки активна', pg.locator('#otpResend').is_enabled())
    pg.click('#otpResend')
    pg.wait_for_timeout(400)
    ok('повторная отправка уходит на сервер', len(state['log']['resend']) == 1, state['log']['resend'][:1])
    if state['log']['resend']:
        rb = state['log']['resend'][0]
        ok('повторная отправка: тело только с почтой (без пароля и типа)', set(rb.keys()) == {'email'}, rb)
    ok('после повторной отправки снова таймер', pg.locator('#otpResend').is_disabled())
    pg.clock.run_for(61000)
    pg.wait_for_timeout(200)
    pg.click('#otpResend')
    pg.wait_for_timeout(300)
    ok('следующая отправка после 60 с тоже уходит', len(state['log']['resend']) == 2, len(state['log']['resend']))
    # перезагрузка не сбрасывает таймер
    pg.click('#otpResend') if pg.locator('#otpResend').is_enabled() else None
    pg.reload(); pg.wait_for_timeout(1200)
    start(pg)
    ok('после перезагрузки повторная отправка заблокирована таймером',
       pg.locator('#otpResend').is_disabled() and re.search(r'через \d+ с', pg.locator('#otpResend').inner_text()) is not None,
       pg.locator('#otpResend').inner_text())
    pg.evaluate("document.querySelector('#otpResend').disabled=false")  # обход кнопкой в DOM
    n = len(state['log']['resend'])
    pg.click('#otpResend')
    pg.wait_for_timeout(400)
    ok('после перезагрузки обход кнопкой не отправляет код на сервер', len(state['log']['resend']) == n)
    pg.close()

    # 5. успешный код: вход паролем и только после проверки аккаунт сохраняется
    reset()
    pg = new_page(b)
    start(pg)
    pg.fill('#otp', '42 42 42 42')   # вставка с пробелами из письма: 8 цифр
    pg.click('#lok')
    pg.wait_for_timeout(1200)
    ok('верный код: сервер подтвердил почту', state['confirmed'])
    ok('верный код: вход выполнен', logged(pg))
    ok('верный код: аккаунт сохранён только после проверки', stored_user(pg))
    pg.close()
    b.close()

# 6. шаблон письма: код вместо ссылки, без пароля (тот же файл, что в письме)
tpl_path = os.path.join(ROOT, 'tools', 'email', 'confirm_signup_ru.html')
tpl = open(tpl_path, encoding='utf-8').read() if os.path.exists(tpl_path) else ''
ok('шаблон письма существует', bool(tpl))
ok('шаблон письма: переменная {{ .Token }} (код)', '{{ .Token }}' in tpl)
ok('шаблон письма: нет ссылки подтверждения', 'ConfirmationURL' not in tpl and 'href' not in tpl.lower())
ok('шаблон письма: пароль не упоминается', not re.search(r'password|пароль', tpl, re.I))

print(f"ИТОГО {sum(res.values())} / {len(res)}")
raise SystemExit(0 if all(res.values()) else 1)
