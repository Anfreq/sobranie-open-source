#!/usr/bin/env python3
"""«Собрание»: применение ОДНОЙ одобренной миграции к sobranie-test с предпроверками.

  python3 tools/apply_migration.py 026            — только чтение: все проверки, план, без изменений
  python3 tools/apply_migration.py 026 --apply    — применить (потребует фразу подтверждения)

Проверки до применения (любая не пройдена → база не меняется, код 2):
  1. Проект: только abcdefghijklmnopqrst (адрес/пользователь), рабочая база zyxwvutsrqponmlkjihg отклоняется.
  2. Состояние: миграции 020–024 применены (по tools/db_state_readonly.sql).
  3. Зависимость от 025: миграция не трогает объекты 025; применена ли 025 — выводится, но не требуется.
  4. Резервная копия: в ~/sobranie-backups есть копия не старше 24 ч с VERIFY.txt result=ok
     (делается tools/backup_and_verify.sh). Плюс автоматическая копия заменяемых функций перед применением.
  5. Локальная репетиция: тест миграции на изолированном PostgreSQL проходит.
После применения: проверка признаков миграции; при ошибке — откат из автоматической копии функций (печатается команда).
Секреты не печатаются и не сохраняются (redact из apply_plan.py).
"""
import datetime as dt, glob, os, subprocess, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import apply_plan as ap   # connection(), guard(), psql(), state(), redact(), Stop, TEST_REF

# Одобренные миграции: файл, локальный тест, функции для резервной копии, проверка после применения (SQL → 't')
MIGRATIONS = {
    '026': {
        'file': 'migrations/026_meet_capacity_lock.sql',
        'local_test': ['test/db_concurrency_test.py', 'test/db_capacity_paths_test.py'],
        'functions': ['public.on_req_before()'],
        'verify_sql': "select position('for update' in lower(prosrc)) > 0 from pg_proc where oid = 'public.on_req_before()'::regprocedure",
        'touches_025': False,
        'requires': [],
        'rollback': None,   # откат 026 — копия функции, сохраняемая сценарием перед применением
    },
    '027': {
        'file': 'migrations/027_otp_rate_limit.sql',
        'local_test': ['test/db_027_rate_limit.py'],
        'functions': [],
        'verify_sql': "select to_regclass('sob_private.otp_rate') is not null and to_regprocedure('public.otp_rate_hit(text,integer,integer)') is not null",
        'touches_025': False,
        'requires': ['026'],                       # по решению Антона: 027 только после применённой и проверенной 026
        'rollback': 'migrations/027_rollback.sql',
    },
    '028': {
        'file': 'migrations/028_delete_me.sql',
        'local_test': ['test/db_028_delete_me.py'],
        'functions': [],
        'verify_sql': "select to_regprocedure('public.delete_me()') is not null and has_function_privilege('authenticated','public.delete_me()','EXECUTE') and not has_function_privilege('anon','public.delete_me()','EXECUTE')",
        'touches_025': False,
        'requires': ['027'],                       # порядок: 026 → 027 → 028
        'rollback': 'migrations/028_rollback.sql',
    },
    '029': {
        'file': 'migrations/029_reports_moderation.sql',
        'local_test': ['test/db_029_moderation.py'],
        'functions': [],
        'verify_sql': "select to_regprocedure('public.mod_decide_report(bigint,text,text)') is not null and to_regclass('public.user_sanctions') is not null and exists(select 1 from pg_trigger where tgname='reports_fill')",
        'touches_025': False,
        'requires': ['028'],                       # порядок: 026 → 027 → 028 → 029
        'rollback': 'migrations/029_rollback.sql',
    },
    '030': {
        'file': 'migrations/030_bug_reports.sql',
        'local_test': ['test/db_030_bug_reports.py'],
        'functions': [],
        'verify_sql': "select to_regprocedure('public.submit_bug_report(text,jsonb)') is not null and to_regclass('public.bug_reports') is not null and to_regprocedure('public.scrub_text(text)') is not null",
        'touches_025': False,
        'requires': ['029'],                       # порядок: 026 → 027 → 028 → 029 → 030
        'rollback': 'migrations/030_rollback.sql',
    },
    '031': {
        'file': 'migrations/031_blocks_bans_purge.sql',
        'local_test': ['test/db_031_blocks_bans_purge.py'],
        'functions': [],
        'verify_sql': "select to_regprocedure('public.purge_claim(integer)') is not null and to_regclass('sob_private.ban_hashes') is not null and to_regclass('sob_private.storage_purge') is not null and exists(select 1 from pg_trigger where tgname='no_banned_signup')",
        'touches_025': False,
        'requires': ['030'],                       # порядок: 026 → 027 → 028 → 029 → 030 → 031
        'rollback': 'migrations/031_rollback.sql',
    },
    '032': {
        'file': 'migrations/032_consents_export.sql',
        'local_test': ['test/db_032_consents_export.py'],
        'functions': [],
        'verify_sql': "select to_regclass('public.user_consents') is not null and to_regprocedure('public.export_my_data()') is not null and to_regprocedure('public.record_consent(boolean,boolean,text)') is not null",
        'touches_025': False,
        'requires': ['031'],                       # порядок: 026 → 027 → 028 → 029 → 030 → 031 → 032
        'rollback': 'migrations/032_rollback.sql',
    },
    '033': {
        'file': 'migrations/033_web_push.sql',
        'local_test': ['test/db_033_web_push.py'],
        'functions': [],
        'verify_sql': "select to_regclass('public.push_subscriptions') is not null and to_regprocedure('public.push_claim(integer)') is not null and to_regprocedure('public.push_subscribe(text,text,text,text,text)') is not null",
        'touches_025': False,
        'requires': ['032'],                       # порядок: 026 → 027 → 028 → 029 → 030 → 031 → 032 → 033
        'rollback': 'migrations/033_rollback.sql',
    },
}
CONFIRM = 'ПРИМЕНИТЬ {} sobranie-test'
BACKUP_MAX_AGE_H = 24


