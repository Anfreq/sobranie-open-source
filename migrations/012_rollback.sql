-- Откат 012 (редакция 2). Возвращает работу собраний, заявок и ячеек к правилам 008 — но НЕ раскрывает ничего,
-- что 012 скрыла: точные точки в публичный доступ не возвращаются (решение Антона 02.12.2026).
--   * все согласия снимаются, публичные точки собраний и ячеек — снова центры квадратов ~500 м;
--   * точный адрес: ведущий и одобренные/записавшиеся участники (публичного показа нет совсем);
--   * таблица cell_private остаётся (адреса ячеек сохраняются): видят только лидер и одобренные участники;
--   * заявки в открытые собрания — снова на одобрение (без согласия адрес автоматически не выдаётся);
--   * ни одна строка не удаляется; столбцы loc_exact остаются (основная версия их не использует).
-- Одна транзакция: при ошибке не меняется ничего.
begin;
do $$ begin
  if not exists(select 1 from information_schema.columns where table_schema = 'public' and table_name = 'meets' and column_name = 'loc_exact')
  then raise exception 'Откат 012: миграция 012 не применена — откатывать нечего'; end if;
end $$;

-- снять согласия (до замены функций, чтобы триггеры 012 огрубили точки)
do $$ begin
  if exists(select 1 from pg_trigger where tgname = 'meet_change' and tgrelid = 'public.meets'::regclass) then
    execute 'alter table public.meets disable trigger meet_change'; end if;
end $$;
update public.meets set loc_exact = false where loc_exact;
update public.cells set loc_exact = false where loc_exact;

-- функции — поведение 008 для заявок; правило показа — без публичного раскрытия
create or replace function public.guard_meet_geo() returns trigger language plpgsql set search_path = public as $$
begin
  new.lat := public.coarse_lat(new.lat); new.lng := public.coarse_lng(new.lng);   -- без согласий публично только квадрат
  return new;
end $$;
drop trigger if exists meet_geo_guard on public.meets;
create trigger meet_geo_guard before insert or update of lat, lng, place_kind, vis on public.meets
  for each row execute function public.guard_meet_geo();
update public.meets set lat = lat where lat is not null and (lat <> public.coarse_lat(lat) or lng <> public.coarse_lng(lng));
do $$ begin
  if exists(select 1 from pg_trigger where tgname = 'meet_change' and tgrelid = 'public.meets'::regclass) then
    execute 'alter table public.meets enable trigger meet_change'; end if;
end $$;

create or replace function public.guard_cell_geo() returns trigger language plpgsql set search_path = public as $$
begin
  new.lat := public.coarse_lat(new.lat); new.lng := public.coarse_lng(new.lng);
  return new;
end $$;
drop trigger if exists cell_geo_guard on public.cells;
create trigger cell_geo_guard before insert or update of lat, lng on public.cells
  for each row execute function public.guard_cell_geo();
update public.cells set lat = lat where lat is not null and (lat <> public.coarse_lat(lat) or lng <> public.coarse_lng(lng));

create or replace function public.can_see_addr(m bigint) returns boolean language sql stable security definer set search_path = public as
$$ select exists(select 1 from meets where id = m and uid = auth.uid())
       or exists(select 1 from meet_reqs where meet_id = m and uid = auth.uid() and status = 'ok') $$;

create or replace function public.on_req_before() returns trigger language plpgsql security definer set search_path = public as $$
declare v text; cap int; n int; pk text;
begin
  select vis, capacity, place_kind into v, cap, pk from meets where id = new.meet_id;
  if tg_op = 'INSERT' then
    if v = 'invite' and not exists(select 1 from meet_invites where meet_id = new.meet_id and uid = new.uid) then raise exception 'Это собрание только по приглашению'; end if;
    new.status := case when v = 'invite' then 'ok' else 'wait' end;   -- точки не публичны → адрес только после одобрения
  end if;
  if new.status = 'ok' and (tg_op = 'INSERT' or old.status <> 'ok') and cap is not null then
    select count(*) into n from meet_reqs where meet_id = new.meet_id and status = 'ok';
    if n >= cap then raise exception 'Мест больше нет'; end if;
  end if;
  return new;
end $$;

revoke update (loc_exact) on public.meets from authenticated;
revoke update (loc_exact) on public.cells from authenticated;

-- адреса ячеек остаются в cell_private: только лидер и одобренные участники (публичного показа нет)
create or replace function public.can_see_cell_addr(c bigint) returns boolean language sql stable security definer set search_path = public as
$$ select exists(select 1 from cells where id = c and leader = auth.uid())
       or exists(select 1 from cell_members where cell_id = c and uid = auth.uid() and status = 'ok') $$;

-- проверка: ничего точного не осталось публичным
do $$ begin
  if exists(select 1 from public.meets where lat is not null and (lat <> public.coarse_lat(lat) or lng <> public.coarse_lng(lng)))
    or exists(select 1 from public.cells where lat is not null and (lat <> public.coarse_lat(lat) or lng <> public.coarse_lng(lng)))
  then raise exception 'Откат 012: осталась публичная точная точка — откат отменён'; end if;
end $$;
commit;
