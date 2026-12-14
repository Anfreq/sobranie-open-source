// Создаёт пару ключей VAPID для Web Push. Запускает ВЛАДЕЛЕЦ у себя в терминале: node tools/gen_vapid.mjs
// Без сети и без записи в файлы. Закрытый ключ показывается один раз на экране: вставьте его в Netlify (VAPID_PRIVATE_KEY)
// и не копируйте в чат, Git, заметки и скриншоты. Открытый ключ (VAPID_PUBLIC_KEY) не секрет: он уходит и в приложение.
import { generateKeyPairSync } from 'node:crypto';
const { privateKey } = generateKeyPairSync('ec', { namedCurve: 'prime256v1' });
const j = privateKey.export({ format: 'jwk' });
const pub = Buffer.concat([Buffer.from([4]), Buffer.from(j.x, 'base64url'), Buffer.from(j.y, 'base64url')]).toString('base64url');
console.log('VAPID_PUBLIC_KEY  (можно публиковать): ' + pub);
console.log('VAPID_PRIVATE_KEY (СЕКРЕТ, только в Netlify): ' + j.d);
console.log('VAPID_SUBJECT: mailto:<ваша рабочая почта> или https://<адрес сайта>');
