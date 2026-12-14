-- 009: каталог существующих церквей (открытые данные). Начинаем с Германии, структура готова для других стран.
-- Источник: OpenStreetMap (© участники OpenStreetMap, лицензия ODbL 1.0) — через Overpass API, без Google.
-- Данные НЕ выдумываются: пустые поля остаются пустыми. Клиенты только читают; писать может только сервер.

create extension if not exists http with schema extensions;
create extension if not exists pg_cron;

create table if not exists public.church_catalog(
  id bigserial primary key,
  src text not null default 'osm',                 -- источник: osm, kiel_opendata, …
  src_id text not null,                            -- node/123, way/456
  name text not null,
  denomination text, religion text default 'christian',
  lat double precision not null, lng double precision not null,
  street text, housenumber text, postcode text, city text, state text, country text not null default 'DE',
  phone text, website text, email text,
  opening_hours text,                              -- часы открытия здания (формат OSM)
  service_times text,                              -- время богослужений (формат OSM)
  wheelchair text, wikidata text,
  source text not null, license text not null, source_url text,
  claimed_church_id bigint references public.churches(id) on delete set null,   -- «Я представляю эту церковь» → подтверждённая страница
  dup_of bigint references public.church_catalog(id) on delete set null,       -- дубликат (скрыт)
  updated_at timestamptz not null default now(), imported_at timestamptz not null default now(),
  unique(src, src_id));
create index if not exists cc_lat_lng on public.church_catalog(lat, lng);
create index if not exists cc_denom on public.church_catalog(denomination);
create index if not exists cc_name on public.church_catalog(lower(name));

alter table public.church_catalog enable row level security;
drop policy if exists cc_read on public.church_catalog;
create policy cc_read on public.church_catalog for select using (dup_of is null);
revoke all on public.church_catalog from anon, authenticated;
grant select on public.church_catalog to anon, authenticated;

create table if not exists public.catalog_imports(id bigserial primary key, area text, src text, fetched int, saved int, skipped_unnamed int, ok boolean, error text, at timestamptz default now());
alter table public.catalog_imports enable row level security;   -- только для сервера (политик чтения нет)

-- ---------- импорт из OpenStreetMap по земле (ISO 3166-2, напр. DE-SH) ----------
create or replace function public.catalog_import_osm(area_iso text) returns int language plpgsql security definer set search_path = public, extensions as $$
declare q text; r extensions.http_response; j jsonb; n_all int := 0; n_un int := 0; n_ok int := 0;
begin
  q := '[out:json][timeout:280];area["ISO3166-2"="' || area_iso || '"]["admin_level"="4"]->.a;'
    || 'nwr["amenity"="place_of_worship"]["religion"="christian"](area.a);out center tags;';
  perform extensions.http_set_curlopt('CURLOPT_TIMEOUT', '300');
  select * into r from extensions.http(('POST', 'https://overpass-api.de/api/interpreter',
      array[extensions.http_header('User-Agent', 'Sobranie-church-catalog/1.0 (non-commercial Christian app; Kiel)')],
      'application/x-www-form-urlencoded', 'data=' || extensions.urlencode(q))::extensions.http_request);
  if r.status <> 200 then
    insert into catalog_imports(area, src, ok, error) values (area_iso, 'osm', false, 'HTTP ' || r.status || ': ' || left(r.content, 300));
    return -1;
  end if;
  j := r.content::jsonb;
  select count(*), count(*) filter (where coalesce(e->'tags'->>'name', '') = '') into n_all, n_un from jsonb_array_elements(j->'elements') e;
  with els as (
    select e, e->'tags' t from jsonb_array_elements(j->'elements') e where coalesce(e->'tags'->>'name', '') <> ''
  ), up as (
    insert into church_catalog as c (src, src_id, name, denomination, lat, lng, street, housenumber, postcode, city, state, country,
        phone, website, email, opening_hours, service_times, wheelchair, wikidata, source, license, source_url, updated_at)
    select 'osm', (e->>'type') || '/' || (e->>'id'), t->>'name', nullif(t->>'denomination', ''),
        coalesce((e->>'lat')::float8, (e->'center'->>'lat')::float8), coalesce((e->>'lon')::float8, (e->'center'->>'lon')::float8),
        t->>'addr:street', t->>'addr:housenumber', t->>'addr:postcode', coalesce(t->>'addr:city', t->>'addr:place'), area_iso, 'DE',
        coalesce(t->>'contact:phone', t->>'phone'), coalesce(t->>'contact:website', t->>'website'), coalesce(t->>'contact:email', t->>'email'),
        t->>'opening_hours', t->>'service_times', t->>'wheelchair', t->>'wikidata',
        'OpenStreetMap', 'ODbL 1.0 — © участники OpenStreetMap', 'https://www.openstreetmap.org/' || (e->>'type') || '/' || (e->>'id'), now()
    from els where coalesce((e->>'lat')::float8, (e->'center'->>'lat')::float8) is not null
    on conflict (src, src_id) do update set name = excluded.name, denomination = excluded.denomination, lat = excluded.lat, lng = excluded.lng,
        street = excluded.street, housenumber = excluded.housenumber, postcode = excluded.postcode, city = excluded.city, state = excluded.state,
        phone = excluded.phone, website = excluded.website, email = excluded.email, opening_hours = excluded.opening_hours,
        service_times = excluded.service_times, wheelchair = excluded.wheelchair, wikidata = excluded.wikidata, source_url = excluded.source_url, updated_at = now()
    returning 1)
  select count(*) into n_ok from up;
  insert into catalog_imports(area, src, fetched, saved, skipped_unnamed, ok) values (area_iso, 'osm', n_all, n_ok, n_un, true);
  return n_ok;
