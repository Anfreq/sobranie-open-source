// Лимит запросов на ключ (например, IP + действие) в скользящем окне.
// Хранилище подключаемое: по умолчанию в памяти экземпляра функции.
// ВАЖНО: в памяти лимит действует только внутри одного тёплого экземпляра Netlify Function.
// Для общего лимита между экземплярами нужно постоянное хранилище (решение Антона, см. docs/SECURITY_PROPOSALS_OTP.md).

export function memoryStore(maxKeys = 10000) {
  const m = new Map();
  return {
    get(k) { return m.get(k) ?? null; },
    set(k, v) {
      if (!m.has(k) && m.size >= maxKeys) m.delete(m.keys().next().value);   // ограничиваем память
      m.set(k, v);
    },
  };
}

// createLimiter({limit, windowMs, now, store}) → { check(key) → {ok, retryAfterSec} }
// Каждый ключ получает не больше `limit` разрешённых попыток за окно, начинающееся с первой попытки.
export function createLimiter({ limit, windowMs, now = () => Date.now(), store = memoryStore() }) {
  if (!Number.isInteger(limit) || limit < 1) throw new Error('limit must be a positive integer');
  if (!(windowMs > 0)) throw new Error('windowMs must be positive');
  return {
    check(key) {
      const t = now();
      let w = store.get(key);
      if (!w || t - w.start >= windowMs) w = { start: t, count: 0 };
      if (w.count >= limit) {
        return { ok: false, retryAfterSec: Math.ceil((w.start + windowMs - t) / 1000) };
      }
      w.count += 1;
      store.set(key, w);
      return { ok: true, retryAfterSec: 0 };
    },
  };
}
