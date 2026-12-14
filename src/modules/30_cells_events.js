/* ==== Этап 3: категории, места, режимы доступа, лимит мест, ячейки ==== */
const CAT_RU={service:'Богослужение',cell:'Домашняя ячейка',prayer:'Молитвенное собрание',bible:'Изучение Библии',youth:'Молодёжная встреча',worship:'Прославление',evangel:'Евангелизация',fellowship:'Общение',charity:'Помощь / благотворительность',nature:'Встреча на природе',conference:'Конференция / семинар',family:'Семейная встреча',kids:'Детское служение',other:'Другое'};
const CAT2TYPE={service:'cross',cell:'home',prayer:'pray',bible:'book',youth:'music',worship:'music',evangel:'mic',fellowship:'home',charity:'cross',nature:'water',conference:'mic',family:'home',kids:'home',other:'cross'};
const PLACE_RU={church:'⛪ Церковь',home:'🏠 Дом',park:'🌳 Парк',street:'🛣 Улица',cafe:'☕ Кафе',beach:'🏖 Пляж',forest:'🌲 Лес',nature:'⛰ Природа',rented:'🏢 Арендованное помещение',other:'📍 Другое место'};
const VIS_RU={all:'Открыто всем',approved:'Закрытое — по заявке, я одобряю каждого',invite:'Закрытое — только по приглашению'};
Object.assign(window,{CAT_RU,PLACE_RU});

function pickOnMap(cb){closeSheet();show('map');toast('Нажми на карту, где будет встреча');
  try{if(MAPMODE==='gl'&&MAPGL)MAPGL.once('click',e=>cb(e.lngLat.lat,e.lngLat.lng));else if(L0&&L0.once)L0.once('click',e=>cb(e.latlng.lat,e.latlng.lng));else cb(null)}catch(e){cb(null)}}
async function geocode(q){try{const r=await osmFetch('https://nominatim.openstreetmap.org/search?format=jsonv2&limit=1&addressdetails=1&accept-language=ru&q='+encodeURIComponent(q));const j=await r.json();
  if(j[0]){const a=j[0].address||{};return{lat:+j[0].lat,lng:+j[0].lon,area:a.suburb||a.city_district||a.neighbourhood||a.quarter||a.town||a.city||a.village||''}}}catch(e){}return null}

const privateMeetingPlace=(kind,visibility)=>kind==='home'||visibility!=='all';
const privatePointRequired='Отметь точку на карте. Точный адрес этого места не отправляется в сервис поиска.';

