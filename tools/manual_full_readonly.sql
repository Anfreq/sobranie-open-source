-- «Собрание» — полные значения для проверки sobranie-test (ТОЛЬКО ЧТЕНИЕ, ничего не меняет).
-- Вставьте целиком в SQL Editor проекта sobranie-test (ID abcdefghijklmnopqrst) и нажмите Run.
-- Результат: таблица (check, value). Скопируйте значения каждой строки целиком.
select 'A1 полный текст условия m_read' as check,
       coalesce((select qual from pg_policies where schemaname='public' and tablename='meets' and policyname='m_read'),'НЕТ ПОЛИТИКИ') as value
union all
select 'A1b все политики на meets (имя: команда)',
       coalesce((select string_agg(policyname||': '||cmd, ' | ' order by policyname) from pg_policies where schemaname='public' and tablename='meets'),'нет')
union all
select 'B2 полный список колонок meets для anon',
       coalesce((select string_agg(column_name, ',' order by column_name) from information_schema.column_privileges where table_schema='public' and table_name='meets' and grantee='anon' and privilege_type='SELECT'),'нет')
union all
select 'B2b полный список колонок meets для authenticated',
       coalesce((select string_agg(column_name, ',' order by column_name) from information_schema.column_privileges where table_schema='public' and table_name='meets' and grantee='authenticated' and privilege_type='SELECT'),'нет')
union all
select 'D1 полный список триггеров meets и profiles',
       coalesce((select string_agg(tgrelid::regclass::text||': '||tgname, ' | ' order by tgrelid::regclass::text, tgname) from pg_trigger where not tgisinternal and tgrelid::regclass::text in ('meets','profiles')),'нет')
union all
select 'C4 колонки profiles для anon (проверка 016)',
       coalesce((select string_agg(column_name, ',' order by column_name) from information_schema.column_privileges where table_schema='public' and table_name='profiles' and grantee='anon' and privilege_type='SELECT'),'нет');
