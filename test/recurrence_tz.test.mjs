// Повторяющиеся собрания: часовые пояса, переход на летнее/зимнее время, правила повторов.
// Берёт настоящую occDates из src/modules/70_stage4.js. Запускается под разными поясами УСТРОЙСТВА (TZ),
// серия живёт в Europe/Berlin. Проверка независимая: каждая дата форматируется обратно в пояс серии.
// Даты в 2027 году — от текущего времени не зависят (горизонт считается от первой даты).
// Запуск: node test/recurrence_tz.test.mjs
import { readFileSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const DEVICE_ZONES = ['Europe/Berlin', 'America/New_York', 'Asia/Kolkata', 'Australia/Lord_Howe', 'Pacific/Chatham'];

if (!process.env.REC_CHILD) {
  let all = 0, okAll = 0, failed = [];
  for (const tz of DEVICE_ZONES) {
    const r = spawnSync(process.execPath, [fileURLToPath(import.meta.url)], { env: { ...process.env, TZ: tz, REC_CHILD: '1' }, encoding: 'utf8' });
    const out = (r.stdout || '') + (r.stderr || '');
    for (const line of out.split('\n')) if (line.startsWith('✓') || line.startsWith('✗')) {
      all++; if (line.startsWith('✓')) okAll++; else failed.push(line);
      console.log(line.slice(0, 2) + '[устройство ' + tz + '] ' + line.slice(2));
    }
    if (r.status !== 0 && !out.includes('ИТОГО')) { all++; failed.push('падение ' + tz); console.log('✗ [устройство ' + tz + '] запуск упал: ' + out.slice(0, 300)); }
  }
  console.log('ИТОГО ' + okAll + ' / ' + all);
  process.exit(okAll === all && all > 0 ? 0 : 1);
}

// ---------- дочерний процесс: TZ устройства задан окружением ----------
const src = readFileSync(join(ROOT, 'src/modules/70_stage4.js'), 'utf8');
const a = src.indexOf('const MAXOCC'), b = src.indexOf('window.occDates=occDates;');
if (a < 0 || b < 0) { console.log('✗ occDates не найдена в 70_stage4.js'); console.log('ИТОГО 0 / 1'); process.exit(1); }
const TZ = Intl.DateTimeFormat().resolvedOptions().timeZone;
const helpers = src.slice(0, src.indexOf('\n', src.indexOf('const dayStart'))).split('\n').filter((l) => /^const (TZ|dayStart)=/.test(l)).join('\n');
const occDates = new Function(helpers + '\n' + src.slice(a, b) + '\nreturn occDates;')();

let n = 0, okN = 0;
const t = (name, v, note) => { n++; if (v) okN++; console.log((v ? '✓ ' : '✗ ') + name + (!v && note ? '  — ' + note : '')); };
const S = 'Europe/Berlin';
const fmt = new Intl.DateTimeFormat('en-CA', { timeZone: S, hourCycle: 'h23', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', weekday: 'short' });
const wall = (d) => { const p = Object.fromEntries(fmt.formatToParts(d).map((x) => [x.type, x.value])); return { date: `${p.year}-${p.month}-${p.day}`, hm: `${p.hour}:${p.minute}`, wd: p.weekday }; };
const dayNum = (s) => Date.UTC(+s.slice(0, 4), +s.slice(5, 7) - 1, +s.slice(8, 10)) / 864e5;
// момент «дата + время по Берлину» (для первой встречи серии); зимой +1, летом +2
const berlin = (date, hm, off) => new Date(`${date}T${hm}:00+0${off}:00`);
const run = (rule, first, hm, from) => occDates(rule, first, hm, from || new Date(0), S);
const list = (ds) => ds.map((d) => { const w = wall(d); return w.date + ' ' + w.hm; }).join(', ');

// 1. еженедельно 19:00 через переход на летнее время (28.03.2027)
{
  const ds = run({ freq: 'weekly', until: '2027-04-25' }, berlin('2027-03-21', '19:00', 1), '19:00');
  const w = ds.map(wall);
  t('еженедельно через переход на летнее: всегда 19:00 по Берлину', w.length > 0 && w.every((x) => x.hm === '19:00'), list(ds));
  t('еженедельно: только воскресенья, ровно 6 встреч до 25.04 включительно', w.length === 6 && w.every((x) => x.wd === 'Sun') && w[5].date === '2027-04-25', list(ds));
  t('еженедельно: промежуток 7 календарных дней', w.every((x, i) => i === 0 || dayNum(x.date) - dayNum(w[i - 1].date) === 7));
  t('еженедельно: в UTC время сдвинулось на час (18:00Z → 17:00Z)', ds[0].getUTCHours() === 18 && ds[ds.length - 1].getUTCHours() === 17, ds.map((d) => d.toISOString()).join(' '));
}
// 2. еженедельно через переход на зимнее время (31.10.2027)
{
  const ds = run({ freq: 'weekly', until: '2027-11-14' }, berlin('2027-10-17', '10:00', 2), '10:00');
  const w = ds.map(wall);
  t('еженедельно через переход на зимнее: всегда 10:00, 5 встреч', w.length === 5 && w.every((x) => x.hm === '10:00'), list(ds));
}
// 3. ежедневно 02:30: в ночь перехода на летнее время такого времени нет
{
  const ds = run({ freq: 'daily', until: '2027-03-29' }, berlin('2027-03-26', '02:30', 1), '02:30');
  const w = ds.map(wall);
  const day = w.filter((x) => x.date === '2027-03-28');
  t('ежедневно 02:30: в день перехода ровно одна встреча, сдвинута на 03:30', day.length === 1 && day[0].hm === '03:30', list(ds));
  t('ежедневно 02:30: остальные дни 02:30, всего 4 встречи без пропусков', w.length === 4 && w.filter((x) => x.date !== '2027-03-28').every((x) => x.hm === '02:30'), list(ds));
}
// 4. ежедневно 02:30: в ночь перехода на зимнее время такое время бывает дважды
{
  const ds = run({ freq: 'daily', until: '2027-11-01' }, berlin('2027-10-30', '02:30', 2), '02:30');
  const day = ds.filter((d) => wall(d).date === '2027-10-31');
  t('ежедневно 02:30: в день перехода на зимнее — одна встреча, не две', day.length === 1 && ds.length === 3, list(ds));
  t('ежедневно 02:30: выбрано первое из двух 02:30 (летнее, 00:30Z)', day.length === 1 && day[0].toISOString() === '2027-10-31T00:30:00.000Z', day.map((d) => d.toISOString()).join(' '));
}
// 5. раз в две недели через переход
{
  const w = run({ freq: 'biweekly', until: '2027-05-02' }, berlin('2027-03-07', '18:30', 1), '18:30').map(wall);
  t('раз в две недели через переход: интервал 14 дней и 18:30', w.length === 5 && w.every((x, i) => x.hm === '18:30' && (i === 0 || dayNum(x.date) - dayNum(w[i - 1].date) === 14)), w.map((x) => x.date + ' ' + x.hm).join(', '));
}
// 6. по дням недели (пн, ср)
{
  const w = run({ freq: 'weekdays', days: [1, 3], until: '2027-04-07' }, berlin('2027-03-22', '20:00', 1), '20:00').map(wall);
  t('по дням недели: только пн и ср, 20:00, 6 встреч', w.length === 6 && w.every((x) => (x.wd === 'Mon' || x.wd === 'Wed') && x.hm === '20:00'), w.map((x) => x.date + x.wd).join(', '));
}
// 7. свои даты
{
  const w = run({ freq: 'custom', dates: ['2027-03-27', '2027-03-28', '2027-10-31'] }, berlin('2027-03-27', '09:00', 1), '09:00').map(wall);
  t('свои даты: каждая в 09:00 по Берлину, в том числе в дни перехода', w.length === 3 && w.every((x) => x.hm === '09:00') && w.map((x) => x.date).join() === '2027-03-27,2027-03-28,2027-10-31', w.map((x) => x.date + ' ' + x.hm).join(', '));
}
// 8. ежемесячно — 15-го числа (горизонт 84 дня от первой встречи: январь–март)
{
  const w = run({ freq: 'monthly', until: '2027-06-30' }, berlin('2027-01-15', '19:00', 1), '19:00').map(wall);
  t('ежемесячно 15-го: 3 встречи в горизонте 84 дней, все 15-го в 19:00', w.length === 3 && w.every((x) => x.date.endsWith('-15') && x.hm === '19:00'), w.map((x) => x.date).join(', '));
}
// 9. fromDate отсекает прошлое, серия не начинается раньше первой встречи
{
  const ds = run({ freq: 'weekly', until: '2027-04-25' }, berlin('2027-03-21', '19:00', 1), '19:00', berlin('2027-04-05', '00:00', 2));
  t('fromDate: встречи раньше указанного момента не создаются', ds.length === 3 && ds.every((d) => d >= berlin('2027-04-05', '00:00', 2)), list(ds));
}
console.log('ИТОГО ' + okN + ' / ' + n);
process.exit(okN === n ? 0 : 1);
