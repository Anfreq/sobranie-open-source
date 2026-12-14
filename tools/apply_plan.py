#!/usr/bin/env python3
"""«Собрание»: единый сценарий плана миграций 020–024 для sobranie-test.

Этапы (строго по порядку, остановка при первой ошибке):
  0. Локальная репетиция: все тесты на изолированном PostgreSQL (test/db_plan_all.py и остальные). Без неё база не трогается.
  1. Предпроверка sobranie-test (только чтение): что уже применено, резервных схем и снимков быть не должно.
  2. Резервные схемы backup_020_20261208 и backup_021_20261208 (скрипты из tools/, защищены от перезаписи).
  3. Миграции по порядку: 020 → 021 → 022 → 023 → 024. После каждой — проверка состояния.
  4. HTTP-прогон test/rls_http_test.py (единый, без пропусков; SKIP означает «этап не завершён»).

Режимы:
  python3 tools/apply_plan.py                 — только чтение: локальная репетиция, предпроверка, печать плана. База не меняется.
  python3 tools/apply_plan.py --apply         — выполнить план. Потребует фразу подтверждения.
  python3 tools/apply_plan.py --apply --resume — продолжить после остановки: пропустить уже выполненные и проверенные шаги (префикс), не удаляя резервные схемы.
  python3 tools/apply_plan.py --http-only      — только HTTP-прогон на уже применённом плане (020–024). Без локальной репетиции,
                                                 без резервных копий и миграций; сначала проверяет состояние только чтением.

Безопасность:
  • работает только с проектом abcdefghijklmnopqrst; рабочая база zyxwvutsrqponmlkjihg и main не принимаются;
  • адрес базы, ключи anon и service_role запрашиваются ОДИН раз при старте и передаются дочерним процессам через окружение;
  • секреты не выводятся: все вывод проходит через redact();
  • откат автоматически НЕ выполняется: при ошибке печатается точный порядок отката и выход с кодом 3.

Коды выхода: 0 — всё пройдено; 1 — ошибка локальной репетиции; 2 — предпроверка не пройдена или отказ;
3 — ошибка миграции (нужен откат по печати); 4 — HTTP-прогон не пройден; 5 — HTTP-прогон не завершён (SKIP).
"""
import getpass, json, os, subprocess, sys, tempfile, time, urllib.parse as up

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from build_db_url import build_url

TEST_REF = 'abcdefghijklmnopqrst'
WORK_REF = 'zyxwvutsrqponmlkjihg'
CONFIRM = 'ПРИМЕНИТЬ sobranie-test'

LOCAL_GATE = [
    'test/db_plan_all.py', 'test/db_024_privileges.py', 'test/db_meet_host.py', 'test/db_022_auth_otp.py',
    'test/db_023_pro.py', 'test/db_021_rollback.py', 'test/db_creator_roles.py', 'test/db_security.py', 'test/db_024_managed_roles.py', 'test/db_024_owner_guard.py', 'test/apply_plan_local_test.py',
]
STATE_SQL = os.path.join(ROOT, 'tools', 'db_state_readonly.sql')

# (название, тип, файл, проверка состояния после шага, откат)
STEPS = [
    ('резерв 020', 'backup', 'tools/backup_020_policies.sql', None, None),
    ('миграция 020', 'mig', 'migrations/020_meet_host_consent.sql',
     lambda s: s['host_public_колонка'] and s['meet_hosts_функция'] and not s['host_читает_anon'] and not s['host_читает_authenticated'],
     'migrations/020_rollback.sql'),
    ('резерв 021', 'backup', 'tools/backup_021_policies.sql', None, None),
    ('миграция 021', 'mig', 'migrations/021_meet_invite_visibility.sql',
     lambda s: s['m_read_содержит_invite'], 'migrations/021_rollback.sql'),
    ('миграция 022', 'mig', 'migrations/022_auth_otp.sql',
     lambda s: s['auth_otp_таблица'] and s['auth_otp_lookup_функция'], 'migrations/022_rollback.sql'),
    ('миграция 023', 'mig', 'migrations/023_pro_entitlements.sql',
     lambda s: s['pro_entitlements_таблица'] and s['is_pro_функция'], 'migrations/023_rollback.sql'),
    ('миграция 024', 'mig', 'migrations/024_least_privilege.sql',
     lambda s: (not s['эффективные_опасные_права']) and (not s['опасные_права']) and s['снимок_024'], 'migrations/024_rollback.sql'),
]
# Миграции 020 и 024 содержат свои begin/commit; остальные оборачиваем в одну транзакцию psql -1.
SELF_TRANSACTIONAL = {'migrations/020_meet_host_consent.sql', 'migrations/024_least_privilege.sql'}


