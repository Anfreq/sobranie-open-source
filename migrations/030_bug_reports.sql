-- Проверка порядка: без предыдущей миграции 029 эта не применяется (ничего не меняется).
do $guard$ begin
  if to_regclass('public.user_sanctions') is null then raise exception 'ТРЕБУЕТСЯ МИГРАЦИЯ 029: сначала примените её (порядок 026 → 027 → 028 → 029 → 030 → 031)'; end if;
end $guard$;

-- 030: «Сообщить об ошибке» — отчёты с безопасной диагностикой.
-- Принцип: сервер НЕ доверяет клиенту. Текст и диагностика очищаются в базе (почты, токены, ключи, ссылки, координаты,
-- телефоны, пароли), в диагностику попадают только разрешённые поля, отчёты пишутся только функцией (прямая запись закрыта),
-- лимит 5 отчётов в час на человека. Читают автор, модератор жалоб и создатель. Удаление аккаунта (028) убирает отчёты автора (каскад).
-- Откат: 030_rollback.sql. Только sobranie-test, после согласия Антона.
begin;

create or replace function public.scrub_text(t text) returns text language sql immutable set search_path = '' as
$$ select regexp_replace(regexp_replace(regexp_replace(regexp_replace(regexp_replace(regexp_replace(regexp_replace(coalesce(t, ''),
     '[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}', '[почта]', 'g'),
     'eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}', '[токен]', 'g'),
     '\y(gsk|sk|sb|ghp|gho|ghs|xoxb|AKIA)[-_][A-Za-z0-9_-]{8,}', '[ключ]', 'g'),
     'https?://\S+', '[ссылка]', 'g'),
     '-?\d{1,3}\.\d{4,}', '[координаты]', 'g'),
     '\+?\d[\d\s().-]{7,}\d', '[номер]', 'g'),
     '(пароль|password|passwd)\s*[:=]?\s*\S+|(токен|token|secret|pwd|pass)\s*[:=]\s*\S+', '[скрыто]', 'gi') $$;
revoke execute on function public.scrub_text(text) from public, anon;
grant execute on function public.scrub_text(text) to authenticated;

create table if not exists public.bug_reports(
  id bigint generated always as identity primary key,
  uid uuid references auth.users on delete cascade,
  text text not null check (char_length(text) between 5 and 2000),
  diag jsonb not null default '{}'::jsonb,
  status text not null default 'open' check (status in ('open', 'done')),
  handled_by uuid references auth.users on delete set null,
  handled_at timestamptz,
  resolution text,
  created_at timestamptz not null default now());
create index if not exists bug_reports_uid_time on public.bug_reports(uid, created_at desc);
alter table public.bug_reports enable row level security;
drop policy if exists bug_read on public.bug_reports;
create policy bug_read on public.bug_reports for select to authenticated
  using (uid = auth.uid() or public.is_creator() or public.is_mod('reports'));
revoke all on table public.bug_reports from public, anon, authenticated;
grant select on public.bug_reports to authenticated;

create or replace function public.submit_bug_report(p_text text, p_diag jsonb default null) returns bigint
language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); t text; d jsonb := '{}'::jsonb; n int; el text; arr jsonb := '[]'::jsonb; v text; nid bigint;
begin
  if me is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  t := trim(coalesce(p_text, ''));
  if char_length(t) < 5 or char_length(t) > 2000 then raise exception 'bad text' using errcode = '22023'; end if;
  select count(*) into n from public.bug_reports where uid = me and created_at > now() - interval '1 hour';
  if n >= 5 then raise exception 'rate limit' using errcode = '54000'; end if;
  if jsonb_typeof(p_diag) = 'object' then
    -- только разрешённые поля, строгие форматы и длины
    v := p_diag->>'build';    if jsonb_typeof(p_diag->'build') = 'string' then d := d || jsonb_build_object('build', left(public.scrub_text(v), 40)); end if;
    v := p_diag->>'platform'; if v in ('ios', 'android', 'desktop', 'other') then d := d || jsonb_build_object('platform', v); end if;
    v := p_diag->>'display';  if v in ('browser', 'standalone') then d := d || jsonb_build_object('display', v); end if;
    v := p_diag->>'viewport'; if jsonb_typeof(p_diag->'viewport') = 'string' and v ~ '^\d{2,4}x\d{2,4}$' then d := d || jsonb_build_object('viewport', v); end if;
    v := p_diag->>'lang';     if jsonb_typeof(p_diag->'lang') = 'string' and v ~ '^[a-z]{2,3}(-[A-Za-z]{2,4})?$' then d := d || jsonb_build_object('lang', v); end if;
    if jsonb_typeof(p_diag->'online') = 'boolean' then d := d || jsonb_build_object('online', (p_diag->'online')::boolean); end if;
    if jsonb_typeof(p_diag->'errors') = 'array' then
      for el in select jsonb_array_elements_text(p_diag->'errors') limit 3 loop
        arr := arr || to_jsonb(left(public.scrub_text(el), 200));
      end loop;
      if jsonb_array_length(arr) > 0 then d := d || jsonb_build_object('errors', arr); end if;
    end if;
  end if;
  insert into public.bug_reports(uid, text, diag) values (me, left(public.scrub_text(t), 2000), d) returning id into nid;
  return nid;
end $$;
revoke execute on function public.submit_bug_report(text, jsonb) from public, anon;
grant execute on function public.submit_bug_report(text, jsonb) to authenticated;

create or replace function public.mod_close_bug(bid bigint, rs text default null) returns void
language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid();
begin
  if me is null or not (public.is_creator() or public.is_mod('reports')) then raise exception 'not allowed' using errcode = '42501'; end if;
  update public.bug_reports set status = 'done', handled_by = me, handled_at = now(), resolution = left(public.scrub_text(rs), 500)
   where id = bid and status = 'open';
  if not found then raise exception 'not found or already closed' using errcode = 'P0002'; end if;
  perform public.mod_log('bug_done', 'bug', bid::text, left(coalesce(rs, ''), 500));
end $$;
revoke execute on function public.mod_close_bug(bigint, text) from public, anon;
grant execute on function public.mod_close_bug(bigint, text) to authenticated;

commit;
