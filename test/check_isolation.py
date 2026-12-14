"""Изоляция окружений: тестовые и локальные сборки не должны знать о рабочей базе Supabase.

Изоляция обеспечивается АРХИТЕКТУРОЙ (удалённая база задаётся только на этапе сборки через previewDb,
сохранённые в устройстве адреса не читаются) и проверяется здесь по конфигурации сборки:

  A. архитектура: сохранённый адрес читается в одном месте и принимается только loopback (эмулятор на своём устройстве);
  B. сборка без CONTEXT (локально) и CONTEXT=production: previewDb = null, в dist нет ни одного адреса *.supabase.co;
  C. Deploy Preview с рабочей базой в переменных: previewDb = false, приложение не запускается (страница ошибки);
  D. Deploy Preview с тестовой базой (условный проект, не рабочий): previewDb содержит ТОЛЬКО тестовый адрес;
  E. адрес рабочей базы не встречается в исходниках src/ и в собранной dist/sobranie.html (обычным текстом,
     без разбиения строк — секрет здесь не скрывается, а отсутствует в коде).

Запуск:  python3 test/check_isolation.py
После проверок сборка восстанавливается без тестовых переменных (обычная локальная сборка).
"""
import os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROD = 'zyxwvutsrqponmlkjihg'            # адрес рабочей базы: проверка отсутствия, не используется в коде
TEST_REF = 'testrefaaaaaaaaaaaaa'         # условный тестовый проект (20 символов), не настоящий
TEST_URL = 'https://' + TEST_REF + '.supabase.co'
TEST_KEY = 'sb_publishable_' + 'x' * 30
res = {}


def ok(k, v, note=''):
    res[k] = bool(v)
    print(('✓ ' if v else '✗ ') + k + ((' — ' + str(note)) if note and not v else ''))


def read(rel):
    with open(os.path.join(ROOT, rel), encoding='utf-8') as f:
        return f.read()


def build_with(env_extra, env_remove=()):
    """Запускает build.py в отдельном процессе с заданными переменными и возвращает previewDb и dist."""
    env = {k: v for k, v in os.environ.items() if k not in ('CONTEXT', 'SOBRANIE_TEST_SUPABASE_URL', 'SOBRANIE_TEST_SUPABASE_ANON_KEY') and k not in env_remove}
    env.update(env_extra)
    code = "import runpy;g=runpy.run_path('build.py',run_name='not_main');print('PREVIEW_DB=',repr(g.get('preview_db')))"
    r = subprocess.run([sys.executable, '-c', code], cwd=ROOT, env=env, capture_output=True, text=True)
    m = re.search(r'PREVIEW_DB= (.*)', r.stdout)
    dist = os.path.join(ROOT, 'dist', 'sobranie.html')
    html = open(dist, encoding='utf-8').read() if os.path.exists(dist) else ''
    return (m.group(1).strip() if m else None), html, (r.stdout + r.stderr)[-400:]


# A. архитектура в исходниках
app = read('src/app.js')
src_files = []
for dp, dn, fn in os.walk(os.path.join(ROOT, 'src')):
    for f in fn:
        if f.endswith(('.js', '.css', '.html', '.json')):
            src_files.append(os.path.join(dp, f))
reads = [p for p in src_files if "store.get('sb'" in open(p, encoding='utf-8', errors='ignore').read()]
ok('A1 сохранённый адрес Supabase читается только в одном месте (sbLoopback)',
   len(reads) == 1 and 'sbLoopback' in app and app.count("store.get('sb'") == 1, reads)
ok('A2 sbc() = previewDb, затем loopback-адрес, затем заглушка .invalid',
   re.search(r"const sbc=\(\)=>previewDb\|\|sbLoopback\(\)\|\|SB_PLACEHOLDER;", app) is not None)
ok('A4 сохранённый адрес принимается только loopback (127.0.0.1 / localhost)',
   re.search(r"\^https:\\/\\/\(127\\\.0\\\.0\\\.1\|localhost\)", app) is not None)
ok('A3 заглушка указывает на несуществующий хост (.invalid)',
   "url:'https://sobranie-local.invalid'" in app)

# E. рабочая база не встречается в исходниках (обычным текстом — её и нет в коде)
hits = [os.path.relpath(p, ROOT) for p in src_files if PROD in open(p, encoding='utf-8', errors='ignore').read()]
ok('E1 исходники src/ не содержат адреса рабочей базы', not hits, hits)

# B. локальная/production-сборка без тестовой конфигурации
prev, html, tail = build_with({})
ok('B1 сборка без CONTEXT: previewDb = null (заглушка)', prev == 'None', tail)
ok('B2 сборка без CONTEXT: в dist нет адресов *.supabase.co',
   not re.search(r'https://[a-z0-9]{20}\.supabase\.co', html) and PROD not in html)
ok('B3 сборка без CONTEXT: заглушка .invalid используется', 'sobranie-local.invalid' in html)

prev, html, tail = build_with({'CONTEXT': 'production', 'SOBRANIE_TEST_SUPABASE_URL': TEST_URL,
                               'SOBRANIE_TEST_SUPABASE_ANON_KEY': TEST_KEY})
ok('B4 CONTEXT=production игнорирует тестовые переменные: previewDb = null', prev == 'None', tail)
ok('B5 CONTEXT=production: в dist нет адресов *.supabase.co',
   not re.search(r'https://[a-z0-9]{20}\.supabase\.co', html))

# C. Deploy Preview с рабочей базой — сборка отклоняет её
prev, html, tail = build_with({'CONTEXT': 'deploy-preview',
                               'SOBRANIE_TEST_SUPABASE_URL': 'https://' + PROD + '.supabase.co',
                               'SOBRANIE_TEST_SUPABASE_ANON_KEY': TEST_KEY})
ok('C1 Deploy Preview с адресом рабочей базы: previewDb = False', prev == 'False', tail)
ok('C2 такая сборка не содержит адреса рабочей базы', PROD not in html)

# D. Deploy Preview с тестовой (условной) базой — подключается только она
prev, html, tail = build_with({'CONTEXT': 'deploy-preview', 'SOBRANIE_TEST_SUPABASE_URL': TEST_URL,
                               'SOBRANIE_TEST_SUPABASE_ANON_KEY': TEST_KEY})
ok('D1 Deploy Preview с тестовой базой: previewDb содержит тестовый проект', TEST_REF in (prev or ''), tail)
ok('D2 такая сборка не содержит адреса рабочей базы', PROD not in html)

# восстановить обычную локальную сборку после проверок
build_with({})
ok('F1 после проверок сборка восстановлена (без тестовой конфигурации)',
   PROD not in read('dist/sobranie.html') and 'sobranie-local.invalid' in read('dist/sobranie.html'))

print(f"ИТОГО {sum(res.values())} / {len(res)}")
raise SystemExit(0 if all(res.values()) else 1)