/* --- новое собрание (заменяет прежнюю форму, всё прежнее сохранено) --- */
let meetDraft=null;
function meetForm(pre){if(isGuest())return needAcc('Создавать собрания');if(!realSess())return toast('Войди по почте, чтобы создавать собрания на карте');
  const d0=new Date(Date.now()+864e5),dv=d0.getFullYear()+'-'+two(d0.getMonth()+1)+'-'+two(d0.getDate());const D=meetDraft||{cat:'cell',place:'home',vis:'all',dt:dv,h:'19:00',du:'2',lang:'Русский',...(pre||{})};meetDraft=D;
  sheet(`<h2 style="margin-top:0">${D.cell_id?'Встреча ячейки':'Новое собрание'}</h2>
  <label for="ft">Название</label><input id="ft" maxlength="80" value="${esc(D.t||'')}" placeholder="Например, молитва по средам">
  <label for="fc">Категория</label><select id="fc">${Object.entries(CAT_RU).map(([k,t])=>`<option value="${k}" ${D.cat===k?'selected':''}>${t}</option>`).join('')}</select>
  <div class="row"><div class="grow"><label for="fdt">Дата</label><input id="fdt" type="date" value="${D.dt}"></div><div class="grow"><label for="fh">Начало</label><input id="fh" type="time" value="${D.h}"></div></div>
  <label for="fdu">Сколько длится</label><select id="fdu">${[['1','1 час'],['1.5','1,5 часа'],['2','2 часа'],['3','3 часа'],['5','5 часов'],['8','Весь день']].map(([v,t])=>`<option value="${v}" ${D.du===v?'selected':''}>${t}</option>`).join('')}</select>
  <label for="fp">Где</label><select id="fp">${Object.entries(PLACE_RU).map(([k,t])=>`<option value="${k}" ${D.place===k?'selected':''}>${t}</option>`).join('')}</select>
  <label for="fa">Адрес</label><input id="fa" value="${esc(D.addr||'')}" placeholder="Улица, дом, город — или укажи точку на карте">
  <button class="btn soft full" id="fpick" style="margin-top:8px">${D.lat!=null?'✓ Точка выбрана — изменить':'📍 Указать точку на карте'}</button>
  <label for="fn">Ориентир</label><input id="fn" maxlength="300" value="${esc(D.note||'')}" placeholder="Например: у фонтана, вход со двора, 3 этаж">
  <button class="btn soft full" id="fph" style="margin-top:8px">${D.photo?'✓ Фото места':'📷 Фото места (необязательно)'}</button>
  <label for="fv">Кто может прийти</label><select id="fv">${Object.entries(VIS_RU).map(([k,t])=>`<option value="${k}" ${D.vis===k?'selected':''}>${t}</option>`).join('')}</select>
  <label id="flxw"><input type="checkbox" id="flx" ${D.lx?'checked':''}> Показать точное место на карте всем</label>
  <label id="fhostw" class="small" style="display:flex;gap:8px;align-items:flex-start"><input type="checkbox" id="fhost"> <span>Показывать моё имя тем, кому разрешён доступ. Выключено по умолчанию, отозвать можно в любой момент в карточке собрания</span></label>
  <p class="small" id="fvh" style="margin:4px 0 0"></p>
  <label for="fcap">Лимит участников (необязательно)</label><input id="fcap" type="number" min="1" max="10000" inputmode="numeric" value="${esc(D.cap||'')}" placeholder="Без ограничения">
  <label for="fl">Язык</label><input id="fl" value="${esc(D.lang)}">
  <label for="fab">Описание</label><textarea id="fab" rows="3" maxlength="600" placeholder="Что будет, что взять с собой">${esc(D.about||'')}</textarea>
  <p class="small" id="ferr" style="color:#d33;min-height:18px"></p><button class="btn full" id="fsave">Опубликовать на карте</button>`);
  const keep=()=>Object.assign(D,{t:$('#ft').value,cat:$('#fc').value,dt:$('#fdt').value,h:$('#fh').value,du:$('#fdu').value,place:$('#fp').value,addr:$('#fa').value,note:$('#fn').value,vis:$('#fv').value,lx:$('#flx').checked,cap:$('#fcap').value,lang:$('#fl').value,about:$('#fab').value});
  const hint=()=>{const v=$('#fv').value,p=$('#fp').value,lx=$('#flx').checked;$('#flxw').style.display=v==='all'?'flex':'none';$('#fvh').textContent=v==='all'?(lx?(p==='home'?'⚠️ Это твой дом: точный адрес и место на карте увидят все, в том числе гости. Перед публикацией попросим подтвердить.':'Точное место, расстояние и маршрут видны всем.'):'На карте — только район (~500 м). Записаться может любой, точный адрес — после твоего одобрения. Чтобы показать точное место всем, отметь галочку.'):v==='invite'?'Собрание не видно на карте никому, кроме приглашённых. Пригласить можно после публикации.':'На карте — только район. Точный адрес увидят те, кого ты одобришь.'};
  $('#fv').onchange=hint;$('#fp').onchange=hint;$('#flx').onchange=hint;hint();
  $('#fc').onchange=()=>{const c=$('#fc').value;if(c==='nature'&&$('#fp').value==='home')$('#fp').value='park';if(c==='service'&&$('#fp').value==='home')$('#fp').value='church';hint()};
  $('#fpick').onclick=()=>{keep();pickOnMap((la,ln)=>{if(la!=null){D.lat=la;D.lng=ln}meetForm()})};
  $('#fph').onclick=()=>pickImage(900,600,u=>{D.photo=u;$('#fph').textContent='✓ Фото места'});
  $('#fsave').onclick=async()=>{keep();const t=D.t.trim(),addr=D.addr.trim();if(t.length<2)return $('#ferr').textContent='Напиши название';
    const st=new Date(D.dt+'T'+(D.h||'19:00'));if(isNaN(st))return $('#ferr').textContent='Проверь дату и время';const en=new Date(st.getTime()+parseFloat(D.du)*36e5);if(en.getTime()<Date.now())return $('#ferr').textContent='Это время уже прошло';
    const cap=D.cap?Math.round(+D.cap):null;if(cap!=null&&!(cap>=1&&cap<=10000))return $('#ferr').textContent='Лимит — от 1 до 10000';
    if(D.vis==='all'&&D.lx&&D.place==='home'&&!confirm('Это открытое собрание у тебя дома.\n\nТочный адрес и место на карте увидят все пользователи «Собрания», в том числе гости.\n\nОпубликовать с домашним адресом?\n(Если нет — сними галочку «Показать точное место»: на карте будет только район.)'))return $('#ferr').textContent='Не опубликовано. Можно снять галочку точного места.';
    const privatePlace=privateMeetingPlace(D.place,D.vis);
    if(privatePlace&&(addr||D.lx)&&D.lat==null)return $('#ferr').textContent=privatePointRequired;
    $('#fsave').disabled=true;$('#ferr').textContent='Сохраняю…';
    if(previewDb&&!(await cloud('meet_place_private?select=meet_id&limit=0'))){$('#fsave').disabled=false;return $('#ferr').textContent='На тестовой базе нужны миграции 012 и 013. Собрание не сохранено.'}
    let lat=D.lat,lng=D.lng,area=D.area||'';const g=!privatePlace&&addr&&lat==null?await geocode(addr):null;
    // адрес введён, но не найден (или сервис не ответил) и точка не отмечена — не публикуем «куда-нибудь» (раньше: центр карты / GPS)
    if(addr&&!g&&lat==null){$('#fsave').disabled=false;return $('#ferr').textContent=osmIsDown('nomi')?'Сервис поиска адресов сейчас не отвечает. Отметь точку на карте (кнопка выше) или попробуй через минуту.':'Не удалось найти этот адрес. Уточни улицу, дом и город — или отметь точку на карте.'}
    if(g){area=g.area;lat=g.lat;lng=g.lng}
    else if(!privatePlace&&!area&&lat!=null){const rg=await revGeo(lat,lng);area=rg?.area||''}
    if(lat==null){if(myPos){[lat,lng]=myPos}else{const c=L0?L0.getCenter():{lat:54.33,lng:10.14};lat=c.lat;lng=c.lng}}
    const P=prof();   // точные координаты; у закрытых сервер сам покажет на карте только квадрат ~500 м
    const body={t,type:CAT2TYPE[D.cat]||'cross',category:D.cat,place_kind:D.place,place_note:D.note.trim()||null,place_photo:D.photo||null,capacity:cap,cell_id:D.cell_id||null,church_id:D.church_id||null,
      lat,lng,area:area||'Район не указан',lang:D.lang.trim()||'Русский',
      host:P.name||user.name,nick:P.nick||null,about:D.about.trim()||null,starts_at:st.toISOString(),ends_at:en.toISOString(),vis:D.vis};
    body.loc_exact=D.vis==='all'&&!!D.lx;   // согласие организатора на публичную точную точку (для любого типа места)
    if(!body.church_id)delete body.church_id;
    const r=await cloud('meets?select=id',{method:'POST',body});if(!r||!r[0]){$('#fsave').disabled=false;return $('#ferr').textContent=cloud.err&&!/fetch|Нет связи/.test(cloud.err)?'Сервер: '+cloud.err:'Не получилось сохранить. Проверь интернет'}
    if($('#fhost')&&$('#fhost').checked){const hp=await cloud('meets?id=eq.'+r[0].id,{method:'PATCH',prefer:'return=minimal',body:{host_public:true}});if(hp===null)toast('Собрание сохранено, но имя не отмечено. Включи в карточке собрания')}
    await cloud('meet_private',{method:'POST',body:{meet_id:r[0].id,addr:addr||null,lat,lng}});meetDraft=null;
    closeSheet();show('map');filter='all';drawChips();await syncMeets();try{L0&&L0.setView([body.lat,body.lng],15)}catch(e){}
    toast(D.vis==='invite'?'Собрание создано ✓ Открой его и пригласи людей':'Собрание на карте ✓');if(D.vis==='invite')setTimeout(()=>openMeet(SRV+r[0].id),400)}}
