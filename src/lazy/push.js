/* «Уведомления на этом телефоне» — Web Push, часть по требованию (серверная часть: миграция 033, функция push-send).
   Принципы: включается ТОЛЬКО по нажатию (разрешение браузера спрашиваем в этот момент), выключается тут же и при выходе;
   сервер шлёт пустой сигнал — текст «Есть новости» показывает сам телефон, содержимого и сведений о вере в push нет. */
window.__lazy_push=function(D){const {$,esc,cloud,sheet,closeSheet,toast,realSess,store,pushPub}=D;
const CATS=[['meets','Собрания и заявки'],['cells','Ячейки и приглашения'],['social','Подписки'],['verification','Подтверждение служения'],['moderation','Сообщения модерации']];
const ua=()=>{const u=navigator.userAgent||'';return /iPhone|iPad|iPod/.test(u)?'ios':/Android/.test(u)?'android':'desktop'};
const standalone=()=>{try{return navigator.standalone===true||matchMedia('(display-mode: standalone)').matches}catch(e){return false}};
const supported=()=>'serviceWorker' in navigator&&'PushManager' in window&&'Notification' in window;
const key=()=>{const s=String(pushPub||'');if(!s)return null;const b=atob(s.replace(/-/g,'+').replace(/_/g,'/')+'='.repeat((4-s.length%4)%4));return Uint8Array.from(b,c=>c.charCodeAt(0))};
const email=()=>(store.get('user',null)||{}).email||'';
async function getSub(){try{const reg=await navigator.serviceWorker.ready;return await reg.pushManager.getSubscription()}catch(e){return null}}
const cats=()=>store.get('pushCats',null)||CATS.map(c=>c[0]);
/* что мешает включить: null — можно */
function blocker(){if(!supported())return ua()==='ios'&&!standalone()?'ios':'unsupported';if(ua()==='ios'&&!standalone())return 'ios';if(!pushPub)return 'nokey';if(Notification.permission==='denied')return 'denied';return null}
async function enable(c){const k=key();if(!k||blocker())return false;
  const perm=await Notification.requestPermission();   // только по нажатию пользователя
  if(perm!=='granted')return false;
  const reg=await navigator.serviceWorker.ready;let sub=await reg.pushManager.getSubscription();
  if(!sub)sub=await reg.pushManager.subscribe({userVisibleOnly:true,applicationServerKey:k});
  const j=sub.toJSON();const r=await cloud('rpc/push_subscribe',{method:'POST',body:{ep:j.endpoint,k:j.keys&&j.keys.p256dh,a:j.keys&&j.keys.auth,ua:ua(),c:(c||cats()).join(',')}});
  if(r===null){try{await sub.unsubscribe()}catch(e){}return false}   // сервер не принял — не оставляем подписку «в воздухе»
  store.set('pushOn',email());store.set('pushCats',c||cats());return true}
async function disable(){const sub=await getSub();let ok=true;
  if(sub){const j=sub.toJSON();const r=await cloud('rpc/push_unsubscribe',{method:'POST',body:{ep:j.endpoint}});if(r===null)ok=false;try{await sub.unsubscribe()}catch(e){}}
  store.set('pushOn','');return ok}
/* при запуске: если уведомления были включены — обновить подписку на сервере (адрес мог смениться); исчезла — считаем выключенными */
async function resync(){if(store.get('pushOn','')!==email()||!email()||!realSess())return;
  if(!supported()||Notification.permission!=='granted'){store.set('pushOn','');return}
  const sub=await getSub();if(!sub){store.set('pushOn','');return}
  const j=sub.toJSON();await cloud('rpc/push_subscribe',{method:'POST',body:{ep:j.endpoint,k:j.keys&&j.keys.p256dh,a:j.keys&&j.keys.auth,ua:ua(),c:cats().join(',')}})}
async function open(){const b=blocker(),on=store.get('pushOn','')===email()&&!!(await getSub());
  const note={ios:'На iPhone уведомления работают только у приложения, добавленного на экран «Домой»: в Safari нажми «Поделиться» → «На экран „Домой“», открой «Собрание» оттуда и вернись сюда.',
    unsupported:'Этот браузер не поддерживает уведомления. Всё остальное работает как обычно.',nokey:'На этом сервере уведомления пока не настроены.',
    denied:'Разрешение выключено в настройках браузера или телефона для этого сайта. Включи его там — и вернись сюда.'}[b]||'';
  sheet(`<h2 style="margin-top:0">Уведомления на этом телефоне</h2>
  <p class="small">Это по желанию. Придёт короткий сигнал «Есть новости» — <b>без текста</b>: ни имён, ни молитв, ни названий собраний в нём нет, они видны только внутри приложения. Выключить можно здесь в любой момент; при выходе из аккаунта уведомления на этом телефоне отключаются.</p>
  ${note?`<div class="card" id="pnote">${esc(note)}</div>`:''}
  <div id="pcats" style="margin:8px 0">${CATS.map(([id,t])=>`<label style="display:flex;gap:10px;align-items:center;margin:8px 0;font-weight:400"><input type="checkbox" data-c="${id}" ${cats().includes(id)?'checked':''} style="width:22px;height:22px" ${b?'disabled':''}>${esc(t)}</label>`).join('')}</div>
  ${on?'<button class="btn soft full" id="pushoff">Выключить уведомления на этом телефоне</button>':`<button class="btn full" id="pushon" ${b?'disabled':''}>Включить уведомления</button>`}
  <button class="btn soft full" id="pushx" style="margin-top:8px">Закрыть</button>`);
  const pick=()=>[...document.querySelectorAll('#pcats [data-c]')].filter(x=>x.checked).map(x=>x.dataset.c);
  $('#pushx').onclick=closeSheet;
  document.querySelectorAll('#pcats [data-c]').forEach(x=>x.onchange=async()=>{store.set('pushCats',pick());if(on){const s=await getSub();if(s)await cloud('rpc/push_set_cats',{method:'POST',body:{ep:s.toJSON().endpoint,c:pick().join(',')}})}});
  if($('#pushon'))$('#pushon').onclick=async()=>{$('#pushon').disabled=true;let ok=false;try{ok=await enable(pick())}catch(e){}
    if(ok){toast('Уведомления включены');open()}else{toast(Notification.permission==='denied'?'Разрешение не дано':'Не получилось включить');open()}};
  if($('#pushoff'))$('#pushoff').onclick=async()=>{const ok=await disable();toast(ok?'Уведомления выключены':'Выключено на телефоне; на сервере снимется при следующем входе');open()}}
return {open,enable,disable,resync,blocker,supported}};
