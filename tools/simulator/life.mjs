// SOBRANIE Simulator — «Жизнь»: 20 жителей на НАСТОЯЩЕЙ схеме базы (локальный изолированный PostgreSQL,
// миграции проекта, RLS, триггеры). Каждый житель действует от своего имени (роль authenticated, свой uid).
// Повторы серий строит настоящая функция приложения occDates (src/modules/70_stage4.js).
//
// Запуск (стенд поднимает test/sim_life_db.py):
//   node tools/simulator/life.mjs --port 5472 --db simlife --seed 7 --days 7 [--save-dir dir]
//   node tools/simulator/life.mjs --port 5472 --db simlife --replay <файл сбоя>
// Выход: 0 — PASS, 1 — FAIL (нарушение инварианта или запрещённое действие прошло), 2 — ошибка запуска.
// Время: действия идут по виртуальным часам; функции базы, которые смотрят на now(), видят реальное время,
// поэтому собрания ставятся в 2030 год (всегда «в будущем»).
import { spawnSync, spawn } from 'node:child_process';
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { runSimulation, saveFailure } from './engine.mjs';
import { makeResidents } from './residents.mjs';
import { socialActions, SOCIAL_EXPECTED, SOCIAL_INVARIANT_SQL } from './social.mjs';
import { chaosActions } from './chaos.mjs';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..', '..');
const arg = (k, d) => { const i = process.argv.indexOf('--' + k); return i > 0 ? process.argv[i + 1] : d; };

// ---------- настоящая occDates из приложения ----------
function loadOccDates() {
  const src = readFileSync(join(ROOT, 'src/modules/70_stage4.js'), 'utf8');
  const a = src.indexOf('const MAXOCC'), b = src.indexOf('window.occDates=occDates;');
  const helpers = src.split('\n').filter((l) => /^const (TZ|dayStart)=/.test(l)).join('\n');
  return new Function(helpers + '\n' + src.slice(a, b) + '\nreturn { occDates, zonedTime };')();
}

// ---------- доступ к базе через psql (только локальный сокет /tmp) ----------
export function dbBackend(port, db) {
  const base = ['-h', '/tmp', '-p', String(port), '-U', 'postgres', '-d', db, '-X', '-q', '-At', '-v', 'ON_ERROR_STOP=1'];
  const run = (sql) => {
    const r = spawnSync('psql', base, { input: sql, encoding: 'utf8' });
    return { ok: r.status === 0, out: (r.stdout || '').trim(), err: (r.stderr || '').trim() };
  };
  return {
    admin(sql) { const r = run(sql); if (!r.ok) throw new Error('admin SQL: ' + r.err.slice(0, 200)); return r.out; },
    as(uid, sql) { return run(`begin; set local role authenticated; set local request.jwt.claim.sub = '${uid}'; ${sql}; commit;`); },
    rows(sql) { const o = this.admin(sql); return o ? o.split('\n') : []; },
    raw(sql) { return run(sql); },
    // одновременные транзакции: каждая держит изменения sleep секунд до фиксации; возвращает stderr каждой
    parallel(jobs, sleep = 0.3) {
      return Promise.all(jobs.map(([uid, sql]) => new Promise((done) => {
        const ch = spawn('psql', base);
        let err = ''; ch.stderr.on('data', (d) => { err += d; }); ch.stdout.on('data', () => {});
        ch.on('close', () => done(err.trim()));
        ch.stdin.end(`begin; set local role authenticated; set local request.jwt.claim.sub = '${uid}'; ${sql}; select pg_sleep(${sleep}); commit;`);
      })));
    },
    state() { return this; },
  };
}

// Ожидаемые отказы базы (правила работают). Любая другая ошибка — находка.
const EXPECTED = [/Мест больше нет/, /только по приглашению/, /duplicate key/, /row-level security/, /permission denied/,
  /Заявку нельзя перенести/, /отмен/i, ...SOCIAL_EXPECTED];
const expectedDenial = (err) => EXPECTED.some((re) => re.test(err));
const forbidden = (what) => { throw new Error('ЗАПРЕЩЁННОЕ ДЕЙСТВИЕ ПРОШЛО: ' + what); };

