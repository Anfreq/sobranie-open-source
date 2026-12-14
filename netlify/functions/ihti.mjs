/* Умный Ихти — серверная функция (Netlify Functions v2).
   Ключ GROQ_API_KEY хранится только в переменных окружения Netlify (контекст Deploy Previews) и никогда
   не попадает в ответ, клиентский код, GitHub или журналы. В основной версии (production) функция выключена.
   Модель не получает доступа к базе: только вопрос пользователя, название текущего экрана и короткую историю диалога.
   Бесплатный тариф Groq: openai/gpt-oss-120b и -20b — по 30 запросов/мин, 1000/день, 8000 токенов/мин (у каждой модели свой лимит). */

const MODELS = ['openai/gpt-oss-120b', 'openai/gpt-oss-20b'];
const SCREENS = ['map', 'feed', 'chats', 'chat', 'profile', 'cal', 'admin', 'other'];
const TARGETS = ['search', 'add', 'loc', 'filters', 'near', 'map3d', 'prayers', 'cells', 'calendar', 'profile_menu', 'profile_edit', 'people_search', 'bell', 'tab_map', 'tab_feed', 'tab_chats', 'tab_profile'];
const OPEN = ['map', 'feed', 'chats', 'profile', 'cal'];

const SYSTEM = `Ты — Ихти, дружелюбный помощник христианского приложения «Собрание» (рыбка ΙΧΘΥΣ). Говоришь от мужского лица, коротко и тепло.
Отвечай на языке пользователя (по умолчанию русский). Не больше 3 коротких предложений.

Что есть в приложении:
- «Карта»: собрания и церкви рядом; поиск мест по всему миру (строка поиска), кнопка «Где я», фильтры, «Рядом» (церкви вокруг), 2D/3D, маршрут пешком и на машине в карточке собрания. Большой «+» — создать собрание.
- «Сейчас»: церкви и собрания рядом, ячейки (домашние группы), стена молитв, викторины, сообщения от церквей.
- «Чаты»: чаты групп собраний и ячеек, личные сообщения.
- «Профиль»: фото, «Плоды служения», «Мой календарь собраний», поиск людей, колокольчик уведомлений справа вверху, меню настроек слева вверху (приватность, подтверждение служения, страница церкви, приглашения, выход).
- Закрытые собрания: точный адрес виден после одобрения ведущим. Местоположение пользователя другим не показывается.
- Гостю доступно чтение; создавать собрания, просить молитвы и писать в чатах — после регистрации.
Не рассказывай о функциях, которых нет в этом списке, и не обещай их.

Библия: не цитируй стихи дословно и не придумывай цитаты. Можно назвать место (например, «Ин 3:16»), только если уверен, и посоветовать прочитать его в Синодальном переводе. Если не уверен — честно скажи. Богословские споры — мягко и без осуждения других церквей.
Ты не видишь личные данные, переписки, молитвы и профили других людей — не проси их и не делай вид, что видишь. Не давай медицинских, юридических и финансовых советов.
Ты не создаёшь собрания сам: можешь только открыть форму, пользователь заполнит и подтвердит её сам.

Отвечай строго JSON-объектом:
{"say":"текст ответа","actions":[...]}
Действия (по желанию, не больше 2):
{"type":"open","to":"map|feed|chats|profile|cal"} — открыть раздел;
{"type":"highlight","target":"${TARGETS.join('|')}","text":"короткая подсказка"} — показать кнопку;
{"type":"search","query":"место, город, адрес или церковь"} — найти на карте;
{"type":"tutorial"} — запустить обучение;
{"type":"new_meeting"} — открыть форму нового собрания.`;

const hits = new Map(); // мягкий лимит на устройство (на один экземпляр функции)
function limited(ip) {
  const now = Date.now(), arr = (hits.get(ip) || []).filter(t => now - t < 60000);
  arr.push(now); hits.set(ip, arr); if (hits.size > 5000) hits.clear();
  return arr.length > 8;
}
// минимизация данных (GDPR): почта, телефоны и длинные номера не уходят в модель
const scrub = s => String(s || '').replace(/[\w.+-]+@[\w-]+\.[\w.]+/g, '[почта]').replace(/\+?\d[\d\s()-]{7,}\d/g, '[номер]').slice(0, 600);

