"""Регрессия tools/apply_plan.py (без базы и без сети; дочерние процессы и состояние подменяются).

Ошибка с ноутбука: строка владельца введена в диалоге (не через SOBRANIE_TEST_DB_URL), HTTP-прогон
не получил её в окружении, остановился до запросов с кодом 3, а сценарий показал код 4.

Сценарии:
  R1. адрес введён в диалоге → HTTP-прогон получает SOBRANIE_TEST_DB_URL с тем же адресом;
  R2. адрес задан переменной → передаётся без изменений;
  R3. пароль и адрес не попадают в журнал вывода (замаскированы);
  R4. --http-only с --apply отказывает до любого подключения;
  R5. --http-only при невыполненном плане отказывает, HTTP-прогон не запускается;
  R6. --http-only при выполненном плане: только HTTP-прогон, миграции и резервные копии не запускаются.

Запуск: python3 test/apply_plan_http_env_test.py
"""
import contextlib, importlib.util, io, os, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location('apply_plan', os.path.join(ROOT, 'tools', 'apply_plan.py'))
ap = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ap)

PW = 'PW-TEST-7f3a-не-секрет'          # тестовое значение, не настоящий пароль
ANON, SVC = 'ANON-TEST-KEY-1', 'SVC-TEST-KEY-1'
TEST_HOST = f'db.{ap.TEST_REF}.supabase.co'
TEST_URL = f'postgresql://postgres:{PW}@{TEST_HOST}:5432/postgres'
HTTP_OUT = {'text': '', 'rc': 0}
res = {}


def ok(k, cond, note=''):
    res[k] = bool(cond)
    print(('✓ ' if cond else '✗ ') + k + (('  — ' + str(note)[:240]) if note and not cond else ''))


class Proc:
    def __init__(self, rc=0, out=''):
        self.returncode, self.stdout, self.stderr = rc, out, ''


class Flags(dict):
    """Состояние: неизвестный ключ = False (как в базе без объектов)."""
    def __missing__(self, k):
        return False


def done_state():
    f = Flags()
    for k in ('host_public_колонка', 'meet_hosts_функция', 'm_read_содержит_invite', 'auth_otp_таблица',
              'auth_otp_lookup_функция', 'pro_entitlements_таблица', 'is_pro_функция', 'снимок_024',
              'резерв_020', 'резерв_021'):
        f[k] = True
    return f


@contextlib.contextmanager
def fake_processes(calls):
    real = ap.subprocess.run

    def run(cmd, **kw):
        calls.append((list(cmd), kw))
        if cmd and str(cmd[-1]).endswith('rls_http_test.py'):
            return Proc(HTTP_OUT['rc'], HTTP_OUT['text'])
        return Proc(0, '')          # локальная репетиция и прочее: успешно, без вывода

    ap.subprocess.run = run
    try:
        yield
    finally:
        ap.subprocess.run = real


@contextlib.contextmanager
def env(**values):
    old = {k: os.environ.get(k) for k in values}
    for k, v in values.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v
    try:
        yield
    finally:
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def fresh_log():
    ap.LOG = io.StringIO()
    ap.RESULT_OK[0] = False


def http_env(calls):
    rls = [c for c in calls if c[0] and str(c[0][-1]).endswith('rls_http_test.py')]
    if len(rls) != 1:
        return None
    return rls[0][1].get('env', {})


def no_database(conn):
    raise AssertionError('состояние базы запрошено без подставки: тест не должен обращаться к базе')


def run_main(argv, state=None):
    calls = []
    out = io.StringIO()
    saved = (sys.argv, ap.state)
    sys.argv = ['apply_plan.py'] + argv
    ap.state = (lambda conn: state) if state is not None else no_database
    try:
        fresh_log()
        with fake_processes(calls), contextlib.redirect_stdout(out):
            code = ap.main()
    except Exception as ex:   # провал сценария, а не падение набора
        out.write(f'исключение: {type(ex).__name__}: {ex}')
        code = -1
    finally:
        sys.argv, ap.state = saved
    return code, calls, out.getvalue()


KEYS = {'SOBRANIE_TEST_SUPABASE_ANON_KEY': ANON, 'SOBRANIE_TEST_SERVICE_KEY': SVC}

