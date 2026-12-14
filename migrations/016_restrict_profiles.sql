-- «Собрание» — миграция 016 (ЧЕРНОВИК: НЕ ПРИМЕНЯТЬ без разрешения Антона).
-- Закрывает прямое чтение профилей: anon и authenticated видят в таблице profiles только открытые столбцы.
-- Закрытые поля (city, church, about, verse, vref, langs, soc, mins, banner, roles, private, show_lists, dm_from)
-- доступны только владельцу через my_profile().
-- Условия: 015 применена; приложение переведено на profiles_public и my_profile(); записи профиля с return=minimal.
-- Откат: migrations/016_rollback.sql.

-- 1. Свой профиль. SECURITY DEFINER нужен: после revoke право SELECT на закрытые столбцы есть только у владельца функции.
--    Фильтр строго по auth.uid(), поэтому чужая строка не вернётся; search_path зафиксирован; execute только у authenticated.
create or replace function public.my_profile() returns setof public.profiles
  language sql stable security definer set search_path = public as
$$ select p.* from public.profiles p where p.uid = auth.uid() $$;
revoke execute on function public.my_profile() from public, anon;
grant execute on function public.my_profile() to authenticated;

-- 2. Права на столбцы таблицы profiles: только открытые столбцы для всех.
--    Политика p_read (using true) остаётся: profiles_public (security_invoker = true) читает строки
--    по этой политике и отдаёт только открытые столбцы, для которых выданы права ниже.
revoke select on public.profiles from anon, authenticated;
grant select (uid, name, nick, photo, kind, verified) on public.profiles to anon, authenticated;
