// Очистка файлов удалённых аккаунтов (очередь sob_private.storage_purge, миграция 031).
// Запускается планировщиком Netlify раз в час (работает только у опубликованной версии, у Deploy Preview планировщика нет)
// или вручную: SUPABASE_URL=… SUPABASE_SERVICE_ROLE_KEY=… node tools/purge_storage.mjs
// Ключ service_role — только в переменных окружения Netlify / в терминале владельца; в журнал ничего, кроме чисел, не пишется.
const BUCKETS = new Set(['evidence']);
const PATH_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\/[^\/\x00-\x1f]{1,200}$/;   // «uid/файл»

export async function run({ env, fetch, limit = 50 }) {
  const base = String(env.SUPABASE_URL || '').replace(/\/+$/, '');
  const key = env.SUPABASE_SERVICE_ROLE_KEY;
  if (!/^https:\/\/[a-z0-9-]+\.supabase\.co$/.test(base) || !key || key.length < 20) return { ok: false, error: 'config' };
  const h = { apikey: key, authorization: 'Bearer ' + key, 'content-type': 'application/json' };
  const rpc = async (name, body) => {
    const r = await fetch(base + '/rest/v1/rpc/' + name, { method: 'POST', headers: h, body: JSON.stringify(body) });
    if (!r.ok) throw new Error('rpc ' + name + ' ' + r.status);
    return r.status === 204 ? null : r.json();
  };
  let rows;
  try { rows = await rpc('purge_claim', { n: limit }); } catch (e) { return { ok: false, error: String(e.message).slice(0, 40) }; }
  rows = Array.isArray(rows) ? rows : [];
  const out = { ok: true, claimed: rows.length, done: 0, failed: 0 };
  const byBucket = new Map();
  for (const r of rows) {
    if (!BUCKETS.has(r.bucket) || !PATH_RE.test(String(r.path))) {   // чужой бакет или странный путь — не удаляем, считаем сбоем (после 12 попыток запись помечается dead)
      await rpc('purge_fail', { pid: r.id, err: 'bad path' }).catch(() => {}); out.failed++; continue;
    }
    if (!byBucket.has(r.bucket)) byBucket.set(r.bucket, []);
    byBucket.get(r.bucket).push(r);
  }
  for (const [bucket, list] of byBucket) {
    let err = null;
    try {
      const r = await fetch(base + '/storage/v1/object/' + bucket, { method: 'DELETE', headers: h, body: JSON.stringify({ prefixes: list.map(x => x.path) }) });
      if (!r.ok) err = 'storage ' + r.status;
    } catch (e) { err = 'network'; }
    if (err) {
      for (const x of list) { await rpc('purge_fail', { pid: x.id, err }).catch(() => {}); out.failed++; }
    } else {
      try { await rpc('purge_done', { ids: list.map(x => x.id) }); out.done += list.length; }
      catch (e) { out.failed += list.length; }   // записи остаются в аренде и будут выданы снова — повторное удаление безопасно
    }
  }
  return out;
}

export default async () => {
  const res = await run({ env: process.env, fetch: globalThis.fetch });
  console.log('purge-storage', JSON.stringify(res));   // только числа и код ошибки
  return new Response(JSON.stringify(res), { status: res.ok ? 200 : 500, headers: { 'content-type': 'application/json' } });
};
export const config = { schedule: '@hourly' };
