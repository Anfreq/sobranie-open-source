// Отправка push: без сети, fetch подменён. Проверяет подпись VAPID настоящим открытым ключом, пустое сообщение,
// защиту от чужих адресов, обработку ответов служб, отсутствие секретов в логах. Запуск: node test/fn_push_send.test.mjs
import { generateKeyPairSync, verify } from 'node:crypto';
import { run, vapidJwt, endpointOrigin } from '../netlify/functions/push-send.mjs';
let ok = 0, n = 0; const t = (name, v) => { n++; if (v) ok++; console.log((v ? '✓ ' : '✗ ') + name); };
const kp = generateKeyPairSync('ec', { namedCurve: 'prime256v1' });
const jwk = kp.privateKey.export({ format: 'jwk' });
const pubRaw = Buffer.concat([Buffer.from([4]), Buffer.from(jwk.x, 'base64url'), Buffer.from(jwk.y, 'base64url')]);
const VPRIV = jwk.d, VPUB = pubRaw.toString('base64url');
const KEY = 'sb_secret_' + 'k'.repeat(40), URL_ = 'https://abcdefghijklmnopqrst.supabase.co';
const env = { SUPABASE_URL: URL_, SUPABASE_SERVICE_ROLE_KEY: KEY, VAPID_PRIVATE_KEY: VPRIV, VAPID_PUBLIC_KEY: VPUB, VAPID_SUBJECT: 'mailto:owner@example.test' };
const FCM = 'https://fcm.googleapis.com/fcm/send/abcdefghijklmnopqrstuvwxyz', MOZ = 'https://updates.push.services.mozilla.com/wpush/v2/abcdefghijklmnopq';
let calls = [], queue = [], pushStatus = {}, claimStatus = 200, reportStatus = 200;
const fetch = async (url, o) => {
  calls.push({ url, o, body: o.body ? JSON.parse(o.body) : null });
  const J = (s, b) => new Response(b === undefined ? null : JSON.stringify(b), { status: s });
  if (url.endsWith('/rpc/push_claim')) return claimStatus === 200 ? J(200, queue) : J(claimStatus, {});
  if (url.endsWith('/rpc/push_report')) return reportStatus === 200 ? J(204) : J(reportStatus, {});
  const st = pushStatus[url]; if (st === 'net') throw new Error('boom ' + KEY + ' ' + VPRIV);
  return new Response(null, { status: st || 201 });
};
const logs = []; const oe = console.error; console.error = (...a) => logs.push(a.join(' '));
const rpcs = name => calls.filter(c => c.url.endsWith('/rpc/' + name));
const pushes = () => calls.filter(c => !c.url.startsWith(URL_));
const reset = () => { calls = []; pushStatus = {}; claimStatus = 200; reportStatus = 200; };

let r = await run({ env: {}, fetch }); t('без настроек: ошибка config, ни одного запроса', r.ok === false && r.error === 'config' && calls.length === 0);
r = await run({ env: { ...env, SUPABASE_URL: 'https://evil.example.com' }, fetch }); t('чужой адрес базы: ключ никуда не уходит', r.ok === false && calls.length === 0);
r = await run({ env: { ...env, VAPID_PRIVATE_KEY: 'short' }, fetch }); t('битый закрытый ключ VAPID: отказ до сети', r.ok === false && calls.length === 0);
r = await run({ env: { ...env, VAPID_SUBJECT: 'owner@example.test' }, fetch }); t('VAPID_SUBJECT без mailto:/https: — отказ', r.ok === false && calls.length === 0);

// подпись
const aud = 'https://fcm.googleapis.com', now = 1800000000000;
const jwt = vapidJwt({ privateKey: VPRIV, publicKey: VPUB, subject: env.VAPID_SUBJECT, aud, now }); const [h, b, s] = jwt.split('.');
t('VAPID JWT: заголовок ES256, aud, sub, срок ≤ 24 ч', JSON.parse(Buffer.from(h, 'base64url')).alg === 'ES256' && JSON.parse(Buffer.from(b, 'base64url')).aud === aud
  && JSON.parse(Buffer.from(b, 'base64url')).sub === env.VAPID_SUBJECT && JSON.parse(Buffer.from(b, 'base64url')).exp - now / 1000 <= 24 * 3600);
