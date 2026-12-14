#!/usr/bin/env python3
"""Quality Center «Собрания»: одна страница по результатам Quality Gate (test/run_all.py).

Читает test/.quality/last.json и history.jsonl, список непроверенного docs/quality_open_items.json
и пишет dist/quality/index.html (самодостаточная страница, без сети, без секретов).
Каждый набор помечен по тому, ГДЕ он проверяет: статика, имитация, локальная база, браузер Chromium.
«Реальные сервисы» в run_all нет — они выполняются отдельно и честно перечислены в «Не проверено».

  python3 tools/quality_center.py [--out путь]
"""
import html, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QD = os.environ.get('SOB_QUALITY_DIR') or os.path.join(ROOT, 'test', '.quality')

KINDS = [   # (ключ, подпись, признаки в названии набора) — порядок важен: первое совпадение
    ('static', 'статика', r'^синтаксис|навыки|статика|статические|release gate|check_|самопроверка страницы|^приватность'),
    ('browser', 'браузер Chromium', r'^stage|mobile_qa|^E2E|во время работы'),
    ('db', 'локальная база', r'^db:|изолированно|PostgreSQL|настоящей схеме|сценарий плана|e2e: остановка'),
    ('fake', 'имитация', r'симулятор|поддельн|офлайн|самопроверк|свойства|selftest|мок|OTP|MIME|повторы собраний|^server:|ihti eval'),
]
CATS = [
    ('Безопасность и вход', r'RLS|прав|изоляци|секрет|вход|OTP|код|пароль|лимит|register|recover|password|isolation|auth|safety|privacy|creator|роли|024|022|023'),
    ('База и данные', r'^db:|миграц|storage|резерв|план|вместим|конкурент'),
    ('Симулятор', r'симулятор|жизнь|свойства'),
    ('Карта и поиск', r'map|search|cluster|catalog|geo|route|карт'),
    ('Интерфейс и мобильные', r'^stage|mobile_qa'),
]


MODULES = [   # модуль приложения → признаки наборов (набор может относиться к нескольким модулям)
    ('Вход и коды', r'auth|OTP|кода|вход|register|recover|password|пароль|письм|MIME|счётчик кодов'),
    ('База и права', r'^db:|RLS|прав|изоляци|миграц|приватност'),
    ('Собрания и серии', r'вместим|повторы собраний|конкурент|собрани'),
    ('Общение и симулятор', r'симулятор|Жизнь|chat|social'),
    ('Карта и поиск', r'map|карт|search|cluster|geo|route|catalog'),
    ('Ихти', r'ihti|Ихти'),
    ('Резервные копии', r'storage|backup|резерв'),
    ('Интерфейс и телефоны', r'^stage|mobile_qa'),
    ('Безопасность сборки', r'бюджет|секрет|release gate|статические регрессии|синтаксис'),
]


def kind_of(name):
    for k, label, rx in KINDS:
        if re.search(rx, name, re.I):
            return k, label
    return 'other', 'прочее'


def cat_of(name):
    for label, rx in CATS:
        if re.search(rx, name, re.I):
            return label
    return 'Прочее'


def render_modules(suites, open_items):
    e = html.escape
    out = ''
    for label, rx in MODULES:
        ss = [x for x in suites if re.search(rx, x['name'], re.I)]
        if not ss:
            continue
        g = sum(1 for x in ss if x['good']); kinds = sorted({x['kind_label'] for x in ss})
        st = 'ok' if g == len(ss) else 'bad'
        out += (f'<div class="mod {st}"><b>{e(label)}</b><span class="big2">{g}/{len(ss)}</span>'
                f'<span class="muted">{sum(x["ok"] for x in ss)} проверок · {e(", ".join(kinds))}</span></div>')
    return out