def say(m):
    print(ap.redact(m), flush=True)


def recent_backup():
    base = os.environ.get('SOB_BACKUP_DIR', os.path.expanduser('~/sobranie-backups'))
    best = None
    for v in glob.glob(os.path.join(base, '*', 'VERIFY.txt')):
        try:
            txt = open(v, encoding='utf-8').read()
        except OSError:
            continue
        if 'result=ok' not in txt:
            continue
        age_h = (time.time() - os.path.getmtime(v)) / 3600
        if best is None or age_h < best[1]:
            best = (os.path.dirname(v), age_h)
    return best


def q1(conn, sql):
    rc, out, err = ap.psql(conn, ['-c', sql])
    if rc:
        raise ap.Stop(2, 'запрос не выполнен: ' + ap.redact(err.strip())[:300])
    return out.strip()


def main(argv):
    if len(argv) < 2 or argv[1] not in MIGRATIONS:
        print(__doc__); return 1
    num, apply = argv[1], '--apply' in argv
    m = MIGRATIONS[num]
    try:
        say(f'— Миграция {num}: {m["file"]}')
        say('— 0. Локальная репетиция')
        for lt in m['local_test']:
            r = subprocess.run([sys.executable, os.path.join(ROOT, lt)], capture_output=True, text=True, cwd=os.path.join(ROOT, 'test'), timeout=900)
            last = ([l for l in r.stdout.splitlines() if l.strip()] or ['(нет вывода)'])[-1]
            say(f'   {"✓" if r.returncode == 0 else "✗"} {lt}: {last}')
            if r.returncode:
                raise ap.Stop(1, 'локальная репетиция не пройдена. База не тронута.')

        conn = ap.connection('test')
        ap.guard(conn, 'test')
        say('— 1. Проект: sobranie-test (' + ap.TEST_REF + ') ✓')
        s = ap.state(conn)
        need = {'020': s['host_public_колонка'], '021': s['m_read_содержит_invite'], '022': s['auth_otp_таблица'],
                '023': s['pro_entitlements_таблица'], '024': s['снимок_024'] and not s['эффективные_опасные_права']}
        for k, v in need.items():
            say(f'   {"✓" if v else "✗"} {k} применена')
        if not all(need.values()):
            raise ap.Stop(2, 'не все миграции 020–024 применены. База не тронута.')
        p025 = q1(conn, "select to_regprocedure('public.grant_creator_pro(uuid)') is not null")
        say(f'— 3. 025: {"применена" if p025 == "t" else "не применена"}; миграция {num} от 025 не зависит' if not m['touches_025'] else '— 3. зависимость от 025!')
        objs025 = ['grant_creator_pro']
        if m['touches_025'] or any(o in open(os.path.join(ROOT, m['file']), encoding='utf-8').read() for o in objs025):
            raise ap.Stop(2, 'миграция трогает объекты 025 — нужен отдельный план.')
        for dep in m.get('requires', []):
            ok_dep = q1(conn, MIGRATIONS[dep]['verify_sql']) == 't'
            say(f'   {"✓" if ok_dep else "✗"} зависимость: миграция {dep} применена и проверена')
            if not ok_dep:
                raise ap.Stop(2, f'сначала применить и проверить {dep}. База не тронута.')
        rb = m.get('rollback')
        if rb and not os.path.exists(os.path.join(ROOT, rb)):
            raise ap.Stop(2, f'нет файла отката {rb}. База не тронута.')
        say('— откат: ' + (rb if rb else 'автоматическая копия функций перед применением'))
        already = q1(conn, m['verify_sql'])
        if already == 't':
            raise ap.Stop(2, f'миграция {num} уже применена (признак найден). Ничего не делаю.')

        bk = recent_backup()
        if not bk or bk[1] > BACKUP_MAX_AGE_H:
            raise ap.Stop(2, f'нет проверенной резервной копии не старше {BACKUP_MAX_AGE_H} ч. Сначала: bash tools/backup_and_verify.sh')
        say(f'— 4. Резервная копия: {os.path.basename(bk[0])}, {bk[1]:.1f} ч назад, восстановление проверено ✓')

        if not apply:
            say('Проверки пройдены. Режим только чтения: база не изменена. Для применения добавьте --apply.')
            return 0
        phrase = CONFIRM.format(num)
        if input(f'Введите «{phrase}»: ').strip() != phrase:
            raise ap.Stop(2, 'подтверждение не введено. База не тронута.')

        stamp = dt.datetime.now().strftime('%Y%m%d-%H%M%S')
        fn_backup = os.path.join(bk[0], f'before_{num}_{stamp}.sql')
        if m['functions']:
            defs = [q1(conn, f"select pg_get_functiondef('{f}'::regprocedure)") for f in m['functions']]
            with open(fn_backup, 'w', encoding='utf-8') as f:
                f.write(';\n\n'.join(defs) + ';\n')
            os.chmod(fn_backup, 0o600)
            say(f'   ✓ копия функций до изменения: {fn_backup}')
        rc, out, err = ap.psql(conn, ['-1'], file=os.path.join(ROOT, m['file']))
        if rc:
            raise ap.Stop(3, f'ошибка, транзакция отменена, база не изменена: ' + ap.redact(err)[-400:])
        ok = q1(conn, m['verify_sql']) == 't'
        say(f'— 5. Проверка после применения: {"✓ признак миграции найден" if ok else "✗ признак не найден"}')
        if not ok:
            say(f'   откат: psql "<строка подключения>" -1 -f {fn_backup}' if m['functions'] else f'   откат: psql "<строка подключения>" -1 -f {m.get("rollback")}')
            return 3
        say(f'Готово: миграция {num} применена к sobranie-test.')
        return 0
    except ap.Stop as e:
        say('СТОП: ' + str(e))
        return e.code
    except KeyboardInterrupt:
        say('прервано. Если подтверждение не вводилось — база не тронута.')
        return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
