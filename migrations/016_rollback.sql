-- «Собрание» — откат миграции 016 (вернуть состояние после 015). Применять только вместе с 016 и после отдельного разрешения.
revoke select (uid, name, nick, photo, kind, verified) on public.profiles from anon, authenticated;
grant select on public.profiles to anon, authenticated;
-- my_profile() возвращается к SECURITY INVOKER (как в 015): для владельца строка та же, RLS действует.
create or replace function public.my_profile() returns setof public.profiles
  language sql stable security invoker set search_path = public as
$$ select p.* from public.profiles p where p.uid = auth.uid() $$;
revoke execute on function public.my_profile() from public, anon;
grant execute on function public.my_profile() to authenticated;