def render_sim(sims):
    e = html.escape
    if not sims:
        return '<div class="card muted">Нет данных симулятора: запустите полный прогон.</div>'
    out = ''
    for title, st in sims:
        top = sorted(st['per_resident'].values(), key=lambda r: -r['actions'])[:8]
        roles = ''.join(f'<tr><td>{e(k)}</td><td class="n">{v}</td></tr>' for k, v in sorted(st['by_role'].items(), key=lambda x: -x[1]))
        tops = ''.join(f'<tr><td>{e(r["name"])}</td><td class="muted">{e(r["role"])}</td><td class="n">{r["actions"]}</td><td class="n">{r["denied"]}</td></tr>' for r in top)
        viol = ''.join(f'<li>{e(json.dumps(v, ensure_ascii=False))[:300]}</li>' for v in (st['violations'] + st['errors'])[:5]) or '<li>нарушений нет</li>'
        out += (f'<details open><summary><b>{e(title)}</b> <span class="muted">{"PASS" if st["verdict"] == "PASS" else "FAIL"} · '
                f'{st["residents"]} жителей · {st["days"]} вирт. дней · {st["actions"]} действий · {st["real_seconds"]} с</span></summary>'
                f'<div class="muted" style="margin-top:6px">Виртуальное время: {e(st["virtual_from"][:16])} → {e(st["virtual_to"][:16])} UTC · зерно {st["seed"]} · '
                f'дубли сообщений при повторе отправки: {st["dm_duplicates_on_retry"]}</div>'
                f'<div class="grid2"><table><tr><td><b>Роль</b></td><td class="n"><b>действий</b></td></tr>{roles}</table>'
                f'<table><tr><td><b>Самые активные</b></td><td></td><td class="n">действий</td><td class="n">отказов базы</td></tr>{tops}</table></div>'
                f'<div style="margin-top:6px"><b>Нарушения</b><ul>{viol}</ul></div></details>')
    return out


def render_fixes(fixes):
    e = html.escape
    rows = ''.join(f'<tr><td class="n">{e(f["date"][5:])}</td><td>{e(f["module"])}</td><td>{e(f["bug"])}<div class="muted">тест: {e(f["test"])} · исправление: {e(f["fix"])}</div></td>'
                   f'<td><span class="tag">{e(f["where"])}</span></td><td><span class="st">{e(f["status"])}</span></td></tr>' for f in reversed(fixes))
    return f'<div class="card"><table>{rows}</table></div>'


def render_compare(cmp):
    """Прежний и новый интерфейс рядом: уменьшенные снимки (base64), без внешних файлов."""
    e = html.escape
    if not cmp:
        return '<div class="card muted">Нет снимков сравнения: запустите полный прогон (test/ui_astra.py).</div>'
    titles = {'map': 'Карта', 'feed': 'Сейчас', 'chats': 'Чаты', 'profile': 'Профиль', 'meet': 'Окно собрания', 'meet-tall': 'Окно поднято пальцем',
              'map-dark': 'Карта, тёмная', 'profile-dark': 'Профиль, тёмный', 'menu': 'Меню с переключателем', 'chat': 'Чат', 'pro': 'SOBRANIE PRO (без оплаты)', 'bible-all': 'Библия: все стихи', 'bible-one': 'Библия: по одному', 'bible-book': 'Библия: книга'}
    rows = ''
    for name, pair in cmp['screens'].items():
        cells = ''.join(f'<figure><img alt="{e(m)} {e(name)}" src="{pair[m]}"><figcaption>{"прежний" if m == "classic" else "новый (Astra)"}</figcaption></figure>' if pair.get(m) else '<figure class="muted">—</figure>' for m in ('classic', 'astra'))
        rows += f'<div class="cmp"><b>{e(titles.get(name, name))}</b><div class="pair">{cells}</div></div>'
    return f'<div class="muted" style="margin-bottom:8px">{e(cmp.get("viewport", ""))}</div><div class="cmps">{rows}</div>'


def load_compare():
    d = os.path.join(QD, 'ui_compare'); fp = os.path.join(d, 'index.json')
    if not os.path.exists(fp):
        return None
    data = json.load(open(fp, encoding='utf-8'))
    try:
        from PIL import Image
        import base64, io
    except ImportError:
        return None
    out = {'viewport': data.get('viewport', ''), 'screens': {}}
    for name, pair in data['screens'].items():
        out['screens'][name] = {}
        for m, f in pair.items():
            try:
                im = Image.open(os.path.join(d, f)).convert('RGB'); im.thumbnail((180, 400))
                buf = io.BytesIO(); im.save(buf, 'JPEG', quality=70)
                out['screens'][name][m] = 'data:image/jpeg;base64,' + base64.b64encode(buf.getvalue()).decode()
            except OSError:
                pass
    return out


def load_play():
    import subprocess
    try:
        r = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'play_gate.py'), '--json'], capture_output=True, text=True, timeout=30)
        return json.loads(r.stdout)
    except Exception:
        return None