# R1: адрес введён в диалоге (переменной нет)
with env(SOBRANIE_TEST_DB_URL=None, **KEYS):
    answers = iter([TEST_HOST, 'postgres', '5432'])
    import builtins
    real_getpass = ap.getpass.getpass
    builtins_input = builtins.input
    builtins.input = lambda p='': next(answers)
    ap.getpass.getpass = lambda p='': PW
    try:
        fresh_log()
        conn = ap.connection('test')
        calls = []
        with fake_processes(calls):
            HTTP_OUT.update(text='', rc=0)
            ap.http_gate(ap.keys(False), conn)
        e = http_env(calls) or {}
        got = ap.up.unquote(e.get('SOBRANIE_TEST_DB_URL', ''))   # пароль с не-ASCII кодируется в процентах
        ok('R1 адрес из диалога доходит до HTTP-прогона',
           got.startswith('postgresql://') and PW in got and TEST_HOST in got,
           'в окружении HTTP-прогона нет адреса владельца')
    except Exception as ex:   # регрессия: адрес не сохраняется в conn
        ok('R1 адрес из диалога доходит до HTTP-прогона', False, type(ex).__name__ + ': ' + str(ex))
    finally:
        builtins.input = builtins_input
        ap.getpass.getpass = real_getpass

# R2: адрес задан переменной
with env(SOBRANIE_TEST_DB_URL=TEST_URL, **KEYS):
    try:
        fresh_log()
        conn = ap.connection('test')
        calls = []
        with fake_processes(calls):
            ap.http_gate(ap.keys(False), conn)
        e = http_env(calls) or {}
        ok('R2 адрес из переменной передаётся без изменений', e.get('SOBRANIE_TEST_DB_URL') == TEST_URL,
           'адрес в HTTP-прогоне отличается')
    except Exception as ex:
        ok('R2 адрес из переменной передаётся без изменений', False, type(ex).__name__ + ': ' + str(ex))

# R3: пароль и адрес не выводятся
with env(SOBRANIE_TEST_DB_URL=TEST_URL, **KEYS):
    try:
        fresh_log()
        conn = ap.connection('test')
        calls = []
        HTTP_OUT.update(text=f'✓ подключение {TEST_URL}\nпароль {PW}\nИТОГО 1 / 1\n', rc=0)
        out = io.StringIO()
        with fake_processes(calls), contextlib.redirect_stdout(out):
            ap.http_gate(ap.keys(False), conn)
        shown = out.getvalue() + ap.LOG.getvalue()
        ok('R3 пароль и адрес не выводятся', PW not in shown and TEST_URL not in shown and '<скрыто>' in shown,
           'секрет попал в вывод или журнал')
    except Exception as ex:
        ok('R3 пароль и адрес не выводятся', False, type(ex).__name__ + ': ' + str(ex))

# R4: --http-only с --apply отказывает до подключения
with env(SOBRANIE_TEST_DB_URL=TEST_URL, **KEYS):
    code, calls, text = run_main(['--http-only', '--apply'])
    ok('R4 --http-only с --apply отказывает', code == 2 and not calls,
       f'код {code}, процессов {len(calls)}')

# R5: --http-only при невыполненном плане
with env(SOBRANIE_TEST_DB_URL=TEST_URL, **KEYS):
    partial = done_state()
    partial['снимок_024'] = False
    partial['pro_entitlements_таблица'] = False
    HTTP_OUT.update(text='', rc=0)
    code, calls, text = run_main(['--http-only'], state=partial)
    ok('R5 --http-only при невыполненном плане отказывает без HTTP-прогона',
       code == 2 and http_env(calls) is None and 'не выполнено: ' in text and 'миграция 024' in text and 'миграция 023' in text,
       f'код {code}, HTTP-прогон {"запущен" if http_env(calls) is not None else "не запущен"}; вывод: {text[-200:]}')

# R6: --http-only при выполненном плане: только HTTP-прогон
with env(SOBRANIE_TEST_DB_URL=TEST_URL, **KEYS):
    HTTP_OUT.update(text='ИТОГО 1 / 1\n', rc=0)
    code, calls, text = run_main(['--http-only'], state=done_state())
    cmds = [str(c[0][-1]) for c in calls]
    only_http = len(calls) == 1 and cmds[0].endswith('rls_http_test.py')
    ok('R6 --http-only запускает только HTTP-прогон (без миграций, резервных копий и локальной репетиции)',
       code == 0 and only_http and (http_env(calls) or {}).get('SOBRANIE_TEST_DB_URL') == TEST_URL,
       f'код {code}, запуски: {cmds}')

print(f'ИТОГО {sum(res.values())} / {len(res)}')
sys.exit(0 if all(res.values()) else 1)
