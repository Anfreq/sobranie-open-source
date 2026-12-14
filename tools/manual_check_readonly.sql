-- «Собрание» — ручная проверка sobranie-test (ТОЛЬКО ЧТЕНИЕ, ничего не меняет).
-- Вставьте целиком в SQL Editor проекта sobranie-test (ID abcdefghijklmnopqrst) и нажмите Run.
-- Результат: одна таблица (check, value). Пришлите её целиком.
select 'A1 m_read на meets (условие видимости)' as check,
       coalesce((select qual from pg_policies where schemaname='public' and tablename='meets' and policyname='m_read'),'НЕТ ПОЛИТИКИ') as value
union all
select 'A2 есть ли 021 (условие приглашений в m_read)',
       case when exists (select 1 from pg_policies where schemaname='public' and tablename='meets' and policyname='m_read' and qual like '%invite%') then 'ДА' else 'НЕТ' end
union all
select 'B1 собрания vis=invite без группы (всего)',
       (select count(*)::text from public.meets where vis='invite' and cell_id is null)
union all
select 'B2 колонки meets, доступные anon (SELECT)',
       coalesce((select string_agg(column_name, ',' order by column_name) from information_schema.column_privileges where table_schema='public' and table_name='meets' and grantee='anon' and privilege_type='SELECT'),'нет')
union all
select 'C1 права anon на колонки profiles',
       coalesce((select string_agg(column_name, ',' order by column_name) from information_schema.column_privileges where table_schema='public' and table_name='profiles' and grantee='anon' and privilege_type='SELECT'),'нет')
union all
select 'C2 is_creator: тело функции',
       (select prosrc from pg_proc p join pg_namespace n on n.oid=p.pronamespace where n.nspname='public' and p.proname='is_creator' limit 1)
union all
select 'C3 число записей в app_admins',
       (select count(*)::text from public.app_admins)
union all
select 'D1 триггеры на meets и profiles (имена)',
       coalesce((select string_agg(tgname, ',' order by tgname) from pg_trigger where not tgisinternal and tgrelid::regclass::text in ('meets','profiles')),'нет')
union all
select 'E1 резервные схемы backup_020_*',
       (select count(*)::text from pg_namespace where nspname like 'backup_020%');
