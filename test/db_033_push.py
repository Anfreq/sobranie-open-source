"""Миграция 033: Web Push (подписки, очередь без текста, права, лимиты, отзыв согласия, каскад, откат).
Изолированный PostgreSQL (/tmp), рабочая база не затрагивается. Запуск: python3 test/db_033_push.py"""
import sys, re, json, os
from pgstand import Stand
A, B, C = ('00000000-0000-0000-0000-0000000000%s' % x for x in ('a1', 'b2', 'c3'))
res = []
def ok(k, c, note=''):
    res.append(bool(c)); print(('✓ ' if c else '✗ ') + k + ((' — ' + str(note)[:300]) if note and not c else ''))
MIGD = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'migrations')
EXTRA = ['026_meet_capacity_lock.sql', '027_otp_rate_limit.sql', '028_delete_me.sql', '029_reports_moderation.sql', '030_bug_reports.sql',
         '031_blocks_bans_purge.sql', '032_consents_export.sql', '033_web_push.sql']
last = lambda r: (r.stdout.strip().split('\n') or [''])[-1]
EP = lambda n: f'https://fcm.googleapis.com/fcm/send/device-{n}-abcdefghijklmnop'
K, AU = 'BNcRdreALm' + 'x' * 60, 'tBHItJI5svbpez7KI4CCXg'
sub = lambda ep, c='null', ua="'android'": f"select public.push_subscribe('{ep}', '{K}', '{AU}', {ua}, {c});"
n_subs = lambda: int(st.q('select count(*) from push_subscriptions;'))
n_out = lambda u: int(st.q(f"select count(*) from sob_private.push_outbox where uid='{u}';"))
with Stand(port='5546', name='push033', extra=EXTRA) as st:
    st.users([A, B, C])
    st.must(f"update auth.users set created_at = now() - interval '2 days';")
    # --- подписка
    r = st.as_user(A, sub(EP(1)))
    ok('подписка: хороший адрес принят', r.returncode == 0 and n_subs() == 1, r.stderr)
    bad = ['http://fcm.googleapis.com/fcm/send/abcdefghijklmnopqrstuvwxyz', 'https://evil.example/fcm/send/abcdefghijklmnopqrstuvwxyz',
           'https://fcm.googleapis.com.evil.example/x/abcdefghijklmnopqrstuvwxyz', 'https://evil.example/fcm.googleapis.com/abcdefghijklmnopqrstuvwxyz',
           'https://127.0.0.1/abcdefghijklmnopqrstuvwxyz', 'https://169.254.169.254/latest/meta-data/abcdefghijklmnop', 'https://localhost/abcdefghijklmnopqrstuvwxyz']
    rej = [e for e in bad if st.as_user(A, sub(e)).returncode == 0]
    ok('подписка: чужие, внутренние и http-адреса отклоняются (защита от подмены адреса)', not rej, rej)
    for good in ('https://updates.push.services.mozilla.com/wpush/v2/abcdefghijklmnop', 'https://web.push.apple.com/QabcdefghijklmnopQ', 'https://wns2-par02p.notify.windows.com/w/?token=abcdefghijklmn'):
        r = st.as_user(B, sub(good)); ok(f'подписка: служба принята ({good.split("/")[2]})', r.returncode == 0, r.stderr)
    st.must('delete from push_subscriptions where uid=' + f"'{B}';")
    r = st.as_user(A, sub(EP(2), c="'bogus'")); ok('подписка: неизвестная категория отклонена', r.returncode != 0 and 'bad_category' in r.stderr, r.stderr)
    r = st.as_user(A, "select public.push_subscribe('" + EP(2) + "', 'short', 'short', 'ios', null);")
    ok('подписка: слишком короткие ключи отклоняются', r.returncode != 0)
    r = st.run(f"begin; set local role anon; select public.push_subscribe('{EP(3)}','{K}','{AU}','ios',null); commit;")
    ok('подписка: гость не может', r.returncode != 0, r.stderr)
    # --- права
    r = st.as_user(A, 'select endpoint from push_subscriptions;'); ok('пользователь не читает адрес подписки', r.returncode != 0 and 'permission denied' in r.stderr, r.stderr)
    r = st.as_user(A, 'select p256dh from push_subscriptions;'); ok('пользователь не читает ключи подписки', r.returncode != 0 and 'permission denied' in r.stderr)
    r = st.as_user(A, 'select id, cats, ua_class from push_subscriptions;'); ok('пользователь видит свои устройства (id, категории, тип)', r.returncode == 0 and last(r) != '' , r.stderr)
    r = st.as_user(B, 'select id from push_subscriptions;'); ok('B не видит подписки A (RLS)', r.returncode == 0 and r.stdout.strip() == '', r.stdout)
    for what, sql in (('вставку', f"insert into push_subscriptions(uid,endpoint,p256dh,auth) values ('{A}','{EP(9)}','{K}','{AU}');"),
                      ('правку', "update push_subscriptions set cats='{}';"), ('удаление', 'delete from push_subscriptions;')):
        r = st.as_user(A, sql); ok(f'прямую {what} в таблице подписок клиенту нельзя', r.returncode != 0, r.stdout)
    for fn in ('push_claim(int)', 'push_report(bigint[],bigint[],bigint[],bigint[])', 'push_stats()'):
        a = st.q(f"select has_function_privilege('authenticated','public.{fn}','execute') or has_function_privilege('anon','public.{fn}','execute');")
        s = st.q(f"select has_function_privilege('service_role','public.{fn}','execute');")
        ok(f'{fn.split("(")[0]}: только service_role', a == 'f' and s == 't')
    ok('очередь push_outbox закрыта для клиентов', st.q("select has_table_privilege('authenticated','sob_private.push_outbox','select') or has_table_privilege('anon','sob_private.push_outbox','select');") == 'f')
    # --- лимит устройств и перенос
    for i in range(10, 17): st.as_user(A, sub(EP(i)))
    ok('не больше 5 устройств на человека (старые снимаются)', int(st.q(f"select count(*) from push_subscriptions where uid='{A}';")) == 5)
    r = st.as_user(B, sub(EP(16))); ok('тот же адрес у другого пользователя переходит к нему (устройство сменило владельца), у A его нет',
        r.returncode == 0 and st.q(f"select count(*) from push_subscriptions where endpoint='{EP(16)}' and uid='{B}';") == '1')
    st.must("delete from push_subscriptions;")
    # --- очередь без текста
    st.as_user(A, sub(EP(1)))
    st.must(f"select public.notify('{A}','meet_req','Новая заявка','Иван — хочет прийти','meet:1');")
    ok('уведомление → в очереди категория, ТЕКСТА в очереди нет', n_out(A) == 1 and st.q(f"select cat from sob_private.push_outbox where uid='{A}';") == 'meets'
       and st.q("select count(*) from information_schema.columns where table_schema='sob_private' and table_name='push_outbox' and column_name in ('title','body','t','ref','text');") == '0')
    st.must(f"select public.notify('{B}','meet_req','x','y','meet:1');")
    ok('у кого нет подписки — очереди нет', n_out(B) == 0)
    st.must(f"select public.notify('{A}','weird_kind','x','y',null);")
    ok('неизвестный вид уведомления в push не уходит', n_out(A) == 1)
    st.as_user(A, "select public.push_set_cats('" + EP(1) + "', 'moderation');")
    st.must(f"select public.notify('{A}','meet_req','x','y','meet:2');")
    ok('категория отключена пользователем — в очереди нет', n_out(A) == 1)
    st.must(f"select public.notify('{A}','moderation','Предупреждение','текст','report:1');")
    ok('категория включена — в очереди есть', n_out(A) == 2)
    # отзыв религиозного согласия: собрания не отправляются, модерация — да
    st.as_user(A, "select public.push_set_cats('" + EP(1) + "', 'meets,cells,moderation');")
    st.must(f"insert into user_consents(uid, age16_at, religious_at, religious_withdrawn_at) values ('{A}', now(), now() - interval '1 hour', now());")
    st.must(f"select public.notify('{A}','cell','Приглашение','x','cell:1'); select public.notify('{A}','meet_req','x','y','meet:3');")
    ok('отозвано согласие на религиозные данные: категории собраний и ячеек не отправляются', n_out(A) == 2)
    st.must(f"select public.notify('{A}','moderation','Ограничение','x',null);")
    ok('отозвано согласие: сообщения модерации по-прежнему приходят', n_out(A) == 3)
    # --- выдача и отчёт (как серверная функция)
    st.must("update sob_private.push_outbox set sent_at = now() where cat <> 'moderation';")
    cl = st.q("select oid, sid, endpoint from public.push_claim(50);").split('\n')
    ok('push_claim выдаёт сигналы с адресом подписки', len([x for x in cl if x]) == 2 and EP(1) in cl[0], cl)
    ok('сразу повторный push_claim пуст (аренда)', st.q("select count(*) from public.push_claim(50);") == '0')
    oids = [int(x.split('|')[0]) for x in cl if x]; sid = int(cl[0].split('|')[1])
    st.must(f"select public.push_report(array[{','.join(map(str, oids))}]::bigint[], array[{sid}]::bigint[], '{{}}', '{{}}');")
    ok('report: доставлено → отправлено, last_ok_at записан', st.q(f"select last_ok_at is not null from push_subscriptions where id={sid};") == 't'
       and st.q("select count(*) from sob_private.push_outbox where sent_at is null;") == '0')
    st.must(f"select public.push_report('{{}}', '{{}}', array[{sid}]::bigint[], '{{}}');")
    ok('report: служба ответила «подписки нет» (404/410) → подписка удалена', n_subs() == 0)
    st.as_user(A, sub(EP(1))); sid = int(st.q("select id from push_subscriptions;"))
    for _ in range(5): st.must(f"select public.push_report('{{}}', '{{}}', '{{}}', array[{sid}]::bigint[]);")
    st.must(f"select public.notify('{A}','moderation','Ещё','x',null);")
    ok('после 5 временных сбоев подписка больше не выбирается', st.q("select count(*) from public.push_claim(50);") == '0')
    # --- отписка
    st.as_user(A, sub(EP(2), ua="'ios'"))
    r = st.as_user(A, "select public.push_unsubscribe('" + EP(2) + "');"); ok('отписка устройства', r.returncode == 0 and st.q(f"select count(*) from push_subscriptions where endpoint='{EP(2)}';") == '0')
    r = st.as_user(B, "select public.push_unsubscribe('" + EP(1) + "');"); ok('B не может отписать устройство A', r.returncode == 0 and st.q(f"select count(*) from push_subscriptions where endpoint='{EP(1)}';") == '1')
    r = st.as_user(A, "select public.push_unsubscribe_all();"); ok('отписка всех устройств', r.returncode == 0 and n_subs() == 0)
    # --- выгрузка данных и покрытие
    st.as_user(A, sub(EP(1)))
    st.must("delete from sob_private.export_rate;")
    r = st.as_user(A, "select public.export_my_data();")
    ex = json.loads(last(r))['data'] if r.returncode == 0 else {}
    ok('выгрузка данных включает подписки на уведомления', len(ex.get('push_subscriptions', [])) == 1, r.stderr)
    fk = set(st.q("select c.conrelid::regclass::text||'.'||a.attname from pg_constraint c join pg_attribute a on a.attrelid=c.conrelid and a.attnum=any(c.conkey) "
                  "where c.contype='f' and c.confrelid='auth.users'::regclass and c.connamespace='public'::regnamespace;").split('\n'))
    body = st.q("select pg_get_functiondef('public.export_my_data()'::regprocedure);")
    exported = {f'{t}.{c}' for t, c in re.findall(r"\['(\w+)','(\w+)'\]", body)}
    EXCL = {'follows.followee', 'blocks.blocked', 'reports.target_uid', 'reports.handled_by', 'bug_reports.handled_by', 'user_sanctions.by'}
    ok('покрытие выгрузки: push_subscriptions.uid учтена, непокрытых связей нет', 'push_subscriptions.uid' in exported and fk <= exported | EXCL, sorted(fk - exported - EXCL))
    # --- удаление аккаунта: подписки и очередь исчезают
    st.must(f"select public.notify('{A}','moderation','Ещё','x',null);")
    r = st.as_user(A, "select public.delete_me();")
    ok('delete_me: подписки и очередь удалены (каскад)', r.returncode == 0 and n_subs() == 0 and n_out(A) == 0, r.stderr)
    # --- откат и повтор
    st.must(open(os.path.join(MIGD, '033_rollback.sql'), encoding='utf-8').read(), 'откат 033')
    ok('откат: таблица, очередь, функции и триггер удалены', st.q("select count(*) from pg_proc where proname like 'push\\_%' ;") == '0'
       and st.q("select to_regclass('public.push_subscriptions') is null and to_regclass('sob_private.push_outbox') is null;") == 't'
       and st.q("select count(*) from pg_trigger where tgname='push_enqueue';") == '0')
    ok('после отката уведомления создаются как раньше', st.run(f"select public.notify('{B}','follow','x','y',null);").returncode == 0)
    st.must(open(os.path.join(MIGD, '033_web_push.sql'), encoding='utf-8').read(), 'повтор 033')
    ok('повторное применение и повторный запуск не падают', st.run(open(os.path.join(MIGD, '033_web_push.sql'), encoding='utf-8').read()).returncode == 0)
print('\nИТОГО %d / %d' % (sum(res), len(res))); sys.exit(0 if all(res) else 1)
