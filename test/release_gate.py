"""Release Gate — быстрые обязательные проверки, которые Netlify выполняет ПЕРЕД публикацией основной версии (main).
GitHub запрещает защиту веток приватного репозитория на бесплатном тарифе, поэтому блокировка стоит в самой сборке
Netlify: если хоть одна проверка не прошла, сборка падает и основная версия не обновляется.
Полные тесты (Playwright, WebKit, semgrep, gitleaks) — в GitHub Actions; перед переносом в main они должны быть зелёными.
Запуск: python3 test/release_gate.py   (после python3 build.py)"""
import os, re, sys, subprocess, shutil, json
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W = os.path.join(R, 'dist', 'web')
fails = []; total = [0]
def check(name, ok, detail=''):
    total[0] += 1
    print(('✓ ' if ok else '✗ ') + name + (f' — {detail}' if detail and not ok else ''))
    if not ok: fails.append(name)

check('сборка существует', os.path.exists(os.path.join(W, 'app.js')) and os.path.exists(os.path.join(W, 'index.html')))
# 1. секреты не попали в файлы, которые увидит браузер
SECRET = [(r'gsk_[A-Za-z0-9]{20,}', 'ключ Groq'), (r'"role"\s*:\s*"service_role"', 'ключ service_role Supabase'),
          (r'sk_[a-f0-9]{40,}', 'ключ ElevenLabs'), (r'-----BEGIN [A-Z ]*PRIVATE KEY-----', 'закрытый ключ')]
leaks = []
for root, _, files in os.walk(W):
    for f in files:
        p = os.path.join(root, f)
        try: t = open(p, encoding='utf-8', errors='ignore').read()
        except Exception: continue
        for rx, what in SECRET:
            if re.search(rx, t): leaks.append(f'{what} в {os.path.relpath(p, W)}')
# в клиенте допустим только публичный anon-ключ Supabase
for m in re.finditer(r'eyJ[A-Za-z0-9_-]{10,}\.([A-Za-z0-9_-]{10,})\.', open(os.path.join(W, 'app.js'), encoding='utf-8').read()):
    import base64
    try:
        pl = json.loads(base64.urlsafe_b64decode(m.group(1) + '=' * (-len(m.group(1)) % 4)))
        if pl.get('role') not in (None, 'anon'): leaks.append('JWT с ролью ' + str(pl.get('role')))
    except Exception: pass
check('в клиентских файлах нет секретов', not leaks, '; '.join(leaks))
# 2. серверная функция Ихти выключена в production
fn = open(os.path.join(R, 'netlify', 'functions', 'ihti.mjs'), encoding='utf-8').read()
check('функция Ихти: защита production на месте', "ctx === 'production'" in fn and 'allowedHost' in fn)
check('функция Ихти: ключ только из окружения', "env('GROQ_API_KEY')" in fn and not re.search(r'gsk_[A-Za-z0-9]{20,}', fn))
# 3. серверная функция: автотесты без сети
if shutil.which('node'):
    env = {k: v for k, v in os.environ.items() if k != 'FORCE_COLOR'}; env['NO_COLOR'] = '1'  # Netlify задаёт FORCE_COLOR
    p = subprocess.run(['node', 'test/fn_ihti.test.mjs'], cwd=R, capture_output=True, encoding='utf-8', errors='replace', env=env)
    m = re.findall(r'ИТОГО\s+(\d+)\s*/\s*(\d+)', re.sub(r'\x1b\[[0-9;]*m', '', p.stdout))
    nv = subprocess.run(['node', '--version'], capture_output=True, encoding='utf-8', errors='replace').stdout.strip()
    check('функция Ихти: автотесты', p.returncode == 0 and m and m[-1][0] == m[-1][1],
          'код выхода %s; node %s; stderr: %r; stdout: %s' % (p.returncode, nv, p.stderr[-600:], p.stdout[-200:]))
else:
    check('node доступен для проверки функции', False, 'node не найден')
# 4. сервис-воркер и версия согласованы (иначе окно обновления зациклится)
sw = open(os.path.join(W, 'sw.js'), encoding='utf-8').read(); ver = json.load(open(os.path.join(W, 'version.json'), encoding='utf-8'))['version']
idx = open(os.path.join(W, 'index.html'), encoding='utf-8').read()
check('версия: sw.js, version.json и index.html совпадают', f"'{ver}'" in sw and f'app.js?v={ver}' in idx)
print(f"\nRelease Gate: {'пройден' if not fails else 'НЕ пройден: ' + ', '.join(fails)}")
print(f"ИТОГО {total[0]-len(fails)} / {total[0]}")
sys.exit(1 if fails else 0)