class Stop(Exception):
    def __init__(self, code, msg):
        super().__init__(msg); self.code = code


SECRETS = []   # значения, которые нельзя печатать (пароль, ключи)


def redact(text):
    for v in SECRETS:
        if v:
            text = text.replace(v, '<скрыто>')
    return text


def say(msg):
    line = redact(str(msg))
    print(line, flush=True)
    LOG.write(line + '\n'); LOG.flush()


def pg_env(conn):
    env = {k: v for k, v in os.environ.items() if not k.startswith('PG')}
    env.update({'PGHOST': conn['host'], 'PGPORT': conn['port'], 'PGUSER': conn['user'],
                'PGDATABASE': conn['db'], 'PGPASSWORD': conn['password'] or '', 'PGCONNECT_TIMEOUT': '20'})
    if conn['host'] not in ('/tmp',) and not conn['host'].startswith('/'):
        env['PGSSLMODE'] = 'require'
    return env


def psql(conn, args, stdin_text=None, file=None):
    cmd = ['psql', '-X', '-q', '-At', '-v', 'ON_ERROR_STOP=1'] + args
    if file: cmd += ['-f', file]
    r = subprocess.run(cmd, input=stdin_text, capture_output=True, text=True, env=pg_env(conn), timeout=900)
    return r.returncode, r.stdout, r.stderr


def state(conn):
    rc, out, err = psql(conn, ['-f', STATE_SQL])
    if rc:
        raise Stop(2, 'диагностика не выполнена: ' + redact(err.strip())[:300])
    return json.loads(out.strip().splitlines()[-1])


def guard(conn, target):
    """Сценарий работает только с sobranie-test (или локальным стендом для самопроверки)."""
    if target == 'local':
        return
    h, u = (conn['host'] or '').lower(), conn['user']
    if WORK_REF in (h + u + conn['db']).lower():
        raise Stop(2, 'отказ: адрес указывает на рабочую базу. Сценарий её не принимает.')
    direct = h == f'db.{TEST_REF}.supabase.co' and u == 'postgres'
    pooler = h.endswith('.pooler.supabase.com') and u == f'postgres.{TEST_REF}'
    if not (direct or pooler):
        raise Stop(2, 'отказ: адрес или пользователь не относятся к проекту sobranie-test.')


def connection(target):
    if target == 'local':
        return {'host': os.environ.get('PGHOST', '/tmp'), 'port': os.environ.get('PGPORT', '5432'),
                'user': os.environ.get('PGUSER', 'postgres'), 'db': os.environ.get('PGDATABASE', 'postgres'), 'password': ''}
    url = os.environ.get('SOBRANIE_TEST_DB_URL', '').strip()
    if not url:
        host = input('Хост Session pooler или db-хост sobranie-test: ').strip()
        user = input('Пользователь (postgres или postgres.<ref>): ').strip()
        port = input('Порт [5432]: ').strip() or '5432'
        pwd = getpass.getpass('Пароль базы (ввод скрыт): ')
        try:
            url = build_url(host, user, pwd, port, 'postgres')
        except ValueError as e:
            raise Stop(2, str(e))
    p = up.urlsplit(url)
    conn = {'host': p.hostname or '', 'port': str(p.port or 5432), 'user': up.unquote(p.username or ''),
            'db': (p.path or '/postgres').lstrip('/') or 'postgres', 'password': up.unquote(p.password or ''),
            'url': url}      # только в памяти: передаётся HTTP-прогону через окружение, в журнал не пишется
    SECRETS.append(conn['password'])
    SECRETS.append(url)
    return conn


