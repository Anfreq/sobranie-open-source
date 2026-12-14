-- Откат 021: возвращает политику m_read из 018 (с регрессией приглашений).
drop policy if exists m_read on public.meets;
create policy m_read on public.meets for select using (
  cell_id is null
  or uid = auth.uid()
  or sob_private.is_cell_viewer(cell_id)
  or exists (select 1 from public.cells c where c.id = meets.cell_id and c.access = 'open'));
