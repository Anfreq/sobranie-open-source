#!/usr/bin/env python3
"""Единая диагностика sobranie-test за один запуск.

Что делает (три независимые части; сбой одной не прерывает другие):
  1. RPC: инвентаризация функций (tools/db_inventory_readonly.sql) — SECURITY DEFINER без search_path,
     EXECUTE для PUBLIC, EXECUTE для anon вне списка, открытость auth_otp_lookup.
  2. Риски API-ролей: tools/db_risk_readonly.sql — опасные права по умолчанию и эффективные права.
  3. HTTP: test/rls_http_test.py (реальный sobranie-test; сценарии изолированы, контроль фильтров).

Ввод: строка подключения и ключи спрашиваются один раз (как в tools/apply_plan.py) или берутся из переменных.
Секреты не печатаются и не пишутся в отчёт (замена на <скрыто>). Отчёт: /tmp/sobranie_diag/<время>.md.
Ничего не меняет в базе: SQL-файлы выполняются в режиме read only, миграции не применяются.
Вердикт «ПРОЙДЕНО» только если все три части завершились и нет ✗, ! (ERR), SKIP.

Запуск:  python3 tools/sobranie_test_check.py
Самопроверка без сети и базы:  python3 tools/sobranie_test_check.py --selftest
"""
import datetime, json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import apply_plan as ap  # connection(), keys(), psql(), pg_env(), guard(), redact(), SECRETS, TEST_REF

INVENTORY_SQL = os.path.join(HERE, 'db_inventory_readonly.sql')
RISK_SQL = os.path.join(HERE, 'db_risk_readonly.sql')
HTTP_TEST = os.path.join(ROOT, 'test', 'rls_http_test.py')

# Функции, которым EXECUTE для anon разрешён ПО ПРОЕКТУ (сверено по grant в migrations/*.sql).
# Любая другая функция с EXECUTE для anon — ФЛАГ. Список нужно ещё раз сверить при изменении миграций.
ANON_ALLOW = {
    'is_creator', 'is_real', 'lists_visible', 'social_counts', 'is_church_staff_any',
    'coarse_lat', 'coarse_lng', 'meet_is_private', 'meet_is_private_m', 'can_see_addr', 'can_see_cell_addr',
    'is_closed_author', 'is_approved_follower', 'is_cell_viewer', 'cell_detail', 'cells_map',
    'meet_hosts', 'is_pro', 'catalog_bbox', 'catalog_grid',
}
SERVICE_ONLY = {'auth_otp_lookup', 'grant_creator_pro'}   # EXECUTE только service_role (и никому больше)

results = []   # (часть, статус, строка)


QUIET = [False]   # в самопроверке демонстрационные строки не печатаются: раннер считает строку с «✗» сбоем


def add(part, status, text):
    results.append((part, status, text))
    if QUIET[0]:
        return
    print(f'{"✓" if status == "PASS" else "✗" if status == "FAIL" else "!"} {status}: [{part}] {text}')


def run_json(conn, sql_path):
    rc, out, err = ap.psql(conn, ['-f', sql_path])
    if rc:
        raise RuntimeError('SQL не выполнен: ' + ap.redact(err.strip())[:300])
    return json.loads(out.strip().splitlines()[-1])


def check_rpc(inv):
    """Проверка функций по инвентаризации. Возвращает число флагов."""
    flags = 0
    if not inv:
        add('RPC', 'ERR', 'инвентаризация пуста: нечего проверять (не засчитано)')
        return 1
    for f in inv:
        name = f['функция']
        where = f"{f['схема']}.{name}({f['аргументы']})"
        if f['security_definer'] and 'search_path' not in f.get('proconfig', ''):
            add('RPC', 'FAIL', f'SECURITY DEFINER без закреплённого search_path: {where}'); flags += 1
        if f['exec_public']:
            add('RPC', 'FAIL', f'EXECUTE открыт для PUBLIC: {where}'); flags += 1
        if name in SERVICE_ONLY and (f['exec_anon'] or f['exec_authenticated']):
            add('RPC', 'FAIL', f'служебная функция открыта клиенту: {where}'); flags += 1
        if f['exec_anon'] and name not in ANON_ALLOW:
            add('RPC', 'FAIL', f'EXECUTE для anon вне утверждённого списка: {where}'); flags += 1
    if not flags:
        add('RPC', 'PASS', f'функций проверено: {len(inv)}; флагов нет')
    return flags