def keys(skip_http):
    if skip_http:
        return {}
    k = {'SOBRANIE_TEST_SUPABASE_URL': f'https://{TEST_REF}.supabase.co'}
    k['SOBRANIE_TEST_SUPABASE_ANON_KEY'] = os.environ.get('SOBRANIE_TEST_SUPABASE_ANON_KEY') or getpass.getpass('Ключ anon sobranie-test (ввод скрыт): ').strip()
    k['SOBRANIE_TEST_SERVICE_KEY'] = os.environ.get('SOBRANIE_TEST_SERVICE_KEY') or getpass.getpass('Сервисный ключ sobranie-test (ввод скрыт): ').strip()
    SECRETS.extend([k['SOBRANIE_TEST_SUPABASE_ANON_KEY'], k['SOBRANIE_TEST_SERVICE_KEY']])
    return k


def local_gate():
    say('— 0. Локальная репетиция (изолированный PostgreSQL, рабочая база не затрагивается)')
    for t in LOCAL_GATE:
        r = subprocess.run([sys.executable, os.path.join(ROOT, t)], capture_output=True, text=True, cwd=ROOT, timeout=900)
        lines = [l for l in (r.stdout + '\n' + r.stderr).splitlines() if l.strip()]
        last = lines[-1:] or ['(нет вывода ни в stdout, ни в stderr)']
        say(f'   {"✓" if r.returncode == 0 else "✗"} {t}: {last[0]}')
        if r.returncode != 0:
            say(f'   код выхода {r.returncode}; хвост вывода:')
            for l in redact(r.stdout + '\n' + r.stderr).splitlines()[-25:]:
                say('      ' + l)
            raise Stop(1, f'локальная репетиция не пройдена: {t}. Рабочая база не тронута.')


def check_before(s):
    problems = []
    if s['host_public_колонка']: problems.append('020 уже применена (есть host_public)')
    if s['m_read_содержит_invite']: problems.append('021 уже применена (m_read содержит invite)')
    if s['auth_otp_таблица']: problems.append('022 уже применена (есть auth_otp)')
    if s['pro_entitlements_таблица']: problems.append('023 уже применена (есть pro_entitlements)')
    if s['снимок_024']: problems.append('снимок 024 уже есть')
    for k in ('резерв_020', 'резерв_021'):
        if s[k]: problems.append(f'резервная схема {k} уже есть — удалите её вручную после решения')
    return problems


# Ключ состояния, по которому видно, что резервная схема шага уже создана
BACKUP_KEY = {'резерв 020': 'резерв_020', 'резерв 021': 'резерв_021'}


def step_done(step, s):
    name, kind = step[0], step[1]
    if kind == 'backup':
        return bool(s[BACKUP_KEY[name]])
    return bool(step[3](s))


def resume_plan(s):
    """--resume: пропускаем только непрерывный префикс уже выполненных и проверенных шагов.
    Частично выполненный план, выполненный шаг после невыполненного и существующий снимок 024 — отказ.
    Резервные схемы не удаляются и не пересоздаются."""
    flags = [(st, step_done(st, s)) for st in STEPS]
    i = 0
    while i < len(flags) and flags[i][1]:
        i += 1
    if any(done for _, done in flags[i:]):
        raise Stop(2, 'состояние частичное: после первого невыполненного шага есть выполненные. Ничего не применено.')
    if s['снимок_024']:
        raise Stop(2, 'снимок 024 уже есть: миграция 024 не выполнялась повторно. Ничего не применено.')
    if i == len(STEPS):
        raise Stop(2, 'все шаги плана уже выполнены и проверены. Продолжать нечего.')
    return [st for st, _ in flags[i:]], [st[0] for st, _ in flags[:i]]


