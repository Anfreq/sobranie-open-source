-- Имитация настроек Supabase по умолчанию: новые таблицы и функции сразу доступны anon/authenticated (в основных схемах).
-- Нужна, чтобы тест обхода проверял ЯВНЫЕ отзывы прав в миграциях, а не отсутствие прав в голой базе.
create schema if not exists sob_private;
grant usage on schema sob_private to anon, authenticated;
alter default privileges for role postgres in schema public grant all on tables to anon, authenticated, service_role;
alter default privileges for role postgres in schema public grant all on sequences to anon, authenticated, service_role;
alter default privileges for role postgres in schema public grant all on functions to anon, authenticated, service_role;
alter default privileges for role postgres in schema sob_private grant all on tables to anon, authenticated, service_role;
alter default privileges for role postgres in schema sob_private grant all on functions to anon, authenticated, service_role;
