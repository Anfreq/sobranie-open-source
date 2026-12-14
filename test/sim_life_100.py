"""Следующий этап симулятора: 100 жителей, 3 виртуальных дня, ТОЛЬКО изолированный локальный PostgreSQL
(миграции 001–024 + 026). Внешней нагрузки нет: ни сети, ни Supabase, ни Netlify.
Проверки: PASS (все правила после каждого действия), большинство жителей действовали, нарушители отклонены,
одобрения ведущих есть, статистика для Quality Center сохранена.
Запуск: python3 test/sim_life_100.py   (≈2–4 мин)"""
import json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pgstand import Stand
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATS = os.path.join(ROOT, 'test', '.quality', 'sim_life_100.json')
res = []
def ok(k, c, note=''): res.append(bool(c)); print(('✓ ' if c else '✗ ') + k + (('  — ' + str(note)[:400]) if note and not c else ''))
with Stand('5479', 'simlife100', extra=['026_meet_capacity_lock.sql']):
    r = subprocess.run(['node', os.path.join(ROOT, 'tools/simulator/life.mjs'), '--port', '5479', '--db', 'simlife100',
                        '--seed', '11', '--days', '3', '--residents', '100', '--stats-out', STATS],
                       capture_output=True, text=True, env={**os.environ, 'TZ': 'America/New_York'}, timeout=1500)
line = [l for l in r.stdout.splitlines() if l.startswith('{')]
if not line:
    print('✗ симулятор не выдал итог:', (r.stdout + r.stderr)[-500:]); print('ИТОГО 0 / 1'); sys.exit(1)
out = json.loads(line[-1]); st = json.load(open(STATS, encoding='utf-8'))
c = out['counts']; did = lambda pref: sum(v for k, v in c.items() if k.startswith(pref))
ok('100 жителей, 3 виртуальных дня: PASS', r.returncode == 0 and out['verdict'] == 'PASS', json.dumps(out['first_problem'], ensure_ascii=False))
ok('действовали не меньше 80 жителей из 100', len(st['per_resident']) >= 80, len(st['per_resident']))
ok('ведущие одобряли заявки (≥ 20)', did('approve:ok') + did('double_approve:ok') >= 20, c)
intr = {k: v for k, v in c.items() if k.split(':')[0] in ('peek_invite', 'self_approve', 'join_invite_uninvited', 'read_foreign_reqs', 'edit_foreign_meet', 'read_foreign_dm', 'write_foreign_dm')}
ok('нарушители пробовали обходы, все отклонены', intr and all(k.endswith(':denied') or k.endswith(':skip') for k in intr), intr)
ok('статистика для Quality Center: 100 жителей, виртуальное время, время прогона', st['residents'] == 100 and st['virtual_from'] < st['virtual_to'] and st['real_seconds'] > 0)
print(f"   действий {out['actions']}, реальное время {st['real_seconds']} с, дубли сообщений при повторе: {st['dm_duplicates_on_retry']}")
print(f'ИТОГО {sum(res)} / {len(res)}'); sys.exit(0 if res and all(res) else 1)
