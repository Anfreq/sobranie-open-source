/* «Согласия и мои данные» — часть по требованию.
   1) возраст 16+ (заявление пользователя; сервер возраст проверить не может — хранит заявление и время);
   2) явное согласие на обработку данных о религиозных убеждениях (ст. 9(2)(a) GDPR) и его отзыв;
   3) экспорт всех своих данных (ст. 15 и 20 GDPR) файлом JSON.
   Серверные правила — миграция 032 (user_consents, record_consent, withdraw_religious_consent, export_my_data). */
window.__lazy_privacy=function(D){const {$,esc,cloud,sheet,closeSheet,toast,realSess,store,sbOn,pkey}=D;
const VER='2026-12-14';
const row=(id,html)=>`<label style="display:flex;gap:10px;align-items:flex-start;margin:10px 0;font-weight:400;cursor:pointer"><input type="checkbox" id="${id}" style="width:22px;height:22px;flex:none;margin:1px 0 0"><span class="small" style="line-height:1.4">${html}</span></label>`;
const REL_TEXT='<b>Я явно соглашаюсь</b> на обработку сведений о моих религиозных убеждениях: мои молитвы, публикации, церковь и служение, собрания, ячейки, подписки на церкви. Без этого согласия можно пользоваться картой и читать, но нельзя публиковать. Я могу отозвать согласие в любой момент в разделе «Согласия и мои данные».';
let mine=null;
async function load(){const r=await cloud('user_consents?select=*');mine=Array.isArray(r)?(r[0]||{}):null;return mine}
const active=c=>!!(c&&c.religious_at&&!(c.religious_withdrawn_at&&c.religious_withdrawn_at>=c.religious_at));
const fmt=t=>{try{return new Date(t).toLocaleDateString('ru-RU')}catch(e){return ''}};
async function record(age16,religious){const r=await cloud('rpc/record_consent',{method:'POST',body:{age16:!!age16,religious:!!religious,ver:VER}});return r!==null}

/* вызывается после входа: переносит выбор из регистрации на сервер; у старых аккаунтов без записи просит согласие */
async function sync(){if(!realSess())return;
  const em=(store.get('user',null)||{}).email||'';
  const pend=store.get('pendingConsent',null);
  if(pend&&(!pend.email||pend.email===em)){if(await record(true,pend.religious)){store.set('pendingConsent',null);store.set('privOk',em)}return}
  if(store.get('privOk','')===em&&em)return;
  const c=await load();if(c===null)return;
  if(c.age16_at){store.set('privOk',em);return}
  if(document.getElementById('t3')||document.getElementById('tour'))return;   // не перебиваем обучение: спросим при следующей проверке
  ask()}

/* старый аккаунт без записи: один раз спрашиваем возраст и согласие */
function ask(){sheet(`<h2 style="margin-top:0">Согласия</h2>
  <p class="small">Чтобы продолжить, подтверди возраст. Согласие на религиозные данные — по желанию.</p>
  ${row('pvage','Мне исполнилось 16 лет')}${row('pvrel',REL_TEXT)}
  <p class="small" id="pverr" role="alert" style="color:#d33;min-height:18px"></p>
  <div class="row"><button class="btn soft grow" id="pvlater">Позже</button><button class="btn grow" id="pvok">Сохранить</button></div>
  <p class="small" style="text-align:center;margin:10px 0 0"><a href="privacy.html" target="_blank" rel="noopener">Политика конфиденциальности</a></p>`);
  $('#pvlater').onclick=closeSheet;
  $('#pvok').onclick=async()=>{if(!$('#pvage').checked)return $('#pverr').textContent='Приложение для тех, кому исполнилось 16 лет. Отметь, если это так';
    $('#pvok').disabled=true;const ok=await record(true,$('#pvrel').checked);
    if(!ok){$('#pvok').disabled=false;return $('#pverr').textContent='Нет связи с сервером. Попробуй ещё раз'}
    store.set('privOk',(store.get('user',null)||{}).email||'');closeSheet();toast('Сохранено')}}

/* публикация отклонена сервером: нужно согласие */
async function need(){await load();open(true)}

async function open(fromError){
  const c=mine||(await load())||{};const on=active(c);
  const online=!!(sbOn()&&realSess());
  sheet(`<h2 style="margin-top:0">Согласия и мои данные</h2>
   ${fromError?'<p class="small" style="color:#b45309">Чтобы публиковать молитвы, записи и собрания, нужно твоё согласие на обработку религиозных данных.</p>':''}
   <div class="card"><b>Возраст</b><div class="small">${c.age16_at?'Подтверждено: мне 16 лет или больше ('+fmt(c.age16_at)+')':'Не подтверждено'}</div></div>
   <div class="card"><b>Религиозные данные</b>
     <div class="small" id="pvst">${on?'Согласие дано '+fmt(c.religious_at):(c.religious_withdrawn_at?'Согласие отозвано '+fmt(c.religious_withdrawn_at)+'. Публиковать нельзя, читать и пользоваться картой — можно':'Согласия нет. Публиковать нельзя, читать и пользоваться картой — можно')}</div>
     ${on?'<button class="btn soft full" id="pvwd" style="margin-top:8px">Отозвать согласие</button>':row('pvrel2',REL_TEXT)+'<button class="btn full" id="pvgive">Дать согласие</button>'}
   </div>
   <div class="card"><b>Мои данные</b><div class="small">Скачай всё, что приложение хранит о тебе: профиль, молитвы, публикации, собрания, подписки, согласия. Файл JSON, не чаще раза в минуту.</div>
     <button class="btn soft full" id="pvexp" style="margin-top:8px">Скачать мои данные</button></div>
   <p class="small" id="pverr" role="alert" style="color:#d33;min-height:18px;margin:4px 0"></p>
   <button class="btn soft full" id="pvclose">Закрыть</button>
   <p class="small" style="text-align:center;margin:10px 0 0"><a href="privacy.html" target="_blank" rel="noopener">Политика конфиденциальности</a></p>`);
  $('#pvclose').onclick=closeSheet;
  $('#pvexp').onclick=()=>exportData($('#pverr'));
  if($('#pvgive'))$('#pvgive').onclick=async()=>{if(!online)return $('#pverr').textContent='Нужен вход с интернетом';
    if(!$('#pvrel2').checked)return $('#pverr').textContent='Отметь согласие, если хочешь публиковать';
    $('#pvgive').disabled=true;if(!(await record(true,true))){$('#pvgive').disabled=false;return $('#pverr').textContent='Нет связи с сервером. Попробуй ещё раз'}
    mine=null;store.set('privOk',(store.get('user',null)||{}).email||'');toast('Согласие записано');open()};
  if($('#pvwd'))$('#pvwd').onclick=()=>withdraw()}

function withdraw(){
  sheet(`<h2 style="margin-top:0">Отозвать согласие?</h2>
   <p class="small">После отзыва ты не сможешь публиковать молитвы, записи, викторины и собрания. Читать и пользоваться картой можно. Согласие можно дать снова.</p>
   ${row('pverase','Заодно <b>удалить мои религиозные данные</b>: молитвы, публикации, викторины, мои собрания и заявки, членство в ячейках, подписки на церкви, церковь и стих в профиле. Это нельзя отменить.')}
   <p class="small">Личные сообщения в чужих чатах не удаляются — они часть переписки других людей. Всё сразу и навсегда можно стереть, удалив аккаунт.</p>
   <p class="small" id="pverr" role="alert" style="color:#d33;min-height:18px"></p>
   <div class="row"><button class="btn soft grow" id="pvno">Отмена</button><button class="btn grow" id="pvyes" style="background:#e0334f;color:#fff">Отозвать</button></div>`);
  $('#pverase').checked=true;$('#pvno').onclick=()=>open();
  $('#pvyes').onclick=async()=>{$('#pvyes').disabled=true;
    const r=await cloud('rpc/withdraw_religious_consent',{method:'POST',body:{erase:$('#pverase').checked}});
    if(r===null){$('#pvyes').disabled=false;return $('#pverr').textContent='Нет связи с сервером. Попробуй ещё раз'}
    mine=null;toast('Согласие отозвано');open()}}

function saveFile(name,obj){const blob=new Blob([JSON.stringify(obj,null,2)],{type:'application/json'});
  const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=name;a.rel='noopener';document.body.appendChild(a);a.click();
  setTimeout(()=>{URL.revokeObjectURL(a.href);a.remove()},4000)}
async function exportData(errEl){const day=new Date().toISOString().slice(0,10),name='sobranie-moi-dannye-'+day+'.json';
  if(sbOn()&&realSess()){
    const r=await cloud('rpc/export_my_data',{method:'POST',body:{}});
    if(r===null||!r.data){const m=String(cloud.err||'');if(errEl)errEl.textContent=/rate_limited/.test(m)?'Подожди минуту и попробуй снова':'Не удалось получить данные. Проверь интернет';return false}
    saveFile(name,r);toast('Файл с данными готов');return true}
  /* без сервера: только то, что хранится на этом устройстве (без хеша пароля) */
  const k=pkey?pkey():'',u=store.get('user',null)||{};
  saveFile(name,{format:'sobranie-export-local-1',generated_at:new Date().toISOString(),note:'Данные только с этого устройства',account:{name:u.name||'',email:u.email||''},profile:(store.get('profiles',{})||{})[k]||{}});
  toast('Файл с данными готов');return true}

return {sync,open,need,ask,withdraw,exportData,active}};
