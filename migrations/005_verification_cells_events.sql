-- «Собрание» — миграция 005 (этап 3): подтверждение служителей и церквей, модераторы, журнал,
-- уведомления, документы, категории/места/доступ мероприятий, лимит мест, ячейки.
-- Повторный запуск безопасен. Данные не удаляет.

-- ===================== МОДЕРАТОРЫ, ЖУРНАЛ, УВЕДОМЛЕНИЯ =====================
create table if not exists public.app_moderators(
  uid uuid primary key references auth.users on delete cascade,
  perms text[] not null default '{}' check (perms <@ array['roles','churches','reports']::text[]),
  added_by uuid default auth.uid(), created_at timestamptz default now());
alter table public.app_moderators enable row level security;
create or replace function public.is_mod(p text) returns boolean language sql stable security definer set search_path = public as
$$ select public.is_creator() or exists(select 1 from app_moderators where uid = auth.uid() and p = any(perms)) $$;
drop policy if exists am_read on public.app_moderators; create policy am_read on public.app_moderators for select using (uid = auth.uid() or public.is_creator());
drop policy if exists am_ins on public.app_moderators;  create policy am_ins on public.app_moderators for insert with check (public.is_creator());
drop policy if exists am_upd on public.app_moderators;  create policy am_upd on public.app_moderators for update using (public.is_creator());
drop policy if exists am_del on public.app_moderators;  create policy am_del on public.app_moderators for delete using (public.is_creator());

create table if not exists public.moderation_log(
  id bigint generated always as identity primary key,
  actor uuid, action text not null, target_type text not null, target_id text, reason text,
  created_at timestamptz default now());
alter table public.moderation_log enable row level security;
drop policy if exists ml_read on public.moderation_log; create policy ml_read on public.moderation_log for select
  using (public.is_creator() or public.is_mod('roles') or public.is_mod('churches') or public.is_mod('reports'));
-- вставка только из серверных функций (политики на insert нет)

create table if not exists public.notifications(
  id bigint generated always as identity primary key,
  uid uuid not null references auth.users on delete cascade,
  kind text not null, title text not null, body text, ref text,
  read boolean not null default false, created_at timestamptz default now());
create index if not exists notif_uid on public.notifications(uid, created_at desc);
alter table public.notifications enable row level security;
drop policy if exists nt_read on public.notifications; create policy nt_read on public.notifications for select using (uid = auth.uid());
drop policy if exists nt_upd on public.notifications;  create policy nt_upd on public.notifications for update using (uid = auth.uid());
drop policy if exists nt_del on public.notifications;  create policy nt_del on public.notifications for delete using (uid = auth.uid());
revoke update on public.notifications from authenticated; grant update (read) on public.notifications to authenticated;

create or replace function public.notify(u uuid, k text, t text, b text, r text) returns void language sql security definer set search_path = public as
$$ insert into notifications(uid, kind, title, body, ref) values (u, k, t, b, r) $$;
revoke execute on function public.notify(uuid, text, text, text, text) from public, anon, authenticated;
create or replace function public.mod_log(a text, tt text, tid text, rs text) returns void language sql security definer set search_path = public as
$$ insert into moderation_log(actor, action, target_type, target_id, reason) values (auth.uid(), a, tt, tid, rs) $$;
revoke execute on function public.mod_log(text, text, text, text) from public, anon, authenticated;

-- ===================== РОЛИ: только через подтверждение =====================
create or replace function public.valid_roles(r text[]) returns boolean language sql immutable as
$$ select coalesce(r <@ array['member','volunteer','pastor','deacon','presbyter','bishop','priest','apostle','evangelist','preacher','missionary','youth_leader','cell_leader','worship_leader','mentor','church_rep','minister']::text[], true) $$;
-- в профиле сам человек может отметить только «Участник» и «Волонтёр»; официальные роли — из одобренных заявок
create or replace function public.guard_roles() returns trigger language plpgsql as $$
begin
  new.roles := coalesce(array(select r from unnest(coalesce(new.roles,'{}')) r where r in ('member','volunteer')), '{}');
  return new;
