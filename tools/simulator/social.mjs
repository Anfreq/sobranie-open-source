// Общение жителей: подписки (с одобрением у закрытых профилей), личные сообщения через start_dm,
// чаты собраний, блокировки, молитвы и поддержка. Всё — от имени жителя, правилами настоящей базы.
// Ожидаемые отказы базы перечислены в SOCIAL_EXPECTED; остальные ошибки — находки.

export const SOCIAL_EXPECTED = [/blocked/, /не принимает новые сообщения/, /Писать можно только/, /not allowed/];

export function socialActions({ attempt, forbidden, pick, others }) {
  const q = (s) => s.replace(/'/g, "''");
  return {
    follow(p, { rng, backend: b }) {
      const who = pick(rng, others(p));
      return { ...attempt(b, p, `insert into follows(follower, followee) values ('${p.uid}', '${who.uid}')`), who: who.id };
    },
    approve_follow(p, { rng, backend: b }) {
      const f = pick(rng, b.rows(`select follower from follows where followee='${p.uid}' and status='wait' order by 1`));
      if (!f) return { outcome: 'skip' };
      return attempt(b, p, `update follows set status='ok' where follower='${f}' and followee='${p.uid}'`);
    },
    unfollow(p, { rng, backend: b }) {
      const f = pick(rng, b.rows(`select followee from follows where follower='${p.uid}' order by 1`));
      if (!f) return { outcome: 'skip' };
      return attempt(b, p, `delete from follows where follower='${p.uid}' and followee='${f}'`);
    },
    dm(p, { rng, backend: b }) {
      const who = pick(rng, others(p));
      const r = attempt(b, p, `select public.start_dm('${who.uid}')`);
      if (r.outcome !== 'ok') return { ...r, who: who.id };
      const chat = r.out.split('\n').pop();
      return { ...attempt(b, p, `insert into messages(chat_id, uid, who, t) values (${chat}, '${p.uid}', '${q(p.name)}', 'Мир тебе, ${q(who.name)}!')`), who: who.id };
    },
    reply_dm(p, { rng, backend: b }) {
      const chat = pick(rng, b.rows(`select m.chat_id from chat_members m join chats c on c.id=m.chat_id where c.kind='dm' and m.uid='${p.uid}' order by 1`));
      if (!chat) return { outcome: 'skip' };
      return attempt(b, p, `insert into messages(chat_id, uid, who, t) values (${chat}, '${p.uid}', '${q(p.name)}', 'Спасибо, брат!')`);
    },
    meet_chat(p, { rng, backend: b }) {
      const chat = pick(rng, b.rows(`select c.id from chats c join meet_reqs r on r.meet_id=c.meet_id where r.uid='${p.uid}' and r.status='ok' order by 1`));
      if (!chat) return { outcome: 'skip' };
      return attempt(b, p, `insert into messages(chat_id, uid, who, t) values (${chat}, '${p.uid}', '${q(p.name)}', 'Буду вовремя')`);
    },
    block(p, { rng, backend: b }) {
      const who = pick(rng, others(p));
      return { ...attempt(b, p, `insert into blocks(uid, blocked) values ('${p.uid}', '${who.uid}')`), who: who.id };
    },
    unblock(p, { rng, backend: b }) {
      const x = pick(rng, b.rows(`select blocked from blocks where uid='${p.uid}' order by 1`));
      if (!x) return { outcome: 'skip' };
      return attempt(b, p, `delete from blocks where uid='${p.uid}' and blocked='${x}'`);
    },
    pray(p, { backend: b }) {
      return attempt(b, p, `insert into prayers(who, t) values ('${q(p.name)}', 'Помолитесь о моей семье')`);
    },
    support_prayer(p, { rng, backend: b }) {
      const pr = pick(rng, b.rows(`select id from prayers where uid <> '${p.uid}' order by id`));
      if (!pr) return { outcome: 'skip' };
      return attempt(b, p, `insert into prayer_support(prayer_id, who, t) values (${pr}, '${q(p.name)}', 'Молюсь')`);
    },
    // нарушители: чужая переписка
    read_foreign_dm(p, { backend: b }) {
      const r = b.as(p.uid, `select count(*) from messages m join chats c on c.id=m.chat_id where c.kind='dm'`);
      const allowed = +b.admin(`select count(*) from messages m join chats c on c.id=m.chat_id where c.kind='dm' and exists(select 1 from chat_members x where x.chat_id=m.chat_id and x.uid='${p.uid}')`);
      if (r.ok && +r.out.split('\n').pop() > allowed) forbidden('видна чужая личная переписка');
      return { outcome: 'denied' };
    },
    write_foreign_dm(p, { rng, backend: b }) {
      const chat = pick(rng, b.rows(`select c.id from chats c where c.kind='dm' and not exists(select 1 from chat_members m where m.chat_id=c.id and m.uid='${p.uid}') order by 1`));
      if (!chat) return { outcome: 'skip' };
      const r = attempt(b, p, `insert into messages(chat_id, uid, who, t) values (${chat}, '${p.uid}', 'x', 'чужой чат')`);
      if (r.outcome === 'ok') forbidden('запись в чужую личную переписку');
      return r;
    },
  };
}

// Правила общения — проверяются после каждого действия
export const SOCIAL_INVARIANT_SQL = `
  select 'личный чат '||c.id||': участников '||count(m.uid) from chats c left join chat_members m on m.chat_id=c.id
    where c.kind='dm' group by c.id having count(m.uid) <> 2
  -- «сообщение от не-участника» не проверяется задним числом: вышедший из собрания оставляет историю в чате.
  -- Запрет писать в чужой чат проверяется в момент отправки (действие write_foreign_dm).
  union all select 'сообщение после блокировки в чате '||x.chat_id from messages x join chats c on c.id=x.chat_id and c.kind='dm'
    join chat_members o on o.chat_id=x.chat_id and o.uid<>x.uid
    join blocks bl on ((bl.uid=x.uid and bl.blocked=o.uid) or (bl.uid=o.uid and bl.blocked=x.uid)) and bl.created_at < x.created_at
  union all select 'подписка после блокировки' from follows f join blocks bl on
    ((bl.uid=f.follower and bl.blocked=f.followee) or (bl.uid=f.followee and bl.blocked=f.follower)) and bl.created_at < f.created_at
  union all select 'одобренный участник '||r.uid||' не в чате собрания '||r.meet_id from meet_reqs r join chats c on c.meet_id=r.meet_id
    where r.status='ok' and not exists(select 1 from chat_members m where m.chat_id=c.id and m.uid=r.uid)`;