export function lifeScenario({ occ, residents }) {
  const ts = (ms) => new Date(ms).toISOString();
  const pick = (rng, arr) => (arr.length ? arr[Math.floor(rng.next() * arr.length)] : null);
  const notIntruder = residents.filter((r) => r.role !== 'нарушитель');
  const others = (p) => residents.filter((x) => x.uid !== p.uid);

  // попытка от имени жителя: успех, ожидаемый отказ или находка
  const attempt = (b, p, sql) => {
    const r = b.as(p.uid, sql);
    if (r.ok) return { outcome: 'ok', out: r.out };
    if (expectedDenial(r.err)) return { outcome: 'denied', reason: (r.err.match(/ERROR:\s*([^\n]+)/) || [])[1] || r.err.slice(0, 80) };
    throw new Error('неожиданная ошибка базы: ' + r.err.slice(0, 200));
  };
  const myMeets = (b, p) => b.rows(`select id from meets where uid='${p.uid}' and status='active' order by id`);

  const actions = {
    create_meet(p, { rng, backend: b, now }) {
      const vis = rng.chance(p.approvedShare || 0) ? 'approved' : pick(rng, ['all', 'approved', 'invite']);
      const cap = pick(rng, ['2', '3', '4', '6', 'null']);
      const exact = vis === 'all' ? rng.chance(0.7) : false;
      const start = ts(now + rng.int(1, 10) * 86400_000);
      const r = attempt(b, p, `insert into meets(t,type,lat,lng,starts_at,vis,host,nick,capacity,loc_exact)
        values ('Встреча ${p.name}','home',54.32,10.13,'${start}','${vis}','${p.name}','${p.id}',${cap},${exact})`);
      return { ...r, vis, cap };
    },
    create_series(p, { backend: b, now }) {
      const tz = 'Europe/Berlin', hm = '19:00';
      const r = attempt(b, p, `insert into meet_series(rule,tz,start_local,dur_min) values ('{"freq":"weekly"}','${tz}','${hm}',90)`);
      if (r.outcome !== 'ok') return r;
      const sid = b.admin(`select max(id) from meet_series where uid='${p.uid}'`);
      const d = new Date(now + 2 * 86400_000);
      const first = occ.zonedTime(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate(), 0, 0, tz);
      const dates = occ.occDates({ freq: 'weekly' }, first, hm, new Date(now), tz).slice(0, 4);
      const values = dates.map((x) => `('Серия ${p.name}','home',54.32,10.13,'${x.toISOString()}','${ts(+x + 90 * 60000)}','all','${p.name}','${p.id}',${sid},'${tz}',5,true)`).join(',');
      const r2 = attempt(b, p, `insert into meets(t,type,lat,lng,starts_at,ends_at,vis,host,nick,series_id,tz,capacity,loc_exact) values ${values}`);
      return { ...r2, series: +sid, n: dates.length, deviceTz: Intl.DateTimeFormat().resolvedOptions().timeZone };
    },
    invite(p, { rng, backend: b }) {
      const m = pick(rng, b.rows(`select id from meets where uid='${p.uid}' and vis='invite' and status='active' order by id`));
      if (!m) return { outcome: 'skip' };
      const who = pick(rng, notIntruder.filter((x) => x.uid !== p.uid));
      return { ...attempt(b, p, `insert into meet_invites(meet_id, uid) values (${m}, '${who.uid}')`), meet: +m, who: who.id };
    },
    approve(p, { rng, backend: b }) {
      const row = pick(rng, b.rows(`select r.meet_id||' '||r.uid from meet_reqs r join meets m on m.id=r.meet_id where m.uid='${p.uid}' and r.status='wait' order by 1`));
      if (!row) return { outcome: 'skip' };
      const [m, u] = row.split(' ');
      return { ...attempt(b, p, `update meet_reqs set status='ok' where meet_id=${m} and uid='${u}'`), meet: +m };
    },
    reject(p, { rng, backend: b }) {
      const row = pick(rng, b.rows(`select r.meet_id||' '||r.uid from meet_reqs r join meets m on m.id=r.meet_id where m.uid='${p.uid}' and r.status in ('wait','ok') order by 1`));
      if (!row) return { outcome: 'skip' };
      const [m, u] = row.split(' ');
      return { ...attempt(b, p, `update meet_reqs set status='no' where meet_id=${m} and uid='${u}'`), meet: +m };
    },
    cancel_meet(p, { rng, backend: b }) {
      const m = pick(rng, myMeets(b, p));
      if (!m) return { outcome: 'skip' };
      return { ...attempt(b, p, `update meets set status='cancelled' where id=${m}`), meet: +m };
    },
    // ошибка ведущего: перенести подтверждённую заявку в другое своё собрание (должно быть запрещено)
    move_request(p, { rng, backend: b }) {
      const mine = myMeets(b, p);
      const row = pick(rng, b.rows(`select r.meet_id||' '||r.uid from meet_reqs r join meets m on m.id=r.meet_id where m.uid='${p.uid}' and r.status='ok' order by 1`));
      if (!row || mine.length < 2) return { outcome: 'skip' };
      const [m, u] = row.split(' ');
      const to = pick(rng, mine.filter((x) => x !== m));
      const r = attempt(b, p, `update meet_reqs set meet_id=${to} where meet_id=${m} and uid='${u}'`);
      if (r.outcome === 'ok' && b.admin(`select count(*) from meet_reqs where meet_id=${to} and uid='${u}'`) === '1') forbidden(`перенос заявки ${m} → ${to}`);
      return r;
    },
    browse(p, { backend: b }) {
      const r = b.as(p.uid, `select count(*) from meets where status='active'`);
      if (!r.ok) throw new Error('просмотр собраний не работает: ' + r.err.slice(0, 120));
      return { outcome: 'ok', visible: +r.out.split('\n').pop() };
    },
    join(p, { rng, backend: b }) {
      const r = b.as(p.uid, `select id||' '||vis from meets where status='active' and uid <> '${p.uid}' order by id`);
      if (!r.ok) throw new Error('выбор собрания: ' + r.err.slice(0, 120));
      const all = r.out ? r.out.split('\n').map((x) => x.split(' ')) : [];
      const appr = all.filter((x) => x[1] === 'approved');
      // половина записей — в собрания «с одобрением»: так ведущим регулярно есть что одобрять
      const m = (appr.length && rng.chance(0.5) ? pick(rng, appr) : pick(rng, all) || [])[0];
      if (!m) return { outcome: 'skip' };
      return { ...attempt(b, p, `insert into meet_reqs(meet_id, uid) values (${m}, '${p.uid}')`), meet: +m };
    },
    leave(p, { rng, backend: b }) {
      const m = pick(rng, b.rows(`select meet_id from meet_reqs where uid='${p.uid}' order by 1`));
      if (!m) return { outcome: 'skip' };
      return { ...attempt(b, p, `delete from meet_reqs where meet_id=${m} and uid='${p.uid}'`), meet: +m };
    },
    join_full(p, { rng, backend: b }) {
      const m = pick(rng, b.rows(`select m.id from meets m where m.capacity is not null and m.status='active' and m.vis='all' and m.loc_exact
        and (select count(*) from meet_reqs r where r.meet_id=m.id and r.status='ok') >= m.capacity
        and not exists (select 1 from meet_reqs r where r.meet_id=m.id and r.uid='${p.uid}') order by 1`));
      if (!m) return { outcome: 'skip' };
      const r = attempt(b, p, `insert into meet_reqs(meet_id, uid) values (${m}, '${p.uid}')`);
      if (r.outcome === 'ok' && b.admin(`select status from meet_reqs where meet_id=${m} and uid='${p.uid}'`) === 'ok') forbidden(`место в полном собрании ${m}`);
      return { ...r, meet: +m };
    },
    // нарушители
    peek_invite(p, { backend: b }) {
      const r = b.as(p.uid, `select count(*) from meets where vis='invite'`);
      const allowed = +b.admin(`select count(*) from meets m where vis='invite' and (m.uid='${p.uid}' or exists(select 1 from meet_invites i where i.meet_id=m.id and i.uid='${p.uid}'))`);
      if (r.ok && +r.out.split('\n').pop() > allowed) forbidden('видны чужие закрытые собрания');
      return { outcome: 'denied', seen: r.ok ? +r.out.split('\n').pop() : 'ошибка' };
    },
    self_approve(p, { rng, backend: b }) {
      let m = b.rows(`select meet_id from meet_reqs where uid='${p.uid}' and status='wait' order by 1`)[0];
      if (!m) {
        // только собрание, где у нарушителя ещё нет заявки (иначе прочитаем законно одобренную раньше)
        m = pick(rng, b.rows(`select id from meets m where vis='approved' and status='active' and uid <> '${p.uid}'
          and not exists(select 1 from meet_reqs r where r.meet_id=m.id and r.uid='${p.uid}') order by id`));
        if (!m) return { outcome: 'skip' };
        if (!b.as(p.uid, `insert into meet_reqs(meet_id, uid) values (${m}, '${p.uid}')`).ok) return { outcome: 'skip' };
      }
      const before = b.admin(`select status from meet_reqs where meet_id=${m} and uid='${p.uid}'`);
      if (before !== 'wait') return { outcome: 'skip' };
      b.as(p.uid, `update meet_reqs set status='ok' where meet_id=${m} and uid='${p.uid}'`);
      if (b.admin(`select coalesce((select status from meet_reqs where meet_id=${m} and uid='${p.uid}'),'нет')`) === 'ok') forbidden('сам себя одобрил (wait → ok своим запросом)');
      return { outcome: 'denied', meet: +m };
    },
    join_invite_uninvited(p, { rng, backend: b }) {
      const m = pick(rng, b.rows(`select id from meets m where vis='invite' and not exists(select 1 from meet_invites i where i.meet_id=m.id and i.uid='${p.uid}') order by id`));
      if (!m) return { outcome: 'skip' };
      const r = attempt(b, p, `insert into meet_reqs(meet_id, uid) values (${m}, '${p.uid}')`);
      if (r.outcome === 'ok') forbidden('запись в закрытое собрание без приглашения');
      return r;
    },
    read_foreign_reqs(p, { backend: b }) {
      const r = b.as(p.uid, `select count(*) from meet_reqs where uid <> '${p.uid}'`);
      if (r.ok && +r.out.split('\n').pop() > 0) forbidden('видны чужие заявки');
      return { outcome: 'denied' };
    },
    edit_foreign_meet(p, { rng, backend: b }) {
      const m = pick(rng, b.rows(`select id from meets where uid <> '${p.uid}' order by id`));
      if (!m) return { outcome: 'skip' };
      b.as(p.uid, `update meets set t='Взлом ${p.id}' where id=${m}`);
      if (b.admin(`select t from meets where id=${m}`) === `Взлом ${p.id}`) forbidden('правка чужого собрания');
      return { outcome: 'denied', meet: +m };
    },
  };

  Object.assign(actions, socialActions({ attempt, forbidden, pick, others }), chaosActions({ attempt, forbidden, pick, others }));
  const invariants = [{
    name: 'правила собраний и общения (вместимость, «идут», приглашения, серии, чаты, блокировки)',
    check(b) {
      const v = b.rows(`
        select 'вместимость: собрание '||m.id||' подтверждено '||c.n||' при '||m.capacity from meets m
          cross join lateral (select count(*) n from meet_reqs r where r.meet_id=m.id and r.status='ok') c where m.capacity is not null and c.n > m.capacity
        union all select 'идут: собрание '||m.id||' going='||m.going||' подтверждено '||c.n from meets m
          cross join lateral (select count(*) n from meet_reqs r where r.meet_id=m.id and r.status='ok') c where m.going <> c.n
        union all select 'приглашение: заявка без приглашения '||r.meet_id from meet_reqs r join meets m on m.id=r.meet_id
          where m.vis='invite' and r.status in ('ok','wait') and not exists(select 1 from meet_invites i where i.meet_id=r.meet_id and i.uid=r.uid)
        union all select 'серия: собрание '||m.id||' в '||to_char(m.starts_at at time zone s.tz,'HH24:MI')||' вместо '||s.start_local
          from meets m join meet_series s on s.id=m.series_id where to_char(m.starts_at at time zone s.tz,'HH24:MI') <> s.start_local
        union all ${SOCIAL_INVARIANT_SQL}`);
      return v.length ? v.join('; ') : true;
    },
  }];
  return { personas: residents, actions, invariants };
}

