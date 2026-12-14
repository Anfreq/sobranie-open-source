"""Демо-данные для проверяющих Google Play (tools/seed_reviewer.sql).
Проверяем на изолированной базе: без подтверждения «это sobranie-test» не работает, не работает для неподтверждённой почты и для базы
с сотнями аккаунтов; создаёт только данные самого проверяющего (чужие не трогает); повторный запуск ничего не дублирует.
Запуск: python3 test/db_reviewer_seed.py"""
import os, sys
from pgstand import Stand
R = '00000000-0000-0000-0000-0000000000a1'; O = '00000000-0000-0000-0000-0000000000b2'
res = []
def ok(k, c, note=''):
    res.append(bool(c)); print(('✓ ' if c else '✗ ') + k + ((' — ' + str(note)[:300]) if note and not c else ''))
SEED = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools/seed_reviewer.sql'), encoding='utf-8').read()
with Stand(port='5533', name='seed_rev', extra=['026_meet_capacity_lock.sql', '027_otp_rate_limit.sql', '028_delete_me.sql', '029_reports_moderation.sql', '030_bug_reports.sql']) as st:
    st.must(f"insert into auth.users(id,email,email_confirmed_at) values ('{R}','reviewer@example.test',now()),('{O}','other@example.test',now());"
            f"insert into profiles(uid,name,nick) values ('{O}','Другой','other'); insert into prayers(uid,who,t) values ('{O}','Другой','молитва другого человека, её нельзя трогать');")
    pre = lambda email='reviewer@example.test', yes=True: (f"select set_config('sob.i_am_on_test_db','{'yes' if yes else 'no'}',false); select set_config('sob.reviewer_email','{email}',false);\n")
    r = st.run(pre(yes=False) + SEED); ok('без подтверждения «это sobranie-test» скрипт останавливается', r.returncode != 0 and 'sobranie-test' in r.stderr, r.stderr)
    r = st.run(pre(email='nobody@example.test') + SEED); ok('несуществующий аккаунт — остановка', r.returncode != 0, r.stderr)
    st.must(f"insert into auth.users(id,email) values ('00000000-0000-0000-0000-0000000000c3','unconfirmed@example.test');")
    r = st.run(pre(email='unconfirmed@example.test') + SEED); ok('неподтверждённая почта — остановка', r.returncode != 0, r.stderr)
    ok('при остановках ничего не создано', st.q(f"select count(*) from prayers where uid='{R}'") == '0')
    r = st.run(pre() + SEED); ok('создаёт демо-данные проверяющего', r.returncode == 0, r.stderr)
    cnt = lambda: st.q(f"select (select count(*) from prayers where uid='{R}')||'/'||(select count(*) from posts where uid='{R}')||'/'||(select count(*) from meets where uid='{R}')")
    ok('2 молитвы, 1 запись, 1 собрание', cnt() == '2/1/1', cnt())
    r = st.run(pre() + SEED); ok('повторный запуск ничего не дублирует', r.returncode == 0 and cnt() == '2/1/1', cnt())
    ok('чужие данные не тронуты', st.q(f"select count(*) from prayers where uid='{O}'") == '1' and st.q(f"select name from profiles where uid='{O}'") == 'Другой')
    ok('в данных нет настоящих людей: имена и тексты помечены как демо', st.q(f"select bool_and(t ilike 'Демо%') from prayers where uid='{R}'") == 't')
    st.must("insert into auth.users(id,email,email_confirmed_at) select gen_random_uuid(), 'u'||g||'@example.test', now() from generate_series(1,250) g;")
    r = st.run(pre() + SEED); ok('база с сотнями аккаунтов (похоже на рабочую) — остановка', r.returncode != 0 and 'рабочую' in r.stderr, r.stderr)
print(f'\nИТОГО {sum(res)} / {len(res)}'); sys.exit(0 if all(res) else 1)
