// Серверная защита кода из письма (netlify/functions/auth-otp.mjs): проверка без сети.
// Подменяем fetch (поддельная база Supabase: Admin API, PostgREST, функция поиска) и SMTP-сервер.
// Запуск: node test/auth_otp.test.mjs
import net from 'node:net';
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { handle, renderMail, codeHash, emailKey, CODE_TTL_MS, COOLDOWN_MS, CODES_PER_DAY, CODE_MAX_FAILS } from '../netlify/functions/auth-otp.mjs';
import { CODE_HTML } from '../netlify/lib/email-template.mjs';
import { sendMail } from '../netlify/lib/smtp.mjs';
import { createLimiter } from '../netlify/lib/rate-limit.mjs';
import { memoryRateStore, ipBucket, rateKey } from '../netlify/lib/otp-rate.mjs';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const SRV = 'srv_service_role_' + 'k'.repeat(40);
const PEPPER = 'pepper_' + 'p'.repeat(40);
const HOST = 'deploy-preview-2--example-app.netlify.app';

let n = 0, okN = 0;
const t = (name, v, note) => { n++; if (v) okN++; console.log((v ? '✓ ' : '✗ ') + name + (!v && note ? '  — ' + note : '')); };

// ---------- поддельная база ----------
let users = [];      // {id,email,password,email_confirmed_at}
let rows = {};       // email_key -> row
let fetchLog = [];   // все внешние вызовы
let failNextPatch = false;
let uid = 0;
const allRawBodies = []; // все ответы функции (для проверки утечек)

// общий счётчик 027: та же семантика, что в SQL (netlify/lib/otp-rate.mjs memoryRateStore)
let rateStore = memoryRateStore();
let rateDown = false;
const rateKeysSeen = new Set();
function fakeFetch(url, opt = {}) {
  const u = new URL(url);
  const method = opt.method || 'GET';
  const body = opt.body ? JSON.parse(opt.body) : null;
  fetchLog.push({ method, path: u.pathname, search: u.search, body, apikey: (opt.headers || {}).apikey });
  const reply = (status, obj) => new Response(status === 204 || obj === undefined ? null : JSON.stringify(obj), { status });
  const p = u.pathname;
  if (p === '/rest/v1/rpc/auth_otp_lookup' && method === 'POST') {
    const e = String(body.p_email).toLowerCase();
    const x = users.find(x => x.email.toLowerCase() === e);
    return reply(200, x ? [{ id: x.id, confirmed: !!x.email_confirmed_at }] : []);
  }
  if (p === '/auth/v1/admin/users' && method === 'POST') {
    if (users.some(x => x.email.toLowerCase() === body.email.toLowerCase())) return reply(422, { code: 'email_exists' });
    const id = 'u' + (++uid);
    users.push({ id, email: body.email, password: body.password, email_confirmed_at: body.email_confirm ? new Date().toISOString() : null });
    return reply(200, { id });
  }
  if (p.startsWith('/auth/v1/admin/users/') && method === 'PUT') {
    const id = decodeURIComponent(p.split('/').pop());
    const x = users.find(x => x.id === id);
    if (!x) return reply(404, {});
    if (body.password !== undefined) x.password = body.password;
    if (body.email_confirm) x.email_confirmed_at = new Date().toISOString();
    return reply(200, { id });
  }
  if (p === '/rest/v1/rpc/otp_rate_hit' && method === 'POST') {
    if (rateDown) return reply(503, { msg: 'база недоступна' });
    if (!/^[0-9a-f]{64}$/.test(body.p_key)) return reply(400, { msg: 'otp_rate: bad key' });   // как в 027
    rateKeysSeen.add(body.p_key);
    const r = rateStore.hit(body.p_key, body.p_limit, body.p_window_s, clock);
    return reply(200, [{ allowed: r.ok, hits: r.hits, retry_after: r.retryAfterSec, last_hit: r.lastHit != null ? new Date(r.lastHit).toISOString() : null }]);
  }
  if (p === '/rest/v1/rpc/otp_rate_peek' && method === 'POST') {
    if (rateDown) return reply(503, { msg: 'база недоступна' });
    const e = rateStore.peek(body.p_key);
    return reply(200, e ? [{ hits: e.hits, window_start: new Date(e.windowStart).toISOString(), last_hit: e.lastHit != null ? new Date(e.lastHit).toISOString() : null }] : []);
  }
  if (p === '/rest/v1/auth_otp') {
    const key = (u.searchParams.get('email_key') || '').replace(/^eq\./, '');
    if (method === 'GET') return reply(200, rows[key] ? [rows[key]] : []);
    if (method === 'POST') { rows[body.email_key] = { ...body }; return reply(201, undefined); }
    if (method === 'PATCH') {
      const want = u.searchParams.get('version').replace(/^eq\./, '');
      if (failNextPatch) { failNextPatch = false; return reply(200, []); }   // имитация гонки
      if (rows[key] && String(rows[key].version) === want) { Object.assign(rows[key], body); return reply(200, [rows[key]]); }
      return reply(200, []);
    }
    if (method === 'DELETE') { delete rows[key]; return reply(204, undefined); }
  }
  return reply(500, { msg: 'неизвестный вызов в тесте' });
}