def check_risk(risk):
    flags = 0
    dangerous = risk.get('будущие_опасные_права_по_умолчанию', [])
    for d in dangerous:
        if d.get('управляемо') is False:
            add('риски', 'FAIL', f"опасные права по умолчанию у неуправляемой роли {d.get('роль')} "
                                 f"({d.get('получатель')}: {d.get('право')}) — остаточный риск supabase_admin")
            flags += 1
    eff = risk.get('эффективные_опасные_права', [])
    for e in eff:
        add('риски', 'FAIL', f"эффективное право {e.get('право')} у {e.get('роль')} на {e.get('таблица')}")
        flags += 1
    if not flags:
        add('риски', 'PASS', 'опасных прав у API-ролей не найдено (кроме задокументированного остатка supabase_admin, если он есть)')
    return flags


def part_db(conn):
    try:
        inv = run_json(conn, INVENTORY_SQL)
        check_rpc(inv)
    except Exception as e:
        add('RPC', 'ERR', f'часть не выполнена: {type(e).__name__}: {ap.redact(str(e))[:200]}')
    try:
        risk = run_json(conn, RISK_SQL)
        check_risk(risk)
    except Exception as e:
        add('риски', 'ERR', f'часть не выполнена: {type(e).__name__}: {ap.redact(str(e))[:200]}')


def part_http(conn):
    try:
        keys_env = ap.keys(False)
        env = {k: v for k, v in os.environ.items() if not k.startswith('PG')}
        env.update(keys_env)
        if conn.get('url'):
            env['SOBRANIE_TEST_DB_URL'] = conn['url']
        r = subprocess.run([sys.executable, HTTP_TEST], capture_output=True, text=True, env=env, cwd=ROOT, timeout=1800)
        text = ap.redact(r.stdout + r.stderr)
        for line in text.splitlines():
            if line.startswith(('✓', '✗', '!', '–', 'ИТОГО', 'ЭТАП', 'ОШИБКА')):
                print('   ' + line)
        if r.returncode == 0:
            add('HTTP', 'PASS', 'HTTP-прогон: ЭТАП ПРОЙДЕН')
        elif r.returncode == 2:
            add('HTTP', 'SKIP', 'HTTP-прогон: есть пропущенные обязательные проверки')
        elif r.returncode == 3:
            add('HTTP', 'ERR', 'HTTP-прогон остановлен до запросов (адрес, ключи или сборка)')
        else:
            add('HTTP', 'FAIL', f'HTTP-прогон не пройден, код {r.returncode}')
        # строки ERR/SKIP из HTTP-прогона переносим в общий итог
        for line in text.splitlines():
            if line.startswith('!') or line.startswith('–'):
                add('HTTP', 'ERR' if line.startswith('!') else 'SKIP', line.strip()[:200])
    except Exception as e:
        add('HTTP', 'ERR', f'часть не выполнена: {type(e).__name__}: {ap.redact(str(e))[:200]}')


def write_report():
    stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
    d = '/tmp/sobranie_diag'
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, f'{stamp}.md')
    lines = [f'# Диагностика sobranie-test, {stamp}', '']
    for part, status, text in results:
        lines.append(f'- {status} [{part}] {ap.redact(text)}')
    body = ap.redact('\n'.join(lines)) + '\n'
    with open(path, 'w', encoding='utf-8') as f:
        f.write(body)
    return path


def verdict():
    bad = [r for r in results if r[1] in ('FAIL', 'ERR', 'SKIP')]
    if not results or bad:
        print('ИТОГ: НЕ ПРОЙДЕНО' + (f' (ошибок и пропусков: {len(bad)})' if bad else ' (нет результатов)'))
        return 1
    print('ИТОГ: ПРОЙДЕНО (все части завершены, нет ✗, !, SKIP)')
    return 0