def render_play(pl):
    e = html.escape
    if not pl:
        return '<div class="card muted">Нет данных (tools/play_gate.py).</div>'
    lab = {'done': 'готово', 'partial': 'частично', 'missing': 'нет', 'console': 'в Play Console', 'blocked': 'заблокировано'}
    rows = ''.join(f'<tr><td>{e(r["area"])}</td><td>{e(r["what"])}{"<br><span class=muted>" + e(r["why"]) + "</span>" if r.get("why") else ""}</td><td>{e(lab.get(r["status"], r["status"]))}</td><td>{"блокер" if r["blocker"] and r["status"] != "done" else ""}</td></tr>' for r in pl['items'])
    return f'<div class="card"><b>Готовность {round(pl["ready"] * 100)}%</b> · открытых блокеров: {len(pl["open_blockers"])} · план: docs/GOOGLE_PLAY_PLAN.md</div><table><tr><th>Раздел</th><th>Требование</th><th>Статус</th><th></th></tr>{rows}</table>'



def load_matrix():
    fp = os.path.join(ROOT, 'docs', 'test_matrix.json')
    real = os.path.join(QD, 'real_supabase.json')
    m = json.load(open(fp, encoding='utf-8')) if os.path.exists(fp) else None
    r = json.load(open(real, encoding='utf-8')) if os.path.exists(real) else None
    return m, r


def render_confidence(m, real, good, total, checks_ok, checks):
    """Три уровня уверенности, не смешиваются: автоматические тесты / реальные проверки / непроверенное."""
    e = html.escape
    if real:
        n = sum(1 for c in real['checks'] if c['ok']); k = len(real['checks'])
        real_html = f'<b>{n}/{k}</b> на {e(real.get("target", "?"))} ({e(real.get("at", ""))})' + ('' if n == k else ' — есть упавшие: ' + e('; '.join(c['name'] for c in real['checks'] if not c['ok'])[:300]))
        real_cls = 'ok' if n == k else 'bad'
    else:
        real_html = '<b>не запускалось</b>: серверная защита на настоящем sobranie-test (tools/test_supabase_realcheck.py, запускает владелец на ноутбуке)'
        real_cls = 'warn'
    areas = (m or {}).get('areas', [])
    rows = ''.join(f'<tr><td><b>{e(a["title"])}</b></td><td>{len(a["auto"])} тестов</td><td>{e(a["real"])}</td><td>{e(a["webkit"])}</td><td>Safari и Android: вручную ({len(a["manual"])} шагов)</td></tr>' for a in areas)
    eng = (m or {}).get('engines', {})
    return f'''<h2>Три уровня уверенности</h2><div class="grid3">
<div class="card lvl ok"><h3>1. Автоматические тесты</h3><p><b>{good}/{total}</b> наборов, {checks_ok} из {checks} проверок: Chromium на сервере, изолированный PostgreSQL, поддельные сервисы, симулятор «Жизнь».</p><p class="muted">Это не настоящий Supabase, не iPhone и не Android.</p></div>
<div class="card lvl {real_cls}"><h3>2. Реальные проверки</h3><p>Настоящий Supabase: {real_html}</p><p>WebKit на ноутбуке: {e(eng.get("webkit", "нет данных"))}.</p><p>Настоящие iPhone/Safari и Android Chrome: <b>не проводились</b>.</p></div>
<div class="card lvl warn"><h3>3. Не проверено</h3><p>Функции ниже, пока соответствующие реальные проверки не выполнены. Подробный список — в разделе «Не проверено и не завершено».</p></div></div>
<div class="card"><table><tr><th>Зона</th><th>Авто</th><th>Реальные сервисы</th><th>WebKit</th><th>Устройства</th></tr>{rows}</table></div>'''


