// Сервис-воркер: обработчики push и клика. Без браузера: sw.js выполняется в vm с поддельным self. Запуск: node test/sw_push.test.mjs
import fs from 'node:fs'; import vm from 'node:vm';
let ok = 0, n = 0; const t = (name, v) => { n++; if (v) ok++; console.log((v ? '✓ ' : '✗ ') + name); };
const src = fs.readFileSync(new URL('../src/public/sw.js', import.meta.url), 'utf8');
const handlers = {}, shown = [], opened = [], focused = [];
let wins = [];
const self_ = { addEventListener: (k, f) => { handlers[k] = f; }, registration: { showNotification: (title, o) => { shown.push({ title, o }); return Promise.resolve(); } },
  clients: { matchAll: async () => wins, openWindow: async (u) => { opened.push(u); }, claim() {} }, location: { origin: 'https://x.test' }, skipWaiting() {} };
vm.runInNewContext(src, { self: self_, location: self_.location, caches: { open: async () => ({ addAll: async () => {} }), keys: async () => [], delete: async () => {} }, URL, Promise, setTimeout });
const wait = []; const ev = (extra = {}) => ({ waitUntil: p => wait.push(p), ...extra });
t('обработчики push и notificationclick зарегистрированы', typeof handlers.push === 'function' && typeof handlers.notificationclick === 'function');
// push с «подозрительным» содержимым: читать и показывать нельзя
const evil = { json: () => { throw new Error('данные push читать нельзя'); }, text: () => { throw new Error('данные push читать нельзя'); } };
handlers.push(ev({ data: evil })); await Promise.all(wait);
t('push → одно уведомление «Собрание / Есть новости»', shown.length === 1 && shown[0].title === 'Собрание' && shown[0].o.body === 'Есть новости');
t('содержимое push не читается и не показывается', shown[0].o.data && Object.keys(shown[0].o.data).length === 0);
t('одинаковый tag: новые не плодятся стопкой', shown[0].o.tag === 'sobranie-news');
handlers.push(ev()); await Promise.all(wait);
t('push без данных (как отправляет сервер) тоже показывает уведомление', shown.length === 2);
let closed = 0; wins = [];
handlers.notificationclick(ev({ notification: { close: () => closed++ } })); await Promise.all(wait);
t('клик: уведомление закрыто, приложение открыто (окон не было)', closed === 1 && opened.length === 1 && opened[0] === './');
wins = [{ focus: () => { focused.push(1); return Promise.resolve(); } }];
handlers.notificationclick(ev({ notification: { close: () => closed++ } })); await Promise.all(wait);
t('клик: уже открытое окно получает фокус, новое не открывается', focused.length === 1 && opened.length === 1);
t('в части push нет адресов серверов и ключей', !/supabase|VAPID|service_role|applicationServerKey|fetch\(/i.test(src.slice(src.indexOf('Web Push:'))));
console.log(`\nИТОГО ${ok} / ${n}`); process.exit(ok === n ? 0 : 1);