end $$;
drop trigger if exists profiles_roles_guard on public.profiles;
create trigger profiles_roles_guard before insert or update of roles on public.profiles for each row execute function public.guard_roles();
update public.profiles set roles = roles where roles && array['pastor','deacon','presbyter','bishop','priest','preacher','cell_leader','youth_leader','missionary','minister','church_rep']::text[];

alter table public.role_verifications add column if not exists evidence text check (char_length(evidence) <= 2000);
alter table public.role_verifications add column if not exists files text[] not null default '{}';
alter table public.role_verifications add column if not exists reason text;
alter table public.role_verifications add column if not exists info_request text;
alter table public.role_verifications add column if not exists rec_church bigint references public.churches on delete set null;
alter table public.role_verifications add column if not exists rec_by uuid;
alter table public.role_verifications add column if not exists updated_at timestamptz default now();
alter table public.role_verifications drop constraint if exists role_verifications_role_check;
alter table public.role_verifications add constraint role_verifications_role_check check (role in
  ('pastor','deacon','presbyter','bishop','priest','apostle','evangelist','preacher','missionary','youth_leader','cell_leader','worship_leader','mentor','church_rep','minister'));
alter table public.role_verifications drop constraint if exists role_verifications_status_check;
alter table public.role_verifications add constraint role_verifications_status_check check (status in ('pending','needs_info','approved','rejected','revoked'));

-- публично видно только: кто, какая роль, статус. Доказательства — только автору и проверяющим (через функции)
revoke select on public.role_verifications from anon, authenticated;
grant select (id, uid, role, church_id, status, created_at, reviewed_at) on public.role_verifications to anon, authenticated;
drop policy if exists rv_read on public.role_verifications; create policy rv_read on public.role_verifications for select using (status = 'approved' or uid = auth.uid() or public.is_mod('roles'));
drop policy if exists rv_ins on public.role_verifications;  create policy rv_ins on public.role_verifications for insert with check (
  uid = auth.uid() and public.is_real() and status = 'pending' and reviewed_by is null and rec_by is null and rec_church is null and reason is null and info_request is null);
drop policy if exists rv_upd on public.role_verifications;  -- менять можно только через функции
revoke update on public.role_verifications from authenticated;

create or replace function public.my_role_requests() returns table(id bigint, role text, church_id bigint, status text, evidence text, files text[], reason text, info_request text, rec_church bigint, created_at timestamptz, updated_at timestamptz)
language sql stable security definer set search_path = public as
$$ select id, role, church_id, status, evidence, files, reason, info_request, rec_church, created_at, updated_at from role_verifications where uid = auth.uid() order by created_at desc $$;

create or replace function public.role_add_info(rid bigint, ev text, fl text[]) returns void language plpgsql security definer set search_path = public as $$
begin
  update role_verifications set evidence = left(coalesce(ev, evidence), 2000), files = coalesce(fl, files), status = 'pending', updated_at = now()
   where id = rid and uid = auth.uid() and status in ('needs_info','rejected');
  if not found then raise exception 'Заявку нельзя изменить'; end if;
end $$;

create or replace function public.recommend_role(rid bigint, cid bigint) returns void language plpgsql security definer set search_path = public as $$
begin
  if not (public.is_church_admin(cid) and exists(select 1 from churches where id = cid and verified)) then raise exception 'Рекомендовать может только представитель подтверждённой церкви'; end if;
  update role_verifications set rec_church = cid, rec_by = auth.uid(), updated_at = now() where id = rid and status in ('pending','needs_info');
  perform public.mod_log('recommend_role', 'role', rid::text, 'church ' || cid);
end $$;

create or replace function public.mod_list_roles(st text) returns table(id bigint, uid uuid, name text, nick text, role text, church_name text, status text, evidence text, files text[], note text, reason text, info_request text, rec_church_name text, created_at timestamptz)
language plpgsql stable security definer set search_path = public as $$
begin
  if not public.is_mod('roles') then raise exception 'not allowed'; end if;
  return query select v.id, v.uid, p.name, p.nick, v.role, c.name, v.status, v.evidence, v.files, v.note, v.reason, v.info_request, rc.name, v.created_at
    from role_verifications v left join profiles p on p.uid = v.uid left join churches c on c.id = v.church_id left join churches rc on rc.id = v.rec_church
    where (st is null or v.status = st) order by v.created_at asc limit 200;
