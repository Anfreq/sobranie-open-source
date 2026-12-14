-- Откат 030: убирает функции и таблицу отчётов об ошибках (данные отчётов будут удалены).
begin;
drop function if exists public.mod_close_bug(bigint, text);
drop function if exists public.submit_bug_report(text, jsonb);
drop table if exists public.bug_reports;
drop function if exists public.scrub_text(text);
commit;