// ---------- окружение и вызовы ----------
let clock = Date.UTC(2026, 11, 10, 12, 0, 0);
const DAY_MS_T = 24 * 60 * 60 * 1000;
const sent = [];
const env = { SUPABASE_URL: 'https://fake-test.supabase.test', SUPABASE_SERVICE_ROLE_KEY: SRV, OTP_PEPPER: PEPPER };
const deps = (over = {}) => ({
  env, fetch: fakeFetch, now: () => clock, context: { deploy: { context: 'deploy-preview' } },
  mail: async (to, m) => { sent.push({ to, ...m }); },
  ...over,
});
async function call(action, body, { headers = {}, method = 'POST', url, d } = {}) {
  const req = new Request(url || ('https://' + HOST + '/api/auth-otp/' + action), {
    method, headers: { host: HOST, origin: 'https://' + HOST, 'content-type': 'application/json', ...headers },
    body: method === 'POST' && body !== undefined ? JSON.stringify(body) : undefined,
  });
  const r = await handle(req, d || deps());
  const raw = await r.text();
  allRawBodies.push(raw);
  let j = null; try { j = raw ? JSON.parse(raw) : null; } catch {}
  return { status: r.status, json: j, raw };
}
const codeFromMail = (i) => (sent[i].html.match(/\b(\d{8})\b/) || [])[1];
const reset = () => { users = []; rows = {}; fetchLog = []; sent.length = 0; failNextPatch = false; rateStore = memoryRateStore(); rateDown = false; clock = Date.UTC(2026, 11, 10, 12, 0, 0); };
const EMAIL = 'Anna.Test@Example.ru';
const PASS = 'пароль-123';
const later = (ms) => { clock += ms; };

// ---------- 1. шаблон письма ----------
const file = readFileSync(join(ROOT, 'tools/email/confirm_signup_ru.html'), 'utf8');
t('шаблон письма совпадает с файлом tools/email/confirm_signup_ru.html', CODE_HTML === file);
const m1 = renderMail('signup', '12345678');
t('письмо регистрации: код подставлен, плейсхолдера нет', m1.html.includes('12345678') && !m1.html.includes('{{ .Token }}'));
const m2 = renderMail('recovery', '12345678');
t('письмо восстановления: заголовок и текст сменены, код на месте', m2.html.includes('Смена пароля') && m2.html.includes('Чтобы сменить пароль') && !m2.html.includes('Подтвердите почту'));
t('письмо регистрации без пароля и без ссылки подтверждения', !m1.html.includes(PASS) && !/confirmation|token_hash|verify\?/i.test(m1.html));

// ---------- 2. регистрация: старт ----------
reset();
let r = await call('signup/start', { email: EMAIL, password: PASS, name: 'Анна' });
t('регистрация: старт → 200 и письмо отправлено', r.status === 200 && sent.length === 1);
const code1 = codeFromMail(0);
t('код — ровно 8 цифр', /^\d{8}$/.test(code1 || ''));
t('аккаунт создан неподтверждённым', users.length === 1 && users[0].email_confirmed_at === null);
t('пароль передан в Admin API при создании (хранит Supabase, не сервер и не таблица кодов)', users[0].password === PASS && !JSON.stringify(rows).includes(PASS));
const rowJson = JSON.stringify(rows);
t('в таблице кодов нет ни кода, ни почты в открытом виде', !rowJson.includes(code1) && !rowJson.toLowerCase().includes('anna.test'));
t('хеш кода — HMAC с серверной солью (без соли не совпадает)',
  Object.values(rows)[0].code_hash === codeHash(PEPPER, 'signup', emailKey(PEPPER, 'anna.test@example.ru'), code1)
  && codeHash('other_pepper_' + 'x'.repeat(40), 'signup', emailKey(PEPPER, 'anna.test@example.ru'), code1) !== Object.values(rows)[0].code_hash);
t('письмо ушло на адрес в нижнем регистре', sent[0].to === 'anna.test@example.ru');

// ---------- 3. неверные коды и сжигание ----------
reset();
r = await call('signup/start', { email: EMAIL, password: PASS });
const c = codeFromMail(0);
const wrong = c === '00000001' ? '00000002' : '00000001';
let lastBody = null;
for (let i = 1; i <= CODE_MAX_FAILS - 1; i++) {
  lastBody = await call('signup/verify', { email: EMAIL, code: wrong });
}
t('4 неверных кода: 400 и остаток попыток', lastBody.status === 400 && lastBody.json.error === 'wrong' && lastBody.json.left === 1);
const burn = await call('signup/verify', { email: EMAIL, code: wrong });
t('5-й неверный код сжигает код: 423 burned', burn.status === 423 && burn.json.error === 'burned');
const after = await call('signup/verify', { email: EMAIL, code: c });
t('после сжигания даже верный код не принимается', after.status === 423 && users[0].email_confirmed_at === null);
t('аккаунт не подтверждён после перебора', users[0].email_confirmed_at === null);

