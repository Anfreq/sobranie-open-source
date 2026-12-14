"""Регрессия приватности имени ведущего собрания (миграция 020).

Ошибка: клиент читает собрания через `meets?select=*` и пишет host/nick в обычные ответы.
После миграции 020 прямое чтение meets.host и meets.nick закрыто для гостя и пользователей,
поэтому такой запрос упадёт целиком (403), а POST/PATCH/DELETE с return=representation вернут 403.

Теперь клиент обязан:
  • читать собрания только явным списком колонок MEET_COLS (без host и nick);
  • получать имя ведущего через rpc/meet_hosts, а не из таблицы;
  • создавать собрания с select=id (или return=minimal), а не с полным представлением;
  • менять и удалять собрания с Prefer: return=minimal;
  • копируя серию, брать host/nick из rpc, а не из строки таблицы.

Статическая проверка по исходникам, без браузера и без базы.
Запуск: python3 test/meet_host_client.py  (SOB_ROOT — другой корень проекта, по умолчанию текущий)
"""
import glob
import os
import re

ROOT = os.environ.get('SOB_ROOT') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HIDDEN = {'host', 'nick'}
res = []


def ok(name, cond, note=''):
    res.append(bool(cond))
    print(('✓ ' if cond else '✗ ') + name + ('' if cond else f'  — {note}'[:300]))


files = sorted(glob.glob(os.path.join(ROOT, 'src', '**', '*.js'), recursive=True))
src = {f: open(f, encoding='utf-8').read() for f in files}
allsrc = '\n'.join(src.values())

# 1. Нет прямого чтения собраний со всеми колонками
star = [os.path.relpath(f, ROOT) for f, s in src.items() if re.search(r"meets\?select=\*", s)]
ok('нет meets?select=* (чтение только явным списком колонок)', not star, f'в файлах: {star}')

# 2. Явный список колонок существует и не содержит host/nick
m = re.search(r"const\s+MEET_COLS\s*=\s*['\"`]([^'\"`]+)['\"`]", allsrc)
cols = {c.strip() for c in m.group(1).split(',')} if m else set()
ok('есть константа MEET_COLS со списком колонок', bool(m), 'константа MEET_COLS не найдена')
ok('MEET_COLS не содержит host и nick', m and not (cols & HIDDEN), f'найдено: {sorted(cols & HIDDEN)}')
ok('MEET_COLS покрывает основные колонки клиента', m and {'id', 'starts_at', 'ends_at', 'vis', 'cell_id', 'series_id', 'place_kind'} <= cols)

# 3. Имя ведущего берётся через rpc/meet_hosts
ok('имя ведущего читается через rpc/meet_hosts', 'rpc/meet_hosts' in allsrc, 'вызова rpc/meet_hosts нет')
ok('rpc/meet_hosts вызывается при загрузке собраний (app.js)', 'rpc/meet_hosts' in src.get(os.path.join(ROOT, 'src', 'app.js'), ''))

# 4. Создание собраний не возвращает полное представление
creates = []
for f, s in src.items():
    for mm in re.finditer(r"cloud\(\s*(['`])meets(\?[^'`]*)?\1\s*,\s*\{\s*method:\s*'POST'", s):
        q = mm.group(2) or ''
        window = s[mm.end(): mm.end() + 200].split('\n')[0]
        if 'select=id' not in q and 'return=minimal' not in window:
            creates.append(os.path.relpath(f, ROOT))
ok('POST meets не возвращает полное представление (select=id или return=minimal)', not creates, f'в файлах: {creates}')

# 5. Изменение и удаление собраний — с return=minimal
def call_args(s, start):
    """Текст аргументов вызова cloud(...), начиная с позиции после 'cloud('. Учитывает скобки и строки."""
    depth, i, q = 1, start, None
    while i < len(s) and depth:
        c = s[i]
        if q:
            if c == '\\':
                i += 2
                continue
            if c == q:
                q = None
        elif c in '\'"`':
            q = c
        elif c == '(':
            depth += 1
        elif c == ')':
            depth -= 1
        i += 1
    return s[start:i - 1]


bad, seen_patch = [], 0
for f, s in src.items():
    for mm in re.finditer(r"cloud\(\s*['`]meets(?=[?'`])", s):
        args = call_args(s, mm.start() + len('cloud('))
        if re.search(r"method:\s*['\"](PATCH|DELETE)['\"]", args):
            seen_patch += 1
            if 'return=minimal' not in args:
                bad.append(os.path.relpath(f, ROOT) + ':' + str(s[:mm.start()].count('\n') + 1))
ok('PATCH и DELETE meets с Prefer: return=minimal', not bad and seen_patch > 0,
   f'без минимального ответа: {bad}' if bad else 'не найдено ни одного PATCH/DELETE — проверка не сработала')

# 6. Копия серии не переносит host из строки таблицы
ok('серия берёт host/nick через rpc, а не из строки', 'base.host' in allsrc and 'meet_hosts' in allsrc,
   'копирование серии должно подставлять host/nick из rpc/meet_hosts')

# 7. Согласие приходит с каждой синхронизацией: имя запрашивается только у собраний с host_public, кэш сбрасывается при отзыве
ok('MEET_COLS содержит host_public (отзыв согласия виден при обычной синхронизации)', "host_public" in re.search(r"const MEET_COLS='([^']*)'", allsrc).group(1))
ok('имена ведущих запрашиваются только для собраний с host_public', 'filter(r=>r.host_public)' in allsrc and 'meetHosts(cIds)' in allsrc,
   'syncMeets должен передавать в meetHosts только собрания с включённым согласием')

# 8. Переключатель в форме создания выключен по умолчанию
_fm=re.search(r'<input type="checkbox" id="fhost"[^>]*>', allsrc)
ok('форма создания: «Показывать моё имя» выключен по умолчанию', bool(_fm) and 'checked' not in _fm.group(0),
   'переключатель id=fhost не найден или отмечен по умолчанию')

print(f'\nИТОГО: {sum(res)}/{len(res)}')
raise SystemExit(0 if all(res) else 1)