def main():
    conn = None
    try:
        conn = ap.connection('test')
        ap.guard(conn, 'test')
    except ap.Stop as e:   # type: ignore[attr-defined]
        print(f'✗ остановлено до запросов: {e}')
        return 3
    except Exception as e:
        print(f'✗ остановлено до запросов: {type(e).__name__}')
        return 3
    part_db(conn)          # 1 и 2
    part_http(conn)        # 3: сбой части 1–2 не отменяет HTTP
    path = write_report()
    print(f'Отчёт (без секретов): {path}')
    return verdict()


def selftest():
    """Офлайн: поддельные строки инвентаризации и рисков."""
    global results
    fails = 0
    total = 0
    QUIET[0] = True
    def check(cond, name):
        nonlocal fails, total
        total += 1
        print(('✓' if cond else '✗'), name)
        fails += 0 if cond else 1
    results = []
    inv = [
        {'схема': 'public', 'функция': 'ok_fn', 'аргументы': '', 'security_definer': True,
         'proconfig': 'search_path=""', 'exec_public': False, 'exec_anon': False, 'exec_authenticated': True, 'exec_service_role': True},
        {'схема': 'public', 'функция': 'bad_sd', 'аргументы': '', 'security_definer': True,
         'proconfig': '', 'exec_public': False, 'exec_anon': False, 'exec_authenticated': True, 'exec_service_role': True},
        {'схема': 'public', 'функция': 'anon_open', 'аргументы': '', 'security_definer': False,
         'proconfig': '', 'exec_public': False, 'exec_anon': True, 'exec_authenticated': True, 'exec_service_role': True},
        {'схема': 'public', 'функция': 'auth_otp_lookup', 'аргументы': 'p_email text', 'security_definer': True,
         'proconfig': 'search_path=""', 'exec_public': False, 'exec_anon': True, 'exec_authenticated': False, 'exec_service_role': True},
    ]
    inv = [dict(r, аргументы=r.get('аргументы', r.get('аргументы', ''))) for r in inv]
    flags = check_rpc(inv)
    check(flags == 4, f'инвентаризация: 4 флага (bad_sd без search_path; anon_open вне списка; auth_otp_lookup открыт клиенту и для anon вне списка); получено {flags}')
    check(any('bad_sd' in r[2] for r in results), 'SECURITY DEFINER без search_path попадает в отчёт')
    check(any('auth_otp_lookup' in r[2] for r in results) and not any('ok_fn' in r[2] for r in results),
          'служебная функция открыта — флаг; корректная функция — без флага')
    results = []
    check(check_rpc([]) == 1 and results[-1][1] == 'ERR', 'пустая инвентаризация = ERR, не PASS')
    results = []
    check(check_risk({'будущие_опасные_права_по_умолчанию': [{'управляемо': False, 'роль': 'supabase_admin',
                                                            'получатель': 'anon', 'право': 'TRUNCATE'}],
                      'эффективные_опасные_права': []}) == 1, 'неуправляемая роль с опасным правом = флаг (остаточный риск)')
    results = []
    check(check_risk({'будущие_опасные_права_по_умолчанию': [], 'эффективные_опасные_права': []}) == 0
          and results[-1][1] == 'PASS', 'пустые риски = PASS')
    # разбор отчёта: секрет не должен попасть в текст (проверка redact)
    ap.SECRETS[:] = ['SUPERSECRET-XYZ']
    results = [('HTTP', 'FAIL', 'утечка SUPERSECRET-XYZ в строке')]
    check('SUPERSECRET' not in ap.redact(results[0][2]), 'секрет заменяется в тексте отчёта')
    results = [('RPC', 'PASS', 'x'), ('HTTP', 'SKIP', 'y')]
    check(verdict() == 1, 'SKIP в любой части = НЕ ПРОЙДЕНО')
    QUIET[0] = False
    print(f'ИТОГО {total - fails} / {total}')
    print('самопроверка: все пройдены' if fails == 0 else f'самопроверка: ЕСТЬ ОШИБКИ: {fails}')
    return 0 if fails == 0 else 1


if __name__ == '__main__':
    if '--selftest' in sys.argv:
        sys.exit(selftest())
    sys.exit(main())