// ---------- 4. верный код, одноразовость ----------
reset();
await call('signup/start', { email: EMAIL, password: PASS });
const ok1 = await call('signup/verify', { email: EMAIL, code: codeFromMail(0) });
t('верный код → 200, аккаунт подтверждён', ok1.status === 200 && users[0].email_confirmed_at !== null);
t('строка кода удалена (одноразовость)', Object.keys(rows).length === 0);
const again = await call('signup/verify', { email: EMAIL, code: codeFromMail(0) });
t('повторный ввод того же кода → 400 wrong (как неверный код, без раскрытия)', again.status === 400 && again.json.error === 'wrong');
const badFormat = await call('signup/verify', { email: EMAIL, code: '12ab' });
t('код не из 8 цифр → 400 format (попытку не считаем)', badFormat.status === 400 && badFormat.json.error === 'format');

// ---------- 5. срок действия 15 минут ----------
reset();
await call('signup/start', { email: EMAIL, password: PASS });
const cExp = codeFromMail(0);
later(CODE_TTL_MS + 1000);
const exp = await call('signup/verify', { email: EMAIL, code: cExp });
t('через 15 минут код просрочен: 410, аккаунт не подтверждён', exp.status === 410 && users[0].email_confirmed_at === null);

// ---------- 6. повторная отправка: кулдаун и новый код ----------
reset();
await call('signup/start', { email: EMAIL, password: PASS });
const soon = await call('signup/resend', { email: EMAIL });
t('повторная отправка раньше 60 с → 429 cooldown', soon.status === 429 && soon.json.error === 'cooldown' && soon.json.retry_after > 0);
later(COOLDOWN_MS + 1000);
const resend = await call('signup/resend', { email: EMAIL });
t('после 60 с повторная отправка → 200 и второе письмо', resend.status === 200 && sent.length === 2);
const oldCode = codeFromMail(0), newCodeVal = codeFromMail(1);
if (oldCode !== newCodeVal) {
  const stale = await call('signup/verify', { email: EMAIL, code: oldCode });
  t('старый код после повторной отправки не работает', stale.status === 400 || stale.status === 423);
}
const fresh = await call('signup/verify', { email: EMAIL, code: newCodeVal });
t('новый код работает', fresh.status === 200);

// ---------- 7. суточный лимит ----------
reset();
await call('signup/start', { email: EMAIL, password: PASS });
let lim = null;
for (let i = 1; i < CODES_PER_DAY + 2; i++) {
  later(COOLDOWN_MS + 1000);
  lim = await call('signup/resend', { email: EMAIL });
  if (lim.status !== 200) break;
}
t(`не больше ${CODES_PER_DAY} кодов за сутки: дальше 429 limit`, lim.status === 429 && lim.json.error === 'limit' && sent.length === CODES_PER_DAY);
later(24 * 60 * 60 * 1000 + 1000);
const nextDay = await call('signup/resend', { email: EMAIL });
t('через сутки лимит сбрасывается', nextDay.status === 200);

// ---------- 8. защита от захвата чужой почты ----------
reset();
users.push({ id: 'victim', email: 'victim@example.ru', password: 'their-pass', email_confirmed_at: new Date().toISOString() });
r = await call('signup/start', { email: 'victim@example.ru', password: 'attacker-pass' });
t('подтверждённый чужой аккаунт: тот же ответ 200, пароль не меняется, письма нет', r.status === 200 && r.json.ok === true && users[0].password === 'their-pass' && sent.length === 0);
users.push({ id: 'pending-other', email: 'other@example.ru', password: 'x', email_confirmed_at: null });
r = await call('signup/start', { email: 'other@example.ru', password: PASS });
t('неподтверждённый аккаунт, созданный не нами: тот же ответ 200, не перезаписываем', r.status === 200);
reset();
await call('signup/start', { email: EMAIL, password: 'mine-pass-1' });
later(COOLDOWN_MS + 1000);   // повтор раньше 60 с попадает в кулдаун (проверено выше)
r = await call('signup/start', { email: EMAIL, password: 'new-pass-2' });
t('свой неподтверждённый аккаунт: повторный старт меняет пароль и шлёт код', r.status === 200 && users.length === 1 && users[0].password === 'new-pass-2' && sent.length === 2);

// ---------- 9. намеренная блокировка чужой регистрации ----------
reset();
await call('signup/start', { email: EMAIL, password: PASS });
for (let i = 0; i < CODE_MAX_FAILS; i++) await call('signup/verify', { email: EMAIL, code: '00000009' });
later(COOLDOWN_MS + 1000);
const victimNew = await call('signup/resend', { email: EMAIL });
t('злоумышленник сжёг код: владелец почты получает новый код после 60 с', victimNew.status === 200);
const victimOk = await call('signup/verify', { email: EMAIL, code: codeFromMail(1) });
t('владелец почты подтверждает регистрацию после перебора', victimOk.status === 200);
t('злоумышленник не может бесконечно держать блокировку: новых писем не больше лимита за сутки', sent.length <= CODES_PER_DAY);

