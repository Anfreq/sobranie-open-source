-- «Собрание» — откат миграции 024: вернуть права таблиц и прав по умолчанию из снимка backup_024_20261211.
-- ЧЕРНОВИК. Только для аварии и только после согласования Антоном. Только sobranie-test.
-- Снимок не удаляется. Откат возвращает опасные права TRUNCATE, REFERENCES, TRIGGER, MAINTAIN
-- (то есть снова открывает их API-ролям) — это состояние до 024, небезопасное.

begin;

do $$
begin
  if not exists (select 1 from pg_namespace where nspname = 'backup_024_20261211') then
    raise exception 'снимок backup_024_20261211 не найден — откат невозможен, остановка';
  end if;
end $$;

-- 1. Права на таблицы из снимка
do $$
declare r record;
begin
  for r in select * from backup_024_20261211.table_acl loop
    if r.grantee_name = 'PUBLIC' then
      execute format('grant %s on %I.%I to public', r.privilege_type, 'public', r.table_name);
    else
      execute format('grant %s on %I.%I to %I', r.privilege_type, 'public', r.table_name, r.grantee_name);
    end if;
  end loop;
end $$;

-- 2. Права по умолчанию из снимка
do $$
declare r record;
begin
  for r in select * from backup_024_20261211.default_acl loop
    -- роли, права по умолчанию которой 024 не меняла (записаны в unmanaged_default_acl), пропускаем
    if not pg_has_role(current_user, r.for_role::regrole, 'MEMBER') then continue; end if;
    if r.grantee_name = 'PUBLIC' then
      execute format('alter default privileges for role %s %s grant %s on tables to public',
        r.for_role, case when r.defaclnamespace = 0 then '' else 'in schema public' end, r.privilege_type);
    else
      execute format('alter default privileges for role %s %s grant %s on tables to %I',
        r.for_role, case when r.defaclnamespace = 0 then '' else 'in schema public' end, r.privilege_type, r.grantee_name);
    end if;
  end loop;
end $$;

commit;
