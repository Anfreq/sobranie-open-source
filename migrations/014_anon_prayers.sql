-- «Собрание» — миграция 014: анонимные молитвы не раскрывают автора через API.
-- Клиент может прислать любое имя в who/nick: при anon = true база сама ставит «Аноним» и стирает ник.
-- uid автора уже закрыт колонковыми правами (003); автор по-прежнему видит, редактирует и удаляет свою молитву по RLS.
-- Безопасно запускать повторно. Зависимости: триггеры rg_prayers (003) и политики pr_* (001) не меняются.

create or replace function public.anon_prayer_guard() returns trigger language plpgsql set search_path = public as $$
begin
  if new.anon then
    new.who := 'Аноним';
    new.nick := null;
  end if;
  return new;
end $$;

drop trigger if exists anon_prayer_guard on public.prayers;
create trigger anon_prayer_guard before insert or update on public.prayers
  for each row execute function public.anon_prayer_guard();

-- Уже сохранённые анонимные молитвы: стереть имя и ник (выполняется один раз, повторный запуск ничего не меняет).
update public.prayers set who = 'Аноним', nick = null where anon and (who is distinct from 'Аноним' or nick is not null);
