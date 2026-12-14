// Симулятор на реальной функции OTP: 20 виртуальных пользователей, виртуальные часы, инвариант.
// Внешние вызовы поддельные (без сети). Инвариант: аккаунт подтверждён только после успешной проверки кода.
import { handle } from '../netlify/functions/auth-otp.mjs';
import { runSimulation } from '../tools/simulator/engine.mjs';
import { memoryRateStore } from '../netlify/lib/otp-rate.mjs';

const SRV = 'srv_service_role_' + 'k'.repeat(40);
const PEPPER = 'pepper_' + 'p'.repeat(40);
const HOST = 'deploy-preview-2--example-app.netlify.app';
let n = 0, okN = 0;
const t = (name, v) => { n++; if (v) okN++; console.log((v ? '✓ ' : '✗ ') + name); };


// ---------- поддельная база ----------
let users = [];      // {id,email,password,email_confirmed_at}
let rows = {};       // email_key -> row
let fetchLog = [];
let failNextPatch = false;
let uid = 0;

let rateStore = memoryRateStore();   // общий счётчик 027 в поддельной базе (виртуальные часы)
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
    const r = rateStore.hit(body.p_key, body.p_limit, body.p_window_s, clockMs);
    return reply(200, [{ allowed: r.ok, hits: r.hits, retry_after: r.retryAfterSec, last_hit: r.lastHit != null ? new Date(r.lastHit).toISOString() : null }]);
  }
  if (p === '/rest/v1/rpc/otp_rate_peek' && method === 'POST') {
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

let clockMs = Date.UTC(2026, 11, 13, 0, 0, 0);
const sent = [];
const verifiedOk = new Set();   // почты, по которым был верный код (истина для инварианта)
const env = { SUPABASE_URL: 'https://fake-test.supabase.test', SUPABASE_SERVICE_ROLE_KEY: SRV, OTP_PEPPER: PEPPER };
const deps = () => ({ env, fetch: fakeFetch, now: () => clockMs, context: { deploy: { context: 'deploy-preview' } },
  mail: async (to, m) => { sent.push({ to, ...m }); } });
async function call(action, body, ip) {
  const req = new Request('https://' + HOST + '/api/auth-otp/' + action, {
    method: 'POST', headers: { host: HOST, origin: 'https://' + HOST, 'content-type': 'application/json', 'x-nf-client-connection-ip': ip },
    body: JSON.stringify(body) });
  const r = await handle(req, deps());
  let j = null; try { j = await r.json(); } catch {}
  return { status: r.status, json: j };
}
const codeFor = (email) => { const m = [...sent].reverse().find(x => x.to.toLowerCase() === email.toLowerCase()); return m ? (m.html.match(/\b(\d{8})\b/) || [])[1] : null; };
const PASS = 'пароль-123';

const backend = {
  state: () => ({ confirmedEmails: users.filter(u => u.email_confirmed_at).map(u => u.email.toLowerCase()), verifiedOk: [...verifiedOk] }),
};
const scenario = {
  personas: Array.from({ length: 20 }, (_, i) => ({ id: 'user' + i, email: `sim${i}.person@example.ru`, ip: '203.0.113.' + (10 + i), activity: 0.25 })),
  actions: {
    signup: async (p, ctx) => {
      clockMs = ctx.now;
      const r = await call('signup/start', { email: p.email, password: PASS, name: p.id }, p.ip);
      // живой человек вводит код через 2–10 минут: это продолжение, а не случайный час
      return { status: r.status, followUp: { name: 'verify', afterMs: (2 + ctx.rng.int(0, 8)) * 60_000 } };
    },
    verify: async (p, { rng, now }) => {
      clockMs = now;
      const code = codeFor(p.email);
      const bad = !code || rng.chance(0.3);      // 30% ввода неверного кода
      const r = await call('signup/verify', { email: p.email, code: bad ? '00000000' : code }, p.ip);
      if (r.status === 200) verifiedOk.add(p.email.toLowerCase());
      return { status: r.status };
    },
    resend: async (p, ctx) => { clockMs = ctx.now; return call('signup/resend', { email: p.email }, p.ip); },
  },
  invariants: [{
    name: 'подтверждён только тот, кто прошёл верную проверку кода',
    check: (s) => s.confirmedEmails.every(e => s.verifiedOk.includes(e)) || 'аккаунт подтверждён без верного кода',
  }],
};
let userSnap = null;

// 1. Прогон 3 виртуальных дня: инвариант не нарушен, ошибок нет
const res = await runSimulation({ seed: 2026, days: 3, startMs: clockMs, scenario, backend });
if (process.env.SIM_DEBUG) { const h={}; for (const x of res.log) { const k=x.action+':'+(x.res&&x.res.status); h[k]=(h[k]||0)+1; } console.log(JSON.stringify(h)); console.log('sent', sent.length, 'users', users.length); }
t('симуляция OTP (3 дня, 20 пользователей): инвариант «подтверждение только по коду» не нарушен', res.violations.length === 0);
t('симуляция OTP: исключений нет', res.errors.length === 0);
t('симуляция OTP: действия выполнены (не пустой прогон)', res.log.length > 20);
const confirmed = backend.state().confirmedEmails.length;
t('симуляция OTP: часть пользователей подтвердилась (верные коды работают)', confirmed > 0);

// 2. Одинаковое зерно — одинаковый журнал (повторяемость): полный сброс состояния фейка
users = []; rows = {}; fetchLog = []; uid = 0; sent.length = 0; verifiedOk.clear(); rateStore = memoryRateStore();
clockMs = Date.UTC(2026, 11, 13, 0, 0, 0);
const res2 = await runSimulation({ seed: 2026, days: 3, startMs: clockMs, scenario, backend: { state: () => backend.state() } });
t('повтор того же зерна даёт тот же журнал', JSON.stringify(res.log.map(x => [x.persona, x.action, x.ok])) === JSON.stringify(res2.log.map(x => [x.persona, x.action, x.ok])));

console.log(`ИТОГО ${okN} / ${n}`);
process.exit(okN === n ? 0 : 1);
