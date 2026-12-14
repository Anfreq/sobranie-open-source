/* ==== Этап 3: подтверждение служителей и церквей, модерация, уведомления ==== */
const ST_RU={pending:'На рассмотрении',needs_info:'Требуются дополнительные сведения',approved:'Подтверждён',rejected:'Отклонён',revoked:'Подтверждение отозвано'};
const ST_IC={pending:'⏳',needs_info:'❓',approved:'✔︎',rejected:'✕',revoked:'⊘'};
const METHOD_RU={docs:'Официальные документы',site:'Официальный сайт / соцсети',email:'Официальная почта церкви',contact:'Контакт для проверки'};
let myMod=store.get('myMod',{roles:false,churches:false,reports:false}), myApproved=store.get('myApproved',[]), myChAdmin=store.get('myChAdmin',false);
const anyMod=()=>isCreator()||myMod.roles||myMod.churches||myMod.reports;
async function syncMyStatus(){if(!realSess())return;
  const [a,b,c,rv,cs]=await Promise.all(['roles','churches','reports'].map(p=>cloud('rpc/is_mod',{method:'POST',body:{p}})).concat([cloud('rpc/my_role_requests',{method:'POST',body:{}}),cloud('church_staff?select=church_id&is_admin=eq.true&uid=eq.'+me())]));
  myMod={roles:a===true,churches:b===true,reports:c===true};store.set('myMod',myMod);
  if(rv){myApproved=rv.filter(x=>x.status==='approved').map(x=>x.role);store.set('myApproved',myApproved)}
  if(cs){myChAdmin=cs.length>0;store.set('myChAdmin',myChAdmin)}}

/* --- файлы-доказательства: приватное хранилище, доступ только автору и проверяющим --- */
async function uploadEvidence(file){if(!file)return null;if(file.size>5*1024*1024){toast('Файл больше 5 МБ');return null}
  if(!/^(image\/(jpeg|png|webp|heic)|application\/pdf)$/.test(file.type)){toast('Можно PDF, JPG, PNG');return null}
  const S=await ensureSess(),c=sbc();if(!S)return null;const path=me()+'/'+Date.now()+'_'+file.name.replace(/[^\w.\-]+/g,'_').slice(-60);
  try{const r=await fetch(c.url+'/storage/v1/object/evidence/'+path,{method:'POST',headers:{apikey:c.key,Authorization:'Bearer '+S.at,'Content-Type':file.type,'x-upsert':'false'},body:file});return r.ok?path:null}catch(e){return null}}
/* удаление всех своих файлов-доказательств перед удалением аккаунта (Storage API; сервер delete_me ставит остаток в очередь).
   Повторы с растущей паузой, постраничный список, проверка в конце. Возвращает число оставшихся файлов (0 — всё удалено, -1 — не удалось проверить). */
async function purgeEvidence(){const S=await ensureSess(),c=sbc();if(!S||!me())return 0;const h={apikey:c.key,Authorization:'Bearer '+S.at,'Content-Type':'application/json'},u=String(me());
  const list=async()=>{const out=[];for(let off=0;off<10000;off+=1000){const r=await fetch(c.url+'/storage/v1/object/list/evidence',{method:'POST',headers:h,body:JSON.stringify({prefix:u,limit:1000,offset:off})});if(!r.ok)throw new Error('list');
      const a=(await r.json())||[];a.forEach(o=>{if(o&&o.name)out.push(u+'/'+o.name)});if(a.length<1000)break}return out};
  const wait=[400,1200,3000,0];
  for(let t=0;t<4;t++){try{const names=await list();if(!names.length)return 0;
      for(let i=0;i<names.length;i+=100){const r=await fetch(c.url+'/storage/v1/object/evidence',{method:'DELETE',headers:h,body:JSON.stringify({prefixes:names.slice(i,i+100)})});if(!r.ok)throw new Error('del')}}catch(e){}
    if(wait[t])await new Promise(r=>setTimeout(r,wait[t]))}
  try{return (await list()).length}catch(e){return -1}}
