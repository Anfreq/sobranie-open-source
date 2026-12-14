// Нестабильная сеть, повторы и одновременные действия.
// Повтор: ответ потерялся, телефон отправил запрос ещё раз. Обрыв: транзакция не дошла до фиксации.
// Гонки: двое жмут «записаться» на последнее место, ведущий дважды нажимает «одобрить» с двух устройств.
// Гонки идут на отдельном собрании ведущего, которое потом убирается: исход гонки не меняет дальнейший журнал.

export function chaosActions({ attempt, forbidden, pick, others }) {
  return {
    // ответ потерялся — тот же запрос ещё раз
    join_retry(p, { rng, backend: b }) {
      const m = pick(rng, b.rows(`select id from meets where status='active' and uid <> '${p.uid}' and vis <> 'invite'
        and not exists(select 1 from meet_reqs r where r.meet_id=meets.id and r.uid='${p.uid}') order by id`));
      if (!m) return { outcome: 'skip' };
      const sql = `insert into meet_reqs(meet_id, uid) values (${m}, '${p.uid}')`;
      const r1 = attempt(b, p, sql), r2 = attempt(b, p, sql);
      const n = +b.admin(`select count(*) from meet_reqs where meet_id=${m} and uid='${p.uid}'`);
      if (n > 1) forbidden('повтор запроса создал вторую заявку');
      if (r1.outcome === 'ok' && r2.outcome === 'ok') forbidden('повтор записи принят дважды');
      return { outcome: r1.outcome, retry: r2.outcome };
    },
    // обрыв до фиксации, затем повтор
    lost_commit_retry(p, { backend: b }) {
      const before = +b.admin(`select count(*) from prayers where uid='${p.uid}'`);
      b.raw(`begin; set local role authenticated; set local request.jwt.claim.sub = '${p.uid}';
             insert into prayers(who, t) values ('сеть', 'обрыв до фиксации'); rollback;`);
      const r = attempt(b, p, `insert into prayers(who, t) values ('сеть', 'после обрыва')`);
      const after = +b.admin(`select count(*) from prayers where uid='${p.uid}'`);
      if (after - before !== (r.outcome === 'ok' ? 1 : 0)) forbidden(`обрыв до фиксации оставил данные (${after - before})`);
      return r;
    },
    // ведущий: последнее место, двое одновременно
    async race_last_seat(p, { rng, backend: b, now }) {
      const [x, y] = [pick(rng, others(p)), null];
      const yy = pick(rng, others(p).filter((o) => o.uid !== x.uid));
      const start = new Date(now + 5 * 86400_000).toISOString();
      const r = attempt(b, p, `insert into meets(t,type,lat,lng,starts_at,vis,host,nick,capacity,loc_exact) values ('Гонка ${p.name}','home',54.3,10.1,'${start}','all','${p.name}','${p.id}',1,true)`);
      if (r.outcome !== 'ok') return r;
      const m = b.admin(`select max(id) from meets where uid='${p.uid}'`);
      const errs = await b.parallel([[x.uid, `insert into meet_reqs(meet_id, uid) values (${m}, '${x.uid}')`],
                                     [yy.uid, `insert into meet_reqs(meet_id, uid) values (${m}, '${yy.uid}')`]], 0.3);
      const okN = +b.admin(`select count(*) from meet_reqs where meet_id=${m} and status='ok'`);
      if (okN > 1) forbidden(`гонка за последнее место: подтверждено ${okN} при вместимости 1`);
      if (okN === 0) forbidden('гонка за последнее место: место не досталось никому');
      // убрать гоночное собрание, чтобы исход гонки не менял дальнейший журнал
      attempt(b, p, `delete from meet_reqs where meet_id=${m}`);
      attempt(b, p, `update meets set status='cancelled' where id=${m}`);
      return { outcome: 'ok', race: 'одно место из двух', rejected: errs.filter((e) => /Мест больше нет/.test(e)).length };
    },
    // ведущий: двойное одобрение с двух устройств
    async double_approve(p, { rng, backend: b }) {
      const row = pick(rng, b.rows(`select r.meet_id||' '||r.uid from meet_reqs r join meets m on m.id=r.meet_id where m.uid='${p.uid}' and r.status='wait' order by 1`));
      if (!row) return { outcome: 'skip' };
      const [m, u] = row.split(' ');
      const sql = `update meet_reqs set status='ok' where meet_id=${m} and uid='${u}'`;
      const errs = await b.parallel([[p.uid, sql], [p.uid, sql]], 0.2);
      const st = b.admin(`select status from meet_reqs where meet_id=${m} and uid='${u}'`);
      return { outcome: st === 'ok' ? 'ok' : 'denied', errors: errs.filter(Boolean).length };
    },
    // повтор отправки сообщения (нет ключа идемпотентности) — учитываем дубли, не ошибку
    dm_retry(p, { rng, backend: b }) {
      const chat = pick(rng, b.rows(`select m.chat_id from chat_members m join chats c on c.id=m.chat_id where c.kind='dm' and m.uid='${p.uid}' order by 1`));
      if (!chat) return { outcome: 'skip' };
      const sql = `insert into messages(chat_id, uid, who, t) values (${chat}, '${p.uid}', 'сеть', 'повтор отправки')`;
      const r1 = attempt(b, p, sql), r2 = attempt(b, p, sql);
      return { outcome: r1.outcome, duplicate: r1.outcome === 'ok' && r2.outcome === 'ok' };
    },
  };
}
