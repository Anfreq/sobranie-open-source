#!/usr/bin/env python3
"""Регрессии безопасности (статические): каждая найденная ошибка — отдельная проверка.
Падает на уязвимом коде, проходит после исправления. Не ослаблять."""
import os, re, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
def read(p): return open(os.path.join(ROOT, p), encoding='utf8').read()

fails = []
def check(name, ok, detail=''):
    print(('✓ ' if ok else '✗ ') + name + ('' if ok else ' — ' + detail))
    if not ok: fails.append(name)

# 1. eval(name) в подсказках Ихти заменён на обращение к window[name]
hints = read('src/modules/a20_hints.js')
check('hints: нет eval() в обёртке подсказок', 'eval(' not in hints,
      'найден eval(name) — заменить на window[name]')

# 2. Фото профиля в <img src> экранируется (атрибут нельзя сломать кавычкой)
app = read('src/app.js')
check('ava: photo экранируется в src', 'src="${esc(P.photo)}"' in app or "src=\"${esc(P.photo)}\"" in app,
      'в paintAva photo вставляется без esc()')

# 3. Все внешние <script>/<link> со сторонним хостом имеют integrity (SRI)
html = read('src/index.html')
ext = re.findall(r'<(script|link)\b[^>]*?(?:src|href)="(https://[^"]+)"[^>]*>', html)
# Google Fonts CSS меняется динамически, SRI для него недоступен — разрешён явно
allowed_no_sri = ('fonts.googleapis.com',)
missing = []
for m in re.finditer(r'<(script|link)\b[^>]*>', html):
    tag = m.group(0)
    u = re.search(r'(?:src|href)="(https://[^"]+)"', tag)
    if not u: continue
    if any(h in u.group(1) for h in allowed_no_sri): continue
    if 'integrity=' not in tag: missing.append(u.group(1))
check('index.html: внешние скрипты и стили с SRI', not missing,
      'без integrity: ' + ', '.join(missing))

# 4. Функция Ихти: защита от больших тел и пустого тела
ihti = read('netlify/functions/ihti.mjs')
check('ihti: лимит размера тела до разбора JSON', re.search(r'content-length|MAX_BODY|BODY_LIMIT', ihti) is not None,
      'тело читается без ограничения размера')
check('ihti: null/не-объект в теле отвечает 400', re.search(r'typeof body !== .object.|!body \|\| typeof body', ihti) is not None,
      'body = null приводит к исключению')

# 5. Функция Ихти: POST без Origin отклоняется (браузер всегда шлёт Origin для same-origin POST)
check('ihti: POST без Origin отклоняется', re.search(r"if \(!origin \|\||if \(!origin\)", ihti) is not None,
      'запрос без Origin проходит проверку origin')

total = 6
print(f'\nИТОГО {total - len(fails)} / {total}')
if fails:
    print(f'падает: {len(fails)}')
    sys.exit(1)
print('все проверки безопасности пройдены')