def render(last, hist, open_items, sims=(), fixes=(), cmp=None, play=None, matrix=None, real=None):
    e = html.escape
    suites = last['suites']
    good = sum(1 for s in suites if s['good']); total = len(suites)
    checks_ok = sum(s['ok'] for s in suites); checks = sum(s['total'] for s in suites)
    status = 'ok' if good == total else 'bad'
    by_kind = {}
    for s in suites:
        k, label = kind_of(s['name']); s['kind'], s['kind_label'] = k, label
        by_kind.setdefault((k, label), [0, 0]); by_kind[(k, label)][0] += s['ok']; by_kind[(k, label)][1] += s['total']
    cats = {}
    for s in suites:
        cats.setdefault(cat_of(s['name']), []).append(s)
    hist = hist[-30:]
    bars = ''.join(f'<span class="bar {"g" if h["good"] == h["total"] else "r"}" title="{e(h["finished"])}: {h["good"]}/{h["total"]}" style="height:{max(8, int(40 * h["good"] / max(1, h["total"])))}px"></span>' for h in hist)
    kinds_html = ''.join(f'<div class="kind k-{k}"><b>{ok}/{tot}</b><span>{e(label)}</span></div>' for (k, label), (ok, tot) in by_kind.items())
    fails = [s for s in suites if not s['good']]
    fail_html = ''.join(f'<li><b>{e(s["name"])}</b> {s["ok"]}/{s["total"]}<ul>' + ''.join(f'<li>{e(x)}</li>' for x in s['fails'][:6]) + '</ul></li>' for s in fails) or '<li>Нет упавших наборов.</li>'
    cat_html = ''
    for label, ss in cats.items():
        g = sum(1 for s in ss if s['good'])
        rows = ''.join(f'<tr class="{"" if s["good"] else "fail"}"><td>{"✓" if s["good"] else "✗"}</td><td>{e(s["name"])}</td>'
                       f'<td><span class="tag k-{s["kind"]}">{e(s["kind_label"])}</span></td><td class="n">{s["ok"]}/{s["total"]}</td><td class="n">{s["sec"]} с</td></tr>' for s in ss)
        cat_html += f'<details {"open" if g < len(ss) else ""}><summary><b>{e(label)}</b> <span class="muted">{g}/{len(ss)} наборов</span></summary><table>{rows}</table></details>'
    modules_html = render_modules(suites, open_items)
    open_html = ''.join(f'<tr><td>{e(i["area"])}</td><td>{e(i["what"])}</td><td><span class="st">{e(i["status"])}</span></td><td class="muted">{e(i["why"])}</td></tr>' for i in open_items)
    webkit = 'проверен' if last.get('webkit') and all(s['good'] for s in suites if 'webkit' in s['name']) else 'не проверен'
    return f'''<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Quality Center · Собрание</title><style>
:root{{--bg:#f6f5f2;--card:#fff;--ink:#1c1b19;--mut:#6d6a64;--ok:#1f7a4d;--bad:#b3261e;--line:#e6e3dc;--gold:#b8892b}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.45 -apple-system,system-ui,"Segoe UI",Roboto,sans-serif}}
main{{max-width:880px;margin:0 auto;padding:20px 16px 48px}}h1{{font-size:22px;margin:0 0 2px}}h2{{font-size:16px;margin:28px 0 10px}}
.muted{{color:var(--mut)}}.hero{{display:flex;gap:16px;align-items:center;background:var(--card);border:1px solid var(--line);border-radius:16px;padding:18px;margin-top:14px}}
.big{{font-size:40px;font-weight:700;letter-spacing:-1px}}.ok .big{{color:var(--ok)}}.bad .big{{color:var(--bad)}}
.kinds{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:8px}}.kind{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:10px 12px}}
.kind b{{display:block;font-size:18px}}.kind span{{color:var(--mut);font-size:13px}}
details{{background:var(--card);border:1px solid var(--line);border-radius:12px;margin:8px 0;padding:10px 12px}}summary{{cursor:pointer}}
table{{width:100%;border-collapse:collapse;margin-top:8px;font-size:13.5px}}td{{padding:6px 6px;border-top:1px solid var(--line);vertical-align:top}}
td.n{{text-align:right;white-space:nowrap;color:var(--mut)}}tr.fail td{{color:var(--bad)}}
.tag{{font-size:11.5px;border-radius:99px;padding:2px 8px;white-space:nowrap;background:#eee}}.k-db{{background:#e6f0ea}}.k-fake{{background:#f4ecdc}}.k-browser{{background:#e6ecf5}}.k-static{{background:#eee}}
.st{{font-size:12px;border:1px solid var(--gold);color:#7a5a17;border-radius:99px;padding:1px 8px;white-space:nowrap}}
.hist{{display:flex;gap:3px;align-items:flex-end;height:44px}}.bar{{width:10px;border-radius:3px}}.bar.g{{background:var(--ok)}}.bar.r{{background:var(--bad)}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px}}ul{{margin:6px 0 0 18px;padding:0}}
.legend{{font-size:13px;color:var(--mut);margin-top:8px}}
.mods{{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:8px}}.mod{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:10px 12px;display:flex;flex-direction:column;gap:2px}}
.mod.ok{{border-left:4px solid var(--ok)}}.mod.bad{{border-left:4px solid var(--bad)}}.big2{{font-size:20px;font-weight:700}}.mod span.muted{{font-size:12.5px}}
.cmps{{display:grid;grid-template-columns:repeat(auto-fit,minmax(380px,1fr));gap:10px}}.cmp{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:10px}}
.pair{{display:flex;gap:8px;margin-top:6px}}.pair figure{{margin:0;flex:1}}.pair img{{width:100%;border-radius:10px;border:1px solid var(--line);display:block}}.pair figcaption{{font-size:12px;color:var(--mut);text-align:center;margin-top:3px}}
.grid3{{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:10px}}.lvl{{border-left:6px solid var(--line)}}.lvl.ok{{border-left-color:#2e9d5b}}.lvl.warn{{border-left-color:#d9a21b}}.lvl.bad{{border-left-color:#d33}}.lvl h3{{margin:0 0 6px;font-size:15px}}
.grid2{{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:10px}}
</style></head><body><main>
<h1>Quality Center</h1><div class="muted">Собрание · ветка test · коммит {e(last.get("commit") or "?")}{" (с незакоммиченными правками)" if last.get("dirty") else ""} · {e(last["finished"])}</div>
<div class="hero {status}"><div class="big">{good}/{total}</div><div><b>{"Все наборы прошли" if status == "ok" else "Есть упавшие наборы"}</b><br>
<span class="muted">проверок {checks_ok} из {checks} · WebKit {webkit} · настоящий iPhone не проверяется автотестами</span></div></div>
{render_confidence(matrix, real, good, total, checks_ok, checks)}
<h2>Модули приложения</h2><div class="mods">{modules_html}</div>
<h2>Где проверено</h2><div class="kinds">{kinds_html}</div>
<div class="legend">Статика — чтение кода. Имитация — поддельные внешние сервисы. Локальная база — изолированный PostgreSQL с миграциями проекта.
Браузер Chromium — настоящее приложение в браузере с подменой сети. Реальные сервисы (sobranie-test, Netlify, iPhone) — в списке ниже.</div>
<h2>Не проверено и не завершено</h2><div class="card"><table>{open_html}</table></div>
<h2>Google Play Release Gate</h2>{render_play(play)}
<h2>Интерфейс: прежний и новый (Astra)</h2>{render_compare(cmp)}
<h2>Виртуальные жители</h2>{render_sim(sims)}
<h2>Найденные ошибки и исправления</h2>{render_fixes(fixes)}
<h2>Упавшие наборы</h2><div class="card"><ul>{fail_html}</ul></div>
<h2>По разделам</h2>{cat_html}
<h2>История прогонов</h2><div class="card"><div class="hist">{bars}</div><div class="legend">последние {len(hist)} полных прогонов</div></div>
</main></body></html>'''


