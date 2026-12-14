-- «Собрание» — миграция 015, ШАГ 1: публичный профиль по белому списку полей.
-- Открыто по умолчанию: uid, name, nick, photo, kind, verified.
-- Остальные поля (city, church, about, verse, vref, langs, soc, mins, banner, roles, private, show_lists, dm_from)
-- в представление НЕ входят.
-- Шаг 1 НЕ закрывает прямое чтение таблицы profiles (политика p_read и право select для anon остаются),
-- потому что приложение ещё читает её. Закрытие — отдельная миграция после перевода приложения.
-- Повторный запуск безопасен. Данные не удаляет.

-- Публичное представление.
-- security_invoker = true: представление работает с правами вызывающего, поэтому RLS и права на таблицу profiles
-- действуют так же, как при прямом запросе. Владелец (обход RLS) не используется.
-- security_barrier = true: условия запроса не выполняются раньше ограничения столбцов.
-- Столбцы ограничены списком ниже. Когда на шаге 3 права на таблицу будут сужены до открытых столбцов,
-- представление продолжит работать, а закрытые поля останутся недоступны.
create or replace view public.profiles_public with (security_invoker = true, security_barrier = true) as
  select uid, name, nick, photo, kind, verified
  from public.profiles;

revoke all on public.profiles_public from public;
grant select on public.profiles_public to anon, authenticated;

-- Свой полный профиль. SECURITY INVOKER (по умолчанию): функция работает с правами вызывающего,
-- поэтому RLS действует и обхода нет; строка возвращается только если uid = auth.uid().
create or replace function public.my_profile() returns setof public.profiles
  language sql stable security invoker set search_path = public as
$$ select p.* from public.profiles p where p.uid = auth.uid() $$;

revoke execute on function public.my_profile() from public, anon;
grant execute on function public.my_profile() to authenticated;