async function openEvidence(path){const S=await ensureSess(),c=sbc();if(!S)return;
  try{const r=await fetch(c.url+'/storage/v1/object/sign/evidence/'+path,{method:'POST',headers:{apikey:c.key,Authorization:'Bearer '+S.at,'Content-Type':'application/json'},body:JSON.stringify({expiresIn:300})});
    const j=await r.json();if(!r.ok||!j.signedURL)return toast('Нет доступа к файлу');window.open(c.url+'/storage/v1'+j.signedURL,'_blank','noopener')}catch(e){toast('Нет связи')}}
const fileField=(id)=>`<label>Документы или фото (до 3 файлов, PDF/JPG/PNG, до 5 МБ)</label><input type="file" id="${id}" accept="application/pdf,image/*" multiple><p class="small" style="margin:4px 0 0">🔒 Файлы видят только проверяющие. Не загружай паспорт целиком — достаточно письма или удостоверения от церкви.</p>`;
async function uploadAll(id){const fs=[...($('#'+id)?.files||[])].slice(0,3),out=[];for(const f of fs){const p=await uploadEvidence(f);if(!p)return null;out.push(p)}return out}
const rsnBox=(st)=>`${ST_IC[st]||''} ${ST_RU[st]||st}`;

/* --- профиль: служение и подтверждение (самому выбрать официальную роль нельзя) --- */
const v3DrawProfile=drawProfile;
drawProfile=function(){v3DrawProfile();if(isGuest())return;const P=prof();const roles=(P.roles||[]).filter(r=>r==='member'||r==='volunteer');
  const kind=$('#kind');if(kind){const po=kind.querySelector('option[value="pastor"]'),co=kind.querySelector('option[value="church"]');
    if(po&&!myApproved.length){po.disabled=true;po.textContent='Пастор / служитель — после подтверждения'}if(co&&!myChAdmin){co.disabled=true;co.textContent='Церковь — после создания страницы церкви'}
    if((kind.value==='pastor'&&!myApproved.length)||(kind.value==='church'&&!myChAdmin))kind.value='person'}
  const box=document.createElement('div');
  box.innerHTML=`<h2>Служение</h2><div class="card"><p class="small" style="margin:0 0 8px">По умолчанию каждый — участник. Официальные роли (пастор, диакон, лидер ячейки…) появляются только после проверки администрацией. Подтверждение говорит о реальном служении, а не о богословии.</p>
   <div style="display:flex;flex-wrap:wrap;gap:6px">${[['member','Участник'],['volunteer','Волонтёр']].map(([k,v])=>`<button class="chip ${roles.includes(k)?'on':''}" data-rl="${k}">${v}</button>`).join('')}${myApproved.map(r=>`<span class="tag">✔︎ ${esc(ROLE_RU[r]||r)}</span>`).join('')}</div>
   ${realSess()?'<div id="myrv" style="margin-top:10px"></div><button class="btn soft full" id="rvreq" style="margin-top:10px">Подать заявку на подтверждение служения</button>':'<p class="small">Подтверждение доступно после входа по почте.</p>'}
   ${realSess()?'<div id="mych" style="margin-top:12px"></div><button class="btn soft full" id="chnew2" style="margin-top:8px">⛪ Создать страницу церкви</button>':''}
   ${realSess()?'<div id="mycells" style="margin-top:12px"></div>':''}
   ${anyMod()&&realSess()?'<button class="btn full" id="modopen" style="margin-top:12px">🛡 Панель проверки</button>':''}</div>`;
  const anchor=$('#s-profile h2');anchor?anchor.before(box):$('#s-profile').append(box);
  box.querySelectorAll('[data-rl]').forEach(b=>b.onclick=async()=>{const k=b.dataset.rl;const cur=new Set((prof().roles||[]).filter(r=>r==='member'||r==='volunteer'));cur.has(k)?cur.delete(k):cur.add(k);const arr=[...cur];saveProf({...prof(),roles:arr});b.classList.toggle('on');
    if(realSess()){const r=await cloud('profiles?on_conflict=uid',{method:'POST',prefer:'resolution=merge-duplicates,return=minimal',body:{uid:me(),roles:arr,name:prof().name||user.name}});if(!r)toast('Не сохранилось на сервере')}});
  if(!realSess())return;
  if($('#modopen'))$('#modopen').onclick=()=>openModPanel('roles');
  $('#chnew2').onclick=()=>editChurch(null);$('#rvreq').onclick=()=>roleRequestForm();
  cloud('rpc/my_role_requests',{method:'POST',body:{}}).then(r=>{const b=$('#myrv');if(!b||!r)return;myApproved=r.filter(x=>x.status==='approved').map(x=>x.role);store.set('myApproved',myApproved);
    const chipsBox=box.querySelector('[data-rl]')?.parentElement;if(chipsBox){chipsBox.querySelectorAll('.tag').forEach(t=>t.remove());myApproved.forEach(r=>{const t=document.createElement('span');t.className='tag';t.textContent='✔︎ '+(ROLE_RU[r]||r);chipsBox.appendChild(t)})}
    b.innerHTML=r.length?'<b class="small">Мои заявки</b>'+r.map(x=>`<div class="card" style="margin:6px 0;padding:10px 12px"><div class="row"><b class="grow">${esc(ROLE_RU[x.role]||x.role)}</b><span class="small">${rsnBox(x.status)}</span></div>
      ${x.status==='needs_info'&&x.info_request?`<p class="small" style="margin:6px 0 0">Проверяющий просит: <b>${esc(x.info_request)}</b></p>`:''}${(x.status==='rejected'||x.status==='revoked')&&x.reason?`<p class="small" style="margin:6px 0 0">Причина: ${esc(x.reason)}</p>`:''}
      ${x.status==='needs_info'||x.status==='rejected'?`<button class="lnk" data-more="${x.id}">Дополнить и отправить снова</button>`:''}</div>`).join(''):'<p class="small">Заявок пока нет</p>';
    b.querySelectorAll('[data-more]').forEach(k=>k.onclick=()=>roleMoreForm(+k.dataset.more,r.find(x=>x.id===+k.dataset.more)))});
  cloud('church_staff?select=church_id,title,is_admin&uid=eq.'+me()).then(r=>{const b=$('#mych');if(!b||!r||!r.length)return;b.innerHTML='<b>Мои церкви</b>'+r.map(s=>{const c=chList.find(x=>x.id===s.church_id)||{name:'Церковь #'+s.church_id};return `<button class="card row" data-ch="${s.church_id}" style="width:100%;border:0;text-align:left;cursor:pointer;margin:6px 0">${chLogo(c,36)}<span class="grow">${esc(c.name)}${vchk(c.verified)}<br><span class="small">${c.verified?'Подтверждена':'Не подтверждена'}${s.is_admin?' · ты представитель':''}</span></span>›</button>`}).join('');b.querySelectorAll('[data-ch]').forEach(x=>x.onclick=()=>openChurch(+x.dataset.ch))});
  if(window.drawMyCells)drawMyCells()};