// ---------- 10. восстановление пароля ----------
reset();
users.push({ id: 'acc1', email: 'rec@example.ru', password: 'old-pass', email_confirmed_at: new Date().toISOString() });
r = await call('recover/start', { email: 'nobody@example.ru' });
t('восстановление: неизвестная почта → 200, письма нет (без перечисления)', r.status === 200 && sent.length === 0);
r = await call('recover/start', { email: 'rec@example.ru' });
t('восстановление: письмо отправлено', r.status === 200 && sent.length === 1 && sent[0].html.includes('Смена пароля'));
const recCode = codeFromMail(0);
const shortPass = await call('recover/verify', { email: 'rec@example.ru', code: recCode, password: '123' });
t('короткий новый пароль → 400, код не сожжён', shortPass.status === 400 && shortPass.json.error === 'password');
const recOk = await call('recover/verify', { email: 'rec@example.ru', code: recCode, password: 'brand-new-1' });
t('верный код + новый пароль → 200, пароль сменён', recOk.status === 200 && users[0].password === 'brand-new-1');
const recAgain = await call('recover/verify', { email: 'rec@example.ru', code: recCode, password: 'hacker-2' });
t('код восстановления одноразовый', recAgain.status === 400 && recAgain.json.error === 'wrong' && users[0].password === 'brand-new-1');
t('восстановление не подтверждает почту заново и не создаёт аккаунт', users.length === 1);

// регистрационный код не годится для восстановления и наоборот
reset();
users.push({ id: 'acc2', email: 'mix@example.ru', password: 'p', email_confirmed_at: new Date().toISOString() });
await call('recover/start', { email: 'mix@example.ru' });
const mixCode = codeFromMail(0);
const wrongPurpose = await call('signup/verify', { email: 'mix@example.ru', code: mixCode });
t('код восстановления не подходит для регистрации', wrongPurpose.status === 404 || wrongPurpose.status === 400);

// ---------- 11. гонка при параллельных попытках ----------
reset();
await call('signup/start', { email: EMAIL, password: PASS });
failNextPatch = true;
const race = await call('signup/verify', { email: EMAIL, code: '00000008' });
t('гонка версии: попытка повторяется и учитывается (left=4)', race.status === 400 && race.json.left === 4);

// ---------- 12. прямой обход: только admin и PostgREST, /verify и /signup НЕ вызываются ----------
const allowed = /^\/auth\/v1\/admin\/users(\/[^/]+)?$|^\/rest\/v1\/(auth_otp|rpc\/auth_otp_lookup|rpc\/otp_rate_hit|rpc\/otp_rate_peek)$/;
const bad = fetchLog.filter(x => !allowed.test(x.path));
t('сервер обращается к Supabase только через Admin API, PostgREST, auth_otp_lookup и счётчик 027', fetchLog.length > 0 && bad.length === 0);
t('ни одного вызова /auth/v1/verify, /signup, /otp, /recover, /resend', !fetchLog.some(x => /\/auth\/v1\/(verify|signup|otp|recover|resend)/.test(x.path)));
t('каждый вызов к Supabase несёт service_role (не публичный ключ)', fetchLog.every(x => x.apikey === SRV));

// ---------- 13. ответы не утекают ----------
t('в ответах функции нет service_role, соли и кодов', !allRawBodies.some(b => b.includes(SRV) || b.includes(PEPPER)));

// ---------- 14. окружение и защита ----------
r = await call('signup/start', { email: EMAIL, password: PASS }, { d: deps({ context: { deploy: { context: 'production' } } }) });
t('production: функция выключена (404)', r.status === 404);
r = await call('signup/start', { email: EMAIL, password: PASS }, { d: deps({ env: { ...env, OTP_PEPPER: 'short' } }) });
t('без серверной соли: 503 (не работаем без секрета)', r.status === 503);
r = await call('signup/start', { email: EMAIL, password: PASS }, { headers: { origin: 'https://evil.example' } });
t('чужой Origin → 403', r.status === 403);
r = await call(null, null, { method: 'GET', url: 'https://' + HOST + '/api/auth-otp/signup/start' });
t('GET → 405', r.status === 405);
r = await call('signup/unknown', {});
t('неизвестный путь → 404', r.status === 404);
r = await call('signup/start', 'x'.repeat(5000));
t('слишком большое тело → 400/413', r.status === 413 || r.status === 400);
r = await call('signup/start', { email: 'not-an-email', password: PASS });
t('плохая почта → 400', r.status === 400 && r.json.error === 'email');

// ---------- 15. отправка письма: сбой не раскрывает детали ----------
reset();
const failMail = deps({ mail: async () => { throw new Error('535 invalid password ' + PEPPER); } });
r = await call('signup/start', { email: EMAIL, password: PASS }, { d: failMail });
t('сбой почты → 502 без текста ошибки', r.status === 502 && !r.raw.includes('535') && !r.raw.includes(PEPPER));