end $$;

create or replace function public.mod_review_role(rid bigint, st text, rs text) returns void language plpgsql security definer set search_path = public as $$
declare u uuid; r text;
begin
  if not public.is_mod('roles') then raise exception 'not allowed'; end if;
  if st not in ('approved','rejected','needs_info','revoked') then raise exception 'bad status'; end if;
  if st in ('rejected','needs_info','revoked') and coalesce(trim(rs),'') = '' then raise exception 'Укажи причину'; end if;
  update role_verifications set status = st, reviewed_by = auth.uid(), reviewed_at = now(), updated_at = now(),
     reason = case when st in ('rejected','revoked','approved') then rs else reason end,
     info_request = case when st = 'needs_info' then rs else info_request end
   where id = rid returning uid, role into u, r;
  if u is null then raise exception 'not found'; end if;
  if st in ('revoked','rejected') and not exists(select 1 from role_verifications where uid = u and status = 'approved') then
    update profiles set kind = 'person' where uid = u and kind = 'pastor';
  end if;
  perform public.mod_log('role_' || st, 'role', rid::text, rs);
  perform public.notify(u, 'verification', case st when 'approved' then 'Служение подтверждено ✔︎' when 'rejected' then 'Заявка отклонена' when 'needs_info' then 'Нужны дополнительные сведения' else 'Подтверждение отозвано' end, rs, 'role:' || rid);
end $$;
-- тип аккаунта «Пастор/служитель» — только при подтверждённой роли, «Церковь» — только у представителя церкви
create or replace function public.guard_kind() returns trigger language plpgsql security definer set search_path = public as $$
begin
  if new.kind = 'pastor' and not exists(select 1 from role_verifications where uid = new.uid and status = 'approved') then
    new.kind := 'person';
  end if;
  if new.kind = 'church' and not exists(select 1 from church_staff where uid = new.uid and is_admin) then new.kind := 'person'; end if;
  return new;
end $$;
drop trigger if exists profiles_kind_guard on public.profiles;
create trigger profiles_kind_guard before insert or update of kind on public.profiles for each row execute function public.guard_kind();
update public.profiles set kind = kind where kind in ('pastor','church');

-- представитель подтверждённой церкви видит заявки служителей своей церкви (без документов) и может рекомендовать
create or replace function public.church_pending_roles(cid bigint) returns table(id bigint, uid uuid, name text, nick text, role text, status text, rec boolean, created_at timestamptz)
language plpgsql stable security definer set search_path = public as $$
begin
  if not public.is_church_admin(cid) then return; end if;
  return query select v.id, v.uid, p.name, p.nick, v.role, v.status, v.rec_church = cid, v.created_at from role_verifications v left join profiles p on p.uid = v.uid
    where v.church_id = cid and v.status in ('pending','needs_info') order by v.created_at;
end $$;
grant execute on function public.church_pending_roles(bigint) to authenticated;

-- старая функция больше не нужна
drop function if exists public.review_role(bigint, boolean);

-- ===================== ЦЕРКВИ: заявки на подтверждение =====================
create table if not exists public.church_verifications(
  id bigint generated always as identity primary key,
  church_id bigint not null references public.churches on delete cascade,
  applicant uuid not null default auth.uid() references auth.users on delete cascade,
  method text not null check (method in ('docs','site','email','contact')),
  evidence text check (char_length(evidence) <= 3000), files text[] not null default '{}', contacts jsonb not null default '{}',
  status text not null default 'pending' check (status in ('pending','needs_info','approved','rejected','revoked')),
  reason text, info_request text, reviewed_by uuid, reviewed_at timestamptz,
  created_at timestamptz default now(), updated_at timestamptz default now());
