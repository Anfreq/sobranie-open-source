-- 025: постоянный PRO создателя — только через серверную функцию (service_role / SQL-редактор владельца).
-- ПРОЕКТ. НЕ ПРИМЕНЯТЬ без отдельного разрешения Антона. Требует 023 (таблица pro_entitlements).
-- Правила:
--  • функция НЕ читает и НЕ меняет app_admins / app_moderators: PRO создателя не зависит от админской роли;
--  • функция не вставляет строки сама по себе для существующих аккаунтов: её вызывает владелец для конкретного uid;
--  • anon и authenticated вызвать функцию не могут (revoke, проверяется тестом);
--  • повторный вызов идемпотентен: одна строка на uid, source = 'creator_permanent', expires_at = null.
-- Пример вызова (НЕ выполнять без согласия): select public.grant_creator_pro('<uuid создателя>');

begin;

create or replace function public.grant_creator_pro(p_uid uuid)
returns text
language plpgsql
security definer
set search_path = public, auth
as $$
begin
  if p_uid is null then
    raise exception 'uid не задан';
  end if;
  if not exists (select 1 from auth.users where id = p_uid) then
    raise exception 'аккаунт не найден';
  end if;
  insert into public.pro_entitlements(uid, source, active, expires_at, updated_at)
  values (p_uid, 'creator_permanent', true, null, now())
  on conflict (uid) do update
    set source = 'creator_permanent', active = true, expires_at = null, updated_at = now();
  return 'creator_permanent';
end
$$;

revoke all on function public.grant_creator_pro(uuid) from public, anon, authenticated;
grant execute on function public.grant_creator_pro(uuid) to service_role;

commit;
