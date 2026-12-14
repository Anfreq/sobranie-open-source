-- 010: каталог и подтверждённые церкви
-- • У импортированных церквей нет кнопки «Я представляю» — catalog_claim больше не доступен пользователям.
-- • Служитель регистрирует церковь через «Добавить церковь»; если она есть в каталоге, страница ссылается на запись каталога (catalog_id).
--   Связь с каталогом (claimed_church_id) появляется только ПОСЛЕ одобрения проверки полномочий — без дубликатов.
-- • Публичные служебные контакты (пасторы, диаконы, священники) из официальных сайтов — отдельная таблица с источником и датой проверки.
--   Автообновление каталога из OpenStreetMap эти данные и данные подтверждённых страниц не трогает.

revoke execute on function public.catalog_claim(bigint) from public, anon, authenticated;

alter table public.churches add column if not exists catalog_id bigint references public.church_catalog(id) on delete set null;
create unique index if not exists churches_catalog_uq on public.churches(catalog_id) where catalog_id is not null;

-- catalog_id задаётся при создании страницы; потом менять может только модератор
create or replace function public.guard_church_catalog() returns trigger language plpgsql security definer set search_path = public as $$
begin
  if tg_op = 'UPDATE' and new.catalog_id is distinct from old.catalog_id and not (public.is_creator() or public.is_mod('churches')) then
    raise exception 'Связь с каталогом меняет только модератор';
  end if;
  if new.catalog_id is not null and exists(select 1 from church_catalog where id = new.catalog_id and claimed_church_id is not null and claimed_church_id <> new.id) then
    raise exception 'Эта церковь уже подтверждена другим служителем. Попроси её администратора добавить тебя';
  end if;
  return new;
end $$;
drop trigger if exists church_catalog_guard on public.churches;
create trigger church_catalog_guard before insert or update of catalog_id on public.churches for each row execute function public.guard_church_catalog();

-- после одобрения проверки: связать запись каталога со страницей; при отзыве — развязать
create or replace function public.on_church_verified() returns trigger language plpgsql security definer set search_path = public as $$
begin
  if new.verified and not coalesce(old.verified, false) and new.catalog_id is not null then
    update church_catalog set claimed_church_id = new.id where id = new.catalog_id and (claimed_church_id is null or claimed_church_id = new.id);
  elsif not new.verified and coalesce(old.verified, false) then
    update church_catalog set claimed_church_id = null where claimed_church_id = new.id;
  end if;
  return new;
end $$;
drop trigger if exists church_verified_link on public.churches;
create trigger church_verified_link after update of verified on public.churches for each row execute function public.on_church_verified();

-- на карте подтверждённая церковь показывается своей страницей, а не меткой каталога (без двойных меток)
create or replace function public.catalog_bbox(lat1 float8, lng1 float8, lat2 float8, lng2 float8, lim int default 400)
returns table(id bigint, name text, denomination text, lat float8, lng float8, city text, opening_hours text, service_times text, claimed bigint)
language sql stable security invoker set search_path = public as $$
  select id, name, denomination, lat, lng, city, opening_hours, service_times, claimed_church_id from church_catalog
  where dup_of is null and claimed_church_id is null
    and lat between least(lat1, lat2) and greatest(lat1, lat2) and lng between least(lng1, lng2) and greatest(lng1, lng2)
  order by (opening_hours is not null or service_times is not null) desc, id limit least(greatest(lim, 1), 800) $$;

-- публичные служебные контакты из официальных источников (не выдумываем: только с источником и датой проверки)
create table if not exists public.church_public_contacts(
  id bigserial primary key,
  catalog_id bigint not null references public.church_catalog(id) on delete cascade,
  name text not null, role text not null,            -- «Пастор», «Пфаррер», «Диакон», «Священник», «Пастор-референт» …
  email text, phone text,                            -- только служебные контакты, опубликованные церковью
  source_url text not null, checked_on date not null,
  created_at timestamptz not null default now());
create index if not exists cpc_catalog on public.church_public_contacts(catalog_id);
alter table public.church_public_contacts enable row level security;
drop policy if exists cpc_read on public.church_public_contacts;
create policy cpc_read on public.church_public_contacts for select using (true);
revoke all on public.church_public_contacts from anon, authenticated;
grant select on public.church_public_contacts to anon, authenticated;
