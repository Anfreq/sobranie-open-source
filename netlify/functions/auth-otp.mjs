/* Серверная защита кода из письма (вариант A, см. migrations/OTP_SERVER_DESIGN.md).
   Код генерирует и проверяет только этот сервер. Supabase Auth не выдаёт и не принимает коды,
   поэтому прямой запрос к /auth/v1/verify с публичным ключом ничего не даёт.

   Ключ service_role и серверная соль (OTP_PEPPER) — только в переменных окружения Netlify.
   Функция работает только в Deploy Previews (тестовая база). В production она выключена (404).

   Правила:
   - код 8 цифр, живёт 15 минут, одноразовый;
   - 5 неверных вводов сжигают код (нужен новый код);
   - повторная отправка не чаще раза в 60 секунд;
   - не больше 10 кодов на почту за сутки (на каждый вид: регистрация и восстановление вместе);
   - в базе — только HMAC-хеш почты и кода, сами код и почта в открытом виде не хранятся;
   - на неизвестную почту восстановления письмо не отправляется, ответ одинаковый (без перечисления аккаунтов);
   - лимиты (60 с, 10 в сутки на почту; 20 в час на IP) считаются ОДИНАКОВО для любой почты, есть аккаунт или нет,
     в общем счётчике PostgreSQL (миграция 027, netlify/lib/otp-rate.mjs);
   - на почту без кода проверка отвечает как на почту с кодом: те же «осталось N», сжигание и «истёк»;
   - ответ выравнивается по времени, письмо уходит в фоне (context.waitUntil), чтобы время не выдавало аккаунт. */
import { createHmac, randomInt, timingSafeEqual } from 'node:crypto';
import { sendMail } from '../lib/smtp.mjs';
import { CODE_HTML } from '../lib/email-template.mjs';
import { createRate, memoryRateStore, rateKey, ipBucket } from '../lib/otp-rate.mjs';

export const CODE_LEN = 8;
export const CODE_TTL_MS = 15 * 60 * 1000;
export const COOLDOWN_MS = 60 * 1000;
export const CODE_MAX_FAILS = 5;
export const DAY_MS = 24 * 60 * 60 * 1000;
export const CODES_PER_DAY = 10;
// Горизонт «забывания»: через сутки после последней отправки код и его имитация отвечают как почта без кода.
// Меньше срока очистки счётчика (2 суток, миграция 027) — до горизонта записи счётчика всегда на месте.
export const CODE_FORGET_MS = DAY_MS;

const json = (status, obj) => new Response(JSON.stringify(obj), {
  status, headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store' },
});

export function normEmail(v) {
  const e = String(v || '').trim().toLowerCase();
  return e.length <= 254 && /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(e) ? e : null;
}
export function emailKey(pepper, email) {
  return createHmac('sha256', pepper).update('email:' + email).digest('hex');
}
export function codeHash(pepper, purpose, ek, code) {
  return createHmac('sha256', pepper).update(purpose + ':' + ek + ':' + code).digest('hex');
}
export function newCode() {
  return String(randomInt(0, 10 ** CODE_LEN)).padStart(CODE_LEN, '0');
}
function sameHex(a, b) {
  const x = Buffer.from(String(a || ''), 'hex'), y = Buffer.from(String(b || ''), 'hex');
  return x.length > 0 && x.length === y.length && timingSafeEqual(x, y);
}
const ms = (iso) => Date.parse(iso);
const iso = (t) => new Date(t).toISOString();

// Подпись письма: один и тот же HTML-шаблон. Для восстановления меняется только заголовок и текст.
export function renderMail(purpose, code) {
  if (!CODE_HTML.includes('{{ .Token }}')) throw new Error('template');
  let html = CODE_HTML.replace('{{ .Token }}', code);
  let subject = 'Код подтверждения «Собрание»';
  if (purpose === 'recovery') {
    const before = html;
    html = html.replace('Подтвердите почту', 'Смена пароля')
      .replace('Чтобы открыть аккаунт, введите этот код', 'Чтобы сменить пароль, введите этот код');
    if (html === before) throw new Error('template');
    subject = 'Код для смены пароля «Собрание»';
  }
  return { subject, html };
}