function roleRequestForm(){const chs=chList.filter(c=>!c.demo);
  sheet(`<h2 style="margin-top:0">Подтверждение служения</h2><p class="small" style="margin:0">Каждую роль проверяют отдельно. Пока заявка не одобрена, роль, значок и полномочия не выдаются.</p>
   <label for="rvr">Роль</label><select id="rvr">${VERIFIABLE.filter(k=>!myApproved.includes(k)).map(k=>`<option value="${k}">${ROLE_RU[k]}</option>`).join('')}</select>
   <label for="rvc">Церковь, где служишь</label><select id="rvc"><option value="">— не из списка / независимое служение —</option>${chs.map(c=>`<option value="${c.id}">${esc(c.name)}${c.verified?' ✔︎':''}</option>`).join('')}</select>
   <label for="rvn">Где и как давно служишь</label><textarea id="rvn" rows="3" maxlength="500" placeholder="Например: пастор церкви «Благодать», Киль, с 2019 года"></textarea>
   <label for="rve">Чем можно подтвердить</label><textarea id="rve" rows="3" maxlength="2000" placeholder="Ссылка на сайт церкви, где ты указан; контакт старшего пастора или правления; рукоположение"></textarea>
   ${fileField('rvf')}<p class="small" id="rverr" style="color:#d33;min-height:18px"></p><button class="btn full" id="rvgo">Отправить на проверку</button>`);
  $('#rvgo').onclick=async()=>{const ev=$('#rve').value.trim();if(ev.length<5&&!$('#rvf').files.length)return $('#rverr').textContent='Добавь, чем можно подтвердить служение';
    $('#rvgo').disabled=true;$('#rverr').textContent='Отправляю…';const files=await uploadAll('rvf');if(files===null){$('#rvgo').disabled=false;return $('#rverr').textContent='Файл не загрузился. Попробуй другой'}
    const r=await cloud('role_verifications',{method:'POST',prefer:'return=minimal',body:{role:$('#rvr').value,church_id:+$('#rvc').value||null,note:$('#rvn').value.trim()||null,evidence:ev||null,files}});
    if(!r){$('#rvgo').disabled=false;return $('#rverr').textContent=/duplicate|unique/i.test(cloud.err||'')?'Заявка на эту роль уже есть':'Не отправилось. Проверь интернет'}
    closeSheet();toast('Заявка отправлена ✓ Статус: на рассмотрении');drawProfile()}}
