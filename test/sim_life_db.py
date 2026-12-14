"""SOBRANIE Simulator «Жизнь» на настоящей схеме базы (изолированный PostgreSQL, миграции 001–024 + 026).

1. 20 жителей, 7 виртуальных дней, зерно 7 → PASS: все правила держатся после каждого действия,
   все попытки нарушителей отклонены базой.
2. Повторяемость: тот же прогон на новом стенде даёт тот же журнал (счётчики действий и исходов).
3. Мутационная проверка: стенд БЕЗ миграции 026 → симулятор обязан найти ошибку, сохранить сценарий в файл,
   и повтор из файла на новом стенде воспроизводит ту же первую ошибку.
Телефон «ведущего в поездке» — America/New_York (TZ процесса), серия живёт в Europe/Berlin.

Запуск: python3 test/sim_life_db.py            (≈1–2 мин)
        python3 test/sim_life_db.py --replay <файл>   — повтор сохранённого сбоя на текущих миграциях
"""
import json, os, subprocess, sys, tempfile, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pgstand import Stand

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIFE = os.path.join(ROOT, 'tools', 'simulator', 'life.mjs')
res = []
def ok(k, c, note=''):
    res.append(bool(c)); print(('✓ ' if c else '✗ ') + k + (('  — ' + str(note)[:400]) if note and not c else ''))

def life(port, db, *args):
    r = subprocess.run(['node', LIFE, '--port', port, '--db', db, *args], capture_output=True, text=True,
                       env={**os.environ, 'TZ': 'America/New_York'}, timeout=900)
    line = [l for l in r.stdout.splitlines() if l.startswith('{')]
    if not line:
        raise SystemExit('симулятор не выдал итог: ' + (r.stdout + r.stderr)[-600:])
    return r.returncode, json.loads(line[-1])

if '--replay' in sys.argv:
    f = sys.argv[sys.argv.index('--replay') + 1]
    with Stand('5475', 'simreplay', extra=['026_meet_capacity_lock.sql']) as st:
        rc, out = life('5475', 'simreplay', '--replay', f)
    print(json.dumps(out, ensure_ascii=False, indent=1)); sys.exit(rc)

with Stand('5472', 'simlife', extra=['026_meet_capacity_lock.sql']) as st:
    rc, a = life('5472', 'simlife', '--seed', '7', '--days', '7', '--stats-out', os.path.join(ROOT, 'test', '.quality', 'sim_life.json'))
    c = a['counts']
    print('   действия и исходы:', json.dumps(dict(sorted(c.items())), ensure_ascii=False))
    ok('20 жителей, 7 виртуальных дней: PASS (правила держатся после каждого действия)', rc == 0 and a['verdict'] == 'PASS',
       json.dumps(a['first_problem'], ensure_ascii=False))
    ok('прогон содержательный: больше 150 действий', a['actions'] > 150, a['actions'])
    did = lambda pref: sum(v for k, v in c.items() if k.startswith(pref))
    ok('ведущие создают собрания и регулярно одобряют заявки (не меньше 10 одобрений)', did('create_meet:ok') > 0 and did('approve:ok') + did('double_approve:ok') >= 10, c)
    ok('общение: подписки, личные сообщения, чаты собраний, молитвы и поддержка', all(did(k + ':ok') > 0 for k in ('follow', 'dm', 'meet_chat', 'pray', 'support_prayer')), c)
    ok('база отклоняла личные сообщения по правилам приватности или блокировкам', did('dm:denied') > 0, c)
    ok('сбои сети: повтор записи и обрыв до фиксации проверены', did('join_retry:') > 0 and did('lost_commit_retry:ok') > 0, c)
    ok('одновременные действия: гонка за последнее место и двойное одобрение', did('race_last_seat:ok') > 0 and did('double_approve:') > 0, c)
    ok('ведущий в поездке создал серию (время по Берлину при телефоне в Нью-Йорке)', did('create_series:ok') > 0, c)
    ok('участники записываются и выходят', did('join:ok') > 0 and did('leave:ok') > 0, c)
    ok('база отклоняла запись сверх вместимости или в закрытые собрания', did('join_full:denied') + did('join:denied') > 0, c)
    intr = {k: v for k, v in c.items() if k.split(':')[0] in ('peek_invite', 'self_approve', 'join_invite_uninvited', 'read_foreign_reqs', 'edit_foreign_meet', 'read_foreign_dm', 'write_foreign_dm')}
    ok('нарушители пробовали обходы, все отклонены', intr and all(k.endswith(':denied') or k.endswith(':skip') for k in intr), intr)
    ok('перенос заявки ведущим отклонён базой (026)', did('move_request:ok') == 0, c)

with Stand('5473', 'simlife2', extra=['026_meet_capacity_lock.sql']) as st:
    rc2, b = life('5473', 'simlife2', '--seed', '7', '--days', '7')
    ok('тот же зерно на новом стенде → тот же журнал', rc2 == rc and b['counts'] == a['counts'] and b['actions'] == a['actions'])

save = tempfile.mkdtemp(prefix='sim_failures_')
try:
    with Stand('5474', 'simmut') as st:    # без 026: перенос заявок разрешён
        rcm, m = life('5474', 'simmut', '--seed', '7', '--days', '7', '--save-dir', save)
    ok('без миграции 026 симулятор находит ошибку (FAIL)', rcm == 1 and m['verdict'] == 'FAIL', m['verdict'])
    fp = json.dumps(m['first_problem'], ensure_ascii=False)
    ok('найденная ошибка — перенос заявки или нарушение вместимости', 'перенос' in fp or 'вместимость' in fp or 'идут' in fp, fp)
    saved = m.get('saved')
    ok('сценарий ошибки сохранён в файл с командой повтора', bool(saved) and os.path.exists(saved) and 'replay' in json.load(open(saved, encoding='utf-8')), saved)
    if saved and os.path.exists(saved):
        data = json.load(open(saved, encoding='utf-8'))
        ok('в файле: зерно, дни, журнал до ошибки, первая ошибка', data['seed'] == 7 and data['days'] == 7 and data['log_until_problem'] and data['first_problem'])
        blob = json.dumps(data, ensure_ascii=False)
        ok('в файле нет секретов (ключей, паролей)', not any(x in blob for x in ('eyJ', 'service_role', 'password', 'PGPASSWORD')))
        with Stand('5476', 'simmut2') as st:
            rcr, rp = life('5476', 'simmut2', '--replay', saved)
        ok('повтор из файла на новом стенде воспроизводит ту же первую ошибку',
           rcr == 1 and json.dumps(rp['first_problem'], ensure_ascii=False) == fp, json.dumps(rp['first_problem'], ensure_ascii=False))
    # вторая мутация: участнику разрешили править свою заявку (дыра в RLS) — нарушители обязаны её найти
    with Stand('5480', 'simmut3', extra=['026_meet_capacity_lock.sql']) as st:
        st.q("create policy r_upd_self on public.meet_reqs for update using (uid = auth.uid());")
        rc3, m3 = life('5480', 'simmut3', '--seed', '7', '--days', '7')
    fp3 = json.dumps(m3['first_problem'], ensure_ascii=False)
    ok('дыра «участник одобряет себя сам» найдена симулятором', rc3 == 1 and 'сам себя одобрил' in fp3, fp3)
finally:
    shutil.rmtree(save, ignore_errors=True)

print(f'ИТОГО {sum(res)} / {len(res)}')
sys.exit(0 if res and all(res) else 1)
