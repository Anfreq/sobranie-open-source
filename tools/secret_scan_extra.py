#!/usr/bin/env python3
"""Независимый (не gitleaks) поиск секретов: шаблоны известных ключей + длинные случайные строки. Читает рабочее дерево и git-историю.
  python3 tools/secret_scan_extra.py [папка]   → код 0, если находок нет; печатает только файл:строка и тип, НЕ сам секрет."""
import math, os, re, subprocess, sys
ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), '..'))
PAT = {
 'aws': r'AKIA[0-9A-Z]{16}', 'github': r'gh[pousr]_[A-Za-z0-9]{30,}', 'groq': r'gsk_[A-Za-z0-9]{30,}', 'openai/stripe': r'sk-[A-Za-z0-9]{32,}|sk_(live|test)_[A-Za-z0-9]{16,}',
 'slack': r'xox[abpr]-[A-Za-z0-9-]{10,}', 'google': r'AIza[0-9A-Za-z_-]{35}', 'private-key': r'-----BEGIN [A-Z ]*PRIVATE KEY-----',
 'jwt': r'eyJ[A-Za-z0-9_-]{15,}\.eyJ[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{10,}',
 'db-url-with-password': r'postgres(?:ql)?://[^\s:@/]+:(?!\$|\{|%|PW|p@|p:|\*|x+@|пароль|password|PASSWORD|ПАРОЛЬ)[^\s@/]{6,}@[a-z0-9.-]+',
 'assigned-secret': r'(?i)(secret|passw(or)?d|token|api[_-]?key|private[_-]?key)["\']?\s*[:=]\s*["\'][A-Za-z0-9+/_=-]{24,}["\']',
 'vapid-private': r'VAPID_PRIVATE_KEY\s*[:=]\s*["\']?[A-Za-z0-9_-]{40,}',
}
SKIP_DIR = {'.git', 'node_modules', 'dist', 'vendor'}
SKIP_EXT = {'.png', '.jpg', '.jpeg', '.gif', '.mp3', '.ogg', '.wav', '.woff', '.woff2', '.zip', '.pdf', '.lock'}
def ent(s):
    p = [s.count(c) / len(s) for c in set(s)]
    return -sum(x * math.log2(x) for x in p)
def findings(rel, text):
    out = []
    for i, line in enumerate(text.split('\n'), 1):
        if len(line) > 4000: continue
        for k, rx in PAT.items():
            if re.search(rx, line): out.append((rel, i, k))
        for m in re.finditer(r'(?<![A-Za-z0-9+/_-])[A-Za-z0-9+/_-]{40,}(?![A-Za-z0-9+/_-])', line):
            t = m.group(0)
            if ent(t) > 4.7 and not re.fullmatch(r'[a-f0-9]+', t) and '/' not in t[:3] and not t.startswith(('sha', 'REDACTED')) \
               and not re.search(r'(x{8}|\.\.\.|test|fake|example|dummy|stand|PLACEHOLDER)', t, re.I) and not re.search(r'[a-z]{12,}', t) :
                out.append((rel, i, 'high-entropy'))
    return out
res = []
for d, ds, fs in os.walk(ROOT):
    ds[:] = [x for x in ds if x not in SKIP_DIR]
    for f in fs:
        if os.path.splitext(f)[1].lower() in SKIP_EXT: continue
        p = os.path.join(d, f)
        try: t = open(p, encoding='utf-8').read()
        except Exception: continue
        res += findings(os.path.relpath(p, ROOT), t)
if os.path.isdir(os.path.join(ROOT, '.git')):
    h = subprocess.run(['git', '-C', ROOT, 'log', '-p', '--all', '--no-color'], capture_output=True, text=True, errors='replace').stdout
    cur = 'git-history'
    for k, line in enumerate(h.split('\n')):
        if line.startswith('+++ b/'): cur = line[6:]; continue
        if line.startswith('+') and not line.startswith('+++'):
            for r in findings(cur, line[1:]): res.append((r[0], k, r[2]))
FIX = re.compile(r'^(test/|tools/(simulator|test_supabase_realcheck)|docs/)')   # поддельные значения тестов: показываем отдельно
real = [r for r in res if not FIX.match(r[0])]; fix = [r for r in res if FIX.match(r[0])]
for r in real: print('НАХОДКА  %s:%s  тип=%s' % r)
for r in fix[:40]: print('в тестах/доках (проверить глазами)  %s:%s  тип=%s' % r)
print('ИТОГО: вне тестов %d, в тестах/доках %d' % (len(real), len(fix)))
sys.exit(1 if real else 0)
