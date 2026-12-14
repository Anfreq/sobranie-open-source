"""Регрессия приватности профиля: клиент не читает закрытые поля чужих профилей.

Ошибка (до шага 1 приватности): клиент читал таблицу profiles напрямую (`profiles_public?select=*`, `city`, `about`, `dm_from`...)
и получал закрытые поля всех пользователей. Теперь:
  • чужие профили читаются только через profiles_public с открытыми столбцами;
  • свой полный профиль читается только через rpc/my_profile;
  • прямых чтений profiles (GET) в приложении нет; запись (upsert) остаётся.
Проверка статическая (по исходникам сборки), запускается без браузера.
Запуск: python3 test/profile_read_privacy.py   (ROOT можно переопределить переменной SOB_ROOT)"""
import glob
import os
import re
import sys

ROOT = os.environ.get('SOB_ROOT') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OPEN = {'uid', 'name', 'nick', 'photo', 'kind', 'verified'}
CLOSED = {'city', 'church', 'about', 'verse', 'vref', 'langs', 'soc', 'mins', 'banner', 'roles', 'private', 'show_lists', 'dm_from'}
res = []

def ok(name, cond, note=''):
    res.append(bool(cond))
    print(('✓ ' if cond else '✗ ') + name + ('' if cond else f'  — {note}'[:300]))

files = sorted(glob.glob(os.path.join(ROOT, 'src', '**', '*.js'), recursive=True))
src = {f: open(f, encoding='utf-8').read() for f in files}
text = '\n'.join(src.values())

# 1) прямых GET-чтений таблицы profiles нет (запись upsert с on_conflict допустима)
direct = [(os.path.relpath(f, ROOT), m.group(0)[:80]) for f, s in src.items() for m in re.finditer(r"cloud\((?:`|')profiles\?(?!on_conflict)[^`']*", s)]
ok('нет прямых чтений таблицы profiles из приложения', not direct, direct[:5])

# 2) каждое чтение profiles_public берёт только открытые столбцы
bad = []
for f, s in src.items():
    for m in re.finditer(r"profiles_public\?select=([^&'`\"]+)", s):
        cols = set(c.strip() for c in m.group(1).split(','))
        if cols - OPEN:
            bad.append((os.path.relpath(f, ROOT), sorted(cols - OPEN)))
ok('profiles_public: только открытые столбцы во всех запросах', not bad, bad)

# 3) закрытые поля не появляются в публичных запросах даже в виде строк select/or/filter
leak = []
for f, s in src.items():
    for m in re.finditer(r"profiles_public\?[^'`\"]*", s):
        for c in CLOSED:
            if re.search(r'\b' + c + r'\b', m.group(0)):
                leak.append((os.path.relpath(f, ROOT), c))
ok('закрытые поля не упоминаются в запросах к profiles_public', not leak, leak[:5])

# 4) полный свой профиль — только через my_profile
own = [os.path.relpath(f, ROOT) for f, s in src.items() if re.search(r"rpc/my_profile", s)]
ok('свой полный профиль читается через rpc/my_profile', 'src/app.js' in own and 'src/modules/40_social.js' in own, own)

# 7) запись профиля не возвращает строку (return=minimal): после ограничения прямого чтения RETURNING * потребовал бы
#    право SELECT на закрытые столбцы. Каждый upsert в profiles должен иметь return=minimal.
upserts=[(os.path.relpath(f, ROOT), m.group(0)) for f, s_ in src.items() for m in re.finditer(r"cloud\('profiles\?on_conflict=uid'[^;]*", s_)]
no_min=[u for u in upserts if 'return=minimal' not in u[1]]
ok('каждая запись в profiles с return=minimal (без возврата закрытых столбцов)', upserts and not no_min, no_min[:3] or 'записей не найдено')

# 6) миграция 015 существует и задаёт security_invoker
mig = os.path.join(ROOT, 'migrations', '015_profiles_public.sql')
mtxt = open(mig, encoding='utf-8').read() if os.path.exists(mig) else ''
ok('миграция 015: profiles_public с security_invoker=true', 'security_invoker = true' in mtxt)

print(f'\nИТОГО {sum(res)} / {len(res)}')
sys.exit(0 if all(res) else 1)