$('#add').onclick=()=>{meetDraft=null;meetForm()};
window.meetForm=meetForm;

/* --- для ведущего: фото места и приглашения --- */
window.meetHostExtras=async function(m){const sh=$('#sheet');if(!sh||window._mid!==m.id||sh.querySelector('#minv'))return;const box=document.createElement('div');
  box.innerHTML=`${m.vis==='invite'?'<h3 style="margin:16px 0 6px">Приглашённые</h3><div id="minvl" class="small">Загружаю…</div><div class="row" style="margin-top:6px"><input id="minv" placeholder="@ник" class="grow"><button class="btn" id="minvgo" style="flex:none">Пригласить</button></div>':''}`;
  const ref=sh.querySelector('#mreqs');(ref||sh.lastElementChild).after(box);if(m.vis!=='invite')return;
  const load=async()=>{const r=await cloud('meet_invites?select=uid&meet_id=eq.'+m.sid);const ids=(r||[]).map(x=>x.uid);const pr=ids.length?await cloud('profiles_public?select=uid,name,nick&uid=in.'+inList(ids)):[];
    $('#minvl').innerHTML=(pr||[]).length?(pr||[]).map(p=>`${esc(p.name||'—')}${p.nick?' @'+esc(p.nick):''}`).join(', '):'Пока никого. Пригласи по нику — человек увидит собрание и получит доступ.'};load();
  $('#minvgo').onclick=async()=>{const n=normNick($('#minv').value);if(!n)return;const p=await cloud('profiles_public?select=uid&nick=eq.'+encodeURIComponent(n));if(!p||!p[0])return toast('Ник не найден');
    const r=await cloud('meet_invites',{method:'POST',body:{meet_id:m.sid,uid:p[0].uid}});toast(r?'Приглашение отправлено ✓':'Уже приглашён или нет связи');$('#minv').value='';load()}};