function roleMoreForm(id,x){sheet(`<h2 style="margin-top:0">Дополнить заявку · ${esc(ROLE_RU[x.role]||x.role)}</h2>${x.info_request?`<div class="card small">Проверяющий просит: <b>${esc(x.info_request)}</b></div>`:''}
   <label for="rme">Сведения</label><textarea id="rme" rows="4" maxlength="2000">${esc(x.evidence||'')}</textarea>${fileField('rmf')}<button class="btn full" id="rmgo" style="margin-top:12px">Отправить снова</button>`);
  $('#rmgo').onclick=async()=>{$('#rmgo').disabled=true;const nf=await uploadAll('rmf');if(nf===null){$('#rmgo').disabled=false;return toast('Файл не загрузился')}
    const r=await cloud('rpc/role_add_info',{method:'POST',body:{rid:id,ev:$('#rme').value.trim(),fl:[...(x.files||[]),...nf].slice(0,6)}});if(r==null){$('#rmgo').disabled=false;return toast(cloud.err||'Не получилось')}closeSheet();toast('Отправлено на повторную проверку ✓');drawProfile()}}

/* --- чужой профиль: только подтверждённые роли --- */
const v3OpenUser=openUser;
openUser=async function(uid){await v3OpenUser(uid);if(!uid||uid===me()||!sbOn())return;const rv=await cloud('role_verifications?select=role,church_id&status=eq.approved&uid=eq.'+uid);
  const sh=$('#sheet'),h=sh&&sh.querySelector('h2');if(!h)return;const ok=[...new Set((rv||[]).map(x=>x.role))];
  const d=document.createElement('div');d.style.cssText='display:flex;flex-wrap:wrap;gap:6px;margin:8px 0 0;align-items:center';
  d.innerHTML=ok.map(r=>`<span class="tag" title="Подтверждено администрацией">✔︎ ${esc(ROLE_RU[r]||r)}</span>`).join('')+(ok.length&&realSess()?'<button class="lnk small" id="ufake">Пожаловаться: ложный служитель</button>':'');
  (h.closest('.row')||h).after(d);if($('#ufake'))$('#ufake').onclick=()=>reportForm('minister',uid,'служителя')};
