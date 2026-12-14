"""Атрибуция карты: XSS через строку атрибуции стороннего источника (GHSA-jrc7-96c5-q579) не выполняется.

Настоящая MapLibre GL 4.7.1 (test/vendor) в Chromium. Штатный AttributionControl получает вредную строку как
сторонний TileJSON и вставляет её как HTML: обработчик выполняется (контроль, что тест ловит уязвимость).
safeAttribControl из src/app.js с той же строкой: ничего не выполняется, ссылки https и текст © сохраняются.
Карта не создаётся (WebGL не нужен): вызывается метод обновления атрибуции на подставном объекте карты.
Запуск: python3 test/map_attrib_xss.py
"""
import os, re, sys
from playwright.sync_api import sync_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
res = []
def t(n, c, note=''): res.append(bool(c)); print(('✓ ' if c else '✗ ') + n + (f'  — {note}' if note and not c else ''))

app = open(os.path.join(ROOT, 'src/app.js'), encoding='utf-8').read()
a = app.find('function attribNodes('); b = app.find('window.safeAttribControl=safeAttribControl;')
if a < 0 or b < 0:
    print('✗ safeAttribControl не найдена в src/app.js'); print('ИТОГО 0 / 1'); sys.exit(1)
code = app[a:b]
lib = open(os.path.join(ROOT, 'test/vendor/maplibre-gl-4.7.1/maplibre-gl.js'), encoding='utf-8').read()

MAL = ('<a href="https://openfreemap.org" target="_blank">OpenFreeMap</a> &copy; OpenMapTiles '
       '<img src=x onerror="window.__pwn=(window.__pwn||0)+1">'
       '<details open ontoggle="window.__pwn=(window.__pwn||0)+1"><summary>x</summary></details>'
       '<svg><animate onbegin="window.__pwn=(window.__pwn||0)+1" attributeName=x dur=1s></svg>'
       '<a href="javascript:window.__pwn=99">клик</a>')
RUN = """(mode) => new Promise(done => {
  window.__pwn = 0;
  const box = document.createElement('div'); const inner = document.createElement('div'); box.appendChild(inner); document.body.appendChild(box);
  const fakeMap = { style: { stylesheet: {}, sourceCaches: { openmaptiles: { used: true, getSource: () => ({ attribution: %s }) } } },
                    getCanvasContainer: () => ({ offsetWidth: 400 }) };
  const ctl = mode === 'safe' ? safeAttribControl({ compact: true }) : new maplibregl.AttributionControl({ compact: true });
  ctl._map = fakeMap; ctl._container = box; ctl._innerContainer = inner; ctl._updateCompact = () => {};
  ctl._updateAttributions();
  setTimeout(() => done({ pwn: window.__pwn, html: inner.innerHTML,
    hrefs: [...inner.querySelectorAll('a')].map(x => x.getAttribute('href')),
    handlers: [...inner.querySelectorAll('*')].some(el => [...el.attributes].some(at => /^on/i.test(at.name))),
    text: inner.textContent, isSafe: ctl instanceof maplibregl.AttributionControl }), 600);
})""" % repr(MAL).replace("\\'", "'")

with sync_playwright() as p:
    br = p.chromium.launch(); pg = br.new_page()
    pg.set_content('<!doctype html><html><body></body></html>')
    pg.add_script_tag(content=lib); pg.add_script_tag(content=code)
    raw = pg.evaluate(RUN, 'raw')
    t('контроль: штатная атрибуция MapLibre 4.7.1 выполняет код из строки источника (уязвимость воспроизводится)', raw['pwn'] > 0, raw)
    safe = pg.evaluate(RUN, 'safe')
    t('защищённая атрибуция: код из строки не выполнился', safe['pwn'] == 0, safe)
    t('защищённая атрибуция: нет атрибутов-обработчиков on*', not safe['handlers'], safe['html'][:200])
    t('защищённая атрибуция: ссылка javascript: убрана, https оставлена', safe['hrefs'] == ['https://openfreemap.org'], safe['hrefs'])
    t('защищённая атрибуция: текст «© OpenMapTiles» и «OpenFreeMap» на месте', '© OpenMapTiles' in safe['text'] and 'OpenFreeMap' in safe['text'], safe['text'])
    t('защищённая атрибуция — наследник штатного элемента (тот же вид и сворачивание)', safe['isSafe'])
    t('ссылки открываются в новой вкладке без доступа к окну (noopener)', pg.evaluate("() => [...document.querySelectorAll('a[href^=\"https\"]')].slice(-1)[0].rel") == 'noopener noreferrer')
    br.close()
t('useGL: штатная атрибуция выключена, добавляется защищённая', "attributionControl:false" in app and 'safeAttribControl({compact:true})' in app)
print(f'ИТОГО {sum(res)} / {len(res)}'); sys.exit(0 if all(res) else 1)