/* фото места в карточке */
const v3OpenSrvMeet=openSrvMeet;
openSrvMeet=async function(m,keep){const p=v3OpenSrvMeet(m,keep);setTimeout(async()=>{if(window._mid!==m.id)return;const h=$('#sheet h2');if(!h||$('#mphoto'))return;
  const r=await cloud('meets?select=place_photo&id=eq.'+m.sid);const ph=r&&r[0]&&r[0].place_photo;if(ph&&/^(https:|data:image\/)/.test(ph)&&window._mid===m.id&&!$('#mphoto')){const im=document.createElement('img');im.id='mphoto';im.alt='Фото места';im.src=ph;im.style.cssText='width:100%;max-height:200px;object-fit:cover;border-radius:20px;margin:4px 0 10px';h.before(im)}/* только https/data-картинки, DOM-методы */},50);return p};

/* ===================== ЯЧЕЙКИ ===================== */
let cells=store.get('cells',[]);
let ledCells=new Set();   // группы, которые ведёт текущий пользователь (rpc/my_led_cells)
const isLeader=c=>!!c&&((c.leader!=null&&c.leader===me())||ledCells.has(c.id));
/* список групп: только публичные колонки (018); координаты — rpc/cells_map (открытые с согласием лидера + свои) */
async function syncCells(){if(!sbOn())return;const [r,pins,led]=await Promise.all([cloud('cells?select=id,name,cover,church_id,lang,ckind,access,area,members,created_at&order=members.desc&limit=200'),cloud('rpc/cells_map',{method:'POST',body:{}}),realSess()?cloud('rpc/my_led_cells',{method:'POST',body:{}}):null]);if(!r)return;
  const pm=new Map((Array.isArray(pins)?pins:[]).map(p=>[p.id,p]));ledCells=new Set(Array.isArray(led)?led:[]);
  cells=r.map(c=>{const p=pm.get(c.id);return p?{...c,lat:p.lat,lng:p.lng}:c});store.set('cells',cells)}
const cellIc=(c,s=44)=>c.cover?`<img src="${esc(c.cover)}" alt="" style="width:${s}px;height:${s}px;border-radius:${s*.32}px;object-fit:cover;flex:none">`:`<span style="width:${s}px;height:${s}px;border-radius:${s*.32}px;flex:none;display:grid;place-items:center;background:linear-gradient(145deg,#9ee6c3,#7cc4ff);font-size:${s*.48}px">🏠</span>`;
const cellCard=c=>`<button class="card row" data-cell="${c.id}" style="width:100%;border:0;text-align:left;cursor:pointer;margin:6px 0">${cellIc(c)}<span class="grow"><b>${esc(c.name)}</b><br><span class="small">${c.members} ${c.members%10===1&&c.members%100!==11?'участник':'участников'} · ${c.access==='open'?'открытая':'по заявке'}${c.area?' · '+esc(c.area):''}</span></span>›</button>`;
window.drawMyCells=async function(){const b=$('#mycells');if(!b)return;const r=await cloud('cell_members?select=cell_id,role,status&uid=eq.'+me());await syncCells();const box=$('#mycells');if(!box)return;
  const mine=(r||[]).map(x=>({...x,c:cells.find(c=>c.id===x.cell_id)})).filter(x=>x.c);
  box.innerHTML=`<b>Мои ячейки</b>${mine.length?mine.map(x=>cellCard(x.c).replace('›',x.status==='ok'?(x.role==='leader'?'лидер ›':x.role==='helper'?'помощник ›':'›'):x.status==='invited'?'приглашение ›':'заявка ›')).join(''):'<p class="small" style="margin:4px 0">Ты пока не в ячейке</p>'}<button class="btn soft full" id="cellnew" style="margin-top:6px">🏠 Создать ячейку</button>`;
  box.querySelectorAll('[data-cell]').forEach(x=>x.onclick=()=>openCell(+x.dataset.cell));$('#cellnew').onclick=()=>editCell(null)};

