"""Регрессия приватности групп (ячеек): клиент не просит закрытые данные групп напрямую.

Ошибка: список групп (`cells?select=...`) читал about, leader, schedule, lat, lng и rules у всех групп.
После миграции 018 эти столбцы закрыты для гостей и посторонних, поэтому такой запрос упадёт целиком.
Теперь клиент обязан:
  • читать список групп только публичными столбцами (id, name, cover, church_id, lang, ckind, access, area, members, created_at);
  • брать координаты открытых групп через rpc/cells_map (только access='open');
  • брать карточку, правила и лидера через rpc/cell_detail;
  • писать в cells с Prefer: return=minimal (иначе PostgREST требует SELECT по всем столбцам);
  • не запрашивать rules и loc_exact напрямую из таблицы cells.
Проверка статическая (по исходникам), запускается без браузера.
Запуск: python3 test/cells_privacy_client.py"""
import glob
import os
import re
import sys

ROOT = os.environ.get('SOB_ROOT') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUBLIC_LIST = {'id', 'name', 'cover', 'church_id', 'lang', 'ckind', 'access', 'area', 'members', 'created_at'}
CLOSED_COLS = {'about', 'rules', 'schedule', 'leader', 'lat', 'lng', 'loc_exact'}
res = []


def ok(name, cond, note=''):
    res.append(bool(cond))
    print(('✓ ' if cond else '✗ ') + name + ('' if cond else f'  — {note}'[:300]))


files = sorted(glob.glob(os.path.join(ROOT, 'src', '**', '*.js'), recursive=True))
src = {f: open(f, encoding='utf-8').read() for f in files}

# все обращения к таблице cells (GET, PATCH, POST, DELETE) вместе с ближайшим телом вызова
CALL = re.compile(r"cloud\(\s*(['`])cells(\?[^'`]*)?\1", re.S)
reads, writes = [], []
for f, s in src.items():
    rel = os.path.relpath(f, ROOT)
    for m in CALL.finditer(s):
        query = m.group(2) or ''
        # тело вызова: до конца строки, не дальше 300 символов (опции method/prefer идут после пути)
        window = s[m.end(): m.end() + 300].split('\n')[0]
        if re.search(r"method\s*:\s*'(PATCH|POST|DELETE)'", window):
            writes.append((rel, (query + window)[:160]))
        else:
            reads.append((rel, query[:160]))

# 1) список групп не запрашивает закрытые столбцы
bad = []
for rel, q in reads:
    cols = re.search(r'select=([^&]+)', q)
    if cols:
        requested = set(c.strip() for c in cols.group(1).split(','))
        if requested & CLOSED_COLS:
            bad.append((rel, sorted(requested & CLOSED_COLS)))
ok('чтение cells: закрытые столбцы (about, rules, schedule, leader, lat, lng) не запрашиваются', not bad, bad[:6])

# 2) чтение cells без select (все столбцы) запрещено
star = [(rel, q) for rel, q in reads if not re.search(r'select=', q)]
ok('чтение cells всегда с явным списком столбцов (без «все столбцы»)', not star, star[:5])

# 3) список не выходит за публичные столбцы
wide = []
for rel, q in reads:
    cols = re.search(r'select=([^&]+)', q)
    if cols:
        requested = set(c.strip() for c in cols.group(1).split(','))
        extra = requested - PUBLIC_LIST
        if extra and not (requested & CLOSED_COLS):
            wide.append((rel, sorted(extra)))
ok('чтение cells: только публичные столбцы (колонки вне списка 018 не запрашиваются)', not wide, wide[:6])

# 4) координаты открытых групп — через rpc/cells_map
cmap = [rel for f, s in src.items() for rel in [os.path.relpath(f, ROOT)] if 'rpc/cells_map' in s]
ok('координаты открытых групп берутся через rpc/cells_map', cmap, 'rpc/cells_map не найден в приложении')

# 5) карточка, правила и лидер — через rpc/cell_detail
detail = [os.path.relpath(f, ROOT) for f, s in src.items() if 'rpc/cell_detail' in s]
ok('карточка группы (правила, лидер, расписание) — через rpc/cell_detail', '/'.join(detail) and any('30_cells_events' in d for d in detail), detail)

# 6) прямых чтений rules нет вообще
rules_direct = [(rel, q) for rel, q in reads if re.search(r'select=[^&]*\brules\b', q)]
ok('правила групп не читаются напрямую из cells', not rules_direct, rules_direct[:4])

# 7) каждая запись в cells отвечает с return=minimal
# POST без return=minimal допустим только с select=id: PostgREST возвращает лишь id (нужен SELECT только по id)
no_min = [(rel, q) for rel, q in writes if 'return=minimal' not in q and not (q.startswith('?select=id') and 'POST' in q)]
# PATCH/DELETE/POST в cells должны явно просить return=minimal (через prefer или заголовок)
ok('каждая запись в cells: return=minimal, а POST — только select=id (клиент не требует SELECT по всем столбцам)', writes and not no_min, no_min[:4] or 'записей не найдено')

print(f'\nИТОГО {sum(res)} / {len(res)}')
sys.exit(0 if all(res) else 1)
