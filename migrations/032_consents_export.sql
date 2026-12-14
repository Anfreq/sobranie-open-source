-- Проверка порядка: без 031 эта миграция не применяется (ничего не меняется).
do $guard$ begin
  if to_regprocedure('sob_private.retention_cleanup()') is null then raise exception 'ТРЕБУЕТСЯ МИГРАЦИЯ 031: сначала примените её (см. docs/LAPTOP_MIGRATIONS_026_031.md)'; end if;
end $guard$;

-- 032: возраст 16+, явное согласие на обработку религиозных данных (с отзывом), экспорт персональных данных.
-- Только sobranie-test, после 026–031. Откат: 032_rollback.sql. Рабочую базу не трогать.
--
-- 1. public.user_consents: одна строка на пользователя. age16_at — декларация «мне исполнилось 16» (сервер возраст
--    проверить не может, фиксирует заявление и время). religious_at — явное согласие по ст. 9(2)(a) GDPR на данные,
--    раскрывающие религиозные убеждения (молитвы, публикации, церковь, собрания). religious_withdrawn_at — отзыв.
--    Писать в таблицу напрямую нельзя: только функции record_consent и withdraw_religious_consent.
-- 2. Триггер consent_required: без действующего согласия нельзя ПУБЛИКОВАТЬ религиозное содержимое (молитвы, посты,
--    поддержку, викторины, собрания, заявки, сообщения). Читать и пользоваться картой можно. Старые аккаунты (созданные
--    до применения миграции) не блокируются, пока не отозвали согласие: приложение при входе просит их дать согласие.
-- 3. withdraw_religious_consent(erase): отзыв так же прост, как согласие; по умолчанию стирает религиозное содержимое
--    пользователя (молитвы, посты, викторины, собрания, заявки, членство в ячейках, подписки на церкви, поля профиля).
--    Личные сообщения в чатах других людей НЕ стираются (они часть переписки других); их удаляют вместе с аккаунтом.
-- 4. export_my_data(): право на доступ и переносимость (ст. 15, 20 GDPR) — JSON со всем, что принадлежит пользователю.
--    Список таблиц — явный (не «всё, что ссылается на пользователя»), чтобы не выдать чужие данные; тест
--    db_032 падает, если появится таблица со ссылкой на auth.users, не отнесённая ни к экспорту, ни к исключениям.
--    Не чаще раза в минуту.

create schema if not exists sob_private;

create table if not exists public.user_consents(
  uid uuid primary key references auth.users on delete cascade,
  age16_at timestamptz,
  religious_at timestamptz,
  religious_withdrawn_at timestamptz,
  version text not null default '2026-12-14',
  updated_at timestamptz not null default now());
alter table public.user_consents enable row level security;
drop policy if exists uc_read on public.user_consents;
create policy uc_read on public.user_consents for select using (uid = auth.uid());
revoke all on public.user_consents from public, anon;
grant select on public.user_consents to authenticated;
revoke insert, update, delete on public.user_consents from authenticated;

-- момент применения миграции: аккаунты, созданные ДО него, считаются «старыми» (без блокировки)
create table if not exists sob_private.consent_cutover(id int primary key default 1 check (id = 1), at timestamptz not null default now());
insert into sob_private.consent_cutover default values on conflict do nothing;
revoke all on sob_private.consent_cutover from public, anon, authenticated;

create or replace function public.record_consent(age16 boolean, religious boolean, ver text default '2026-12-14') returns void
language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid();
begin
  if me is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  if age16 is not true then raise exception 'age16_required' using errcode = '22023'; end if;
  insert into public.user_consents(uid, age16_at, religious_at, religious_withdrawn_at, version, updated_at)
  values (me, now(), case when religious is true then now() end, null, left(coalesce(ver, '2026-12-14'), 20), now())
  on conflict (uid) do update set
    age16_at = coalesce(public.user_consents.age16_at, now()),
    religious_at = case when religious is true then now() else public.user_consents.religious_at end,
    religious_withdrawn_at = case when religious is true then null else public.user_consents.religious_withdrawn_at end,
    version = excluded.version, updated_at = now();
end $$;
revoke all on function public.record_consent(boolean, boolean, text) from public, anon;
grant execute on function public.record_consent(boolean, boolean, text) to authenticated;