async function openCell(id){await syncCells();const c=cells.find(x=>x.id===id);if(!c)return toast('Ячейка не найдена');const uid=me();
  /* карточка: rpc/cell_detail отдаёт описание, расписание, лидера и правила только тем, кому разрешено (018) */
  const dr=await cloud('rpc/cell_detail',{method:'POST',body:{p_id:id}});const dd=(Array.isArray(dr)&&dr[0])||null;if(dd)Object.assign(c,dd);
  const closedHidden=!dd&&c.access!=='open';
  const [mm,lp]=await Promise.all([realSess()?cloud('cell_members?select=uid,role,status&cell_id=eq.'+id):null,c.leader?cloud('profiles_public?select=uid,name,nick,photo&uid=eq.'+c.leader):null]);
  const myRow=(mm||[]).find(x=>x.uid===uid),staff=isLeader(c)||(myRow&&myRow.status==='ok'&&myRow.role==='helper'),isMem=myRow&&myRow.status==='ok',L=(lp&&lp[0])||{};
  const ch=c.church_id?chList.find(x=>x.id===c.church_id):null;const evs=meets.filter(m=>m.cell_id===id&&stOf(m)!=='past');
  sheet(`<div style="margin:-6px -6px 0;height:120px;border-radius:24px;overflow:hidden;background:${c.cover?`url(${esc(c.cover)}) center/cover`:'linear-gradient(135deg,#9ee6c3,#7cc4ff 60%,#b49bff)'}"></div>
   <h2 style="margin:12px 0 2px">${esc(c.name)}</h2><p class="small" style="margin:0">${[c.ckind==='temporary'?'Временная':'Постоянная',c.access==='open'?'Открытая':'Вступление по заявке',c.lang,c.area].filter(Boolean).map(esc).join(' · ')}</p>
   <div class="row" style="margin:12px 0;text-align:center"><div class="grow"><b>${c.members}</b><br><span class="small">участников</span></div><div class="grow"><b>${evs.length}</b><br><span class="small">встреч впереди</span></div></div>
   <p class="small" style="margin:0">Лидер: ${c.leader?`<button class="lnk" data-u="${c.leader}">${esc(L.name||'—')}${L.nick?' @'+esc(L.nick):''}</button>`:'—'}${ch?` · Церковь: <button class="lnk" data-op="${ch.id}">${esc(ch.name)}${vchk(ch.verified)}</button>`:' · независимая ячейка'}</p>
   <div class="row" style="margin-top:12px">${!realSess()?'<button class="btn grow" id="cjoin">Вступить</button>':!myRow?`<button class="btn grow" id="cjoin">${c.access==='open'?'Вступить':'Подать заявку'}</button>`:myRow.status==='invited'?'<button class="btn grow" id="cacc">Принять приглашение</button><button class="btn soft grow" id="cleave">Отказаться</button>':myRow.status==='wait'?'<button class="btn soft grow" id="cleave">Отменить заявку</button>':`<button class="btn grow" id="cchat">💬 Чат ячейки</button>${c.leader!==uid?'<button class="btn soft grow" id="cleave">Выйти</button>':''}`}</div>
   ${realSess()&&!isLeader(c)?'<button class="lnk small" id="crep" style="display:block;margin:12px auto 0">⚑ Пожаловаться на группу</button>':''}
   ${closedHidden?'<p class="small" style="margin:12px 0 0">Закрытая группа: описание, расписание и встречи видны участникам. Подайте заявку, чтобы вступить.</p>':''}
   ${c.about?`<div class="card" style="margin-top:12px"><p style="margin:0;white-space:pre-line">${esc(c.about)}</p></div>`:''}
   ${(c.schedule||[]).length?`<h3 style="margin:14px 0 6px">Расписание</h3>${c.schedule.map(s=>`<div class="card row" style="margin:6px 0"><b class="grow">${esc(s.n||'Встреча')}</b><span class="small">${WD_RU[+s.d]||''}, ${esc(s.t||'')}</span></div>`).join('')}`:''}
   ${isMem||staff?`<div id="crules"></div>`:''}
   ${evs.length?`<h3 style="margin:14px 0 6px">Ближайшие встречи</h3>${evs.map(m=>`<button class="card row" data-mm="${m.id}" style="width:100%;border:0;text-align:left;cursor:pointer;margin:6px 0"><span class="grow"><b>${esc(m.t)}</b><br><span class="small">${esc(timeOf(m))}</span></span>›</button>`).join('')}`:''}
   ${staff?`<div class="row" style="margin-top:12px;flex-wrap:wrap;gap:8px"><button class="btn soft grow" id="cmeet">+ Встреча</button><button class="btn soft grow" id="cmem">👥 Участники</button><button class="btn soft grow" id="cedit">✏️ Изменить</button></div>`:''}`);
  if($('#crep'))$('#crep').onclick=()=>reportForm('cell',id,'группу');
  const sh=$('#sheet');sh.querySelectorAll('[data-u]').forEach(b=>b.onclick=()=>openUser(b.dataset.u));sh.querySelectorAll('[data-op]').forEach(b=>b.onclick=()=>openChurch(+b.dataset.op));sh.querySelectorAll('[data-mm]').forEach(b=>b.onclick=()=>openMeet(+b.dataset.mm));
  if((isMem||staff)&&$('#crules')){const t=c.rules;if(t&&$('#crules'))$('#crules').innerHTML=`<h3 style="margin:14px 0 6px">Правила</h3><div class="card small" style="white-space:pre-line">${esc(t)}</div>`}
  if($('#cjoin'))$('#cjoin').onclick=async()=>{if(isGuest()||!realSess())return needAcc('Вступать в ячейки');$('#cjoin').disabled=true;const r=await cloud('cell_members',{method:'POST',body:{cell_id:id,uid}});
    if(!r||!r[0]){$('#cjoin').disabled=false;return toast('Не получилось. Проверь интернет')}toast(r[0].status==='ok'?'Ты в ячейке ✓ Чат открыт':'Заявка отправлена ✓ Лидер получит уведомление');openCell(id)};
  if($('#cacc'))$('#cacc').onclick=async()=>{await cloud('cell_members?cell_id=eq.'+id+'&uid=eq.'+uid,{method:'PATCH',body:{status:'ok'}});toast('Добро пожаловать ✓');openCell(id)};
  if($('#cleave'))$('#cleave').onclick=async()=>{if(!confirm('Выйти из ячейки?'))return;await cloud('cell_members?cell_id=eq.'+id+'&uid=eq.'+uid,{method:'DELETE'});openCell(id)};
  if($('#cchat'))$('#cchat').onclick=async()=>{const r=await cloud('chats?select=id&cell_id=eq.'+id);if(r&&r[0]){closeSheet();await syncChats();openChat(CHAT+r[0].id)}else toast('Чат пока недоступен')};
  if($('#cmeet'))$('#cmeet').onclick=()=>{meetDraft=null;meetForm({cell_id:id,cat:'cell',place:'home',vis:c.access==='open'?'all':'approved',t:c.name+' — встреча',church_id:c.church_id||null})};
  if($('#cedit'))$('#cedit').onclick=()=>editCell(c);if($('#cmem'))$('#cmem').onclick=()=>cellMembers(c,mm||[])}
