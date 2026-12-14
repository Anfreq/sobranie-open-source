-- Проверка порядка: без предыдущей миграции 030 эта не применяется (ничего не меняется).
do $guard$ begin
  if to_regclass('public.bug_reports') is null then raise exception 'ТРЕБУЕТСЯ МИГРАЦИЯ 030: сначала примените её (порядок 026 → 027 → 028 → 029 → 030 → 031)'; end if;
end $guard$;

-- 031: серверные блокировки, защита от обхода ограничений повторной регистрацией, надёжная очередь удаления файлов.
-- Только sobranie-test, после 026–030. Откат: 031_rollback.sql. Рабочую базу не трогать.
--
-- 1. Блокировки на сервере. До этого сервер закрывал только личные сообщения и подписки, остальное скрывал клиент.
--    Теперь, если один человек заблокировал другого (в любую сторону):
--      • молитвы, публикации, собрания и викторины друг друга не видны (политики чтения);
--      • нельзя подать заявку на чужое собрание, поддержать чужую молитву или отметить «молился»;
--    а сообщения заблокированного скрыты в общих чатах от того, кто заблокировал (в обратную сторону — нет, чтобы блок не вскрывался).
--    Модераторы (is_mod('reports')) и создатель видят всё — иначе нельзя разбирать жалобы.
-- 2. Обход ограничения повторной регистрацией. При приостановке/бане сервер запоминает ТОЛЬКО хеш нормализованной почты
--    (sha256 с секретной солью в базе), без самой почты, на срок ограничения (бан — 365 дней). Регистрация с такой почтой
--    блокируется триггером на auth.users. Удаление аккаунта ограничение не снимает. Другие данные (устройство, IP, телефон) не собираются.
--    Честно: это останавливает повтор с той же почтой (включая варианты «+метка» и точки в Gmail), но не человека с новой почтой.
-- 3. Удаление файлов: delete_me кладёт файлы пользователя в очередь sob_private.storage_purge; рабочий процесс (purge-storage)
--    удаляет их через Storage API с повторами и растущей паузой; после 12 неудач запись помечается dead для ручного разбора.
-- 4. Решение «ban» для модератора (приостановка без срока), удаление викторины по жалобе.

create schema if not exists sob_private;
grant usage on schema sob_private to anon, authenticated;

-- ===== 1. БЛОКИРОВКИ =====
create index if not exists blocks_blocked_uid on public.blocks(blocked, uid);

create or replace function sob_private.blocked_either(a uuid, b uuid) returns boolean
language sql stable security definer set search_path = '' as $$
  select a is not null and b is not null and a <> b
    and (select auth.uid()) in (a, b)          -- только про себя: посторонний не узнает, кто кого заблокировал
    and exists (
    select 1 from public.blocks x where (x.uid = a and x.blocked = b) or (x.uid = b and x.blocked = a)) $$;
create or replace function sob_private.i_blocked(b uuid) returns boolean
language sql stable security definer set search_path = '' as $$
  select b is not null and exists (select 1 from public.blocks x where x.uid = (select auth.uid()) and x.blocked = b) $$;
create or replace function sob_private.blocked_with_meet(m bigint) returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (select 1 from public.meets x where x.id = m and sob_private.blocked_either(x.uid, (select auth.uid()))) $$;
create or replace function sob_private.blocked_with_prayer(p bigint) returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (select 1 from public.prayers x where x.id = p and sob_private.blocked_either(x.uid, (select auth.uid()))) $$;
revoke all on function sob_private.blocked_either(uuid, uuid), sob_private.i_blocked(uuid), sob_private.blocked_with_meet(bigint), sob_private.blocked_with_prayer(bigint) from public;
grant execute on function sob_private.blocked_either(uuid, uuid), sob_private.i_blocked(uuid), sob_private.blocked_with_meet(bigint), sob_private.blocked_with_prayer(bigint) to anon, authenticated;

