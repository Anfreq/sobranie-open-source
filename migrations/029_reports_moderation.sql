-- Проверка порядка: без предыдущей миграции 028 эта не применяется (ничего не меняется).
do $guard$ begin
  if to_regprocedure('public.delete_me()') is null then raise exception 'ТРЕБУЕТСЯ МИГРАЦИЯ 028: сначала примените её (порядок 026 → 027 → 028 → 029 → 030 → 031)'; end if;
end $guard$;

-- 029: жалобы на любой пользовательский контент, решения модератора, журнал, временное ограничение.
-- Требование Google Play (UGC): жалоба и блокировка + реальная модерация. Применять только к sobranie-test, после 026–028.
-- Что меняется: reports получает статус и решение (автор и снимок текста определяет СЕРВЕР, подделать нельзя);
-- мод. решения — только через mod_decide_report (журнал moderation_log дописывается, править и стирать нельзя);
-- user_sanctions — ограничение публикаций (молитвы, записи, сообщения, собрания), жалобы подавать можно.
-- Откат: 029_rollback.sql.

alter table public.reports
  add column if not exists status text not null default 'open',
  add column if not exists decision text,
  add column if not exists decision_reason text,
  add column if not exists handled_by uuid references auth.users on delete set null,
  add column if not exists handled_at timestamptz,
  add column if not exists target_uid uuid references auth.users on delete set null,
  add column if not exists excerpt text;
do $$ begin
  alter table public.reports add constraint reports_status_check check (status in ('open', 'done'));
exception when duplicate_object then null; end $$;
do $$ begin
  alter table public.reports add constraint reports_decision_check check (decision is null or decision in ('dismiss', 'remove', 'warn', 'suspend'));
exception when duplicate_object then null; end $$;
create unique index if not exists reports_open_once on public.reports(uid, kind, ref) where status = 'open';
create index if not exists reports_status_created on public.reports(status, created_at desc);

-- автор и текст по виду и ссылке (только внутри функций; снаружи недоступна)
create or replace function public.report_target(k text, r text, out t_uid uuid, out t_text text, out is_found boolean)
language plpgsql stable security definer set search_path = '' as $$
begin
  is_found := false;
  if k = 'prayer' then select p.uid, left(p.t, 300) into t_uid, t_text from public.prayers p where p.id::text = r; is_found := t_text is not null;
  elsif k = 'post' then select p.uid, left(p.t, 300) into t_uid, t_text from public.posts p where p.id::text = r; is_found := t_text is not null;
  elsif k = 'message' then select m.uid, left(m.t, 300) into t_uid, t_text from public.messages m where m.id::text = r; is_found := t_text is not null;
  elsif k = 'meet' then select m.uid, left(m.t, 300) into t_uid, t_text from public.meets m where m.id::text = r; is_found := t_text is not null;
  elsif k = 'quiz' then select q.uid, left(q.title, 300) into t_uid, t_text from public.quizzes q where q.id = r; is_found := t_text is not null;
  elsif k = 'cell' then select c.leader, left(c.name, 300) into t_uid, t_text from public.cells c where c.id::text = r; is_found := t_text is not null;
  elsif k in ('user', 'minister') then
    if r ~ '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$' then
      select u.id, left(coalesce(p.name, ''), 300) into t_uid, t_text from auth.users u left join public.profiles p on p.uid = u.id where u.id = r::uuid;
      is_found := t_uid is not null;
    end if;
  elsif k = 'church' then is_found := exists (select 1 from public.churches c where c.id::text = r);
  end if;
end $$;
revoke all on function public.report_target(text, text) from public, anon, authenticated;

create or replace function public.reports_fill() returns trigger language plpgsql security definer set search_path = '' as $$
declare t record;
begin
  if new.kind is null or new.kind not in ('prayer', 'post', 'message', 'meet', 'quiz', 'cell', 'user', 'minister', 'church') then
    raise exception 'bad kind' using errcode = '22023';
  end if;
  select * into t from public.report_target(new.kind, coalesce(new.ref, ''));
  if not coalesce(t.is_found, false) then raise exception 'not found' using errcode = 'P0002'; end if;
  new.status := 'open'; new.decision := null; new.decision_reason := null; new.handled_by := null; new.handled_at := null;
  new.target_uid := t.t_uid; new.excerpt := t.t_text;
  new.what := left(coalesce(new.what, ''), 800);
  return new;
end $$;
drop trigger if exists reports_fill on public.reports;
create trigger reports_fill before insert on public.reports for each row execute function public.reports_fill();

-- дописываемые права: решения только через функцию; удалять жалобы может только администратор
drop policy if exists rep_del on public.reports;
create policy rep_del on public.reports for delete using (public.is_creator());

-- ограничения
create table if not exists public.user_sanctions(
  id bigint generated always as identity primary key,
  uid uuid not null references auth.users on delete cascade,
  kind text not null check (kind in ('suspend')),
  until timestamptz not null,
  reason text,
  report_id bigint references public.reports on delete set null,
  by uuid references auth.users on delete set null,
  created_at timestamptz not null default now());
create index if not exists user_sanctions_uid on public.user_sanctions(uid, until desc);
alter table public.user_sanctions enable row level security;
revoke all on public.user_sanctions from public, anon, authenticated;
grant select on public.user_sanctions to authenticated;
drop policy if exists us_read on public.user_sanctions;
create policy us_read on public.user_sanctions for select using (uid = auth.uid() or public.is_mod('reports'));

create or replace function public.no_suspended() returns trigger language plpgsql security definer set search_path = '' as $$
begin
  if exists (select 1 from public.user_sanctions s where s.uid = coalesce(new.uid, auth.uid()) and s.until > now()) then
    raise exception 'suspended' using errcode = '42501';
  end if;
  return new;
end $$;
drop trigger if exists no_suspended on public.prayers;  create trigger no_suspended before insert on public.prayers  for each row execute function public.no_suspended();
drop trigger if exists no_suspended on public.posts;    create trigger no_suspended before insert on public.posts    for each row execute function public.no_suspended();
drop trigger if exists no_suspended on public.messages; create trigger no_suspended before insert on public.messages for each row execute function public.no_suspended();
drop trigger if exists no_suspended on public.meets;    create trigger no_suspended before insert on public.meets    for each row execute function public.no_suspended();

-- решение модератора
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

revoke all on function public.mod_decide_report(bigint, text, text) from public, anon;
revoke all on function public.mod_unsuspend(uuid, text) from public, anon;
grant execute on function public.mod_decide_report(bigint, text, text), public.mod_unsuspend(uuid, text) to authenticated;
