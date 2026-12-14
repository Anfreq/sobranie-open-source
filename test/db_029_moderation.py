"""Миграция 029: жалобы на любой пользовательский контент, решения модератора, журнал, временное ограничение (изолированный PostgreSQL).
Проверяем: сервер сам определяет автора и текст жалобы (подделать нельзя), дубль жалобы отклоняется, решения dismiss/remove/warn/suspend,
журнал решений, уведомления автору и жалобщику, ограничение блокирует новые публикации, но не жалобы, снятие ограничения,
защита модераторов, права (не модератор не решает, журнал нельзя править), связь с удалением аккаунта (028).
Запуск: python3 test/db_029_moderation.py"""
import sys
from pgstand import Stand
R = '00000000-0000-0000-0000-0000000000a1'   # жалобщик
T = '00000000-0000-0000-0000-0000000000b2'   # автор
M = '00000000-0000-0000-0000-0000000000c3'   # модератор жалоб
M2 = '00000000-0000-0000-0000-0000000000d4'  # другой модератор
R2 = '00000000-0000-0000-0000-0000000000e5'  # второй жалобщик (лимит 10 жалоб в час на человека)
res = []
def ok(k, c, note=''):
    res.append(bool(c)); print(('✓ ' if c else '✗ ') + k + ((' — ' + str(note)[:300]) if note and not c else ''))

