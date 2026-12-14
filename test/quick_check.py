"""Быстрые проверки изменённых компонентов (≈1–2 мин). Полный Quality Gate — test/run_all.py.

Не заменяет полный прогон: перед отправкой ссылки и перед завершением этапа запускать run_all.py.
Набор: изоляция окружений (статика и во время работы), вход/регистрация/подтверждение,
значок глаза, регистрация по почте (мок) и синтаксис.

Запуск:  python3 build.py && python3 test/quick_check.py
"""
import subprocess, sys, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SUITES = [
    ('изоляция: статика', [sys.executable, 'test/check_isolation.py']),
    ('изоляция: во время работы', [sys.executable, 'test/stage_isolation.py']),
    ('регистрация: код, redirect_to, подтверждение', [sys.executable, 'test/stage_register_verify.py']),
    ('регистрация одноразовым кодом: таймер, лимиты, шаблон', [sys.executable, 'test/stage_register_otp.py']),
    ('значок глаза пароля', [sys.executable, 'test/stage_password_eye.py']),
    ('регистрация по почте (мок)', [sys.executable, 'test/stage_register_anon.py']),
]
failed = []
for name, cmd in SUITES:
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=600)
    last = [l for l in (r.stdout or '').splitlines() if l.startswith('ИТОГО')]
    status = 'OK' if r.returncode == 0 else 'ПАДЕНИЕ'
    print(f"{status:8} {name}: {last[-1] if last else (r.stderr or r.stdout)[-200:]}")
    if r.returncode != 0:
        failed.append(name)
print('БЫСТРАЯ ПРОВЕРКА:', 'все зелёные' if not failed else 'есть падения: ' + ', '.join(failed))
raise SystemExit(1 if failed else 0)