create unique index if not exists cv_open on public.church_verifications(church_id) where status in ('pending','needs_info');
alter table public.church_verifications enable row level security;
revoke all on public.church_verifications from anon, authenticated;
grant select (id, church_id, status, created_at, reviewed_at) on public.church_verifications to anon, authenticated;
drop policy if exists cvr_read on public.church_verifications; create policy cvr_read on public.church_verifications for select using (public.is_church_admin(church_id) or public.is_mod('churches'));

create or replace function public.apply_church_verification(cid bigint, m text, ev text, fl text[], ct jsonb) returns bigint language plpgsql security definer set search_path = public as $$
declare i bigint;
begin
  if not (public.is_real() and public.is_church_admin(cid)) then raise exception 'Подать заявку может только представитель церкви'; end if;
  if coalesce(trim(ev),'') = '' and coalesce(array_length(fl,1),0) = 0 then raise exception 'Добавь доказательства: ссылку, описание или документ'; end if;
  insert into church_verifications(church_id, method, evidence, files, contacts) values (cid, m, left(ev,3000), coalesce(fl,'{}'), coalesce(ct,'{}')) returning id into i;
  return i;
end $$;
create or replace function public.my_church_requests(cid bigint) returns table(id bigint, method text, status text, reason text, info_request text, created_at timestamptz)
language plpgsql stable security definer set search_path = public as $$
begin if not public.is_church_admin(cid) then return; end if;
  return query select v.id, v.method, v.status, v.reason, v.info_request, v.created_at from church_verifications v where v.church_id = cid order by v.created_at desc; end $$;
create or replace function public.church_add_info(rid bigint, ev text, fl text[]) returns void language plpgsql security definer set search_path = public as $$
begin
  update church_verifications v set evidence = left(coalesce(ev, v.evidence),3000), files = coalesce(fl, v.files), status = 'pending', updated_at = now()
   where v.id = rid and v.status = 'needs_info' and public.is_church_admin(v.church_id);
  if not found then raise exception 'Заявку нельзя изменить'; end if;
end $$;
create or replace function public.mod_list_churches(st text) returns table(id bigint, church_id bigint, church_name text, addr text, denomination text, socials jsonb, contacts jsonb, applicant_name text, applicant_nick text, method text, evidence text, files text[], status text, reason text, created_at timestamptz)
language plpgsql stable security definer set search_path = public as $$
begin
  if not public.is_mod('churches') then raise exception 'not allowed'; end if;
  return query select v.id, c.id, c.name, c.addr, c.denomination, c.socials, v.contacts, p.name, p.nick, v.method, v.evidence, v.files, v.status, v.reason, v.created_at
    from church_verifications v join churches c on c.id = v.church_id left join profiles p on p.uid = v.applicant
    where (st is null or v.status = st) order by v.created_at asc limit 200;
end $$;
create or replace function public.mod_review_church(rid bigint, st text, rs text) returns void language plpgsql security definer set search_path = public as $$
declare cid bigint; ap uuid; nm text;
begin
  if not public.is_mod('churches') then raise exception 'not allowed'; end if;
  if st not in ('approved','rejected','needs_info','revoked') then raise exception 'bad status'; end if;
  if st in ('rejected','needs_info','revoked') and coalesce(trim(rs),'') = '' then raise exception 'Укажи причину'; end if;
  update church_verifications set status = st, reviewed_by = auth.uid(), reviewed_at = now(), updated_at = now(),
     reason = case when st <> 'needs_info' then rs else reason end, info_request = case when st = 'needs_info' then rs else info_request end
   where id = rid returning church_id, applicant into cid, ap;
  if cid is null then raise exception 'not found'; end if;
  update churches set verified = (st = 'approved') where id = cid and (st in ('approved','revoked'));
  select name into nm from churches where id = cid;
  perform public.mod_log('church_' || st, 'church', cid::text, rs);
  perform public.notify(ap, 'verification', case st when 'approved' then 'Церковь подтверждена ✔︎' when 'rejected' then 'Заявка церкви отклонена' when 'needs_info' then 'Нужны сведения о церкви' else 'Подтверждение церкви отозвано' end, coalesce(nm,'') || coalesce(' — ' || rs, ''), 'church:' || cid);