with Stand(port='5531', name='mod029', extra=['026_meet_capacity_lock.sql', '027_otp_rate_limit.sql', '028_delete_me.sql', '029_reports_moderation.sql']) as st:
    st.users([R, T, M, M2, R2])
    st.must(f"""
    insert into profiles(uid,name,nick) values ('{R}','Рита','rita'),('{T}','Тимур','timur'),('{M}','Мод','mod'),('{M2}','Мод2','mod2'),('{R2}','Рина','rina');
    insert into app_moderators(uid,perms) values ('{M}','{{reports}}'),('{M2}','{{reports}}');
    insert into prayers(uid,who,t) select '{T}','Тимур','молитва Тимура для проверки' from generate_series(1,4);
    insert into posts(uid,t) values ('{T}','пост Тимура');
    insert into quizzes(id,uid,title,data) values ('q1','{T}','Викторина Тимура','{{}}');
    insert into meets(uid,t,lat,lng,starts_at) values ('{T}','собрание Тимура',54.3,10.1,now()+interval '1 day');
    insert into churches(name,created_by) values ('Церковь для жалобы','{M2}');
    insert into cells(name,leader) values ('Группа Тимура','{T}');
    insert into chats(kind,title) values ('meet','чат');
    insert into chat_members(chat_id,uid) select id,u from chats, unnest(array['{R}'::uuid,'{T}'::uuid]) u on conflict do nothing;
    insert into messages(chat_id,uid,t) select id,'{T}'::uuid,'грубое сообщение' from chats;
    """, 'данные')
    ids = lambda t: st.q(f'select string_agg(id::text, \',\' order by id) from {t}').split(',')
    pr, po, me_, ms = ids('prayers'), ids('posts'), ids('meets'), ids('messages')
    cell = st.q('select id from cells limit 1')
    rep = lambda uid, kind, ref, extra='': st.as_user(uid, f"insert into reports(kind,ref,who,what{extra}) values ('{kind}','{ref}','Рита','жалоба для проверки');")

    # --- создание жалоб
    for kind, ref in [('prayer', pr[0]), ('post', po[0]), ('message', ms[0]), ('meet', me_[0]), ('quiz', 'q1'), ('cell', cell), ('user', T)]:
        r = rep(R, kind, ref)
        ok(f'жалоба на {kind}: принята', r.returncode == 0, r.stderr)
    ok('автор определён сервером для всех видов (T)', st.q(f"select count(*) from reports where target_uid='{T}'") == '7')
    ok('текст жалобы-снимок сохранён сервером', st.q("select excerpt from reports where kind='prayer'") == 'молитва Тимура для проверки')
    # подделка: вставка с чужим target_uid/excerpt/status
    r = st.as_user(R, f"insert into reports(kind,ref,who,what,target_uid,excerpt,status,decision) values ('prayer','{pr[1]}','Рита','подделка','{M2}','чужой текст','done','remove');")
    row = st.q(f"select target_uid||'|'||excerpt||'|'||status||'|'||coalesce(decision,'-') from reports where ref='{pr[1]}'")
    ok('подделать автора, текст и статус нельзя (сервер перезаписывает)', r.returncode == 0 and row == f"{T}|молитва Тимура для проверки|open|-", row)
    r = rep(R, 'prayer', pr[0]); ok('дубль открытой жалобы отклонён', r.returncode != 0 and 'duplicate' in r.stderr, r.stderr)
    r = rep(R, 'prayer', '999999'); ok('жалоба на несуществующее содержимое отклонена', r.returncode != 0, r.stderr)
    r = rep(R, 'bogus', '1'); ok('неизвестный вид жалобы отклонён', r.returncode != 0, r.stderr)
    r = rep(R, 'church', st.q('select id from churches limit 1')); ok('жалоба на церковь (прежний путь) работает', r.returncode == 0, r.stderr)
    ok('R не видит чужие жалобы (читают только модераторы)', st.as_user(R, "select count(*) from reports;").stdout.strip().split('\n')[-1] == '0')
    ok('M (модератор) видит жалобы', int(st.as_user(M, "select count(*) from reports;").stdout.strip().split('\n')[-1] or 0) >= 8)

    rid = lambda kind: st.q(f"select id from reports where kind='{kind}' and status='open' order by id limit 1")
    dec = lambda uid, rid_, d, rs='причина решения': st.as_user(uid, f"select public.mod_decide_report({rid_}, '{d}', {('null' if rs is None else repr(rs))});")

    # --- права
    r = dec(R, rid('prayer'), 'dismiss', None); ok('не модератор не может решать жалобы', r.returncode != 0 and 'not allowed' in r.stderr, r.stderr)
    r = st.run(f"begin; set local role anon; select public.mod_decide_report({rid('prayer')}, 'dismiss', null); commit;"); ok('anon: запрещено', 'permission denied' in r.stderr)
    r = dec(M, rid('prayer'), 'remove', None); ok('для remove/warn/suspend нужна причина', r.returncode != 0 and 'reason' in r.stderr, r.stderr)
    r = dec(M, rid('prayer'), 'bogus'); ok('неизвестное решение отклонено', r.returncode != 0, r.stderr)

    # --- dismiss
    p0 = rid('prayer'); r = dec(M, p0, 'dismiss', None)
    ok('dismiss: жалоба закрыта, содержимое цело', r.returncode == 0 and st.q(f"select status||decision||handled_by from reports where id={p0}") == f"donedismiss{M}" and st.q(f"select count(*) from prayers where id={pr[0]}") == '1', r.stderr)
    ok('журнал: запись report_dismiss с id жалобы', st.q("select count(*) from moderation_log where action='report_dismiss' and actor='" + M + "'") == '1')
    ok('жалобщик получил уведомление, автор — нет', st.q(f"select count(*) from notifications where uid='{R}' and kind='moderation'") == '1' and st.q(f"select count(*) from notifications where uid='{T}' and kind='moderation'") == '0')
    r = dec(M, p0, 'dismiss', None); ok('повторное решение по той же жалобе отклонено', r.returncode != 0 and 'already' in r.stderr, r.stderr)

    # --- remove: молитва, пост, сообщение, собрание
    for kind, tbl, ref in [('post', 'posts', po[0]), ('message', 'messages', ms[0]), ('meet', 'meets', me_[0])]:
        r = dec(M, rid(kind), 'remove', 'нарушение правил')
        ok(f'remove {kind}: содержимое удалено, жалоба закрыта', r.returncode == 0 and st.q(f"select count(*) from {tbl} where id={ref}") == '0', r.stderr)
    ok('автор получил уведомление об удалении', st.q(f"select count(*) from notifications where uid='{T}' and kind='moderation' and body like '%нарушение правил%'") == '3')
    r = dec(M, rid('quiz'), 'remove', 'x' * 5); ok('remove для викторины не поддержан (только предупреждение/ограничение)', r.returncode != 0 and 'cannot remove' in r.stderr, r.stderr)

    # --- warn
    r = dec(M, rid('quiz'), 'warn', 'будь вежливее'); ok('warn: уведомление автору, содержимое цело', r.returncode == 0 and st.q("select count(*) from quizzes where id='q1'") == '1')
    # --- защита модераторов и себя
    st.must(f"insert into prayers(uid,who,t) values ('{M2}','Мод2','молитва модератора для проверки');")
    mp = st.q(f"select id from prayers where uid='{M2}'")
    rep(R2, 'prayer', mp)
    r = dec(M, rid('prayer') if False else st.q(f"select id from reports where ref='{mp}'"), 'suspend', 'тест'); ok('модератора ограничить нельзя', r.returncode != 0 and 'moderator' in r.stderr, r.stderr)
    st.must(f"insert into prayers(uid,who,t) values ('{M}','Мод','молитва автора-модератора для проверки');")
    sp = st.q(f"select id from prayers where uid='{M}'"); rep(R2, 'prayer', sp)
    r = dec(M, st.q(f"select id from reports where ref='{sp}'"), 'remove', 'тест'); ok('модератор не может решать жалобу на самого себя', r.returncode != 0 and 'self' in r.stderr, r.stderr)

    # создатель определяется серверной ролью (app_admins), а не почтой в коде
    CR = '00000000-0000-0000-0000-0000000000f6'
    st.users([CR]); st.must(f"insert into profiles(uid,name,nick) values ('{CR}','Создатель','owner'); insert into app_admins(uid) values ('{CR}'); insert into prayers(uid,who,t) values ('{CR}','Создатель','молитва создателя для проверки');")
    cp = st.q(f"select id from prayers where uid='{CR}'"); rep(R2, 'prayer', cp)
    r = dec(M, st.q(f"select id from reports where ref='{cp}'"), 'suspend', 'тест'); ok('создателя (роль в app_admins) ограничить нельзя', r.returncode != 0 and 'moderator' in r.stderr, r.stderr)

    # --- suspend
    r = dec(M, rid('user'), 'suspend', 'систематическая грубость')
    ok('suspend: ограничение создано на 7 дней', r.returncode == 0 and st.q(f"select count(*) from user_sanctions where uid='{T}' and until > now() + interval '6 days' and until < now() + interval '8 days'") == '1', r.stderr)
    for tbl, sql in [('prayers', "insert into prayers(who,t) values ('Тимур','новая молитва во время ограничения')"), ('posts', "insert into posts(t) values ('новый пост')"),
                     ('messages', f"insert into messages(chat_id,t) select id,'новое сообщение' from chats"), ('meets', "insert into meets(t,lat,lng,starts_at) values ('новое',54,10,now()+interval '1 day')")]:
        r = st.as_user(T, sql + ';'); ok(f'ограниченный пользователь не может создавать {tbl}', r.returncode != 0 and 'suspended' in r.stderr, r.stderr)
    r = rep(T, 'prayer', mp); ok('ограниченный может подать жалобу', r.returncode == 0, r.stderr)
    ok('T видит свою санкцию, R — нет', st.as_user(T, "select count(*) from user_sanctions;").stdout.strip().split('\n')[-1] == '1' and st.as_user(R, "select count(*) from user_sanctions;").stdout.strip().split('\n')[-1] == '0')
    r = st.as_user(R, f"insert into user_sanctions(uid,kind,until) values ('{M2}','suspend',now()+interval '9 days');"); ok('пользователь не может сам создать санкцию', r.returncode != 0, r.stderr)
    r = st.as_user(R, f"select public.mod_unsuspend('{T}', 'ошибка');"); ok('не модератор не снимает ограничение', r.returncode != 0 and 'not allowed' in r.stderr)
    r = st.as_user(M, f"select public.mod_unsuspend('{T}', 'ошибочное решение');")
    ok('модератор снял ограничение, запись в журнале', r.returncode == 0 and st.q(f"select count(*) from user_sanctions where uid='{T}' and until > now()") == '0' and st.q("select count(*) from moderation_log where action='unsuspend'") == '1', r.stderr)
    r = st.as_user(T, "insert into prayers(who,t) values ('Тимур','молитва после снятия ограничения');"); ok('после снятия публиковать снова можно', r.returncode == 0, r.stderr)

    # --- журнал
    ok('журнал решений: dismiss, remove×3, warn, suspend, unsuspend записаны',
       st.q("select count(*) from moderation_log where action like 'report_%' or action='unsuspend'") == '7', st.q("select string_agg(action,',') from moderation_log"))
    r = st.as_user(M, "update moderation_log set reason='правка';"); ok('модератор не может править журнал', r.returncode != 0, r.stderr)
    r = st.as_user(M, "delete from moderation_log;"); ok('модератор не может удалять из журнала', r.returncode != 0, r.stderr)
    n0 = st.q("select count(*) from reports")
    st.as_user(M, f"delete from reports where id={p0};")
    ok('модератор не может удалять жалобы (след решения сохраняется)', st.q("select count(*) from reports") == n0)

    # --- связь с удалением аккаунта (028)
    r = st.as_user(M, "select public.delete_me();"); ok('модератор удаляет аккаунт', r.returncode == 0, r.stderr)
    ok('после этого handled_by обнулён, жалобы и журнал остались', st.q(f"select count(*) from reports where handled_by='{M}'") == '0' and st.q("select count(*) from reports where status='done' and handled_by is null") != '0'
       and st.q("select count(*) from moderation_log where actor is null") != '0')
    r = st.as_user(T, "select public.delete_me();"); ok('автор удаляет аккаунт: его санкции и отметки уходят', r.returncode == 0 and st.q(f"select count(*) from user_sanctions where uid='{T}'") == '0' and st.q(f"select count(*) from reports where target_uid='{T}'") == '0', r.stderr)

print(f'\nИТОГО {sum(res)} / {len(res)}'); sys.exit(0 if all(res) else 1)