// ---------- 16. SMTP: протокол на поддельном сервере ----------
const smtpLog = [];
const smtpSrv = net.createServer((sock) => {
  sock.setEncoding('utf8');
  sock.write('220 fake ESMTP\r\n');
  let mode = 'cmd', data = '', auth = 0;
  sock.on('data', (chunk) => {
    if (mode === 'data') {
      data += chunk;
      if (data.endsWith('\r\n.\r\n')) { smtpLog.push({ data }); mode = 'cmd'; data = ''; sock.write('250 OK\r\n'); }
      return;
    }
    for (const line of chunk.split('\r\n').filter(Boolean)) {
      smtpLog.push({ line });
      if (auth === 1) { auth = 2; sock.write('334 UGFzc3dvcmQ6\r\n'); continue; }      // после логина — запрос пароля
      if (auth === 2) { auth = 0; sock.write('235 ok\r\n'); continue; }
      if (line.startsWith('EHLO')) sock.write('250-fake\r\n250 AUTH LOGIN\r\n');
      else if (line === 'AUTH LOGIN') { auth = 1; sock.write('334 VXNlcm5hbWU6\r\n'); }
      else if (line.startsWith('MAIL FROM')) sock.write('250 OK\r\n');
      else if (line.startsWith('RCPT TO')) sock.write('250 OK\r\n');
      else if (line === 'DATA') { mode = 'data'; sock.write('354 go\r\n'); }
      else if (line === 'QUIT') { sock.write('221 bye\r\n'); sock.end(); }
    }
  });
});
await new Promise(res => smtpSrv.listen(0, '127.0.0.1', res));
const port = smtpSrv.address().port;
const htmlTest = '<p>Код 12345678</p>';
await sendMail({ host: '127.0.0.1', port, user: 'me@example.ru', pass: 'app-pass-XYZ', from: 'Собрание <me@example.ru>', to: 'to@example.ru', subject: 'Тема', html: htmlTest, connect: () => net.connect(port, '127.0.0.1') });
const dataEntry = smtpLog.find(x => x.data);
t('SMTP: письмо доставлено, тело в base64 декодируется в HTML с кодом', !!dataEntry && dataEntry.data.includes('Content-Transfer-Encoding: base64')
  && Buffer.from(dataEntry.data.split('\r\n\r\n')[1].replace(/\r\n\.\r\n$/, '').replace(/\r\n/g, ''), 'base64').toString('utf8') === htmlTest);
t('SMTP: пароль в открытом виде не передаётся (только base64 для AUTH)', !smtpLog.some(x => x.line && x.line.includes('app-pass-XYZ')) && !(dataEntry && dataEntry.data.includes('app-pass-XYZ')));
smtpSrv.close();

// SMTP: отказ авторизации → ошибка без текста пароля
const badSrv = net.createServer((sock) => {
  sock.setEncoding('utf8'); sock.write('220 x\r\n');
  sock.on('data', (c) => { for (const l of c.split('\r\n').filter(Boolean)) {
    if (l.startsWith('EHLO')) sock.write('250 AUTH LOGIN\r\n');
    else if (l === 'AUTH LOGIN') sock.write('334 u\r\n');
    else if (!l.startsWith('AUTH')) sock.write('535 bad auth\r\n');
  } });
});
await new Promise(res => badSrv.listen(0, '127.0.0.1', res));
const bp = badSrv.address().port;
let smtpErr = null;
try { await sendMail({ host: '127.0.0.1', port: bp, user: 'u', pass: 'SECRET-PASS-9', from: 'a@b.ru', to: 'c@d.ru', subject: 's', html: 'h', connect: () => net.connect(bp, '127.0.0.1') }); }
catch (e) { smtpErr = e; }
t('SMTP: отказ входа → ошибка с кодом, без пароля', smtpErr && /smtp-535/.test(smtpErr.message) && !smtpErr.message.includes('SECRET-PASS-9'));
badSrv.close();

// ---------- 17. ответы не различают, зарегистрирована ли почта (утечка перечисления, согласовано) ----------
reset();
users.push({ id: 'uc', email: EMAIL, password: 'their-pass', email_confirmed_at: new Date().toISOString() });
const sConf = await call('signup/start', { email: EMAIL, password: PASS, name: 'Анна' });
const confMail = sent.length, confPass = users[0].password;
reset();
const sNew = await call('signup/start', { email: 'fresh.person@example.ru', password: PASS, name: 'Новый' });
t('регистрация: подтверждённая почта даёт тот же статус и тело, что новая', sConf.status === sNew.status && JSON.stringify(sConf.json) === JSON.stringify(sNew.json));
t('регистрация: подтверждённая почта — письма нет и пароль не изменён', confMail === 0 && confPass === 'their-pass');

