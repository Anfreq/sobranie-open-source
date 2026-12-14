"""Самопроверка Release Gate: публикация основной версии должна блокироваться при КАЖДОМ виде провала,
а не только при найденном ключе. Каждый сценарий портит копию проекта во временной папке и запускает ту же
команду, что Netlify выполняет для main: `python3 build.py && python3 test/release_gate.py`.
Ожидание: исходный проект — проходит (код 0), каждый испорченный — блокируется (код ≠ 0)."""
import os, shutil, subprocess, sys, tempfile, re
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CMD = 'python3 build.py && python3 test/release_gate.py'
# команда в netlify.toml должна совпадать с той, что проверяем здесь
toml = open(os.path.join(R, 'netlify.toml'), encoding='utf-8').read()
res = {}
def ok(k, v, note=''):
    res[k] = bool(v); print(('✓ ' if v else '✗ ') + k + (('  — ' + note) if note and not v else ''))
ok('netlify.toml: основная версия собирается через Release Gate', re.search(r'\[context\.production\][^\[]*command\s*=\s*"' + re.escape(CMD) + '"', toml) is not None)
ok('netlify.toml: тестовые версии тоже проходят Release Gate', re.search(r'\[context\.deploy-preview\][^\[]*command\s*=\s*"' + re.escape(CMD) + '"', toml) is not None)

# регрессия 02.12: f-строка с вложенными кавычками работала на Python 3.13 локально, но не на Python Netlify
PYV = re.search(r'PYTHON_VERSION\s*=\s*"([\d.]+)"', toml).group(1)
py_net = shutil.which('python' + PYV)
if py_net:
    bad = [f for f in ['build.py', 'test/release_gate.py'] if subprocess.run([py_net, '-m', 'py_compile', os.path.join(R, f)], capture_output=True).returncode]
    ok('сборка и Release Gate компилируются на Python ' + PYV + ' (как на Netlify)', not bad, ', '.join(bad))
else:
    ok('Python ' + PYV + ' (версия Netlify) есть для проверки', False, 'python' + PYV + ' не найден — проверка невозможна')
def copy():
    d = tempfile.mkdtemp(prefix='rg_')
    for n in ['src', 'netlify', 'test', 'build.py', 'netlify.toml']:
        s = os.path.join(R, n)
        (shutil.copytree(s, os.path.join(d, n), ignore=shutil.ignore_patterns('qa_out', '__pycache__', '*.png')) if os.path.isdir(s) else shutil.copy(s, d))
    return d
def run(d, env=None):
    p = subprocess.run(CMD, shell=True, cwd=d, capture_output=True, encoding='utf-8', errors='replace', timeout=300, env=env)
    return p.returncode, (p.stdout + p.stderr)[-400:]
def edit(d, rel, old, new):
    p = os.path.join(d, rel); s = open(p, encoding='utf-8').read(); assert old in s, (rel, old[:40]); open(p, 'w', encoding='utf-8').write(s.replace(old, new, 1))

CASES = [
    ('исходный проект проходит', None, 0),
    # регрессия 02.12: на Netlify Python читал вывод теста в не-UTF-8 кодировке → «ИТОГО 17/17» не распознавалось и чистая сборка блокировалась
    ('исходный проект проходит и без UTF-8 в окружении (как на Netlify)', 'C-LOCALE', 0),
    # регрессия 02.12 (настоящая причина сбоя на Netlify): FORCE_COLOR → Node красит числа ANSI-кодами, «ИТОГО 17 / 17» не распознаётся
    ('исходный проект проходит с FORCE_COLOR=1 (как на Netlify)', 'FORCE-COLOR', 0),
    ('ключ Groq попал в код приложения', lambda d: open(os.path.join(d, 'src/modules/zz_leak.js'), 'w').write("const k='gsk_" + 'A1b2C3d4' * 6 + "';"), 1),
    ('JWT service_role попал в код приложения', lambda d: open(os.path.join(d, 'src/modules/zz_leak.js'), 'w').write("const k='eyJhbGciOiJIUzI1NiJ9." + __import__('base64').urlsafe_b64encode(b'{"role":"service_role","ref":"x"}').decode().rstrip('=') + ".c2lnbmF0dXJlc2ln';"), 1),
    ('снята защита ИИ в основной версии', lambda d: edit(d, 'netlify/functions/ihti.mjs', "if (ctx === 'production' || !allowedHost(host))", "if (!allowedHost(host))"), 1),
    ('серверная функция отдаёт ключ клиенту (тест функции падает)', lambda d: edit(d, 'netlify/functions/ihti.mjs', "return J({ ...out, model });", "return J({ ...out, model, k: key });"), 1),
    ('синтаксическая ошибка в модуле', lambda d: open(os.path.join(d, 'src/modules/zz_broken.js'), 'w').write("function x(){ return ( ;"), 1),
    ('версия в sw.js не совпадает с version.json', lambda d: edit(d, 'build.py', "sw=open(W+'/sw.js',encoding='utf-8').read().replace('__BUILD__',BUILD)", "sw=open(W+'/sw.js',encoding='utf-8').read().replace('__BUILD__','old-version')"), 1),
]
for name, spoil, expect in CASES:
    d = copy()
    try:
        env = None
        if spoil == 'C-LOCALE': env = {'PATH': os.environ['PATH'], 'HOME': os.environ.get('HOME', '/tmp'), 'LANG': 'C', 'LC_ALL': 'C', 'PYTHONUTF8': '0', 'PYTHONCOERCECLOCALE': '0', 'PYTHONIOENCODING': 'utf-8'}
        elif spoil == 'FORCE-COLOR': env = dict(os.environ, FORCE_COLOR='1')
        elif spoil: spoil(d)
        code, tail = run(d, env)
        ok(name + (' (код 0)' if expect == 0 else ' → публикация заблокирована'), (code == 0) if expect == 0 else (code != 0), tail)
    finally:
        shutil.rmtree(d, ignore_errors=True)
print('ИТОГО', sum(res.values()), '/', len(res))
