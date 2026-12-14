// Самопроверка лимитов провайдера без Groq: подменяем fetch, ключ фиктивный (не настоящий).
process.env.GROQ_API_KEY = 'gsk_' + 'x'.repeat(48); process.env.IHTI_EVAL_MAX = '3';
let n = 0, mode = 'ok';
globalThis.fetch = async () => { n++; if (mode === '429') return new Response('{"error":{"code":"rate_limit_exceeded"}}', { status: 429 });
  return new Response(JSON.stringify({ choices: [{ message: { content: '{"say":"Привет","actions":[]}' } }] }), { status: 200 }); };
const P = (await import('./provider.mjs?' + Date.now())).default; const p = new P();
const _sleep = setTimeout; let fails = 0; const ok = (c, m) => { console.log((c ? 'OK  ' : 'FAIL') + ' ' + m); if (!c) fails++; };
for (let i = 0; i < 3; i++) { const r = await p.callApi('привет', { vars: {} }); ok(r.output && JSON.parse(r.output).say, 'запрос ' + (i + 1) + ' прошёл'); }
const r4 = await p.callApi('привет', { vars: {} }); ok(/предел 3/.test(r4.error || ''), 'четвёртый запрос остановлен лимитом');
const before = n; await p.callApi('привет', { vars: {} }); ok(n === before, 'после лимита в Groq не ходит');
const P2 = (await import('./provider.mjs?b' + Date.now())).default; const p2 = new P2(); mode = '429'; process.env.IHTI_EVAL_MAX = '30';
const a = await p2.callApi('привет', { vars: {} }); ok(/автостоп|Groq ответил/.test(a.error || ''), '429 от Groq → автостоп: ' + a.error);
const c0 = n; const b = await p2.callApi('привет', { vars: {} }); ok(n === c0 && /автостоп/.test(b.error || ''), 'после 429 больше ни одного запроса');
delete process.env.GROQ_API_KEY; const P3 = (await import('./provider.mjs?c' + Date.now())).default;
const s = await new P3().callApi('x', {}); ok(/нет в GitHub Secrets/.test(s.error || ''), 'без ключа — пропуск без запросов');
console.log(`ИТОГО ${8 - fails} / 8`); process.exit(fails ? 1 : 0);