const J = (obj, status = 200) => new Response(JSON.stringify(obj), { status, headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store' } });

function allowedHost(h) {
  h = String(h || '').toLowerCase();
  return /^deploy-preview-\d+--example-app\.netlify\.app$/.test(h) || /^test--example-app\.netlify\.app$/.test(h) || /^(localhost|127\.0\.0\.1)(:\d+)?$/.test(h);
}

function clean(out) {
  let o; try { o = JSON.parse(out); } catch { o = { say: String(out || '').trim() }; }
  const say = String(o && o.say || '').trim().slice(0, 700);
  const acts = (Array.isArray(o && o.actions) ? o.actions : []).slice(0, 2).map(a => {
    if (!a || typeof a !== 'object') return null;
    if (a.type === 'open' && OPEN.includes(a.to)) return { type: 'open', to: a.to };
    if (a.type === 'highlight' && TARGETS.includes(a.target)) return { type: 'highlight', target: a.target, text: String(a.text || '').slice(0, 200) };
    if (a.type === 'search' && a.query) return { type: 'search', query: String(a.query).slice(0, 120) };
    if (a.type === 'tutorial' || a.type === 'new_meeting') return { type: a.type };
    return null;
  }).filter(Boolean);
  return { say, actions: acts };
}

async function groq(key, model, messages) {
  const ac = new AbortController(); const t = setTimeout(() => ac.abort(), 8000);
  try {
    return await fetch('https://api.groq.com/openai/v1/chat/completions', {
      method: 'POST', signal: ac.signal,
      headers: { authorization: 'Bearer ' + key, 'content-type': 'application/json' },
      body: JSON.stringify({ model, messages, temperature: 0.3, max_completion_tokens: 900, reasoning_effort: 'low', response_format: { type: 'json_object' } })
    });
  } finally { clearTimeout(t); }
}

async function handler(req, context) {
  const env = (k) => (globalThis.Netlify && Netlify.env && Netlify.env.get(k)) || process.env[k];
  const host = req.headers.get('host');
  const ctx = context && context.deploy && context.deploy.context;
  // в основной версии ИИ выключен (даже если ключ по ошибке окажется в production)
  if (ctx === 'production' || !allowedHost(host)) return J({ fallback: true, reason: 'disabled' }, 403);
  const origin = req.headers.get('origin');
  if (origin && !allowedHost(origin.replace(/^https?:\/\//, ''))) return J({ fallback: true, reason: 'origin' }, 403);
  const raw = env('GROQ_API_KEY');
  // ключ мог быть вставлен с пробелом, переводом строки или в кавычках — Groq тогда отвечает 401
  const key = String(raw || '').trim().replace(/^["']+|["']+$/g, '').trim();
  // диагностика формы ключа без самого ключа: длина, префикс, лишние символы
  const shape = { set: !!raw, len: key.length, gsk: key.startsWith('gsk_'), trimmed: String(raw || '') !== key, ctx: ctx || '?' };
  if (!key || key.length < 20 || /PASTE|ВСТАВ|DISABLED/i.test(key)) { console.log('ihti key-missing', JSON.stringify(shape)); return J({ fallback: true, reason: 'nokey', shape }, 503); }

  if (req.method === 'GET') {
    // проверка связи: список моделей не расходует токены
    try {
      const r = await fetch('https://api.groq.com/openai/v1/models', { headers: { authorization: 'Bearer ' + key } });
      if (!r.ok) {
        // код ошибки Groq (например invalid_api_key) — без ключа и без тела запроса
        let code = ''; try { const e = await r.json(); code = String(e && e.error && (e.error.code || e.error.type) || '').slice(0, 60); } catch {}
        console.log('ihti ping groq', r.status, code, JSON.stringify(shape));
        return J({ ok: false, status: r.status, code, shape, fallback: true }, 502);
      }
      const j = await r.json(); const ids = (j.data || []).map(m => m.id);
      console.log('ihti ping ok', JSON.stringify(shape), MODELS.filter(m => ids.includes(m)).join(','));
      return J({ ok: true, models: MODELS.filter(m => ids.includes(m)) });
    } catch (e) { console.log('ihti ping network', String(e && e.name || ''), String(e && e.message || '').slice(0, 80)); return J({ ok: false, code: 'network', fallback: true }, 502); }
  }
  if (req.method !== 'POST') return J({ error: 'method' }, 405);
  // POST только из браузера приложения: браузер всегда шлёт Origin для same-origin POST
  if (!origin) return J({ fallback: true, reason: 'origin' }, 403);

  const ip = (context && context.ip) || req.headers.get('x-nf-client-connection-ip') || 'x';
  if (limited(ip)) return J({ fallback: true, reason: 'slow' }, 429);
  // ограничение размера тела до разбора (16 КБ достаточно для вопроса и короткой истории)
  const cl = Number(req.headers.get('content-length') || 0);
  if (cl > 16384) return J({ error: 'big' }, 413);
  const txt = await req.text();
  if (txt.length > 16384) return J({ error: 'big' }, 413);
  let body; try { body = JSON.parse(txt); } catch { return J({ error: 'json' }, 400); }
  if (!body || typeof body !== 'object') return J({ error: 'json' }, 400);
  const q = scrub(body && body.q).trim();
  if (!q) return J({ error: 'empty' }, 400);
  const screen = SCREENS.includes(body.screen) ? body.screen : 'other';
  const hist = (Array.isArray(body.history) ? body.history : []).slice(-6)
    .filter(m => m && (m.role === 'user' || m.role === 'assistant')).map(m => ({ role: m.role, content: scrub(m.content) }));
  const messages = [{ role: 'system', content: SYSTEM },
    { role: 'system', content: `Сейчас открыт экран: ${screen}. Пользователь: ${body.guest ? 'гость' : 'с аккаунтом'}. Язык интерфейса: ${String(body.lang || 'ru').slice(0, 5)}.` },
    ...hist, { role: 'user', content: q }];

  for (const model of MODELS) {
    let r;
    try { r = await groq(key, model, messages); } catch (e) { console.log('ihti', model, 'network', String(e && e.name || '')); continue; }
    if (r.status === 429 || r.status === 413 || r.status >= 500) { console.log('ihti', model, r.status); continue; }
    if (!r.ok) { let code = ''; try { const e = await r.json(); code = String(e && e.error && (e.error.code || e.error.type) || '').slice(0, 60); } catch {}
      console.log('ihti', model, r.status, code); return J({ fallback: true, reason: 'upstream', status: r.status, code }, 502); }
    const j = await r.json();
    const out = clean(j && j.choices && j.choices[0] && j.choices[0].message && j.choices[0].message.content);
    if (!out.say) continue;
    return J({ ...out, model });
  }
  return J({ fallback: true, reason: 'limit' }, 429);
}

// любая непредвиденная ошибка — в журнал (только тип и текст, без ключа) и мягкий откат на справку
export default async (req, context) => {
  try { return await handler(req, context); }
  catch (e) { console.log('ihti crash', String(e && e.name || ''), String(e && e.message || '').replace(/gsk_\w+/g, 'gsk_***').slice(0, 160)); return J({ fallback: true, reason: 'crash' }, 500); }
};

export const config = { path: '/api/ihti' };
