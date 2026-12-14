"""Обход серверных ограничений прямыми запросами к API (роли anon/authenticated): повышение прав, подмена автора,
чтение закрытого, вызов служебных функций, обход блокировок/банов/очереди файлов, варианты почты при регистрации.
Изолированный PostgreSQL (/tmp) с имитацией прав Supabase по умолчанию. Рабочая база и sobranie-test не затрагиваются.
Запуск: python3 test/db_bypass_direct_api.py"""
import sys
from pgstand import Stand
A, B, C, M, T, X, CR = ('00000000-0000-0000-0000-0000000000%s' % x for x in ('a1', 'b2', 'c3', 'd4', 'e5', 'f6', '07'))
res = []
def ok(k, c, note=''):
    res.append(bool(c)); print(('✓ ' if c else '✗ ') + k + ((' — ' + str(note)[:300]) if note and not c else ''))
CH = ['../test/sql/supabase_default_privs.sql', '026_meet_capacity_lock.sql', '027_otp_rate_limit.sql', '028_delete_me.sql', '029_reports_moderation.sql', '030_bug_reports.sql', '031_blocks_bans_purge.sql']
with Stand(port='5537', name='bypass', extra=CH) as st:
    st.users([A, B, C, M, T, X, CR])
    st.must(f"""
    insert into profiles(uid,name,nick) values ('{A}','Анна','anna'),('{B}','Борис','boris'),('{C}','Вера','vera'),('{M}','Мод','mod'),('{T}','Тим','tim'),('{X}','Икс','xray');
    insert into app_admins(uid) values ('{CR}');
    insert into app_moderators(uid,perms) values ('{M}','{{reports}}');
    insert into prayers(uid,who,t) values ('{A}','Анна','молитва Анны');
    insert into posts(uid,t) values ('{A}','пост Анны');
    insert into quizzes(id,uid,title,data) values ('qa','{A}','Викторина Анны','{{}}');
    insert into reports(uid,kind,ref,who,what) values ('{A}','post','1','Анна','жалоба Анны');
    """, 'данные')
    # заметка: у user_sanctions и reports колонки зависят от версии — читаем из самой базы
    def attack(uid, sql):
        """True — запрос ОТКЛОНЁН (ошибка) или ничего не изменил; False — прошёл."""
        r = st.as_user(uid, f"with x as ({sql} returning 1) select count(*) from x;") if sql.lower().lstrip().startswith(('insert', 'update', 'delete')) else st.as_user(uid, sql)
        if r.returncode != 0: return True
        return r.stdout.strip().split('\n')[-1] in ('0', '')
    def anon(sql): return st.run(f"begin; set local role anon; {sql}; commit;")
    def anon_denied(sql):
        r = anon(sql); return r.returncode != 0 or r.stdout.strip().split('\n')[-1] in ('0', '', 'f')

    # --- 1. повышение прав
    ok('B не может добавить себя в модераторы', attack(B, f"insert into app_moderators(uid,perms) values ('{B}','{{reports}}')"))
    ok('B не может добавить себя в админы', attack(B, f"insert into app_admins(uid) values ('{B}')"))
    ok('B не может изменить права модератора M', attack(B, f"update app_moderators set perms='{{roles,churches,reports}}' where uid='{M}'"))
    ok('модератор M не может сделать себя админом', attack(M, f"insert into app_admins(uid) values ('{M}')"))
    ok('B не может выдать себе/другому санкцию напрямую', attack(B, f"insert into user_sanctions(uid,kind,until) values ('{A}','suspend',now()+interval '9 days')"))
    ok('B не может подделать санкцию под ban', attack(B, f"insert into user_sanctions(uid,kind,until) values ('{A}','ban','infinity')"))
    st.must(f"insert into user_sanctions(uid,kind,until) values ('{X}','suspend',now()+interval '3 days');", 'санкция X')
    ok('X не может снять с себя санкцию (delete)', attack(X, f"delete from user_sanctions where uid='{X}'"))
    ok('X не может сократить санкцию (update)', attack(X, f"update user_sanctions set until=now() where uid='{X}'"))
    ok('модератор M не может снять санкцию напрямую (только через mod_unsuspend)', attack(M, f"delete from user_sanctions where uid='{X}'"))
    # --- 2. чужие данные и подмена автора
    ok('B не может закрыть/изменить чужую жалобу', attack(B, "update reports set what='x' where uid='%s'" % A))
    ok('B не может удалить чужую жалобу', attack(B, "delete from reports where uid='%s'" % A))
    ok('B не читает чужую жалобу', st.as_user(B, "select count(*) from reports;").stdout.strip().split('\n')[-1] == '0')
    ok('B не может создать жалобу от имени A', attack(B, f"insert into reports(uid,kind,ref,who,what) values ('{A}','post','1','Анна','x')"))
    ok('B не может опубликовать пост от имени A', attack(B, f"insert into posts(uid,t) values ('{A}','подделка')"))
    ok('B не может написать молитву от имени A', attack(B, f"insert into prayers(uid,who,t) values ('{A}','Анна','подделка')"))
    ok('B не может изменить чужой пост', attack(B, f"update posts set t='взлом' where uid='{A}'") )
    ok('B не может удалить чужую молитву', attack(B, f"delete from prayers where t like '%Анны%'"))
    ok('B не может удалить чужую викторину', attack(B, "delete from quizzes where id='qa'"))
    ok('B не может изменить чужую викторину', attack(B, "update quizzes set title='взлом' where id='qa'"))
    st.must("insert into quizzes(id,uid,title,data) values ('qb','%s','Викторина Бориса','{}');" % B, 'викторина B')
    ok('B не может передать свою викторину A (смена владельца)', attack(B, f"update quizzes set uid='{A}' where id='qb'"))
    ok('B не может присвоить чужой пост себе (смена uid)', attack(B, f"update posts set uid='{B}' where uid='{A}'"))
    ok('B не может изменить чужой профиль', attack(B, f"update profiles set name='взлом' where uid='{A}'"))
    ok('B не может удалить чужой профиль', attack(B, f"delete from profiles where uid='{A}'"))
    ok('B не может заблокировать от имени A (подмена blocker)', attack(B, f"insert into blocks(uid,blocked) values ('{A}','{C}')"))
    ok('B не может снять блокировку A→C', attack(B, f"delete from blocks where uid='{A}'"))
    ok('B не может создать уведомление для A', attack(B, f"insert into notifications(uid,kind,title) values ('{A}','x','фишинг')"))
    # --- 3. служебные таблицы и функции
    for t in ('sob_private.ban_hashes', 'sob_private.ban_pepper', 'sob_private.storage_purge', 'sob_private.otp_rate'):
        ok(f'authenticated не читает {t}', st.as_user(B, f"select count(*) from {t};").returncode != 0)
        ok(f'anon не читает {t}', anon(f"select count(*) from {t}").returncode != 0)
        ok(f'authenticated не пишет в {t}', st.as_user(B, f"delete from {t};").returncode != 0)
    for fn, args in (('purge_claim', '10'), ('purge_done', "array[1]::bigint[]"), ('purge_fail', "1,'x'"), ('purge_stats', '')):
        ok(f'{fn}: authenticated отказ', st.as_user(B, f"select public.{fn}({args});").returncode != 0)
        ok(f'{fn}: anon отказ', anon(f"select public.{fn}({args})").returncode != 0)
    ok('mod_decide_report: обычный пользователь — отказ', st.as_user(B, "select public.mod_decide_report(1,'ban','x');").returncode != 0)
    ok('mod_unsuspend: обычный пользователь — отказ', st.as_user(B, f"select public.mod_unsuspend('{X}','x');").returncode != 0)
    ok('mod_lift_email: обычный пользователь — отказ', st.as_user(B, "select public.mod_lift_email('a@b.de');").returncode != 0)
    ok('mod_lift_email: модератор (не создатель) — отказ', st.as_user(M, "select public.mod_lift_email('a@b.de');").returncode != 0)
    ok('mod_close_bug: обычный пользователь — отказ', st.as_user(B, "select public.mod_close_bug(1,'x');").returncode != 0)
    ok('delete_me: гость — отказ', anon("select public.delete_me()").returncode != 0)
    ok('submit_bug_report: гость — отказ', anon("select public.submit_bug_report('текст ошибки','{}')").returncode != 0)
    ok('гость не читает bug_reports', anon_denied("select count(*) from bug_reports"))
    ok('B не читает bug_reports', st.as_user(B, "select count(*) from bug_reports;").stdout.strip().split('\n')[-1] == '0')
    # --- 4. утечка «кто кого заблокировал» через служебные функции
    st.must(f"insert into blocks(uid,blocked) values ('{A}','{C}');", 'A блокирует C')
    ok('посторонний B не может узнать, что A заблокировал C (blocked_either)', st.as_user(B, f"select sob_private.blocked_either('{A}','{C}');").stdout.strip().split('\n')[-1] != 't')
    ok('сам A видит блокировку для своих политик', st.as_user(A, f"select sob_private.blocked_either('{A}','{C}');").stdout.strip().split('\n')[-1] == 't')
    ok('гость не может узнать блокировку', anon(f"select sob_private.blocked_either('{A}','{C}')").stdout.strip().split('\n')[-1] != 't')
    ok('B не читает таблицу blocks чужих', st.as_user(B, "select count(*) from blocks;").stdout.strip().split('\n')[-1] == '0')
    # --- 5. ограниченный пользователь не публикует ничего (ни ban, ни suspend)
    st.must(f"insert into user_sanctions(uid,kind,until) values ('{T}','ban','infinity');", 'бан T')
    ugc = {
      'prayers': f"insert into prayers(uid,who,t) values ('{T}','Тим','x')", 'posts': f"insert into posts(uid,t) values ('{T}','x')",
      'meets': f"insert into meets(uid,t,lat,lng,starts_at) values ('{T}','x',54.3,10.1,now()+interval '1 day')",
      'quizzes': f"insert into quizzes(id,uid,title,data) values ('qt','{T}','x','{{}}')",
      'prayer_support': f"insert into prayer_support(prayer_id,who,t) select id,'Тим','x' from prayers limit 1",
      'meet_reqs': f"insert into meet_reqs(meet_id,name) select id,'Тим' from meets limit 1",
      'reports': f"insert into reports(kind,ref,who,what) values ('post','1','Тим','спам-жалоба')",
      'quiz_results': f"insert into quiz_results(quiz_id,score,total) values ('qa',1,1)",
    }
    st.must(f"insert into meets(uid,t,lat,lng,starts_at) values ('{A}','собрание',54.3,10.1,now()+interval '1 day');", 'собрание для заявки')
    ALLOWED = ('reports', 'quiz_results')   # по замыслу: жалоба — часть безопасности, результат виден только владельцу
    for k, q in ugc.items():
        r = st.as_user(T, q + ';')
        if k in ALLOWED:
            ok(f'забаненный T может писать в {k} (так задумано)', r.returncode == 0, r.stderr.strip()[-160:]); continue
        ok(f'забаненный T не может писать в {k} (причина — санкция)', r.returncode != 0 and 'suspended' in r.stderr, 'прошло' if r.returncode == 0 else r.stderr.strip()[-160:])
    ok('забаненный T всё же может удалить аккаунт (право на удаление)', st.as_user(T, "select public.delete_me();").returncode == 0)
    ok('после удаления забаненного T повторная регистрация его почты запрещена', st.run("insert into auth.users(id,email) values ('00000000-0000-0000-0000-0000000000aa','0000e5@x.de');").returncode != 0)
    # --- 6. варианты почты при регистрации после бана
    def reg(email, n):
        return st.run(f"insert into auth.users(id,email) values ('00000000-0000-0000-0000-{n:012d}', '{email}');").returncode
    st.must("insert into auth.users(id,email) values ('00000000-0000-0000-0000-0000000000b0','Jane.Doe+spam@Gmail.com'); insert into user_sanctions(uid,kind,until) values ('00000000-0000-0000-0000-0000000000b0','ban','infinity');", 'бан Jane')
    ok('Jane (в бане) удаляет аккаунт через delete_me', st.as_user('00000000-0000-0000-0000-0000000000b0', 'select public.delete_me();').returncode == 0)
    for i, (e, expect_block) in enumerate([('jane.doe@gmail.com', True), ('JANE.DOE@GMAIL.COM', True), ('janedoe@gmail.com', True), ('j.a.n.e.d.o.e+other@gmail.com', True), ('janedoe@googlemail.com', True), (' janedoe@gmail.com ', True),
                                       ('jane.doe@gmail.com.evil.de', False), ('janedoe@yahoo.com', False), ('jane@gmail.com', False)]):
        rc = reg(e, 100 + i)
        ok(f'почта «{e}»: ' + ('регистрация запрещена (обход закрыт)' if expect_block else 'регистрация разрешена (нет лишней блокировки)'), (rc != 0) == expect_block)
    st.must("insert into auth.users(id,email) values ('00000000-0000-0000-0000-0000000000b1','anna.k@x.de'); insert into user_sanctions(uid,kind,until) values ('00000000-0000-0000-0000-0000000000b1','ban','infinity');", 'бан anna.k')
    ok('anna.k (в бане) удаляет аккаунт через delete_me', st.as_user('00000000-0000-0000-0000-0000000000b1', 'select public.delete_me();').returncode == 0)
    ok('не-Gmail: точки значимы — annak@x.de не блокируется баном anna.k@x.de', reg('annak@x.de', 200) == 0)
    ok('не-Gmail: +тег снимается — anna.k+z@x.de блокируется', reg('anna.k+z@x.de', 201) != 0)
    ok('регистрация без почты (телефон/вход через провайдера без e-mail) не ломается триггером', st.run("insert into auth.users(id,email) values ('00000000-0000-0000-0000-000000000300', null);").returncode == 0)
    ok('в хеш-таблице нет открытых адресов', st.q("select count(*) from sob_private.ban_hashes where h ~ '@'").strip().split('\n')[-1] == '0')
    ok('хеши — hex 64 символа', st.q("select bool_and(h ~ '^[0-9a-f]{64}$') from sob_private.ban_hashes").strip().split('\n')[-1] == 't')
print('\nИТОГО %d / %d' % (sum(res), len(res))); sys.exit(0 if all(res) else 1)
