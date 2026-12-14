-- «Собрание» v2: встречи, заявки, чаты, подписки, посты церквей
-- Можно запускать повторно.

-- кто «настоящий» пользователь (не гость)
create or replace function public.is_real() returns boolean language sql stable as
$$ select auth.uid() is not null and coalesce((auth.jwt()->>'is_anonymous')::boolean,false) = false $$;
grant execute on function public.is_real() to anon, authenticated;

-- тип аккаунта: человек / церковь / пастор
alter table public.profiles add column if not exists kind text default 'person';
do $$ begin
  alter table public.profiles add constraint profiles_kind check (kind in ('person','church','pastor'));
exception when duplicate_object then null; end $$;
alter table public.profiles add column if not exists verified boolean default false;

-- ===== ВСТРЕЧИ =====
create table if not exists public.meets(
  id bigint generated always as identity primary key,
  uid uuid not null default auth.uid() references auth.users on delete cascade,
  t text not null check (char_length(t) between 2 and 80),
  type text not null default 'home' check (type in ('home','cross','book','pray','music','water','mic')),
  lat double precision not null, lng double precision not null,   -- примерная точка (район)
  area text, lang text default 'Русский', host text, nick text, about text check (char_length(about) <= 600),
  starts_at timestamptz not null, ends_at timestamptz,
  vis text not null default 'approved' check (vis in ('approved','all')),
  going int not null default 0,
  created_at timestamptz default now());
create index if not exists meets_starts on public.meets(starts_at);

-- точный адрес — отдельно, его видят только ведущий и одобренные
create table if not exists public.meet_private(
  meet_id bigint primary key references public.meets on delete cascade,
  addr text, lat double precision, lng double precision);

create table if not exists public.meet_reqs(
  meet_id bigint not null references public.meets on delete cascade,
  uid uuid not null default auth.uid() references auth.users on delete cascade,
  name text, nick text,
  status text not null default 'wait' check (status in ('wait','ok','no')),
  created_at timestamptz default now(),
  primary key(meet_id, uid));

create or replace function public.is_host(m bigint) returns boolean language sql stable security definer set search_path = public as
$$ select exists(select 1 from meets where id = m and uid = auth.uid()) $$;
create or replace function public.can_see_addr(m bigint) returns boolean language sql stable security definer set search_path = public as
$$ select exists(select 1 from meets where id = m and (uid = auth.uid() or vis = 'all'))
       or exists(select 1 from meet_reqs where meet_id = m and uid = auth.uid() and status = 'ok') $$;

alter table public.meets enable row level security;
alter table public.meet_private enable row level security;
alter table public.meet_reqs enable row level security;

drop policy if exists m_read on public.meets;   create policy m_read on public.meets for select using (true);
drop policy if exists m_ins on public.meets;    create policy m_ins on public.meets for insert with check (uid = auth.uid() and public.is_real());
drop policy if exists m_upd on public.meets;    create policy m_upd on public.meets for update using (uid = auth.uid());
drop policy if exists m_del on public.meets;    create policy m_del on public.meets for delete using (uid = auth.uid() or public.is_creator());

drop policy if exists mp_read on public.meet_private; create policy mp_read on public.meet_private for select using (public.can_see_addr(meet_id));
drop policy if exists mp_ins on public.meet_private;  create policy mp_ins on public.meet_private for insert with check (public.is_host(meet_id));
drop policy if exists mp_upd on public.meet_private;  create policy mp_upd on public.meet_private for update using (public.is_host(meet_id));

drop policy if exists r_read on public.meet_reqs; create policy r_read on public.meet_reqs for select using (uid = auth.uid() or public.is_host(meet_id));
drop policy if exists r_ins on public.meet_reqs;  create policy r_ins on public.meet_reqs for insert with check (uid = auth.uid() and public.is_real() and status = 'wait');
drop policy if exists r_upd on public.meet_reqs;  create policy r_upd on public.meet_reqs for update using (public.is_host(meet_id));
drop policy if exists r_del on public.meet_reqs;  create policy r_del on public.meet_reqs for delete using (uid = auth.uid() or public.is_host(meet_id));

-- ===== ЧАТЫ =====
create table if not exists public.chats(
  id bigint generated always as identity primary key,
  kind text not null check (kind in ('meet','dm')),
  meet_id bigint unique references public.meets on delete cascade,
  title text, last_at timestamptz default now(), created_at timestamptz default now());
create table if not exists public.chat_members(
  chat_id bigint not null references public.chats on delete cascade,
  uid uuid not null references auth.users on delete cascade,
  last_read timestamptz default now(),
  primary key(chat_id, uid));
