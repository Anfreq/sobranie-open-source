/* «Собрание» — сервис-воркер. Версия подставляется при сборке. */
const VERSION='__BUILD__';
const CACHE='sobranie-'+VERSION;
const V='?v='+VERSION;
const CORE=['./','index.html','app.css'+V,'assets.js'+V,'app.js'+V,'manifest.webmanifest','icons/icon-192.png','icons/icon-512.png','icons/icon-180.png'];
self.addEventListener('install',e=>{e.waitUntil(caches.open(CACHE).then(c=>c.addAll(CORE)))});           // новая версия ждёт, пока пользователь не нажмёт «Обновить»
self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k.startsWith('sobranie-')&&k!==CACHE).map(k=>caches.delete(k)))).then(()=>self.clients.claim()))});
self.addEventListener('message',e=>{if(e.data==='SKIP_WAITING')self.skipWaiting()});
self.addEventListener('fetch',e=>{const r=e.request,u=new URL(r.url);
  if(r.method!=='GET'||u.origin!==location.origin)return;                       // Supabase, карты, шрифты — всегда напрямую в сеть, не кэшируем данные пользователей
  if(u.pathname.endsWith('/version.json'))return;                               // проверка обновлений — только из сети
  // звуки: имена с хешем содержимого — неизменяемы; отдельный кэш переживает обновления приложения (не скачиваем заново)
  if(u.pathname.includes('/sounds/')&&u.pathname.endsWith('.mp3')){e.respondWith(caches.open('sob-sounds-v1').then(ca=>ca.match(r).then(c=>c||fetch(r).then(res=>{if(res.ok)ca.put(r,res.clone());return res}))));return}
  // Библия (Синодальный перевод): текст не меняется — отдельный кэш переживает обновления приложения; читанные книги доступны без сети
  if(/\/bible\/(\d\d|index)\.json$/.test(u.pathname)){e.respondWith(caches.open('sob-bible-v1').then(ca=>ca.match(r).then(c=>c||fetch(r).then(res=>{if(res.ok)ca.put(r,res.clone());return res}))));return}
  if(r.mode==='navigate'&&/\.html$/.test(u.pathname)&&!/\/index\.html$/.test(u.pathname)){   // статичные страницы (политика, правила, удаление аккаунта): своя копия, index.html приложения не трогаем
    e.respondWith(fetch(r).then(res=>{if(res.ok){const cp=res.clone();caches.open(CACHE).then(ca=>ca.put(r,cp))}return res}).catch(()=>caches.match(r).then(c=>c||fetch(r))));return}
  if(r.mode==='navigate'){   // сначала сеть (до 4 с) — так новая версия приходит сразу при открытии; без сети — сохранённая копия
    e.respondWith(Promise.race([fetch(r,{cache:'no-store'}).then(res=>{if(res.ok){const cp=res.clone();caches.open(CACHE).then(ca=>ca.put('index.html',cp))}return res}),new Promise((_,no)=>setTimeout(no,4000))]).catch(()=>caches.match('index.html').then(c=>c||fetch(r))));return}
  e.respondWith(caches.match(r).then(c=>c||fetch(r).then(res=>{if(res.ok){const cp=res.clone();caches.open(CACHE).then(ca=>ca.put(r,cp))}return res})))});
/* Web Push: сервер шлёт ПУСТОЙ сигнал (без текста). Показываем только общее «Есть новости» — содержимое push не читаем и не показываем.
   Сами уведомления — внутри приложения (под защитой входа). */
self.addEventListener('push',e=>{e.waitUntil(self.registration.showNotification('Собрание',{body:'Есть новости',tag:'sobranie-news',icon:'icons/icon-192.png',badge:'icons/icon-192.png',data:{}}))});
self.addEventListener('notificationclick',e=>{e.notification.close();e.waitUntil(self.clients.matchAll({type:'window',includeUncontrolled:true}).then(cs=>{const c=cs.find(x=>'focus' in x);if(c)return c.focus();return self.clients.openWindow('./')}))});
