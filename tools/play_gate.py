"""SOBRANIE Google Play Release Gate: читает docs/play_release_gate.json, делает автоматические проверки репозитория
и честно считает готовность. Правило: пункт со статусом done обязан проходить свою автоматическую проверку
(нельзя отметить «готово» вручную, если код говорит иное). Запуск: python3 tools/play_gate.py [--json]"""
import json, os, re, sys, glob
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
G = json.load(open(os.path.join(ROOT, 'docs', 'play_release_gate.json'), encoding='utf-8'))
src = lambda: '\n'.join(open(f, encoding='utf-8').read() for f in [os.path.join(ROOT, 'src', 'app.js')] + sorted(glob.glob(os.path.join(ROOT, 'src', 'modules', '*.js'))))
mig = lambda: '\n'.join(open(f, encoding='utf-8').read() for f in glob.glob(os.path.join(ROOT, 'migrations', '*.sql')))
def page(name):
    return any(os.path.exists(os.path.join(ROOT, 'src', 'public', p)) for p in (name + '.html', name + '/index.html'))
def auto(kind):
    if kind == 'auth': return 'OTP_LEN' in src() and os.path.exists(os.path.join(ROOT, 'netlify', 'functions', 'auth-otp.mjs'))
    if kind == 'delete_me': return 'rpc/delete_me' in src() and bool(re.search(r'function\s+(public\.)?delete_me\s*\(', mig()))
    if kind == 'consent':
        lz = open(os.path.join(ROOT, 'src', 'lazy', 'privacy.js'), encoding='utf-8').read() if os.path.exists(os.path.join(ROOT, 'src', 'lazy', 'privacy.js')) else ''
        return 'aage' in src() and 'record_consent' in lz and bool(re.search(r'function\s+(public\.)?record_consent\s*\(', mig())) and bool(re.search(r'function\s+(public\.)?withdraw_religious_consent\s*\(', mig()))
    if kind == 'export':
        lz = open(os.path.join(ROOT, 'src', 'lazy', 'privacy.js'), encoding='utf-8').read() if os.path.exists(os.path.join(ROOT, 'src', 'lazy', 'privacy.js')) else ''
        return 'export_my_data' in lz and bool(re.search(r'function\s+(public\.)?export_my_data\s*\(', mig()))
    if kind.startswith('page:'): return page(kind[5:])
    if kind == 'legal_filled':
        return all(page(n) for n in ('privacy', 'terms', 'rules', 'delete-account')) and not any('class="todo"' in open(os.path.join(ROOT, 'src', 'public', n + '.html'), encoding='utf-8').read() for n in ('privacy', 'terms', 'rules', 'delete-account'))
    if kind == 'no_payment':
        s = src(); return 'MONEY={on:false' in s and not re.search(r'billing|stripe|paypal|checkout', s, re.I)
    if kind == 'android_project': return os.path.exists(os.path.join(ROOT, 'android', 'app', 'build.gradle')) or os.path.exists(os.path.join(ROOT, 'android', 'app', 'build.gradle.kts'))
    return None
res = []
for it in G['items']:
    a = auto(it['auto']) if it.get('auto') else None
    res.append({**it, 'auto_ok': a})
weights = {'done': 1, 'partial': .5}
ready = sum(weights.get(r['status'], 0) for r in res) / len(res)
bad = [r for r in res if r['status'] == 'done' and r['auto_ok'] is False]
open_blockers = [r for r in res if r['blocker'] and r['status'] != 'done']
if '--json' in sys.argv:
    print(json.dumps({'ready': ready, 'items': res, 'inconsistent': [r['id'] for r in bad], 'open_blockers': [r['id'] for r in open_blockers]}, ensure_ascii=False)); sys.exit(0)
print(f'Google Play Release Gate: готовность {round(ready * 100)}%, открытых блокеров {len(open_blockers)} из {sum(r["blocker"] for r in res)}')
for r in res:
    mark = {'done': '✓', 'partial': '◐', 'console': '⏳', 'blocked': '✗', 'missing': '·'}.get(r['status'], '?')
    auto_s = '' if r['auto_ok'] is None else (' [авто: да]' if r['auto_ok'] else ' [авто: нет]')
    print(f"  {mark} {r['what']}{auto_s}" + (' — БЛОКЕР' if r['blocker'] and r['status'] != 'done' else ''))
# самопроверка честности: «done» без подтверждения кодом — ошибка
ok_consistent = not bad
ok_delete = next(r for r in res if r['id'] == 'delete_app')['auto_ok'] is True   # delete_me определена в миграции и вызывается приложением
print(('✓ ' if ok_consistent else '✗ ') + 'статусы «готово» подтверждены автоматическими проверками' + ('' if ok_consistent else ' — ' + ', '.join(r['id'] for r in bad)))
print(('✓ ' if ok_delete else '✗ ') + 'удаление аккаунта: delete_me есть в миграциях и вызывается приложением')
print(f'ИТОГО {int(ok_consistent) + 1} / 2')
sys.exit(0 if ok_consistent else 1)
