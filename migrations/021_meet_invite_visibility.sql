-- «Собрание» — миграция 021 (исправление регрессии 018).
-- 018 заменил политику m_read на вариант только для групп и потерял условие приглашений из 005:
-- собрание, закрытое по приглашению (vis = 'invite') и без группы (cell_id is null), стало видно всем.
-- Решение Антона: собрание по приглашению (vis = 'invite') внутри группы видят только приглашённые,
-- автор и администратор. Обычный участник группы без приглашения его не видит.
-- Поэтому для vis = 'invite' проверяется только приглашение (групповое условие не применяется),
-- а для остальных собраний действует групповое условие из 018 без изменений.
-- Публичные собрания (vis <> 'invite') видны по правилам групп, как раньше.
-- Откат: migrations/021_rollback.sql (вернуть определение 018).

drop policy if exists m_read on public.meets;
create policy m_read on public.meets for select using (
  case when vis = 'invite' then
         (uid = auth.uid() or public.is_invited(id) or public.is_creator())
       else
         (cell_id is null
          or uid = auth.uid()
          or sob_private.is_cell_viewer(cell_id)
          or exists (select 1 from public.cells c where c.id = meets.cell_id and c.access = 'open'))
  end);
