"""Точное место для организатора (решение Антона 02.12.2026; ошибка с iPhone: «после создания точка не в подтверждённом месте»).
Сервер публикует у закрытых собраний и ячеек центр квадрата ~500 м — так задумано для посторонних.
Проверяется:
  - организатор видит СВОЁ закрытое собрание и лидер — СВОЮ ячейку в точном месте (из закрытых таблиц);
  - чужие закрытые собрания остаются в квадрате, их точные точки приложение даже не запрашивает;
  - без закрытых таблиц (миграции 012/013 не применены) — ничего не ломается, точка остаётся квадратом;
  - «Ориентир» закрытого собрания (013) показывается организатору в карточке и подставляется в правку.
Сервер подменён (как в stage6); Supabase, RLS и рабочая база не используются — их проверяет test/db_location_privacy.py."""
import os, re, json, sys
HERE = os.path.dirname(os.path.abspath(__file__))
_src = open(os.path.join(HERE, 'stage6.py'), encoding='utf-8').read().split('\nwith sync_playwright')[0]
exec(compile(_src, 'stage6_harness', 'exec'))

EX = (54.323331, 10.122811)                 # точное подтверждённое место
CO = (54.32175, 10.12125)                   # то же место после огрубления сервером (центр квадрата)
OWN = {"id": 41, "uid": U, "t": "Моё домашнее", "type": "home", "category": "cell", "place_kind": "home", "going": 1,
       "lat": CO[0], "lng": CO[1], "area": "Вик", "lang": "Русский", "host": "Антон", "nick": "anton", "about": "",
       "starts_at": iso(now + 86400e3), "ends_at": iso(now + 86400e3 + 72e5), "vis": "approved", "place_note": None}
OTHER = {**OWN, "id": 42, "uid": B, "t": "Чужое домашнее", "host": "Борис", "nick": "boris"}
CELL = {"id": 7, "name": "Моя ячейка", "leader": U, "members": 3, "access": "closed", "ckind": "permanent", "lang": "Русский",
        "area": "Вик", "schedule": [{"d": 3, "t": "19:00", "n": "Встреча"}], "lat": CO[0], "lng": CO[1]}
MODE = {'priv': True}
asked = []
base_rest = rest
def rest2(r):
    path = r.request.url.split('/rest/v1/')[1]
    J = lambda d, s=200: r.fulfill(status=s, content_type='application/json', body=json.dumps(d))
    if path.startswith('meets?select=id,uid'): return J([OWN, OTHER])  # контракт: явный список колонок (MEET_COLS)
    if path.startswith('rpc/meet_hosts'): return J([{'id': m['id'], 'host': m.get('host',''), 'nick': m.get('nick','')} for m in [OWN, OTHER]])
    if path.startswith('meets?select=*'): return J([OWN, OTHER])
    if path.startswith('cells?select=id'): return J([CELL])
    if path.startswith('meet_private?select=meet_id,lat,lng'):
        asked.append(path)
        if not MODE['priv']: return J({"message": "relation does not exist"}, 404)
        ids = [int(x) for x in re.findall(r'\d+', path.split('in.')[1])]
        return J([{"meet_id": i, "lat": EX[0], "lng": EX[1]} for i in ids if i == OWN['id']])
    if path.startswith('cell_private?select=cell_id,lat,lng'):
        asked.append(path)
        if not MODE['priv']: return J({"message": 'relation "public.cell_private" does not exist'}, 404)
        return J([{"cell_id": CELL['id'], "lat": EX[0], "lng": EX[1]}])
    if path.startswith('meet_private?select=*'): return J([{"meet_id": OWN['id'], "addr": "Feldstr. 10", "lat": EX[0], "lng": EX[1]}])
    if path.startswith('meet_private?select=addr,lat,lng'): return J([{"addr": "Feldstr. 10", "lat": EX[0], "lng": EX[1]}])
    if path.startswith('meet_place_private'):
        if not MODE['priv']: return J({"message": "relation does not exist"}, 404)
        return J([{"note": "вход со двора, 3 этаж", "photo": None}])
    return base_rest(r)
