-- 012 (редакция 2, 02.12.2026): точное место — только с согласием организатора, для ВСЕХ видов собраний и ячеек.
-- Правила (решение Антона 02.12.2026):
--   * организатор / лидер всегда видит точную подтверждённую точку (meet_private / cell_private);
--   * публично точная точка — только если собрание/ячейка открыты И организатор дал согласие (loc_exact = true);
--   * без согласия и у закрытых — публично центр квадрата ~500 м;
--   * точный адрес: организатор, одобренные/записавшиеся участники; всем — только при открытом + согласии;
--   * домашнее открытое без согласия: запись ждёт одобрения (чтобы домашний адрес не получил любой).
-- Изменение существующих данных: у открытых собраний без согласия публичная точка огрубляется; точная перед этим
-- сохраняется в meet_private (ничего не теряется). Всё — одной транзакцией: ошибка предпроверки или итоговой
-- проверки отменяет ВСЁ. Откат: 012_rollback.sql (не возвращает точные точки в публичный доступ).
begin;

-- 0) предпроверка: схема рабочей базы такая, как ожидает миграция
do $$
declare need text[][] := array[
  ['meets','id'],['meets','uid'],['meets','vis'],['meets','place_kind'],['meets','lat'],['meets','lng'],['meets','capacity'],
  ['meet_private','meet_id'],['meet_private','addr'],['meet_private','lat'],['meet_private','lng'],
  ['meet_reqs','meet_id'],['meet_reqs','uid'],['meet_reqs','status'],['meet_invites','meet_id'],['meet_invites','uid'],
  ['cells','id'],['cells','leader'],['cells','access'],['cells','lat'],['cells','lng'],
  ['cell_members','cell_id'],['cell_members','uid'],['cell_members','status']];
  miss text := ''; i int;
begin
  for i in 1 .. array_length(need, 1) loop
    if not exists(select 1 from information_schema.columns where table_schema = 'public' and table_name = need[i][1] and column_name = need[i][2]) then
      miss := miss || need[i][1] || '.' || need[i][2] || ' '; end if;
  end loop;
  if to_regprocedure('public.coarse_lat(double precision)') is null then miss := miss || 'coarse_lat() '; end if;
  if to_regprocedure('public.coarse_lng(double precision)') is null then miss := miss || 'coarse_lng() '; end if;
  if to_regprocedure('public.meet_is_private(text,text)') is null then miss := miss || 'meet_is_private() '; end if;
  if to_regprocedure('public.is_cell_staff(bigint)') is null then miss := miss || 'is_cell_staff() '; end if;
  if not exists(select 1 from pg_trigger where tgname = 'meet_geo_guard') then miss := miss || 'trigger meet_geo_guard '; end if;
  if not (select relrowsecurity from pg_class where oid = 'public.meet_private'::regclass) then miss := miss || 'RLS meet_private '; end if;
  if miss <> '' then raise exception '012: схема рабочей базы отличается от ожидаемой, ничего не изменено. Нет: %', miss; end if;
end $$;

-- 1) резервная копия внутри базы (доступ только у владельца); полная копия — снаружи, см. LOCATION_PLAN.md
create schema if not exists backup_20261202_012;
do $$ begin
  if to_regclass('backup_20261202_012.meets') is not null then
    raise exception '012: резервная копия backup_20261202_012 уже есть (повторное применение). Сначала переименуйте её: alter schema backup_20261202_012 rename to backup_20261202_012_old;';
  end if;
end $$;
create table backup_20261202_012.meets        as table public.meets;
create table backup_20261202_012.meet_private as table public.meet_private;
create table backup_20261202_012.meet_reqs    as table public.meet_reqs;
create table backup_20261202_012.cells        as table public.cells;
create table backup_20261202_012.cell_members as table public.cell_members;
create table backup_20261202_012.functions_def as
  select p.proname, pg_get_functiondef(p.oid) def from pg_proc p join pg_namespace n on n.oid = p.pronamespace
  where n.nspname = 'public' and p.proname in ('meet_is_private','guard_meet_geo','guard_cell_geo','can_see_addr','on_req_before');
create table backup_20261202_012.grants_def as
  select table_name::text, grantee::text, privilege_type::text from information_schema.role_table_grants
  where table_schema = 'public' and table_name in ('meet_private','meets','cells','meet_reqs','cell_members');
revoke all on schema backup_20261202_012 from public;
do $$ begin execute 'revoke all on schema backup_20261202_012 from anon, authenticated'; exception when undefined_object then null; end $$;

-- 2) согласие организатора на публичную точную точку (по умолчанию — нет), для собраний и ячеек
alter table public.meets add column if not exists loc_exact boolean not null default false;
alter table public.cells add column if not exists loc_exact boolean not null default false;
grant update (loc_exact) on public.meets to authenticated;   -- RLS meets: менять может только ведущий
grant update (loc_exact) on public.cells to authenticated;   -- RLS cells: только лидер/помощники

