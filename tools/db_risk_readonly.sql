-- «Собрание»: ТОЛЬКО ЧТЕНИЕ. Будущий риск и эффективные права API-ролей, без зависимости от таблиц приложения.
-- Результат — один JSON. Тот же ключ есть в tools/db_state_readonly.sql (полная диагностика).
select json_build_object(
  -- опасные права по умолчанию для API-ролей и PUBLIC: новая таблица их получит.
  -- «управляемо» = false: роль, права по умолчанию которой миграция изменить не может (например supabase_admin)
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
                     and (a.grantee = 0 or pg_get_userbyid(a.grantee) in ('anon', 'authenticated', 'service_role'))),
  -- ЭФФЕКТИВНЫЕ права (has_table_privilege) на таблицах public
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
  -- владельцы таблиц public: если владелец — не управляемая роль, эффективные права могут не сниматься
  'владельцы_таблиц_public', (select coalesce(json_agg(json_build_object('владелец', o, 'таблиц', n) order by o), '[]'::json)
                    from (select pg_get_userbyid(c.relowner) as o, count(*) as n
                            from pg_class c join pg_namespace ns on ns.oid = c.relnamespace
                           where ns.nspname = 'public' and c.relkind in ('r', 'p') group by 1) x)
) as результат;
