-- «Собрание» — миграция 003: безопасность (этап 1)
-- Безопасно запускать повторно. Данные не удаляет.

-- 1) Администраторы по ID аккаунта, а не по почте
create table if not exists public.app_admins(
  uid uuid primary key references auth.users on delete cascade,
  created_at timestamptz default now());
alter table public.app_admins enable row level security;
drop policy if exists aa_read on public.app_admins;
create policy aa_read on public.app_admins for select using (uid = auth.uid());
-- создатель (владелец): добавляется ОДИН раз при миграции из настройки sob.creator_email (аккаунт уже должен существовать)
insert into public.app_admins(uid)
  select id from auth.users where lower(email) = lower(coalesce(current_setting('sob.creator_email', true), '')) and email_confirmed_at is not null  -- задайте: select set_config('sob.creator_email','ваша@почта',false); перед применением (или добавьте uid в app_admins вручную)
  on conflict do nothing;
create or replace function public.is_creator() returns boolean language sql stable security definer set search_path = public as
$$ select exists(select 1 from app_admins where uid = auth.uid()) $$;
grant execute on function public.is_creator() to anon, authenticated;

-- 2) Анонимные молитвы: uid автора больше не читается через API
--    (колонка uid закрыта; свои просьбы клиент знает локально, удаление/изменение — по RLS)
revoke select on public.prayers from anon, authenticated;
do $$ declare cols text; begin
  select string_agg(quote_ident(column_name), ', ') into cols from information_schema.columns
   where table_schema = 'public' and table_name = 'prayers' and column_name <> 'uid';
  execute format('grant select (%s) on public.prayers to anon, authenticated', cols);
end $$;
-- признак «моя просьба» без раскрытия uid
create or replace function public.my_prayer_ids() returns setof bigint language sql stable security definer set search_path = public as
$$ select id from prayers where uid = auth.uid() $$;
grant execute on function public.my_prayer_ids() to authenticated;

-- 3) Счётчик «придут» нельзя подделать: ведущему можно менять только описание встречи
revoke update on public.meets from authenticated;
grant update (t, type, lat, lng, area, lang, host, nick, about, starts_at, ends_at, vis) on public.meets to authenticated;

-- 4) Ограничение частоты: не больше 20 сообщений в минуту и 5 молитв в час от одного человека
create or replace function public.rate_guard() returns trigger language plpgsql security definer set search_path = public as $$
declare n int;
begin
  if tg_table_name = 'messages' then
    select count(*) into n from messages where uid = new.uid and created_at > now() - interval '1 minute';
    if n >= 20 then raise exception 'Слишком часто. Подожди минуту'; end if;
  elsif tg_table_name = 'prayers' then
    select count(*) into n from prayers where uid = new.uid and created_at > now() - interval '1 hour';
    if n >= 5 then raise exception 'Слишком много просьб за час'; end if;
  elsif tg_table_name = 'reports' then
    select count(*) into n from reports where uid = new.uid and created_at > now() - interval '1 hour';
    if n >= 10 then raise exception 'Слишком много жалоб за час'; end if;
  end if;
  return new;
end $$;
drop trigger if exists rg_messages on public.messages; create trigger rg_messages before insert on public.messages for each row execute function public.rate_guard();
drop trigger if exists rg_prayers on public.prayers;   create trigger rg_prayers before insert on public.prayers for each row execute function public.rate_guard();
drop trigger if exists rg_reports on public.reports;   create trigger rg_reports before insert on public.reports for each row execute function public.rate_guard();
