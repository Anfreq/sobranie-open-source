-- «Собрание» — миграция 024: убрать лишние права таблиц у API-ролей.
-- ЧЕРНОВИК. Применять только в sobranie-test (abcdefghijklmnopqrst) и только после согласования Антоном
-- общего плана (tools/apply_plan.py). Рабочая база zyxwvutsrqponmlkjihg и main не трогаются.
--
-- Что убираем у PUBLIC, anon, authenticated и service_role на таблицах схемы public:
--   TRUNCATE   — очищает таблицу целиком и НЕ подчиняется RLS (главный риск);
--   REFERENCES — создание внешних ключей на таблице (косвенно выдаёт данные через ошибки проверки);
--   TRIGGER    — создание триггеров на таблице;
--   MAINTAIN   — VACUUM, ANALYZE, REINDEX, LOCK TABLE (только PostgreSQL 17 и новее).
-- Чтение, запись и удаление строк (select, insert, update, delete) НЕ меняются:
-- приложение и серверные функции работают через них, а доступ к строкам по-прежнему ограничивает RLS.
--
-- Миграция выполняется одной транзакцией (begin/commit ниже): при любой ошибке сервер откатывает всё,
-- включая снимок и отзывы. Права по умолчанию, созданные другой ролью (supabase_admin в Supabase), не меняются:
-- они перечислены в backup_024_20261211.unmanaged_default_acl. Диагностика tools/db_state_readonly.sql покажет,
-- что такие права могут получить будущие таблицы этой роли.
-- Снимок прав и прав по умолчанию сохраняется в схеме backup_024_20261211 ДО изменения.
-- Если схема уже есть — миграция останавливается (повторный запуск не перезаписывает снимок).
-- Откат: migrations/024_rollback.sql (восстанавливает права из снимка).

begin;

-- 0. Предусловия и список привилегий для этой версии сервера
do $$
begin
  if exists (select 1 from pg_namespace where nspname = 'backup_024_20261211') then
    raise exception 'backup_024_20261211 уже существует — остановка, ничего не перезаписано';
  end if;
  if not exists (select 1 from pg_roles where rolname = 'service_role')
     or not exists (select 1 from pg_roles where rolname = 'anon')
     or not exists (select 1 from pg_roles where rolname = 'authenticated') then
    raise exception 'роли anon, authenticated или service_role отсутствуют — остановка';
  end if;
end $$;

-- 1. Снимок до изменения
create schema backup_024_20261211;

create table backup_024_20261211.table_acl as
select c.relname::text as table_name,
       case when a.grantee = 0 then 'PUBLIC' else pg_get_userbyid(a.grantee) end as grantee_name,
       a.privilege_type,
       a.is_grantable
  from pg_class c
  join pg_namespace n on n.oid = c.relnamespace,
       lateral aclexplode(c.relacl) a
 where n.nspname = 'public' and c.relkind in ('r', 'p');

create table backup_024_20261211.default_acl as
select case when d.defaclnamespace = 0 then 'глобально' else 'public' end as scope,
       d.defaclrole::regrole::text as for_role,
       case when a.grantee = 0 then 'PUBLIC' else pg_get_userbyid(a.grantee) end as grantee_name,
       a.privilege_type,
       a.is_grantable,
       d.defaclnamespace
  from pg_default_acl d,
       lateral aclexplode(d.defaclacl) a
 where d.defaclobjtype = 'r'
   and (d.defaclnamespace = 0 or d.defaclnamespace = (select oid from pg_namespace where nspname = 'public'));

-- Права по умолчанию, которые создала не эта роль (например supabase_admin в Supabase), изменить нельзя:
-- PostgreSQL требует членства в роли или суперпользователя. Их перечисляем отдельно: 024 их не трогает.
create table backup_024_20261211.unmanaged_default_acl as
select d.defaclrole::regrole::text as for_role,
       case when d.defaclnamespace = 0 then 'глобально' else 'public' end as scope,
       case when a.grantee = 0 then 'PUBLIC' else pg_get_userbyid(a.grantee) end as grantee_name,
       a.privilege_type
  from pg_default_acl d,
       lateral aclexplode(d.defaclacl) a
 where d.defaclobjtype = 'r'
   and (d.defaclnamespace = 0 or d.defaclnamespace = (select oid from pg_namespace where nspname = 'public'))
   and not pg_has_role(current_user, d.defaclrole, 'MEMBER');