-- 3) сохранить точную точку каждого собрания, у которого она сейчас публичная (открытые не дома по правилам 008),
--    — до огрубления; у остальных точная уже лежит в meet_private
insert into public.meet_private(meet_id, lat, lng)
  select m.id, m.lat, m.lng from public.meets m
  where not public.meet_is_private(m.place_kind, m.vis) and m.lat is not null
    and not exists(select 1 from public.meet_private p where p.meet_id = m.id);
update public.meet_private p set lat = m.lat, lng = m.lng from public.meets m
  where p.meet_id = m.id and p.lat is null and m.lat is not null and not public.meet_is_private(m.place_kind, m.vis);

-- 4) правило «закрыто / нет согласия → приблизительно»
create or replace function public.meet_is_private_m(pk text, vis text, ok boolean) returns boolean language sql immutable as
$$ select coalesce(vis, 'approved') <> 'all' or not coalesce(ok, false) $$;
grant execute on function public.meet_is_private_m(text, text, boolean) to anon, authenticated;

create or replace function public.guard_meet_geo() returns trigger language plpgsql set search_path = public as $$
declare px double precision; py double precision;
begin
  if public.meet_is_private_m(new.place_kind, new.vis, new.loc_exact) then
    new.lat := public.coarse_lat(new.lat); new.lng := public.coarse_lng(new.lng);
  elsif tg_op = 'UPDATE' and new.lat is not distinct from old.lat and new.lng is not distinct from old.lng
        and public.meet_is_private_m(old.place_kind, old.vis, old.loc_exact) then
    -- организатор включил согласие, не меняя место: публикуем подтверждённую точку из meet_private (а не центр квадрата)
    select lat, lng into px, py from public.meet_private where meet_id = new.id;
    if px is not null and py is not null then new.lat := px; new.lng := py; end if;
  end if;
  return new;
end $$;
drop trigger if exists meet_geo_guard on public.meets;
create trigger meet_geo_guard before insert or update of lat, lng, place_kind, vis, loc_exact on public.meets
  for each row execute function public.guard_meet_geo();

-- 5) огрубить уже опубликованные точные точки без согласия (уведомления участникам при этом не рассылаются)
do $$ begin
  if exists(select 1 from pg_trigger where tgname = 'meet_change' and tgrelid = 'public.meets'::regclass) then
    execute 'alter table public.meets disable trigger meet_change'; end if;
end $$;
update public.meets set lat = lat
  where public.meet_is_private_m(place_kind, vis, loc_exact) and lat is not null
    and (lat <> public.coarse_lat(lat) or lng <> public.coarse_lng(lng));
do $$ begin
  if exists(select 1 from pg_trigger where tgname = 'meet_change' and tgrelid = 'public.meets'::regclass) then
    execute 'alter table public.meets enable trigger meet_change'; end if;
end $$;

-- 6) точный адрес собрания: ведущий; одобренные/записавшиеся; всем — только открытое с согласием
create or replace function public.can_see_addr(m bigint) returns boolean language sql stable security definer set search_path = public as
$$ select exists(select 1 from meets where id = m and (uid = auth.uid() or not public.meet_is_private_m(place_kind, vis, loc_exact)))
       or exists(select 1 from meet_reqs where meet_id = m and uid = auth.uid() and status = 'ok') $$;

-- 7) запись: приглашённые и открытые — сразу; открытое ДОМАШНЕЕ без согласия и закрытые — подтверждает ведущий
create or replace function public.on_req_before() returns trigger language plpgsql security definer set search_path = public as $$
declare v text; cap int; n int; pk text; lx boolean;
begin
  select vis, capacity, place_kind, loc_exact into v, cap, pk, lx from meets where id = new.meet_id;
  if tg_op = 'INSERT' then
    if v = 'invite' and not exists(select 1 from meet_invites where meet_id = new.meet_id and uid = new.uid) then raise exception 'Это собрание только по приглашению'; end if;
    new.status := case when v = 'invite' then 'ok'
                       when v = 'all' and coalesce(lx, false) then 'ok'   -- без согласия на точное место адрес — только после одобрения
                       else 'wait' end;   -- статус решает сервер
  end if;
  if new.status = 'ok' and (tg_op = 'INSERT' or old.status <> 'ok') and cap is not null then
    select count(*) into n from meet_reqs where meet_id = new.meet_id and status = 'ok';
    if n >= cap then raise exception 'Мест больше нет'; end if;
  end if;
  return new;
end $$;

