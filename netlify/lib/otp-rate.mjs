/* Общий счётчик запросов для auth-otp (миграция 027): один на все экземпляры функции.

   Данные: в базу уходит только HMAC(серверная соль, вид + значение). IP и почта не хранятся.
   IP: берётся ТОЛЬКО из x-nf-client-connection-ip (его выставляет Netlify; X-Forwarded-For, X-Real-IP,
   Client-IP и подобные игнорируются — их задаёт клиент). IPv6 сводится к сети /64: смена адреса внутри
   своей сети лимит не обходит. Нет заголовка или мусор — общая корзина 'none' (лимит тоже действует).

   База недоступна: запасной счётчик в памяти экземпляра (та же логика окна). Вход продолжает работать,
   защита ослабевает до одного экземпляра; это пишется в журнал (только факт, без данных). */
import { createHmac } from 'node:crypto';

export function ipBucket(raw) {
  const v = String(raw || '').trim();
  const v4 = (s) => /^\d{1,3}(\.\d{1,3}){3}$/.test(s) && s.split('.').every((n) => Number(n) <= 255);
  if (v4(v)) return '4:' + v;
  const mapped = v.match(/^::ffff:(\d{1,3}(?:\.\d{1,3}){3})$/i);
  if (mapped && v4(mapped[1])) return '4:' + mapped[1];
  if (v.length > 45 || !/^[0-9a-f:]+$/i.test(v) || !v.includes(':')) return 'none';
  const parts = v.toLowerCase().split('::');
  if (parts.length > 2) return 'none';
  const head = parts[0] ? parts[0].split(':') : [];
  const tail = parts.length === 2 && parts[1] ? parts[1].split(':') : [];
  if ([...head, ...tail].some((g) => !/^[0-9a-f]{1,4}$/.test(g))) return 'none';
  const fill = 8 - head.length - tail.length;
  if (parts.length === 1 ? head.length !== 8 : fill < 1) return 'none';
  const groups = [...head, ...Array(parts.length === 2 ? fill : 0).fill('0'), ...tail].map((g) => g.replace(/^0+(?=.)/, ''));
  return '6:' + groups.slice(0, 4).join(':') + '::/64';
}

export function rateKey(pepper, kind, value) {
  return createHmac('sha256', pepper).update('rate:' + kind + ':' + value).digest('hex');
}

// Запасной счётчик в памяти: та же семантика, что у public.otp_rate_hit.
export function memoryRateStore(maxKeys = 10000) {
  const m = new Map();
  return {
    hit(key, limit, windowS, now) {
      let e = m.get(key);
      if (!e || e.windowStart + windowS * 1000 <= now) e = { windowStart: now, hits: 0, lastHit: e ? e.lastHit : null };
      e.hits += 1;
      if (e.hits <= limit) e.lastHit = now;
      m.delete(key); m.set(key, e);
      while (m.size > maxKeys) m.delete(m.keys().next().value);
      const ok = e.hits <= limit;
      return { ok, hits: e.hits, retryAfterSec: ok ? 0 : Math.max(1, Math.ceil((e.windowStart + windowS * 1000 - now) / 1000)), lastHit: e.lastHit };
    },
    peek(key) {
      const e = m.get(key);
      return e ? { hits: e.hits, windowStart: e.windowStart, lastHit: e.lastHit } : null;
    },
    size: () => m.size,
  };
}

/* remote: { rateHit(key, limit, windowS), ratePeek(key) } — вызовы базы через service_role.
   store: запасной счётчик. now: () => мс. onFallback: вызывается при переходе на запасной счётчик. */
export function createRate({ remote, store, now, onFallback }) {
  let degraded = false;
  const fallback = () => { if (!degraded) { degraded = true; onFallback && onFallback(); } };
  return {
    get degraded() { return degraded; },
    async hit(key, limit, windowS) {
      if (remote && !degraded) {
        try { return await remote.rateHit(key, limit, windowS); } catch { fallback(); }
      }
      return store.hit(key, limit, windowS, now());
    },
    async peek(key) {
      if (remote && !degraded) {
        try { return await remote.ratePeek(key); } catch { fallback(); }
      }
      return store.peek(key);
    },
  };
}
