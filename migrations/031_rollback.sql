-- Откат 031. Возвращает прежние политики и функции (как в 001/002/005/017/021/028/029). Данные очереди и хешей удаляются.
drop trigger if exists no_banned_signup on auth.users;
drop function if exists sob_private.no_banned_signup();
drop function if exists public.mod_lift_email(text);
drop function if exists public.purge_claim(int), public.purge_done(bigint[]), public.purge_fail(bigint, text), public.purge_stats();

drop policy if exists pr_read on public.prayers; create policy pr_read on public.prayers for select using (true);
drop policy if exists po_read on public.posts;
create policy po_read on public.posts for select using (
  uid = auth.uid()
  or (visibility = 'public' and (church_id is not null or not sob_private.is_closed_author(uid)))
  or (visibility <> 'private' and sob_private.is_approved_follower(uid)));
drop policy if exists q_read on public.quizzes; create policy q_read on public.quizzes for select using (true);
drop policy if exists m_read on public.meets;
create policy m_read on public.meets for select using (
  case when vis = 'invite' then
         (uid = auth.uid() or public.is_invited(id) or public.is_creator())
       else
         (cell_id is null
          or uid = auth.uid()
          or sob_private.is_cell_viewer(cell_id)
          or exists (select 1 from public.cells c where c.id = meets.cell_id and c.access = 'open'))
  end);
drop policy if exists ms_read on public.messages; create policy ms_read on public.messages for select using (public.is_member(chat_id));
drop policy if exists r_ins on public.meet_reqs;  create policy r_ins on public.meet_reqs for insert with check (uid = auth.uid() and public.is_real());
drop policy if exists "s_ins" on public.prayer_support; create policy "s_ins" on public.prayer_support for insert with check (uid = auth.uid());
drop policy if exists "h_ins" on public.prayer_hits; create policy "h_ins" on public.prayer_hits for insert with check (uid = auth.uid());
drop function if exists sob_private.blocked_with_meet(bigint), sob_private.blocked_with_prayer(bigint), sob_private.i_blocked(uuid), sob_private.blocked_either(uuid, uuid);

update public.user_sanctions set until = now() where kind = 'ban';
delete from public.user_sanctions where kind = 'ban';
alter table public.user_sanctions drop constraint if exists user_sanctions_kind_check;
alter table public.user_sanctions add constraint user_sanctions_kind_check check (kind in ('suspend'));
update public.reports set decision = 'warn' where decision = 'ban';
alter table public.reports drop constraint if exists reports_decision_check;
alter table public.reports add constraint reports_decision_check check (decision is null or decision in ('dismiss', 'remove', 'warn', 'suspend'));

create or replace function public.mod_decide_report(rid bigint, d text, rs text) returns void
language plpgsql security definer set search_path = '' as $$
declare r public.reports; me uuid := auth.uid(); t uuid; n int;
begin
  if me is null or not public.is_mod('reports') then raise exception 'not allowed' using errcode = '42501'; end if;
  if d is null or d not in ('dismiss', 'remove', 'warn', 'suspend') then raise exception 'bad decision' using errcode = '22023'; end if;
  if d <> 'dismiss' and char_length(trim(coalesce(rs, ''))) < 3 then raise exception 'reason required' using errcode = '22023'; end if;
  select * into r from public.reports where id = rid for update;
  if not found then raise exception 'not found' using errcode = 'P0002'; end if;
  if r.status <> 'open' then raise exception 'already handled' using errcode = '55000'; end if;
  t := r.target_uid;
  if t is not null then
    if t = me then raise exception 'self' using errcode = '42501'; end if;
    -- создатель определяется серверной ролью (app_admins, как в is_creator), а не почтой в коде
    if exists (select 1 from public.app_admins a where a.uid = t) or exists (select 1 from public.app_moderators m where m.uid = t) then raise exception 'moderator is protected' using errcode = '42501'; end if;
  end if;
  if d in ('warn', 'suspend') and t is null then raise exception 'no target' using errcode = 'P0002'; end if;
  if d = 'remove' then
    if r.kind = 'prayer' then delete from public.prayers where id::text = r.ref;
    elsif r.kind = 'post' then delete from public.posts where id::text = r.ref;
    elsif r.kind = 'message' then delete from public.messages where id::text = r.ref;
    elsif r.kind = 'meet' then delete from public.meets where id::text = r.ref;
    else raise exception 'cannot remove' using errcode = '22023'; end if;
    get diagnostics n = row_count;
  end if;
  if d = 'suspend' then
    insert into public.user_sanctions(uid, kind, until, reason, report_id, by) values (t, 'suspend', now() + interval '7 days', left(rs, 500), rid, me);
  end if;
  update public.reports set status = 'done', decision = d, decision_reason = left(rs, 500), handled_by = me, handled_at = now() where id = rid;
  perform public.mod_log('report_' || d, r.kind, r.ref, left('#' || rid || case when rs is null then '' else ': ' || rs end, 500));
  if t is not null and d = 'remove' then perform public.notify(t, 'moderation', 'Твоя публикация удалена модератором', left(rs, 300), 'report:' || rid); end if;
  if t is not null and d = 'warn' then perform public.notify(t, 'moderation', 'Предупреждение модератора', left(rs, 300), 'report:' || rid); end if;
  if t is not null and d = 'suspend' then perform public.notify(t, 'moderation', 'Публикации ограничены на 7 дней', left(rs, 300), 'report:' || rid); end if;
  perform public.notify(r.uid, 'moderation', 'Жалоба рассмотрена', 'Спасибо, что помогаешь сделать «Собрание» безопаснее.', 'report:' || rid);
end $$;
create or replace function public.mod_unsuspend(u uuid, rs text) returns void
language plpgsql security definer set search_path = '' as $$
begin
  if auth.uid() is null or not public.is_mod('reports') then raise exception 'not allowed' using errcode = '42501'; end if;
  update public.user_sanctions set until = now() where uid = u and until > now();
  perform public.mod_log('unsuspend', 'user', u::text, left(coalesce(rs, ''), 500));
  perform public.notify(u, 'moderation', 'Ограничение снято', 'Ты снова можешь публиковать.', null);
end $$;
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

do $$ begin
  if exists (select 1 from pg_extension where extname = 'pg_cron') then perform cron.unschedule('sob-retention-cleanup'); end if;
exception when others then null; end $$;
drop function if exists sob_private.retention_cleanup();
drop function if exists sob_private.ban_remember(uuid, timestamptz), sob_private.email_hash(text), sob_private.norm_email(text);
drop table if exists sob_private.ban_hashes, sob_private.ban_pepper, sob_private.storage_purge;
drop index if exists public.blocks_blocked_uid;
drop trigger if exists no_suspended on public.quizzes;
drop trigger if exists no_suspended on public.prayer_support;
drop trigger if exists no_suspended on public.meet_reqs;
