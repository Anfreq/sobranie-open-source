#!/usr/bin/env python3
"""Проверка tools/build_db_url.py: строка подключения собирается из полей, пароль кодируется, скрипт её принимает.
Сети нет: psql подменяется заглушкой; проверяется, что до подключения всё проходит, а пароль нигде не печатается."""
import os, subprocess, sys, tempfile, urllib.parse as u
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from build_db_url import build_url

TEST = 'abcdefghijklmnopqrst'; HOST = 'aws-1-eu-west-1.pooler.supabase.com'; USER = 'postgres.' + TEST
HARD = 'ab[cd]ef@/#?%:+ x'   # пароль с символами, которые ломают строку без кодирования
PASS = FAIL = 0
def ok(cond, name):
    global PASS, FAIL
    if cond: PASS += 1; print('✓', name)
    else: FAIL += 1; print('✗', name)

url = build_url(HOST, USER, HARD)
p = u.urlsplit(url)
ok(p.hostname == HOST, 'A хост сохраняется при спецсимволах в пароле')
ok(u.unquote(p.password or '') == HARD, 'B пароль после разбора совпадает с исходным')
ok(u.unquote(p.username or '') == USER, 'C пользователь совпадает с исходным')
ok(p.port == 5432 and p.path == '/postgres', 'D порт и база по умолчанию')
for bad_host in ['', 'db.example.com/evil', 'h@x', 'h?x']:
    try: build_url(bad_host, USER, HARD); ok(False, f'E хост «{bad_host}» должен отклоняться')
    except ValueError: ok(True, f'E хост «{bad_host}» отклоняется')
try: build_url(HOST, USER, ''); ok(False, 'F пустой пароль должен отклоняться')
except ValueError: ok(True, 'F пустой пароль отклоняется')

# Скрипт принимает собранную строку через конвейер (как на ноутбуке), подключение доходит до psql-заглушки
with tempfile.TemporaryDirectory() as d:
    bindir = os.path.join(d, 'bin'); os.makedirs(bindir)
    mark = os.path.join(d, 'mark')
    stub = f'#!/bin/sh\necho psql >> "{mark}"\nexit 1\n'
    for t in ['psql', 'pg_dump', 'pg_restore', 'initdb', 'pg_ctl']:
        with open(os.path.join(bindir, t), 'w') as f: f.write(stub if t == 'psql' else f'#!/bin/sh\necho "pg_dump (PostgreSQL) 17.12"\nexit 0\n')
        os.chmod(os.path.join(bindir, t), 0o755)
    env = dict(os.environ, SOB_MODE='test', PGBIN=bindir, SOB_BACKUP_DIR=os.path.join(d, 'bk'))
    env.pop('SOB_DB_URL', None)
    r = subprocess.run(['bash', os.path.join(ROOT, 'tools', 'backup_and_verify.sh')], input=url + '\n', capture_output=True, text=True, env=env)
    out = r.stdout + r.stderr
    ok(os.path.exists(mark), 'G собранная строка доходит до подключения (через конвейер)')
    ok('не распознана' not in out and 'Traceback' not in out, 'H скрипт не ругается на строку и не падает с Traceback')
    ok(HARD not in out and HARD.replace('+', '') not in out and url not in out, 'I пароль и строка не печатаются')

# регрессия: сырая строка с квадратными скобками в пароле — прежняя ошибка
raw = f'postgresql://{USER}:ab[cd]ef@{HOST}:5432/postgres'
try: u.urlsplit(raw); ok(False, 'J сырая строка со скобками должна ломать разбор (воспроизведение ошибки)')
except ValueError: ok(True, 'J сырая строка со скобками ломает разбор (воспроизведена прежняя ошибка)')
print(f'ИТОГО {PASS} / {PASS + FAIL}')
sys.exit(1 if FAIL else 0)
