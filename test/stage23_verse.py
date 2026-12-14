"""«Стих дня» на карте: компактная карточка, раскрытие и сворачивание касанием (согласовано с Антоном 02.12.2026).

Причина: на настоящем iPhone карточка занимала ~44% экрана (242 px из 553 на iPhone SE в Chrome) и перекрывала
кнопки карты «2D» и «моё местоположение».
Проверяется на 6 размерах телефонов (iPhone SE/15/15 Pro Max PWA, Android) и в горизонтальном положении:
- свёрнута: заголовок «Стих дня», ссылка на книгу и стих, не больше 2 строк текста; не перекрывает кнопки карты,
  фильтры, кнопку «+» и вкладки; целиком на экране;
- касание раскрывает: полный текст стиха без обрезки, длинный стих прокручивается внутри, карточка не заходит
  на вкладки и фильтры; повторное касание сворачивает к исходной высоте; клавиатура (Enter/пробел) тоже работает;
- тексты и ссылки стихов не изменены (контрольная сумма списка DAYV).
Движок — Chromium с эмуляцией телефонов (флаг --webkit — WebKit). Это не замена проверки на настоящем iPhone.
"""
import sys, os, re, json, hashlib
HERE = os.path.dirname(os.path.abspath(__file__))
_argv = sys.argv; sys.argv = [sys.argv[0]] + [a for a in _argv[1:] if a == '--webkit']
_src = open(os.path.join(HERE, 'mobile_qa.py'), encoding='utf-8').read()
_src = _src[:_src.rindex('\nwith sync_playwright() as p:')]
exec(compile(_src, 'mobile_qa_harness', 'exec'))
sys.argv = _argv

R = os.path.dirname(HERE)
res = []
def chk(dev, name, cond, info=''):
    res.append(bool(cond)); print(('✓ ' if cond else '✗ ') + f'{dev}: {name}' + (f' — {info}' if (info and not cond) else ''))

# тексты стихов и ссылки не должны меняться: контрольная сумма списка на 02.12.2026
src = open(os.path.join(R, 'src', 'app.js'), encoding='utf-8').read()
DAYV = json.loads(re.search(r'const DAYV=(\[.*?\]);\n', src).group(1))
chk('все', 'тексты и ссылки стихов не изменены (366 стихов)', len(DAYV) == 366 and
    hashlib.sha256(json.dumps(DAYV, ensure_ascii=False).encode()).hexdigest()[:16] == '7468bfd0986efc0a')
# дополнительные настоящие размеры: видимая область страницы с панелями браузера (приблизительно — панели Safari
# меняются при прокрутке) и установленная PWA на весь экран
EXTRA = [
    ('iphone-se1-safari', 320, 460, UA_IOS_SAFARI, False),     # iPhone SE 1-го поколения, 4"
    ('iphone-13mini-safari', 375, 629, UA_IOS_SAFARI, False),
    ('iphone-14-safari', 390, 664, UA_IOS_SAFARI, False),
    ('iphone-16pm-safari', 440, 776, UA_IOS_SAFARI, False),
    ('iphone-16pm-pwa', 440, 956, UA_IOS_SAFARI, True),
    ('galaxy-s8-chrome', 360, 668, UA_ANDROID, False),
]
LONG = max(range(len(DAYV)), key=lambda i: len(DAYV[i][0]))

GEO = """(()=>{const R=e=>{if(!e||e.offsetParent===null)return null;const b=e.getBoundingClientRect();return {l:b.left,t:b.top,r:b.right,b:b.bottom,w:b.width,h:b.height}};
 const v=document.getElementById('verse'),i=v&&v.querySelector('i'),body=v&&v.querySelector('.vbody');
 const lh=i?parseFloat(getComputedStyle(i).lineHeight)||22:22;
 const vis=(()=>{if(!i)return 0;const IR=i.getBoundingClientRect(),VR=(i.closest('.vbody')||i).getBoundingClientRect(),bot=Math.min(IR.bottom,VR.bottom),rg=document.createRange();rg.selectNodeContents(i);
   const cs=[...rg.getClientRects()].filter(r=>r.width>1&&r.top+r.height/2<bot).map(r=>r.top+r.height/2).sort((a,b)=>a-b);let n=0,last=-1e9;for(const c of cs){if(c-last>lh*0.6){n++;last=c}}return n})();
 return {v:R(v),i:R(i),lines:vis,clamped:i?i.scrollHeight>i.clientHeight+2:null,
   body:body?{sh:body.scrollHeight,ch:body.clientHeight,oy:getComputedStyle(body).overflowY}:null,
   text:v?v.innerText:'',exp:v?v.getAttribute('aria-expanded'):null,role:v?v.getAttribute('role'):null,
   others:{loc:R(document.getElementById('loc')),map3d:R(document.getElementById('map3d')),add:R(document.getElementById('add')),
     tab:R(document.getElementById('tabbar')),chips:R(document.getElementById('chips')),top:R(document.querySelector('.top')),ihti:R(document.getElementById('ihelp'))},
   vw:innerWidth,vh:innerHeight}})()"""
