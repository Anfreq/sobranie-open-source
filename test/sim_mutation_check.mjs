// Проверка самого симулятора: он ОБЯЗАН обнаружить внедрённую ошибку.
// Создаёт во временной папке копию функции OTP с ошибкой (подтверждение почты при создании аккаунта),
// запускает симуляцию на ней и требует, чтобы инвариант сработал. Если не сработал — симулятор слеп, тест падает.
import { readFileSync, writeFileSync, mkdirSync, rmSync, copyFileSync, readdirSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const WORK = join(ROOT, 'test', '.mutant_tmp');
let n = 0, okN = 0;
const t = (name, v) => { n++; if (v) okN++; console.log((v ? '✓ ' : '✗ ') + name); };

try {
  mkdirSync(join(WORK, 'lib'), { recursive: true });
  for (const f of readdirSync(join(ROOT, 'netlify', 'lib'))) copyFileSync(join(ROOT, 'netlify', 'lib', f), join(WORK, 'lib', f));
  const mutant = readFileSync(join(ROOT, 'netlify', 'functions', 'auth-otp.mjs'), 'utf8')
    .replace('email_confirm: false }', 'email_confirm: true }')
    .replace(/'\.\.\/lib\//g, "'./lib/");
  if (!mutant.includes('email_confirm: true }')) throw new Error('мутация не применилась');
  writeFileSync(join(WORK, 'auth-otp.mjs'), mutant);
  const sim = readFileSync(join(ROOT, 'test', 'sim_otp.test.mjs'), 'utf8')
    .replace("'../netlify/functions/auth-otp.mjs'", "'./.mutant_tmp/auth-otp.mjs'")
    .replace("'../tools/simulator/engine.mjs'", "'../tools/simulator/engine.mjs'");
  writeFileSync(join(ROOT, 'test', 'sim_otp_mutant_run.mjs'), sim);
  const r = spawnSync(process.execPath, [join(ROOT, 'test', 'sim_otp_mutant_run.mjs')], { encoding: 'utf8', timeout: 300000 });
  const out = (r.stdout || '') + (r.stderr || '');
  t('симулятор обнаруживает внедрённую ошибку (инвариант сработал)', r.status !== 0 && /✗ симуляция OTP \(3 дня.*не нарушен/.test(out));
  t('ошибка симулятора в прогоне мутанта — не «падение», а нарушение инварианта', !/SyntaxError|ERR_MODULE_NOT_FOUND/.test(out));
} finally {
  rmSync(WORK, { recursive: true, force: true });
  rmSync(join(ROOT, 'test', 'sim_otp_mutant_run.mjs'), { force: true });
}
console.log(`ИТОГО ${okN} / ${n}`);
process.exit(okN === n ? 0 : 1);
