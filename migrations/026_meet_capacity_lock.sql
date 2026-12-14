-- 026: гонка при записи на собрание с ограниченной вместимостью.
-- Проблема: on_req_before считает подтверждённые места (count) без блокировки. Две транзакции одновременно
-- не видят незафиксированные вставки друг друга, и обе проходят проверку → мест больше, чем capacity.
-- Исправление: строка собрания блокируется (SELECT ... FOR UPDATE) на время проверки и вставки,
-- поэтому заявки на одно собрание выполняются по очереди. Логика статусов и текст ошибки не меняются.
-- Нашёл тест test/db_concurrency_test.py (до исправления: 6 из 2 мест).
-- Второе: ведущий мог перенести подтверждённую заявку в другое (заполненное) собрание или подменить
-- участника (UPDATE meet_id/uid) — вместимость не проверялась, счётчик going расходился.
-- Теперь собрание и участник заявки после создания не меняются (приложение меняет только status).
-- Нашёл тест test/db_capacity_paths_test.py (до исправления: 2 участника при вместимости 1).
--
-- ПРИМЕНЯТЬ ТОЛЬКО с отдельного разрешения Антона. Не применено ни к рабочей базе, ни к тестовой.
-- Откат: тело функции из migrations/012_open_locations.sql (без FOR UPDATE).

create or replace function public.on_req_before() returns trigger language plpgsql security definer set search_path = public as $$
declare v text; cap int; n int; pk text; lx boolean;
begin
  if tg_op = 'UPDATE' and (new.meet_id is distinct from old.meet_id or new.uid is distinct from old.uid) then
    raise exception 'Заявку нельзя перенести в другое собрание или на другого участника';
  end if;
  -- блокировка строки собрания: заявки на одно собрание идут по очереди
  select vis, capacity, place_kind, loc_exact into v, cap, pk, lx from meets where id = new.meet_id for update;
  if tg_op = 'INSERT' then
    if v = 'invite' and not exists(select 1 from meet_invites where meet_id = new.meet_id and uid = new.uid) then raise exception 'Это собрание только по приглашению'; end if;
    new.status := case when v = 'invite' then 'ok'
                       when v = 'all' and coalesce(lx, false) then 'ok'
                       else 'wait' end;
  end if;
  if new.status = 'ok' and (tg_op = 'INSERT' or old.status <> 'ok') and cap is not null then
    select count(*) into n from meet_reqs where meet_id = new.meet_id and status = 'ok';
    if n >= cap then raise exception 'Мест больше нет'; end if;
  end if;
  return new;
end $$;
