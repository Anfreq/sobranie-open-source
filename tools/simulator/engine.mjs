// SOBRANIE Simulator — ядро: виртуальные часы, воспроизводимый генератор, сценарии и проверки инвариантов.
// Ничего не отправляет наружу: backend подключается адаптером (в тестах — поддельный, без сети).
// Одинаковое зерно (seed) даёт одинаковый журнал: любую найденную ошибку можно повторить.

// --- воспроизводимый генератор (mulberry32) ---
export function rng(seed) {
  let a = seed >>> 0;
  const next = () => {
    a = (a + 0x6D2B79F5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  return {
    next,
    int: (min, max) => min + Math.floor(next() * (max - min + 1)),
    pick: (arr) => arr[Math.floor(next() * arr.length)],
    chance: (p) => next() < p,
  };
}

// --- виртуальные часы: время меняется только явно, без реального ожидания ---
export function virtualClock(startMs) {
  let t = startMs;
  const queue = [];
  return {
    now: () => t,
    schedule(at, fn) { queue.push({ at, fn }); queue.sort((x, y) => x.at - y.at); },
    setTime(at) { t = at; },   // переход к точному моменту (без ожидания)
    advance(ms) {
      const target = t + ms;
      while (queue.length && queue[0].at <= target) { const e = queue.shift(); t = e.at; e.fn(); }
      t = target;
    },
  };
}

// --- выбор действия: у жителя свой набор с весами {имя: вес}; без набора — любое действие сценария ---
export function pickAction(r, persona, scenario) {
  const own = persona.actions && Object.entries(persona.actions).filter(([n, w]) => w > 0 && scenario.actions[n]);
  if (!own || !own.length) return r.pick(Object.keys(scenario.actions));
  const total = own.reduce((s, [, w]) => s + w, 0);
  let x = r.next() * total;
  for (const [n, w] of own) { x -= w; if (x < 0) return n; }
  return own[own.length - 1][0];
}

// --- сохранение найденной ошибки: всё, что нужно для точного повтора, в один JSON ---
export async function saveFailure(result, { dir, scenarioName, params, replayCmd }) {
  if (result.verdict !== 'FAIL') return null;
  const { mkdirSync, writeFileSync } = await import('node:fs');
  const { join } = await import('node:path');
  mkdirSync(dir, { recursive: true });
  const first = result.violations[0] || result.errors[0];
  const stamp = new Date().toISOString().replace(/[:.]/g, '-');
  const file = join(dir, `${scenarioName}-seed${result.seed}-${stamp}.json`);
  const cut = first ? result.log.filter((e) => e.t <= first.t) : result.log;
  writeFileSync(file, JSON.stringify({
    scenario: scenarioName, seed: result.seed, days: result.days, params,
    first_problem: first, violations: result.violations, errors: result.errors,
    log_until_problem: cut, replay: replayCmd ? replayCmd(file) : null,
  }, null, 1));
  return file;
}

// --- прогон: каждый виртуальный час каждый персонаж решает, действовать ли ---
// scenario: { personas: [{id, activity}], actions: {name: async (persona, ctx) => result}, invariants: [{name, check(state)}] }
export async function runSimulation({ seed, days, startMs, scenario, backend }) {
  const r = rng(seed);
  const clock = virtualClock(startMs);
  const log = [];
  const violations = [];
  const errors = [];
  const hours = days * 24;
  for (let h = 0; h < hours; h++) {
    const hourStart = startMs + h * 3600_000;
    // действия внутри часа распределяем по минутам: срок кода (15 мин) и кулдауны должны что-то значить
    const plan = [];
    for (const p of scenario.personas) {
      if (p.hours && !p.hours.includes(new Date(hourStart).getUTCHours())) continue;   // часы активности жителя (UTC)
      if (!r.chance(p.activity)) continue;
      plan.push({ p, name: pickAction(r, p, scenario), off: r.int(0, 59) * 60_000 });
    }
    // очередь действий часа; действие может запланировать продолжение (например, ввод кода через несколько минут)
    const queue = plan;
    while (queue.length) {
      queue.sort((a, b) => a.off - b.off);
      const { p, name, off } = queue.shift();
      if (off >= 3600_000) continue;                 // продолжения за пределы часа переносим на следующий час не будем
      clock.setTime(hourStart + off);
      const at = clock.now();
      try {
        const res = await scenario.actions[name](p, { rng: r, backend, now: clock.now() });
        if (res && res.followUp) queue.push({ p, name: res.followUp.name, off: off + res.followUp.afterMs });
        log.push({ t: at, persona: p.id, action: name, ok: true, res: res ?? null });
        // инварианты проверяем ПОСЛЕ КАЖДОГО действия: кратковременное нарушение не должно теряться внутри часа
        for (const inv of scenario.invariants || []) {
          const v = await inv.check(backend.state());
          if (v !== true) violations.push({ t: at, persona: p.id, action: name, invariant: inv.name, detail: String(v) });
        }
      } catch (e) {
        // исключение — это найденная ошибка, а не «пропущенная» проверка
        errors.push({ t: at, persona: p.id, action: name, error: String(e && e.message || e) });
        log.push({ t: at, persona: p.id, action: name, ok: false });
      }
    }
    clock.setTime(hourStart + 3600_000);
  }
  return { seed, days, log, violations, errors, verdict: violations.length || errors.length ? 'FAIL' : 'PASS' };
}
