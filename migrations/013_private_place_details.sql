-- 013 (ПРОЕКТ, не применена; редакция 2 от 02.12.2026): приметы места — только тем, кто видит точный адрес.
-- Касается закрытых собраний и открытых БЕЗ согласия на точное место (правило 012): ориентир и фото выдают место.
-- Проблема (найдена 02.12.2026, test/db_location_privacy.py): «Ориентир» (place_note, например «вход со двора, 3 этаж»)
-- и фото места (place_photo) хранятся в публичной таблице meets — гость читает их даже у закрытого домашнего собрания.
-- Решение: для закрытого собрания триггер BEFORE переносит их в закрытую таблицу meet_place_private ДО записи строки,
-- поэтому в meets (и в журнале изменений базы) их нет. Читают: организатор, одобренные участники, а у открытых — все
-- (то же правило can_see_addr, что и для точного адреса). Писать в таблицу напрямую через API нельзя — только триггер.
-- Требует 012 (meet_is_private_m). Откат: migrations/013_rollback.sql. Проверка: migrations/013_verify.sql.
-- Совместимость с основной версией: создание и правка собраний работают как раньше (поля те же); но у ЗАКРЫТЫХ
-- собраний основная версия перестанет показывать «Ориентир» и фото (она читает их из meets). Тестовая версия читает оба места.

begin;
-- предпроверка: 012 применена
do $$ begin
  if to_regprocedure('public.meet_is_private_m(text,text,boolean)') is null
     or not exists(select 1 from information_schema.columns where table_schema = 'public' and table_name = 'meets' and column_name = 'loc_exact')
     or not exists(select 1 from information_schema.columns where table_schema = 'public' and table_name = 'meets' and column_name = 'place_photo')
  then raise exception '013: сначала примените 012 (или схема отличается) — ничего не изменено'; end if;
end $$;

-- 0) резервная копия (внутри базы; доступ только у владельца)
create schema if not exists backup_20261202;
create table if not exists backup_20261202.meets_place as
  select id, place_note, place_photo from public.meets where place_note is not null or place_photo is not null;
revoke all on schema backup_20261202 from public;
do $$ begin execute 'revoke all on schema backup_20261202 from anon, authenticated'; exception when undefined_object then null; end $$;

-- 1) закрытая таблица примет места
create table if not exists public.meet_place_private(
  meet_id bigint primary key references public.meets on delete cascade deferrable initially deferred,
  note text check (char_length(note) <= 300), photo text, updated_at timestamptz default now());
alter table public.meet_place_private enable row level security;
revoke all on public.meet_place_private from anon, authenticated;
grant select on public.meet_place_private to anon, authenticated;          -- строки отбирает RLS ниже
drop policy if exists mpp_read on public.meet_place_private;
create policy mpp_read on public.meet_place_private for select using (public.can_see_addr(meet_id));

-- 2) перенос до записи: у закрытого собрания place_note / place_photo в meets не попадают
create or replace function public.guard_meet_place() returns trigger language plpgsql security definer set search_path = public as $$
begin
  if public.meet_is_private_m(new.place_kind, new.vis, new.loc_exact) then
    if new.place_note is not null or new.place_photo is not null
       or (tg_op = 'UPDATE' and (old.place_note is not null or old.place_photo is not null)) then
      insert into meet_place_private as p (meet_id, note, photo)
        values (new.id, coalesce(new.place_note, case when tg_op = 'UPDATE' then old.place_note end),
                        coalesce(new.place_photo, case when tg_op = 'UPDATE' then old.place_photo end))
      on conflict (meet_id) do update set
        note = case when new.place_note is not null then excluded.note else p.note end,
        photo = case when new.place_photo is not null then excluded.photo else p.photo end,
        updated_at = now();
    end if;
    new.place_note := null; new.place_photo := null;
  elsif tg_op = 'UPDATE' and new.place_note is null and new.place_photo is null
        and public.meet_is_private_m(old.place_kind, old.vis, old.loc_exact) then
    -- организатор открыл точное место: приметы снова публичны вместе с точкой
    select note, photo into new.place_note, new.place_photo from meet_place_private where meet_id = new.id;
  end if;
  return new;
end $$;
revoke all on function public.guard_meet_place() from public, anon, authenticated;
drop trigger if exists meet_place_guard on public.meets;
create trigger meet_place_guard before insert or update of place_note, place_photo, place_kind, vis, loc_exact on public.meets
  for each row execute function public.guard_meet_place();

-- 3) уже опубликованные закрытые собрания: перенести приметы (копия — в backup_20261202)
insert into public.meet_place_private(meet_id, note, photo)
  select id, place_note, place_photo from public.meets
  where public.meet_is_private_m(place_kind, vis, loc_exact) and (place_note is not null or place_photo is not null)
on conflict (meet_id) do nothing;
update public.meets set place_note = null, place_photo = null
  where public.meet_is_private_m(place_kind, vis, loc_exact) and (place_note is not null or place_photo is not null);

-- 4) итоговая проверка: при расхождении — всё отменяется
do $$ declare bad text := ''; begin
  if exists(select 1 from public.meets where public.meet_is_private_m(place_kind, vis, loc_exact) and (place_note is not null or place_photo is not null))
    then bad := bad || 'приметы закрытых в публичной таблице; '; end if;
  if exists(select 1 from backup_20261202.meets_place b
            where exists(select 1 from public.meets m where m.id = b.id)
              and not exists(select 1 from public.meets m where m.id = b.id and m.place_note is not distinct from b.place_note and m.place_photo is not distinct from b.place_photo)
              and not exists(select 1 from public.meet_place_private p where p.meet_id = b.id and p.note is not distinct from b.place_note and p.photo is not distinct from b.place_photo))
    then bad := bad || 'примета потеряна; '; end if;
  if has_table_privilege('authenticated', 'public.meet_place_private', 'insert') or has_table_privilege('anon', 'public.meet_place_private', 'insert')
    then bad := bad || 'запись в закрытую таблицу через API; '; end if;
  if bad <> '' then raise exception '013: итоговая проверка не пройдена, всё отменено: %', bad; end if;
end $$;
commit;