def main():
    out = sys.argv[sys.argv.index('--out') + 1] if '--out' in sys.argv else os.path.join(ROOT, 'dist', 'quality', 'index.html')
    lp = os.path.join(QD, 'last.json')
    if not os.path.exists(lp):
        print('нет test/.quality/last.json — сначала python3 test/run_all.py'); return 1
    last = json.load(open(lp, encoding='utf-8'))
    hp = os.path.join(QD, 'history.jsonl')
    hist = [json.loads(l) for l in open(hp, encoding='utf-8') if l.strip()] if os.path.exists(hp) else []
    try: items = json.load(open(os.path.join(ROOT, 'docs', 'quality_open_items.json'), encoding='utf-8'))['items']
    except FileNotFoundError: items = []   # в открытой копии внутреннего списка нет
    sims = []
    for fn, title in (('sim_life.json', 'Симулятор «Жизнь»: 20 жителей'), ('sim_life_100.json', 'Симулятор «Жизнь»: 100 жителей (локальная база)')):
        fp = os.path.join(QD, fn)
        if os.path.exists(fp):
            sims.append((title, json.load(open(fp, encoding='utf-8'))))
    fx = os.path.join(ROOT, 'docs', 'quality_fixes.json')
    fixes = json.load(open(fx, encoding='utf-8'))['fixes'] if os.path.exists(fx) else []
    mx, rl = load_matrix()
    page = render(last, hist, items, sims, fixes, load_compare(), load_play(), mx, rl)
    if re.search(r'eyJ[A-Za-z0-9_-]{20,}|service_role_key|PGPASSWORD=', page):
        print('отказ: на странице похоже на секрет'); return 2
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, 'w', encoding='utf-8').write(page)
    print(f'Quality Center: {out}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
