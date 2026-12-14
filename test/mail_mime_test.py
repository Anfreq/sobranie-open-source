"""Письмо с кодом как настоящий MIME: разбор стандартным парсером почты Python (без сети и без Mailpit).
Проверяет то, что увидел бы почтовый клиент: тема по-русски, HTML в UTF-8, код внутри, нет пароля и ссылок
подтверждения, строки по RFC 5322 (CRLF, не длиннее 998 символов), заголовки From/To/Date."""
import email, email.policy, json, os, re, subprocess, sys
from email.utils import parsedate_to_datetime
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
res = []
def t(n, c, note=''): res.append(bool(c)); print(('✓ ' if c else '✗ ') + n + (f'  — {note}' if note and not c else ''))
js = """
import { buildMessage } from './netlify/lib/smtp.mjs';
import { renderMail } from './netlify/functions/auth-otp.mjs';
const out = {};
for (const p of ['signup', 'recovery']) { const m = renderMail(p, '04718263'); out[p] = { subject: m.subject, raw: buildMessage({ from: 'Собрание <noreply@example.test>', to: 'anna@example.test', subject: m.subject, html: m.html }) }; }
console.log(JSON.stringify(out));
"""
r = subprocess.run(['node', '--input-type=module', '-e', js], cwd=ROOT, capture_output=True, text=True)
if r.returncode: print('✗ сборка письма упала:', r.stderr[:300]); print('ИТОГО 0 / 1'); sys.exit(1)
data = json.loads(r.stdout)
for purpose, m in data.items():
    raw = m['raw']
    msg = email.message_from_bytes(raw.encode('utf-8'), policy=email.policy.default)
    t(f'{purpose}: тема раскодирована по-русски', str(msg['Subject']) == m['subject'], msg['Subject'])
    head = raw.split('\r\n\r\n', 1)[0]
    t(f'{purpose}: заголовки только ASCII (русское имя отправителя закодировано по RFC 2047)', head.isascii(), [l for l in head.split('\r\n') if not l.isascii()][:2])
    t(f'{purpose}: имя отправителя раскодируется как «Собрание»', msg['From'].addresses[0].display_name == 'Собрание' and msg['From'].addresses[0].addr_spec == 'noreply@example.test', str(msg['From']))
    t(f'{purpose}: From, To и корректная Date', msg['To'] == 'anna@example.test' and msg['From'] and parsedate_to_datetime(msg['Date']) is not None)
    t(f'{purpose}: HTML в UTF-8, base64', msg.get_content_type() == 'text/html' and msg.get_content_charset() == 'utf-8' and msg['Content-Transfer-Encoding'] == 'base64')
    body = msg.get_content()
    t(f'{purpose}: код 04718263 в теле письма', '04718263' in body)
    t(f'{purpose}: нет пароля, ссылок подтверждения и плейсхолдера', '{{' not in body and not re.search(r'token_hash|confirmation_url|verify\?|password', body, re.I))
    lines = raw.split('\r\n')
    t(f'{purpose}: строки через CRLF, каждая ≤ 998 символов (RFC 5322)', '\n' not in raw.replace('\r\n', '') and all(len(l) <= 998 for l in lines))
    t(f'{purpose}: нет точки в начале строки тела (SMTP-прозрачность)', not any(l.startswith('.') for l in raw.split('\r\n\r\n', 1)[1].split('\r\n')))
t('восстановление: заголовок письма «Смена пароля»', 'Смена пароля' in email.message_from_bytes(data['recovery']['raw'].encode(), policy=email.policy.default).get_content())
print(f'ИТОГО {sum(res)} / {len(res)}'); sys.exit(0 if all(res) else 1)