drop policy if exists pr_read on public.prayers;
create policy pr_read on public.prayers for select using (
  uid = (select auth.uid()) or not sob_private.blocked_either(uid, (select auth.uid())) or (select public.is_mod('reports')));

drop policy if exists po_read on public.posts;
create policy po_read on public.posts for select using (
  (   uid = auth.uid()
   or (visibility = 'public' and (church_id is not null or not sob_private.is_closed_author(uid)))
   or (visibility <> 'private' and sob_private.is_approved_follower(uid)))
  and (uid = (select auth.uid()) or not sob_private.blocked_either(uid, (select auth.uid())) or (select public.is_mod('reports'))));

drop policy if exists q_read on public.quizzes;
create policy q_read on public.quizzes for select using (
  uid = (select auth.uid()) or not sob_private.blocked_either(uid, (select auth.uid())) or (select public.is_mod('reports')));

drop policy if exists m_read on public.meets;
create policy m_read on public.meets for select using (
  (case when vis = 'invite' then
         (uid = auth.uid() or public.is_invited(id) or public.is_creator())
       else
         (cell_id is null
          or uid = auth.uid()
          or sob_private.is_cell_viewer(cell_id)
          or exists (select 1 from public.cells c where c.id = meets.cell_id and c.access = 'open'))
  end)
  and (uid = (select auth.uid()) or not sob_private.blocked_either(uid, (select auth.uid())) or (select public.is_mod('reports'))));

drop policy if exists ms_read on public.messages;
create policy ms_read on public.messages for select using (
  public.is_member(chat_id) and (uid = (select auth.uid()) or not sob_private.i_blocked(uid)));

drop policy if exists r_ins on public.meet_reqs;
create policy r_ins on public.meet_reqs for insert with check (
  uid = auth.uid() and public.is_real() and not sob_private.blocked_with_meet(meet_id));
drop policy if exists "s_ins" on public.prayer_support;
create policy "s_ins" on public.prayer_support for insert with check (
  uid = auth.uid() and not sob_private.blocked_with_prayer(prayer_id));
drop policy if exists "h_ins" on public.prayer_hits;
create policy "h_ins" on public.prayer_hits for insert with check (
  uid = auth.uid() and not sob_private.blocked_with_prayer(prayer_id));

-- ===== 2. ОБХОД ОГРАНИЧЕНИЙ =====
alter table public.user_sanctions drop constraint if exists user_sanctions_kind_check;
alter table public.user_sanctions add constraint user_sanctions_kind_check check (kind in ('suspend', 'ban'));
alter table public.reports drop constraint if exists reports_decision_check;
alter table public.reports add constraint reports_decision_check check (decision is null or decision in ('dismiss', 'remove', 'warn', 'suspend', 'ban'));

create table if not exists sob_private.ban_pepper(
  only_row boolean primary key default true check (only_row),
  v text not null default replace(gen_random_uuid()::text || gen_random_uuid()::text, '-', ''));
insert into sob_private.ban_pepper default values on conflict do nothing;
create table if not exists sob_private.ban_hashes(
  h text primary key, until timestamptz not null, kind text not null default 'sanction', created_at timestamptz not null default now());
create index if not exists ban_hashes_until on sob_private.ban_hashes(until);
revoke all on sob_private.ban_pepper, sob_private.ban_hashes from public, anon, authenticated;

create or replace function sob_private.norm_email(e text) returns text language plpgsql immutable set search_path = '' as $$
declare l text; d text;
begin
  e := lower(btrim(coalesce(e, '')));
  if position('@' in e) = 0 then return e; end if;
  l := split_part(split_part(e, '@', 1), '+', 1); d := split_part(e, '@', 2);
  if d in ('gmail.com', 'googlemail.com') then l := replace(l, '.', ''); d := 'gmail.com'; end if;
  return l || '@' || d;
