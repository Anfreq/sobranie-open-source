"""Миграция 028 (delete_me: удаление СВОЕГО аккаунта) на изолированном PostgreSQL. Рабочая база и sobranie-test НЕ затрагиваются.

Проверяем:
  • доступ: anon не может вызвать; без сессии (auth.uid() = null) — отказ; у функции нет параметров, чужой uid передать нельзя;
  • после вызова пользователем A: строка auth.users, профиль и ВСЕ строки во всех таблицах с внешним ключом на auth.users — удалены;
  • файлы A в бакете evidence удалены, файлы B остались;
  • ссылки без внешнего ключа (moderation_log.actor, *.added_by, reviewed_by, invited_by) обнулены, сами записи журнала остались;
    auth_otp с user_id A удалён;
  • церковь, созданная A, удаляется вместе с аккаунтом (created_by not null + каскад), церковь B остаётся;
  • у B ни одна строка не пропала; повторный вызов безопасен; чужой аккаунт удалить нельзя.
Запуск: python3 test/db_028_delete_me.py
"""
import sys
from pgstand import Stand

A = '00000000-0000-0000-0000-0000000000a1'
B = '00000000-0000-0000-0000-0000000000b2'
M = '00000000-0000-0000-0000-0000000000c3'
res = []


def ok(k, c, note=''):
    res.append(bool(c)); print(('✓ ' if c else '✗ ') + k + ((' — ' + str(note)[:300]) if note and not c else ''))


