-- «Собрание» — миграция 020: имя ведущего собрания показывается только по его согласию
-- ЧЕРНОВИК. НЕ ПРИМЕНЯТЬ без отдельного разрешения Антона. Применять только в sobranie-test.
-- Номер 019 оставлен для Библии.
--
-- Что меняет:
--  1) резервная копия meets и прав до изменения (схема backup_020_20261208);
--  2) колонка meets.host_public (по умолчанию false: имя скрыто у всех собраний);
--  3) менять host_public может только ведущий (триггер + грант только на эту колонку);
--  4) прямое чтение meets.host и meets.nick закрыто для anon и authenticated;
--     все остальные колонки остаются доступны (через явный список колонок);
--  5) функция public.meet_hosts(ids) отдаёт имя ведущего только если:
--       - ведущий включил host_public, и собрание видно запрашивающему по правилам доступа; либо запрашивающий — сам ведущий.
--     Закрытые группы: имя получают только участники с доступом (is_cell_viewer) при host_public; посторонние — никогда.
--
-- Срок хранения резервной схемы backup_020_20261208: 7 дней после успешных проверок.
-- Удаление только вручную: drop schema backup_020_20261208 cascade;
-- Записи (insert/update host, nick) не меняются. Клиент пишет host/nick как раньше.
-- Внимание: insert с return=representation вернёт host и будет отклонён (403). См. 020_PLAN.md.

begin;

-- 0. Предусловия
do $$
begin
  if not exists (select 1 from information_schema.columns
                 where table_schema='public' and table_name='meets' and column_name='host') then
    raise exception 'meets.host отсутствует — остановка';
  end if;
  if exists (select 1 from information_schema.columns
             where table_schema='public' and table_name='meets' and column_name='host_public') then
    raise exception 'meets.host_public уже есть — миграция 020 уже применена или конфликт';
  end if;
end $$;

-- 1. Предусловие: резервная копия создана отдельным скриптом tools/backup_020_policies.sql
-- (шаг 1 больше не создаёт копию, чтобы повторный запуск не перезаписал её).
do $$
begin
  if not exists (select 1 from information_schema.tables where table_schema='backup_020_20261208' and table_name='meets') then
    raise exception 'Нет резервной копии backup_020_20261208.meets: сначала выполни tools/backup_020_policies.sql';
  end if;
end $$;

-- 2. Колонка согласия (по умолчанию скрыто)
alter table public.meets add column host_public boolean not null default false;

-- 3. Менять согласие может только ведущий
create or replace function public.guard_meet_host_public() returns trigger
  language plpgsql set search_path = public as $$
begin
  if new.host_public is distinct from old.host_public and not public.is_host(new.id) then
    raise exception 'Менять согласие на показ имени может только ведущий собрания';
  end if;
  return new;
end $$;
revoke execute on function public.guard_meet_host_public() from public, anon, authenticated;

drop trigger if exists meet_host_public_guard on public.meets;
create trigger meet_host_public_guard before update of host_public on public.meets
  for each row execute function public.guard_meet_host_public();

grant update (host_public) on public.meets to authenticated;

-- 4. Закрыть прямое чтение host и nick; оставить остальные колонки
do $$
declare cols text;
begin
  select string_agg(quote_ident(column_name), ', ' order by ordinal_position)
    into cols
    from information_schema.columns
   where table_schema='public' and table_name='meets' and column_name not in ('host','nick');
  revoke select on public.meets from anon, authenticated;
  execute format('grant select (%s) on public.meets to anon, authenticated', cols);
end $$;

-- 5. Имя ведущего только по правилам видимости и согласию
-- Функция возвращает имя ведущего и его согласие (consent — только самому ведущему, иначе null).
-- Закрытая группа: имя отдаётся участникам с доступом (sob_private.is_cell_viewer) и только при host_public;
-- посторонний не получает имя даже при host_public. Приглашение — только приглашённым и автору.
drop function if exists public.meet_hosts(bigint[]);
create function public.meet_hosts(p_ids bigint[])
returns table(id bigint, host text, nick text, consent boolean)
language sql stable security definer set search_path = public as $$
  select m.id,
         case when public.is_host(m.id) then m.host else
           case when m.host_public and (m.cell_id is null
                  or exists (select 1 from public.cells c where c.id = m.cell_id and c.access = 'open')
                  or sob_private.is_cell_viewer(m.cell_id))
                 and (m.vis <> 'invite' or m.uid = auth.uid() or public.is_invited(m.id) or public.is_creator())
                then m.host end end,
         case when public.is_host(m.id) then m.nick else
           case when m.host_public and (m.cell_id is null
                  or exists (select 1 from public.cells c where c.id = m.cell_id and c.access = 'open')
                  or sob_private.is_cell_viewer(m.cell_id))
                 and (m.vis <> 'invite' or m.uid = auth.uid() or public.is_invited(m.id) or public.is_creator())
                then m.nick end end,
         case when public.is_host(m.id) then m.host_public end
    from public.meets m
   where m.id = any(p_ids)
     and (
       public.is_host(m.id)
       or (
         m.host_public
         and (m.cell_id is null
              or exists (select 1 from public.cells c where c.id = m.cell_id and c.access = 'open')
              or sob_private.is_cell_viewer(m.cell_id))
         and (m.vis <> 'invite' or m.uid = auth.uid() or public.is_invited(m.id) or public.is_creator())
       )
     );
$$;

revoke execute on function public.meet_hosts(bigint[]) from public;
grant execute on function public.meet_hosts(bigint[]) to anon, authenticated;

commit;
