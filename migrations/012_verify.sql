-- Проверка после 012 (редакция 2), только чтение. Все строки должны вернуть true.
-- (Те же проверки уже выполнены внутри миграции перед commit — это повторная, ручная.)
select 'собраний столько же' chk, (select count(*) from public.meets) = (select count(*) from backup_20261202_012.meets) ok
union all select 'заявок столько же и те же статусы', not exists(
  (select status, count(*) from public.meet_reqs group by 1) except (select status, count(*) from backup_20261202_012.meet_reqs group by 1))
  and (select count(*) from public.meet_reqs) = (select count(*) from backup_20261202_012.meet_reqs)
union all select 'ячеек и участников столько же', (select count(*) from public.cells) = (select count(*) from backup_20261202_012.cells)
  and (select count(*) from public.cell_members) = (select count(*) from backup_20261202_012.cell_members)
union all select 'адреса собраний сохранены', not exists(
  select 1 from backup_20261202_012.meet_private b left join public.meet_private p using (meet_id) where p.meet_id is null or p.addr is distinct from b.addr)
union all select 'точные точки бывших открытых собраний сохранены в meet_private', not exists(
  select 1 from backup_20261202_012.meets b where not public.meet_is_private(b.place_kind, b.vis) and b.lat is not null
    and not exists(select 1 from public.meet_private p where p.meet_id = b.id and p.lat is not null))
union all select 'без согласия публично только квадрат (собрания)', not exists(
  select 1 from public.meets where public.meet_is_private_m(place_kind, vis, loc_exact) and lat is not null
    and (lat <> public.coarse_lat(lat) or lng <> public.coarse_lng(lng)))
union all select 'без согласия публично только квадрат (ячейки)', not exists(
  select 1 from public.cells where (access <> 'open' or not loc_exact) and lat is not null
    and (lat <> public.coarse_lat(lat) or lng <> public.coarse_lng(lng)))
union all select 'у всех старых записей согласия нет', not exists(select 1 from public.meets m join backup_20261202_012.meets b using (id) where m.loc_exact)
union all select 'RLS на meet_private и cell_private', (select relrowsecurity from pg_class where oid = 'public.meet_private'::regclass)
  and (select relrowsecurity from pg_class where oid = 'public.cell_private'::regclass)
union all select 'резервная схема закрыта от приложения', not has_schema_privilege('anon', 'backup_20261202_012', 'usage')
  and not has_schema_privilege('authenticated', 'backup_20261202_012', 'usage');
