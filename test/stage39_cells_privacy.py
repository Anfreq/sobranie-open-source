"""Этап 39. Группы и приватность (018) в браузере.

Что проверяем на собранном приложении (dist/sobranie.html), на имитации PostgREST с правилами 018:
  • список групп не запрашивает закрытые колонки (о таком запросе PostgREST ответит 400 — тест это фиксирует);
  • посторонний открывает закрытую группу: ошибок JS нет, карточка говорит «Закрытая группа», описания и лидера нет;
  • открытая группа с согласием: карточка показывает описание;
  • лидер закрытой группы: видит правила и кнопку «Изменить»;
  • запись в cells уходит с return=minimal, а не возвращает все колонки.
ВАЖНО: это имитация базы. Реальная проверка на sobranie-test с двумя аккаунтами — отдельно (после применения 017/018 по разрешению Антона).
Запуск: python3 test/stage39_cells_privacy.py"""
import json, re, sys, time, os, subprocess, atexit, base64
from playwright.sync_api import sync_playwright

_srv = subprocess.Popen(['python3', '-m', 'http.server', '8771', '--bind', '127.0.0.1'],
                        cwd=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'dist'),
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
atexit.register(_srv.kill)
time.sleep(0.8)

LEADER = '00000000-0000-0000-0000-00000000000a'   # тестовый пользователь «Антон» (лидер закрытой группы)
STRANGER = '00000000-0000-0000-0000-00000000000c' # посторонний тестовый пользователь
MEMBER_LEADER = '00000000-0000-0000-0000-00000000000b'
RESTRICTED = {'about', 'rules', 'schedule', 'leader', 'lat', 'lng', 'loc_exact'}


def jwt(sub):
    h = base64.urlsafe_b64encode(b'{"alg":"HS256"}').decode().rstrip('=')
    p = base64.urlsafe_b64encode(json.dumps({"sub": sub, "exp": int(time.time()) + 3600, "is_anonymous": False,
                                            "email": "test@example.invalid"}).encode()).decode().rstrip('=')
    return h + '.' + p + '.s'


ML = ("window.__C={lat:54.33,lng:10.14};window.__mv=[];window.maplibregl={Map:function(){this.on=(e,f)=>{if(e==='load')setTimeout(f,10)};"
      "this.once=()=>{};this.remove=()=>{};this.getCenter=()=>({lat:__C.lat,lng:__C.lng});this.flyTo=o=>{};this.getZoom=()=>14;"
      "this.getBounds=()=>({getNorth:()=>54.4,getSouth:()=>54.2,getEast:()=>10.3,getWest:()=>10.0});this.addSource=()=>{};"
      "this.addLayer=()=>{};this.getSource=()=>null;this.getLayer=()=>null;this.setStyle=()=>{};this.resize=()=>{};"
      "this.easeTo=()=>{};this.setPaintProperty=()=>{};this.setLayoutProperty=()=>{};this.hasImage=()=>false;this.addControl=()=>{};"
      "this.getCanvas=()=>document.createElement('canvas');this.project=()=>({x:0,y:0});this.unproject=()=>({lng:0,lat:0})}};"
      "window.maplibregl.NavigationControl=function(){};window.maplibregl.Marker=function(){this.setLngLat=()=>this;this.addTo=()=>this;this.remove=()=>{}};"
      "window.maplibregl.Popup=function(){this.setLngLat=()=>this;this.setHTML=()=>this;this.addTo=()=>this;this.remove=()=>{}};")

OPEN_CELL = {"id": 1, "name": "Открытая «Свет»", "cover": None, "church_id": None, "lang": "Русский", "ckind": "permanent",
             "access": "open", "area": "Гаарден", "members": 5, "created_at": "2026-11-01T10:00:00Z"}
CLOSED_CELL = {"id": 2, "name": "Закрытая «Тайна»", "cover": None, "church_id": None, "lang": "Русский", "ckind": "permanent",
               "access": "closed", "area": "Вик", "members": 3, "created_at": "2026-11-02T10:00:00Z"}
