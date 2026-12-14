-- «Собрание» — миграция 004: церковные роли, полномочия, страницы церквей (этап 2)
-- Повторный запуск безопасен. Данные не удаляет.

-- ===== РОЛИ (названия) — несколько у одного человека; сам себе подтверждение не ставит =====
alter table public.profiles add column if not exists roles text[] default '{}';
create or replace function public.valid_roles(r text[]) returns boolean language sql immutable as
$$ select coalesce(r <@ array['member','pastor','deacon','presbyter','bishop','priest','preacher','cell_leader','youth_leader','missionary','minister','church_rep','volunteer']::text[], true) $$;
do $$ begin alter table public.profiles add constraint profiles_roles_ok check (public.valid_roles(roles));
exception when duplicate_object then null; end $$;

create table if not exists public.role_verifications(
  id bigint generated always as identity primary key,
  uid uuid not null default auth.uid() references auth.users on delete cascade,
  role text not null check (role in ('pastor','deacon','presbyter','bishop','priest','preacher','cell_leader','youth_leader','missionary','minister','church_rep')),
  church_id bigint, note text check (char_length(note) <= 500),
  status text not null default 'pending' check (status in ('pending','approved','rejected')),
  reviewed_by uuid, reviewed_at timestamptz, created_at timestamptz default now());
create unique index if not exists rv_one on public.role_verifications(uid, role, coalesce(church_id, 0));
alter table public.role_verifications enable row level security;
drop policy if exists rv_read on public.role_verifications; create policy rv_read on public.role_verifications for select using (status = 'approved' or uid = auth.uid() or public.is_creator());
drop policy if exists rv_ins on public.role_verifications;  create policy rv_ins on public.role_verifications for insert with check (uid = auth.uid() and public.is_real() and status = 'pending' and reviewed_by is null);
drop policy if exists rv_upd on public.role_verifications;  create policy rv_upd on public.role_verifications for update using (public.is_creator());
drop policy if exists rv_del on public.role_verifications;  create policy rv_del on public.role_verifications for delete using (uid = auth.uid() or public.is_creator());

-- ===== ЦЕРКВИ =====
create table if not exists public.churches(
  id bigint generated always as identity primary key,
  name text not null check (char_length(name) between 2 and 100),
  logo text, cover text, about text check (char_length(about) <= 3000),
  denomination text, langs text[] default '{}',
  addr text, lat double precision, lng double precision,
  schedule jsonb not null default '[]', contacts jsonb not null default '{}', socials jsonb not null default '{}',
  verified boolean not null default false,
  created_by uuid not null default auth.uid() references auth.users on delete cascade,
  created_at timestamptz default now());
create index if not exists churches_geo on public.churches(lat, lng);

create table if not exists public.church_staff(
  church_id bigint not null references public.churches on delete cascade,
  uid uuid not null references auth.users on delete cascade,
  title text not null default 'minister', is_admin boolean not null default false,
  perms text[] not null default '{}' check (perms <@ array['create_service','manage_church','manage_cells','answer_questions','publish_sermons','view_stats']::text[]),
  added_by uuid default auth.uid(), created_at timestamptz default now(),
  primary key(church_id, uid));

create table if not exists public.church_follows(
  church_id bigint not null references public.churches on delete cascade,
  uid uuid not null default auth.uid() references auth.users on delete cascade,
  created_at timestamptz default now(), primary key(church_id, uid));

create or replace function public.is_church_admin(c bigint) returns boolean language sql stable security definer set search_path = public as
$$ select public.is_creator()
       or exists(select 1 from churches where id = c and created_by = auth.uid())
       or exists(select 1 from church_staff where church_id = c and uid = auth.uid() and (is_admin or 'manage_church' = any(perms))) $$;
create or replace function public.has_church_perm(c bigint, p text) returns boolean language sql stable security definer set search_path = public as
$$ select public.is_church_admin(c) or exists(select 1 from church_staff where church_id = c and uid = auth.uid() and p = any(perms)) $$;

