"""Миграция 032: возраст 16+, согласие на религиозные данные (с отзывом), экспорт данных.
Изолированный PostgreSQL (/tmp), рабочая база не затрагивается. Запуск: python3 test/db_032_consents_export.py"""
import sys, re, json, os
from pgstand import Stand
N, O, W, X, Y = ('00000000-0000-0000-0000-0000000000%s' % x for x in ('a1', 'b2', 'c3', 'd4', 'e5'))
res = []
def ok(k, c, note=''):
    res.append(bool(c)); print(('✓ ' if c else '✗ ') + k + ((' — ' + str(note)[:300]) if note and not c else ''))
EXTRA = ['026_meet_capacity_lock.sql', '027_otp_rate_limit.sql', '028_delete_me.sql', '029_reports_moderation.sql', '030_bug_reports.sql',
         '031_blocks_bans_purge.sql', '032_consents_export.sql']
MIGD = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'migrations')
last = lambda r: (r.stdout.strip().split('\n') or [''])[-1]
with Stand(port='5545', name='cns032', extra=EXTRA) as st:
    st.users([N, O, W, X, Y])
    # N, W — «новые» (созданы после применения миграции), O, X, Y — «старые» (до неё)
    st.must(f"""update auth.users set created_at = now() + interval '1 hour' where id in ('{N}','{W}');
               update auth.users set created_at = now() - interval '2 days' where id in ('{O}','{X}','{Y}');
               insert into profiles(uid,name,nick,church,verse,vref) values ('{N}','Нина','nina','Свет','Стих','Ин 1:1'),('{O}','Олег','oleg','Свет','Стих','Ин 1:2'),
                 ('{W}','Вера','vera','Свет','Стих','Ин 1:3'),('{X}','Икс','iks','',null,null),('{Y}','Игрек','igrek','',null,null);""", 'данные')

    # --- возраст
    r = st.as_user(N, "select public.record_consent(false, true);")
    ok('16+: без подтверждения возраста согласие не записывается (age16_required)', r.returncode != 0 and 'age16_required' in r.stderr, r.stderr)
    ok('16+: строки нет после отказа', st.q(f"select count(*) from user_consents where uid='{N}';") == '0')

    # --- новый пользователь без согласия не публикует религиозное содержимое
    pubs = {'prayers': "insert into prayers(uid,who,t) values ('{u}','Н','молитва');", 'posts': "insert into posts(uid,t) values ('{u}','пост');",
            'quizzes': "insert into quizzes(id,uid,title,data) values ('q{u}','{u}','викт','{{}}');",
            'meets': "insert into meets(uid,t,lat,lng,starts_at) values ('{u}','собрание',54.3,10.1,now()+interval '1 day');"}
    for t, s in pubs.items():
        r = st.as_user(N, s.format(u=N).replace('{{}}', '{}'))
        ok(f'новый без согласия: {t} — отказ consent_required', r.returncode != 0 and 'consent_required' in r.stderr, r.stderr)
    r = st.as_user(N, "select public.record_consent(true, false);")
    ok('только 16+ без религиозного согласия: запись создана', r.returncode == 0 and st.q(f"select count(*) from user_consents where uid='{N}' and age16_at is not null and religious_at is null;") == '1', r.stderr)
    r = st.as_user(N, pubs['prayers'].format(u=N))
    ok('16+ без религиозного согласия: молитву всё равно нельзя', r.returncode != 0 and 'consent_required' in r.stderr)
    r = st.as_user(N, "select public.record_consent(true, true);")
    ok('явное согласие записано', r.returncode == 0 and st.q(f"select count(*) from user_consents where uid='{N}' and religious_at is not null and religious_withdrawn_at is null;") == '1', r.stderr)
    for t, s in pubs.items():
        r = st.as_user(N, s.format(u=N).replace('{{}}', '{}'))
        ok(f'с согласием: {t} проходит проверку согласия', 'consent_required' not in r.stderr and (r.returncode == 0 or t == 'posts'), r.stderr)   # у публикаций свои правила RLS (политика чтения/записи не про согласие)

    # --- старый пользователь: не блокируется до отзыва
    r = st.as_user(O, pubs['prayers'].format(u=O))
    ok('старый аккаунт без строки согласия: публикует (не ломаем существующих)', r.returncode == 0, r.stderr)
    r = st.as_user(O, "select public.record_consent(true, true);")
    ok('старый даёт согласие', r.returncode == 0, r.stderr)
    st.must(f"insert into posts(uid,t) values ('{O}','пост Олега'),('{N}','пост Нины остаётся');")
    st.as_user(O, f"insert into quizzes(id,uid,title,data) values ('qo','{O}','викт О','{{}}');".replace('{{}}', '{}'))
    st.as_user(O, f"insert into meets(uid,t,lat,lng,starts_at) values ('{O}','собрание Олега',54.3,10.1,now()+interval '1 day');")

    # --- отзыв
    r = st.as_user(O, "select public.withdraw_religious_consent(false);")
    ok('отзыв без стирания: выполнен', r.returncode == 0, r.stderr)
    ok('отзыв без стирания: молитвы остались', st.q(f"select count(*) from prayers where uid='{O}';") == '1')
    r = st.as_user(O, pubs['prayers'].format(u=O))
    ok('после отзыва новая молитва — отказ consent_required', r.returncode != 0 and 'consent_required' in r.stderr)
    for t in ('posts', 'quizzes', 'meets'):
        r = st.as_user(O, pubs[t].format(u=O).replace('{{}}', '{}'))
        ok(f'после отзыва: {t} — отказ', r.returncode != 0 and 'consent_required' in r.stderr, r.stderr)
    r = st.as_user(O, "select count(*) from prayers where t like '%молитва%';")
    ok('после отзыва свои данные читать можно', last(r) not in ('0', ''), r.stderr + r.stdout)
    r = st.as_user(O, "select public.record_consent(true, true);")
    r2 = st.as_user(O, pubs['prayers'].format(u=O))
    ok('повторное согласие снимает отзыв', r.returncode == 0 and r2.returncode == 0, r.stderr + r2.stderr)
    # стирание
    st.as_user(O, f"insert into prayer_hits(prayer_id,uid) select id,'{O}' from prayers limit 1;")
    st.must(f"insert into church_follows(uid,church_id) select '{O}', id from churches limit 1;" if st.q("select count(*) from churches;") != '0' else 'select 1;')
    # данные другого пользователя, которые стирание не должно задеть
    st.as_user(N, f"insert into posts(uid,t) values ('{N}','пост Нины остаётся');")
    r = st.as_user(O, "select public.withdraw_religious_consent(true);")
    ok('отзыв со стиранием: выполнен', r.returncode == 0 and '"erased": true' in r.stdout, r.stderr + r.stdout)
    cnt = lambda sql: st.q(sql)
    ok('стирание: молитвы, посты, викторины, собрания пользователя удалены',
       all(cnt(f"select count(*) from {t} where uid='{O}';") == '0' for t in ('prayers', 'posts', 'quizzes', 'meets', 'prayer_hits')))
    ok('стирание: поля профиля (церковь, стих) очищены, имя осталось',
       st.q(f"select coalesce(church,'')||'|'||coalesce(verse,'')||'|'||name from profiles where uid='{O}';") == '||Олег')
    ok('стирание: чужие данные не тронуты', cnt(f"select count(*) from posts where uid='{N}';") == '1' and cnt(f"select count(*) from prayers where uid='{N}';") == '1')
    r = st.as_user(O, "select public.withdraw_religious_consent(true);")
    ok('повторный отзыв безопасен', r.returncode == 0, r.stderr)

    # --- права
    for who, uid in (('authenticated', N),):
        for sql, what in ((f"insert into user_consents(uid,age16_at,religious_at) values ('{W}',now(),now());", 'вставка за другого'),
                          (f"update user_consents set religious_at = now() where uid = '{O}';", 'прямое изменение'),
                          (f"delete from user_consents where uid = '{N}';", 'прямое удаление')):
            r = st.as_user(uid, sql)
            ok(f'user_consents: {what} запрещено', r.returncode != 0 or last(r) in ('UPDATE 0', 'DELETE 0', ''), r.stderr)
    ok('user_consents: прямые изменения не создали и не стёрли строки', st.q(f"select count(*) from user_consents where uid in ('{W}');") == '0' and st.q(f"select count(*) from user_consents where uid='{N}';") == '1')
    r = st.as_user(W, f"select count(*) from user_consents where uid in ('{N}','{O}');")
    ok('чужое согласие не видно (RLS)', last(r) == '0', r.stdout + r.stderr)
    r = st.run("begin; set local role anon; select public.record_consent(true,true); commit;")
    ok('гость не вызывает record_consent', r.returncode != 0, r.stdout)
    r = st.run("begin; set local role anon; select public.export_my_data(); commit;")
    ok('гость не вызывает export_my_data', r.returncode != 0 and 'permission denied' in r.stderr, r.stderr)
    r = st.run("begin; set local role anon; select public.withdraw_religious_consent(); commit;")
    ok('гость не вызывает withdraw_religious_consent', r.returncode != 0, r.stdout)
    r = st.run("begin; set local role anon; select count(*) from user_consents; commit;")
    ok('гость не читает user_consents', r.returncode != 0, r.stdout)
    r = st.run(f"begin; set local role authenticated; select public.record_consent(true,true); commit;")
    ok('без сессии (auth.uid() пуст) record_consent отказывает', r.returncode != 0 and 'not authenticated' in r.stderr, r.stderr)

    # --- экспорт
    st.must(f"insert into follows(follower,followee) values ('{N}','{W}'),('{W}','{N}');")
    r = st.as_user(N, "select public.export_my_data();")
    try:
        j = json.loads(last(r))
    except Exception as e:
        j = {}
    d = j.get('data', {})
    ok('экспорт: формат и аккаунт', j.get('format') == 'sobranie-export-1' and j.get('account', {}).get('id') == N and j['account'].get('email'), r.stderr + r.stdout[:200])
    ok('экспорт: профиль, молитва, пост, согласие, подписка пользователя', len(d.get('profiles', [])) == 1 and len(d.get('prayers', [])) == 1 and len(d.get('posts', [])) == 1
       and len(d.get('user_consents', [])) == 1 and len(d.get('follows', [])) == 1, {k: len(v) for k, v in d.items()})
    txt = last(r)
    ok('экспорт: нет хеша пароля и служебных таблиц', 'encrypted_password' not in txt and 'auth_otp' not in txt and 'sob_private' not in txt)
    ok('экспорт: нет чужих подписчиков и чужих блокировок', all(f.get('follower') == N for f in d.get('follows', [])) and d.get('blocks', []) == [])
    r = st.as_user(N, "select public.export_my_data();")
    ok('экспорт: повтор в течение минуты — rate_limited', r.returncode != 0 and 'rate_limited' in r.stderr, r.stderr)
    st.must(f"update sob_private.export_rate set at = now() - interval '2 minutes' where uid='{N}';")
    r = st.as_user(N, "select public.export_my_data();")
    ok('экспорт: через минуту снова работает', r.returncode == 0, r.stderr)
    r = st.as_user(W, "select public.export_my_data();")
    jw = json.loads(last(r)); dw = jw.get('data', {})
    ok('экспорт другого пользователя не содержит данных N', 'пост Нины' not in last(r) and 'молитва' not in last(r), last(r)[:200])
    ok('экспорт: свой follower — да, чужой followee (N подписан на W) — нет', len(dw.get('follows', [])) == 1 and all(f.get('follower') == W for f in dw.get('follows', [])))
    st.as_user(W, f"insert into blocks(uid,blocked) values ('{W}','{N}');")
    ok('блокировка W записана', st.q(f"select count(*) from blocks where uid='{W}';") == '1')
    st.must(f"update sob_private.export_rate set at = now() - interval '2 minutes' where uid='{N}';")
    r = st.as_user(N, "select public.export_my_data();")
    ok('экспорт N: чужая блокировка N (blocks.blocked) не попадает', json.loads(last(r))['data'].get('blocks') == [], last(r)[:200])

    # --- покрытие: каждая ссылка на auth.users отнесена к экспорту или к исключениям
    fk = set(st.q("select c.conrelid::regclass::text||'.'||a.attname from pg_constraint c join pg_attribute a on a.attrelid=c.conrelid and a.attnum=any(c.conkey) "
                  "where c.contype='f' and c.confrelid='auth.users'::regclass and c.connamespace='public'::regnamespace;").split('\n'))
    body = st.q("select pg_get_functiondef('public.export_my_data()'::regprocedure);")
    exported = {f'{t}.{c}' for t, c in re.findall(r"\['(\w+)','(\w+)'\]", body)}
    EXCLUDED = {'follows.followee': 'чужие подписки на пользователя', 'blocks.blocked': 'кто заблокировал других — не о пользователе',
                'reports.target_uid': 'жалобы других на пользователя (личность заявителя)', 'reports.handled_by': 'ид модератора',
                'bug_reports.handled_by': 'ид администратора', 'user_sanctions.by': 'ид модератора'}
    ok('покрытие: все таблицы со ссылкой на auth.users классифицированы (экспорт или исключение)', fk <= exported | set(EXCLUDED), sorted(fk - exported - set(EXCLUDED)))
    ok('покрытие: экспорт не обещает несуществующих колонок (push_subscriptions появится с миграцией 033)', exported - {'push_subscriptions.uid'} <= fk, sorted(exported - fk))

    # --- удаление аккаунта убирает согласие
    r = st.as_user(N, "select public.delete_me();")
    ok('delete_me убирает строку согласия (каскад)', r.returncode == 0 and st.q(f"select count(*) from user_consents where uid='{N}';") == '0', r.stderr)

    # --- откат и повтор
    before = st.q("select count(*) from pg_proc where proname in ('record_consent','withdraw_religious_consent','export_my_data','consent_required');")
    st.must(open(os.path.join(MIGD, '032_rollback.sql'), encoding='utf-8').read(), 'откат 032')
    ok('откат: функции и таблица удалены', st.q("select count(*) from pg_proc where proname in ('record_consent','withdraw_religious_consent','export_my_data','consent_required');") == '0'
       and st.q("select to_regclass('public.user_consents') is null;") == 't' and before == '4')
    r = st.as_user(W, pubs['prayers'].format(u=W))
    ok('после отката публикация снова не требует согласия', r.returncode == 0, r.stderr)
    st.must(open(os.path.join(MIGD, '032_consents_export.sql'), encoding='utf-8').read(), 'повтор 032')
    ok('повторное применение после отката проходит', st.q("select count(*) from pg_proc where proname in ('record_consent','withdraw_religious_consent','export_my_data','consent_required');") == '4')
    st.must(open(os.path.join(MIGD, '032_consents_export.sql'), encoding='utf-8').read(), 'идемпотентность 032')
    ok('повтор поверх применённой проходит (идемпотентно)', True)

print(f'ИТОГО {sum(res)} / {len(res)}')
sys.exit(0 if all(res) else 1)