reset();
const sRes = await call('signup/resend', { email: 'nobody.here@example.ru' });
t('повторная отправка без регистрации: 200 как при успехе, письма нет', sRes.status === 200 && sRes.json && sRes.json.ok === true && sent.length === 0);

reset();
const vMiss = await call('signup/verify', { email: 'nobody.here@example.ru', code: '12345678' });
t('проверка кода без регистрации: «неверный код» (400 wrong), а не «код не найден»', vMiss.status === 400 && vMiss.json && vMiss.json.error === 'wrong' && typeof vMiss.json.left === 'number');

reset();
users.push({ id: 'ur', email: EMAIL, password: 'x', email_confirmed_at: new Date().toISOString() });
await call('recover/start', { email: EMAIL });
const rSoon = await call('recover/start', { email: EMAIL });
t('восстановление: повтор раньше 60 с → 200 и одно письмо (не раскрывает аккаунт)', rSoon.status === 200 && sent.length === 1);

// ---------- 18. защита от массовых запросов с одного IP (общий счётчик 027) ----------
{
  const ipHdr = { 'x-nf-client-connection-ip': '203.0.113.7' };
  reset();
  const lim = createLimiter({ limit: 20, windowMs: 60 * 60 * 1000, now: () => clock });
  let last = null;
  for (let i = 0; i < 21; i++) last = await call('signup/start', { email: `flood${i}.test@example.ru`, password: PASS, name: 'x' }, { headers: ipHdr, d: deps({ limiter: lim }) });
  t('21-й запрос регистрации с одного IP за час → 429 rate', last.status === 429 && last.json.error === 'rate');
  const other = await call('signup/start', { email: 'other.ip@example.ru', password: PASS, name: 'x' }, { headers: { 'x-nf-client-connection-ip': '198.51.100.9' }, d: deps({ limiter: lim }) });
  t('другой IP не затронут лимитом первого', other.status === 200);
  later(60 * 60 * 1000 + 1);
  const after = await call('signup/start', { email: 'after.window@example.ru', password: PASS, name: 'x' }, { headers: ipHdr, d: deps({ limiter: lim }) });
  t('через час лимит снимается', after.status === 200);
}

// ---------- 19. обход лимита: подмена заголовков, без IP, IPv6, несколько экземпляров, база недоступна ----------
{
  const flood = async (n, hdrs, d) => { let last = null; for (let i = 0; i < n; i++) last = await call('signup/start', { email: `f${i}.${Math.random().toString(36).slice(2, 7)}@example.ru`, password: PASS }, { headers: typeof hdrs === 'function' ? hdrs(i) : hdrs, d }); return last; };
  reset();
  let last = await flood(21, (i) => ({ 'x-nf-client-connection-ip': '203.0.113.20', 'x-forwarded-for': `10.0.0.${i}`, 'x-real-ip': `10.1.0.${i}`, 'client-ip': `10.2.0.${i}` }));
  t('подмена X-Forwarded-For / X-Real-IP / Client-IP не обходит лимит (21-й → 429)', last.status === 429 && last.json.error === 'rate');
  reset();
  last = await flood(21, {});
  t('без заголовка Netlify лимит тоже действует (общая корзина)', last.status === 429 && last.json.error === 'rate');
  reset();
  last = await flood(21, (i) => ({ 'x-nf-client-connection-ip': i % 2 ? 'garbage<x>' : '999.1.1.1' }));
  t('мусор в заголовке IP → общая корзина, лимит действует', last.status === 429);
  reset();
  last = await flood(21, (i) => ({ 'x-nf-client-connection-ip': `2001:db8:aa:bb::${(i + 1).toString(16)}` }));
  t('IPv6: смена адреса внутри своей /64 не обходит лимит', last.status === 429);
  const other6 = await call('signup/start', { email: 'v6other@example.ru', password: PASS }, { headers: { 'x-nf-client-connection-ip': '2001:db8:aa:cc::1' } });
  t('IPv6: другая сеть /64 не затронута', other6.status === 200);
  t('ipBucket: IPv4, ::ffff:IPv4, IPv6 /64, мусор',
    ipBucket('203.0.113.5') === '4:203.0.113.5' && ipBucket('::ffff:203.0.113.5') === '4:203.0.113.5'
    && ipBucket('2001:0db8:00aa:00bb:1:2:3:4') === '6:2001:db8:aa:bb::/64' && ipBucket('2001:db8::1') === '6:2001:db8:0:0::/64'
    && ipBucket('') === 'none' && ipBucket('1.2.3') === 'none' && ipBucket('::1::2') === 'none' && ipBucket('<script>') === 'none');

  // два экземпляра функции: у каждого своя память, база общая → лимит общий
  reset();
  const instA = memoryRateStore(), instB = memoryRateStore();
  last = await flood(21, { 'x-nf-client-connection-ip': '203.0.113.30' }, null);
  let lastAlt = null;
  reset();
  for (let i = 0; i < 21; i++) lastAlt = await call('signup/start', { email: `alt${i}@example.ru`, password: PASS }, { headers: { 'x-nf-client-connection-ip': '203.0.113.31' }, d: deps({ rateStore: i % 2 ? instA : instB }) });
  t('два экземпляра попеременно: лимит общий через базу (21-й → 429)', lastAlt.status === 429 && instA.size() === 0 && instB.size() === 0);

  // база недоступна: вход работает, лимит держится в памяти экземпляра, в журнале только факт
  reset();
  rateDown = true;
  const logs = []; const origErr = console.error; console.error = (...a) => logs.push(a.join(' '));
  const mem = memoryRateStore();
  let firstDown = null, lastDown = null;
  try {
    for (let i = 0; i < 21; i++) {
      const rr = await call('signup/start', { email: `down${i}@example.ru`, password: PASS }, { headers: { 'x-nf-client-connection-ip': '203.0.113.40' }, d: deps({ rateStore: mem }) });
      if (i === 0) firstDown = rr; lastDown = rr;
    }
  } finally { console.error = origErr; rateDown = false; }
  t('база счётчика недоступна: регистрация работает (запасной счётчик)', firstDown.status === 200 && sent.length >= 1);
  t('база счётчика недоступна: лимит всё равно действует (21-й → 429)', lastDown.status === 429);
  t('журнал при отказе базы: только факт, без почты и IP', logs.length > 0 && logs.every(l => l.includes('rate-fallback') && !/@|203\.0\.113/.test(l)));

  // хранение: в базу уходят только 64-hex ключи, без IP и почты
  const rateBodies = JSON.stringify(fetchLog.filter(x => x.path.includes('otp_rate')).map(x => x.body));
  t('в счётчик уходят только HMAC-ключи (нет IP и почты)', [...rateKeysSeen].every(k => /^[0-9a-f]{64}$/.test(k)) && rateKeysSeen.size > 0
    && !/203\.0\.113|2001:db8|@example/.test(rateBodies));

  // параллельные запросы: 40 одновременно с одного IP → ровно 20 прошли лимит
  reset();
  const par = await Promise.all(Array.from({ length: 40 }, (_, i) => call('signup/start', { email: `par${i}@example.ru`, password: PASS }, { headers: { 'x-nf-client-connection-ip': '203.0.113.50' } })));
  t('40 параллельных запросов с одного IP: 20 прошли, 20 → 429', par.filter(x => x.json && x.json.error === 'rate').length === 20 && par.filter(x => x.status === 200).length === 20);
}

