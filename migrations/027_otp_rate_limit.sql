-- 027: общий счётчик запросов для серверной функции кодов (auth-otp), один на все экземпляры функции.
-- Решение Антона 12.12.2026: хранилище — PostgreSQL в Supabase.
--
-- Что хранится: только HMAC-ключ (64 hex-символа), начало окна, число запросов и время последнего разрешённого.
--   IP-адрес и почта в базу не попадают: ключ считается в функции как HMAC(серверная соль, вид + IP/почта).
-- Доступ: таблица в sob_private, RLS включён, политик нет, прав у anon/authenticated нет.
--   Функции otp_rate_hit/otp_rate_peek/otp_rate_cleanup — только service_role.
-- Атомарность: один INSERT … ON CONFLICT DO UPDATE на строку; параллельные запросы считаются точно.
-- Очистка: записи старше 2 суток удаляются при вызовах (~1%) и задачей pg_cron, если расширение есть.
--
-- ПРИМЕНЯТЬ ТОЛЬКО к sobranie-test и только с разрешения Антона (tools/apply_migration.py 027).
-- Откат: migrations/027_rollback.sql.

create schema if not exists sob_private;
revoke all on schema sob_private from public;

create table if not exists sob_private.otp_rate(
  key          text primary key check (key ~ '^[0-9a-f]{64}$'),
  window_start timestamptz not null,
  hits         int not null check (hits >= 0),
  last_hit     timestamptz,                -- последний РАЗРЕШЁННЫЙ запрос
  updated_at   timestamptz not null default now()
);
alter table sob_private.otp_rate enable row level security;
revoke all on sob_private.otp_rate from public, anon, authenticated;
create index if not exists otp_rate_updated on sob_private.otp_rate(updated_at);

-- Учесть запрос. allowed = запрос в пределах лимита окна. retry_after — секунд до конца окна (0, если разрешён).
create or replace function public.otp_rate_hit(p_key text, p_limit int, p_window_s int)
returns table(allowed boolean, hits int, retry_after int, last_hit timestamptz)
language plpgsql security definer set search_path = '' as $$
declare r record; t timestamptz := clock_timestamp();
begin
  if p_key is null or p_key !~ '^[0-9a-f]{64}$' then raise exception 'otp_rate: bad key'; end if;
  if p_limit is null or p_limit < 1 or p_limit > 1000 then raise exception 'otp_rate: bad limit'; end if;
  if p_window_s is null or p_window_s < 1 or p_window_s > 172800 then raise exception 'otp_rate: bad window'; end if;

  insert into sob_private.otp_rate as o (key, window_start, hits, last_hit, updated_at)
  values (p_key, t, 1, t, t)
  on conflict (key) do update set
    window_start = case when o.window_start + make_interval(secs => p_window_s) <= t then t else o.window_start end,
    hits         = case when o.window_start + make_interval(secs => p_window_s) <= t then 1 else o.hits + 1 end,
    last_hit     = case when o.window_start + make_interval(secs => p_window_s) <= t or o.hits + 1 <= p_limit then t else o.last_hit end,
    updated_at   = t
  returning o.window_start, o.hits, o.last_hit into r;

  if random() < 0.01 then perform public.otp_rate_cleanup(); end if;

  allowed := r.hits <= p_limit;
  hits := r.hits;
  retry_after := case when allowed then 0
                      else greatest(1, ceil(extract(epoch from (r.window_start + make_interval(secs => p_window_s) - t)))::int) end;
  last_hit := r.last_hit;
  return next;
end $$;

-- Прочитать счётчик без изменения (для одинаковых ответов на почту без кода).
create or replace function public.otp_rate_peek(p_key text)
returns table(hits int, window_start timestamptz, last_hit timestamptz)
language sql stable security definer set search_path = '' as $$
  select o.hits, o.window_start, o.last_hit from sob_private.otp_rate o where o.key = p_key
$$;

-- Удалить записи, которые не менялись больше 2 суток (самое длинное окно — сутки).
create or replace function public.otp_rate_cleanup()
returns int language plpgsql security definer set search_path = '' as $$
declare n int;
begin
  delete from sob_private.otp_rate where ctid in (
    select ctid from sob_private.otp_rate where updated_at < clock_timestamp() - interval '2 days' limit 5000);
  get diagnostics n = row_count;
  return n;
end $$;

revoke all on function public.otp_rate_hit(text, int, int) from public, anon, authenticated;
revoke all on function public.otp_rate_peek(text) from public, anon, authenticated;
revoke all on function public.otp_rate_cleanup() from public, anon, authenticated;
grant execute on function public.otp_rate_hit(text, int, int) to service_role;
grant execute on function public.otp_rate_peek(text) to service_role;
grant execute on function public.otp_rate_cleanup() to service_role;

-- Ежечасная очистка, если pg_cron установлен (на sobranie-test — да, миграция 009).
do $$ begin
  if exists (select 1 from pg_extension where extname = 'pg_cron') then
    perform cron.schedule('otp-rate-cleanup', '23 * * * *', 'select public.otp_rate_cleanup()');
  end if;
end $$;