window.openUser=openUser;

function reportForm(kind,ref,what){if(isGuest()||!realSess())return needAcc('Отправлять жалобы');
  sheet(`<h2 style="margin-top:0">Жалоба на ${what}</h2><label for="rpw">Что не так</label><textarea id="rpw" rows="4" maxlength="800" placeholder="Например: выдаёт себя за пастора церкви, где не служит"></textarea><button class="btn full" id="rpgo" style="margin-top:12px">Отправить</button><p class="small">Жалобу увидят только администрация и модераторы.</p>`);
  $('#rpgo').onclick=async()=>{const t=$('#rpw').value.trim();if(t.length<5)return toast('Опиши проблему');const r=await cloud('reports',{method:'POST',body:{kind,ref:String(ref),who:prof().name||'',what:t}});if(!r){if(/duplicate|23505/.test(cloud.err||'')){closeSheet();return toast('Ты уже отправил жалобу — модераторы её рассмотрят')}return toast(/rate|limit|слишком/i.test(cloud.err||'')?'Слишком много жалоб, попробуй позже':/not found/.test(cloud.err||'')?'Это уже удалено':'Не отправилось')}closeSheet();toast('Жалоба отправлена. Спасибо!')}}

/* --- страница церкви: статус, заявка, рекомендации, жалоба --- */
const v3OpenChurch=openChurch;
openChurch=async function(id){await v3OpenChurch(id);const c=allChurches().find(x=>x.id===id);const sh=$('#sheet');if(!c||!sh)return;const h=sh.querySelector('h2');if(!h)return;
  if(!c.verified&&!c.demo)h.insertAdjacentHTML('beforeend',' <span class="tag" style="font-size:12px;vertical-align:middle">Не подтверждена</span>');
  if(c.demo)return;
  const staffEls=[...sh.querySelectorAll('[data-stt]')];if(staffEls.length&&sbOn()){const rv=await cloud('role_verifications?select=uid,role&status=eq.approved&uid=in.'+inList(staffEls.map(e=>e.dataset.stt)));
    staffEls.forEach(e=>{const okr=(rv||[]).filter(x=>x.uid===e.dataset.stt).map(x=>x.role);if(okr.includes(e.dataset.rl))e.innerHTML=e.innerHTML.replace(' (роль в церкви)',' · ✔︎ подтверждено')})}
  const box=document.createElement('div');const adm=!!sh.querySelector('#chedit');
  box.innerHTML=`${adm?'<h3 style="margin:16px 0 6px">Подтверждение церкви</h3><div id="chver" class="card small">Загружаю…</div><div id="chrec"></div>':''}
   <button class="lnk small" id="chrep" style="display:block;margin:14px auto 0">Пожаловаться на страницу</button>`;
  sh.append(box);$('#chrep').onclick=()=>reportForm('church',id,'страницу церкви');if(!adm)return;
  const rq=await cloud('rpc/my_church_requests',{method:'POST',body:{cid:id}});const last=(rq||[])[0];const b=$('#chver');if(!b)return;
  b.innerHTML=c.verified?'✔︎ Церковь подтверждена администрацией':last&&(last.status==='pending')?'⏳ Заявка на рассмотрении':
    `${last?rsnBox(last.status)+(last.info_request&&last.status==='needs_info'?`<br>Просят: <b>${esc(last.info_request)}</b>`:last.reason?'<br>Причина: '+esc(last.reason):'')+'<br><br>':'Статус: не подтверждена.<br>'}<button class="btn soft full" id="chapply">${last&&last.status==='needs_info'?'Дополнить заявку':'Подать заявку на подтверждение'}</button>`;
  if($('#chapply'))$('#chapply').onclick=()=>churchApplyForm(c,last&&last.status==='needs_info'?last:null);
  if(c.verified){const pr=await cloud('rpc/church_pending_roles',{method:'POST',body:{cid:id}});const rb=$('#chrec');if(rb&&pr&&pr.length){
    rb.innerHTML='<h3 style="margin:16px 0 6px">Заявки служителей нашей церкви</h3><p class="small" style="margin:0 0 6px">Ты можешь рекомендовать человека — решение принимает администрация.</p>'+pr.map(x=>`<div class="card row" style="margin:6px 0"><span class="grow"><b>${esc(x.name||'—')}</b>${x.nick?' @'+esc(x.nick):''}<br><span class="small">${esc(ROLE_RU[x.role]||x.role)} · ${rsnBox(x.status)}</span></span>${x.rec?'<span class="small">✓ рекомендован</span>':`<button class="btn" style="height:36px" data-rec="${x.id}">Рекомендовать</button>`}</div>`).join('');
    rb.querySelectorAll('[data-rec]').forEach(k=>k.onclick=async()=>{k.disabled=true;const r=await cloud('rpc/recommend_role',{method:'POST',body:{rid:+k.dataset.rec,cid:id}});toast(r==null?(cloud.err||'Не получилось'):'Рекомендация отправлена ✓');openChurch(id)})}}};