def hit(a, b):
    return a and b and a['l'] < b['r'] - 1 and b['l'] < a['r'] - 1 and a['t'] < b['b'] - 1 and b['t'] < a['b'] - 1
def settle(pg):
    pg.wait_for_timeout(700)

def run(dev, w, h, ua, pwa, landscape=False):
    AUTH['mode'] = 'good'; ctx, pg, errs = mk(b, w, h, ua, pwa, landscape); login(pg); pg.wait_for_timeout(1500)
    pg.evaluate("document.querySelectorAll('.toast').forEach(e=>e.remove())")
    if landscape:
        chk(dev, 'горизонтально: карточка скрыта, карту не закрывает', pg.evaluate("getComputedStyle(document.getElementById('verse')).display==='none'"))
        ctx.close(); return
    g = pg.evaluate(GEO); v = g['v']
    ref = pg.evaluate("window.__verse&&__verse.cur()") or [None, None]
    chk(dev, 'свёрнута: есть «Стих дня», ссылка на стих и начало текста',
        v and 'Стих дня' in g['text'] and ref[1] and ref[1] in g['text'] and ref[0] and ref[0][:20] in g['text'], g['text'][:80])
    chk(dev, 'свёрнута: не больше 2 строк текста', g['lines'] <= 2, f"строк {g['lines']}")
    chk(dev, 'свёрнута: компактная (≤ 130 px)', v and v['h'] <= 130, f"высота {v and round(v['h'])}")
    chk(dev, 'свёрнута: целиком на экране', v and v['t'] >= 0 and v['b'] <= g['vh'] and v['l'] >= 0 and v['r'] <= g['vw'], json.dumps(v))
    over = [k for k, o in g['others'].items() if hit(v, o)]
    chk(dev, 'свёрнута: не перекрывает кнопки карты, фильтры, «+», вкладки и Ихти', not over, ', '.join(over) + ' ' + json.dumps({k: g['others'][k] for k in over}))
    chk(dev, 'доступна: кнопка с aria-expanded=false', g['role'] == 'button' and g['exp'] == 'false', f"{g['role']} {g['exp']}")
    h0 = v['h']; clamped0 = g['clamped']; text0 = g['text'].replace('\n', ' ')
    # касание раскрывает
    pg.tap('#verse'); settle(pg); g = pg.evaluate(GEO); v = g['v']
    full = ref[0] or ''
    # 03.12.2026: короткий стих дня целиком помещается в свёрнутую карточку — тогда раскрывать нечего и высота
    # не обязана расти; но свёрнутая карточка обязана показывать его полностью. Длинный стих — карточка растёт.
    chk(dev, 'касание раскрывает: aria-expanded=true; обрезанный стих — карточка выше, короткий — уже виден целиком',
        g['exp'] == 'true' and (v['h'] > h0 + 4 if clamped0 else (ref[0] or '') in text0),
        f"{g['exp']} {round(v['h'])} vs {round(h0)}, обрезан в свёрнутом: {clamped0}")
    chk(dev, 'раскрыта: полный текст стиха без обрезки', full and full in g['text'].replace('\n', ' ') and g['clamped'] is False, f"clamped {g['clamped']}")
    t = g['others']['tab']; c = g['others']['chips'] or g['others']['top']
    chk(dev, 'раскрыта: не заходит на вкладки и фильтры, на экране', v['b'] <= (t['t'] if t else g['vh']) + 1 and v['t'] >= (c['b'] if c else 0) - 1 and v['t'] >= 0,
        f"карточка {round(v['t'])}–{round(v['b'])}, фильтры до {c and round(c['b'])}, вкладки с {t and round(t['t'])}")
    # повторное касание сворачивает
    pg.tap('#verse'); settle(pg); g = pg.evaluate(GEO)
    chk(dev, 'повторное касание сворачивает к прежней высоте', g['exp'] == 'false' and abs(g['v']['h'] - h0) <= 2 and g['lines'] <= 2, f"{round(g['v']['h'])} vs {round(h0)}")
    # самый длинный стих: в раскрытом виде прокручивается внутри, не вылезает за экран
    pg.evaluate(f"__verse.show({LONG})"); settle(pg); g = pg.evaluate(GEO); hl = g['v']['h']
    chk(dev, 'длинный стих свёрнут тоже в 2 строки', g['lines'] <= 2 and hl <= 130, f"строк {g['lines']}, высота {round(hl)}")
    pg.focus('#verse'); pg.keyboard.press('Enter'); settle(pg); g = pg.evaluate(GEO); v = g['v']; bd = g['body']
    t = g['others']['tab']; c = g['others']['chips'] or g['others']['top']
    fits = bd and bd['sh'] <= bd['ch'] + 2
    scrolls = bd and bd['oy'] in ('auto', 'scroll') and bd['sh'] > bd['ch']
    chk(dev, 'длинный стих: Enter раскрывает, текст целиком (помещается или прокручивается)', g['exp'] == 'true' and (fits or scrolls) and DAYV[LONG][0] in g['text'].replace('\n', ' '), json.dumps(bd))
    chk(dev, 'длинный стих раскрыт: в пределах экрана, вкладки и фильтры свободны', v['t'] >= (c['b'] if c else 0) - 1 and v['b'] <= (t['t'] if t else g['vh']) + 1)
    if scrolls:
        pg.evaluate("document.querySelector('#verse .vbody').scrollTop=9999"); pg.wait_for_timeout(200)
        chk(dev, 'длинный стих: прокрутка доходит до конца, карточка остаётся раскрытой', pg.evaluate("(b=>b.scrollTop>0&&Math.abs(b.scrollTop+b.clientHeight-b.scrollHeight)<3)(document.querySelector('#verse .vbody'))") and pg.evaluate("document.getElementById('verse').getAttribute('aria-expanded')") == 'true')
    pg.keyboard.press(' '); settle(pg)
    chk(dev, 'пробел сворачивает', pg.evaluate("document.getElementById('verse').getAttribute('aria-expanded')") == 'false')
    # временная заметка Ихти (например «Обучение обновилось…») появляется там же, где карточка: пока она видна,
    # свёрнутая карточка уходит, чтобы не закрывать её; заметка исчезла — карточка вернулась
    pg.evaluate("document.querySelectorAll('#ph>.ixnote').forEach(e=>e.remove())")   # одна заметка за раз (так устроено приложение)
    pg.evaluate("(()=>{const b=document.createElement('button');b.className='ixnote';b.id='tnote';b.style.cssText='left:12px;right:12px;bottom:112px';b.textContent='🎓 Проверка заметки';document.getElementById('ph').append(b)})()")
    pg.wait_for_timeout(400)
    vis = pg.evaluate("(()=>{const v=document.getElementById('verse'),n=document.getElementById('tnote'),cs=getComputedStyle(v);const a=v.getBoundingClientRect(),b=n.getBoundingClientRect();const inter=a.left<b.right&&b.left<a.right&&a.top<b.bottom&&b.top<a.bottom;return {op:+cs.opacity,pe:cs.pointerEvents,inter,hit:document.elementFromPoint((b.left+b.right)/2,(b.top+b.bottom)/2)===n}})()")
    chk(dev, 'заметка Ихти поверх места карточки: карточка уходит, заметку можно нажать', (not vis['inter'] or (vis['op'] < 0.05 and vis['pe'] == 'none')) and vis['hit'], json.dumps(vis))
    pg.evaluate("document.getElementById('tnote').remove()"); pg.wait_for_timeout(400)
    chk(dev, 'заметка исчезла — карточка снова видна', pg.evaluate("+getComputedStyle(document.getElementById('verse')).opacity") > 0.95)
    pg.screenshot(path=os.path.join(OUT, dev, 'verse.png')) if os.path.isdir(os.path.join(OUT, dev)) else None
    chk(dev, 'нет ошибок JavaScript', not errs, '; '.join(errs[:2]))
    ctx.close()

with sync_playwright() as p:
    b = getattr(p, ENGINE).launch()
    for dev, w, h, ua, _ in DEVICES + EXTRA:
        run(dev, w, h, ua, dev.endswith('pwa'))
    for dev, w, h, ua in LANDSCAPE:
        run(dev, w, h, ua, False, landscape=True)
    b.close()
print(f'ИТОГО {sum(res)} / {len(res)}'); sys.exit(0 if all(res) else 1)