end $$;
revoke all on function public.catalog_import_osm(text) from public, anon, authenticated;

-- дубликаты: одно и то же здание как точка и как контур (то же имя в пределах ~70 м) — оставляем запись с бо́льшим числом сведений
create or replace function public.catalog_dedupe() returns int language plpgsql security definer set search_path = public as $$
declare n int;
begin
  update church_catalog set dup_of = null where dup_of is not null;
  with s as (select id, lower(name) nm, lat, lng,
      (case when street is not null then 1 else 0 end + case when phone is not null then 1 else 0 end + case when website is not null then 1 else 0 end
       + case when service_times is not null then 2 else 0 end + case when opening_hours is not null then 2 else 0 end) score from church_catalog),
  pairs as (select a.id loser, (select b.id from s b where b.nm = a.nm and b.id <> a.id and abs(b.lat - a.lat) < 0.0007 and abs(b.lng - a.lng) < 0.0011
               and (b.score > a.score or (b.score = a.score and b.id < a.id)) order by b.score desc, b.id limit 1) winner from s a)
  update church_catalog c set dup_of = p.winner from pairs p where c.id = p.loser and p.winner is not null;
  get diagnostics n = row_count; return n;
end $$;
revoke all on function public.catalog_dedupe() from public, anon, authenticated;

create or replace function public.catalog_refresh_de() returns text language plpgsql security definer set search_path = public as $$
declare a text; n int; out text := '';
begin
  foreach a in array array['DE-SH','DE-HH','DE-HB','DE-NI','DE-MV','DE-BE','DE-BB','DE-ST','DE-SN','DE-TH','DE-HE','DE-NW','DE-RP','DE-SL','DE-BW','DE-BY'] loop
    begin n := catalog_import_osm(a); exception when others then n := -2; insert into catalog_imports(area, src, ok, error) values (a, 'osm', false, sqlerrm); end;
    out := out || a || ':' || n || ' ';
    perform pg_sleep(5);   -- бережно к Overpass
  end loop;
  perform catalog_dedupe();
  return out;
end $$;
revoke all on function public.catalog_refresh_de() from public, anon, authenticated;

-- ---------- чтение для приложения ----------
-- метки в видимой области карты (только нужная область, максимум lim)
create or replace function public.catalog_bbox(lat1 float8, lng1 float8, lat2 float8, lng2 float8, lim int default 400)
returns table(id bigint, name text, denomination text, lat float8, lng float8, city text, opening_hours text, service_times text, claimed bigint)
language sql stable security invoker set search_path = public as $$
  select id, name, denomination, lat, lng, city, opening_hours, service_times, claimed_church_id from church_catalog
  where dup_of is null and lat between least(lat1, lat2) and greatest(lat1, lat2) and lng between least(lng1, lng2) and greatest(lng1, lng2)
  order by (opening_hours is not null or service_times is not null) desc, id limit least(greatest(lim, 1), 800) $$;