with Stand(port='5530', name='dm028', extra=['026_meet_capacity_lock.sql', '027_otp_rate_limit.sql', '028_delete_me.sql']) as st:
    st.users([A, B, M])
    # --- данные A (все виды), данные B (свои), модератор M
    st.must(f"""
    insert into profiles(uid,name,nick) values ('{A}','Аня','anya'),('{B}','Борис','boris'),('{M}','Мод','mod');
    insert into prayers(uid,who,t) values ('{A}','Аня','молитва A'),('{B}','Борис','молитва B');
    insert into quizzes(id,uid,title,data) values ('qa','{A}','A','{{}}'),('qb','{B}','B','{{}}');
    insert into notifications(uid,kind,title) values ('{A}','x','для A'),('{B}','x','для B');
    insert into follows(follower,followee) values ('{A}','{B}'),('{B}','{M}');
    insert into blocks(uid,blocked) values ('{A}','{M}'),('{B}','{M}');
    insert into reports(uid,kind,ref,who,what) values ('{A}','prayer','1','A','жалоба A'),('{B}','prayer','1','B','жалоба B');
    insert into posts(uid,t) values ('{A}','пост A'),('{B}','пост B');
    insert into meets(uid,t,lat,lng,starts_at) values ('{A}','собрание A',54.3,10.1,now()+interval '1 day'),('{B}','собрание B',54.3,10.1,now()+interval '1 day');
    insert into chats(kind,title) values ('dm','чат A и B');
    insert into chat_members(chat_id,uid) select id,'{A}'::uuid from chats union all select id,'{B}'::uuid from chats on conflict do nothing;
    insert into messages(chat_id,uid,t) select id,'{A}'::uuid,'сообщение A' from chats union all select id,'{B}'::uuid,'сообщение B' from chats;
    insert into app_moderators(uid,perms,added_by) values ('{M}','{{reports}}','{A}');
    insert into moderation_log(actor,action,target_type,target_id) values ('{A}','hide','post','1'),('{M}','hide','post','2');
    insert into churches(name,created_by) values ('Церковь A','{A}'),('Церковь B','{B}');
    insert into church_staff(church_id,uid,added_by) select id,'{M}','{A}' from churches where name='Церковь B';
    insert into pro_entitlements(uid,source,active) values ('{A}','purchase',true),('{B}','purchase',true);
    insert into auth_otp(email_key,purpose,user_id,code_hash,expires_at,last_sent_at,day_start) values ('{'0'*64}','signup','{A}','h',now()+interval '1 hour',now(),now());
    insert into storage.buckets(id,name) values ('evidence','evidence') on conflict do nothing;
    insert into storage.objects(bucket_id,name,owner) values ('evidence','{A}/pasport.jpg','{A}'),('evidence','{A}/doc2.jpg','{A}'),('evidence','{B}/doc.jpg','{B}');
    """, 'данные')

    # --- счёт строк у B по всем FK на auth.users (до)
    fks = st.q("""select c.conrelid::regclass::text || '|' || a.attname
                  from pg_constraint c join pg_attribute a on a.attrelid=c.conrelid and a.attnum=c.conkey[1]
                  where c.confrelid='auth.users'::regclass and c.contype='f' order by 1""").split('\n')
    ok('нашли внешние ключи на auth.users (≥ 25)', len(fks) >= 25, len(fks))

    def cnt(uid):
        return {f: int(st.q(f"select count(*) from {f.split('|')[0]} where {f.split('|')[1]} = '{uid}'")) for f in fks}
    b_before = cnt(B); a_before = cnt(A)
    ok('до вызова у A есть данные в ≥ 10 таблицах', sum(1 for v in a_before.values() if v) >= 10, sum(1 for v in a_before.values() if v))

    # --- доступ
    r = st.run(f"begin; set local role anon; select public.delete_me(); commit;")
    ok('anon: вызов запрещён', 'permission denied' in r.stderr, r.stderr)
    r = st.as_user('00000000-0000-0000-0000-000000000000', "select public.delete_me();")
    ok('пользователя с несуществующим uid: безопасно, ничего не удалено',
       r.returncode == 0 or 'not authenticated' in r.stderr)
    r = st.run("begin; set local role authenticated; select public.delete_me(); commit;")
    ok('authenticated без сессии (uid не задан): отказ', r.returncode != 0 and 'not authenticated' in r.stderr, r.stderr)
    ok('у delete_me нет параметров (чужой uid передать нельзя)',
       st.q("select pronargs from pg_proc where proname='delete_me' and pronamespace='public'::regnamespace") == '0')
    ok('SECURITY DEFINER, search_path пустой, нет EXECUTE у PUBLIC/anon',
       st.q("select prosecdef and proconfig = array['search_path=\"\"'] and not has_function_privilege('public','public.delete_me()','EXECUTE') and not has_function_privilege('anon','public.delete_me()','EXECUTE') and has_function_privilege('authenticated','public.delete_me()','EXECUTE') from pg_proc where proname='delete_me'") == 't')
    ok('после неудачных вызовов все пользователи на месте', st.q('select count(*) from auth.users') == '3')

    # --- B пытается «удалить A»: функция удаляет только вызывающего → удаляется B, A цел (проверка на отдельном пользователе X)
    X = '00000000-0000-0000-0000-0000000000d4'
    st.users([X]); st.must(f"insert into profiles(uid,name) values ('{X}','X'); insert into prayers(uid,who,t) values ('{X}','X','молитва X для проверки');")
    r = st.as_user(X, "select public.delete_me();")
    ok('X удалил себя', r.returncode == 0 and st.q(f"select count(*) from auth.users where id='{X}'") == '0', r.stderr)
    ok('при этом A и B не затронуты', st.q(f"select count(*) from auth.users where id in ('{A}','{B}')") == '2'
       and cnt(A) == a_before and cnt(B) == b_before)

    # --- основной сценарий: A удаляет себя
    r = st.as_user(A, "select public.delete_me();")
    ok('A: delete_me выполнился', r.returncode == 0, r.stderr)
    ok('A: строки в auth.users нет', st.q(f"select count(*) from auth.users where id='{A}'") == '0')
    ca = cnt(A)
    left = {k: v for k, v in ca.items() if v}
    ok('A: ни одной строки ни в одной таблице с FK на auth.users', not left, left)
    ok('A: профиль удалён', st.q(f"select count(*) from profiles where uid='{A}'") == '0')
    ok('A: личные молитвы, посты, собрания, чаты-сообщения удалены',
       st.q(f"select (select count(*) from prayers where t like '%A') + (select count(*) from posts where t like '%A') + (select count(*) from meets where t like '%A') + (select count(*) from messages where t like '%A')") == '0')
    ok('A: файлы evidence удалены', st.q(f"select count(*) from storage.objects where name like '{A}/%'") == '0')
    ok('B: файл evidence остался', st.q(f"select count(*) from storage.objects where name like '{B}/%'") == '1')
    ok('A: код входа (auth_otp) удалён', st.q(f"select count(*) from auth_otp where user_id='{A}'") == '0')
    ok('журнал модерации: запись A осталась, actor обнулён',
       st.q("select count(*) from moderation_log where action='hide' and target_id='1' and actor is null") == '1'
       and st.q(f"select count(*) from moderation_log where actor='{M}'") == '1')
    ok('added_by A обнулён (app_moderators, church_staff), записи остались',
       st.q(f"select count(*) from app_moderators where uid='{M}' and added_by is null") == '1'
       and st.q(f"select count(*) from church_staff where uid='{M}' and added_by is null") == '1',
       (st.q("select count(*) from app_moderators"), st.q("select coalesce(string_agg(added_by::text,','),'-') from app_moderators"), st.q("select count(*) from church_staff")))
    ok('церковь, созданная A, удалена; церковь B на месте',
       st.q("select count(*) from churches where name='Церковь A'") == '0' and st.q("select count(*) from churches where name='Церковь B'") == '1')
    ok('A не осталось ни в одном uuid-столбце без FK (moderation_log, added_by, reviewed_by, invited_by, auth_otp)',
       st.q(f"""select (select count(*) from moderation_log where actor='{A}') + (select count(*) from app_moderators where added_by='{A}')
                + (select count(*) from church_staff where added_by='{A}') + (select count(*) from church_verifications where reviewed_by='{A}')
                + (select count(*) from meet_invites where invited_by='{A}') + (select count(*) from auth_otp where user_id='{A}')""") == '0')
    # таблицы взаимодействия с A (подписка A→B, чат собрания A) меняются законно; остальное у B — без изменений
    INTER = ('follows|followee', 'chat_members|uid', 'messages|uid')
    cb = cnt(B)
    ok('B: все свои данные на месте (кроме связей с A)', all(cb[k] == b_before[k] for k in cb if k not in INTER),
       {k: (b_before[k], v) for k, v in cb.items() if v != b_before[k]})
    ok('B: подписка A на B ушла вместе с A, личный чат B (его собрание) и общий личный чат остались',
       cb['follows|followee'] == 0 and st.q(f"select count(*) from chats c where kind in ('dm') or exists(select 1 from meets m where m.id=c.meet_id and m.uid='{B}')") != '0'
       and st.q(f"select count(*) from messages where uid='{B}'") == str(cb['messages|uid']) and cb['messages|uid'] >= 2)
    ok('B: аккаунт и профиль на месте', st.q(f"select count(*) from auth.users u join profiles p on p.uid=u.id where u.id='{B}'") == '1')

    # --- повторный вызов после удаления (токен ещё жив): безопасно
    r = st.as_user(A, "select public.delete_me();")
    ok('повторный вызов A (аккаунта уже нет): без ошибки, ничего не ломает',
       r.returncode == 0 and st.q('select count(*) from auth.users') == '2', r.stderr)
    # --- B вызывает → удаляется только B
    r = st.as_user(B, "select public.delete_me();")
    ok('B удаляет только себя; M остаётся', r.returncode == 0 and st.q(f"select count(*) from auth.users where id='{M}'") == '1'
       and st.q(f"select count(*) from auth.users where id='{B}'") == '0')

print(f'\nИТОГО {sum(res)} / {len(res)}')
sys.exit(0 if all(res) else 1)
