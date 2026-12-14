-- 008: защита точных домашних адресов на уровне базы данных
-- 1) Публичная точка (meets.lat/lng, cells.lat/lng) для домашних и закрытых встреч и для всех ячеек
--    сервер сам переводит в центр квадрата ~500×500 м. Одинаковый результат при каждой правке —
--    усреднением нескольких точек дом не вычислить. Точный адрес и точка — только в meet_private.
-- 2) Точный адрес домашней встречи видят только ведущий и одобренные участники — даже если встреча «для всех».
-- Ничего не удаляет. Существующие точки огрубляются без уведомлений участникам.

create or replace function public.coarse_lat(v double precision) returns double precision language sql immutable as
$$ select case when v is null then null else floor(v / 0.0045) * 0.0045 + 0.00225 end $$;
create or replace function public.coarse_lng(v double precision) returns double precision language sql immutable as
$$ select case when v is null then null else floor(v / 0.0075) * 0.0075 + 0.00375 end $$;

create or replace function public.meet_is_private(pk text, vis text) returns boolean language sql immutable as
$$ select coalesce(pk, '') = 'home' or coalesce(vis, 'approved') <> 'all' $$;

create or replace function public.guard_meet_geo() returns trigger language plpgsql set search_path = public as $$
begin
  if public.meet_is_private(new.place_kind, new.vis) then
    new.lat := public.coarse_lat(new.lat); new.lng := public.coarse_lng(new.lng);
  end if;
  return new;
end $$;
drop trigger if exists meet_geo_guard on public.meets;
create trigger meet_geo_guard before insert or update of lat, lng, place_kind, vis on public.meets
  for each row execute function public.guard_meet_geo();

create or replace function public.guard_cell_geo() returns trigger language plpgsql set search_path = public as $$
begin
  new.lat := public.coarse_lat(new.lat); new.lng := public.coarse_lng(new.lng);
  return new;
end $$;
drop trigger if exists cell_geo_guard on public.cells;
create trigger cell_geo_guard before insert or update of lat, lng on public.cells
  for each row execute function public.guard_cell_geo();

-- точный адрес: ведущий, одобренные; «для всех» открывает адрес только у не домашних встреч
create or replace function public.can_see_addr(m bigint) returns boolean language sql stable security definer set search_path = public as
$$ select exists(select 1 from meets where id = m and (uid = auth.uid() or (vis = 'all' and coalesce(place_kind, '') <> 'home')))
       or exists(select 1 from meet_reqs where meet_id = m and uid = auth.uid() and status = 'ok') $$;

-- заявки на ДОМАШНЮЮ встречу всегда подтверждает ведущий (даже «для всех»), иначе адрес получил бы любой нажавший «Я приду»
create or replace function public.on_req_before() returns trigger language plpgsql security definer set search_path = public as $$
declare v text; cap int; n int; pk text;
begin
  select vis, capacity, place_kind into v, cap, pk from meets where id = new.meet_id;
  if tg_op = 'INSERT' then
    if v = 'invite' and not exists(select 1 from meet_invites where meet_id = new.meet_id and uid = new.uid) then raise exception 'Это собрание только по приглашению'; end if;
    new.status := case when v = 'invite' then 'ok' when v = 'all' and coalesce(pk, '') <> 'home' then 'ok' else 'wait' end;  -- статус решает сервер
  end if;
  if new.status = 'ok' and (tg_op = 'INSERT' or old.status <> 'ok') and cap is not null then
    select count(*) into n from meet_reqs where meet_id = new.meet_id and status = 'ok';
    if n >= cap then raise exception 'Мест больше нет'; end if;
  end if;
  return new;
end $$;

-- огрубить уже сохранённые точки (без уведомлений «Изменилось место»)
alter table public.meets disable trigger meet_change;
update public.meets set lat = public.coarse_lat(lat), lng = public.coarse_lng(lng)
  where public.meet_is_private(place_kind, vis) and (lat <> public.coarse_lat(lat) or lng <> public.coarse_lng(lng));
alter table public.meets enable trigger meet_change;
update public.cells set lat = public.coarse_lat(lat), lng = public.coarse_lng(lng)
  where lat is not null and (lat <> public.coarse_lat(lat) or lng <> public.coarse_lng(lng));

grant execute on function public.coarse_lat(double precision), public.coarse_lng(double precision), public.meet_is_private(text, text) to anon, authenticated;