end $$;
create or replace function sob_private.email_hash(e text) returns text language sql stable security definer set search_path = '' as $$
  select case when e is null or btrim(e) = '' then null
         else encode(sha256(convert_to((select v from sob_private.ban_pepper) || ':' || sob_private.norm_email(e), 'UTF8')), 'hex') end $$;
create or replace function sob_private.ban_remember(u uuid, until_ timestamptz) returns void
language plpgsql security definer set search_path = '' as $$
declare em text; hh text;
begin
  if u is null or until_ is null or until_ <= now() then return; end if;
  select x.email into em from auth.users x where x.id = u;
  hh := sob_private.email_hash(em);
  if hh is null then return; end if;
  insert into sob_private.ban_hashes(h, until) values (hh, least(until_, now() + interval '365 days'))
  on conflict (h) do update set until = greatest(sob_private.ban_hashes.until, excluded.until);
end $$;
revoke all on function sob_private.norm_email(text), sob_private.email_hash(text), sob_private.ban_remember(uuid, timestamptz) from public, anon, authenticated;

create or replace function sob_private.no_banned_signup() returns trigger language plpgsql security definer set search_path = '' as $$
begin
  if new.email is not null and btrim(new.email) <> '' then
    delete from sob_private.ban_hashes where until <= now();
    if exists (select 1 from sob_private.ban_hashes b where b.h = sob_private.email_hash(new.email)) then
      raise exception 'registration_restricted' using errcode = '42501';
    end if;
  end if;
  return new;
end $$;
drop trigger if exists no_banned_signup on auth.users;
create trigger no_banned_signup before insert on auth.users for each row execute function sob_private.no_banned_signup();

-- создатель может снять запрет на конкретную почту (человек просит прощения / ошибка модератора)
create or replace function public.mod_lift_email(e text) returns void language plpgsql security definer set search_path = '' as $$
begin
  if auth.uid() is null or not public.is_creator() then raise exception 'not allowed' using errcode = '42501'; end if;
  delete from sob_private.ban_hashes where h = sob_private.email_hash(e);
  perform public.mod_log('lift_email', 'email', 'hash', 'запрет на почту снят');
end $$;
revoke all on function public.mod_lift_email(text) from public, anon;
grant execute on function public.mod_lift_email(text) to authenticated;

create or replace function public.mod_decide_report(rid bigint, d text, rs text) returns void
language plpgsql security definer set search_path = '' as $$
declare r public.reports; me uuid := auth.uid(); t uuid; n int;
begin
  if me is null or not public.is_mod('reports') then raise exception 'not allowed' using errcode = '42501'; end if;
  if d is null or d not in ('dismiss', 'remove', 'warn', 'suspend', 'ban') then raise exception 'bad decision' using errcode = '22023'; end if;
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
  if d in ('warn', 'suspend', 'ban') and t is null then raise exception 'no target' using errcode = 'P0002'; end if;
  if d = 'remove' then
    if r.kind = 'prayer' then delete from public.prayers where id::text = r.ref;
    elsif r.kind = 'post' then delete from public.posts where id::text = r.ref;
    elsif r.kind = 'message' then delete from public.messages where id::text = r.ref;
    elsif r.kind = 'meet' then delete from public.meets where id::text = r.ref;
    elsif r.kind = 'quiz' then delete from public.quizzes where id = r.ref;
    else raise exception 'cannot remove' using errcode = '22023'; end if;
    get diagnostics n = row_count;
  end if;
  if d = 'suspend' then
    insert into public.user_sanctions(uid, kind, until, reason, report_id, by) values (t, 'suspend', now() + interval '7 days', left(rs, 500), rid, me);
    perform sob_private.ban_remember(t, now() + interval '7 days');
  end if;
  if d = 'ban' then
    insert into public.user_sanctions(uid, kind, until, reason, report_id, by) values (t, 'ban', 'infinity', left(rs, 500), rid, me);
    perform sob_private.ban_remember(t, now() + interval '365 days');
  end if;
  update public.reports set status = 'done', decision = d, decision_reason = left(rs, 500), handled_by = me, handled_at = now() where id = rid;
  perform public.mod_log('report_' || d, r.kind, r.ref, left('#' || rid || case when rs is null then '' else ': ' || rs end, 500));
  if t is not null and d = 'remove' then perform public.notify(t, 'moderation', 'Твоя публикация удалена модератором', left(rs, 300), 'report:' || rid); end if;
  if t is not null and d = 'warn' then perform public.notify(t, 'moderation', 'Предупреждение модератора', left(rs, 300), 'report:' || rid); end if;
  if t is not null and d = 'suspend' then perform public.notify(t, 'moderation', 'Публикации ограничены на 7 дней', left(rs, 300), 'report:' || rid); end if;
  if t is not null and d = 'ban' then perform public.notify(t, 'moderation', 'Публикации ограничены без срока', left(rs, 300), 'report:' || rid); end if;
  perform public.notify(r.uid, 'moderation', 'Жалоба рассмотрена', 'Спасибо, что помогаешь сделать «Собрание» безопаснее.', 'report:' || rid);
