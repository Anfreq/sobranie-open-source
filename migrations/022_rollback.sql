-- Откат 022: удаляет функцию поиска и таблицу кодов. Выполнять только в sobranie-test и только с согласия Антона.
-- Внимание: все незавершённые коды пропадут. Пользователям придётся запросить код заново.
drop function if exists public.auth_otp_lookup(text);
drop table if exists public.auth_otp;
