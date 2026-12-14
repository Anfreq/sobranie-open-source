-- Откат 029: убрать решения, ограничения и серверное заполнение жалоб. Данные жалоб остаются (колонки не удаляются).
drop trigger if exists no_suspended on public.prayers; drop trigger if exists no_suspended on public.posts;
drop trigger if exists no_suspended on public.messages; drop trigger if exists no_suspended on public.meets;
drop function if exists public.no_suspended();
drop trigger if exists reports_fill on public.reports; drop function if exists public.reports_fill();
drop function if exists public.mod_decide_report(bigint, text, text); drop function if exists public.mod_unsuspend(uuid, text);
drop function if exists public.report_target(text, text);
drop table if exists public.user_sanctions;
drop index if exists public.reports_open_once;
drop policy if exists rep_del on public.reports; create policy rep_del on public.reports for delete using (public.is_mod('reports'));
