"""Самопроверка tools/apply_migration.py без сети: защита проекта, поиск проверенной копии, отказ без копии."""
import os, sys, tempfile, time, shutil
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import apply_plan as ap, apply_migration as am
res = []
def t(n, c): res.append(bool(c)); print(('✓ ' if c else '✗ ') + n)

def rejected(conn):
    try: ap.guard(conn, 'test'); return False
    except ap.Stop: return True
base = {'port': '5432', 'db': 'postgres', 'password': 'x'}
t('рабочая база отклоняется', rejected({**base, 'host': 'db.zyxwvutsrqponmlkjihg.supabase.co', 'user': 'postgres'}))
t('чужой проект отклоняется', rejected({**base, 'host': 'db.otherproject123.supabase.co', 'user': 'postgres'}))
t('пулер с чужим пользователем отклоняется', rejected({**base, 'host': 'aws-0-eu.pooler.supabase.com', 'user': 'postgres.zyxwvutsrqponmlkjihg'}))
t('sobranie-test принимается', not rejected({**base, 'host': 'db.abcdefghijklmnopqrst.supabase.co', 'user': 'postgres'}))

d = tempfile.mkdtemp(); os.environ['SOB_BACKUP_DIR'] = d
try:
    t('нет копий → None', am.recent_backup() is None)
    os.makedirs(f'{d}/a'); open(f'{d}/a/VERIFY.txt', 'w').write('result=FAIL\n')
    t('копия с FAIL не считается', am.recent_backup() is None)
    os.makedirs(f'{d}/b'); open(f'{d}/b/VERIFY.txt', 'w').write('result=ok\n')
    old = time.time() - 30 * 3600; os.utime(f'{d}/b/VERIFY.txt', (old, old))
    bk = am.recent_backup()
    t('старая копия найдена, но возраст > 24 ч (сценарий откажет)', bk and bk[1] > am.BACKUP_MAX_AGE_H)
    os.makedirs(f'{d}/c'); open(f'{d}/c/VERIFY.txt', 'w').write('result=ok\n')
    bk = am.recent_backup()
    t('свежая проверенная копия выбрана', bk and bk[0].endswith('/c') and bk[1] < 1)
finally:
    shutil.rmtree(d)
t('026 не упоминает объекты 025', 'grant_creator_pro' not in open(os.path.join(ROOT, am.MIGRATIONS['026']['file']), encoding='utf-8').read())
t('027 требует 026 и имеет файл отката', am.MIGRATIONS['027']['requires'] == ['026'] and os.path.exists(os.path.join(ROOT, am.MIGRATIONS['027']['rollback'])))
t('027 не упоминает объекты 025', 'grant_creator_pro' not in open(os.path.join(ROOT, am.MIGRATIONS['027']['file']), encoding='utf-8').read())
t('неизвестный номер миграции не принимается', am.main(['x', '025']) == 1)
print(f'ИТОГО {sum(res)} / {len(res)}'); sys.exit(0 if all(res) else 1)
