-- Диагностика прав и каскадов для теста RLS (sobranie-test). ТОЛЬКО ЧТЕНИЕ: один select, ничего не меняет.
-- Запускать в SQL Editor проекта sobranie-test (abcdefghijklmnopqrst). Не в рабочей базе. Ключи и пароли не нужны.
-- Результат — одна строка JSON: скопируйте ячейку целиком.
select json_build_object(
  'роли', (select json_agg(json_build_object('роль', rolname, 'bypassrls', rolbypassrls, 'суперпользователь', rolsuper)
                           order by rolname)
           from pg_roles where rolname in ('service_role', 'anon', 'authenticated', 'postgres')),
  'гранты_service_role', (select coalesce(json_agg(json_build_object('таблица', g.table_name, 'права', g.privs)
                                                  order by g.table_name), '[]'::json)
           from (select table_name, string_agg(privilege_type, ',' order by privilege_type) as privs
                 from information_schema.role_table_grants
                 where table_schema = 'public' and grantee = 'service_role'
                 group by table_name) g),
  'права_по_умолчанию', (select coalesce(json_agg(json_build_object('роль', defaclrole::regrole::text,
                                                                  'схема', case when defaclnamespace = 0 then 'все схемы' else defaclnamespace::regnamespace::text end,
                                                                  'тип', defaclobjtype::text,
                                                                  'права', defaclacl::text)), '[]'::json)
           from pg_default_acl),
  'pro_entitlements_существует', to_regclass('public.pro_entitlements') is not null,
  'rls', (select json_agg(json_build_object('таблица', relname, 'rls', relrowsecurity, 'force', relforcerowsecurity)
                          order by relname)
          from pg_class where oid in ('public.meets'::regclass, 'public.chats'::regclass, 'public.chat_members'::regclass)),
  'внешние_ключи', (select coalesce(json_agg(json_build_object(
                        'таблица', c.conrelid::regclass::text,
                        'колонка', a.attname,
                        'ссылается_на', c.confrelid::regclass::text,
                        'при_удалении', case c.confdeltype
                                          when 'c' then 'cascade' when 'a' then 'no action'
                                          when 'r' then 'restrict' when 'n' then 'set null'
                                          when 'd' then 'set default' else c.confdeltype::text end)
                      order by c.conrelid::regclass::text, a.attname), '[]'::json)
           from pg_constraint c
           join pg_attribute a on a.attrelid = c.conrelid and a.attnum = any(c.conkey)
           where c.contype = 'f'
             and c.confrelid in ('auth.users'::regclass, 'public.meets'::regclass, 'public.chats'::regclass)),
  'триггеры_meets', (select coalesce(json_agg(tgname order by tgname), '[]'::json)
                     from pg_trigger where tgrelid = 'public.meets'::regclass and not tgisinternal),
  'функции', (select coalesce(json_agg(json_build_object(
                  'функция', p.oid::regprocedure::text,
                  'security_definer', p.prosecdef,
                  'владелец', pg_get_userbyid(p.proowner),
                  'service_role_может', has_function_privilege('service_role', p.oid, 'EXECUTE'),
                  'anon_может', has_function_privilege('anon', p.oid, 'EXECUTE')) order by p.proname), '[]'::json)
              from pg_proc p join pg_namespace n on n.oid = p.pronamespace
              where n.nspname = 'public'
                and p.proname in ('guard_meet_geo', 'guard_meet_place', 'on_meet_new', 'coarse_lat', 'coarse_lng',
                                  'meet_is_private', 'meet_is_private_m')),
  'политики', (select coalesce(json_agg(json_build_object('таблица', tablename, 'политика', policyname, 'команда', cmd)
                                        order by tablename, policyname), '[]'::json)
               from pg_policies where schemaname = 'public' and tablename in ('chats', 'chat_members', 'meets')),
  'колонки_meets', (select coalesce(json_agg(json_build_object('колонка', column_name, 'nullable', is_nullable,
                                                             'по_умолчанию', column_default)
                                             order by ordinal_position), '[]'::json)
                    from information_schema.columns where table_schema = 'public' and table_name = 'meets')
) as результат;