revoke all on schema backup_024_20261211 from public, anon, authenticated, service_role;

-- 2. Отзыв прав на существующие таблицы и прав по умолчанию
do $$
declare
  privs text := 'truncate, references, trigger';
  r record;
begin
  if current_setting('server_version_num')::int >= 170000 then
    privs := privs || ', maintain';
  end if;

  -- отзыв только у таблиц, которыми управляет эта роль; REVOKE на чужой таблице падает с ошибкой,
  -- поэтому чужие таблицы пропускаем и проверяем ЭФФЕКТИВНЫМИ правами на шаге 3
  for r in
    select c.relname::text as name
      from pg_class c join pg_namespace n on n.oid = c.relnamespace
     where n.nspname = 'public' and c.relkind in ('r', 'p')
       and pg_has_role(current_user, c.relowner, 'MEMBER')
  loop
    execute format('revoke %s on table public.%I from public, anon, authenticated, service_role', privs, r.name);
  end loop;
  for r in
    select c.relname::text as name
      from pg_class c join pg_namespace n on n.oid = c.relnamespace
     where n.nspname = 'public' and c.relkind in ('r', 'p')
       and not pg_has_role(current_user, c.relowner, 'MEMBER')
  loop
    raise notice '024: таблица public.% принадлежит другой роли, её права отзываются не будут; проверяется эффективными правами', r.name;
  end loop;

  for r in
    select d.defaclrole::regrole::text as role_name, d.defaclnamespace
      from pg_default_acl d
     where d.defaclobjtype = 'r'
       and (d.defaclnamespace = 0 or d.defaclnamespace = (select oid from pg_namespace where nspname = 'public'))
       and pg_has_role(current_user, d.defaclrole, 'MEMBER')   -- только управляемые роли
  loop
    execute format('alter default privileges for role %s %s revoke %s on tables from public, anon, authenticated, service_role',
      r.role_name, case when r.defaclnamespace = 0 then '' else 'in schema public' end, privs);
  end loop;

  for r in select distinct for_role from backup_024_20261211.unmanaged_default_acl loop
    raise notice '024: права по умолчанию роли % не меняются (управляет другая роль, записано в снимок)', r.for_role;
  end loop;
end $$;

-- 2а. Проверка управляемых прав по умолчанию: после отзыва опасных прав в них быть не должно
do $$
declare n int;
begin
  select count(*) into n
    from pg_default_acl d, lateral aclexplode(d.defaclacl) a
   where d.defaclobjtype = 'r'
     and (d.defaclnamespace = 0 or d.defaclnamespace = (select oid from pg_namespace where nspname = 'public'))
     and pg_has_role(current_user, d.defaclrole, 'MEMBER')
     and a.privilege_type in ('TRUNCATE', 'REFERENCES', 'TRIGGER', 'MAINTAIN')
     and (a.grantee = 0 or pg_get_userbyid(a.grantee) in ('anon', 'authenticated', 'service_role'));
  if n > 0 then
    raise exception '024: в управляемых правах по умолчанию остались опасные права: %', n;
  end if;
end $$;

-- 3. Проверка ЭФФЕКТИВНЫХ прав: has_table_privilege учитывает прямые гранты, PUBLIC и наследование через членство в ролях
do $$
declare n int; privs text[];
begin
  privs := array['TRUNCATE', 'REFERENCES', 'TRIGGER'];
  if current_setting('server_version_num')::int >= 170000 then privs := privs || 'MAINTAIN'::text; end if;
  select count(*) into n
    from pg_class c
    join pg_namespace ns on ns.oid = c.relnamespace,
         unnest(array['anon', 'authenticated', 'service_role']) as rl(name),
         unnest(privs) as p(priv)
   where ns.nspname = 'public' and c.relkind in ('r', 'p')
     and has_table_privilege(rl.name, c.oid, p.priv);
  if n > 0 then
    raise exception '024: остались эффективные опасные права у API-ролей: % (таблицы: %)', n,
      (select string_agg(distinct c.relname, ', ')
         from pg_class c join pg_namespace ns on ns.oid = c.relnamespace,
              unnest(array['anon', 'authenticated', 'service_role']) as rl(name),
              unnest(privs) as p(priv)
        where ns.nspname = 'public' and c.relkind in ('r', 'p') and has_table_privilege(rl.name, c.oid, p.priv));
  end if;
end $$;

commit;
