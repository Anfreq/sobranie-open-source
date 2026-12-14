-- 011: импорт каталога устойчив к перегрузке Overpass — запасные зеркала и повтор неудавшихся земель
create or replace function public.catalog_import_osm(area_iso text) returns int language plpgsql security definer set search_path = public, extensions as $$
declare q text; r extensions.http_response; j jsonb; n_all int := 0; n_un int := 0; n_ok int := 0; srv text; last_err text := '';
begin
  q := '[out:json][timeout:280];area["ISO3166-2"="' || area_iso || '"]["admin_level"="4"]->.a;'
    || 'nwr["amenity"="place_of_worship"]["religion"="christian"](area.a);out center tags;';
  perform extensions.http_set_curlopt('CURLOPT_TIMEOUT', '300');
  foreach srv in array array['https://overpass-api.de/api/interpreter','https://overpass.kumi.systems/api/interpreter','https://overpass.private.coffee/api/interpreter'] loop
    begin
      select * into r from extensions.http(('POST', srv,
          array[extensions.http_header('User-Agent', 'Sobranie-church-catalog/1.0 (non-commercial Christian app; Kiel)')],
          'application/x-www-form-urlencoded', 'data=' || extensions.urlencode(q))::extensions.http_request);
      exit when r.status = 200 and left(ltrim(r.content), 1) = '{';
      last_err := srv || ' HTTP ' || r.status || ': ' || left(r.content, 120);
    exception when others then last_err := srv || ': ' || sqlerrm; r := null;
    end;
    perform pg_sleep(3);
  end loop;
  if r is null or r.status <> 200 or left(ltrim(r.content), 1) <> '{' then
    insert into catalog_imports(area, src, ok, error) values (area_iso, 'osm', false, left(last_err, 300));
    return -1;
  end if;
  j := r.content::jsonb;
  select count(*), count(*) filter (where coalesce(e->'tags'->>'name', '') = '') into n_all, n_un from jsonb_array_elements(j->'elements') e;
  with els as (select e, e->'tags' t from jsonb_array_elements(j->'elements') e where coalesce(e->'tags'->>'name', '') <> ''),
  up as (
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

-- повторить одну землю, у которой последняя попытка не удалась (по одной за запуск — чтобы уложиться в лимит времени)
create or replace function public.catalog_retry_failed() returns text language plpgsql security definer set search_path = public as $$
declare a text;
begin
  select area into a from (select distinct on (area) area, ok from catalog_imports order by area, id desc) x where not ok limit 1;
  if a is null then return 'nothing to retry'; end if;
  return a || ':' || catalog_import_osm(a);
end $$;
revoke all on function public.catalog_retry_failed() from public, anon, authenticated;
