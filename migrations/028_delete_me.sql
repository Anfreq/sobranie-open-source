-- Проверка порядка: без предыдущей миграции 027 эта не применяется (ничего не меняется).
do $guard$ begin
  if to_regclass('sob_private.otp_rate') is null then raise exception 'ТРЕБУЕТСЯ МИГРАЦИЯ 027: сначала примените её (порядок 026 → 027 → 028 → 029 → 030 → 031)'; end if;
end $guard$;

-- 028: безопасное удаление СВОЕГО аккаунта (требование Google Play: удаление внутри приложения).
-- Вызывает приложение (deleteAccount → rpc/delete_me). Без параметров: удаляется только auth.uid().
-- Что делает:
--   1. файлы пользователя в бакете evidence (запасной путь: приложение удаляет их через Storage API до вызова);
--   2. обнуляет ссылки БЕЗ внешнего ключа (журнал модерации остаётся, но без личности), удаляет коды входа auth_otp;
--   3. церкви, созданные пользователем, удаляются вместе с аккаунтом (так устроена таблица churches: created_by not null + каскад;
--      передача владения не предусмотрена — это решение Антона, см. отчёт);
--   4. удаляет строку auth.users → каскадно уходят профиль и все связанные записи (молитвы, сообщения, собрания,
--      группы, чаты, подписки, блокировки, жалобы, викторины, PRO, заявки и т. д.).
-- Применять только к sobranie-test, после 026 и 027. Откат: 028_rollback.sql.
create or replace function public.delete_me() returns jsonb
language plpgsql security definer set search_path = ''
as $$
declare
  me uuid := auth.uid();
  files int := 0;
  left_files int := 0;
begin
  if me is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  if not exists (select 1 from auth.users where id = me) then
    return jsonb_build_object('deleted', false, 'reason', 'no_account');   -- повтор после удаления: безопасно
  end if;

  -- файлы-доказательства (папка = uid). Supabase может запретить прямое удаление строк хранилища — тогда не мешаем удалению аккаунта.
  begin
    perform set_config('storage.allow_delete_query', 'true', true);
    delete from storage.objects where bucket_id = 'evidence' and (storage.foldername(name))[1] = me::text;
    get diagnostics files = row_count;
  exception when others then
    select count(*) into left_files from storage.objects where bucket_id = 'evidence' and (storage.foldername(name))[1] = me::text;
  end;

  -- ссылки без внешнего ключа
  update public.moderation_log set actor = null where actor = me;
  update public.app_moderators set added_by = null where added_by = me;
  update public.church_staff set added_by = null where added_by = me;
  update public.church_verifications set reviewed_by = null where reviewed_by = me;
  update public.meet_invites set invited_by = null where invited_by = me;
  delete from public.auth_otp where user_id = me;

  delete from auth.users where id = me;   -- каскад: профиль и всё личное
  return jsonb_build_object('deleted', true, 'files_removed', files, 'files_left', left_files);
end $$;

revoke all on function public.delete_me() from public, anon;
grant execute on function public.delete_me() to authenticated;
