"""Цепочка миграций 026→033: порядок, зависимости, откат в обратном порядке и повторное применение.
Изолированный PostgreSQL (/tmp), рабочая база и sobranie-test не затрагиваются. Запуск: python3 test/db_chain_026_033.py"""
import os, sys
from pgstand import Stand
MIG = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'migrations')
res = []
def ok(k, c, note=''):
    res.append(bool(c)); print(('✓ ' if c else '✗ ') + k + ((' — ' + str(note)[:300]) if note and not c else ''))
CH = ['026_meet_capacity_lock.sql', '027_otp_rate_limit.sql', '028_delete_me.sql', '029_reports_moderation.sql', '030_bug_reports.sql', '031_blocks_bans_purge.sql', '032_consents_export.sql', '033_web_push.sql']
RB = lambda n: open(os.path.join(MIG, f'{n}_rollback.sql'), encoding='utf-8').read()
SNAP = """select md5(coalesce(string_agg(x, '|' order by x), '')) from (
 select 'f:'||n.nspname||'.'||p.proname||'('||pg_get_function_identity_arguments(p.oid)||'):'||md5(p.prosrc) x from pg_proc p join pg_namespace n on n.oid=p.pronamespace where n.nspname in ('public','sob_private')
 union all select 'p:'||schemaname||'.'||tablename||'.'||policyname||':'||md5(coalesce(qual,'')||coalesce(with_check,'')) from pg_policies where schemaname in ('public','storage')
 union all select 't:'||table_schema||'.'||table_name from information_schema.tables where table_schema in ('public','sob_private')
 union all select 'g:'||table_schema||'.'||table_name||'.'||grantee||'.'||privilege_type from information_schema.table_privileges where table_schema in ('public','sob_private') and grantee in ('anon','authenticated')
 union all select 'trg:'||tgname from pg_trigger where not tgisinternal) s;"""
OBJ = {  # объект → миграция, которая его создаёт
 '033': ["select to_regclass('public.push_subscriptions') is not null", "select to_regprocedure('public.push_claim(integer)') is not null", "select to_regclass('sob_private.push_outbox') is not null"],
 '032': ["select to_regclass('public.user_consents') is not null", "select to_regprocedure('public.export_my_data()') is not null", "select to_regprocedure('public.record_consent(boolean,boolean,text)') is not null", "select to_regclass('sob_private.consent_cutover') is not null"],
 '031': ["select to_regprocedure('sob_private.blocked_either(uuid,uuid)') is not null", "select to_regclass('sob_private.ban_hashes') is not null", "select to_regclass('sob_private.storage_purge') is not null"],
 '030': ["select to_regclass('public.bug_reports') is not null"],
 '029': ["select to_regclass('public.user_sanctions') is not null"],
 '028': ["select to_regprocedure('public.delete_me()') is not null"],
 '027': ["select to_regclass('sob_private.otp_rate') is not null"],
}
def has(st, sql): return st.q(sql).strip().split('\n')[-1] == 't'
with Stand(port='5535', name='chain', extra=CH) as st:
    full = st.q(SNAP).strip().split('\n')[-1]
    ok('все восемь миграций применяются подряд на чистой базе', len(st.loaded) >= 8)
    ok('все объекты на месте после 033', all(has(st, s) for n in OBJ for s in OBJ[n]))
    # откат в обратном порядке: после отката N исчезают объекты N и остаются объекты ранних
    order = ['033', '032', '031', '030', '029', '028', '027']
    snaps = {}
    for i, n in enumerate(order):
        r = st.run(RB(n)); ok(f'откат {n} выполняется без ошибок', r.returncode == 0, r.stderr)
        ok(f'после отката {n} его объекты удалены', all(not has(st, s) for s in OBJ[n]))
        ok(f'после отката {n} объекты более ранних миграций целы', all(has(st, s) for m in order[i + 1:] for s in OBJ[m]))
        snaps[n] = st.q(SNAP).strip().split('\n')[-1]
    ok('откат всей цепочки меняет состояние базы (снимок отличается от полного)', snaps['027'] != full)
    # повторное применение даёт то же состояние, что и первое
    for f in CH[1:]:
        st.must(open(os.path.join(MIG, f), encoding='utf-8').read(), 'повтор ' + f)
    ok('повторное применение 027→033 после отката восстанавливает прежнее состояние (снимок совпадает)', st.q(SNAP).strip().split('\n')[-1] == full)
    # идемпотентность: повтор каждой миграции поверх применённой не ломается
    bad = [f for f in CH[1:] if st.run(open(os.path.join(MIG, f), encoding='utf-8').read()).returncode != 0]
    ok('повторный запуск каждой из 027–033 поверх применённой не падает (можно перезапускать после обрыва)', not bad, bad)
    ok('снимок после повторных запусков прежний', st.q(SNAP).strip().split('\n')[-1] == full)
# нарушение порядка: 031 без 029/030 должно падать понятно, а не оставлять половину
with Stand(port='5536', name='chain_ooo', extra=CH[:3]) as st:
    before = st.q(SNAP).strip().split('\n')[-1]
    r = st.run(open(os.path.join(MIG, CH[5]), encoding='utf-8').read())
    after = st.q(SNAP).strip().split('\n')[-1]
    ok('031 без 029 не применяется (ошибка) и ничего не оставляет наполовину', r.returncode != 0 and before == after, (r.stderr or 'прошла без ошибки')[:200])
with Stand(port='5537', name='chain_ooo2', extra=CH[:5]) as st:
    before = st.q(SNAP).strip().split('\n')[-1]
    r = st.run(open(os.path.join(MIG, CH[6]), encoding='utf-8').read())
    ok('032 без 031 не применяется (ошибка) и ничего не оставляет наполовину', r.returncode != 0 and before == st.q(SNAP).strip().split('\n')[-1], (r.stderr or 'прошла без ошибки')[:200])
with Stand(port='5538', name='chain_ooo3', extra=CH[:6]) as st:
    before = st.q(SNAP).strip().split('\n')[-1]
    r = st.run(open(os.path.join(MIG, CH[7]), encoding='utf-8').read())
    ok('033 без 032 не применяется (ошибка) и ничего не оставляет наполовину', r.returncode != 0 and before == st.q(SNAP).strip().split('\n')[-1], (r.stderr or 'прошла без ошибки')[:200])
print('\nИТОГО %d / %d' % (sum(res), len(res))); sys.exit(0 if all(res) else 1)