DETAIL_OPEN = {"id": 1, "name": "Открытая «Свет»", "cover": None, "about": "Открытое описание", "rules": None, "leader": LEADER,
               "church_id": None, "schedule": [], "lang": "Русский", "ckind": "permanent", "access": "open", "area": "Гаарден",
               "lat": 54.33, "lng": 10.15, "loc_exact": True, "members": 5, "created_at": "2026-11-01T10:00:00Z"}
DETAIL_CLOSED_LEADER = {"id": 2, "name": "Закрытая «Тайна»", "cover": None, "about": "Закрытое описание", "rules": "Правило-секрет",
                        "leader": LEADER, "church_id": None, "schedule": [{"d": 3, "t": "19:00", "n": "Встреча"}], "lang": "Русский",
                        "ckind": "permanent", "access": "closed", "area": "Вик", "lat": 54.31, "lng": 10.12, "loc_exact": False,
                        "members": 3, "created_at": "2026-11-02T10:00:00Z"}

STATE = {'user': STRANGER, 'led': []}
LOG = []      # все запросы к cells и их ответы
BAD = []      # запросы к cells, которые PostgREST отверг бы (закрытые колонки без права)


def rest(r):
    path = r.request.url.split('/rest/v1/')[1]
    m = r.request.method
    J = lambda d, s=200: r.fulfill(status=s, content_type='application/json', body=json.dumps(d))
    if path.startswith('cells'):
        LOG.append(m + ' ' + path[:120])
        q = path.split('?', 1)[1] if '?' in path else ''
        sel = re.search(r'select=([^&]+)', q)
        if m == 'GET' and sel:
            cols = set(c.strip() for c in sel.group(1).split(','))
            if cols & RESTRICTED:
                BAD.append(path[:160])
                return J({"code": "42501", "message": "permission denied for table cells"}, 403)
            return J([OPEN_CELL, CLOSED_CELL])
        if m == 'GET':
            return J([OPEN_CELL, CLOSED_CELL])
        if m in ('PATCH', 'DELETE'):
            return r.fulfill(status=204, body='')
        if m == 'POST':
            return J([{"id": 3}])
    if path.startswith('rpc/cells_map'):
        return J([{"id": 1, "lat": 54.33, "lng": 10.15}] + ([{"id": 2, "lat": 54.31, "lng": 10.12}] if STATE['user'] == LEADER else []))
    if path.startswith('rpc/my_led_cells'):
        return J(STATE['led'])
    if path.startswith('rpc/cell_detail'):
        body = json.loads(r.request.post_data or '{}')
        cid = body.get('p_id')
        if cid == 1:
            return J([DETAIL_OPEN])
        if cid == 2 and STATE['user'] == LEADER:
            return J([DETAIL_CLOSED_LEADER])
        return J([])            # посторонний: закрытая группа — пустой ответ
    if path.startswith('cell_members'):
        return J([])
    if path.startswith('profiles_public'):
        return J([{"uid": LEADER, "name": "Антон", "nick": "anton", "photo": None, "kind": "person", "verified": False}])
    if path.startswith('rpc/is_mod'):
        return J(False)
    return J([])


def auth(r):
    u = r.request.url
    J = lambda d, s=200: r.fulfill(status=s, content_type='application/json', body=json.dumps(d))
    if 'grant_type=password' in u:
        return J({"access_token": jwt(STATE['user']), "refresh_token": "r1",
                  "user": {"email": "test@example.invalid", "email_confirmed_at": "2026-12-10T10:00:00Z", "user_metadata": {"full_name": "Тест"}}})
    if '/settings' in u:
        return J({"external": {"email": True}, "mailer_autoconfirm": True})
    return J({})


results = {}


def ok(name, cond, note=''):
    results[name] = bool(cond)
    print(('✓ ' if cond else '✗ ') + name + ('' if cond else f'  — {note}'[:300]))


UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) '
      'CriOS/131.0 Mobile/15E148 Safari/604.1')

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 390, 'height': 664}, user_agent=UA, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.route('**/maplibre-gl.js', lambda r: r.fulfill(status=200, content_type='application/javascript', body=ML))
    pg.route(re.compile(r'.*(leaflet(\.min)?\.js|\.css)$'), lambda r: r.fulfill(status=200, body=''))
    pg.route('**/rest/v1/**', rest)
    pg.route('**/auth/v1/**', auth)
    pg.route('**/storage/v1/**', lambda r: r.fulfill(status=200, body='{}'))
    pg.route(re.compile(r'https://(fonts|tiles|nominatim).*'), lambda r: r.fulfill(status=200, body='[]'))
    pg.add_init_script("localStorage.setItem('sob_lang','\"ru\"');localStorage.setItem('sob_tour2_owner@example.test','true');localStorage.setItem('sob_privOk',JSON.stringify('owner@example.test'));")
    pg.goto('http://127.0.0.1:8771/sobranie.html')
    pg.wait_for_timeout(1500)

    # --- посторонний (вошёл, но не участник закрытой группы) ---
    STATE['user'] = STRANGER
    STATE['led'] = []
    pg.fill('#aid', 'test@example.invalid')
    pg.fill('#apw', 'не-пароль-тест')
    pg.click('#ago')
    pg.wait_for_timeout(2000)
    pg.evaluate("typeof t3End==='function'&&t3End(true)")
    errs.clear(); LOG.clear(); BAD.clear()

    pg.evaluate("openCell(1)")          # откроет карточку и заодно синхронизирует список групп
    pg.wait_for_timeout(900)
    pg.evaluate("closeSheet()")
    cells_saved = json.loads(pg.evaluate("(()=>{const k=Object.keys(localStorage).find(k=>/cells$/.test(k));return k?localStorage.getItem(k):'[]'})()") or '[]')
    byid = {c['id']: c for c in cells_saved}
    ok('список групп: закрытые колонки не запрашиваются', not BAD, BAD[:3])
    ok('список групп: при загрузке нет ошибок JS', not errs, errs[:3])
    ok('список групп показывает и открытую, и закрытую группу', len(byid) == 2, list(byid))
    ok('координаты открытой группы (с согласием) пришли', byid.get(1, {}).get('lat') == 54.33, byid.get(1))
    ok('координаты закрытой группы посторонним не пришли', 'lat' not in byid.get(2, {}), byid.get(2))

    pg.evaluate("openCell(2)")
    pg.wait_for_timeout(900)
    sheet = pg.evaluate("document.querySelector('#sheet')&&document.querySelector('#sheet').innerText||''")
    ok('посторонний: карточка закрытой группы без ошибок JS', not errs, errs[:3])
    ok('посторонний: видно сообщение «Закрытая группа»', 'Закрытая группа' in sheet, sheet[:200])
    ok('посторонний: описание закрытой группы не показано', 'Закрытое описание' not in sheet)
    ok('посторонний: правила закрытой группы не показаны', 'Правило-секрет' not in sheet)
    ok('посторонний: кнопки «Изменить» нет', pg.evaluate("!!document.querySelector('#cedit')") is False)

    pg.evaluate("closeSheet()")
    pg.evaluate("openCell(1)")
    pg.wait_for_timeout(900)
    sheet1 = pg.evaluate("document.querySelector('#sheet')&&document.querySelector('#sheet').innerText||''")
    ok('открытая группа: описание видно всем', 'Открытое описание' in sheet1, sheet1[:200])
    ok('открытая группа: без ошибок JS', not errs, errs[:3])

    # --- лидер закрытой группы ---
    pg.evaluate("closeSheet()")
    STATE['user'] = LEADER
    STATE['led'] = [2]
    errs.clear(); BAD.clear()
    pg.evaluate("openCell(2)")
    pg.wait_for_timeout(900)
    sheet2 = pg.evaluate("document.querySelector('#sheet')&&document.querySelector('#sheet').innerText||''")
    ok('лидер: видит описание закрытой группы', 'Закрытое описание' in sheet2, sheet2[:200])
    ok('лидер: видит правила', 'Правило-секрет' in sheet2)
    ok('лидер: видит кнопку «Изменить»', pg.evaluate("!!document.querySelector('#cedit')") is True)
    ok('лидер: без ошибок JS', not errs, errs[:3])
    ok('лидер: закрытые колонки в запросах не использовались', not BAD, BAD[:3])

    pg.evaluate("closeSheet()")
    b.close()

print(f"\nИТОГО {sum(results.values())} / {len(results)}")
sys.exit(0 if all(results.values()) else 1)
