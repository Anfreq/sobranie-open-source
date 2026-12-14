// Мост для E2E: вызывает НАСТОЯЩИЙ обработчик netlify/functions/auth-otp.mjs (handle) с локальными зависимостями.
// Почта не уходит наружу: письмо пишется в файл E2E_MAIL_FILE, тест читает код из него, как пользователь из ящика.
// Только для тестов: NODE_TLS_REJECT_UNAUTHORIZED=0 нужен, т.к. тестовый Supabase-стенд работает на самоподписанном сертификате.
import http from 'node:http';
import fs from 'node:fs';
import { handle } from '../netlify/functions/auth-otp.mjs';

const PORT = Number(process.env.BRIDGE_PORT);
const MAIL = process.env.E2E_MAIL_FILE;
const env = {
  SUPABASE_URL: process.env.E2E_SUPABASE_URL,
  SUPABASE_SERVICE_ROLE_KEY: process.env.E2E_SERVICE_KEY,
  OTP_PEPPER: process.env.E2E_PEPPER,
};
const mail = async (to, { subject, html }) => {
  fs.appendFileSync(MAIL, JSON.stringify({ to, subject, html }) + '\n');
};

http.createServer(async (req, res) => {
  const chunks = [];
  for await (const c of req) chunks.push(c);
  const host = req.headers.host || '127.0.0.1';
  const headers = new Headers();
  for (const [k, v] of Object.entries(req.headers)) {
    if (typeof v === 'string' && k !== 'host' && k !== 'content-length') headers.set(k, v);
  }
  try {
    const r = await handle(
      new Request(`http://${host}${req.url}`, { method: req.method, headers, body: chunks.length ? Buffer.concat(chunks) : undefined }),
      { env, fetch: globalThis.fetch, now: () => Date.now(), context: { deploy: { context: 'deploy-preview' } }, mail },   // контекст как у Netlify Deploy Preview (в production функция выключена)
    );
    res.writeHead(r.status, { 'content-type': r.headers.get('content-type') || 'application/json' });
    res.end(Buffer.from(await r.arrayBuffer()));
  } catch (e) {
    console.error('bridge', e && e.name);   // только тип ошибки
    res.writeHead(500, { 'content-type': 'application/json' });
    res.end('{"error":"server"}');
  }
}).listen(PORT, '127.0.0.1');
