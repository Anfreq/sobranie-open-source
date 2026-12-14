"""Статическая проверка защиты кода (вариант A): секреты не в браузере, клиент зовёт только свой сервер."""
import os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def read(p):
    with open(os.path.join(ROOT, p), encoding='utf-8') as f: return f.read()
client = ''.join(read(os.path.join('src', f)) for f in sorted(os.listdir(os.path.join(ROOT, 'src'))) if f.endswith('.js'))
dist = os.path.join(ROOT, 'dist', 'sobranie.html')
built = open(dist, encoding='utf-8').read() if os.path.exists(dist) else ''
fn = read('netlify/functions/auth-otp.mjs')
checks = [
  ('секреты не названы в src', not re.search(r'service_role_key|SUPABASE_SERVICE_ROLE|OTP_PEPPER|SMTP_PASS', client)),
  ('секреты не названы в dist', not re.search(r'service_role_key|SUPABASE_SERVICE_ROLE|OTP_PEPPER|SMTP_PASS', built)),
  ('клиент не зовёт sb verify/recover/resend', not re.search(r"sb\('(verify|recover|resend)'", client + built)),
  ('клиент не ходит на /auth/v1/verify|recover|resend', not re.search(r'/auth/v1/(verify|recover|resend)', client + built)),
  ('клиент зовёт /api/auth-otp/', 'api/auth-otp/' in client),
  ('service_role берётся из process.env', 'process.env' in fn and bool(re.search(r'env\.SUPABASE_SERVICE_ROLE_KEY', fn))),
  ('в функции нет вшитого JWT-ключа', not re.search(r'eyJ[A-Za-z0-9_-]{20,}', fn)),
]
# у каждого кода ошибки, который возвращает сервер, есть свой русский текст (не общий «Ошибка сервера»)
server_codes = set(re.findall(r"error: '([a-z]+)'", fn)) - {'off', 'config', 'method', 'origin', 'route', 'size', 'json', 'server', 'busy', 'account'}
msg_block = client[client.find('function otpMsg'):client.find("default:return", client.find('function otpMsg'))]
missing = sorted(c for c in server_codes if f"case '{c}'" not in msg_block)
checks.append(('у каждого кода ошибки сервера есть свой текст в otpMsg (' + ', '.join(sorted(server_codes)) + ')', not missing))
if missing: print('   нет текста для:', ', '.join(missing))
bad = [n for n, ok in checks if not ok]
for n, ok in checks: print(('✓ ' if ok else '✗ ') + n)
print(f"ИТОГО {len(checks) - len(bad)} / {len(checks)}")
sys.exit(1 if bad else 0)
