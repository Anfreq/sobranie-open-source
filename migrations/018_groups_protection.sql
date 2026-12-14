-- «Собрание» — миграция 018 (ЧЕРНОВИК: НЕ ПРИМЕНЯТЬ без отдельного разрешения Антона).
-- Защита домашних групп (cells): описание, правила, расписание, лидер и точные координаты закрытой группы
-- не отдаются гостям и посторонним. Собрания групп (meets.cell_id) — только участникам открытых групп и участникам закрытых.
-- Требует: 017 не обязательна, но схема sob_private создаётся здесь, если её ещё нет.
-- Приложение должно быть переведено ДО применения: список групп — по колонкам; карточка — rpc/cell_detail;
-- записи в cells — с Prefer: return=minimal (иначе PostgREST требует SELECT на все колонки). См. groups_protection_PLAN.md.
-- Откат: migrations/018_rollback.sql.

create schema if not exists sob_private;
revoke all on schema sob_private from public;
grant usage on schema sob_private to anon, authenticated;

-- 1. Может ли текущий пользователь видеть закрытые данные группы: участник со статусом ok, лидер, помощник или создатель.
create or replace function sob_private.is_cell_viewer(c bigint) returns boolean
  language sql stable security definer set search_path = public as
$$ select exists(select 1 from public.cells where id = c and leader = auth.uid())
       or exists(select 1 from public.cell_members where cell_id = c and uid = auth.uid() and status = 'ok')
       or public.is_creator() $$;
revoke execute on function sob_private.is_cell_viewer(bigint) from public;
grant execute on function sob_private.is_cell_viewer(bigint) to anon, authenticated;

-- 2. Список групп: гость и любой пользователь видят только публичные колонки.
--    Не выдаются: about, rules, schedule, leader, lat, lng, loc_exact (в карточке отдаётся только булевый флаг; точный адрес — в cell_private).
revoke select on public.cells from anon, authenticated;
grant select (id, name, cover, church_id, lang, ckind, access, area, members, created_at) on public.cells to anon, authenticated;

-- 3. Карточка группы. Открытая группа: описание, расписание и лидер видны всем, правила — только участникам.
--    Закрытая группа: только участникам (статус ok), лидеру и помощникам.
create or replace function public.cell_detail(p_id bigint)
returns table(id bigint, name text, cover text, about text, rules text, leader uuid, church_id bigint,
              schedule jsonb, lang text, ckind text, access text, area text, lat double precision, lng double precision,
              loc_exact boolean, members int, created_at timestamptz)
  language sql stable security definer set search_path = public as $$
  select c.id, c.name, c.cover, c.about,
         case when sob_private.is_cell_viewer(c.id) then c.rules end,
         c.leader, c.church_id, c.schedule, c.lang, c.ckind, c.access, c.area,
         case when (c.access = 'open' and c.loc_exact) or sob_private.is_cell_viewer(c.id) then c.lat end,
         case when (c.access = 'open' and c.loc_exact) or sob_private.is_cell_viewer(c.id) then c.lng end,
         c.loc_exact, c.members, c.created_at
  from public.cells c
  where c.id = p_id and (c.access = 'open' or sob_private.is_cell_viewer(c.id)) $$;
revoke execute on function public.cell_detail(bigint) from public, anon;
grant execute on function public.cell_detail(bigint) to anon, authenticated;

-- 3a. Точки на карте: открытая группа с согласием лидера на точную публикацию (loc_exact), либо точка видна участнику/лидеру.
--     Закрытая группа гостю и посторонним не отдаётся. Колонки only: id, lat, lng.
create or replace function public.cells_map()
returns table(id bigint, lat double precision, lng double precision)
  language sql stable security definer set search_path = public as $$
  select c.id, c.lat, c.lng from public.cells c
  where c.lat is not null and ((c.access = 'open' and c.loc_exact) or sob_private.is_cell_viewer(c.id)) $$;
revoke execute on function public.cells_map() from public, anon;
grant execute on function public.cells_map() to anon, authenticated;

-- 3b. Группы, которые ведёт текущий пользователь (нужно для прав лидера без чтения колонки leader в списке).
create or replace function public.my_led_cells() returns setof bigint
  language sql stable security definer set search_path = public as $$
  select c.id from public.cells c where c.leader = auth.uid() $$;
revoke execute on function public.my_led_cells() from public, anon;
grant execute on function public.my_led_cells() to authenticated;

-- 4. Собрания групп. Собрание открытой группы — видно всем; собрание закрытой группы — участникам и ведущему.
drop policy if exists m_read on public.meets;
create policy m_read on public.meets for select using (
  cell_id is null
  or uid = auth.uid()
  or sob_private.is_cell_viewer(cell_id)
  or exists (select 1 from public.cells c where c.id = meets.cell_id and c.access = 'open'));

-- Ведущий группы по-прежнему может создавать и менять собрания: политики m_ins и m_upd не меняются.
-- Записи в cells (создание, изменение, удаление) остаются под существующими политиками ce_ins, ce_upd, ce_del.
-- Политика ce_read (using true) не меняется: она ограничивает строки, а колонки ограничены грантами выше.
