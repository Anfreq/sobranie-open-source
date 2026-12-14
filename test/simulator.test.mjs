// Проверки ядра симулятора: воспроизводимость, виртуальное время, обнаружение ошибок и инвариантов.
import { runSimulation, rng } from '../tools/simulator/engine.mjs';

let n = 0, okN = 0;
const t = (name, v) => { n++; if (v) okN++; console.log((v ? '✓ ' : '✗ ') + name); };

// игрушечный бэкенд: счётчик регистраций; «баг» срабатывает детерминированно по зерну
function toyBackend(bugEvery = 0) {
  let accounts = 0, confirmed = 0, calls = 0;
  return {
    state: () => ({ accounts, confirmed }),
    register() { calls++; if (bugEvery && calls % bugEvery === 0) throw new Error('toy-500'); accounts++; return { ok: true }; },
    confirm() { if (confirmed < accounts) confirmed++; return 'ok'; },   // подтвердить можно только существующий аккаунт
    breakInvariant() { confirmed = accounts + 1; },
  };
}
const scenario = (backend) => ({
  personas: Array.from({ length: 20 }, (_, i) => ({ id: 'p' + i, activity: 0.2 })),
  actions: {
    register: (p, { backend }) => backend.register(),
    confirm: (p, { backend }) => backend.confirm(),
  },
  invariants: [{ name: 'подтверждённых не больше, чем аккаунтов', check: (s) => s.confirmed <= s.accounts || `confirmed=${s.confirmed} > accounts=${s.accounts}` }],
});

const START = Date.UTC(2026, 11, 13, 0, 0, 0);

// 1. Воспроизводимость: одно зерно — один журнал
const a = await runSimulation({ seed: 42, days: 3, startMs: START, scenario: scenario(), backend: toyBackend() });
const b = await runSimulation({ seed: 42, days: 3, startMs: START, scenario: scenario(), backend: toyBackend() });
t('одинаковое зерно → одинаковый журнал', JSON.stringify(a.log) === JSON.stringify(b.log));

// 2. Другое зерно — другой журнал
const c = await runSimulation({ seed: 43, days: 3, startMs: START, scenario: scenario(), backend: toyBackend() });
t('другое зерно → другой журнал', JSON.stringify(a.log) !== JSON.stringify(c.log));

// 3. Виртуальное время: 30 дней проходят мгновенно, метки идут по часам
const t0 = Date.now();
const long = await runSimulation({ seed: 7, days: 30, startMs: START, scenario: scenario(), backend: toyBackend() });
const span = long.log.length ? long.log[long.log.length - 1].t - long.log[0].t : 0;
t('30 дней виртуального времени за секунды (реальных ожиданий нет)', Date.now() - t0 < 5000 && span > 0 && span <= 30 * 24 * 3600_000);

// 4. Чистый прогон: PASS
t('чистый прогон без ошибок и нарушений → PASS', a.verdict === 'PASS' && a.errors.length === 0 && a.violations.length === 0);

// 5. Найденная ошибка (исключение бэкенда) попадает в отчёт и даёт FAIL
const bug = await runSimulation({ seed: 42, days: 3, startMs: START, scenario: scenario(), backend: toyBackend(3) });
t('исключение в действии → ERRORS и FAIL (не скрывается)', bug.errors.length > 0 && bug.verdict === 'FAIL');

// 6. Нарушение инварианта обнаруживается
const brokenBackend = toyBackend();
const broken = scenario(brokenBackend);
broken.actions.register = (p, { backend }) => { backend.register(); if (p.id === 'p0') backend.breakInvariant(); };
const inv = await runSimulation({ seed: 42, days: 2, startMs: START, scenario: broken, backend: brokenBackend });
t('нарушение инварианта обнаруживается → FAIL', inv.violations.length > 0 && inv.verdict === 'FAIL');

// 7. Генератор: значения в диапазоне
const r = rng(1);
t('генератор: int и pick в диапазоне', Array.from({ length: 200 }, () => r.int(3, 7)).every(x => x >= 3 && x <= 7) && ['a', 'b'].includes(r.pick(['a', 'b'])));

console.log(`ИТОГО ${okN} / ${n}`);
process.exit(okN === n ? 0 : 1);
