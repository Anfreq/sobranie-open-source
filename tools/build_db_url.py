#!/usr/bin/env python3
"""Собирает строку подключения Supabase из отдельных полей. Пароль вводится скрыто и кодируется,
поэтому скобки, @, / и другие символы в пароле не ломают строку (см. test/build_url_test.py).

Печатает строку ТОЛЬКО в stdout — для конвейера в tools/backup_and_verify.sh. Подсказки и ошибки — в stderr.
Использование (на ноутбуке, из папки проекта):
  python3 tools/build_db_url.py | SOB_MODE=test PGBIN=/usr/lib/postgresql/17/bin bash tools/backup_and_verify.sh
"""
import getpass, sys, urllib.parse as u

def build_url(host, user, password, port='5432', db='postgres'):
    """Строка postgresql://… с закодированными пользователем, паролем и базой. Бросает ValueError при плохих полях."""
    for name, value in (('хост', host), ('пользователь', user), ('база', db)):
        if not value or any(c in value for c in ' \t\r\n/@?#[]'):
            raise ValueError(f'поле «{name}»: пусто или содержит недопустимые символы')
    if not password:
        raise ValueError('пустой пароль')
    port = int(port)
    if not 0 < port < 65536:
        raise ValueError('порт вне диапазона')
    return (f"postgresql://{u.quote(user, safe='')}:{u.quote(password, safe='')}"
            f"@{host}:{port}/{u.quote(db, safe='')}")

def _ask(prompt):
    sys.stderr.write(prompt); sys.stderr.flush()
    return sys.stdin.readline().strip()

if __name__ == '__main__':
    try:
        host = _ask('Хост Session pooler (например aws-1-eu-west-1.pooler.supabase.com): ')
        user = _ask('Пользователь (postgres.<ref> из строки подключения): ')
        port = _ask('Порт [5432]: ') or '5432'
        password = getpass.getpass('Пароль (ввод скрыт): ', stream=sys.stderr)
        sys.stdout.write(build_url(host, user, password, port) + '\n')
    except ValueError as e:
        sys.stderr.write(f'✗ {e}\n'); sys.exit(1)
