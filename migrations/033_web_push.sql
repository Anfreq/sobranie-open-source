-- Проверка порядка: без 032 эта миграция не применяется.
do $guard$ begin
  if to_regprocedure('public.export_my_data()') is null then raise exception 'ТРЕБУЕТСЯ МИГРАЦИЯ 032: сначала примените её (см. docs/LAPTOP_MIGRATIONS_026_033.md)'; end if;
end $guard$;

-- 033: настоящие push-уведомления (Web Push, VAPID). Только sobranie-test, после 026–032. Откат: 033_rollback.sql. Рабочую базу не трогать.
-- Принципы:
--  * добровольно: подписка создаётся только по нажатию пользователя и снимается им же (или при выходе/удалении аккаунта);
--  * в push НЕТ содержимого: сервер шлёт пустой сигнал, приложение показывает общий текст «Есть новости»; текст уведомления
--    остаётся внутри приложения (таблица notifications, RLS как раньше). Так сведения о вере не попадают к Google/Apple/Mozilla;
--  * ключи подписки (p256dh, auth) и адрес не читаются клиентом после записи; писать можно только через функции;
--  * адрес подписки проверяется по списку настоящих push-служб (защита от подмены адресов); не больше 5 устройств на человека;
--  * религиозные категории (собрания, ячейки) не отправляются тем, кто отозвал согласие на религиозные данные (032).

create schema if not exists sob_private;

create table if not exists public.push_subscriptions(
  id bigint generated always as identity primary key,
  uid uuid not null default auth.uid() references auth.users on delete cascade,
  endpoint text not null unique check (char_length(endpoint) between 30 and 700 and endpoint ~ '^https://'),
  p256dh text not null check (char_length(p256dh) between 20 and 200),
  auth text not null check (char_length(auth) between 8 and 100),
  ua_class text not null default 'other' check (ua_class in ('android','ios','desktop','other')),
  cats text[] not null default array['meets','cells','social','verification','moderation'],
  created_at timestamptz not null default now(),
  last_ok_at timestamptz,
  fails int not null default 0);
create index if not exists push_subs_uid on public.push_subscriptions(uid);
alter table public.push_subscriptions enable row level security;
drop policy if exists ps_read on public.push_subscriptions;
create policy ps_read on public.push_subscriptions for select using (uid = auth.uid());
revoke all on public.push_subscriptions from anon, authenticated;
grant select(id, uid, ua_class, cats, created_at) on public.push_subscriptions to authenticated;   -- ключи и адрес клиенту не отдаются

create or replace function sob_private.push_endpoint_ok(e text) returns boolean language sql immutable set search_path = '' as
$$ select e ~ '^https://(fcm\.googleapis\.com|updates\.push\.services\.mozilla\.com|[a-z0-9.-]+\.push\.services\.mozilla\.com|web\.push\.apple\.com|[a-z0-9.-]+\.push\.apple\.com|[a-z0-9.-]+\.notify\.windows\.com)/[A-Za-z0-9._~:/?#@!$&''()*+,;=%-]+$' $$;

create or replace function public.push_subscribe(ep text, k text, a text, ua text default 'other', c text default null) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); cl text[]; sid bigint;
begin
  if me is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  if not sob_private.push_endpoint_ok(ep) then raise exception 'bad_endpoint' using errcode = '22023'; end if;
  cl := coalesce(string_to_array(nullif(c, ''), ','), array['meets','cells','social','verification','moderation']);
  if not cl <@ array['meets','cells','social','verification','moderation'] then raise exception 'bad_category' using errcode = '22023'; end if;
  insert into public.push_subscriptions(uid, endpoint, p256dh, auth, ua_class, cats)
    values (me, ep, k, a, case when ua in ('android','ios','desktop') then ua else 'other' end, cl)
    on conflict (endpoint) do update set uid = me, p256dh = excluded.p256dh, auth = excluded.auth, ua_class = excluded.ua_class, cats = excluded.cats, fails = 0
    returning id into sid;
  -- не больше 5 устройств: старые снимаются
  delete from public.push_subscriptions where uid = me and id not in (select id from public.push_subscriptions where uid = me order by created_at desc, id desc limit 5);
  return jsonb_build_object('id', sid);
end $$;

create or replace function public.push_unsubscribe(ep text) returns void language plpgsql security definer set search_path = '' as $$
begin
  if auth.uid() is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  delete from public.push_subscriptions where uid = auth.uid() and endpoint = ep;
end $$;

create or replace function public.push_unsubscribe_all() returns int language plpgsql security definer set search_path = '' as $$
declare n int;
begin
  if auth.uid() is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  delete from public.push_subscriptions where uid = auth.uid(); get diagnostics n = row_count; return n;
end $$;

create or replace function public.push_set_cats(ep text, c text) returns void language plpgsql security definer set search_path = '' as $$
declare cl text[] := coalesce(string_to_array(nullif(c, ''), ','), array[]::text[]);
begin
  if auth.uid() is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  if not cl <@ array['meets','cells','social','verification','moderation'] then raise exception 'bad_category' using errcode = '22023'; end if;
  update public.push_subscriptions set cats = cl where uid = auth.uid() and endpoint = ep;
