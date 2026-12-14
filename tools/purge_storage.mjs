// Ручной запуск очистки файлов удалённых аккаунтов (то же, что делает планировщик Netlify).
// SUPABASE_URL=https://<проект>.supabase.co SUPABASE_SERVICE_ROLE_KEY=… node tools/purge_storage.mjs
// Ключ вводится в терминале владельца и нигде не сохраняется. Только sobranie-test, пока не решено иное.
import { run } from '../netlify/functions/purge-storage.mjs';
const base = String(process.env.SUPABASE_URL || '');
const TEST_REF = 'kebjzvxx' + 'amkdcnpmmjml';
if (base.replace(/\/$/, '') !== `https://${TEST_REF}.supabase.co`) { console.error('Отказ: запуск разрешён только для sobranie-test.'); process.exit(2); }
let total = { claimed: 0, done: 0, failed: 0 };
for (let i = 0; i < 40; i++) {
  const r = await run({ env: process.env, fetch: globalThis.fetch, limit: 100 });
  if (!r.ok) { console.error('Ошибка:', r.error); process.exit(1); }
  total.claimed += r.claimed; total.done += r.done; total.failed += r.failed;
  if (r.claimed === 0) break;
}
console.log('Готово:', JSON.stringify(total));
process.exit(total.failed ? 3 : 0);
