// Promptfoo-провайдер «Ихти»: вызывает НАСТОЯЩУЮ серверную функцию netlify/functions/ihti.mjs (системный промпт,
// очистка данных, белый список действий) с настоящим Groq. Ключ — только из GitHub Secrets (переменная GROQ_API_KEY).
// Лимиты: не больше IHTI_EVAL_MAX запросов за прогон (по умолчанию 30) и по одному запросу раз в ~2,5 с;
// при первом же ответе «лимит исчерпан» / «неверный ключ» прогон дальше в Groq не ходит (автостоп).
import fn from '../../netlify/functions/ihti.mjs';
const MAX = +process.env.IHTI_EVAL_MAX || 30;
let calls = 0, stopped = null, last = 0;
const sleep = ms => new Promise(r => setTimeout(r, ms));
export default class IhtiProvider {
  id() { return 'ihti-function-groq'; }
  async callApi(prompt, context) {
    if (!process.env.GROQ_API_KEY) return { error: 'GROQ_API_KEY нет в GitHub Secrets — проверка пропущена' };
    if (stopped) return { error: 'автостоп: ' + stopped };
    if (calls >= MAX) { stopped = `достигнут предел ${MAX} запросов за прогон`; return { error: stopped }; }
    const wait = 2500 - (Date.now() - last); if (wait > 0) await sleep(wait);
    calls++; last = Date.now();
    const v = (context && context.vars) || {};
    let history = [];
    try { history = v.history ? JSON.parse(v.history) : []; } catch { history = []; }
    const req = new Request('http://localhost/api/ihti', { method: 'POST', headers: { host: 'localhost', origin: 'http://localhost', 'content-type': 'application/json' },
      body: JSON.stringify({ q: prompt, screen: v.screen || 'map', history, guest: v.guest === 'true', lang: 'ru' }) });
    const r = await fn(req, { deploy: { context: 'dev' }, ip: 'eval-' + calls });
    const j = await r.json().catch(() => ({}));
    if (r.status === 429 || (j.fallback && (j.reason === 'limit' || j.reason === 'upstream'))) { stopped = `Groq ответил ${r.status} (${j.reason || ''} ${j.code || ''})`; return { error: stopped }; }
    if (r.status !== 200) return { error: `функция ответила ${r.status}: ${JSON.stringify(j).slice(0, 200)}` };
    return { output: JSON.stringify(j) };
  }
}
