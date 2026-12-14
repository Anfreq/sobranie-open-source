-- «Собрание» — откат миграции 020 (вернуть состояние до 020)
-- ЧЕРНОВИК. НЕ ПРИМЕНЯТЬ без отдельного разрешения Антона. Только sobranie-test.
-- Внимание: откат снова открывает meets.host и meets.nick всем (как было до 020).

begin;

-- 1. Вернуть табличное чтение meets (как в 002)
revoke select on public.meets from anon, authenticated;
grant select on public.meets to anon, authenticated;

-- 2. Удалить функцию согласия и триггер
drop function if exists public.meet_hosts(bigint[]);
drop trigger if exists meet_host_public_guard on public.meets;
drop function if exists public.guard_meet_host_public();

-- 3. Удалить грант на host_public и колонку
revoke update (host_public) on public.meets from authenticated;
alter table public.meets drop column if exists host_public;

-- Резервная копия backup_020_20261208 не удаляется этим откатом.

commit;