// Все обращения к Supabase — только через service_role: Admin API, PostgREST и функцию auth_otp_lookup.
export function supa(env, fetchFn) {
  const base = String(env.SUPABASE_URL).replace(/\/+$/, '');
  const key = env.SUPABASE_SERVICE_ROLE_KEY;
  const hdr = { apikey: key, Authorization: 'Bearer ' + key, 'Content-Type': 'application/json' };
  async function call(path, { method = 'GET', body, prefer } = {}) {
    const headers = prefer ? { ...hdr, Prefer: prefer } : hdr;
    const r = await fetchFn(base + path, { method, headers, body: body !== undefined ? JSON.stringify(body) : undefined });
    const txt = await r.text();
    let j = null; try { j = txt ? JSON.parse(txt) : null; } catch { j = null; }
    return { status: r.status, ok: r.ok, json: j };
  }
  const fail = (what) => new Error('supabase-' + what);
  return {
    async lookup(email) {
      const r = await call('/rest/v1/rpc/auth_otp_lookup', { method: 'POST', body: { p_email: email } });
      if (!r.ok) throw fail('lookup');
      const row = Array.isArray(r.json) ? r.json[0] : null;
      return row ? { id: row.id, confirmed: !!row.confirmed } : null;
    },
    async createUser(email, password) {
      const r = await call('/auth/v1/admin/users', { method: 'POST', body: { email, password, email_confirm: false } });
      if (r.status === 422 || r.status === 409) return null;           // почта уже занята
      if (!r.ok) throw fail('create');
      return r.json && r.json.id;
    },
    async updateUser(id, body) {
      const r = await call('/auth/v1/admin/users/' + encodeURIComponent(id), { method: 'PUT', body });
      if (!r.ok) throw fail('update');
    },
    async getRow(ek) {
      const r = await call('/rest/v1/auth_otp?email_key=eq.' + ek + '&select=*');
      if (!r.ok) throw fail('db');
      return Array.isArray(r.json) && r.json[0] ? r.json[0] : null;
    },
    async upsertRow(row) {
      const r = await call('/rest/v1/auth_otp?on_conflict=email_key', { method: 'POST', body: row, prefer: 'resolution=merge-duplicates,return=minimal' });
      if (!r.ok) throw fail('db');
    },
    // обновление только если версия не менялась (защита от гонки параллельных попыток)
    async patchRow(ek, version, patch) {
      const r = await call('/rest/v1/auth_otp?email_key=eq.' + ek + '&version=eq.' + version, { method: 'PATCH', body: patch, prefer: 'return=representation' });
      if (!r.ok) throw fail('db');
      return Array.isArray(r.json) && r.json.length > 0;
    },
    async rateHit(key, limit, windowS) {
      const r = await call('/rest/v1/rpc/otp_rate_hit', { method: 'POST', body: { p_key: key, p_limit: limit, p_window_s: windowS } });
      const row = r.ok && Array.isArray(r.json) ? r.json[0] : null;
      if (!row) throw fail('rate');
      return { ok: !!row.allowed, hits: row.hits, retryAfterSec: row.retry_after, lastHit: row.last_hit ? ms(row.last_hit) : null };
    },
    async ratePeek(key) {
      const r = await call('/rest/v1/rpc/otp_rate_peek', { method: 'POST', body: { p_key: key } });
      if (!r.ok || !Array.isArray(r.json)) throw fail('rate');
      const row = r.json[0];
      return row ? { hits: row.hits, windowStart: ms(row.window_start), lastHit: row.last_hit ? ms(row.last_hit) : null } : null;
    },
    async deleteRow(ek) {
      const r = await call('/rest/v1/auth_otp?email_key=eq.' + ek, { method: 'DELETE', prefer: 'return=minimal' });
      if (!r.ok) throw fail('db');
    },
  };
}

