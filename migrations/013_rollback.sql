-- Откат 013: убрать триггер переноса. Приметы НЕ возвращаются в публичную таблицу автоматически — это снова
-- открыло бы их всем. Таблица meet_place_private и копия backup_20261202 остаются (доступ — как был).
-- Если нужно вернуть всё как до 013 (в том числе прежнюю видимость примет) — отдельное решение Антона, блок ниже.
begin;
do $$ begin
  if to_regclass('public.meet_place_private') is null then raise exception '013 не применена: нет meet_place_private — откат не нужен'; end if;
end $$;
drop trigger if exists meet_place_guard on public.meets;
drop function if exists public.guard_meet_place();
-- проверка: приметы закрытых собраний в публичной таблице не появились
do $$ declare n int; begin
  select count(*) into n from public.meets m where public.meet_is_private_m(m.place_kind, m.vis, m.loc_exact)
    and (m.place_note is not null or m.place_photo is not null);
  if n > 0 then raise exception 'откат 013: у % закрытых собраний приметы в публичной таблице', n; end if;
end $$;
commit;

-- ТОЛЬКО по отдельному решению (возвращает приметы закрытых собраний в публичную таблицу, как до 013):
-- update public.meets m set place_note = b.place_note, place_photo = b.place_photo
--   from backup_20261202.meets_place b where b.id = m.id;