end $$;
-- галочку у церкви может ставить только админ/модератор (функцией выше)
create or replace function public.guard_church() returns trigger language plpgsql as $$
begin
  if not (public.is_creator() or public.is_mod('churches')) then
    new.verified := case when tg_op = 'UPDATE' then old.verified else false end;
    if tg_op = 'UPDATE' then new.created_by := old.created_by; end if;
  end if;
  return new;
end $$;
-- защита от дублей: та же церковь (похожее название) в радиусе ~500 м
create or replace function public.norm_name(t text) returns text language sql immutable as
$$ select regexp_replace(lower(coalesce(t,'')), '(церковь|община|church|gemeinde|[^a-zа-яё0-9])', '', 'g') $$;
create or replace function public.similar_churches(n text, la double precision, lo double precision) returns table(id bigint, name text, verified boolean)
language sql stable security definer set search_path = public as
$$ select c.id, c.name, c.verified from churches c where public.norm_name(c.name) = public.norm_name(n)
     and (la is null or c.lat is null or (abs(c.lat - la) < 0.0045 and abs(c.lng - lo) < 0.0075)) limit 5 $$;
create or replace function public.no_dup_church() returns trigger language plpgsql security definer set search_path = public as $$
begin
  if exists(select 1 from churches c where c.id <> coalesce(new.id,-1) and public.norm_name(c.name) = public.norm_name(new.name)
      and (new.lat is null or c.lat is null or (abs(c.lat - new.lat) < 0.0045 and abs(c.lng - new.lng) < 0.0075))) then
    raise exception 'Такая церковь уже есть рядом. Попроси её представителя добавить тебя в служители';
  end if;
  return new;
end $$;
drop trigger if exists churches_nodup on public.churches;
create trigger churches_nodup before insert on public.churches for each row execute function public.no_dup_church();

-- жалобы видят модераторы
drop policy if exists rep_read on public.reports; create policy rep_read on public.reports for select using (public.is_mod('reports'));
drop policy if exists rep_del on public.reports;  create policy rep_del on public.reports for delete using (public.is_mod('reports'));

-- ===================== ДОКУМЕНТЫ (приватное хранилище) =====================
do $$ begin
  insert into storage.buckets(id, name, public, file_size_limit) values ('evidence', 'evidence', false, 5242880) on conflict (id) do nothing;
  drop policy if exists ev_ins on storage.objects;
  create policy ev_ins on storage.objects for insert to authenticated with check (bucket_id = 'evidence' and (storage.foldername(name))[1] = auth.uid()::text);
  drop policy if exists ev_read on storage.objects;
  create policy ev_read on storage.objects for select to authenticated using (bucket_id = 'evidence' and ((storage.foldername(name))[1] = auth.uid()::text or public.is_mod('roles') or public.is_mod('churches')));
  drop policy if exists ev_del on storage.objects;
  create policy ev_del on storage.objects for delete to authenticated using (bucket_id = 'evidence' and (storage.foldername(name))[1] = auth.uid()::text);
exception when undefined_table or undefined_function or invalid_schema_name then raise notice 'storage недоступно: %', sqlerrm; end $$;