alter table public.churches enable row level security;
alter table public.church_staff enable row level security;
alter table public.church_follows enable row level security;
drop policy if exists ch_read on public.churches; create policy ch_read on public.churches for select using (true);
drop policy if exists ch_ins on public.churches;  create policy ch_ins on public.churches for insert with check (created_by = auth.uid() and public.is_real());
drop policy if exists ch_upd on public.churches;  create policy ch_upd on public.churches for update using (public.is_church_admin(id));
drop policy if exists ch_del on public.churches;  create policy ch_del on public.churches for delete using (created_by = auth.uid() or public.is_creator());
drop policy if exists cs_read on public.church_staff; create policy cs_read on public.church_staff for select using (true);
drop policy if exists cs_ins on public.church_staff;  create policy cs_ins on public.church_staff for insert with check (public.is_church_admin(church_id));
drop policy if exists cs_upd on public.church_staff;  create policy cs_upd on public.church_staff for update using (public.is_church_admin(church_id));
drop policy if exists cs_del on public.church_staff;  create policy cs_del on public.church_staff for delete using (uid = auth.uid() or public.is_church_admin(church_id));
drop policy if exists cf_read on public.church_follows; create policy cf_read on public.church_follows for select using (true);
drop policy if exists cf_ins on public.church_follows;  create policy cf_ins on public.church_follows for insert with check (uid = auth.uid() and public.is_real());
drop policy if exists cf_del on public.church_follows;  create policy cf_del on public.church_follows for delete using (uid = auth.uid());

-- «проверено» у церкви ставит только администратор приложения; создатель страницы не может сделать себе админов-полномочия выше своих
create or replace function public.guard_church() returns trigger language plpgsql as $$
begin
  if not public.is_creator() then
    new.verified := case when tg_op = 'UPDATE' then old.verified else false end;
    if tg_op = 'UPDATE' then new.created_by := old.created_by; end if;
  end if;
  return new;
end $$;
drop trigger if exists churches_guard on public.churches;
create trigger churches_guard before insert or update on public.churches for each row execute function public.guard_church();

-- создатель страницы автоматически становится её администратором
create or replace function public.on_church_new() returns trigger language plpgsql security definer set search_path = public as $$
begin insert into church_staff(church_id, uid, title, is_admin, perms, added_by)
  values (new.id, new.created_by, 'church_rep', true, array['manage_church','create_service','manage_cells','publish_sermons','view_stats','answer_questions'], new.created_by)
  on conflict do nothing; return new; end $$;
drop trigger if exists church_new on public.churches;
create trigger church_new after insert on public.churches for each row execute function public.on_church_new();

-- публикации и собрания могут принадлежать церкви
alter table public.posts add column if not exists church_id bigint references public.churches on delete cascade;
alter table public.meets add column if not exists church_id bigint references public.churches on delete set null;
drop policy if exists po_ins on public.posts; create policy po_ins on public.posts for insert with check (
  uid = auth.uid() and public.is_real() and (
    (church_id is null and exists(select 1 from profiles where uid = auth.uid() and kind in ('church','pastor')))
    or (church_id is not null and public.has_church_perm(church_id, 'publish_sermons'))));
-- собрание от имени церкви — только с полномочием
drop policy if exists m_ins on public.meets; create policy m_ins on public.meets for insert with check (
  uid = auth.uid() and public.is_real() and (church_id is null or public.has_church_perm(church_id, 'create_service')));
grant update (church_id) on public.meets to authenticated;

-- администратор приложения подтверждает роль
create or replace function public.review_role(rid bigint, ok boolean) returns void language plpgsql security definer set search_path = public as $$
begin
  if not public.is_creator() then raise exception 'not allowed'; end if;
  update role_verifications set status = case when ok then 'approved' else 'rejected' end, reviewed_by = auth.uid(), reviewed_at = now() where id = rid;
end $$;

grant select on public.churches, public.church_staff, public.church_follows, public.role_verifications to anon;
grant select, insert, update, delete on public.churches, public.church_staff, public.church_follows, public.role_verifications to authenticated;
grant execute on function public.is_church_admin(bigint), public.has_church_perm(bigint, text), public.review_role(bigint, boolean), public.valid_roles(text[]) to authenticated;