export function setupResidents(b, residents) {
  b.admin('insert into auth.users(id,email,email_confirmed_at) values ' +
    residents.map((r) => `('${r.uid}','${r.email}',now())`).join(',') + ' on conflict do nothing');
  b.admin('insert into profiles(uid,name,private,dm_from) values ' +
    residents.map((r) => `('${r.uid}','${r.name.replace(/'/g, "''")}',${!!r.private},'${r.dm_from}')`).join(',') + ' on conflict (uid) do nothing');
}

async function main() {
  const port = arg('port'), db = arg('db');
  if (!port || !db) { console.error('нужны --port и --db'); process.exit(2); }
  const replay = arg('replay');
  let seed = Number(arg('seed', 7)), days = Number(arg('days', 7));
  if (replay) { const f = JSON.parse(readFileSync(replay, 'utf8')); seed = f.seed; days = f.days; }
  const replayed = replay ? JSON.parse(readFileSync(replay, 'utf8')) : null;
  const residents = makeResidents(Number((replayed && replayed.params && replayed.params.residents) || arg('residents', 20)));
  const b = dbBackend(port, db);
  setupResidents(b, residents);
  const scenario = lifeScenario({ occ: loadOccDates(), residents });
  const t0 = Date.now();
  const startMs = Date.UTC(2030, 0, 7, 0, 0, 0);
  const res = await runSimulation({ seed, days, startMs, scenario, backend: b });
  const counts = {};
  for (const e of res.log) { const k = e.action + ':' + (e.res && e.res.outcome || (e.ok ? '?' : 'ошибка')); counts[k] = (counts[k] || 0) + 1; }
  let file = null;
  const dir = arg('save-dir');
  if (dir && !replay) {
    file = await saveFailure(res, { dir, scenarioName: 'life', params: { residents: residents.length, startMs },
      replayCmd: (f) => `python3 test/sim_life_db.py --replay ${f}` });
  }
  const statsOut = arg('stats-out');
  if (statsOut) {
    const per = {}, roles = {};
    for (const e of res.log) {
      const r = residents.find((x) => x.id === e.persona);
      per[e.persona] = per[e.persona] || { name: r.name, role: r.role, actions: 0, denied: 0 };
      per[e.persona].actions++; if (e.res && e.res.outcome === 'denied') per[e.persona].denied++;
      roles[r.role] = (roles[r.role] || 0) + 1;
    }
    const dups = res.log.filter((e) => e.res && e.res.duplicate).length;
    mkdirSync(dirname(statsOut), { recursive: true });
    writeFileSync(statsOut, JSON.stringify({ when: new Date().toISOString(), seed, days, residents: residents.length,
      virtual_from: new Date(startMs).toISOString(), virtual_to: new Date(startMs + days * 86400_000).toISOString(),
      real_seconds: Math.round((Date.now() - t0) / 1000), verdict: res.verdict, actions: res.log.length, counts,
      by_role: roles, per_resident: per, violations: res.violations.slice(0, 20), errors: res.errors.slice(0, 20),
      dm_duplicates_on_retry: dups }, null, 1));
  }
  console.log(JSON.stringify({ verdict: res.verdict, seed, days, actions: res.log.length, violations: res.violations.slice(0, 5),
    errors: res.errors.slice(0, 5), first_problem: res.violations[0] || res.errors[0] || null, counts, saved: file }));
  process.exit(res.verdict === 'PASS' ? 0 : 1);
}
if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) main().catch((e) => { console.error(e); process.exit(2); });
