-- «Собрание»: полная диагностика sobranie-test ДО и ПОСЛЕ плана миграций 020–024.
-- ТОЛЬКО ЧТЕНИЕ: один select, ничего не меняет. Вставлять в SQL Editor проекта sobranie-test (abcdefghijklmnopqrst).
-- Результат — один JSON в колонке «результат».
select json_build_object(
  'версия_сервера', current_setting('server_version'),
  -- миграция 020
  'host_public_колонка', exists(select 1 from information_schema.columns
                                where table_schema = 'public' and table_name = 'meets' and column_name = 'host_public'),
  'meet_hosts_функция', to_regprocedure('public.meet_hosts(bigint[])') is not null,
  'host_читает_anon', has_column_privilege('anon', 'public.meets', 'host', 'SELECT'),
  'host_читает_authenticated', has_column_privilege('authenticated', 'public.meets', 'host', 'SELECT'),
  'nick_читает_anon', has_column_privilege('anon', 'public.meets', 'nick', 'SELECT'),
  'функция_is_host', to_regprocedure('public.is_host(bigint)') is not null,
  -- миграция 021: политика m_read; признак — слово invite в условии видимости
  'm_read_условие', (select pg_get_expr(polqual, polrelid) from pg_policy
                     where polrelid = 'public.meets'::regclass and polname = 'm_read'),
  'm_read_содержит_invite', coalesce((select strpos(pg_get_expr(polqual, polrelid), 'invite') > 0 from pg_policy
                     where polrelid = 'public.meets'::regclass and polname = 'm_read'), false),
  'таблица_приглашений', to_regclass('public.meet_invites') is not null,
  'функция_is_invited', to_regprocedure('public.is_invited(bigint)') is not null,
  'функция_is_creator', to_regprocedure('public.is_creator()') is not null,
  'функция_is_cell_viewer', to_regprocedure('sob_private.is_cell_viewer(bigint)') is not null,
  -- миграция 022
  'auth_otp_таблица', to_regclass('public.auth_otp') is not null,
  'auth_otp_lookup_функция', to_regprocedure('public.auth_otp_lookup(text)') is not null,
  -- миграция 023
  'pro_entitlements_таблица', to_regclass('public.pro_entitlements') is not null,
  'is_pro_функция', to_regprocedure('public.is_pro()') is not null,
  'pro_архив_023', to_regclass('public.pro_entitlements_archive_023') is not null,
  -- миграция 024
  'снимок_024', to_regnamespace('backup_024_20261211') is not null,
  -- резервные схемы
  'резерв_020', to_regnamespace('backup_020_20261208') is not null,
  'резерв_021', to_regnamespace('backup_021_20261208') is not null,
  -- опасные права API-ролей и PUBLIC на таблицах public (TRUNCATE, REFERENCES, TRIGGER, MAINTAIN)
  'опасные_права', (select coalesce(json_agg(json_build_object(
                        'таблица', c.relname,
                        'роль', case when a.grantee = 0 then 'PUBLIC' else pg_get_userbyid(a.grantee) end,
                        'право', a.privilege_type) order by c.relname, a.privilege_type), '[]'::json)
                    from pg_class c
                    join pg_namespace n on n.oid = c.relnamespace,
                    lateral aclexplode(c.relacl) a
                    where n.nspname = 'public' and c.relkind in ('r', 'p')
                      and a.privilege_type in ('TRUNCATE', 'REFERENCES', 'TRIGGER', 'MAINTAIN')
                      and (a.grantee = 0 or pg_get_userbyid(a.grantee) in ('anon', 'authenticated', 'service_role'))),
  -- права по умолчанию для таблиц public (то, что получит новая таблица)
  'права_по_умолчанию', (select coalesce(json_agg(json_build_object(
                        'роль', d.defaclrole::regrole::text,
                        'схема', case when d.defaclnamespace = 0 then 'все схемы' else d.defaclnamespace::regnamespace::text end,
                        'права', d.defaclacl::text) order by d.defaclrole::regrole::text), '[]'::json)
                    from pg_default_acl d where d.defaclobjtype = 'r'),
  -- наследование: роли, которые являются членами API-ролей (через них права передаются дальше)
  'членство_api_ролей', (select coalesce(json_agg(json_build_object(
                        'член', pg_get_userbyid(m.member), 'роль', pg_get_userbyid(m.roleid))), '[]'::json)
                    from pg_auth_members m
                    where pg_get_userbyid(m.roleid) in ('anon', 'authenticated', 'service_role', 'public')
                       or pg_get_userbyid(m.member) in ('anon', 'authenticated', 'service_role')),
  -- функции, которые может вызвать PUBLIC/anon и которые выполняются с правами владельца (SECURITY DEFINER)
  'определители_доступные_анониму', (select coalesce(json_agg(p.proname::text order by p.proname), '[]'::json)
                    from pg_proc p join pg_namespace n on n.oid = p.pronamespace
                   where n.nspname = 'public' and p.prosecdef
                     and (has_function_privilege('anon', p.oid, 'EXECUTE'))),
  -- ЭФФЕКТИВНЫЕ права (has_table_privilege): учитывают PUBLIC и наследование через членство в ролях
  'эффективные_опасные_права', (select coalesce(json_agg(json_build_object(
                        'таблица', c.relname, 'роль', rl.name, 'право', p.priv)
                        order by c.relname, rl.name, p.priv), '[]'::json)
                    from pg_class c join pg_namespace n on n.oid = c.relnamespace,
                         unnest(array['anon', 'authenticated', 'service_role']) as rl(name),
                         unnest(case when current_setting('server_version_num')::int >= 170000
                                     then array['TRUNCATE', 'REFERENCES', 'TRIGGER', 'MAINTAIN']
                                     else array['TRUNCATE', 'REFERENCES', 'TRIGGER'] end) as p(priv)
                   where n.nspname = 'public' and c.relkind in ('r', 'p')
                     and has_table_privilege(rl.name, c.oid, p.priv)),
  -- БУДУЩИЙ риск: опасные права по умолчанию для API-ролей и PUBLIC (новая таблица их получит).
  -- «управляемо» = false: роль права по умолчанию которой эта миграция изменить не может (например supabase_admin)
  'будущие_опасные_права_по_умолчанию', (select coalesce(json_agg(json_build_object(
                        'роль', d.defaclrole::regrole::text,
                        'схема', case when d.defaclnamespace = 0 then 'все схемы' else d.defaclnamespace::regnamespace::text end,
                        'получатель', case when a.grantee = 0 then 'PUBLIC' else pg_get_userbyid(a.grantee) end,
                        'право', a.privilege_type,
                        'управляемо', pg_has_role(current_user, d.defaclrole, 'MEMBER')
                      ) order by d.defaclrole::regrole::text, a.privilege_type), '[]'::json)
                    from pg_default_acl d, lateral aclexplode(d.defaclacl) a
                   where d.defaclobjtype = 'r'
                     and (d.defaclnamespace = 0 or d.defaclnamespace = (select oid from pg_namespace where nspname = 'public'))
                     and a.privilege_type in ('TRUNCATE', 'REFERENCES', 'TRIGGER', 'MAINTAIN')
                     and (a.grantee = 0 or pg_get_userbyid(a.grantee) in ('anon', 'authenticated', 'service_role')))
) as результат;
