"""Общие настройки локального PostgreSQL для тестов (рабочая база не используется).
  • pg_bin(): каталог с initdb/pg_ctl/psql. Порядок: переменная PGBIN, затем /usr/lib/postgresql/18,17,16,15, затем PATH.
  • LOCALE: C.UTF-8, если локаль есть в системе; иначе C (с пометкой в выводе).
  • must(r, what): при ошибке команды показывает код, stdout и stderr, а не голый AssertionError.
  • Каталог данных создаётся с правами 0700 (initdb иначе отказывает).
"""
import os, shutil, subprocess, sys


def pg_bin():
    env = os.environ.get('PGBIN', '').strip()
    if env:
        if not os.path.isfile(os.path.join(env, 'initdb')):
            raise SystemExit(f'✗ PGBIN={env}: там нет initdb. Укажите каталог с bin-файлами PostgreSQL.')
        return env
    for v in ('18', '17', '16', '15'):
        p = f'/usr/lib/postgresql/{v}/bin'
        if os.path.isfile(os.path.join(p, 'initdb')):
            return p
    w = shutil.which('initdb')
    if w:
        return os.path.dirname(w)
    raise SystemExit('✗ Не найден PostgreSQL (initdb). Установите postgresql или задайте PGBIN=/путь/к/bin.')


def _locale():
    try:
        out = subprocess.run(['locale', '-a'], capture_output=True, text=True).stdout.lower()
    except OSError:
        out = ''
    if 'c.utf8' in out.replace('-', ''):
        return 'C.UTF-8'
    print('! локаль C.UTF-8 не найдена в системе, используется C', file=sys.stderr)
    return 'C'


LOCALE = _locale()


def as_pg(cmd):
    """Команда PostgreSQL: от root — через su postgres (initdb и pg_ctl от root запрещены); иначе напрямую."""
    if os.geteuid() == 0:
        return subprocess.run(['su', 'postgres', '-c', cmd], capture_output=True, text=True)
    return subprocess.run(cmd, shell=True, capture_output=True, text=True)


def describe(r):
    out = ((r.stdout or '') + (r.stderr or '')).strip()
    return f'код {r.returncode}: ' + (out[-700:] if out else '(нет вывода ни в stdout, ни в stderr)')


def must(r, what, server_log=None):
    """Проверка результата команды: при ошибке — код, вывод и (для pg_ctl) хвост журнала сервера."""
    if r.returncode != 0:
        msg = f'✗ {what}: {describe(r)}'
        if server_log and os.path.isfile(server_log):
            with open(server_log, encoding='utf-8', errors='replace') as f:
                tail = f.read().splitlines()[-12:]
            msg += '\n  журнал сервера ' + server_log + ':\n    ' + '\n    '.join(tail)
        raise SystemExit(msg)
    return r


def fresh_dir(path):
    """Новый уникальный каталог данных рядом с path (0700). Старые каталоги не трогаются:
    прежний подход удалял их молча и падал, если каталог принадлежал другому пользователю."""
    import tempfile, shutil
    d = tempfile.mkdtemp(prefix=os.path.basename(path.rstrip('/')) + '_', dir=os.path.dirname(path.rstrip('/')) or '/tmp')
    if os.geteuid() == 0:   # initdb и postgres работают от пользователя postgres: каталог должен принадлежать ему
        shutil.chown(d, 'postgres')
    return d
