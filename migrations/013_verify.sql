-- Проверка после 013: каждая строка должна быть true.
select 'триггер на месте', exists(select 1 from pg_trigger where tgname = 'meet_place_guard');
select 'RLS включён', (select relrowsecurity from pg_class where oid = 'public.meet_place_private'::regclass);
select 'у закрытых собраний нет примет в meets', not exists(select 1 from public.meets
  where public.meet_is_private_m(place_kind, vis, loc_exact) and (place_note is not null or place_photo is not null));
select 'ни одна примета не потеряна', not exists(select 1 from backup_20261202.meets_place b
  where not exists(select 1 from public.meets m where m.id = b.id and m.place_note is not distinct from b.place_note and m.place_photo is not distinct from b.place_photo)
    and not exists(select 1 from public.meet_place_private p where p.meet_id = b.id and p.note is not distinct from b.place_note and p.photo is not distinct from b.place_photo)
    and exists(select 1 from public.meets m where m.id = b.id));
select 'API не может писать напрямую', not has_table_privilege('authenticated', 'public.meet_place_private', 'insert')
  and not has_table_privilege('anon', 'public.meet_place_private', 'insert');
