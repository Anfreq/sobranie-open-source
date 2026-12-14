// Свойство-тесты лимитера (fast-check). Запуск: cd test/property && npm test
import fc from 'fast-check';
import { createLimiter, memoryStore } from '../../netlify/lib/rate-limit.mjs';

let n = 0, okN = 0;
const t = (name, v) => { n++; if (v) okN++; console.log((v ? '✓ ' : '✗ ') + name); };
const RUNS = { numRuns: 300, seed: 20261212 };   // фиксированное зерно: воспроизводимо

// 1. Внутри одного окна разрешено ровно min(число попыток, limit)
t('внутри окна разрешено ровно min(попытки, limit)', fc.check(fc.property(
  fc.integer({ min: 1, max: 30 }), fc.integer({ min: 0, max: 60 }),
  (limit, attempts) => {
    let clock = 1_000_000;
    const lim = createLimiter({ limit, windowMs: 60_000, now: () => clock });
    let allowed = 0;
    for (let i = 0; i < attempts; i++) if (lim.check('k').ok) allowed++;
    return allowed === Math.min(attempts, limit);
  }), RUNS).failed === false);

// 2. Ключи независимы: попытки по одному ключу не влияют на другой
t('ключи независимы', fc.check(fc.property(
  fc.integer({ min: 1, max: 10 }), fc.array(fc.constantFrom('a', 'b', 'c'), { maxLength: 80 }),
  (limit, keys) => {
    const lim = createLimiter({ limit, windowMs: 60_000, now: () => 5 });
    const counts = {}; const allowed = {};
    for (const k of keys) { counts[k] = (counts[k] || 0) + 1; if (lim.check(k).ok) allowed[k] = (allowed[k] || 0) + 1; }
    return ['a', 'b', 'c'].every(k => (allowed[k] || 0) === Math.min(counts[k] || 0, limit));
  }), RUNS).failed === false);

// 3. После окна счётчик сбрасывается
t('после окна счётчик сбрасывается', fc.check(fc.property(
  fc.integer({ min: 1, max: 10 }), fc.integer({ min: 1, max: 1000 }),
  (limit, wait) => {
    let clock = 0;
    const lim = createLimiter({ limit, windowMs: 60_000, now: () => clock });
    for (let i = 0; i < limit + 5; i++) lim.check('k');
    clock = 60_000 + wait;                       // окно прошло
    return lim.check('k').ok === true;
  }), RUNS).failed === false);

// 4. Время ожидания в отказе — от 1 с до полного окна
t('retryAfterSec в пределах окна', fc.check(fc.property(
  fc.integer({ min: 1, max: 5 }), fc.integer({ min: 0, max: 59_999 }),
  (limit, elapsed) => {
    let clock = 0;
    const lim = createLimiter({ limit, windowMs: 60_000, now: () => clock });
    for (let i = 0; i < limit; i++) lim.check('k');
    clock = elapsed;
    const r = lim.check('k');
    return !r.ok && r.retryAfterSec >= 1 && r.retryAfterSec <= 60;
  }), RUNS).failed === false);

// 5. Память ограничена: ключей не больше maxKeys
t('память ограничена maxKeys', fc.check(fc.property(
  fc.integer({ min: 1, max: 20 }), fc.array(fc.string({ maxLength: 6 }), { maxLength: 200 }),
  (maxKeys, keys) => {
    const st = memoryStore(maxKeys);
    for (const k of keys) st.set(k, { start: 0, count: 1 });
    // при полном вытеснении старых ключей в Map не больше maxKeys
    const seen = new Set(keys.map(k => k));
    let present = 0;
    for (const k of seen) if (st.get(k)) present++;
    return present <= maxKeys;
  }), RUNS).failed === false);

// 6. Некорректные параметры отвергаются
t('limit 0 и windowMs 0 отвергаются', (() => {
  try { createLimiter({ limit: 0, windowMs: 1 }); return false; } catch { /* ok */ }
  try { createLimiter({ limit: 1, windowMs: 0 }); return false; } catch { return true; }
})());

console.log(`ИТОГО ${okN} / ${n}`);
process.exit(okN === n ? 0 : 1);
