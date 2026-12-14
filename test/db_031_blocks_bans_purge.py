"""Миграция 031: серверные блокировки (RLS), защита от обхода ограничений повторной регистрацией, очередь удаления файлов.
Изолированный PostgreSQL (/tmp), рабочая база не затрагивается. Запуск: python3 test/db_031_blocks_bans_purge.py"""
import sys
from pgstand import Stand
A, B, C, M, T, U, CR = ('00000000-0000-0000-0000-0000000000%s' % x for x in ('a1', 'b2', 'c3', 'd4', 'e5', 'f6', '07'))
V = '00000000-0000-0000-0000-000000000008'   # ограничение, выданное до миграции 031 (хеша нет)
res = []
def ok(k, c, note=''):
    res.append(bool(c)); print(('✓ ' if c else '✗ ') + k + ((' — ' + str(note)[:300]) if note and not c else ''))
EXTRA = ['026_meet_capacity_lock.sql', '027_otp_rate_limit.sql', '028_delete_me.sql', '029_reports_moderation.sql', '030_bug_reports.sql', '031_blocks_bans_purge.sql']
with Stand(port='5534', name='blk031', extra=EXTRA) as st:
    st.users([A, B, C, M, T, U, CR, V])
    st.must(f"""
    update auth.users set email='John.Smith@Gmail.com' where id='{T}';
    insert into profiles(uid,name,nick) values ('{A}','Анна','anna'),('{B}','Борис','boris'),('{C}','Вера','vera'),('{M}','Мод','mod'),('{T}','Тимур','timur'),('{U}','Ульяна','ulya'),('{CR}','Создатель','cre');
    insert into app_admins(uid) values ('{CR}');
    insert into app_moderators(uid,perms) values ('{M}','{{reports}}');
    insert into prayers(uid,who,t) values ('{A}','Анна','молитва Анны'),('{B}','Борис','молитва Бориса'),('{C}','Вера','молитва Веры');
    insert into posts(uid,t) values ('{A}','пост Анны'),('{B}','пост Бориса'),('{C}','пост Веры');
    insert into quizzes(id,uid,title,data) values ('qa','{A}','Викторина Анны','{{}}'),('qb','{B}','Викторина Бориса','{{}}');
    insert into meets(uid,t,lat,lng,starts_at) values ('{A}','собрание Анны',54.3,10.1,now()+interval '1 day'),('{B}','собрание Бориса',54.3,10.1,now()+interval '1 day'),('{C}','собрание Веры',54.3,10.1,now()+interval '1 day');
    """, 'данные')
    cnt = lambda uid, sql: (st.as_user(uid, sql).stdout.strip().split('\n') or [''])[-1]
    NAME = {A: 'Анн', B: 'Борис', C: 'Вер'}   # uid в молитвах скрыт колоночными правами (003): ищем по тексту
    COL = {'prayers': 't', 'posts': 't', 'meets': 't', 'quizzes': 'title'}
    seen = lambda uid, tbl, owner: cnt(uid, f"select count(*) from {tbl} where {COL[tbl]} like '%{NAME[owner]}%';")
    tbls = [('prayers', 'молитвы'), ('posts', 'публикации'), ('meets', 'собрания'), ('quizzes', 'викторины')]

    # --- до блокировки всё видно
    ok('до блокировки: B видит молитву, публикацию, собрание и викторину A', all(seen(B, t, A) == '1' for t, _ in tbls))
    # --- A блокирует B
    r = st.as_user(A, f"insert into blocks(blocked) values ('{B}');"); ok('A блокирует B', r.returncode == 0, r.stderr)
    for t, n in tbls:
        ok(f'RLS: B не видит {n} A', seen(B, t, A) == '0')
        ok(f'RLS: A не видит {n} B (блокировка двусторонняя для содержимого)', seen(A, t, B) == '0')
        ok(f'RLS: третий пользователь C видит {n} обоих', seen(C, t, A) == '1' and seen(C, t, B) == '1')
        ok(f'свои {n} видны владельцу', seen(A, t, A) == '1' and seen(B, t, B) == '1')
    ok('модератор (reports) видит скрытое: нужно для разбора жалоб', seen(M, 'prayers', A) == '1' and seen(M, 'prayers', B) == '1')
    r = st.run("begin; set local role anon; select count(*) from prayers where t like '%Анн%'; commit;")
    ok('гость видит молитву A (блокировка касается только пары)', r.stdout.strip().split('\n')[-1] == '1', r.stderr)
    ok('B не может узнать о блокировке из таблицы blocks', cnt(B, "select count(*) from blocks;") == '0')
    ok('A видит только свою блокировку', cnt(A, "select count(*) from blocks;") == '1')

    # --- взаимодействия
    ma, pa = st.q(f"select id from meets where uid='{A}'"), st.q(f"select id from prayers where uid='{A}'")
    r = st.as_user(B, f"insert into meet_reqs(meet_id,name) values ({ma},'Борис');")
    ok('B не может подать заявку на собрание A', r.returncode != 0, r.stdout)
    r = st.as_user(C, f"insert into meet_reqs(meet_id,name) values ({ma},'Вера');")
    ok('C может подать заявку на собрание A', r.returncode == 0, r.stderr)
    r = st.as_user(B, f"insert into prayer_support(prayer_id,who,t) values ({pa},'Борис','Молюсь за тебя');")
    ok('B не может написать поддержку под молитвой A', r.returncode != 0)
    r = st.as_user(B, f"insert into prayer_hits(prayer_id) values ({pa});")
    ok('B не может отметить «молился» у A', r.returncode != 0)
    r = st.as_user(C, f"insert into prayer_support(prayer_id,who,t) values ({pa},'Вера','Молюсь');insert into prayer_hits(prayer_id) values ({pa});")
    ok('C может поддержать молитву A', r.returncode == 0, r.stderr)
    r = st.as_user(B, f"insert into follows(follower,followee) values ('{B}','{A}');")
    ok('подписка B на A запрещена (прежнее правило сохранено)', r.returncode != 0)

    # --- сообщения
    st.must(f"""insert into chat_members(chat_id,uid) select ch.id,u from chats ch join meets m on m.id=ch.meet_id, unnest(array['{A}'::uuid,'{B}'::uuid]) u where m.uid='{C}' on conflict do nothing;
    insert into messages(chat_id,uid,t) select ch.id,u,'сообщение '||u::text from chats ch join meets m on m.id=ch.meet_id, unnest(array['{A}'::uuid,'{B}'::uuid,'{C}'::uuid]) u where m.uid='{C}';""", 'чат')
    msg = lambda uid, owner: cnt(uid, f"select count(*) from messages where uid='{owner}';")
    ok('в общем чате: A не видит сообщений заблокированного B', msg(A, B) == '0')
    ok('в общем чате: B видит сообщения A (блокировка не вскрывается)', msg(B, A) == '1')
    ok('в общем чате: B видит свои, C видит всех', msg(B, B) == '1' and msg(C, A) == '1' and msg(C, B) == '1')
    st.must(f"insert into chats(kind,title) values ('dm','dm'); insert into chat_members(chat_id,uid) select max(id),u from chats, unnest(array['{A}'::uuid,'{B}'::uuid]) u group by u;")
    dm = st.q("select max(id) from chats where kind='dm'")
    r = st.as_user(B, f"insert into messages(chat_id,t) values ({dm},'привет');"); ok('личное сообщение заблокированному (прежнее правило) запрещено', r.returncode != 0)

    # --- снятие блокировки
    st.as_user(A, f"delete from blocks where blocked='{B}';")
    ok('после снятия блокировки содержимое снова видно', all(seen(B, t, A) == '1' for t, _ in tbls) and msg(A, B) == '1')
    r = st.as_user(B, f"insert into meet_reqs(meet_id,name) values ({ma},'Борис');"); ok('после снятия заявка на собрание возможна', r.returncode == 0, r.stderr)
    r = st.as_user(A, f"insert into blocks(blocked) values ('{A}');"); ok('блок самого себя ничего не скрывает', seen(A, 'prayers', A) == '1')
    st.as_user(A, f"delete from blocks where blocked='{A}';")

    # --- обход ограничений повторной регистрацией
    pt = st.q(f"insert into prayers(uid,who,t) values ('{T}','Тимур','плохая молитва') returning id")
    r = st.as_user(C, f"insert into reports(kind,ref,who,what) values ('prayer','{pt}','Вера','нарушение правил сообщества');"); ok('жалоба подана', r.returncode == 0, r.stderr)
    rid = st.q("select max(id) from reports where kind='prayer'")
    dec = lambda uid, d, rid_=None: st.as_user(uid, f"select public.mod_decide_report({rid_ or rid}, '{d}', 'причина решения');")
    ok('до решений хешей нет', st.q("select count(*) from sob_private.ban_hashes") == '0')
    r = dec(M, 'suspend'); ok('модератор приостанавливает T на 7 дней', r.returncode == 0, r.stderr)
    ok('сохранён ровно один хеш', st.q("select count(*) from sob_private.ban_hashes") == '1')
    ok('хеш — 64 hex-символа, самой почты и её частей в базе запретов нет', st.q("select count(*) from sob_private.ban_hashes where h ~ '^[0-9a-f]{64}$' and h not ilike '%smith%' and h not ilike '%gmail%'") == '1')
    ok('срок хеша равен сроку приостановки (≈7 суток)', st.q("select (until between now()+interval '6 days 23 hours' and now()+interval '7 days 1 hour') from sob_private.ban_hashes") == 't')
    new = lambda uid, em: st.run(f"insert into auth.users(id,email,email_confirmed_at) values ('{uid}','{em}',now());")
    for i, em in enumerate(['John.Smith@Gmail.com', 'johnsmith@gmail.com', 'j.o.h.n.s.m.i.t.h+spam@googlemail.com', ' JOHNSMITH@gmail.com '], 1):
        r = new(f'00000000-0000-0000-0000-00000000aa0{i}', em)
        ok(f'повторная регистрация запрещена: «{em.strip()}»', r.returncode != 0 and 'registration_restricted' in r.stderr, r.stderr)
    r = new('00000000-0000-0000-0000-00000000aa09', 'johnsmith2@gmail.com'); ok('другая почта регистрируется (честно: это не поймать)', r.returncode == 0, r.stderr)
    r = st.as_user(T, "select public.delete_me();"); ok('T удаляет аккаунт', r.returncode == 0 and '"deleted": true' in r.stdout, r.stderr + r.stdout)
    ok('ограничение пользователя ушло вместе с аккаунтом, а запрет почты остался', st.q(f"select count(*) from user_sanctions where uid='{T}'") == '0' and st.q("select count(*) from sob_private.ban_hashes") == '1')
    r = new('00000000-0000-0000-0000-00000000aa0a', 'johnsmith@gmail.com'); ok('после удаления аккаунта повторная регистрация всё ещё запрещена', r.returncode != 0 and 'registration_restricted' in r.stderr)
    st.must("update sob_private.ban_hashes set until = now() - interval '1 minute';")
    r = new('00000000-0000-0000-0000-00000000aa0b', 'johnsmith@gmail.com'); ok('по истечении срока регистрация разрешена', r.returncode == 0, r.stderr)
    ok('просроченный хеш очищен', st.q("select count(*) from sob_private.ban_hashes") == '0')

    # --- решение «ban»
    pu = st.q(f"insert into prayers(uid,who,t) values ('{U}','Ульяна','оскорбление') returning id")
    st.as_user(C, f"insert into reports(kind,ref,who,what) values ('prayer','{pu}','Вера','оскорбление людей');")
    rid2 = st.q("select max(id) from reports")
    r = dec(C, 'ban', rid2); ok('обычный пользователь не может банить', r.returncode != 0 and 'not allowed' in r.stderr)
    r = dec(M, 'ban', rid2); ok('модератор банит U', r.returncode == 0, r.stderr)
    ok('санкция ban без срока, публикации закрыты', st.q(f"select kind||'|'||(until='infinity') from user_sanctions where uid='{U}'") == 'ban|true')
    r = st.as_user(U, "insert into prayers(who,t) values ('Ульяна','ещё одна молитва');"); ok('забаненный не публикует', r.returncode != 0 and 'suspended' in r.stderr, r.stderr)
    ok('хеш бана живёт ≈365 дней, не дольше', st.q("select (until between now()+interval '364 days' and now()+interval '366 days') from sob_private.ban_hashes") == 't')
    r = st.as_user(M, f"select public.mod_unsuspend('{U}','ошибка');"); ok('мод. снимает ограничение', r.returncode == 0, r.stderr)
    ok('снятие убирает и запрет почты', st.q("select count(*) from sob_private.ban_hashes") == '0')
    r = new('00000000-0000-0000-0000-00000000aa0c', '0000f6@x.de'); ok('после снятия регистрация этой почты возможна (почта U уже занята — это не наш запрет)', 'registration_restricted' not in r.stderr)
    st.as_user(C, f"insert into reports(kind,ref,who,what) values ('prayer','{pu}','Вера','повтор жалобы после снятия');")
    rid3 = st.q("select max(id) from reports"); dec(M, 'ban', rid3)
    ok('снова бан и хеш', st.q("select count(*) from sob_private.ban_hashes") == '1')
    r = st.as_user(M, "select public.mod_lift_email('0000f6@x.de');"); ok('модератор (не создатель) не снимает запрет на почту', r.returncode != 0 and 'not allowed' in r.stderr)
    r = st.as_user(CR, "select public.mod_lift_email('0000F6@x.de');"); ok('создатель снимает запрет на почту', r.returncode == 0 and st.q("select count(*) from sob_private.ban_hashes") == '0', r.stderr)
    # защита модераторов и закрытость служебных таблиц
    st.as_user(C, f"insert into reports(kind,ref,who,what) values ('user','{M}','Вера','на модератора');"); rid4 = st.q("select max(id) from reports")
    r = dec(M, 'ban', rid4); ok('модератора забанить нельзя', r.returncode != 0, r.stderr)
    for who, role in (('authenticated', A), ('anon', None)):
        sql = "select count(*) from sob_private.ban_hashes;" if role is None else None
        r = st.run(f"begin; set local role {who}; select count(*) from sob_private.ban_hashes; commit;")
        ok(f'{who}: таблица запретов недоступна', r.returncode != 0 and 'permission denied' in r.stderr, r.stderr)
    r = st.run("begin; set local role authenticated; select * from sob_private.ban_pepper; commit;"); ok('соль недоступна пользователям', r.returncode != 0)
    before = st.q("select count(*) from sob_private.ban_hashes")
    st.as_user(B, "select public.delete_me();")
    ok('обычный пользователь без ограничений при удалении ничего в запреты не пишет', st.q("select count(*) from sob_private.ban_hashes") == before)
    # ограничение, выданное до 031 (хеша нет), не снимается удалением аккаунта
    st.must(f"insert into user_sanctions(uid,kind,until,reason) values ('{V}','suspend',now()+interval '3 days','старое');")
    ok('до удаления хеша для V нет', st.q("select count(*) from sob_private.ban_hashes") == '0')
    st.as_user(V, "select public.delete_me();")
    ok('удаление аккаунта с действующим ограничением запоминает хеш почты', st.q("select count(*) from sob_private.ban_hashes") == '1')
    r = new('00000000-0000-0000-0000-00000000aa0d', '000008@x.de'); ok('и повторная регистрация V запрещена', r.returncode != 0 and 'registration_restricted' in r.stderr)
    st.must("delete from sob_private.ban_hashes;")
    # викторина по жалобе удаляется
    st.as_user(C, "insert into reports(kind,ref,who,what) values ('quiz','qa','Вера','неуместный вопрос');"); ridq = st.q("select max(id) from reports")
    r = dec(M, 'remove', ridq); ok('по жалобе викторина удаляется', r.returncode == 0 and st.q("select count(*) from quizzes where id='qa'") == '0', r.stderr)

    # --- очередь удаления файлов
    st.must(f"""insert into storage.buckets(id,name) values ('evidence','evidence') on conflict do nothing;
    insert into storage.objects(bucket_id,name,owner) values ('evidence','{C}/p1.jpg','{C}'),('evidence','{C}/p2.jpg','{C}'),('evidence','{C}/p3.jpg','{C}'),('evidence','{A}/x.jpg','{A}');""", 'файлы')
    r = st.as_user(C, "select public.delete_me();"); ok('C удаляет аккаунт: в ответе 3 файла в очереди', r.returncode == 0 and '"files_queued": 3' in r.stdout, r.stdout + r.stderr)
    ok('в очереди ровно файлы C, файл A не тронут', st.q("select count(*) from sob_private.storage_purge where path like '%/p_.jpg'") == '3' and st.q(f"select count(*) from sob_private.storage_purge where path like '{A}/%'") == '0')
    ok('повтор delete_me не создаёт дублей', st.as_user(C, "select public.delete_me();").stdout.count('"deleted": false') == 1 and st.q("select count(*) from sob_private.storage_purge") == '3')
    svc = lambda sql: st.run(f"begin; set local role service_role; {sql} commit;")
    for who in ('authenticated', 'anon'):
        r = st.run(f"begin; set local role {who}; select * from public.purge_claim(5); commit;"); ok(f'{who}: purge_claim запрещён', r.returncode != 0 and 'permission denied' in r.stderr)
    r = st.run("begin; set local role authenticated; select public.purge_stats(); commit;"); ok('authenticated: purge_stats запрещён', r.returncode != 0)
    r = svc("select id from public.purge_claim(2);"); got = [x for x in r.stdout.split() if x.isdigit()]
    ok('worker: берёт ограниченную порцию (2 из 3)', r.returncode == 0 and len(got) == 2, r.stderr + r.stdout)
    r = svc("select id from public.purge_claim(5);"); got2 = [x for x in r.stdout.split() if x.isdigit()]
    ok('аренда: занятые записи не выдаются повторно, выдаётся оставшаяся', len(got2) == 1 and not set(got) & set(got2), got2)
    ok('пока аренда не истекла, очередь пуста для второго worker', len([x for x in svc("select id from public.purge_claim(5);").stdout.split() if x.isdigit()]) == 0)
    r = svc(f"select public.purge_done(array[{got[0]}]::bigint[]);"); ok('purge_done помечает выполненное', r.stdout.split()[-1] == '1', r.stderr)
    ok('повторный purge_done безвреден', svc(f"select public.purge_done(array[{got[0]}]::bigint[]);").stdout.split()[-1] == '0')
    svc(f"select public.purge_fail({got[1]}, '{'x' * 500}');")
    row = st.q(f"select tries||'|'||length(last_error)||'|'||(next_at > now())||'|'||dead from sob_private.storage_purge where id={got[1]}")
    ok('сбой: попытка учтена, текст ошибки обрезан до 300, повтор назначен на позже', row == '1|300|true|false', row)
    st.must(f"update sob_private.storage_purge set next_at = now() - interval '1 second' where id={got[1]};")
    ok('после паузы запись снова выдаётся (повторная попытка)', got[1] in svc("select id from public.purge_claim(5);").stdout.split())
    for _ in range(12): svc(f"select public.purge_fail({got[1]}, 'ещё сбой');")
    ok('после 12 неудач запись помечена dead и не выдаётся', st.q(f"select dead from sob_private.storage_purge where id={got[1]}") == 't')
    st.must("update sob_private.storage_purge set next_at = now() - interval '1 second';")
    ok('dead и выполненные не выдаются', [x for x in svc("select id from public.purge_claim(9);").stdout.split() if x.isdigit()] == [got2[0]])
    ok('purge_stats считает очередь', '"dead": 1' in svc("select public.purge_stats();").stdout and '"done": 1' in svc("select public.purge_stats();").stdout)
    ok('очередь не содержит почт, имён и текстов', st.q("select count(*) from sob_private.storage_purge where path ~* '@' or last_error ~* '@'") == '0')

    # --- откат и повторное применение
    import os
    MIGD = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'migrations')
    st.as_user(A, f"insert into blocks(blocked) values ('{U}') on conflict do nothing;")
    # --- GDPR, ограничение хранения: хеши и записи очереди чистятся сами
    st.must(f"""insert into sob_private.ban_hashes(h, until, kind) values (repeat('a',64), now() - interval '1 day', 'ban'), (repeat('b',64), now() + interval '30 days', 'ban');
    insert into sob_private.storage_purge(bucket, path, done_at, created_at) values ('evidence','x/old.jpg', now() - interval '40 days', now() - interval '41 days'), ('evidence','x/new.jpg', now() - interval '1 day', now() - interval '2 days'), ('evidence','x/wait.jpg', null, now());""", 'данные для очистки')
    r = st.run("select sob_private.retention_cleanup();")
    ok('retention_cleanup существует и выполняется', r.returncode == 0, r.stderr)
    ok('просроченный хеш удалён, действующий остался', st.q("select count(*) from sob_private.ban_hashes where h=repeat('a',64)") == '0' and st.q("select count(*) from sob_private.ban_hashes where h=repeat('b',64)") == '1')
    ok('завершённая давно запись очереди удалена, свежая и ожидающая остались', st.q("select count(*) from sob_private.storage_purge where path='x/old.jpg'") == '0' and st.q("select count(*) from sob_private.storage_purge where path in ('x/new.jpg','x/wait.jpg')") == '2')
    st.must("insert into sob_private.ban_hashes(h, until, kind) values (repeat('c',64), now() - interval '1 hour', 'ban');", 'ещё один просроченный')
    st.must("select * from public.purge_claim(1);", 'purge_claim чистит')
    ok('purge_claim (часовой вызов рабочей функции) тоже убирает просроченные хеши', st.q("select count(*) from sob_private.ban_hashes where h=repeat('c',64)") == '0')
    ok('retention_cleanup недоступна пользователям', st.as_user(M, "select sob_private.retention_cleanup();").returncode != 0)
    st.must(open(os.path.join(MIGD, '031_rollback.sql'), encoding='utf-8').read(), 'откат 031')
    ok('откат: прежнее правило чтения (блокировка снова не прячет молитвы на сервере)', seen(U, 'prayers', A) == '1')
    ok('откат: триггер регистрации и очередь удалены', st.q("select count(*) from pg_trigger where tgname='no_banned_signup'") == '0' and st.q("select to_regclass('sob_private.storage_purge') is null") == 't')
    ok('откат: ограничения вида ban сняты, проверка вида вернулась', st.q("select count(*) from user_sanctions where kind='ban'") == '0')
    ok('откат: прежняя delete_me (ответ с files_removed)', 'files_removed' in st.as_user(M, "select public.delete_me();").stdout and st.q(f"select count(*) from auth.users where id='{M}'") == '0')
    st.must(open(os.path.join(MIGD, '031_blocks_bans_purge.sql'), encoding='utf-8').read(), 'повторное применение 031')
    ok('повторное применение 031 после отката: блокировка снова скрывает', seen(U, 'prayers', A) == '0')
    ok('повторное применение: триггер регистрации на месте', st.q("select count(*) from pg_trigger where tgname='no_banned_signup'") == '1')

n, k = sum(res), len(res)
print(f'\nИТОГО {n} / {k}')
sys.exit(0 if n == k else 1)
