"""Все пути подтверждения участия и вместимость собрания (изолированный PostgreSQL, миграции 001–024 + 026).

Пути: запись в открытое собрание с точным местом; запись приглашённых в собрание по приглашению;
одобрение заявок ведущим (wait → ok), в том числе одновременное; смешанно (запись + одобрение);
перенос подтверждённой заявки в другое (заполненное) собрание; подмена участника в заявке.
Запуск: python3 test/db_capacity_paths_test.py
"""
import sys
from pgstand import Stand

res = []
def ok(k, c, note=''):
    res.append(bool(c)); print(('✓ ' if c else '✗ ') + k + (('  — ' + str(note)[:300]) if note and not c else ''))

H = '00000000-0000-0000-0000-0000000d0001'
U = [f'00000000-0000-0000-0000-0000000d01{i:02d}' for i in range(1, 9)]
FULL = 'Мест больше нет'

with Stand(port='5471', name='cappaths', extra=['026_meet_capacity_lock.sql']) as st:
    st.users([H] + U)
    st.q(f"insert into cells(name,leader,access,about,rules,schedule,lat,lng,area) values ('Клетка','{H}','open','о','п','[]',54.3,10.1,'Ц');")
    cell = st.q("select id from cells limit 1;")
    def meet(title, vis, cap, exact=True):
        return st.q(f"insert into meets(uid,t,type,lat,lng,starts_at,vis,host,nick,cell_id,capacity,loc_exact) values "
                    f"('{H}','{title}','home',54.3,10.1,'2030-01-01T10:00:00Z','{vis}','В','в',{cell},{cap},{str(exact).lower()}) returning id;").splitlines()[0]
    okc = lambda m: int(st.q(f"select count(*) from meet_reqs where meet_id={m} and status='ok';"))

    # 1. собрание по приглашению: приглашённые записываются одновременно
    m1 = meet('По приглашению', 'invite', 2)
    st.q('insert into meet_invites(meet_id, uid, invited_by) values ' + ','.join(f"({m1},'{u}','{H}')" for u in U[:6]) + ';')
    errs = st.parallel_as([(u, f"insert into meet_reqs(meet_id, uid) values ({m1}, '{u}')") for u in U[:6]])
    ok('по приглашению, 6 одновременно при вместимости 2: подтверждено ровно 2', okc(m1) == 2, f'подтверждено {okc(m1)}')
    ok('по приглашению: 4 получили «Мест больше нет»', sum(FULL in e for e in errs) == 4, [e[:80] for e in errs if e])

    # 2. одобрение ведущим: 6 заявок «ждут», ведущий одобряет всех одновременно
    m2 = meet('С одобрением', 'approved', 2, exact=False)
    for u in U[:6]:
        r = st.as_user(u, f"insert into meet_reqs(meet_id, uid) values ({m2}, '{u}');")
        assert r.returncode == 0, r.stderr
    ok('одобрение: заявки создаются со статусом «ждёт»', st.q(f"select string_agg(distinct status, ',') from meet_reqs where meet_id={m2};") == 'wait')
    errs = st.parallel_as([(H, f"update meet_reqs set status='ok' where meet_id={m2} and uid='{u}'") for u in U[:6]])
    ok('одновременное одобрение 6 заявок при вместимости 2: подтверждено ровно 2', okc(m2) == 2, f'подтверждено {okc(m2)}')
    ok('одновременное одобрение: 4 одобрения отклонены', sum(FULL in e for e in errs) == 4, [e[:80] for e in errs if e])
    r = st.as_user(H, f"update meet_reqs set status='ok' where meet_id={m2} and uid='{U[6]}';")
    st.as_user(U[6], f"insert into meet_reqs(meet_id, uid) values ({m2}, '{U[6]}');")
    r = st.as_user(H, f"update meet_reqs set status='ok' where meet_id={m2} and uid='{U[6]}';")
    ok('одобрение после заполнения отклоняется', r.returncode != 0 and FULL in r.stderr, r.stderr[:150])

    # 3. смешанно: запись в открытое собрание + одобрение ведущим в одно время (вместимость 3)
    m3 = meet('Открытое', 'all', 3)
    st.q(f"update meets set vis='approved' where id={m3};")
    for u in U[:3]:
        st.as_user(u, f"insert into meet_reqs(meet_id, uid) values ({m3}, '{u}');")   # ждут
    st.q(f"update meets set vis='all' where id={m3};")
    jobs = [(H, f"update meet_reqs set status='ok' where meet_id={m3} and uid='{u}'") for u in U[:3]] + \
           [(u, f"insert into meet_reqs(meet_id, uid) values ({m3}, '{u}')") for u in U[3:7]]
    st.parallel_as(jobs)
    ok('смешанно (одобрения + новые записи одновременно), вместимость 3: подтверждено не больше 3', okc(m3) == 3, f'подтверждено {okc(m3)}')

    # 4. перенос подтверждённой заявки в другое собрание (ведущий обоих)
    full = meet('Полное', 'all', 1)
    st.as_user(U[7], f"insert into meet_reqs(meet_id, uid) values ({full}, '{U[7]}');")
    src_m = meet('Источник', 'all', 5)
    st.as_user(U[0], f"insert into meet_reqs(meet_id, uid) values ({src_m}, '{U[0]}');")
    r = st.as_user(H, f"update meet_reqs set meet_id={full} where meet_id={src_m} and uid='{U[0]}';")
    ok('перенос подтверждённой заявки в заполненное собрание запрещён', r.returncode != 0 and okc(full) == 1, f'код {r.returncode}, в полном {okc(full)}: {r.stderr[:120]}')

    # 5. подмена участника в заявке ведущим
    r = st.as_user(H, f"update meet_reqs set uid='{U[5]}' where meet_id={src_m} and uid='{U[0]}';")
    ok('подмена участника в заявке запрещена', r.returncode != 0 and st.q(f"select count(*) from meet_reqs where meet_id={src_m} and uid='{U[0]}';") == '1', r.stderr[:120])

    # 6. обычная смена статуса ведущим по-прежнему работает (отклонить и снова одобрить)
    r1 = st.as_user(H, f"update meet_reqs set status='no' where meet_id={src_m} and uid='{U[0]}';")
    r2 = st.as_user(H, f"update meet_reqs set status='ok' where meet_id={src_m} and uid='{U[0]}';")
    ok('смена статуса ведущим работает (отклонить → одобрить)', r1.returncode == 0 and r2.returncode == 0 and okc(src_m) == 1, (r1.stderr + r2.stderr)[:200])

    # 7. счётчик «идут» совпадает с числом подтверждённых
    bad = st.q("select count(*) from meets m where going is distinct from (select count(*) from meet_reqs r where r.meet_id=m.id and r.status='ok');")
    ok('счётчик going у всех собраний совпадает с числом подтверждённых', bad == '0', bad)

print(f'ИТОГО {sum(res)} / {len(res)}')
sys.exit(0 if res and all(res) else 1)