window.openCell=openCell;

async function cellMembers(c,mm){const ids=mm.map(x=>x.uid);const pr=ids.length?await cloud('profiles_public?select=uid,name,nick&uid=in.'+inList(ids)):[];const pm=new Map((pr||[]).map(p=>[p.uid,p]));const lead=isLeader(c);
  const SR={ok:'',wait:'ждёт одобрения',invited:'приглашён'},RR={leader:'Лидер',helper:'Помощник',member:'Участник'};
  sheet(`<h2 style="margin-top:0">Участники · ${esc(c.name)}</h2>${mm.sort((a,b)=>(a.status==='wait')-(b.status==='wait')).reverse().map(x=>{const p=pm.get(x.uid)||{};return `<div class="card row" style="margin:6px 0"><button class="lnk grow" style="text-align:left" data-u="${x.uid}"><b>${esc(p.name||'—')}</b>${p.nick?' @'+esc(p.nick):''}<br><span class="small">${RR[x.role]}${SR[x.status]?' · '+SR[x.status]:''}</span></button>
    ${x.status==='wait'?`<button class="btn" style="height:36px" data-cok="${x.uid}">✓</button>`:''}${lead&&x.role!=='leader'&&x.status==='ok'?`<button class="lnk" data-chelp="${x.uid}" data-r="${x.role==='helper'?'member':'helper'}">${x.role==='helper'?'Снять помощника':'Сделать помощником'}</button>`:''}${x.role!=='leader'?`<button class="lnk" data-crm="${x.uid}" style="color:#e0334f">✕</button>`:''}</div>`}).join('')}
   <h3>Пригласить</h3><div class="row"><input id="cinv" placeholder="@ник" class="grow"><button class="btn" id="cinvgo" style="flex:none">Пригласить</button></div><p class="small">Приглашённый сам решает, принять ли приглашение.</p>`);
  const sh=$('#sheet');sh.onclick=async e=>{const t=e.target;const u=t.closest('[data-u]');if(u){sh.onclick=null;return openUser(u.dataset.u)}
    const ok=t.closest('[data-cok]'),hp=t.closest('[data-chelp]'),rm=t.closest('[data-crm]');
    if(ok)await cloud('cell_members?cell_id=eq.'+c.id+'&uid=eq.'+ok.dataset.cok,{method:'PATCH',body:{status:'ok'}});
    if(hp)await cloud('cell_members?cell_id=eq.'+c.id+'&uid=eq.'+hp.dataset.chelp,{method:'PATCH',body:{role:hp.dataset.r}});
    if(rm){if(!confirm('Убрать из ячейки?'))return;await cloud('cell_members?cell_id=eq.'+c.id+'&uid=eq.'+rm.dataset.crm,{method:'DELETE'})}
    if(ok||hp||rm){sh.onclick=null;const r=await cloud('cell_members?select=uid,role,status&cell_id=eq.'+c.id);await syncCells();cellMembers(cells.find(x=>x.id===c.id)||c,r||[])}};
  $('#cinvgo').onclick=async e=>{e.stopPropagation();const n=normNick($('#cinv').value);if(!n)return;const p=await cloud('profiles_public?select=uid&nick=eq.'+encodeURIComponent(n));if(!p||!p[0])return toast('Ник не найден');
    const r=await cloud('cell_members',{method:'POST',body:{cell_id:c.id,uid:p[0].uid}});toast(r?'Приглашение отправлено ✓':'Уже в ячейке или нет связи');const m2=await cloud('cell_members?select=uid,role,status&cell_id=eq.'+c.id);cellMembers(c,m2||[])}}