-- группы меток при отдалении карты
create or replace function public.catalog_grid(lat1 float8, lng1 float8, lat2 float8, lng2 float8, cell float8)
returns table(lat float8, lng float8, n bigint) language sql stable security invoker set search_path = public as $$
  select avg(lat), avg(lng), count(*) from church_catalog
  where dup_of is null and lat between least(lat1, lat2) and greatest(lat1, lat2) and lng between least(lng1, lng2) and greatest(lng1, lng2)
  group by floor(lat / greatest(cell, 0.005)), floor(lng / greatest(cell, 0.005)) limit 600 $$;

-- ближайшие церкви: радиус, конфессия
create or replace function public.catalog_near(plat float8, plng float8, radius_km float8 default 10, denom text default null, lim int default 60)
returns table(id bigint, name text, denomination text, lat float8, lng float8, street text, housenumber text, postcode text, city text,
              opening_hours text, service_times text, claimed bigint, km float8)
language sql stable security invoker set search_path = public as $$
  select * from (
    select id, name, denomination, lat, lng, street, housenumber, postcode, city, opening_hours, service_times, claimed_church_id,
      6371 * 2 * asin(sqrt(power(sin(radians(lat - plat) / 2), 2) + cos(radians(plat)) * cos(radians(lat)) * power(sin(radians(lng - plng) / 2), 2))) km
    from church_catalog
    where dup_of is null and lat between plat - radius_km / 111.0 and plat + radius_km / 111.0
      and lng between plng - radius_km / (111.0 * greatest(cos(radians(plat)), 0.2)) and plng + radius_km / (111.0 * greatest(cos(radians(plat)), 0.2))
      and (denom is null or denomination = any(string_to_array(denom, ',')))) x
  where km <= radius_km order by km limit least(greatest(lim, 1), 300) $$;

grant execute on function public.catalog_bbox(float8, float8, float8, float8, int), public.catalog_grid(float8, float8, float8, float8, float8),
  public.catalog_near(float8, float8, float8, text, int) to anon, authenticated;

-- «Я представляю эту церковь»: заявка на подтверждение связывается с записью каталога — без создания дубликата
alter table public.church_verifications add column if not exists catalog_id bigint references public.church_catalog(id) on delete set null;

-- ежемесячное обновление каталога (1-го числа, 03:17)
select cron.unschedule(jobid) from cron.job where jobname = 'church-catalog-refresh';
select cron.schedule('church-catalog-refresh', '17 3 1 * *', $$select public.catalog_refresh_de()$$);

-- «Я представляю эту церковь»: создать (или открыть) страницу церкви из записи каталога, не создавая дубликат.
-- Страница НЕ становится подтверждённой автоматически — дальше обычная проверка документов (church_verifications).
create or replace function public.catalog_claim(cat bigint) returns bigint language plpgsql security definer set search_path = public as $$
declare c church_catalog; cid bigint;
begin
  if not public.is_real() then raise exception 'Нужен вход по почте'; end if;
  select * into c from church_catalog where id = cat and dup_of is null for update;
  if c.id is null then raise exception 'Церковь не найдена в каталоге'; end if;
  if c.claimed_church_id is not null then return c.claimed_church_id; end if;
  insert into churches(name, denomination, addr, lat, lng, created_by, contacts)
    values (left(c.name, 100), c.denomination, nullif(concat_ws(', ', nullif(concat_ws(' ', c.street, c.housenumber), ''), nullif(concat_ws(' ', c.postcode, c.city), '')), ''),
            c.lat, c.lng, auth.uid(), jsonb_strip_nulls(jsonb_build_object('phone', c.phone, 'site', c.website, 'email', c.email)))
    returning id into cid;
  update church_catalog set claimed_church_id = cid where id = cat;
  return cid;
end $$;
revoke all on function public.catalog_claim(bigint) from public, anon;
grant execute on function public.catalog_claim(bigint) to authenticated;
