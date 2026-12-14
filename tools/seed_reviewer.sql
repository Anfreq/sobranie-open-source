-- Демо-данные для аккаунта проверяющих Google Play. ТОЛЬКО для sobranie-test (вымышленные данные, настоящих людей нет).
-- Как запускать — docs/PLAY_REVIEWER_ACCOUNT.md. Пароль и почта проверяющего в репозиторий НЕ записываются.
--   select set_config('sob.i_am_on_test_db', 'yes', false);        -- защита от запуска на рабочей базе
--   select set_config('sob.reviewer_email', 'почта-проверяющего', false);
-- Скрипт повторяемый: второй запуск ничего не дублирует.
do $$
declare em text := lower(trim(coalesce(current_setting('sob.reviewer_email', true), ''))); u uuid; n int;
begin
  if coalesce(current_setting('sob.i_am_on_test_db', true), '') <> 'yes' then
    raise exception 'остановлено: подтвердите, что это sobranie-test (sob.i_am_on_test_db = yes)'; end if;
  if em = '' then raise exception 'не задана sob.reviewer_email'; end if;
  select id into u from auth.users where lower(email) = em and email_confirmed_at is not null;
  if u is null then raise exception 'аккаунт % не найден или почта не подтверждена: сначала создайте его в Authentication → Users', em; end if;
  -- второй предохранитель: на рабочей базе много настоящих людей
  select count(*) into n from auth.users;
  if n > 200 then raise exception 'в базе % аккаунтов — это похоже на рабочую базу, остановлено', n; end if;

  insert into public.profiles(uid, name, nick) values (u, 'Проверяющий (демо)', 'reviewer_demo')
    on conflict (uid) do update set name = excluded.name;
  if not exists (select 1 from public.prayers where uid = u) then
    insert into public.prayers(uid, who, t) values
      (u, 'Демо', 'Демо-молитва: прошу мира для всех участников проверки приложения'),
      (u, 'Демо', 'Демо-молитва: благодарность за хорошую погоду в день проверки');
  end if;
  if not exists (select 1 from public.posts where uid = u) then
    insert into public.posts(uid, t) values (u, 'Демо-запись: это вымышленные данные для проверки приложения Google Play.');
  end if;
  if not exists (select 1 from public.meets where uid = u) then
    insert into public.meets(uid, t, lat, lng, starts_at)
      values (u, 'Демо-собрание (вымышленное)', 54.3233, 10.1228, now() + interval '3 days');
  end if;
  raise notice 'демо-данные для % готовы', em;
end $$;