function editCell(c){if(!realSess())return needAcc('Создавать ячейки');const e=c||{name:'',access:'closed',ckind:'permanent',lang:'Русский',schedule:[{d:3,t:'19:00',n:'Встреча ячейки'}]};let cover=e.cover||null;
  const myCh=chList.filter(x=>!x.demo);
  sheet(`<h2 style="margin-top:0">${c?'Ячейка':'Новая ячейка'}</h2><p class="small" style="margin:0">Создать ячейку может любой верующий — от церкви или самостоятельно.</p>
   <button class="btn soft full" id="ccov" style="margin-top:10px">${cover?'✓ Обложка':'Обложка'}</button>
   <label for="cnm">Название</label><input id="cnm" maxlength="80" value="${esc(e.name)}" placeholder="Например, Ячейка «Свет» в Гаардене">
   <label for="cab2">Описание</label><textarea id="cab2" rows="3" maxlength="2000">${esc(e.about||'')}</textarea>
   ${c?'':`<label for="cch">Церковь</label><select id="cch"><option value="">Независимая ячейка</option>${myCh.map(x=>`<option value="${x.id}">${esc(x.name)}</option>`).join('')}</select><p class="small" style="margin:4px 0 0">Ячейку от имени церкви может создать только её служитель с правом «Организовывать ячейки».</p>`}
   <div class="row"><div class="grow"><label for="cac">Вступление</label><select id="cac"><option value="open" ${c&&e.access!=='open'?'':'selected'}>Открытое</option><option value="closed" ${c&&e.access!=='open'?'selected':''}>Закрытое — по заявке</option></select></div>
   <div class="grow"><label for="ckd">Тип</label><select id="ckd"><option value="permanent">Постоянная</option><option value="temporary" ${e.ckind==='temporary'?'selected':''}>Временная</option></select></div></div>
   <label for="clg">Язык</label><input id="clg" value="${esc(e.lang||'Русский')}"><label for="car">Район</label><input id="car" value="${esc(e.area||'')}" placeholder="Например, Гаарден"><label for="cad">Адрес встреч</label><input id="cad" maxlength="300" placeholder="Улица, дом, город"><p class="small" id="cadh" style="margin:4px 0 0"></p>
   <label for="csd">Регулярная встреча</label><div class="row" style="gap:6px"><select id="csd" style="flex:1.2">${WD_RU.map((w,k)=>`<option value="${k}" ${(e.schedule&&e.schedule[0]&&+e.schedule[0].d===k)?'selected':''}>${w}</option>`).join('')}</select><input id="cst" type="time" value="${esc((e.schedule&&e.schedule[0]&&e.schedule[0].t)||'19:00')}" style="flex:.9"></div>
   <label for="crl">Правила (видят только участники)</label><textarea id="crl" rows="3" maxlength="2000" placeholder="Например: приходим вовремя, уважаем друг друга, о личном — не за пределами группы"></textarea>
   <p class="small" id="ceer" style="color:#d33;min-height:18px"></p><button class="btn full" id="cgo">${c?'Сохранить':'Создать ячейку'}</button>${c&&isLeader(c)?'<button class="lnk" id="cdl" style="display:block;margin:12px auto 0;color:#e0334f">Удалить ячейку</button>':''}`);
  if(c&&$('#crl'))$('#crl').value=c.rules||'';
  $('#ccov').onclick=()=>pickImage(900,450,u=>{cover=u;$('#ccov').textContent='✓ Обложка'});
  $('#cgo').onclick=async()=>{const name=$('#cnm').value.trim();if(name.length<2)return $('#ceer').textContent='Напиши название';$('#cgo').disabled=true;
    const body={name,cover,about:$('#cab2').value.trim()||null,rules:$('#crl').value.trim()||null,access:$('#cac').value,ckind:$('#ckd').value,lang:$('#clg').value.trim()||'Русский',area:$('#car').value.trim()||null,schedule:[{d:+$('#csd').value,t:$('#cst').value,n:'Встреча ячейки'}]};
    if(!c){const cid=+($('#cch')?.value||0);if(cid)body.church_id=cid}
    const cad=($('#cad')?.value||'').trim(),PV=window._cellPriv;
    const PK=window._cellPick;let ex=null;   // точные координаты, без сдвига; у закрытой ячейки сервер сам огрубит точку на карте
    if(PK){ex={lat:PK.lat,lng:PK.lng};if(!body.area&&PK.area)body.area=PK.area}
    else if(cad&&(!PV||PV.addr!==cad||PV.lat==null)){$('#cgo').disabled=false;return $('#ceer').textContent=privatePointRequired}
    else if(PV&&PV.lat!=null&&body.access==='open'&&!(c&&c.loc_exact)){ex={lat:PV.lat,lng:PV.lng}}   // открываем ячейку — берём сохранённую точную точку
    if(body.access==='open'&&ex&&!(c&&c.loc_exact&&c.access==='open'&&!PK&&(!cad||(PV&&PV.addr===cad)))&&!confirm('Ячейка открытая: точный адрес встреч и место на карте увидят все пользователи «Собрания», в том числе гости.\n\nЕсли это твой дом — точно публикуем?\n(Если нет — выбери «Закрытое — по заявке».)')){$('#cgo').disabled=false;return $('#ceer').textContent='Не сохранено. Можно выбрать закрытый формат.'}
    window._cellPick=null;
    if(ex){body.lat=ex.lat;body.lng=ex.lng;body.loc_exact=body.access==='open'}   // согласие лидера на точную точку
    else if(body.access!=='open')body.loc_exact=false;
    if(!ex&&(!c||c.lat==null||(c.area||'')!==(body.area||''))){const p=mapCenter();body.lat=p.lat;body.lng=p.lng;body.loc_exact=false}
    if(previewDb&&!(await cloud('cell_private?select=cell_id&limit=0'))){$('#cgo').disabled=false;return $('#ceer').textContent='На тестовой базе нужны миграции 012 и 013. Ячейка не сохранена.'}
    /* запись без возврата колонок: PATCH — return=minimal; POST — только id (018 не даёт SELECT по всем колонкам) */
    const r=c?await cloud('cells?id=eq.'+c.id,{method:'PATCH',body,prefer:'return=minimal'}):await cloud('cells?select=id',{method:'POST',body});
    if(!r||(!c&&!r[0])){$('#cgo').disabled=false;return $('#ceer').textContent=body.church_id&&/security|policy/i.test(cloud.err||'')?'Нет права создавать ячейки от этой церкви':'Не сохранилось. Проверь интернет'}
    const cid=c?c.id:r[0].id;
    if(cad||ex||PV){const pv={cell_id:cid,addr:cad||null,lat:ex?ex.lat:PV?.lat??null,lng:ex?ex.lng:PV?.lng??null};await cloud('cell_private?on_conflict=cell_id',{method:'POST',prefer:'resolution=merge-duplicates',body:pv})}
    toast(c?'Сохранено ✓':'Ячейка создана ✓ Она уже на карте, чат готов');await syncCells();try{drawPins()}catch(e){}openCell(cid)};
  if($('#cdl'))$('#cdl').onclick=async()=>{if(!confirm('Удалить ячейку? Чат ячейки тоже удалится.'))return;await cloud('cells?id=eq.'+c.id,{method:'DELETE',prefer:'return=minimal'});closeSheet();toast('Ячейка удалена');syncCells()}}