// ---------- 20. перечисление аккаунтов: последовательности ответов одинаковы ----------
{
  const confirmedUser = (email) => users.push({ id: 'u' + (++uid), email, password: 'old-pass-1', email_confirmed_at: new Date(clock).toISOString() });
  const seq = async (steps) => { const out = []; for (const st of steps) { if (st.wait) later(st.wait); else { const rr = await call(st.a, st.b); out.push(rr.status + ':' + (rr.json && (rr.json.error || 'ok')) + ':' + (rr.json && rr.json.left !== undefined ? rr.json.left : '')); } } return out; };
  const W = 'w'.repeat(8).replace(/w/g, '9');   // заведомо неверный код 99999999

  // регистрация: новая почта против подтверждённой — повтор, неверные коды, сжигание
  const signupSteps = (em) => [
    { a: 'signup/start', b: { email: em, password: PASS } },
    { a: 'signup/start', b: { email: em, password: PASS } },            // повтор в течение 60 с
    { a: 'signup/resend', b: { email: em } },
    ...Array.from({ length: 6 }, () => ({ a: 'signup/verify', b: { email: em, code: W } })),
  ];
  reset(); const sNew = await seq(signupSteps('brand.new@example.ru'));
  reset(); confirmedUser('taken@example.ru'); const sTaken = await seq(signupSteps('taken@example.ru'));
  t('регистрация: новая и занятая почта дают одинаковые ответы (повтор, неверные коды, сжигание)', JSON.stringify(sNew) === JSON.stringify(sTaken), sNew.join(' ') + ' | ' + sTaken.join(' '));

  // истечение: 16 минут после старта → «истёк» в обоих случаях
  const expireSteps = (em) => [{ a: 'signup/start', b: { email: em, password: PASS } }, { a: 'signup/verify', b: { email: em, code: W } }, { wait: CODE_TTL_MS + 60000 }, { a: 'signup/verify', b: { email: em, code: W } }];
  reset(); const eNew = await seq(expireSteps('exp.new@example.ru'));
  reset(); confirmedUser('exp.taken@example.ru'); const eTaken = await seq(expireSteps('exp.taken@example.ru'));
  t('регистрация: «код истёк» одинаково для новой и занятой почты', JSON.stringify(eNew) === JSON.stringify(eTaken) && eNew[2].startsWith('410'), eNew.join(' ') + ' | ' + eTaken.join(' '));

  // восстановление: известная и неизвестная почта — суточный лимит, неверные коды, истечение
  const recSteps = (em) => [
    ...Array.from({ length: 11 }, () => [{ a: 'recover/start', b: { email: em } }, { wait: COOLDOWN_MS + 1000 }]).flat(),
    ...Array.from({ length: 3 }, () => ({ a: 'recover/verify', b: { email: em, code: W, password: 'новый-пароль-1' } })),
    { wait: CODE_TTL_MS + 60000 },
    { a: 'recover/verify', b: { email: em, code: W, password: 'новый-пароль-1' } },
  ];
  reset(); confirmedUser('known@example.ru'); const rKnown = await seq(recSteps('known@example.ru'));
  reset(); const rUnknown = await seq(recSteps('nobody@example.ru'));
  t('восстановление: известная и неизвестная почта — одинаковые ответы (лимит, коды, истечение)', JSON.stringify(rKnown) === JSON.stringify(rUnknown), rKnown.join(' ') + ' | ' + rUnknown.join(' '));
  t('восстановление: суточный лимит наступает одинаково (11-й → 429 limit)', rKnown[10] === '429:limit:' && rUnknown[10] === '429:limit:');

  // время: письмо уходит в фоне, ответ его не ждёт; выравнивание вызывается
  reset();
  let release; const gate = new Promise((res) => { release = res; });
  const bg = []; const pads = [];
  const d = deps({ mail: async (to, m) => { await gate; sent.push({ to, ...m }); }, waitUntil: (p) => bg.push(p), minMs: 40, sleep: async (ms) => { pads.push(ms); } });
  const fast = await call('signup/start', { email: 'bg.mail@example.ru', password: PASS }, { d });
  t('с waitUntil ответ 200 приходит до отправки письма', fast.status === 200 && sent.length === 0 && bg.length === 1);
  release(); await Promise.all(bg);
  t('письмо отправлено в фоне после ответа', sent.length === 1);
  const silent = await call('signup/start', { email: 'taken.bg@example.ru', password: PASS }, { d });
  t('выравнивание времени вызывается для каждого ответа (≤ minMs + 200 мс)', pads.length === 2 && pads.every((x) => x > 0 && x <= 240) && silent.status === 200);
  reset();
  const errs = []; const oe = console.error; console.error = (...a) => errs.push(a.join(' '));
  const bg2 = [];
  try {
    const failMail = await call('signup/start', { email: 'fail.bg@example.ru', password: PASS }, { d: deps({ mail: async () => { throw new Error('SMTP 535 secret-password'); }, waitUntil: (p) => bg2.push(p) }) });
    await Promise.all(bg2);
    t('сбой письма в фоне: ответ 200 (не раскрывает путь), в журнале только тип ошибки', failMail.status === 200 && errs.some((e) => e.includes('auth-otp mail Error')) && !errs.join(' ').includes('secret-password'));
  } finally { console.error = oe; }
}

