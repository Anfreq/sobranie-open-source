// Отправка push-сигналов (Web Push, RFC 8030 + VAPID RFC 8292) — БЕЗ содержимого: пустое сообщение.
// Текст «Есть новости» показывает сам сервис-воркер приложения; сведения о вере к Google/Apple/Mozilla не попадают.
// Очередь: sob_private.push_outbox (миграция 033), выдача public.push_claim, отчёт public.push_report (только service_role).
// Запуск: планировщик Netlify (каждые 2 минуты; работает только у опубликованной версии) или вручную.
// Переменные Netlify (ТОЛЬКО там, не в чате и не в Git): SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY,
// VAPID_PRIVATE_KEY (32 байта, base64url), VAPID_PUBLIC_KEY (65 байт, base64url), VAPID_SUBJECT (mailto:… или https://…).
import { createPrivateKey, sign } from 'node:crypto';

const HOST_RE = /^(fcm\.googleapis\.com|updates\.push\.services\.mozilla\.com|[a-z0-9.-]+\.push\.services\.mozilla\.com|web\.push\.apple\.com|[a-z0-9.-]+\.push\.apple\.com|[a-z0-9.-]+\.notify\.windows\.com)$/;
const b64u = (b) => Buffer.from(b).toString('base64url');
const unb64u = (s) => Buffer.from(String(s), 'base64url');

export function endpointOrigin(ep) {   // null, если адрес не похож на настоящую push-службу (защита от запросов во внутреннюю сеть)
  let u; try { u = new URL(ep); } catch { return null; }
  if (u.protocol !== 'https:' || u.port || u.username || u.password || !HOST_RE.test(u.hostname)) return null;
  return u.origin;
}

export function vapidJwt({ privateKey, publicKey, subject, aud, now = Date.now() }) {
  const d = unb64u(privateKey), pub = unb64u(publicKey);
  if (d.length !== 32 || pub.length !== 65 || pub[0] !== 4) throw new Error('vapid-key');
  const key = createPrivateKey({ format: 'jwk', key: { kty: 'EC', crv: 'P-256', d: b64u(d), x: b64u(pub.subarray(1, 33)), y: b64u(pub.subarray(33, 65)) } });
  const head = b64u(JSON.stringify({ typ: 'JWT', alg: 'ES256' }));
  const body = b64u(JSON.stringify({ aud, exp: Math.floor(now / 1000) + 12 * 3600, sub: subject }));
  const sig = sign('sha256', Buffer.from(head + '.' + body), { key, dsaEncoding: 'ieee-p1363' });
  return head + '.' + body + '.' + b64u(sig);
}

export async function run({ env, fetch, now = Date.now(), limit = 50 }) {
  const base = String(env.SUPABASE_URL || '').replace(/\/+$/, '');
  const key = env.SUPABASE_SERVICE_ROLE_KEY;
  const subject = String(env.VAPID_SUBJECT || '');
  if (!/^https:\/\/[a-z0-9-]+\.supabase\.co$/.test(base) || !key || key.length < 20 || !/^(mailto:|https:\/\/)/.test(subject)
      || unb64u(env.VAPID_PRIVATE_KEY || '').length !== 32 || unb64u(env.VAPID_PUBLIC_KEY || '').length !== 65) return { ok: false, error: 'config' };
  const h = { apikey: key, authorization: 'Bearer ' + key, 'content-type': 'application/json' };
  const rpc = async (name, body) => {
    const r = await fetch(base + '/rest/v1/rpc/' + name, { method: 'POST', headers: h, body: JSON.stringify(body) });
    if (!r.ok) throw new Error('rpc ' + name + ' ' + r.status);
    return r.status === 204 ? null : r.json();
  };
  let rows;
  try { rows = await rpc('push_claim', { n: limit }); } catch (e) { return { ok: false, error: String(e.message).slice(0, 40) }; }
  rows = Array.isArray(rows) ? rows : [];
  const out = { ok: true, claimed: rows.length, sent: 0, gone: 0, failed: 0, skipped: 0 };
  const okS = new Set(), goneS = new Set(), failS = new Set(), byOid = new Map();
  const jwts = new Map();
  for (const r of rows) {
    const st = byOid.get(r.oid) || { ok: 0, bad: 0 }; byOid.set(r.oid, st);
    const origin = endpointOrigin(r.endpoint);
    if (!origin) { goneS.add(r.sid); out.skipped++; continue; }   // чужой адрес — подписку удаляем, запрос не делаем
    let jwt = jwts.get(origin);
    if (!jwt) { try { jwt = vapidJwt({ privateKey: env.VAPID_PRIVATE_KEY, publicKey: env.VAPID_PUBLIC_KEY, subject, aud: origin, now }); } catch { return { ok: false, error: 'vapid-key' }; } jwts.set(origin, jwt); }
    try {
      const res = await fetch(r.endpoint, { method: 'POST', redirect: 'manual', headers: { authorization: `vapid t=${jwt}, k=${env.VAPID_PUBLIC_KEY}`, ttl: '3600', urgency: 'normal', 'content-length': '0' } });
      if (res.status >= 200 && res.status < 300) { okS.add(r.sid); st.ok++; out.sent++; }
      else if (res.status === 404 || res.status === 410) { goneS.add(r.sid); st.ok++; out.gone++; }
      else { failS.add(r.sid); st.bad++; out.failed++; }
    } catch { failS.add(r.sid); st.bad++; out.failed++; }
  }
  const done = [...byOid].filter(([, s]) => s.bad === 0).map(([id]) => id);   // сигнал закрыт, если ни одна доставка не отложена
  if (rows.length) { try { await rpc('push_report', { done_oids: done, ok_sids: [...okS], gone_sids: [...goneS], fail_sids: [...failS] }); } catch { out.ok = false; out.error = 'report'; } }
  return out;
}

export default async () => {
  const res = await run({ env: process.env, fetch: globalThis.fetch });
  console.log('push-send', JSON.stringify(res));   // только числа и код ошибки: ни адресов, ни ключей
  return new Response(JSON.stringify(res), { status: res.ok ? 200 : 500, headers: { 'content-type': 'application/json' } });
};
export const config = { schedule: '*/2 * * * *' };