create table if not exists public.messages(
  id bigint generated always as identity primary key,
  chat_id bigint not null references public.chats on delete cascade,
  uid uuid not null default auth.uid() references auth.users on delete cascade,
  who text, nick text, t text not null check (char_length(t) between 1 and 2000),
  created_at timestamptz default now());
create index if not exists messages_chat on public.messages(chat_id, created_at);

-- блокировки
create table if not exists public.blocks(
  uid uuid not null default auth.uid() references auth.users on delete cascade,
  blocked uuid not null references auth.users on delete cascade,
  created_at timestamptz default now(), primary key(uid, blocked));

create or replace function public.is_member(c bigint) returns boolean language sql stable security definer set search_path = public as
$$ select exists(select 1 from chat_members where chat_id = c and uid = auth.uid()) $$;
create or replace function public.dm_blocked(c bigint) returns boolean language sql stable security definer set search_path = public as
$$ select exists(select 1 from chats ch join chat_members o on o.chat_id = ch.id and o.uid <> auth.uid()
     join blocks b on (b.uid = o.uid and b.blocked = auth.uid()) or (b.uid = auth.uid() and b.blocked = o.uid)
     where ch.id = c and ch.kind = 'dm') $$;

alter table public.chats enable row level security;
alter table public.chat_members enable row level security;
alter table public.messages enable row level security;
alter table public.blocks enable row level security;

drop policy if exists c_read on public.chats; create policy c_read on public.chats for select using (public.is_member(id));
drop policy if exists cm_read on public.chat_members; create policy cm_read on public.chat_members for select using (public.is_member(chat_id));
drop policy if exists cm_upd on public.chat_members;  create policy cm_upd on public.chat_members for update using (uid = auth.uid());
drop policy if exists cm_del on public.chat_members;  create policy cm_del on public.chat_members for delete using (uid = auth.uid());
drop policy if exists ms_read on public.messages; create policy ms_read on public.messages for select using (public.is_member(chat_id));
drop policy if exists ms_ins on public.messages;  create policy ms_ins on public.messages for insert
  with check (uid = auth.uid() and public.is_real() and public.is_member(chat_id) and not public.dm_blocked(chat_id));
drop policy if exists ms_del on public.messages;  create policy ms_del on public.messages for delete using (uid = auth.uid() or public.is_creator());
drop policy if exists b_read on public.blocks; create policy b_read on public.blocks for select using (uid = auth.uid());
drop policy if exists b_ins on public.blocks;  create policy b_ins on public.blocks for insert with check (uid = auth.uid());
drop policy if exists b_del on public.blocks;  create policy b_del on public.blocks for delete using (uid = auth.uid());

-- новая встреча → свой чат, ведущий в нём
create or replace function public.on_meet_new() returns trigger language plpgsql security definer set search_path = public as $$
declare c bigint;
begin
  insert into chats(kind, meet_id, title) values ('meet', new.id, new.t) returning id into c;
  insert into chat_members(chat_id, uid) values (c, new.uid);
  return new;
end $$;
drop trigger if exists meet_new on public.meets;
create trigger meet_new after insert on public.meets for each row execute function public.on_meet_new();

-- заявка: если встреча открыта всем — сразу «ok»
create or replace function public.on_req_before() returns trigger language plpgsql security definer set search_path = public as $$
begin
  if tg_op = 'INSERT' and exists(select 1 from meets where id = new.meet_id and vis = 'all') then new.status := 'ok'; end if;
  return new;
end $$;
drop trigger if exists req_before on public.meet_reqs;
create trigger req_before before insert on public.meet_reqs for each row execute function public.on_req_before();

-- после заявки: пересчёт «придут» и участие в чате встречи
create or replace function public.on_req_after() returns trigger language plpgsql security definer set search_path = public as $$
declare m bigint := coalesce(new.meet_id, old.meet_id); c bigint;
begin
  update meets set going = (select count(*) from meet_reqs where meet_id = m and status = 'ok') where id = m;
  select id into c from chats where meet_id = m;
  if c is not null then
    if tg_op <> 'DELETE' and new.status = 'ok' then
      insert into chat_members(chat_id, uid) values (c, new.uid) on conflict do nothing;
    elsif not exists(select 1 from meets where id = m and uid = coalesce(new.uid, old.uid)) then
      delete from chat_members where chat_id = c and uid = coalesce(new.uid, old.uid);
    end if;
  end if;
  return null;