def run_backup(conn, path, name):
    rc, out, err = psql(conn, ['-v', 'ON_ERROR_STOP=1'], file=os.path.join(ROOT, path))
    if rc:
        raise Stop(3, f'{name}: резервная копия не создана: ' + redact(err)[-300:])
    say(f'   ✓ {name}: ' + (' '.join(l for l in (out + err).splitlines() if 'совпада' in l or 'строк' in l) or 'выполнено'))


def run_migration(conn, path):
    full = os.path.join(ROOT, path)
    if path in SELF_TRANSACTIONAL:
        rc, out, err = psql(conn, ['-v', 'ON_ERROR_STOP=1'], file=full)
    else:
        rc, out, err = psql(conn, ['-1', '-v', 'ON_ERROR_STOP=1'], file=full)
    if rc:
        raise Stop(3, f'{path}: ошибка, миграция не применена: ' + redact(err)[-400:])


def http_gate(keys_env, conn):
    say('— 4. HTTP-прогон test/rls_http_test.py (единый, без пропусков)')
    env = {k: v for k, v in os.environ.items() if not k.startswith('PG')}
    env.update(keys_env)
    # Строка владельца нужна фикстурам временных ролей. Берётся из conn (введена в диалоге или из переменной).
    if conn.get('url'):
        env['SOBRANIE_TEST_DB_URL'] = conn['url']
    r = subprocess.run([sys.executable, os.path.join(ROOT, 'test', 'rls_http_test.py')],
                       capture_output=True, text=True, env=env, cwd=ROOT, timeout=1800)
    text = redact(r.stdout + r.stderr)
    for line in text.splitlines():
        if line.startswith(('✓', '✗', '!', '–', 'ИТОГО', 'ЭТАП', 'ОШИБКА')) or 'не пройден' in line:
            say('   ' + line)
    if r.returncode == 0:
        return 0
    if r.returncode == 2:
        raise Stop(5, 'HTTP-прогон не завершён: есть пропущенные обязательные проверки (SKIP). Этап НЕ завершён.')
    if r.returncode == 3:
        raise Stop(4, 'HTTP-прогон остановлен до запросов: см. строку «остановлено до запросов» выше '
                      '(адрес владельца, ключи или сборка). Этап НЕ завершён.')
    raise Stop(4, 'HTTP-прогон не пройден (есть ✗ или !). См. строки выше.')


def print_rollback(done):
    if not done:
        say('Откат не нужен: ни один шаг не применён.')
        return
    say('Порядок отката (выполняется только с вашего согласия, автоматически не запускается):')
    for path in reversed(done):
        if path.startswith('migrations/'):
            rb = STEPS[[s[2] for s in STEPS].index(path)][4]
            if rb:
                say(f'   • {rb}')
    say('   • резервные схемы backup_020/021_20261208 и backup_024_20261211 не удаляются откатом.')


RESULT_OK = [False]


