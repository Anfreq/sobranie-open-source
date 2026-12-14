-- «Собрание» — откат миграции 018 (ЧЕРНОВИК: применять только по решению Антона, и только если 018 применена).
-- Возвращает прежние права на cells (чтение всех колонок гостем, как до 018) и политику собраний (m_read using true).
-- Перед откатом: снимок (backup_018_*) и сравнение строк cells, meets со снимком. После отката приложение можно вернуть к старым запросам.

-- 1. Собрания: снова публичны (как до 018).
drop policy if exists m_read on public.meets;
create policy m_read on public.meets for select using (true);

-- 2. Права на список групп: полный доступ к колонкам, как до 018.
revoke select (id, name, cover, church_id, lang, ckind, access, area, members, created_at) on public.cells from anon, authenticated;
grant select on public.cells to anon, authenticated;

-- 3. Карточка группы через RPC больше не нужна.
drop function if exists public.cell_detail(bigint);
drop function if exists public.cells_map();
drop function if exists public.my_led_cells();

-- 4. Служебная функция проверки участия. Схему sob_private удаляем только если она пуста (017 откатывается отдельно).
drop function if exists sob_private.is_cell_viewer(bigint);
do $$ begin
  if not exists (select 1 from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'sob_private') then
    drop schema if exists sob_private;
  end if;
end $$;