-- ===================== МЕРОПРИЯТИЯ: категории, места, доступ, лимит =====================
alter table public.meets add column if not exists category text not null default 'service';
alter table public.meets add column if not exists place_kind text not null default 'other';
alter table public.meets add column if not exists place_note text check (char_length(place_note) <= 300);
alter table public.meets add column if not exists place_photo text;
alter table public.meets add column if not exists capacity int check (capacity is null or capacity between 1 and 10000);
alter table public.meets add column if not exists cell_id bigint;
alter table public.meets drop constraint if exists meets_category_check;
alter table public.meets add constraint meets_category_check check (category in ('service','cell','prayer','bible','youth','worship','evangel','fellowship','charity','nature','conference','family','kids','other'));
alter table public.meets drop constraint if exists meets_place_kind_check;
alter table public.meets add constraint meets_place_kind_check check (place_kind in ('church','home','park','street','cafe','beach','forest','nature','rented','other'));
alter table public.meets drop constraint if exists meets_vis_check;
alter table public.meets add constraint meets_vis_check check (vis in ('all','approved','invite'));
grant update (category, place_kind, place_note, place_photo, capacity, cell_id) on public.meets to authenticated;
-- старые собрания: категория и место по прежнему типу (только где ещё стоит значение по умолчанию)
update public.meets set category = case type when 'home' then 'cell' when 'book' then 'bible' when 'pray' then 'prayer' when 'music' then 'worship' when 'mic' then 'conference' else 'service' end
  where category = 'service' and type <> 'cross';
update public.meets set place_kind = 'home' where place_kind = 'other' and type = 'home';

create table if not exists public.meet_invites(
  meet_id bigint not null references public.meets on delete cascade,
  uid uuid not null references auth.users on delete cascade,
  invited_by uuid default auth.uid(), created_at timestamptz default now(), primary key(meet_id, uid));
alter table public.meet_invites enable row level security;
create or replace function public.is_invited(m bigint) returns boolean language sql stable security definer set search_path = public as
$$ select exists(select 1 from meet_invites where meet_id = m and uid = auth.uid()) $$;
drop policy if exists mi_read on public.meet_invites; create policy mi_read on public.meet_invites for select using (uid = auth.uid() or public.is_host(meet_id));
drop policy if exists mi_ins on public.meet_invites;  create policy mi_ins on public.meet_invites for insert with check (public.is_host(meet_id));
drop policy if exists mi_del on public.meet_invites;  create policy mi_del on public.meet_invites for delete using (uid = auth.uid() or public.is_host(meet_id));
-- закрытые (по приглашению) мероприятия не видны посторонним вообще
drop policy if exists m_read on public.meets; create policy m_read on public.meets for select using (vis <> 'invite' or uid = auth.uid() or public.is_invited(id) or public.is_creator());

create or replace function public.on_req_before() returns trigger language plpgsql security definer set search_path = public as $$
declare v text; cap int; n int;
begin
  select vis, capacity into v, cap from meets where id = new.meet_id;
  if tg_op = 'INSERT' then
    if v = 'invite' and not exists(select 1 from meet_invites where meet_id = new.meet_id and uid = new.uid) then raise exception 'Это собрание только по приглашению'; end if;
    new.status := case when v in ('all','invite') then 'ok' else 'wait' end;  -- статус решает сервер, не клиент
  end if;
  if new.status = 'ok' and (tg_op = 'INSERT' or old.status <> 'ok') and cap is not null then
    select count(*) into n from meet_reqs where meet_id = new.meet_id and status = 'ok';
    if n >= cap then raise exception 'Мест больше нет'; end if;
  end if;
  return new;
end $$;
-- проверка статуса перенесена в триггер (политика проверяется после него)
drop policy if exists r_ins on public.meet_reqs;  create policy r_ins on public.meet_reqs for insert with check (uid = auth.uid() and public.is_real());
drop trigger if exists req_before on public.meet_reqs;
create trigger req_before before insert or update on public.meet_reqs for each row execute function public.on_req_before();

-- уведомления по заявкам на собрания
create or replace function public.on_req_notify() returns trigger language plpgsql security definer set search_path = public as $$
declare h uuid; t text;
begin
  select uid, meets.t into h, t from meets where id = new.meet_id;
  if tg_op = 'INSERT' and new.status = 'wait' then perform public.notify(h, 'meet_req', 'Новая заявка на собрание', coalesce(new.name,'') || ' — ' || t, 'meet:' || new.meet_id); end if;
  if tg_op = 'UPDATE' and new.status <> old.status and new.status in ('ok','no') then
    perform public.notify(new.uid, 'meet_req', case when new.status = 'ok' then 'Заявка одобрена ✓' else 'Заявка отклонена' end, t, 'meet:' || new.meet_id); end if;
  return null;