end $$;

-- очередь сигналов: только «кому» и «какая категория», без текста
create table if not exists sob_private.push_outbox(
  id bigint generated always as identity primary key,
  uid uuid not null references auth.users on delete cascade,
  cat text not null, created_at timestamptz not null default now(),
  lease_until timestamptz, tries int not null default 0, sent_at timestamptz);
create index if not exists push_outbox_open on sob_private.push_outbox(created_at) where sent_at is null;

create or replace function sob_private.push_cat(kind text) returns text language sql immutable set search_path = '' as
$$ select case kind when 'meet_req' then 'meets' when 'meet_change' then 'meets' when 'cell' then 'cells' when 'follow' then 'social'
                    when 'verification' then 'verification' when 'moderation' then 'moderation' else null end $$;

create or replace function sob_private.push_enqueue() returns trigger language plpgsql security definer set search_path = '' as $$
declare cat text := sob_private.push_cat(new.kind); c record;
begin
  if cat is null then return new; end if;
  if not exists (select 1 from public.push_subscriptions s where s.uid = new.uid and cat = any (s.cats)) then return new; end if;
  select religious_at, religious_withdrawn_at into c from public.user_consents where uid = new.uid;
  if cat in ('meets','cells') and c.religious_withdrawn_at is not null and (c.religious_at is null or c.religious_withdrawn_at >= c.religious_at) then return new; end if;
  insert into sob_private.push_outbox(uid, cat) values (new.uid, cat);
  return new;
exception when others then return new;   -- сбой очереди не должен ломать создание уведомления
end $$;
drop trigger if exists push_enqueue on public.notifications;
create trigger push_enqueue after insert on public.notifications for each row execute function sob_private.push_enqueue();

-- ниже — только для серверной функции (service_role)
create or replace function public.push_claim(n int default 50) returns table(oid bigint, sid bigint, endpoint text, p256dh text, auth text)
language plpgsql security definer set search_path = '' as $$
begin
  delete from sob_private.push_outbox where (sent_at is not null and sent_at < now() - interval '1 day') or created_at < now() - interval '2 days' or tries >= 4;
  return query
  with c as (
    select o.id from sob_private.push_outbox o
     where o.sent_at is null and (o.lease_until is null or o.lease_until < now()) and o.tries < 4
     order by o.id limit greatest(1, least(n, 200)) for update skip locked),
  u as (update sob_private.push_outbox o set lease_until = now() + interval '2 minutes', tries = o.tries + 1 from c where o.id = c.id returning o.id, o.uid, o.cat)
  select u.id, s.id, s.endpoint, s.p256dh, s.auth
    from u join public.push_subscriptions s on s.uid = u.uid and u.cat = any (s.cats) and s.fails < 5;
end $$;

-- ok_sids: доставлено; gone_sids: служба ответила 404/410 (подписки больше нет) — удаляются; fail_sids: временный сбой;
-- done_oids: сигналы, которые считать обработанными
create or replace function public.push_report(done_oids bigint[], ok_sids bigint[], gone_sids bigint[], fail_sids bigint[]) returns void
language plpgsql security definer set search_path = '' as $$
begin
  update public.push_subscriptions set last_ok_at = now(), fails = 0 where id = any (coalesce(ok_sids, '{}'));
  delete from public.push_subscriptions where id = any (coalesce(gone_sids, '{}'));
  update public.push_subscriptions set fails = fails + 1 where id = any (coalesce(fail_sids, '{}'));
  update sob_private.push_outbox set sent_at = now() where id = any (coalesce(done_oids, '{}'));
end $$;

create or replace function public.push_stats() returns jsonb language sql security definer set search_path = '' as $$
  select jsonb_build_object('subscriptions', (select count(*) from public.push_subscriptions),
    'queued', (select count(*) from sob_private.push_outbox where sent_at is null),
    'sent_24h', (select count(*) from sob_private.push_outbox where sent_at > now() - interval '1 day')) $$;

revoke all on function public.push_subscribe(text, text, text, text, text), public.push_unsubscribe(text), public.push_unsubscribe_all(), public.push_set_cats(text, text) from public, anon;
grant execute on function public.push_subscribe(text, text, text, text, text), public.push_unsubscribe(text), public.push_unsubscribe_all(), public.push_set_cats(text, text) to authenticated;
revoke all on function public.push_claim(int), public.push_report(bigint[], bigint[], bigint[], bigint[]), public.push_stats() from public, anon, authenticated;
grant execute on function public.push_claim(int), public.push_report(bigint[], bigint[], bigint[], bigint[]), public.push_stats() to service_role;
revoke all on function sob_private.push_enqueue(), sob_private.push_cat(text), sob_private.push_endpoint_ok(text) from public, anon, authenticated;
revoke all on sob_private.push_outbox from public, anon, authenticated;