/* ячейки на экране «Сейчас» */
const v3DrawFeedCells=drawFeed;
drawFeed=function(){v3DrawFeedCells();const host=$('#s-feed');if(!host||!cells.length&&!realSess())return;const w=document.createElement('div');
  const near=cells.slice().sort((a,b)=>myPos&&a.lat!=null&&b.lat!=null?km(myPos,[a.lat,a.lng])-km(myPos,[b.lat,b.lng]):b.members-a.members).slice(0,4);
  w.innerHTML=`<div class="row" style="margin:18px 0 6px"><h2 class="grow" style="margin:0">Ячейки</h2>${realSess()?'<button class="lnk" id="cellnew2">+ Создать</button>':''}</div>${near.length?near.map(cellCard).join(''):'<p class="small">Пока нет ячеек рядом — создай первую.</p>'}`;
  const ch=host.querySelector('[data-ch]');const anchor=ch?ch.parentElement:null;anchor?anchor.after(w):host.append(w);
  w.querySelectorAll('[data-cell]').forEach(x=>x.onclick=()=>openCell(+x.dataset.cell));if($('#cellnew2'))$('#cellnew2').onclick=()=>editCell(null)};
Object.assign(window,{drawFeed,openSrvMeet});
setTimeout(()=>syncCells().then(()=>drawFeedIfOpen()),1300);
