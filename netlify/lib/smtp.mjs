// Минимальный SMTP-клиент (Node, без зависимостей): отправка одного письма по TLS (порт 465).
// Пароль приложения Gmail — только в переменных Netlify, никогда не попадает в ответы и журналы.
import tls from 'node:tls';

const enc = (s) => Buffer.from(s, 'utf8').toString('base64');
const encHeader = (s) => '=?UTF-8?B?' + enc(s) + '?=';

// тело письма в base64: точки и служебные строки не ломают протокол
function wrap76(s) { return s.match(/.{1,76}/g)?.join('\r\n') || ''; }

// адрес для заголовка: русское имя кодируется по RFC 2047, сам адрес остаётся как есть
export function encAddress(v) {
  const s = String(v || '').replace(/[\r\n]/g, '').trim();
  const m = s.match(/^"?(.*?)"?\s*<([^<>\s]+)>$/);
  if (!m) return s;
  const name = m[1].trim();
  if (!name) return '<' + m[2] + '>';
  return (/^[\x20-\x7e]*$/.test(name) ? '"' + name.replace(/["\\]/g, '') + '"' : encHeader(name)) + ' <' + m[2] + '>';
}

export function buildMessage({ from, to, subject, html }) {
  const headers = [
    'From: ' + encAddress(from),
    'To: ' + encAddress(to),
    'Subject: ' + encHeader(subject),
    'Date: ' + new Date().toUTCString(),
    'MIME-Version: 1.0',
    'Content-Type: text/html; charset=UTF-8',
    'Content-Transfer-Encoding: base64',
  ];
  return headers.join('\r\n') + '\r\n\r\n' + wrap76(enc(html));
}

// connect — для тестов (подменить сокет); по умолчанию TLS к серверу
export async function sendMail({ host = 'smtp.gmail.com', port = 465, user, pass, from, to, subject, html, connect, timeoutMs = 15000 }) {
  if (!user || !pass) throw new Error('smtp-config');
  const sock = connect ? await connect() : tls.connect({ host, port, servername: host });
  let buf = '';
  const queue = [];           // ожидающие ответы
  const replies = [];         // готовые ответы
  const pump = () => {
    while (replies.length && queue.length) queue.shift()(replies.shift());
  };
  sock.setEncoding('utf8');
  sock.on('data', (chunk) => {
    buf += chunk;
    let i;
    while ((i = buf.indexOf('\n')) !== -1) {
      const line = buf.slice(0, i).replace(/\r$/, '');
      buf = buf.slice(i + 1);
      // многострочный ответ: «250-...» продолжается, «250 ...» — последняя строка
      if (/^\d{3} /.test(line) || /^\d{3}$/.test(line)) {
        const code = +line.slice(0, 3);
        // собрать ответ: предыдущие строки уже накоплены в lastBuf
        replies.push({ code, text: line });
        pump();
      }
    }
  });
  sock.on('error', () => { /* ошибка сокета обработается ожиданием ответа */ });
  const wait = () => new Promise((resolve, reject) => {
    const t = setTimeout(() => reject(new Error('smtp-timeout')), timeoutMs);
    queue.push((r) => { clearTimeout(t); resolve(r); });
    pump();
  });
  const expect = async (ok) => {
    const r = await wait();
    if (!ok.includes(r.code)) throw new Error('smtp-' + r.code); // только код, без текста сервера
    return r;
  };
  const send = (line) => sock.write(line + '\r\n');
  try {
    await expect([220]);
    send('EHLO sobranie.local'); await expect([250]);
    send('AUTH LOGIN'); await expect([334]);
    send(enc(user)); await expect([334]);
    send(enc(pass)); await expect([235]);
    send('MAIL FROM:<' + from.replace(/^.*<|>.*$/g, '') + '>'); await expect([250]);
    send('RCPT TO:<' + to + '>'); await expect([250, 251]);
    send('DATA'); await expect([354]);
    sock.write(buildMessage({ from, to, subject, html }) + '\r\n.\r\n');
    await expect([250]);
    send('QUIT');
  } finally {
    sock.end();
  }
}
