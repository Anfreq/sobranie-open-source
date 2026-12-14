-- «Собрание» — откат миграции 017 (ЧЕРНОВИК: применять только по решению Антона, и только если 017 применена).
-- Возвращает состояние до 017: посты и отметки читаются как раньше; колонка visibility удаляется.
-- Перед откатом: снимок (backup_017_*), сравнение числа строк posts и post_done со снимком.
-- Если применена миграция 018, сначала откатить 018 (она использует sob_private.is_cell_viewer, схему sob_private).

-- 1. Политики post_done и posts — к виду до 017.
drop policy if exists po_upd on public.posts;
drop policy if exists po_read on public.posts;
create policy po_read on public.posts for select using (true);

drop policy if exists pd_ins on public.post_done;
create policy pd_ins on public.post_done for insert with check (uid = auth.uid() and public.is_real());
drop policy if exists pd_read on public.post_done;
create policy pd_read on public.post_done for select using (true);

-- 2. Права на обновление — как до 017 (таблица для authenticated, политики обновления нет).
revoke update (visibility) on public.posts from authenticated;
grant update on public.posts to authenticated;

-- 3. Триггеры и функции 017.
drop trigger if exists on_profile_closed on public.profiles;
drop function if exists public.on_profile_closed();
drop trigger if exists posts_visibility_guard on public.posts;
drop function if exists public.posts_visibility_guard();
drop function if exists sob_private.is_approved_follower(uuid);
drop function if exists sob_private.is_closed_author(uuid);

-- 4. Колонка видимости. Схему sob_private удаляем только если в ней ничего не осталось (018 откатывается раньше).
alter table public.posts drop column if exists visibility;
do $$ begin
  if not exists (select 1 from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'sob_private') then
    drop schema if exists sob_private;
  end if;
end $$;
