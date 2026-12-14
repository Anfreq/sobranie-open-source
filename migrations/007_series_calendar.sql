-- «Собрание» — миграция 007 (этап 4): повторяющиеся мероприятия, отмена, часовой пояс,
-- уведомления участникам об изменениях, защита привязки к ячейке. Повторный запуск безопасен.

create table if not exists public.meet_series(
  id bigint generated always as identity primary key,
  uid uuid not null default auth.uid() references auth.users on delete cascade,
  rule jsonb not null,                       -- {freq: daily|weekly|biweekly|monthly|weekdays|custom, days:[0..6], dates:[...], until, count}
  tz text not null default 'Europe/Berlin',
  start_local text not null,                 -- 'HH:MM' по местному времени серии
  dur_min int not null check (dur_min between 15 and 1440),
  active boolean not null default true,
  created_at timestamptz default now());
alter table public.meet_series enable row level security;
drop policy if exists ms_read on public.meet_series; create policy ms_read on public.meet_series for select using (true);
drop policy if exists ms_ins on public.meet_series;  create policy ms_ins on public.meet_series for insert with check (uid = auth.uid() and public.is_real());
drop policy if exists ms_upd on public.meet_series;  create policy ms_upd on public.meet_series for update using (uid = auth.uid());
drop policy if exists ms_del on public.meet_series;  create policy ms_del on public.meet_series for delete using (uid = auth.uid());
grant select on public.meet_series to anon;
grant select, insert, delete on public.meet_series to authenticated;
revoke update on public.meet_series from authenticated; grant update (rule, tz, start_local, dur_min, active) on public.meet_series to authenticated;

alter table public.meets add column if not exists series_id bigint references public.meet_series on delete set null;
alter table public.meets add column if not exists is_exception boolean not null default false;
alter table public.meets add column if not exists status text not null default 'active';
alter table public.meets add column if not exists tz text not null default 'Europe/Berlin';
alter table public.meets drop constraint if exists meets_status_check;
alter table public.meets add constraint meets_status_check check (status in ('active','cancelled'));
create index if not exists meets_series on public.meets(series_id, starts_at);
create index if not exists meets_starts on public.meets(starts_at);
grant update (series_id, is_exception, status, tz) on public.meets to authenticated;

-- встреча может принадлежать только своей серии и ячейке, где ты лидер/помощник
drop policy if exists m_ins on public.meets; create policy m_ins on public.meets for insert with check (
  uid = auth.uid() and public.is_real()
  and (church_id is null or public.has_church_perm(church_id, 'create_service'))
  and (cell_id is null or public.is_cell_staff(cell_id))
  and (series_id is null or exists(select 1 from meet_series s where s.id = series_id and s.uid = auth.uid())));
create or replace function public.guard_meet_upd() returns trigger language plpgsql set search_path = public as $$
begin
  if new.cell_id is distinct from old.cell_id and new.cell_id is not null and not public.is_cell_staff(new.cell_id) then new.cell_id := old.cell_id; end if;
  if new.series_id is distinct from old.series_id and new.series_id is not null and not exists(select 1 from meet_series where id = new.series_id and uid = old.uid) then new.series_id := old.series_id; end if;
  if new.church_id is distinct from old.church_id and new.church_id is not null and not public.has_church_perm(new.church_id, 'create_service') then new.church_id := old.church_id; end if;
  return new;
end $$;
drop trigger if exists meet_upd_guard on public.meets;
create trigger meet_upd_guard before update on public.meets for each row execute function public.guard_meet_upd();

-- уведомления участникам: перенос, смена места, отмена (только ближайшие 30 дней, чтобы не засыпать при правке серии)
create or replace function public.on_meet_change() returns trigger language plpgsql security definer set search_path = public as $$
declare msg text; r record;
begin
  if new.starts_at > now() + interval '30 days' or new.starts_at < now() - interval '1 day' then return null; end if;
  if new.status = 'cancelled' and old.status <> 'cancelled' then msg := 'Собрание отменено';
  elsif new.starts_at <> old.starts_at then msg := 'Перенос: ' || to_char(new.starts_at at time zone new.tz, 'DD.MM HH24:MI');
  elsif new.area is distinct from old.area or new.lat is distinct from old.lat or new.place_note is distinct from old.place_note then msg := 'Изменилось место';
  elsif new.status = 'active' and old.status = 'cancelled' then msg := 'Собрание снова в силе';
  else return null; end if;
  for r in select uid from meet_reqs where meet_id = new.id and status in ('ok','wait') and uid <> new.uid loop
    perform public.notify(r.uid, 'meet_change', msg, new.t, 'meet:' || new.id);
  end loop;
  return null;
end $$;
drop trigger if exists meet_change on public.meets;
create trigger meet_change after update on public.meets for each row execute function public.on_meet_change();

create or replace function public.on_addr_change() returns trigger language plpgsql security definer set search_path = public as $$
declare r record; t text; s timestamptz;
begin
  if new.addr is not distinct from old.addr then return null; end if;
  select meets.t, starts_at into t, s from meets where id = new.meet_id;
  if s > now() + interval '30 days' or s < now() then return null; end if;
  for r in select uid from meet_reqs where meet_id = new.meet_id and status = 'ok' loop
    perform public.notify(r.uid, 'meet_change', 'Изменился адрес', t, 'meet:' || new.meet_id);
  end loop;
  return null;
end $$;
drop trigger if exists addr_change on public.meet_private;
create trigger addr_change after update on public.meet_private for each row execute function public.on_addr_change();

-- на заявку на отменённое собрание записаться нельзя
create or replace function public.guard_req_cancelled() returns trigger language plpgsql security definer set search_path = public as $$
begin
  if tg_op = 'INSERT' and exists(select 1 from meets where id = new.meet_id and status = 'cancelled') then raise exception 'Собрание отменено'; end if;
  return new;
end $$;
drop trigger if exists req_cancelled on public.meet_reqs;
create trigger req_cancelled before insert on public.meet_reqs for each row execute function public.guard_req_cancelled();