create or replace function public.withdraw_religious_consent(erase boolean default true) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); n int := 0; k int;
begin
  if me is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  insert into public.user_consents(uid, religious_withdrawn_at, updated_at) values (me, now(), now())
  on conflict (uid) do update set religious_withdrawn_at = now(), updated_at = now();
  if coalesce(erase, true) then
    delete from public.prayer_hits where uid = me;                    get diagnostics k = row_count; n := n + k;
    delete from public.prayer_support where uid = me;                 get diagnostics k = row_count; n := n + k;
    delete from public.prayers where uid = me;                        get diagnostics k = row_count; n := n + k;
    delete from public.posts where uid = me;                          get diagnostics k = row_count; n := n + k;
    delete from public.post_done where uid = me;                      get diagnostics k = row_count; n := n + k;
    delete from public.quiz_results where uid = me;                   get diagnostics k = row_count; n := n + k;
    delete from public.quizzes where uid = me;                        get diagnostics k = row_count; n := n + k;
    delete from public.meet_reqs where uid = me;                      get diagnostics k = row_count; n := n + k;
    delete from public.meets where uid = me;                          get diagnostics k = row_count; n := n + k;
    delete from public.meet_series where uid = me;                    get diagnostics k = row_count; n := n + k;
    delete from public.cell_members where uid = me;                   get diagnostics k = row_count; n := n + k;
    delete from public.church_follows where uid = me;                get diagnostics k = row_count; n := n + k;
    update public.profiles set church = null, verse = null, vref = null, mins = '[]', updated_at = now() where uid = me;
  end if;
  return jsonb_build_object('withdrawn', true, 'erased', coalesce(erase, true), 'rows', n);
end $$;
revoke all on function public.withdraw_religious_consent(boolean) from public, anon;
grant execute on function public.withdraw_religious_consent(boolean) to authenticated;

create or replace function sob_private.consent_required() returns trigger
language plpgsql security definer set search_path = '' as $$
declare u uuid := coalesce(new.uid, auth.uid()); c public.user_consents; made timestamptz;
begin
  if u is null then return new; end if;
  select * into c from public.user_consents where uid = u;
  if found then
    if c.religious_withdrawn_at is not null and (c.religious_at is null or c.religious_withdrawn_at >= c.religious_at) then
      raise exception 'consent_required' using errcode = '42501';
    end if;
    if c.religious_at is not null then return new; end if;
  end if;
  -- строки нет (или согласия не давали): старые аккаунты проходят, новые — нет
  select x.created_at into made from auth.users x where x.id = u;
  if made is not null and made >= (select at from sob_private.consent_cutover where id = 1) then
    raise exception 'consent_required' using errcode = '42501';
  end if;
  return new;
end $$;
revoke all on function sob_private.consent_required() from public, anon, authenticated;

do $$ declare t text; begin
  foreach t in array array['prayers','posts','prayer_support','quizzes','meets','meet_reqs','messages'] loop
    execute format('drop trigger if exists consent_required on public.%I', t);
    execute format('create trigger consent_required before insert on public.%I for each row execute function sob_private.consent_required()', t);
  end loop;
end $$;

-- ===== экспорт =====
create table if not exists sob_private.export_rate(uid uuid primary key references auth.users on delete cascade, at timestamptz not null default now());
revoke all on sob_private.export_rate from public, anon, authenticated;

create or replace function public.export_my_data() returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  me uuid := auth.uid(); out jsonb := '{}'::jsonb; r record; v jsonb; last_at timestamptz;
  spec text[][] := array[
    ['profiles','uid'],['user_consents','uid'],['prayers','uid'],['prayer_hits','uid'],['prayer_support','uid'],
    ['posts','uid'],['post_done','uid'],['messages','uid'],['chat_members','uid'],['meets','uid'],['meet_series','uid'],
    ['meet_reqs','uid'],['meet_invites','uid'],['follows','follower'],['church_follows','uid'],['cells','leader'],
    ['cell_members','uid'],['notifications','uid'],['quizzes','uid'],['quiz_results','uid'],['blocks','uid'],
    ['reports','uid'],['bug_reports','uid'],['role_verifications','uid'],['church_verifications','applicant'],
    ['pro_entitlements','uid'],['user_sanctions','uid'],['churches','created_by'],['church_staff','uid'],
    ['app_moderators','uid'],['app_admins','uid'],['push_subscriptions','uid']];
  i int;
begin
  if me is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  select at into last_at from sob_private.export_rate where uid = me;
  if last_at is not null and last_at > now() - interval '1 minute' then raise exception 'rate_limited' using errcode = '54000'; end if;
  insert into sob_private.export_rate(uid, at) values (me, now()) on conflict (uid) do update set at = now();
  for i in 1 .. array_length(spec, 1) loop
    if to_regclass('public.' || spec[i][1]) is null then continue; end if;
    execute format('select coalesce(jsonb_agg(to_jsonb(t)), ''[]''::jsonb) from (select * from public.%I where %I = $1 limit 5000) t', spec[i][1], spec[i][2])
      into v using me;
    out := out || jsonb_build_object(spec[i][1], v);
  end loop;
  select jsonb_build_object('id', u.id, 'email', u.email, 'created_at', u.created_at)
    into v from auth.users u where u.id = me;
  return jsonb_build_object('format', 'sobranie-export-1', 'generated_at', now(), 'account', v, 'data', out,
    'note', 'Здесь только ваши данные. Чужие сообщения в общих чатах, подписчики и жалобы других людей не включены.');
end $$;
revoke all on function public.export_my_data() from public, anon;
grant execute on function public.export_my_data() to authenticated;