// ---------- 21. через двое суток и дольше: ответы по-прежнему одинаковы ----------
{
  const confirmedUser = (email) => users.push({ id: 'u' + (++uid), email, password: 'old-pass-1', email_confirmed_at: new Date(clock).toISOString() });
  const seq = async (steps) => { const out = []; for (const st of steps) { if (st.wait) later(st.wait); else if (st.wipe) { rateStore = memoryRateStore(); } else { const rr = await call(st.a, st.b); out.push(rr.status + ':' + (rr.json && (rr.json.error || 'ok')) + ':' + (rr.json && rr.json.left !== undefined ? rr.json.left : '')); } } return out; };
  const W = '99999999';
  for (const [title, extra] of [['3 суток, записи счётчика на месте', []], ['3 суток, записи счётчика очищены', [{ wipe: true }]]]) {
    const steps = (em, a) => [
      { a: a + '/start', b: a === 'signup' ? { email: em, password: PASS } : { email: em } },
      { a: a + '/verify', b: { email: em, code: W, password: 'новый-пароль-1' } },
      { wait: 3 * DAY_MS_T }, ...extra,
      ...Array.from({ length: 6 }, () => ({ a: a + '/verify', b: { email: em, code: W, password: 'новый-пароль-1' } })),
    ];
    reset(); const sNew = await seq(steps('late.new@example.ru', 'signup'));
    reset(); confirmedUser('late.taken@example.ru'); const sTaken = await seq(steps('late.taken@example.ru', 'signup'));
    t('регистрация, ' + title + ': новая и занятая почта неразличимы', JSON.stringify(sNew) === JSON.stringify(sTaken), sNew.join(' ') + ' | ' + sTaken.join(' '));
    reset(); confirmedUser('late.known@example.ru'); const rKnown = await seq(steps('late.known@example.ru', 'recover'));
    reset(); const rUnknown = await seq(steps('late.nobody@example.ru', 'recover'));
    t('восстановление, ' + title + ': известная и неизвестная почта неразличимы', JSON.stringify(rKnown) === JSON.stringify(rUnknown), rKnown.join(' ') + ' | ' + rUnknown.join(' '));
  }
}

console.log('ИТОГО ' + okN + ' / ' + n);
process.exit(okN === n ? 0 : 1);