def main():
    apply_mode = '--apply' in sys.argv
    resume = '--resume' in sys.argv
    http_only = '--http-only' in sys.argv
    target = 'local' if '--target-local' in sys.argv else 'test'
    skip_http = '--skip-http' in sys.argv or target == 'local'
    skip_gate = '--skip-local-gate' in sys.argv or http_only
    global LOG
    LOG = tempfile.NamedTemporaryFile('w', prefix='sobranie_plan_', suffix='.log', delete=False, encoding='utf-8')
    os.chmod(LOG.name, 0o600)
    say(f'Сценарий плана 020–024. Режим: {"только HTTP-прогон на уже применённом плане" if http_only else ("ПРИМЕНЕНИЕ" if apply_mode else "только чтение (база не меняется)")}; цель: {target}')
    done = []
    try:
        if http_only and (apply_mode or resume):
            raise Stop(2, '--http-only не меняет базу: уберите --apply и --resume. Ничего не запущено.')
        if http_only and target != 'test':
            raise Stop(2, '--http-only работает только с sobranie-test.')
        if not skip_gate:
            local_gate()
        say('— 1. Предпроверка sobranie-test (только чтение)')
        conn = connection(target)
        guard(conn, target)
        k_env = keys(skip_http)
        s0 = state(conn)
        if http_only:
            missing = [st[0] for st in STEPS if not step_done(st, s0)]
            if missing:
                raise Stop(2, 'HTTP-только: план не выполнен полностью; не выполнено: ' + ', '.join(missing) +
                           '. Ничего не запущено и не применено.')
            if s0['эффективные_опасные_права'] or s0['опасные_права']:
                raise Stop(3, 'после 024 остались опасные права — HTTP-прогон не запускается.')
            say('   ✓ миграции 020–024 и резервные схемы на месте (проверка только чтением)')
            if skip_http:
                raise Stop(2, '--http-only без HTTP-прогона не имеет смысла.')
            http_gate(k_env, conn)
            say('ИТОГ: HTTP-прогон пройден на уже применённом плане. Миграции и резервные копии не запускались.')
            RESULT_OK[0] = True
            return 0
        if resume:
            PLAN, already = resume_plan(s0)
            for name in already:
                say(f'   ✓ {name}: уже применено и проверено, пропускается (не выполняется повторно)')
        else:
            problems = check_before(s0)
            for p in problems:
                say(f'   ✗ {p}')
            if problems:
                raise Stop(2, 'предпроверка не пройдена. Ничего не применено.')
            PLAN = STEPS
            say('   ✓ миграции 020–024 не применены, резервных схем и снимков нет, опасные права выданы: ' +
                str(len(s0['опасные_права'])) + ' записей')
        say('   план: ' + ' → '.join(s[0] for s in PLAN))
        risky = [x for x in s0.get('будущие_опасные_права_по_умолчанию', []) if x.get('управляемо') is False]
        if risky:
            say('   ! не управляется этим планом: права по умолчанию роли ' + ', '.join(sorted({x['роль'] for x in risky})) +
                ' дают будущим таблицам опасные права (' + str(len(risky)) + ' записей). 024 их не меняет; см. docs/READINESS.md')
        if not apply_mode:
            say('Ничего не применено. Для выполнения запустите с --apply и введите фразу подтверждения.')
            RESULT_OK[0] = True
            return 0
        if target == 'test':
            typed = input(f'Введите фразу подтверждения «{CONFIRM}»: ').strip()
            if typed != CONFIRM:
                raise Stop(2, 'фраза не совпала. Ничего не применено.')
        say('— 2–3. Резервные схемы и миграции')
        for name, kind, path, check, _rb in PLAN:
            if kind == 'backup':
                run_backup(conn, path, name)
                continue
            run_migration(conn, path)
            done.append(path)
            if check is not None:
                s = state(conn)
                if not check(s):
                    raise Stop(3, f'{name}: применено, но проверка состояния не пройдена. Ошибка в проверке состояния.')
            say(f'   ✓ {name} применена, проверка состояния пройдена')
        s1 = state(conn)
        if s1['эффективные_опасные_права'] or s1['опасные_права']:
            raise Stop(3, 'после 024 остались эффективные опасные права: ' + str(s1['эффективные_опасные_права'] or s1['опасные_права'])[:200])
        say('   ✓ итоговая проверка: опасных прав нет, миграции на месте')
        if not skip_http:
            http_gate(k_env, conn)
        say('ИТОГ: план выполнен и проверен. Этап завершён.')
        RESULT_OK[0] = True
        return 0
    except Stop as e:
        say(f'✗ остановка (код {e.code}): {e}')
        print_rollback(done)
        return e.code
    finally:
        if not RESULT_OK[0]:
            say(f'Журнал без секретов (при ошибке для диагностики): {LOG.name}')
        LOG.close()
        if RESULT_OK[0]:
            os.unlink(LOG.name)          # успех: журнал не нужен, на диске ничего не остаётся


if __name__ == '__main__':
    sys.exit(main())
