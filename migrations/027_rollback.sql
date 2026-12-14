-- Откат 027: удалить общий счётчик запросов кодов. Функция auth-otp при этом переходит
-- на запасной счётчик в памяти экземпляра (защита слабее, но вход работает).
do $$ begin
  if exists (select 1 from pg_extension where extname = 'pg_cron') then
    -- динамически: без pg_cron таблицы cron.job нет, и статическая ссылка ломает разбор
    execute 'select cron.unschedule(jobid) from cron.job where jobname = ''otp-rate-cleanup''';
  end if;
end $$;
drop function if exists public.otp_rate_hit(text, int, int);
drop function if exists public.otp_rate_peek(text);
drop function if exists public.otp_rate_cleanup();
drop table if exists sob_private.otp_rate;
