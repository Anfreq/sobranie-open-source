// axe-core: проверка доступности (контраст, подписи кнопок, роли) на локальной копии сборки, профиль телефона.
// Запускается в CI (еженедельно / вручную). Пишет a11y.json; код выхода 1 — если есть нарушения уровня critical.
import { chromium, devices } from 'playwright';
import { readFileSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
const axeSrc = readFileSync(createRequire(import.meta.url).resolve('axe-core/axe.min.js'), 'utf8');
const url = process.env.QG_URL || 'http://localhost:8080/';
const b = await chromium.launch();
const ctx = await b.newContext({ ...devices['iPhone 13'] });
const pg = await ctx.newPage();
await pg.goto(url, { waitUntil: 'load' });
await pg.waitForTimeout(2500);
await pg.addScriptTag({ content: axeSrc });
const r = await pg.evaluate(async () => await axe.run(document, { resultTypes: ['violations'] }));
const v = r.violations.map(x => ({ id: x.id, impact: x.impact, help: x.help, nodes: x.nodes.length }));
writeFileSync('a11y.json', JSON.stringify(v, null, 2));
for (const x of v) console.log(`${x.impact}\t${x.id}\t${x.nodes}\t${x.help}`);
const critical = v.filter(x => x.impact === 'critical').length;
console.log(`ИТОГО нарушений: ${v.length}, критических: ${critical}`);
await b.close();
process.exit(critical ? 1 : 0);
