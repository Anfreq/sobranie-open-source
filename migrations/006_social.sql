-- «Собрание» — миграция 006: социальная система профиля (как в Instagram).
-- Подписки с одобрением для закрытых профилей, удаление подписчика, приватность, уведомления,
-- реальные счётчики. Повторный запуск безопасен. Данные не удаляет.

alter table public.profiles add column if not exists private boolean not null default false;
alter table public.profiles add column if not exists show_lists boolean not null default true;
alter table public.profiles add column if not exists dm_from text not null default 'all';
alter table public.profiles drop constraint if exists profiles_dm_from_check;
alter table public.profiles add constraint profiles_dm_from_check check (dm_from in ('all','followers','none'));

alter table public.follows add column if not exists status text not null default 'ok';
alter table public.follows drop constraint if exists follows_status_check;
alter table public.follows add constraint follows_status_check check (status in ('ok','wait'));

-- видно ли списки подписчиков/подписок человека u текущему пользователю
create or replace function public.lists_visible(u uuid) returns boolean language sql stable security definer set search_path = public as
$$ select u = auth.uid() or coalesce((select show_lists and (not private or exists(select 1 from follows f where f.follower = auth.uid() and f.followee = u and f.status = 'ok'))
     from profiles where uid = u), true) $$;

drop policy if exists f_read on public.follows; create policy f_read on public.follows for select using (
  follower = auth.uid() or followee = auth.uid() or (status = 'ok' and public.lists_visible(followee) and public.lists_visible(follower)));
drop policy if exists f_del on public.follows;  create policy f_del on public.follows for delete using (follower = auth.uid() or followee = auth.uid()); -- отписаться или удалить подписчика
drop policy if exists f_upd on public.follows;  create policy f_upd on public.follows for update using (followee = auth.uid());               -- одобрить запрос
revoke update on public.follows from authenticated; grant update (status) on public.follows to authenticated;

create or replace function public.on_follow_before() returns trigger language plpgsql security definer set search_path = public as $$
begin
  if tg_op = 'INSERT' then
    if exists(select 1 from blocks where (uid = new.followee and blocked = new.follower) or (uid = new.follower and blocked = new.followee)) then raise exception 'blocked'; end if;
    new.status := case when coalesce((select private from profiles where uid = new.followee), false) then 'wait' else 'ok' end;
    new.created_at := now();
  else
    new.follower := old.follower; new.followee := old.followee;
    if new.status <> 'ok' then new.status := old.status; end if;
  end if;
  return new;
end $$;
drop trigger if exists follow_before on public.follows;
create trigger follow_before before insert or update on public.follows for each row execute function public.on_follow_before();

create or replace function public.on_follow_after() returns trigger language plpgsql security definer set search_path = public as $$
declare n text;
begin
  select coalesce(name, 'Пользователь') || coalesce(' @' || nick, '') into n from profiles where uid = new.follower;
  if tg_op = 'INSERT' and new.status = 'ok' then perform public.notify(new.followee, 'follow', 'Новый подписчик', coalesce(n, 'Пользователь'), 'user:' || new.follower); end if;
  if tg_op = 'INSERT' and new.status = 'wait' then perform public.notify(new.followee, 'follow', 'Запрос на подписку', coalesce(n, 'Пользователь'), 'user:' || new.follower); end if;
  if tg_op = 'UPDATE' and old.status = 'wait' and new.status = 'ok' then
    perform public.notify(new.follower, 'follow', 'Запрос на подписку принят ✓', (select coalesce(name,'') from profiles where uid = new.followee), 'user:' || new.followee); end if;
  return null;
end $$;
drop trigger if exists follow_after on public.follows;
create trigger follow_after after insert or update on public.follows for each row execute function public.on_follow_after();

-- блокировка убирает подписки в обе стороны
create or replace function public.on_block() returns trigger language plpgsql security definer set search_path = public as $$
begin delete from follows where (follower = new.uid and followee = new.blocked) or (follower = new.blocked and followee = new.uid); return null; end $$;
drop trigger if exists block_after on public.blocks;
create trigger block_after after insert on public.blocks for each row execute function public.on_block();

-- реальные счётчики (без раскрытия самих списков)
create or replace function public.social_counts(u uuid) returns table(followers bigint, following bigint, meetings bigint, requests bigint, i_follow text, follows_me boolean)
language sql stable security definer set search_path = public as $$
  select (select count(*) from follows where followee = u and status = 'ok'),
         (select count(*) from follows where follower = u and status = 'ok'),
         (select count(*) from meets where uid = u),
         case when u = auth.uid() then (select count(*) from follows where followee = u and status = 'wait') else 0 end,
         (select status from follows where follower = auth.uid() and followee = u),
         exists(select 1 from follows where follower = u and followee = auth.uid() and status = 'ok') $$;

-- личные сообщения с учётом приватности
create or replace function public.start_dm(other uuid) returns bigint language plpgsql security definer set search_path = public as $$
declare c bigint; me uuid := auth.uid(); df text;
begin
  if not public.is_real() or other is null or other = me then raise exception 'not allowed'; end if;
  if exists(select 1 from blocks where (uid = me and blocked = other) or (uid = other and blocked = me)) then raise exception 'blocked'; end if;
  select ch.id into c from chats ch
    join chat_members a on a.chat_id = ch.id and a.uid = me
    join chat_members b on b.chat_id = ch.id and b.uid = other
    where ch.kind = 'dm' limit 1;
  if c is null then
    select dm_from into df from profiles where uid = other;
    if coalesce(df,'all') = 'none' and not public.is_church_staff_any(other) then raise exception 'Этот человек не принимает новые сообщения'; end if;
    if df = 'followers' and not exists(select 1 from follows where follower = other and followee = me and status = 'ok') then raise exception 'Писать можно только тем, на кого этот человек подписан'; end if;
    insert into chats(kind) values ('dm') returning id into c;
    insert into chat_members(chat_id, uid) values (c, me), (c, other);
  end if;
  return c;
end $$;
-- представителям церкви писать можно всегда (кнопка «Связаться» на странице церкви)
create or replace function public.is_church_staff_any(u uuid) returns boolean language sql stable security definer set search_path = public as
$$ select exists(select 1 from church_staff where uid = u) $$;

grant execute on function public.lists_visible(uuid), public.social_counts(uuid), public.is_church_staff_any(uuid) to anon, authenticated;
grant update on public.follows to authenticated;
revoke update on public.follows from authenticated; grant update (status) on public.follows to authenticated;
