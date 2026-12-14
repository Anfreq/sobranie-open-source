-- «Собрание» — миграция 017 (ЧЕРНОВИК: НЕ ПРИМЕНЯТЬ без отдельного разрешения Антона).
-- Видимость публикаций: public (все) / followers (автор и одобренные подписчики) / private (только автор).
-- Решения Антона (08.12.2026): личные публикации закрытого профиля по умолчанию followers;
-- публикации, ранее открытые, при закрытии профиля перестают быть доступны посторонним — правилом RLS
-- (не разовым обновлением); исключения для public у закрытых профилей — только после отдельного согласования.
-- Условия: 015 и 016 применены в sobranie-test. Номер 017 согласован. Откат: migrations/017_rollback.sql.

-- 0. Служебная схема для проверок в RLS. Не открыта через API (PostgREST отдаёт только public и graphql_public),
--    поэтому функции здесь нельзя вызвать как RPC и нельзя перебрать чужие профили.
create schema if not exists sob_private;
revoke all on schema sob_private from public;
grant usage on schema sob_private to anon, authenticated;

-- 1. Колонка видимости. Существующие строки получают public, затем — правило для закрытых профилей (шаг 4).
alter table public.posts add column if not exists visibility text not null default 'public'
  check (visibility in ('public', 'followers', 'private'));

-- 2. Закрыт ли профиль автора. Definer читает поле private, которое закрыто от клиентов (016).
--    Возвращает только логическое значение для переданного uid; EXECUTE — только внутри RLS.
create or replace function sob_private.is_closed_author(author uuid) returns boolean
  language sql stable security definer set search_path = public as
$$ select coalesce((select p.private from public.profiles p where p.uid = author), false) $$;
revoke execute on function sob_private.is_closed_author(uuid) from public;
grant execute on function sob_private.is_closed_author(uuid) to anon, authenticated;

-- 3. Одобренный подписчик автора (статус 'ok'; 'wait' — не подписчик).
create or replace function sob_private.is_approved_follower(author uuid) returns boolean
  language sql stable security definer set search_path = public as
$$ select exists(select 1 from public.follows f where f.follower = auth.uid() and f.followee = author and f.status = 'ok') $$;
revoke execute on function sob_private.is_approved_follower(uuid) from public;
grant execute on function sob_private.is_approved_follower(uuid) to anon, authenticated;

-- 4. Личные публикации закрытого профиля: по умолчанию followers; public не сохраняется (защита и при записи).
create or replace function public.posts_visibility_guard() returns trigger
  language plpgsql security definer set search_path = public as $$
begin
  if new.church_id is null and new.visibility = 'public' and sob_private.is_closed_author(new.uid) then
    new.visibility := 'followers';
  end if;
  return new;
end $$;
drop trigger if exists posts_visibility_guard on public.posts;
create trigger posts_visibility_guard before insert or update of visibility, uid, church_id on public.posts
  for each row execute function public.posts_visibility_guard();

-- 5. При закрытии профиля его ранее открытые личные публикации переводятся в followers (в той же транзакции).
--    При повторном открытии публикации НЕ возвращаются в public автоматически (решение: безопасный режим).
create or replace function public.on_profile_closed() returns trigger
  language plpgsql security definer set search_path = public as $$
begin
  if new.private and (tg_op = 'INSERT' or not coalesce(old.private, false)) then
    update public.posts set visibility = 'followers'
      where uid = new.uid and church_id is null and visibility = 'public';
  end if;
  return new;
end $$;
drop trigger if exists on_profile_closed on public.profiles;
create trigger on_profile_closed after insert or update of private on public.profiles
  for each row execute function public.on_profile_closed();

-- 6. Миграция старых записей (та же логика, что триггер, один раз — для уже существующих строк).
--    Церковные публикации (church_id is not null) остаются public. Перед применением — снимок backup_017_*.
update public.posts p set visibility = 'followers'
  where p.church_id is null and p.visibility = 'public'
    and exists (select 1 from public.profiles pr where pr.uid = p.uid and pr.private);

-- 7. Чтение постов. Эффективная видимость закрытого профиля: followers, даже если в строке записано public.
--    Гость (auth.uid() = null) видит только публичные личные публикации открытых профилей и церковные публичные объявления.
drop policy if exists po_read on public.posts;
create policy po_read on public.posts for select using (
  uid = auth.uid()
  or (visibility = 'public' and (church_id is not null or not sob_private.is_closed_author(uid)))
  or (visibility <> 'private' and sob_private.is_approved_follower(uid)));

-- 8. Отметки выполнения заданий: видны только если виден сам пост; отметить можно только видимый пост.
--    Без проверки в pd_ins можно было бы узнать существование скрытого поста по результату вставки.
drop policy if exists pd_read on public.post_done;
create policy pd_read on public.post_done for select using (
  exists (select 1 from public.posts p where p.id = post_id));
drop policy if exists pd_ins on public.post_done;
create policy pd_ins on public.post_done for insert with check (
  uid = auth.uid() and public.is_real()
  and exists (select 1 from public.posts p where p.id = post_id));

-- 9. Менять можно только видимость и только автор. Остальные поля публикации — без изменений.
revoke update on public.posts from authenticated;
grant update (visibility) on public.posts to authenticated;
drop policy if exists po_upd on public.posts;
create policy po_upd on public.posts for update using (uid = auth.uid()) with check (uid = auth.uid());

-- Закрытые группы (cells) и собрания групп — в миграции 018 (план: groups_protection_PLAN.md).