// Выпуск кода: кулдаун, суточный лимит, сохранение хеша, письмо.
async function issue(ctx, { ek, email, purpose, userId, row }) {
  const { now, pepper, db, mail } = ctx;
  if (row && now - ms(row.last_sent_at) < COOLDOWN_MS) {
    // восстановление: письмо уже ушло раньше — отвечаем как при успехе (иначе 429 раскрывает аккаунт)
    if (purpose === 'recovery') return json(200, { ok: true, retry_after: Math.ceil((ms(row.last_sent_at) + COOLDOWN_MS - now) / 1000) });
    return json(429, { error: 'cooldown', retry_after: Math.ceil((ms(row.last_sent_at) + COOLDOWN_MS - now) / 1000) });
  }
  const inWindow = row && now - ms(row.day_start) < DAY_MS;
  const dayStart = inWindow ? ms(row.day_start) : now;
  const count = inWindow ? row.issued_count : 0;
  if (count >= CODES_PER_DAY) return json(429, { error: 'limit' });
  const code = newCode();
  await db.upsertRow({
    email_key: ek, purpose, user_id: userId,
    code_hash: codeHash(pepper, purpose, ek, code),
    expires_at: iso(now + CODE_TTL_MS), fails: 0,
    last_sent_at: iso(now), day_start: iso(dayStart), issued_count: count + 1,
    version: (row ? row.version : 0) + 1,
  });
  const sending = Promise.resolve().then(() => mail(email, renderMail(purpose, code)));
  if (ctx.waitUntil) {
    // письмо в фоне: ответ не ждёт SMTP, поэтому время ответа одинаково для любой почты
    ctx.waitUntil(sending.catch((e) => console.error('auth-otp mail', e && e.name)));
    return json(200, { ok: true, retry_after: COOLDOWN_MS / 1000 });
  }
  try {
    await sending;
  } catch {
    return json(502, { error: 'mail' });   // текст ошибки почты наружу не отдаём
  }
  return json(200, { ok: true, retry_after: COOLDOWN_MS / 1000 });
}

// Лимиты на почту — до любой проверки аккаунта, одинаково для всех: 1 письмо в 60 с и 10 в сутки на вид.
// Восстановление при кулдауне отвечает 200 (как раньше), регистрация — 429 с таймером.
async function mailGate(ctx, kind, ek) {
  const c = await ctx.rate.hit(rateKey(ctx.pepper, 'cool:' + kind, ek), 1, COOLDOWN_MS / 1000);
  if (!c.ok) {
    return kind === 'recovery' ? json(200, { ok: true, retry_after: c.retryAfterSec })
                               : json(429, { error: 'cooldown', retry_after: c.retryAfterSec });
  }
  const d = await ctx.rate.hit(rateKey(ctx.pepper, 'day:' + kind, ek), CODES_PER_DAY, DAY_MS / 1000);
  if (!d.ok) return json(429, { error: 'limit' });
  return null;
}

// Почта без действующего кода этого вида: те же ответы, что у почты с кодом. Счёт неверных вводов,
// сжигание после 5 и «истёк» через 15 минут после последней разрешённой отправки — по общему счётчику.
async function noCodeAnswer(ctx, ek, purpose) {
  const { pepper, rate, now } = ctx;
  const s = await rate.peek(rateKey(pepper, 'cool:' + purpose, ek));
  let since = s && s.lastHit != null ? s.lastHit : 0;
  if (since && now - since >= CODE_FORGET_MS) since = 0;   // после горизонта — как будто кода не было
  const fk = rateKey(pepper, 'vfail:' + purpose, ek + ':' + since);
  const f = await rate.peek(fk);
  if (f && f.hits >= CODE_MAX_FAILS && f.windowStart + DAY_MS > now) return json(423, { error: 'burned' });
  if (since && now - since >= CODE_TTL_MS) return json(410, { error: 'expired' });
  const h = await rate.hit(fk, CODE_MAX_FAILS, DAY_MS / 1000);
  const left = Math.max(0, CODE_MAX_FAILS - h.hits);
  if (left === 0) return json(423, { error: 'burned' });
  return json(400, { error: 'wrong', left });
}

// Проверка кода: счётчик неверных попыток, срок, одноразовость. onMatch — что сделать после верного кода.
async function checkCode(ctx, { ek, purpose, code, password }, onMatch) {
  const { now, pepper, db } = ctx;
  if (!new RegExp('^\\d{' + CODE_LEN + '}$').test(code)) return json(400, { error: 'format' });
  let row = await db.getRow(ek);
  // нет ожидающего кода: те же ответы, что при коде, чтобы не раскрывать наличие регистрации
  if (!row || row.purpose !== purpose) return noCodeAnswer(ctx, ek, purpose);
  // старый код за горизонтом: удаляем и отвечаем как почта без кода (иначе «истёк» навсегда выдаёт аккаунт)
  if (now - ms(row.last_sent_at) >= CODE_FORGET_MS) { await db.deleteRow(ek); return noCodeAnswer(ctx, ek, purpose); }
  if (row.fails >= CODE_MAX_FAILS) return json(423, { error: 'burned' });
  if (now >= ms(row.expires_at)) return json(410, { error: 'expired' });
  if (!sameHex(codeHash(pepper, purpose, ek, code), row.code_hash)) {
    // неверный код: увеличиваем счётчик с проверкой версии; при гонке перечитываем и повторяем
    let left = null;
    for (let attempt = 0; attempt < 3 && left === null; attempt++) {
      const fails = row.fails + 1;
      const patch = { fails, version: row.version + 1 };
      if (fails >= CODE_MAX_FAILS) patch.expires_at = iso(now);   // сжечь код
      if (await db.patchRow(ek, row.version, patch)) left = Math.max(0, CODE_MAX_FAILS - fails);
      else { row = await db.getRow(ek); if (!row || row.purpose !== purpose) return noCodeAnswer(ctx, ek, purpose); }
    }
    if (left === null) return json(503, { error: 'busy' });
    if (left === 0) return json(423, { error: 'burned' });
    return json(400, { error: 'wrong', left });
  }
  // верный код: сначала удаляем (одноразовость), потом меняем аккаунт
  await db.deleteRow(ek);
  try {
    await onMatch(row, password);
  } catch {
    return json(502, { error: 'account' });
  }
  return json(200, { ok: true });
}