window.openChurch=openChurch;

function churchApplyForm(c,prev){sheet(`<h2 style="margin-top:0">${prev?'Дополнить заявку':'Подтверждение церкви'}</h2>${prev&&prev.info_request?`<div class="card small">Проверяющий просит: <b>${esc(prev.info_request)}</b></div>`:''}
   <p class="small" style="margin:0">Проверяем, что страница принадлежит этой церкви: название, адрес, конфессию, контакты и официальные соцсети берём со страницы — проверь, что они заполнены.</p>
   ${prev?'':`<label for="cvm">Как подтвердить принадлежность</label><select id="cvm">${Object.entries(METHOD_RU).map(([k,v])=>`<option value="${k}">${v}</option>`).join('')}</select>`}
   <label for="cve">Доказательства</label><textarea id="cve" rows="4" maxlength="3000" placeholder="Ссылка на сайт/импрессум, где указана эта церковь; официальная почта, на которую можно написать; контакт пастора или правления"></textarea>
   ${prev?'':'<label for="cvp">Контакт для проверки (телефон или e-mail)</label><input id="cvp" maxlength="120">'}
   ${fileField('cvf')}<p class="small" id="cverr" style="color:#d33;min-height:18px"></p><button class="btn full" id="cvgo">Отправить</button>`);
  $('#cvgo').onclick=async()=>{const ev=$('#cve').value.trim();if(ev.length<5&&!$('#cvf').files.length)return $('#cverr').textContent='Добавь доказательства';$('#cvgo').disabled=true;$('#cverr').textContent='Отправляю…';
    const files=await uploadAll('cvf');if(files===null){$('#cvgo').disabled=false;return $('#cverr').textContent='Файл не загрузился'}
    const r=prev?await cloud('rpc/church_add_info',{method:'POST',body:{rid:prev.id,ev,fl:files}}):await cloud('rpc/apply_church_verification',{method:'POST',body:{cid:c.id,m:$('#cvm').value,ev,fl:files,ct:{contact:$('#cvp').value.trim()}}});
    if(r==null){$('#cvgo').disabled=false;return $('#cverr').textContent=/cv_open|duplicate/.test(cloud.err||'')?'Заявка уже на рассмотрении':(cloud.err||'Не отправилось')}
    closeSheet();toast('Заявка отправлена ✓ Статус: на рассмотрении');openChurch(c.id)}}

