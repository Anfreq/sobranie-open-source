-- Шаг 1 перед 012/013: проверка актуальной схемы рабочей базы. ТОЛЬКО ЧТЕНИЕ — ничего не меняет.
-- Только SELECT (без begin/commit, чтобы SQL Editor показал таблицу результатов).
-- Запуск: Supabase → SQL Editor → вставить целиком → Run. Ожидается: в каждой строке ok = true.
-- Если хоть одна строка false — миграции НЕ применять, прислать результат.
with need(t, c) as (values
  ('meets','id'),('meets','uid'),('meets','vis'),('meets','place_kind'),('meets','lat'),('meets','lng'),('meets','capacity'),
  ('meets','place_note'),('meets','place_photo'),
  ('meet_private','meet_id'),('meet_private','addr'),('meet_private','lat'),('meet_private','lng'),
  ('meet_reqs','meet_id'),('meet_reqs','uid'),('meet_reqs','status'),('meet_invites','meet_id'),('meet_invites','uid'),
  ('cells','id'),('cells','leader'),('cells','access'),('cells','lat'),('cells','lng'),
  ('cell_members','cell_id'),('cell_members','uid'),('cell_members','status'))
select 'столбец ' || t || '.' || c as chk,
       exists(select 1 from information_schema.columns where table_schema = 'public' and table_name = t and column_name = c) as ok
  from need
union all select 'функция coarse_lat', to_regprocedure('public.coarse_lat(double precision)') is not null
union all select 'функция coarse_lng', to_regprocedure('public.coarse_lng(double precision)') is not null
union all select 'функция meet_is_private', to_regprocedure('public.meet_is_private(text,text)') is not null
union all select 'функция is_cell_staff', to_regprocedure('public.is_cell_staff(bigint)') is not null
union all select 'функция can_see_addr', to_regprocedure('public.can_see_addr(bigint)') is not null
union all select 'триггер meet_geo_guard', exists(select 1 from pg_trigger where tgname = 'meet_geo_guard' and not tgisinternal)
union all select 'RLS включён на meet_private', coalesce((select relrowsecurity from pg_class where oid = to_regclass('public.meet_private')), false)
union all select '012 ещё не применена (нет meets.loc_exact)', not exists(select 1 from information_schema.columns where table_schema = 'public' and table_name = 'meets' and column_name = 'loc_exact')
union all select '013 ещё не применена (нет meet_place_private)', to_regclass('public.meet_place_private') is null
union all select 'резервных схем 2026-12-02 ещё нет', not exists(select 1 from pg_namespace where nspname like 'backup_20261202%')
union all select 'все таблицы public под RLS', not exists(select 1 from pg_class c join pg_namespace n on n.oid = c.relnamespace
                                                          where n.nspname = 'public' and c.relkind = 'r' and not c.relrowsecurity)
union all select 'Storage: публичных бакетов нет', not exists(select 1 from storage.buckets where public)
union all select 'для сведения: собраний ' || (select count(*) from public.meets) || ', заявок ' || (select count(*) from public.meet_reqs)
                 || ', адресов ' || (select count(*) from public.meet_private) || ', ячеек ' || (select count(*) from public.cells)
                 || ', участников ячеек ' || (select count(*) from public.cell_members), true
union all select 'для сведения: открытых собраний с точной точкой сейчас ' ||
                 (select count(*) from public.meets where not public.meet_is_private(place_kind, vis) and lat is not null), true;