t('VAPID JWT: подпись проверяется открытым ключом (ES256, 64 байта)', Buffer.from(s, 'base64url').length === 64 && verify('sha256', Buffer.from(h + '.' + b), { key: kp.publicKey, dsaEncoding: 'ieee-p1363' }, Buffer.from(s, 'base64url')));
t('адрес службы: только настоящие push-службы по https', endpointOrigin(FCM) === aud && endpointOrigin(MOZ) && endpointOrigin('https://web.push.apple.com/Qabc')
  && !endpointOrigin('http://fcm.googleapis.com/x') && !endpointOrigin('https://evil.example/x') && !endpointOrigin('https://fcm.googleapis.com.evil.example/x')
  && !endpointOrigin('https://127.0.0.1/x') && !endpointOrigin('https://169.254.169.254/x') && !endpointOrigin('https://fcm.googleapis.com:8443/x') && !endpointOrigin('https://u:p@fcm.googleapis.com/x'));

// успех
reset(); queue = [{ oid: 1, sid: 10, endpoint: FCM, p256dh: 'x', auth: 'y' }, { oid: 2, sid: 11, endpoint: MOZ, p256dh: 'x', auth: 'y' }];
r = await run({ env, fetch, now }); const p0 = pushes()[0];
t('успех: оба сигнала отправлены, отчёт о доставке', r.ok && r.sent === 2 && JSON.stringify(rpcs('push_report')[0].body) === JSON.stringify({ done_oids: [1, 2], ok_sids: [10, 11], gone_sids: [], fail_sids: [] }));
t('сообщение ПУСТОЕ: без тела, content-length 0, без шифрования и текста', pushes().every(c => !c.o.body) && p0.o.headers['content-length'] === '0' && !/p256dh|auth"/.test(JSON.stringify(pushes().map(c => c.o.body))));
t('заголовок VAPID: vapid t=<jwt>, k=<открытый ключ>; TTL задан; без перехода по перенаправлению', /^vapid t=[\w-]+\.[\w-]+\.[\w-]+, k=/.test(p0.o.headers.authorization) && p0.o.headers.authorization.endsWith('k=' + VPUB) && p0.o.headers.ttl && p0.o.redirect === 'manual');
t('ключ базы идёт только на адрес проекта, не в push-службы', pushes().every(c => !JSON.stringify(c.o.headers).includes(KEY)) && rpcs('push_claim').every(c => c.o.headers.authorization === 'Bearer ' + KEY));
t('ровно один JWT на службу (не на каждого)', new Set(pushes().map(c => c.o.headers.authorization.split(',')[0])).size === 2);

// 404/410, 429/5xx, сеть
reset(); queue = [{ oid: 3, sid: 20, endpoint: FCM }, { oid: 4, sid: 21, endpoint: MOZ }, { oid: 5, sid: 22, endpoint: FCM + 'b' }, { oid: 6, sid: 23, endpoint: FCM + 'c' }];
pushStatus[FCM] = 410; pushStatus[MOZ] = 429; pushStatus[FCM + 'b'] = 'net'; pushStatus[FCM + 'c'] = 404;
r = await run({ env, fetch, now }); const rep = rpcs('push_report')[0].body;
t('410/404 → подписка в gone (удаляется), сигнал закрыт', JSON.stringify(rep.gone_sids) === '[20,23]' && rep.done_oids.includes(3) && rep.done_oids.includes(6));
t('429 и сбой сети → временный сбой, сигнал НЕ закрыт (повтор позже)', JSON.stringify(rep.fail_sids) === '[21,22]' && !rep.done_oids.includes(4) && !rep.done_oids.includes(5));
t('в журнале и результате нет ключей и адресов', !JSON.stringify(r).includes(KEY) && !JSON.stringify(r).includes(VPRIV) && !JSON.stringify(r).includes('fcm.googleapis') && logs.every(l => !l.includes(KEY) && !l.includes(VPRIV)));

// чужой адрес в базе
reset(); queue = [{ oid: 7, sid: 30, endpoint: 'https://169.254.169.254/latest/meta-data/' }, { oid: 8, sid: 31, endpoint: 'http://fcm.googleapis.com/x' }];
r = await run({ env, fetch, now });
t('чужой/внутренний адрес в таблице: запрос НЕ делается, подписка удаляется', pushes().length === 0 && r.skipped === 2 && JSON.stringify(rpcs('push_report')[0].body.gone_sids) === '[30,31]');

// сбои базы
reset(); claimStatus = 500; r = await run({ env, fetch, now }); t('база недоступна: ok=false, в push-службы ничего не уходит', r.ok === false && pushes().length === 0);
reset(); queue = []; r = await run({ env, fetch, now }); t('пустая очередь: один запрос, отчёт не нужен', r.ok && r.claimed === 0 && calls.length === 1);
reset(); queue = [{ oid: 9, sid: 40, endpoint: FCM }]; reportStatus = 500; r = await run({ env, fetch, now }); t('отчёт не принят: ok=false (сигнал вернётся по сроку аренды)', r.ok === false && r.error === 'report');
console.error = oe; console.log(`\nИТОГО ${ok} / ${n}`); process.exit(ok === n ? 0 : 1);
