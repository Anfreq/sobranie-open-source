// Виртуальные жители «Собрания». 20 именных + генератор до 100 по тем же образцам (детерминированно по номеру).
// У каждого: роль, активность в час, часы активности, набор действий с весами и настройки профиля
// (закрытый профиль → подписки через одобрение; dm_from: all | followers | none).
// Почты — только @example.test (зарезервированный домен, писем нет). Реальных данных нет.

const uid = (i) => '00000000-0000-4000-8000-' + String(1000000000000 + i).slice(1);
const DAY = [6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20];   // 7–21 по Берлину зимой (UTC+1)
const NIGHT = [21, 22, 23, 0, 1, 2];

// Образцы поведения. Ведущие чаще делают собрания «с одобрением», чтобы одобрение заявок проверялось регулярно.
const HOST = { create_meet: 3, approve: 6, double_approve: 1, reject: 1, invite: 2, cancel_meet: 0.3, move_request: 0.3, race_last_seat: 0.6, meet_chat: 1, approve_follow: 1, pray: 0.5 };
const ARCH = {
  'ведущий': { activity: 0.30, actions: HOST, approvedShare: 0.6 },
  'постоянный': { activity: 0.18, actions: { join: 5, leave: 1, browse: 2, meet_chat: 2, follow: 1, dm: 1, reply_dm: 1, pray: 1, support_prayer: 2, join_retry: 0.5 } },
  'непостоянный': { activity: 0.22, actions: { join: 3, leave: 3, dm_retry: 0.5, lost_commit_retry: 0.5, follow: 1, unfollow: 1 } },
  'новенький': { activity: 0.07, actions: { browse: 4, join: 1, follow: 1, pray: 1 } },
  'молитвенник': { activity: 0.15, actions: { pray: 2, support_prayer: 4, follow: 1, reply_dm: 1 } },
  'общительный': { activity: 0.20, actions: { dm: 3, reply_dm: 3, follow: 2, approve_follow: 2, block: 0.3, unblock: 0.5, meet_chat: 1 } },
  'ночной': { activity: 0.15, night: true, actions: { join_full: 4, join: 2, dm: 1 } },
  'нарушитель': { activity: 0.12, actions: { peek_invite: 2, self_approve: 2, join_invite_uninvited: 2, read_foreign_reqs: 2, edit_foreign_meet: 1, read_foreign_dm: 2, write_foreign_dm: 2 } },
};

const NAMED = [
  ['Пётр', 'ведущий'], ['Марфа', 'ведущий'], ['Лука', 'ведущий', { travelTz: 'America/New_York', actions: { ...HOST, create_series: 2 } }],
  ['Анна', 'постоянный'], ['Иван', 'постоянный'], ['Мария', 'постоянный', { private: true }], ['Андрей', 'постоянный'],
  ['Ольга', 'молитвенник'], ['Сергей', 'постоянный', { dm_from: 'followers' }], ['Наталья', 'молитвенник', { private: true }],
  ['Тимофей', 'общительный'], ['Кирилл', 'непостоянный'], ['Дарья', 'общительный', { dm_from: 'followers' }], ['Глеб', 'непостоянный'],
  ['Вера', 'новенький', { dm_from: 'none' }], ['Павел', 'новенький'], ['Лидия', 'новенький', { private: true }],
  ['Семён', 'ночной'], ['Нарушитель-1', 'нарушитель'], ['Нарушитель-2', 'нарушитель'],
];
// Доли для жителей сверх 20: как в живой общине — больше участников, немного ведущих и нарушителей.
const MIX = ['постоянный', 'постоянный', 'постоянный', 'непостоянный', 'новенький', 'новенький', 'молитвенник', 'общительный', 'ведущий', 'ночной', 'постоянный', 'нарушитель'];

export function makeResidents(n = 20) {
  const out = [];
  for (let i = 1; i <= n; i++) {
    const [name, arch, extra] = i <= NAMED.length ? NAMED[i - 1]
      : [`Житель-${i}`, MIX[(i * 7) % MIX.length], (i % 9 === 0 ? { private: true } : i % 11 === 0 ? { dm_from: 'followers' } : {})];
    const a = ARCH[arch];
    out.push({
      id: 'r' + i, uid: uid(i), email: `resident${i}@example.test`, name, role: arch,
      activity: a.activity, hours: a.night ? NIGHT : DAY, actions: a.actions, approvedShare: a.approvedShare || 0,
      private: false, dm_from: 'all', ...(extra || {}),
    });
  }
  return out;
}

export const RESIDENTS = makeResidents(20);