end $$;
drop trigger if exists req_after on public.meet_reqs;
create trigger req_after after insert or update or delete on public.meet_reqs for each row execute function public.on_req_after();

-- новое сообщение → чат наверх
create or replace function public.on_msg() returns trigger language plpgsql security definer set search_path = public as $$
begin update chats set last_at = new.created_at where id = new.chat_id; return new; end $$;
drop trigger if exists msg_new on public.messages;
create trigger msg_new after insert on public.messages for each row execute function public.on_msg();

-- личный чат: найти или создать
create or replace function public.start_dm(other uuid) returns bigint language plpgsql security definer set search_path = public as $$
declare c bigint; me uuid := auth.uid();
begin
  if not public.is_real() or other is null or other = me then raise exception 'not allowed'; end if;
  if exists(select 1 from blocks where (uid = me and blocked = other) or (uid = other and blocked = me)) then raise exception 'blocked'; end if;
  select ch.id into c from chats ch
    join chat_members a on a.chat_id = ch.id and a.uid = me
    join chat_members b on b.chat_id = ch.id and b.uid = other
    where ch.kind = 'dm' limit 1;
  if c is null then
    insert into chats(kind) values ('dm') returning id into c;
    insert into chat_members(chat_id, uid) values (c, me), (c, other);
  end if;
  return c;
end $$;

-- ===== ПОДПИСКИ =====
create table if not exists public.follows(
  follower uuid not null default auth.uid() references auth.users on delete cascade,
  followee uuid not null references auth.users on delete cascade,
  created_at timestamptz default now(), primary key(follower, followee),
  check (follower <> followee));
alter table public.follows enable row level security;
drop policy if exists f_read on public.follows; create policy f_read on public.follows for select using (true);
drop policy if exists f_ins on public.follows;  create policy f_ins on public.follows for insert with check (follower = auth.uid() and public.is_real());
drop policy if exists f_del on public.follows;  create policy f_del on public.follows for delete using (follower = auth.uid());

-- ===== ПОСТЫ И ЗАДАНИЯ ЦЕРКВЕЙ / ПАСТОРОВ =====
create table if not exists public.posts(
  id bigint generated always as identity primary key,
  uid uuid not null default auth.uid() references auth.users on delete cascade,
  who text, nick text,
  kind text not null default 'post' check (kind in ('post','task')),
  t text not null check (char_length(t) between 2 and 1500),
  vref text, created_at timestamptz default now());
create table if not exists public.post_done(
  post_id bigint not null references public.posts on delete cascade,
  uid uuid not null default auth.uid() references auth.users on delete cascade,
  created_at timestamptz default now(), primary key(post_id, uid));
alter table public.posts enable row level security;
alter table public.post_done enable row level security;
drop policy if exists po_read on public.posts; create policy po_read on public.posts for select using (true);
drop policy if exists po_ins on public.posts;  create policy po_ins on public.posts for insert with check (
  uid = auth.uid() and public.is_real() and exists(select 1 from profiles where uid = auth.uid() and kind in ('church','pastor')));
drop policy if exists po_del on public.posts;  create policy po_del on public.posts for delete using (uid = auth.uid() or public.is_creator());
drop policy if exists pd_read on public.post_done; create policy pd_read on public.post_done for select using (true);
drop policy if exists pd_ins on public.post_done;  create policy pd_ins on public.post_done for insert with check (uid = auth.uid() and public.is_real());
drop policy if exists pd_del on public.post_done;  create policy pd_del on public.post_done for delete using (uid = auth.uid());

-- ===== ДОСТУП ЧЕРЕЗ API =====
grant select on public.meets, public.follows, public.posts, public.post_done to anon;
grant select, insert, update, delete on public.meets, public.meet_private, public.meet_reqs, public.chats, public.chat_members,
  public.messages, public.blocks, public.follows, public.posts, public.post_done to authenticated;
grant execute on function public.is_host(bigint), public.can_see_addr(bigint), public.is_member(bigint),
  public.dm_blocked(bigint), public.start_dm(uuid) to authenticated;

-- галочку «проверено» ставит только создатель приложения
create or replace function public.guard_verified() returns trigger language plpgsql as $$
begin
  if not public.is_creator() then
    new.verified := case when tg_op = 'UPDATE' then old.verified else false end;
  end if;
  return new;
end $$;
drop trigger if exists profiles_verified on public.profiles;
create trigger profiles_verified before insert or update on public.profiles for each row execute function public.guard_verified();
drop policy if exists p_upd_creator on public.profiles;
create policy p_upd_creator on public.profiles for update using (public.is_creator());