end $$;
create or replace function public.mod_unsuspend(u uuid, rs text) returns void
language plpgsql security definer set search_path = '' as $$
begin
  if auth.uid() is null or not public.is_mod('reports') then raise exception 'not allowed' using errcode = '42501'; end if;
  update public.user_sanctions set until = now() where uid = u and until > now();
  delete from sob_private.ban_hashes where h = sob_private.email_hash((select x.email from auth.users x where x.id = u));
  perform public.mod_log('unsuspend', 'user', u::text, left(coalesce(rs, ''), 500));
  perform public.notify(u, 'moderation', 'Ограничение снято', 'Ты снова можешь публиковать.', null);
end $$;

-- ===== 3. ОЧЕРЕДЬ УДАЛЕНИЯ ФАЙЛОВ =====
create table if not exists sob_private.storage_purge(
  id bigint generated always as identity primary key,
  bucket text not null, path text not null,
  tries int not null default 0, next_at timestamptz not null default now(),
  last_error text, dead boolean not null default false,
  created_at timestamptz not null default now(), done_at timestamptz,
  unique (bucket, path));
create index if not exists storage_purge_due on sob_private.storage_purge(next_at) where done_at is null and not dead;
revoke all on sob_private.storage_purge from public, anon, authenticated;

-- Ограничение хранения (GDPR, ст. 5(1)(e)): просроченные хеши почты и давно выполненные записи очереди удаляются сами,
-- а не только при регистрации/ручном разборе. Запуск: ежедневно (pg_cron, если установлен) и при каждом вызове purge_claim.
create or replace function sob_private.retention_cleanup() returns void
language plpgsql security definer set search_path = '' as $$
begin
  delete from sob_private.ban_hashes where until <= now();
  delete from sob_private.storage_purge where done_at is not null and done_at < now() - interval '30 days';
end $$;
revoke all on function sob_private.retention_cleanup() from public, anon, authenticated;
do $$ begin
  if exists (select 1 from pg_extension where extname = 'pg_cron') then
    perform cron.schedule('sob-retention-cleanup', '41 3 * * *', 'select sob_private.retention_cleanup()');
  end if;
end $$;

create or replace function public.purge_claim(n int default 50) returns table(id bigint, bucket text, path text, tries int)
language plpgsql security definer set search_path = '' as $$
begin
  perform sob_private.retention_cleanup();
  return query
  with c as (select q.id from sob_private.storage_purge q
             where q.done_at is null and not q.dead and q.next_at <= now()
             order by q.next_at limit greatest(1, least(coalesce(n, 50), 200)) for update skip locked)
  update sob_private.storage_purge s set next_at = now() + interval '10 minutes'   -- аренда: второй рабочий процесс эти записи не возьмёт
  from c where s.id = c.id returning s.id, s.bucket, s.path, s.tries;
