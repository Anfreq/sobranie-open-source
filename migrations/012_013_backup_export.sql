-- Резервная копия ПЕРЕД 012 и 013 — только чтение, ничего не меняет.
-- Запускать в Supabase → SQL Editor по одному блоку; результат каждого блока (одна ячейка JSON) сохранить в файл
-- на ноутбуке: ~/sobranie-backup/2026-12-XX/<имя>.json. В файлах есть точные адреса — не публиковать, не пересылать.

-- 1) meets.json
select json_agg(m order by id) from public.meets m;
-- 2) meet_private.json (точные адреса!)
select json_agg(p order by meet_id) from public.meet_private p;
-- 3) meet_reqs.json
select json_agg(r) from public.meet_reqs r;
-- 4) cells.json
select json_agg(c order by id) from public.cells c;
-- 5) cell_members.json
select json_agg(x) from public.cell_members x;
-- 6) functions.json — определения функций, которые меняют 012 и 013
select json_agg(json_build_object('name', p.proname, 'def', pg_get_functiondef(p.oid)))
from pg_proc p join pg_namespace n on n.oid = p.pronamespace
where n.nspname = 'public' and p.proname in ('meet_is_private','guard_meet_geo','guard_cell_geo','can_see_addr','on_req_before','is_host','is_cell_staff');
-- 7) grants_policies.json — права и правила RLS затронутых таблиц
select json_build_object(
  'grants', (select json_agg(g) from information_schema.role_table_grants g where table_schema = 'public' and table_name in ('meets','meet_private','meet_reqs','cells','cell_members')),
  'policies', (select json_agg(p) from pg_policies p where schemaname = 'public' and tablename in ('meets','meet_private','meet_reqs','cells','cell_members')));
-- 8) контроль: число строк — сверить с файлами
select (select count(*) from public.meets) meets, (select count(*) from public.meet_private) meet_private,
       (select count(*) from public.meet_reqs) meet_reqs, (select count(*) from public.cells) cells, (select count(*) from public.cell_members) cell_members;
