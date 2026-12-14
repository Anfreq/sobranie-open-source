"""Все тестовые скрипты и сборка компилируются — в том числе те, что быстрый прогон (--quick) пропускает.
Регрессия 02.12.2026: stage4.py с ошибкой отступа не запускался, а быстрый прогон этого не показывал."""
import glob, os, py_compile, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
files = sorted(glob.glob(os.path.join(R, 'test', '*.py'))) + [os.path.join(R, 'build.py')]
ok = 0
for f in files:
    try: py_compile.compile(f, doraise=True); ok += 1
    except py_compile.PyCompileError as e: print('✗', os.path.relpath(f, R), '—', str(e).strip().splitlines()[-1])
# запускатель должен собирать список наборов без ошибок (02.12.2026: ошибка в run_all.py компилировалась, но падала при запуске)
import subprocess
r = subprocess.run([sys.executable, os.path.join(R, 'test', 'run_all.py'), '--dry'], capture_output=True, text=True, cwd=R)
files.append('run_all.py --dry')
if r.returncode == 0 and 'ИТОГО наборов в списке' in r.stdout: ok += 1
else: print('✗ run_all.py --dry —', (r.stderr or r.stdout).strip().splitlines()[-1:])
print(f'ИТОГО {ok} / {len(files)}'); sys.exit(0 if ok == len(files) else 1)