async function signupStart(ctx, body) {
  const email = normEmail(body.email);
  if (!email) return json(400, { error: 'email' });
  const password = typeof body.password === 'string' ? body.password : '';
  if (password.length < 6 || password.length > 72) return json(400, { error: 'password' });
  const ek = emailKey(ctx.pepper, email);
  const gate = await mailGate(ctx, 'signup', ek);
  if (gate) return gate;
  const row = await ctx.db.getRow(ek);
  const acc = await ctx.supa.lookup(email);
  let userId;
  if (acc) {
    // можно начать заново только для своего неподтверждённого аккаунта (тот же пользователь, что выпустил код)
    // чужая или подтверждённая почта: тот же ответ, что при успехе, без письма и без смены пароля (нет перечисления аккаунтов)
    if (acc.confirmed || !row || row.purpose !== 'signup' || row.user_id !== acc.id) return json(200, { ok: true, retry_after: COOLDOWN_MS / 1000 });
    await ctx.supa.updateUser(acc.id, { password });
    userId = acc.id;
  } else {
    userId = await ctx.supa.createUser(email, password);
    if (!userId) return json(200, { ok: true, retry_after: COOLDOWN_MS / 1000 });   // почта уже занята: тот же ответ
  }
  return issue(ctx, { ek, email, purpose: 'signup', userId, row });
}

async function signupResend(ctx, body) {
  const email = normEmail(body.email);
  if (!email) return json(400, { error: 'email' });
  const ek = emailKey(ctx.pepper, email);
  const gate = await mailGate(ctx, 'signup', ek);
  if (gate) return gate;
  const row = await ctx.db.getRow(ek);
  if (!row || row.purpose !== 'signup') return json(200, { ok: true, retry_after: COOLDOWN_MS / 1000 });   // без регистрации: тот же ответ
  return issue(ctx, { ek, email, purpose: 'signup', userId: row.user_id, row });
}

async function signupVerify(ctx, body) {
  const email = normEmail(body.email);
  if (!email) return json(400, { error: 'email' });
  const ek = emailKey(ctx.pepper, email);
  const code = String(body.code || '').replace(/\s/g, '');
  return checkCode(ctx, { ek, purpose: 'signup', code }, async (row) => {
    await ctx.supa.updateUser(row.user_id, { email_confirm: true });
  });
}

async function recoverStart(ctx, body) {
  const email = normEmail(body.email);
  if (!email) return json(400, { error: 'email' });
  const ek = emailKey(ctx.pepper, email);
  const gate = await mailGate(ctx, 'recovery', ek);
  if (gate) return gate;
  const acc = await ctx.supa.lookup(email);
  // на неизвестную почту письмо не отправляем, но ответ тот же самый
  if (!acc || !acc.confirmed) return json(200, { ok: true, retry_after: COOLDOWN_MS / 1000 });
  const row = await ctx.db.getRow(ek);
  return issue(ctx, { ek, email, purpose: 'recovery', userId: acc.id, row });
}

async function recoverVerify(ctx, body) {
  const email = normEmail(body.email);
  if (!email) return json(400, { error: 'email' });
  const password = typeof body.password === 'string' ? body.password : '';
  // пароль проверяем ДО кода: ошибка формата не должна сжигать код
  if (password.length < 6 || password.length > 72) return json(400, { error: 'password' });
  const ek = emailKey(ctx.pepper, email);
  const code = String(body.code || '').replace(/\s/g, '');
  return checkCode(ctx, { ek, purpose: 'recovery', code, password }, async (row, pw) => {
    await ctx.supa.updateUser(row.user_id, { password: pw });
  });
}

