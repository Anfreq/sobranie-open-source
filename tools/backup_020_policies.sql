-- «Собрание» — резервная копия meets и прав ПЕРЕД миграцией 020 (только для sobranie-test).
-- ПОДГОТОВЛЕНО, НЕ ЗАПУЩЕНО. Запускать в SQL Editor проекта sobranie-test (ID abcdefghijklmnopqrst).
-- Ничего в public не меняет. Если схема backup_020_20261208 уже есть — остановка (не перезаписывается).
-- Порядок: 1) этот скрипт, 2) проверка результата, 3) только потом миграция 020 (с отдельного согласия Антона).
-- Срок хранения: 7 дней после успешных проверок. Удаление только вручную:
--   drop schema backup_020_20261208 cascade;

begin;

do $$
begin
  if exists (select 1 from pg_namespace where nspname = 'backup_020_20261208') then
    raise exception 'backup_020_20261208 уже существует — остановка, ничего не перезаписано';
  end if;
end $$;

create schema backup_020_20261208;
create table backup_020_20261208.meets as table public.meets;
create table backup_020_20261208.meets_grants as
  select * from information_schema.role_table_grants where table_schema='public' and table_name='meets';
create table backup_020_20261208.meets_column_grants as
  select * from information_schema.column_privileges where table_schema='public' and table_name='meets';
create table backup_020_20261208.meets_policies as
  select * from pg_policies where schemaname='public' and tablename='meets';

alter table backup_020_20261208.meets enable row level security;
alter table backup_020_20261208.meets_grants enable row level security;
alter table backup_020_20261208.meets_column_grants enable row level security;
alter table backup_020_20261208.meets_policies enable row level security;
revoke all on schema backup_020_20261208 from public, anon, authenticated;
revoke all on all tables in schema backup_020_20261208 from public, anon, authenticated;

-- Проверка: число строк совпадает с оригиналом
do $$
declare a bigint; b bigint;
begin
  select count(*) into a from public.meets;
  select count(*) into b from backup_020_20261208.meets;
  if a <> b then raise exception 'копия не совпадает: оригинал %, копия %', a, b; end if;
  raise notice 'копия meets: % строк, совпадает', b;
end $$;

commit;
