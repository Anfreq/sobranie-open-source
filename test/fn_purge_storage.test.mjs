// Рабочий процесс очистки файлов: без сети, fetch подменён. Запуск: node test/fn_purge_storage.test.mjs
import { run } from '../netlify/functions/purge-storage.mjs';
let ok = 0, n = 0; const t = (name, v) => { n++; if (v) ok++; console.log((v ? '✓ ' : '✗ ') + name); };
const KEY = 'sb_secret_' + 'k'.repeat(40), URL_ = 'https://abcdefghijklmnopqrst.supabase.co';
const UID = '00000000-0000-0000-0000-0000000000c3';
let calls = [], queue = [], storageStatus = 200, claimStatus = 200, doneStatus = 200;
const fetch = async (url, o) => {
  calls.push({ url, o, body: o.body ? JSON.parse(o.body) : null });
  const J = (s, b) => new Response(b === undefined ? null : JSON.stringify(b), { status: s });
  if (url.endsWith('/rpc/purge_claim')) return claimStatus === 200 ? J(200, queue) : J(claimStatus, {});
  if (url.endsWith('/rpc/purge_done')) return doneStatus === 200 ? J(200, 1) : J(doneStatus, {});
  if (url.endsWith('/rpc/purge_fail')) return J(204);
  if (url.includes('/storage/v1/object/')) return storageStatus === 'net' ? (() => { throw new Error('boom ' + KEY); })() : J(storageStatus, []);
  return J(404, {});
};
const logs = []; const ol = console.log, oe = console.error; console.error = (...a) => logs.push(a.join(' '));
const env = { SUPABASE_URL: URL_, SUPABASE_SERVICE_ROLE_KEY: KEY };
const rpcs = name => calls.filter(c => c.url.endsWith('/rpc/' + name));
const reset = () => { calls = []; storageStatus = 200; claimStatus = 200; doneStatus = 200; };

let r = await run({ env: {}, fetch }); t('без настроек: ошибка config, ни одного запроса', r.ok === false && r.error === 'config' && calls.length === 0);
r = await run({ env: { SUPABASE_URL: 'https://evil.example.com', SUPABASE_SERVICE_ROLE_KEY: KEY }, fetch }); t('чужой адрес: ключ никуда не отправляется', r.ok === false && calls.length === 0);
r = await run({ env: { SUPABASE_URL: 'http://abcdefghijklmnopqrst.supabase.co', SUPABASE_SERVICE_ROLE_KEY: KEY }, fetch }); t('адрес без https отклонён', r.ok === false && calls.length === 0);
reset(); queue = []; r = await run({ env, fetch }); t('пустая очередь: один запрос, ничего не удаляется', r.ok && r.claimed === 0 && calls.length === 1);
t('ключ идёт только в заголовках запросов к своему проекту', calls.every(c => c.url.startsWith(URL_) && c.o.headers.authorization === 'Bearer ' + KEY && !String(c.o.body || '').includes(KEY)));

reset(); queue = [{ id: 1, bucket: 'evidence', path: UID + '/a.jpg', tries: 0 }, { id: 2, bucket: 'evidence', path: UID + '/b.jpg', tries: 0 }];
r = await run({ env, fetch }); const del = calls.find(c => c.o.method === 'DELETE');
t('успех: файлы удалены одним запросом Storage API', r.ok && r.done === 2 && del && del.url.endsWith('/storage/v1/object/evidence') && del.body.prefixes.length === 2);
t('успех: помечены выполненными', JSON.stringify(rpcs('purge_done')[0].body) === JSON.stringify({ ids: [1, 2] }) && rpcs('purge_fail').length === 0);

reset(); queue = [{ id: 3, bucket: 'evidence', path: UID + '/c.jpg', tries: 2 }]; storageStatus = 500;
r = await run({ env, fetch });
t('сбой Storage: запись не выполнена, а отмечена сбоем для повтора', r.ok && r.failed === 1 && r.done === 0 && rpcs('purge_done').length === 0 && rpcs('purge_fail')[0].body.pid === 3);
t('в сообщении сбоя — только код, без путей и ключей', rpcs('purge_fail')[0].body.err === 'storage 500');
reset(); queue = [{ id: 4, bucket: 'evidence', path: UID + '/d.jpg', tries: 0 }]; storageStatus = 'net';
r = await run({ env, fetch }); t('сетевая ошибка: сбой без текста исключения (в нём мог быть ключ)', r.failed === 1 && rpcs('purge_fail')[0].body.err === 'network' && !JSON.stringify(calls).includes('boom'));

reset(); queue = [{ id: 5, bucket: 'avatars', path: UID + '/e.jpg' }, { id: 6, bucket: 'evidence', path: '../../etc/passwd' }, { id: 7, bucket: 'evidence', path: 'не-uid/f.jpg' }, { id: 8, bucket: 'evidence', path: UID + '/ok.jpg' }];
r = await run({ env, fetch });
t('чужой бакет и странные пути не удаляются', r.failed === 3 && r.done === 1 && del !== undefined && calls.find(c => c.o.method === 'DELETE').body.prefixes.length === 1 && calls.find(c => c.o.method === 'DELETE').body.prefixes[0] === UID + '/ok.jpg');
reset(); queue = [{ id: 9, bucket: 'evidence', path: UID + '/g.jpg' }]; doneStatus = 500;
r = await run({ env, fetch }); t('не удалось отметить выполненным: считается сбоем, повтор безопасен', r.ok && r.failed === 1 && r.done === 0);
reset(); claimStatus = 401; r = await run({ env, fetch }); t('отказ в доступе к очереди: ошибка наружу, без удалений', r.ok === false && !calls.some(c => c.o.method === 'DELETE'));
console.log = ol; console.error = oe;
console.log('\nИТОГО ' + ok + ' / ' + n); process.exit(ok === n ? 0 : 1);