-- 8) ячейки: публично точно — только открытая с согласием лидера; иначе квадрат ~500 м (как сейчас у всех)
create or replace function public.guard_cell_geo() returns trigger language plpgsql set search_path = public as $$
declare px double precision; py double precision;
begin
  if coalesce(new.access, 'closed') <> 'open' or not coalesce(new.loc_exact, false) then
    new.lat := public.coarse_lat(new.lat); new.lng := public.coarse_lng(new.lng);
  elsif tg_op = 'UPDATE' and new.lat is not distinct from old.lat and new.lng is not distinct from old.lng
        and (coalesce(old.access, 'closed') <> 'open' or not coalesce(old.loc_exact, false))
        and to_regclass('public.cell_private') is not null then
    execute 'select lat, lng from public.cell_private where cell_id = $1' into px, py using new.id;
    if px is not null and py is not null then new.lat := px; new.lng := py; end if;
  end if;
  return new;
end $$;
drop trigger if exists cell_geo_guard on public.cells;
create trigger cell_geo_guard before insert or update of lat, lng, access, loc_exact on public.cells
  for each row execute function public.guard_cell_geo();

-- 9) точный адрес ячейки (новая таблица): лидер и одобренные участники; всем — открытая с согласием
create table if not exists public.cell_private(
  cell_id bigint primary key references public.cells on delete cascade,
  addr text check (char_length(addr) <= 300), lat double precision, lng double precision,
  updated_at timestamptz default now());
alter table public.cell_private enable row level security;
create or replace function public.can_see_cell_addr(c bigint) returns boolean language sql stable security definer set search_path = public as
$$ select exists(select 1 from cells where id = c and (leader = auth.uid() or (access = 'open' and loc_exact)))
       or exists(select 1 from cell_members where cell_id = c and uid = auth.uid() and status = 'ok') $$;
drop policy if exists cp_read on public.cell_private; create policy cp_read on public.cell_private for select using (public.can_see_cell_addr(cell_id));
drop policy if exists cp_ins on public.cell_private;  create policy cp_ins on public.cell_private for insert with check (public.is_cell_staff(cell_id));
drop policy if exists cp_upd on public.cell_private;  create policy cp_upd on public.cell_private for update using (public.is_cell_staff(cell_id));
drop policy if exists cp_del on public.cell_private;  create policy cp_del on public.cell_private for delete using (public.is_cell_staff(cell_id));
revoke all on public.cell_private from anon, authenticated;
grant select on public.cell_private to anon;
grant select, insert, update, delete on public.cell_private to authenticated;
grant select on public.meet_private to anon;            -- строки отбирает RLS через can_see_addr
grant execute on function public.can_see_addr(bigint), public.can_see_cell_addr(bigint) to anon, authenticated;

-- 10) итоговая проверка: при любом расхождении — ошибка, и вся миграция отменяется
do $$
declare bad text := '';
begin
  if (select count(*) from public.meets) <> (select count(*) from backup_20261202_012.meets) then bad := bad || 'число собраний; '; end if;
  if (select count(*) from public.meet_reqs) <> (select count(*) from backup_20261202_012.meet_reqs) then bad := bad || 'число заявок; '; end if;
  if exists(select status, count(*) from public.meet_reqs group by 1 except select status, count(*) from backup_20261202_012.meet_reqs group by 1)
    then bad := bad || 'статусы заявок; '; end if;
  if (select count(*) from public.cells) <> (select count(*) from backup_20261202_012.cells) then bad := bad || 'число ячеек; '; end if;
  if (select count(*) from public.cell_members) <> (select count(*) from backup_20261202_012.cell_members) then bad := bad || 'участники ячеек; '; end if;
  if (select count(*) from public.meet_private) < (select count(*) from backup_20261202_012.meet_private) then bad := bad || 'адреса собраний потеряны; '; end if;
  if exists(select 1 from backup_20261202_012.meet_private b left join public.meet_private p using (meet_id)
            where p.meet_id is null or p.addr is distinct from b.addr) then bad := bad || 'адрес изменён или потерян; '; end if;
  if exists(select 1 from backup_20261202_012.meets b join public.meets m using (id)
            where not public.meet_is_private(b.place_kind, b.vis) and b.lat is not null
              and not exists(select 1 from public.meet_private p where p.meet_id = b.id and p.lat is not null))
    then bad := bad || 'точная точка открытого собрания не сохранена; '; end if;
  if exists(select 1 from public.meets where public.meet_is_private_m(place_kind, vis, loc_exact) and lat is not null
            and (lat <> public.coarse_lat(lat) or lng <> public.coarse_lng(lng))) then bad := bad || 'точная точка без согласия публична; '; end if;
  if not (select relrowsecurity from pg_class where oid = 'public.cell_private'::regclass) then bad := bad || 'RLS cell_private; '; end if;
  if has_schema_privilege('anon', 'backup_20261202_012', 'usage') or has_schema_privilege('authenticated', 'backup_20261202_012', 'usage')
    then bad := bad || 'резервная схема доступна приложению; '; end if;
  if bad <> '' then raise exception '012: итоговая проверка не пройдена, всё отменено: %', bad; end if;
end $$;

commit;
