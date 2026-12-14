-- «Собрание» — резервная копия политик и прав ПЕРЕД миграцией 021 (только для sobranie-test).
-- ПОДГОТОВЛЕНО, НЕ ЗАПУЩЕНО. Запускать в SQL Editor проекта sobranie-test (ID abcdefghijklmnopqrst).
-- Создаёт схему backup_021_20261208 с копиями: политик, прав на таблицы и колонки,
-- определений функций, на которые опирается m_read, и данных meets.
-- Ничего в public не меняет. Если схема уже существует — скрипт остановится (защита от перезаписи).
-- Срок хранения: 7 дней после успешных проверок. Удаление только вручную, никаких автоматических задач:
--   drop schema backup_021_20261208 cascade;   (выполнять самостоятельно, после подтверждения)

begin;

-- 0. Защита от перезаписи: если резервная копия уже есть, остановка
do $$
begin
  if exists (select 1 from pg_namespace where nspname = 'backup_021_20261208') then
    raise exception 'backup_021_20261208 уже существует — остановка, ничего не перезаписано';
  end if;
end $$;

create schema backup_021_20261208;

-- 1. Политики (включая текст условий USING/WITH CHECK)
create table backup_021_20261208.policies as
  select * from pg_policies where schemaname = 'public';

-- 2. Права на таблицы и на колонки
create table backup_021_20261208.table_grants as
  select * from information_schema.role_table_grants where table_schema = 'public';
create table backup_021_20261208.column_grants as
  select * from information_schema.column_privileges where table_schema = 'public';

-- 3. Определения функций, от которых зависит m_read на meets
create table backup_021_20261208.functions as
  select n.nspname as schema_name, p.proname as name, pg_get_functiondef(p.oid) as definition
    from pg_proc p join pg_namespace n on n.oid = p.pronamespace
   where (n.nspname = 'public' and p.proname in ('is_creator', 'is_invited', 'is_host'))
      or (n.nspname = 'sob_private' and p.proname = 'is_cell_viewer');

-- 4. Данные таблицы meets (на случай отката данных)
create table backup_021_20261208.meets as table public.meets;

-- 5. Закрыть резервные данные от API: явные запреты + RLS (данные содержат личные сведения)
revoke all on schema backup_021_20261208 from public, anon, authenticated;
revoke all on all tables in schema backup_021_20261208 from public, anon, authenticated;
alter table backup_021_20261208.policies      enable row level security;
alter table backup_021_20261208.table_grants  enable row level security;
alter table backup_021_20261208.column_grants enable row level security;
alter table backup_021_20261208.functions     enable row level security;
alter table backup_021_20261208.meets         enable row level security;

-- 6. Проверка: сколько записей сохранено (пришлите эти числа)
select 'policies' as what, count(*) from backup_021_20261208.policies
union all select 'table_grants', count(*) from backup_021_20261208.table_grants
union all select 'column_grants', count(*) from backup_021_20261208.column_grants
union all select 'functions', count(*) from backup_021_20261208.functions
union all select 'meets', count(*) from backup_021_20261208.meets;

commit;
