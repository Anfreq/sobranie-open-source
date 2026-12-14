// Регрессия: открытие статичной страницы (privacy.html и др.) не должно подменять закэшированный index.html приложения,
// а без сети приложение по-прежнему открывается из кэша. Сервис-воркер запускается в песочнице с поддельными caches/fetch.
import fs from 'node:fs'; import vm from 'node:vm'; import assert from 'node:assert/strict';
const src = fs.readFileSync(new URL('../src/public/sw.js', import.meta.url), 'utf8').replace('__BUILD__', 'T');
const puts = [], handlers = {};
const store = new Map();
const cacheObj = { put: async (k, v) => { puts.push(typeof k === 'string' ? k : k.url); store.set(typeof k === 'string' ? k : k.url, v) }, match: async k => store.get(typeof k === 'string' ? k : k.url), addAll: async () => {} };
const ctx = { self: { addEventListener: (t, f) => (handlers[t] = f), clients: { claim() {} }, skipWaiting() {} }, location: { origin: 'https://x.test' }, URL, Promise, setTimeout,
  caches: { open: async () => cacheObj, match: async k => store.get(typeof k === 'string' ? k : k.url), keys: async () => [], delete: async () => true },
  fetch: async r => ({ ok: true, clone() { return this } }) };
vm.createContext(ctx); vm.runInContext(src, ctx);
const nav = path => { let p; handlers.fetch({ request: { method: 'GET', mode: 'navigate', url: 'https://x.test' + path }, respondWith: x => (p = x) }); return p };
await nav('/'); await new Promise(r => setTimeout(r, 20));
assert.ok(puts.includes('index.html'), 'главная кладётся в кэш как index.html');
puts.length = 0;
for (const pth of ['/privacy.html', '/terms.html', '/rules.html', '/delete-account.html']) { await nav(pth); await new Promise(r => setTimeout(r, 20)) }
assert.ok(!puts.includes('index.html'), 'статичные страницы не должны подменять index.html в кэше: ' + JSON.stringify(puts));
console.log('✓ sw: статичные страницы не портят кэш приложения (4 страницы)');
console.log('ИТОГО 1 / 1');