/* --- панель проверки (администратор и назначенные модераторы) --- */
let MODAPI=null;
async function openModPanel(tab){if(!realSess())return;try{if(!MODAPI){await lazyLoad('modpanel');MODAPI=window.__lazy_modpanel({$,esc,cloud,sheet,toast,ago,inList,normNick,openUser,openChurch,syncChurches,openEvidence,ST_RU,ROLE_RU,METHOD_RU,rsnBox,realSess,isCreator,anyMod,myMod:()=>myMod})}return MODAPI.openModPanel(tab)}catch(e){toast('Панель не загрузилась. Проверь интернет')}}
window.openModPanel=openModPanel;

/* панель создателя: вход в проверку вместо старых списков */
const v3DrawAdmin=drawAdmin;
drawAdmin=function(){v3DrawAdmin();const h=$('#s-admin h1');if(!h||!realSess())return;const d=document.createElement('div');
  d.innerHTML='<button class="btn full" id="admmod" style="margin:10px 0">🛡 Панель проверки: служители, церкви, жалобы, история, модераторы</button>';h.after(d);$('#admmod').onclick=()=>openModPanel('roles')};

/* --- уведомления --- */
let notifs=store.get('notifs',[]);
async function syncNotifs(){if(!realSess())return;const r=await cloud('notifications?select=*&order=created_at.desc&limit=60');if(!r)return;
  const was=new Set(notifs.map(n=>n.id));const fresh=r.filter(n=>!n.read&&!was.has(n.id));notifs=r;store.set('notifs',notifs);paintBell();if(fresh.length&&was.size)toast('🔔 '+fresh[0].title);
  if(fresh.some(n=>n.kind==='verification'))syncMyStatus()}
function paintBell(){let b=$('#bell');if(!b){b=document.createElement('button');b.id='bell';b.className='glass';b.setAttribute('aria-label','Уведомления');
    b.style.cssText='position:fixed;top:calc(env(safe-area-inset-top,0px) + 12px);right:12px;z-index:30;width:42px;height:42px;border-radius:50%;border:0;font-size:19px;cursor:pointer;display:grid;place-items:center';document.body.append(b);b.onclick=openNotifs}
  const n=notifs.filter(x=>!x.read).length;b.style.display=realSess()?'grid':'none';b.innerHTML='🔔'+(n?`<span class="dot" style="position:absolute;top:-2px;right:-2px">${n>9?'9+':n}</span>`:'')}
async function openNotifs(){sheet(`<h2 style="margin-top:0">Уведомления</h2>${notifs.length?notifs.map(n=>`<button class="card" data-nf="${n.id}" style="display:block;width:100%;border:0;text-align:left;cursor:pointer;margin:6px 0;${n.read?'opacity:.65':''}"><b>${esc(n.title)}</b>${n.body?`<br><span class="small">${esc(n.body)}</span>`:''}<br><span class="small">${ago(Date.parse(n.created_at))}</span></button>`).join(''):'<p class="small">Пока пусто</p>'}`);
  const un=notifs.filter(n=>!n.read).map(n=>n.id);if(un.length){await cloud('notifications?id=in.'+inList(un),{method:'PATCH',body:{read:true}});notifs.forEach(n=>n.read=true);store.set('notifs',notifs);paintBell()}
  $('#sheet').onclick=e=>{const b=e.target.closest('[data-nf]');if(!b)return;const n=notifs.find(x=>x.id===+b.dataset.nf);if(!n||!n.ref)return;const [k,v]=n.ref.split(':');$('#sheet').onclick=null;
    if(k==='meet'){closeSheet();show('map');setTimeout(()=>openMeet(SRV+(+v)),200)}else if(k==='church')openChurch(+v);else if(k==='cell'&&window.openCell)openCell(+v);else if(k==='role'){closeSheet();show('profile')}else if(k==='user')openUser(v)}}
Object.assign(window,{drawProfile,drawAdmin,openNotifs});
setTimeout(()=>{syncMyStatus();syncNotifs();paintBell()},1500);setInterval(()=>{if(!document.hidden)syncNotifs()},40000);
