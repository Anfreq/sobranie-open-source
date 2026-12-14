"""Регрессия: e2e_backend.DB должен останавливать именно тот каталог, в котором запущен кластер.
Раньше self.data присваивался до pgenv.fresh_dir, и stop() гасил фиксированный путь (кластер оставался
работать на порту и ломал следующий прогон). Тест падает на старом коде и проходит после исправления."""
import glob, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import e2e_backend as E
import pgenv

res = {}
def ok(k, cond, note=''):
    res[k] = bool(cond)
    print(('✓ ' if cond else '✗ ') + k + ('' if cond else f'  — {note}'))

db = E.DB(port='5495')
try:
    ok('R1 каталог кластера — свежий, а не фиксированный /tmp/sob_e2e_pg', db.data != '/tmp/sob_e2e_pg', db.data)
    ok('R2 initdb создал каталог, на который указывает db.data', os.path.exists(os.path.join(db.data, 'PG_VERSION')), db.data)
    db.stop()
    running = []
    for d in glob.glob('/tmp/sob_e2e_pg_*'):   # все реальные каталоги кластеров этого теста
        if subprocess.run([f'{pgenv.pg_bin()}/pg_ctl', '-D', d, 'status'], capture_output=True).returncode == 0:
            running.append(d)
    ok('R3 после stop() ни один кластер не работает', not running, running)
finally:
    for d in glob.glob('/tmp/sob_e2e_pg_*'):   # страховка: не оставлять кластер работать после проверки
        subprocess.run([f'{pgenv.pg_bin()}/pg_ctl', '-D', d, '-m', 'immediate', 'stop'], capture_output=True)
n = sum(res.values())
print(f'ИТОГО {n} / {len(res)}')
sys.exit(0 if n == len(res) else 1)