end $$;
drop trigger if exists req_notify on public.meet_reqs;
create trigger req_notify after insert or update on public.meet_reqs for each row execute function public.on_req_notify();

-- ===================== ЯЧЕЙКИ =====================
create table if not exists public.cells(
  id bigint generated always as identity primary key,
  name text not null check (char_length(name) between 2 and 80),
  cover text, about text check (char_length(about) <= 2000), rules text check (char_length(rules) <= 2000),
  leader uuid not null default auth.uid() references auth.users on delete cascade,
  church_id bigint references public.churches on delete set null,
  schedule jsonb not null default '[]', lang text default 'Русский',
  ckind text not null default 'permanent' check (ckind in ('permanent','temporary')),
  access text not null default 'closed' check (access in ('open','closed')),
  area text, lat double precision, lng double precision,
  members int not null default 0, created_at timestamptz default now());
create table if not exists public.cell_members(
  cell_id bigint not null references public.cells on delete cascade,
  uid uuid not null references auth.users on delete cascade,
  role text not null default 'member' check (role in ('leader','helper','member')),
  status text not null default 'wait' check (status in ('ok','wait','invited')),
  created_at timestamptz default now(), primary key(cell_id, uid));
alter table public.meets drop constraint if exists meets_cell_fk;
alter table public.meets add constraint meets_cell_fk foreign key (cell_id) references public.cells on delete set null;
alter table public.chats add column if not exists cell_id bigint unique references public.cells on delete cascade;
alter table public.chats drop constraint if exists chats_kind_check;
alter table public.chats add constraint chats_kind_check check (kind in ('meet','dm','cell'));

create or replace function public.is_cell_staff(c bigint) returns boolean language sql stable security definer set search_path = public as
$$ select exists(select 1 from cells where id = c and leader = auth.uid()) or exists(select 1 from cell_members where cell_id = c and uid = auth.uid() and role in ('leader','helper') and status = 'ok') $$;
create or replace function public.is_cell_member(c bigint) returns boolean language sql stable security definer set search_path = public as
$$ select exists(select 1 from cell_members where cell_id = c and uid = auth.uid() and status = 'ok') $$;

alter table public.cells enable row level security;
alter table public.cell_members enable row level security;
drop policy if exists ce_read on public.cells; create policy ce_read on public.cells for select using (true);
drop policy if exists ce_ins on public.cells;  create policy ce_ins on public.cells for insert with check (leader = auth.uid() and public.is_real() and (church_id is null or public.has_church_perm(church_id, 'manage_cells') or public.is_church_admin(church_id)));
drop policy if exists ce_upd on public.cells;  create policy ce_upd on public.cells for update using (public.is_cell_staff(id));
drop policy if exists ce_del on public.cells;  create policy ce_del on public.cells for delete using (leader = auth.uid() or public.is_creator());
revoke update on public.cells from authenticated;
grant update (name, cover, about, rules, schedule, lang, ckind, access, area, lat, lng) on public.cells to authenticated;
drop policy if exists cm2_read on public.cell_members; create policy cm2_read on public.cell_members for select using (uid = auth.uid() or public.is_cell_member(cell_id) or public.is_cell_staff(cell_id));
drop policy if exists cm2_ins on public.cell_members;  create policy cm2_ins on public.cell_members for insert with check ((uid = auth.uid() and public.is_real()) or public.is_cell_staff(cell_id));
drop policy if exists cm2_upd on public.cell_members;  create policy cm2_upd on public.cell_members for update using (public.is_cell_staff(cell_id) or (uid = auth.uid() and status = 'invited'));
drop policy if exists cm2_del on public.cell_members;  create policy cm2_del on public.cell_members for delete using (uid = auth.uid() or public.is_cell_staff(cell_id));

create or replace function public.on_cell_new() returns trigger language plpgsql security definer set search_path = public as $$
declare c bigint;
begin
  insert into cell_members(cell_id, uid, role, status) values (new.id, new.leader, 'leader', 'ok') on conflict do nothing;
  insert into chats(kind, cell_id, title) values ('cell', new.id, new.name) returning id into c;
  insert into chat_members(chat_id, uid) values (c, new.leader) on conflict do nothing;
  return new;