end $$;
create or replace function public.purge_done(ids bigint[]) returns int language plpgsql security definer set search_path = '' as $$
declare n int;
begin
  update sob_private.storage_purge set done_at = now(), last_error = null where id = any(ids) and done_at is null;
  get diagnostics n = row_count; return n;
end $$;
create or replace function public.purge_fail(pid bigint, err text) returns void language plpgsql security definer set search_path = '' as $$
begin
  update sob_private.storage_purge set tries = tries + 1, last_error = left(coalesce(err, ''), 300),
         dead = (tries + 1 >= 12),
         next_at = now() + least(interval '1 day', interval '1 minute' * power(2, least(tries, 10)))
   where id = pid and done_at is null;
end $$;
create or replace function public.purge_stats() returns jsonb language sql security definer set search_path = '' as $$
  select jsonb_build_object('pending', count(*) filter (where done_at is null and not dead),
                            'dead', count(*) filter (where dead), 'done', count(*) filter (where done_at is not null)) from sob_private.storage_purge $$;
revoke all on function public.purge_claim(int), public.purge_done(bigint[]), public.purge_fail(bigint, text), public.purge_stats() from public, anon, authenticated;
grant execute on function public.purge_claim(int), public.purge_done(bigint[]), public.purge_fail(bigint, text), public.purge_stats() to service_role;

create or replace function public.delete_me() returns jsonb
language plpgsql security definer set search_path = ''
as $$
declare
  me uuid := auth.uid();
  files int := 0;
begin
  if me is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  if not exists (select 1 from auth.users where id = me) then
    return jsonb_build_object('deleted', false, 'reason', 'no_account');   -- повтор после удаления: безопасно
  end if;

  -- действующее ограничение не снимается удалением аккаунта: запоминаем хеш почты (только хеш, срок ограничен)
  perform sob_private.ban_remember(me, (select max(s.until) from public.user_sanctions s where s.uid = me and s.until > now()));
  -- файлы в очередь удаления (повторы при сбоях делает рабочий процесс purge-storage, см. docs/STORAGE_PURGE.md)
  insert into sob_private.storage_purge(bucket, path)
    select o.bucket_id, o.name from storage.objects o
    where o.owner = me or (o.bucket_id = 'evidence' and (storage.foldername(o.name))[1] = me::text)
    on conflict do nothing;
  get diagnostics files = row_count;

  -- ссылки без внешнего ключа
  update public.moderation_log set actor = null where actor = me;
  update public.app_moderators set added_by = null where added_by = me;
  update public.church_staff set added_by = null where added_by = me;
  update public.church_verifications set reviewed_by = null where reviewed_by = me;
  update public.meet_invites set invited_by = null where invited_by = me;
  delete from public.auth_otp where user_id = me;

  delete from auth.users where id = me;   -- каскад: профиль и всё личное
  return jsonb_build_object('deleted', true, 'files_queued', files);
end $$;
revoke all on function public.delete_me() from public, anon;
grant execute on function public.delete_me() to authenticated;

-- Ограниченный (приостановленный или забаненный) пользователь не публикует ничего, что видят другие:
-- с 029 триггер стоял на молитвах, публикациях, сообщениях и собраниях; добавляем викторины, поддержку молитв и заявки на собрания.
-- Жалобы и результаты викторин остаются разрешены (жалоба — часть безопасности, результат виден только владельцу).
drop trigger if exists no_suspended on public.quizzes;        create trigger no_suspended before insert on public.quizzes        for each row execute function public.no_suspended();
drop trigger if exists no_suspended on public.prayer_support; create trigger no_suspended before insert on public.prayer_support for each row execute function public.no_suspended();
drop trigger if exists no_suspended on public.meet_reqs;      create trigger no_suspended before insert on public.meet_reqs      for each row execute function public.no_suspended();