rest = rest2

res2 = []
def chk(k, v, info=''):
    res2.append(bool(v)); print(('✓ ' if v else '✗ ') + k + (f' — {info}' if info and not v else ''))
def near(a, b): return a and abs(a['lat'] - b[0]) < 1e-6 and abs(a['lng'] - b[1]) < 1e-6
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch()
    def run(priv):
        MODE['priv'] = priv; asked.clear(); AUTH['mode'] = 'good'
        pg = b.new_page(viewport={'width': 402, 'height': 874}); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.route('**/maplibre-gl.js', lambda r: r.fulfill(status=200, content_type='application/javascript', body=ML))
        pg.route(re.compile(r'.*(leaflet(\.min)?\.js|\.css)$'), lambda r: r.fulfill(status=200, body=''))
        pg.route('**/rest/v1/**', rest); pg.route('**/auth/v1/**', auth); pg.route('**/storage/v1/**', lambda r: r.fulfill(status=200, body='{}'))
        pg.route(re.compile(r'https://(fonts|tiles|nominatim|photon).*'), lambda r: r.fulfill(status=200, body='[]'))
        pg.add_init_script("localStorage.setItem('sob_lang','\"ru\"');localStorage.setItem('sob_tour2_owner@example.test','true');localStorage.setItem('sob_privOk',JSON.stringify('owner@example.test'));localStorage.setItem('sob_t3done','true')")
        pg.goto('http://127.0.0.1:8765/sobranie.html'); pg.wait_for_timeout(1200)
        pg.fill('#aid', 'owner@example.test'); pg.fill('#apw', 'secret12'); pg.click('#ago'); pg.wait_for_timeout(3500)
        pg.evaluate("__exact.sync()"); pg.wait_for_timeout(1200)
        return pg, errs
    print('— закрытые таблицы есть (012 применена)')
    pg, errs = run(True)
    own, other, cell = pg.evaluate(f"__exact.meet({OWN['id']})"), pg.evaluate(f"__exact.meet({OTHER['id']})"), pg.evaluate(f"__exact.cell({CELL['id']})")
    chk('организатор видит своё закрытое собрание в точном месте', near(own, EX) and own['exact'], own)
    chk('лидер видит свою закрытую ячейку в точном месте', near(cell, EX) and cell['exact'], cell)
    chk('чужое закрытое собрание остаётся в квадрате', near(other, CO) and not other['exact'], other)
    ids = [int(x) for a in asked if a.startswith('meet_private') for x in re.findall(r'\d+', a.split('in.')[1])]
    chk('точные точки чужих собраний приложение не запрашивает', ids and OTHER['id'] not in ids, asked)
    pg.evaluate(f"__exact.open({OWN['id']})"); pg.wait_for_timeout(1500)
    chk('карточка: «Ориентир» закрытого собрания виден организатору', 'вход со двора' in pg.inner_text('#sheet'))
    pg.evaluate("closeSheet()"); pg.wait_for_timeout(300)
    pg.evaluate(f"__exact.edit({OWN['id']})"); pg.wait_for_timeout(1200)
    chk('правка: «Ориентир» подставлен и не потеряется при сохранении', pg.evaluate("(document.getElementById('en')||{}).value") == 'вход со двора, 3 этаж')
    chk('нет ошибок JavaScript', not errs, errs[:2]); pg.close()
    print('— закрытых таблиц нет (012/013 не применены, как сейчас на сервере)')
    pg, errs = run(False)
    own = pg.evaluate(f"__exact.meet({OWN['id']})")
    chk('без закрытых таблиц точка остаётся квадратом, ничего не ломается', near(own, CO) and not own['exact'], own)
    pg.evaluate(f"__exact.open({OWN['id']})"); pg.wait_for_timeout(1500)
    chk('карточка открывается и без таблицы примет', 'Моё домашнее' in pg.inner_text('#sheet'))
    chk('нет ошибок JavaScript', not errs, errs[:2]); pg.close()
    b.close()
print(f'ИТОГО {sum(res2)} / {len(res2)}'); sys.exit(0 if all(res2) else 1)