// Действия, которые отправляют письма или создают аккаунты: на них действует лимит с одного IP
const LIMITED_ACTIONS = new Set(['signup/start', 'signup/resend', 'recover/start']);
export const LIMIT_PER_HOUR = 20;
const defaultRateStore = memoryRateStore();   // запасной счётчик экземпляра, если база недоступна
const sleep = (t) => new Promise((r) => setTimeout(r, t));

const ROUTES = {
  'signup/start': signupStart,
  'signup/resend': signupResend,
  'signup/verify': signupVerify,
  'recover/start': recoverStart,
  'recover/verify': recoverVerify,
};

// Основной обработчик. deps: { env, fetch, now, context, mail? } — для тестов подменяются.
export async function handle(req, deps) {
  const ctxName = deps.context && deps.context.deploy && deps.context.deploy.context;
  if (ctxName !== 'deploy-preview') return json(404, { error: 'off' });   // в production функция выключена
  const env = deps.env;
  if (!env.SUPABASE_URL || !env.SUPABASE_SERVICE_ROLE_KEY || !env.OTP_PEPPER || env.OTP_PEPPER.length < 32) {
    return json(503, { error: 'config' });
  }
  if (req.method !== 'POST') return json(405, { error: 'method' });
  const origin = req.headers.get('origin');
  const host = req.headers.get('host');
  if (origin && host && new URL(origin).host !== host) return json(403, { error: 'origin' });
  const action = new URL(req.url).pathname.replace(/^\/api\/auth-otp\//, '').replace(/\/+$/, '');
  const fn = ROUTES[action];
  if (!fn) return json(404, { error: 'route' });
  let body;
  try {
    const txt = await req.text();
    if (txt.length > 4096) return json(413, { error: 'size' });
    body = JSON.parse(txt || '{}');
  } catch {
    return json(400, { error: 'json' });
  }
  const client = supa(env, deps.fetch);   // таблица auth_otp, счётчик 027 и Admin API — один клиент
  const now = deps.now();
  const rate = createRate({
    remote: client, store: deps.rateStore || defaultRateStore, now: () => now,
    onFallback: () => console.error('auth-otp rate-fallback'),   // только факт, без данных
  });
  const ctx = { now, pepper: env.OTP_PEPPER, supa: client, db: client, mail: deps.mail, rate, waitUntil: deps.waitUntil };
  const started = Date.now();
  let resp;
  // защита от массовых запросов: лимит на сеть клиента для действий, которые шлют письма или создают аккаунты.
  // IP — только из заголовка Netlify; без него — общая корзина 'none' (лимит тоже действует).
  if (LIMITED_ACTIONS.has(action)) {
    const r = await rate.hit(rateKey(env.OTP_PEPPER, 'ip:' + action, ipBucket(req.headers.get('x-nf-client-connection-ip'))), LIMIT_PER_HOUR, 3600);
    if (!r.ok) resp = json(429, { error: 'rate', retry_after: r.retryAfterSec });
  }
  if (!resp) resp = await fn(ctx, body || {});
  // выравнивание времени ответа: путь с аккаунтом и без него неразличим по времени
  if (deps.minMs) {
    const target = deps.minMs + randomInt(0, 200);
    const spent = Date.now() - started;
    if (spent < target) await (deps.sleep || sleep)(target - spent);
  }
  return resp;
}

function smtpMailer(env) {
  return async (to, { subject, html }) => {
    await sendMail({
      user: env.SMTP_USER, pass: env.SMTP_PASS,
      from: env.SMTP_FROM || env.SMTP_USER, to, subject, html,
    });
  };
}

export default async (req, context) => {
  try {
    const env = process.env;
    return await handle(req, {
      env, fetch: globalThis.fetch, now: () => Date.now(), context,
      mail: smtpMailer(env),
      minMs: 900,
      waitUntil: context && typeof context.waitUntil === 'function' ? (p) => context.waitUntil(p) : undefined,
    });
  } catch (e) {
    console.error('auth-otp', e && e.name);   // только тип ошибки, без текста и данных
    return json(500, { error: 'server' });
  }
};

export const config = { path: '/api/auth-otp/*' };