end $$;
drop trigger if exists cell_new on public.cells;
create trigger cell_new after insert on public.cells for each row execute function public.on_cell_new();

create or replace function public.on_cell_member_before() returns trigger language plpgsql security definer set search_path = public as $$
declare acc text; ldr uuid;
begin
  select access, leader into acc, ldr from cells where id = new.cell_id;
  if tg_op = 'INSERT' then
    if new.uid = ldr then new.role := 'leader'; new.status := 'ok';
    elsif new.uid = auth.uid() then new.role := 'member'; new.status := case when acc = 'open' then 'ok' else 'wait' end;
    else new.role := 'member'; new.status := 'invited'; end if;   -- приглашение от лидера/помощника
  else
    if new.role <> old.role and not exists(select 1 from cells where id = new.cell_id and leader = auth.uid()) then new.role := old.role; end if;
    if new.uid = ldr then new.role := 'leader'; new.status := 'ok'; end if;
    if old.status = 'invited' and new.uid = auth.uid() then new.status := 'ok'; new.role := old.role; end if;  -- принял приглашение
    if old.status = 'invited' and new.uid <> auth.uid() then new.status := 'invited'; end if;               -- за человека принять нельзя
  end if;
  return new;
end $$;
drop trigger if exists cell_member_before on public.cell_members;
create trigger cell_member_before before insert or update on public.cell_members for each row execute function public.on_cell_member_before();

create or replace function public.on_cell_member_after() returns trigger language plpgsql security definer set search_path = public as $$
declare c bigint; cid bigint := coalesce(new.cell_id, old.cell_id); u uuid := coalesce(new.uid, old.uid); nm text; ldr uuid;
begin
  update cells set members = (select count(*) from cell_members where cell_id = cid and status = 'ok') where id = cid;
  select id into c from chats where cell_id = cid;
  select name, leader into nm, ldr from cells where id = cid;
  if c is not null then
    if tg_op <> 'DELETE' and new.status = 'ok' then insert into chat_members(chat_id, uid) values (c, u) on conflict do nothing;
    else delete from chat_members where chat_id = c and uid = u and u <> ldr; end if;
  end if;
  if tg_op = 'INSERT' and new.status = 'wait' then perform public.notify(ldr, 'cell', 'Заявка в ячейку', nm, 'cell:' || cid); end if;
  if tg_op = 'INSERT' and new.status = 'invited' then perform public.notify(u, 'cell', 'Приглашение в ячейку', nm, 'cell:' || cid); end if;
  if tg_op = 'UPDATE' and old.status = 'wait' and new.status = 'ok' then perform public.notify(u, 'cell', 'Тебя приняли в ячейку ✓', nm, 'cell:' || cid); end if;
  return null;
end $$;
drop trigger if exists cell_member_after on public.cell_members;
create trigger cell_member_after after insert or update or delete on public.cell_members for each row execute function public.on_cell_member_after();

-- ===================== ДОСТУП =====================
grant select on public.cells, public.churches to anon;
grant select, insert, delete on public.cells, public.cell_members, public.meet_invites to authenticated;
grant update on public.cell_members to authenticated;
grant select, delete on public.notifications to authenticated;
grant select on public.moderation_log to authenticated;
grant select, insert, update, delete on public.app_moderators to authenticated;
grant execute on function public.is_mod(text), public.my_role_requests(), public.role_add_info(bigint, text, text[]), public.recommend_role(bigint, bigint),
  public.mod_list_roles(text), public.mod_review_role(bigint, text, text), public.apply_church_verification(bigint, text, text, text[], jsonb),
  public.my_church_requests(bigint), public.church_add_info(bigint, text, text[]), public.mod_list_churches(text), public.mod_review_church(bigint, text, text),
  public.similar_churches(text, double precision, double precision), public.is_invited(bigint), public.is_cell_staff(bigint), public.is_cell_member(bigint) to authenticated;
