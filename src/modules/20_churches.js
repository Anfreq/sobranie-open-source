/* ==== Этап 2: церковные роли, полномочия, страницы церквей и служителей ==== */
const ROLE_RU={member:'Участник',volunteer:'Волонтёр',pastor:'Пастор',deacon:'Диакон',presbyter:'Пресвитер',bishop:'Епископ',priest:'Священник',apostle:'Апостол',evangelist:'Евангелист',preacher:'Проповедник',missionary:'Миссионер',youth_leader:'Молодёжный лидер',cell_leader:'Лидер ячейки',worship_leader:'Руководитель прославления',mentor:'Духовный наставник',church_rep:'Представитель церкви',minister:'Другое служение'};
const VERIFIABLE=['pastor','deacon','presbyter','bishop','priest','apostle','evangelist','preacher','missionary','youth_leader','cell_leader','worship_leader','mentor','church_rep','minister'];
const PERM_RU={create_service:'Создавать богослужения',manage_church:'Управлять страницей',manage_cells:'Организовывать ячейки',answer_questions:'Отвечать на вопросы',publish_sermons:'Публиковать проповеди и новости',view_stats:'Видеть статистику'};
const DENOMS=['Не указывать','Евангельская','Баптистская','Пятидесятническая','Харизматическая','Православная','Католическая','Лютеранская','Адвентистская','Меннонитская','Другая'];
const WD_RU=['Воскресенье','Понедельник','Вторник','Среда','Четверг','Пятница','Суббота'];
const CH_DEMO=[
 {id:-1,demo:true,name:'Церковь «Благодать»',denomination:'Евангельская',langs:['Русский','Немецкий'],about:'Дружная русскоязычная община в центре Киля. Рады каждому!',addr:'Центр, Киль',lat:54.3223,lng:10.1355,verified:true,schedule:[{d:0,t:'10:00',n:'Воскресное служение'},{d:3,t:'19:00',n:'Молитвенное собрание'}],contacts:{site:'',phone:''},socials:{instagram:''}},
 {id:-2,demo:true,name:'Община «Новая жизнь»',denomination:'Пятидесятническая',langs:['Русский','Украинский'],about:'Молодёжь, прославление, ячейки по районам.',addr:'Гаарден, Киль',lat:54.3165,lng:10.152,verified:false,schedule:[{d:0,t:'12:00',n:'Богослужение'},{d:5,t:'19:30',n:'Молодёжное'}],contacts:{},socials:{}}];
let chList=store.get('churches2',[]);
async function syncChurches(){if(!sbOn())return;const r=await cloud('churches?select=id,name,logo,cover,about,denomination,langs,addr,lat,lng,schedule,contacts,socials,verified,created_by,catalog_id&order=verified.desc,id.asc&limit=300');if(!r)return;chList=r;store.set('churches2',chList);drawPins();drawFeedIfOpen()}
const allChurches=()=>chList.length||realSess()?chList:CH_DEMO;  // примеры церквей — только в демо-режиме
const chLogo=(c,s=56)=>c.logo?`<img src="${c.logo}" alt="" style="width:${s}px;height:${s}px;border-radius:${s*.3}px;object-fit:cover;flex:none">`:`<span style="width:${s}px;height:${s}px;border-radius:${s*.3}px;flex:none;display:grid;place-items:center;background:linear-gradient(145deg,#c9b6ff,#ffb3c7);font-size:${s*.5}px">⛪</span>`;
const vchk=v=>v?' <span title="Проверено" style="color:#2f80ff">✔︎</span>':'';
function nextService(c){const now=new Date();let best=null;(c.schedule||[]).forEach(s=>{const [h,mi]=(s.t||'10:00').split(':').map(Number);for(let k=0;k<8;k++){const d=new Date(now);d.setDate(now.getDate()+k);if(d.getDay()!==+s.d)continue;d.setHours(h,mi||0,0,0);if(d>now-2*36e5&&(!best||d<best.at)){best={at:d,n:s.n};break}}});return best}
const fmtNext=b=>b?(b.at.toDateString()===new Date().toDateString()?'Сегодня':WD[b.at.getDay()])+', '+hm(b.at)+' · '+b.n:'Расписание не указано';

/* --- церкви на карте --- */
const v2DrawPinsC=drawPins;
drawPins=function(){v2DrawPinsC();if(!L0||filter!=='all'&&filter!=='church')return;allChurches().forEach(c=>{if(c.lat==null)return;if(c.catalog_id&&!c.verified)return;   // пока проверка не пройдена, на карте — метка каталога, без двойных меток
  const html=(typeof churchPinHTML==='function'&&churchPinHTML(c,c.verified?'open':'unknown',{data:`data-chid="${c.id}"`,ver:true,cls:'chpin'}))||`<span class="chpin cpin2 st-${c.verified?'open':'unknown'} ver" title="${esc(c.name)}"><i>${window.icn?icn('church',16):'⛪'}</i></span>`;
  try{MK.push(mkPin([c.lat,c.lng],html,46,()=>openChurch(c.id),c.name))}catch(e){}})};

/* --- «Церкви рядом» на экране «Сейчас» --- */
const v2DrawFeedC=drawFeed;
drawFeed=function(){v2DrawFeedC();const anchor=$('#deck')?$('.ddots'):$('#s-feed h1');if(!anchor)return;const list=allChurches();
  const w=document.createElement('div');w.innerHTML=`<div class="row" style="margin:18px 0 8px"><h2 class="grow" style="margin:0">Церкви рядом</h2>${realSess()?'<button class="lnk" id="chnew">+ Добавить церковь</button>':''}</div>
  <div style="display:flex;gap:12px;overflow-x:auto;padding:4px 2px 10px;scroll-snap-type:x mandatory">${list.map(c=>`<button class="card" data-ch="${c.id}" style="flex:none;width:250px;margin:0;text-align:left;border:0;cursor:pointer;scroll-snap-align:start">
   <div class="row" style="gap:10px">${chLogo(c,48)}<span style="min-width:0"><b style="display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(c.name)}${vchk(c.verified)}</b><span class="small">${esc(c.denomination&&c.denomination!=='Не указывать'?c.denomination:'Церковь')}${c.demo?' · пример':''}</span></span></div>
   <p class="small" style="margin:8px 0 0">🕐 ${esc(fmtNext(nextService(c)))}</p><p class="small" style="margin:2px 0 0">🗣 ${esc((c.langs||[]).join(', ')||'—')}</p></button>`).join('')}</div>`;
  anchor.after(w);w.querySelectorAll('[data-ch]').forEach(b=>b.onclick=()=>openChurch(+b.dataset.ch));if($('#chnew'))$('#chnew').onclick=()=>editChurch(null)};

/* --- страница церкви --- */
async function openChurch(id){const c=allChurches().find(x=>x.id===id);if(!c)return;
  const demo=!!c.demo,me=sessUid();let staff=[],fol=0,iF=false,news=[],profs=new Map();
  if(!demo&&sbOn()){const [st,f,ps]=await Promise.all([cloud('church_staff?select=uid,title,is_admin,perms&church_id=eq.'+id),cloud('church_follows?select=uid&church_id=eq.'+id+'&limit=5000'),cloud('posts?select=*&church_id=eq.'+id+'&order=created_at.desc&limit=10')]);
    staff=st||[];fol=(f||[]).length;iF=(f||[]).some(x=>x.uid===me);news=ps||[];
    if(staff.length){const pr=await cloud('profiles_public?select=uid,name,nick,photo,verified&uid=in.'+inList(staff.map(s=>s.uid)));(pr||[]).forEach(p=>profs.set(p.uid,p))}}
  const isAdm=!demo&&(isCreator()||staff.some(s=>s.uid===me&&(s.is_admin||(s.perms||[]).includes('manage_church'))));
  const evs=meets.filter(m=>m.church_id===id&&stOf(m)!=='past');const nx=nextService(c);
  const route=c.lat!=null?`${c.lat},${c.lng}`:'';   // маршрут — на нашей карте (data-rtgo), без Google Карт
  sheet(`<div style="margin:-6px -6px 0;height:150px;border-radius:24px;overflow:hidden;background:${c.cover?`url(${c.cover}) center/cover`:'linear-gradient(135deg,#ffb88c,#ff6f9a 55%,#9a6bff)'}"></div>
  <div class="row" style="margin-top:-34px;padding:0 6px;align-items:flex-end">${chLogo(c,76)}<span class="grow"></span>${c.demo?'<span class="tag">Пример</span>':''}</div>
  <h2 style="margin:10px 0 2px">${esc(c.name)}${vchk(c.verified)}</h2>
  <p class="small" style="margin:0">${[c.denomination&&c.denomination!=='Не указывать'?c.denomination:'',(c.langs||[]).join(', '),c.addr].filter(Boolean).map(esc).join(' · ')}</p>
  <div class="row" style="margin:14px 0;text-align:center"><div class="grow"><b>${demo?'—':fol}</b><br><span class="small">подписчиков</span></div><div class="grow"><b>${demo?'—':staff.length}</b><br><span class="small">служителей</span></div><div class="grow"><b>${evs.length}</b><br><span class="small">мероприятий</span></div></div>
  <div class="row"><button class="btn grow ${iF?'soft':''}" id="chfol">${iF?'Вы подписаны ✓':'Подписаться'}</button><button class="btn soft grow" id="chmsg">Связаться</button></div>
  ${route?`<button class="btn soft full" type="button" style="margin-top:10px" data-rtgo="${route}" data-rtt="${esc(c.name)}">🧭 Показать маршрут на карте</button><div class="trip-links"><a class="lnk small" target="_blank" rel="noopener" href="https://www.google.com/maps/search/?api=1&query=${route}">Открыть в Google Картах</a></div>`:''}
  ${isAdm?'<div class="row" style="margin-top:10px;flex-wrap:wrap;gap:8px"><button class="btn soft grow" id="chedit">✏️ Изменить страницу</button><button class="btn soft grow" id="chstaff">👥 Служители</button></div>':''}
  ${c.about?`<div class="card" style="margin-top:14px"><p style="margin:0;white-space:pre-line">${esc(c.about)}</p></div>`:''}
  <h3 style="margin:16px 0 6px">Расписание служений</h3>${(c.schedule||[]).length?(c.schedule||[]).map(s=>`<div class="card row" style="margin:6px 0"><b class="grow">${esc(s.n||'Служение')}</b><span class="small">${WD_RU[+s.d]||''}, ${esc(s.t||'')}</span></div>`).join(''):'<p class="small">Не указано</p>'}
  ${nx?`<p class="small">Ближайшее: <b>${esc(fmtNext(nx))}</b></p>`:''}
  <h3 style="margin:16px 0 6px">Наши служители</h3>${staff.length?staff.map(s=>{const p=profs.get(s.uid)||{};return `<button class="card row" data-u="${s.uid}" style="width:100%;border:0;text-align:left;cursor:pointer;margin:6px 0">${avaHtml(p,40)}<span class="grow"><b>${esc(p.name||'—')}</b>${vmark(p)}${p.nick?` <span class="nick">@${esc(p.nick)}</span>`:''}<br><span class="small" data-stt="${s.uid}" data-rl="${esc(s.title)}">${esc(ROLE_RU[s.title]||s.title)} (роль в церкви)${s.is_admin?' · управляет страницей':''}</span></span></button>`}).join(''):`<p class="small">${demo?'В примере служители не показаны':'Пока не добавлены'}</p>`}
  ${evs.length?`<h3 style="margin:16px 0 6px">Предстоящие мероприятия</h3>${evs.map(m=>`<button class="card row" data-mm="${m.id}" style="width:100%;border:0;text-align:left;cursor:pointer;margin:6px 0"><span class="grow"><b>${esc(m.t)}</b><br><span class="small">${esc(timeOf(m))}</span></span>›</button>`).join('')}`:''}
  ${news.length?`<h3 style="margin:16px 0 6px">Новости и публикации</h3>${news.map(x=>postCard(x,{name:c.name},false)).join('')}`:''}
  ${(c.contacts&&(c.contacts.phone||c.contacts.email||c.contacts.site))||(c.socials&&Object.values(c.socials).some(Boolean))?`<h3 style="margin:16px 0 6px">Контакты</h3><div class="card">${[['📞',c.contacts?.phone,'tel:'+(c.contacts?.phone||'')],['✉️',c.contacts?.email,'mailto:'+(c.contacts?.email||'')],['🌐',c.contacts?.site,c.contacts?.site],['📷',c.socials?.instagram,'https://instagram.com/'+String(c.socials?.instagram||'').replace(/^@/,'')],['✈️',c.socials?.telegram,'https://t.me/'+String(c.socials?.telegram||'').replace(/^@/,'')],['▶️',c.socials?.youtube,c.socials?.youtube]].filter(x=>x[1]).map(([i,t,h])=>`<a href="${esc(/^(https?:|tel:|mailto:)/.test(h)?h:'https://'+h)}" target="_blank" rel="noopener" style="display:block;padding:6px 0;color:inherit">${i} ${esc(t)}</a>`).join('')}</div>`:''}`);
  const sh=$('#sheet');sh.querySelectorAll('[data-u]').forEach(b=>b.onclick=()=>openUser(b.dataset.u));sh.querySelectorAll('[data-mm]').forEach(b=>b.onclick=()=>openMeet(+b.dataset.mm));bindPosts(sh);
  $('#chfol').onclick=async()=>{if(demo)return toast('Это пример церкви');if(isGuest()||!realSess())return needAcc('Подписываться на церкви');$('#chfol').disabled=true;
    const r=iF?await cloud('church_follows?church_id=eq.'+id+'&uid=eq.'+me,{method:'DELETE'}):await cloud('church_follows',{method:'POST',body:{church_id:id}});if(r)toast(iF?'Вы отписались':'Подписка оформлена ✓ Новости церкви будут во «Входящих»');openChurch(id)};
  $('#chmsg').onclick=async()=>{if(demo)return toast('Это пример церкви');if(!realSess())return needAcc('Писать церкви');const a=staff.find(s=>s.is_admin&&s.uid!==me)||staff.find(s=>s.uid!==me);if(!a)return toast('У церкви пока нет представителей для связи');
    const r=await cloud('rpc/start_dm',{method:'POST',body:{other:a.uid}});if(r==null)return toast('Не получилось открыть чат');closeSheet();await syncChats();openChat(CHAT+(+r))};
  if($('#chedit'))$('#chedit').onclick=()=>editChurch(c);if($('#chstaff'))$('#chstaff').onclick=()=>manageStaff(c,staff,profs)}
window.openChurch=openChurch;

/* --- сжатие картинки в dataURL --- */
function pickImage(maxW,maxH,cb){const i=document.createElement('input');i.type='file';i.accept='image/*';i.onchange=()=>{const f=i.files[0];if(!f)return;const img=new Image();img.onload=()=>{const k=Math.min(1,maxW/img.width,maxH/img.height),c=document.createElement('canvas');c.width=Math.round(img.width*k);c.height=Math.round(img.height*k);c.getContext('2d').drawImage(img,0,0,c.width,c.height);cb(c.toDataURL('image/jpeg',.72));URL.revokeObjectURL(img.src)};img.src=URL.createObjectURL(f)};i.click()}

/* --- создать / изменить страницу церкви --- */
function editChurch(c){if(!realSess())return needAcc('Создавать страницу церкви');if(!c){window.__catId=null;window.__catPick=null}const e=c||{name:'',langs:['Русский'],schedule:[{d:0,t:'10:00',n:'Воскресное служение'}],contacts:{},socials:{},denomination:'Не указывать'};let logo=e.logo||null,cover=e.cover||null;
  const row=(s,i)=>`<div class="row" data-sr="${i}" style="gap:6px;margin:6px 0"><select class="sd" style="flex:1.2">${WD_RU.map((w,k)=>`<option value="${k}" ${+s.d===k?'selected':''}>${w}</option>`).join('')}</select><input class="st" type="time" value="${esc(s.t||'10:00')}" style="flex:.9"><input class="sn" value="${esc(s.n||'')}" placeholder="Название" style="flex:1.6"><button class="lnk sx" aria-label="Убрать">✕</button></div>`;
  sheet(`<h2 style="margin-top:0">${c?'Страница церкви':'Новая церковь'}</h2>
   <div class="row" style="gap:10px"><button class="btn soft grow" id="flogo">${logo?'✓ Логотип':'Логотип'}</button><button class="btn soft grow" id="fcover">${cover?'✓ Обложка':'Обложка'}</button></div>
   <label for="cn">Название</label><input id="cn" maxlength="100" value="${esc(e.name)}" placeholder="Например, Церковь «Благодать»">
   <label for="cd">Конфессия</label><select id="cd">${DENOMS.map(d=>`<option ${d===e.denomination?'selected':''}>${d}</option>`).join('')}</select>
   <label for="cl">Языки богослужений (через запятую)</label><input id="cl" value="${esc((e.langs||[]).join(', '))}">
   <label for="ca">Адрес</label><input id="ca" value="${esc(e.addr||'')}" placeholder="Улица, дом, город"><p class="small" style="margin:4px 0 0">Адрес церкви виден всем — это публичное место.</p>
   <label for="cab">Описание общины</label><textarea id="cab" rows="3" maxlength="3000">${esc(e.about||'')}</textarea>
   <label>Расписание служений</label><div id="srows">${(e.schedule||[]).map(row).join('')}</div><button class="lnk" id="sadd">+ Добавить служение</button>
   <label for="cph">Телефон</label><input id="cph" value="${esc(e.contacts?.phone||'')}"><label for="cem">E-mail</label><input id="cem" value="${esc(e.contacts?.email||'')}"><label for="cws">Сайт</label><input id="cws" value="${esc(e.contacts?.site||'')}">
   <label for="cig">Instagram</label><input id="cig" value="${esc(e.socials?.instagram||'')}" placeholder="@church"><label for="ctg">Telegram</label><input id="ctg" value="${esc(e.socials?.telegram||'')}"><label for="cyt">YouTube</label><input id="cyt" value="${esc(e.socials?.youtube||'')}">
   <p class="small" id="cerr" style="color:#d33;min-height:18px"></p>
   <p class="small">Новая страница получает статус «Не подтверждена». Галочку ✔︎ ставит администрация после проверки заявки.</p>
   <button class="btn full" id="csave">${c?'Сохранить':'Создать страницу'}</button>${c?'<button class="lnk" id="cdel" style="display:block;margin:12px auto 0;color:#e0334f">Удалить страницу</button>':''}`);
  const sr=$('#srows');sr.onclick=ev=>{const x=ev.target.closest('.sx');if(x)x.closest('[data-sr]').remove()};$('#sadd').onclick=()=>sr.insertAdjacentHTML('beforeend',row({d:0,t:'10:00',n:''},Date.now()));
  $('#flogo').onclick=()=>pickImage(256,256,u=>{logo=u;$('#flogo').textContent='✓ Логотип'});$('#fcover').onclick=()=>pickImage(900,450,u=>{cover=u;$('#fcover').textContent='✓ Обложка'});
  $('#csave').onclick=async()=>{const name=$('#cn').value.trim();if(name.length<2)return $('#cerr').textContent='Напиши название';$('#csave').disabled=true;$('#cerr').textContent='Сохраняю…';
    const addr=$('#ca').value.trim();let lat=e.lat??null,lng=e.lng??null;
    if(addr&&addr!==e.addr){try{const r=await osmFetch('https://nominatim.openstreetmap.org/search?format=jsonv2&limit=1&accept-language=ru&q='+encodeURIComponent(addr));const j=await r.json();if(j[0]){lat=+j[0].lat;lng=+j[0].lon}}catch(_){}}
    if(lat==null){const cc=L0?L0.getCenter():{lat:54.33,lng:10.14};lat=cc.lat;lng=cc.lng}
    const body={name,denomination:$('#cd').value,langs:$('#cl').value.split(',').map(x=>x.trim()).filter(Boolean).slice(0,8),addr:addr||null,lat,lng,about:$('#cab').value.trim()||null,
      schedule:[...sr.querySelectorAll('[data-sr]')].map(r=>({d:+r.querySelector('.sd').value,t:r.querySelector('.st').value,n:r.querySelector('.sn').value.trim()||'Служение'})).slice(0,14),
      contacts:{phone:$('#cph').value.trim(),email:$('#cem').value.trim(),site:$('#cws').value.trim()},socials:{instagram:$('#cig').value.trim(),telegram:$('#ctg').value.trim(),youtube:$('#cyt').value.trim()},logo,cover};
    if(!c&&!body.catalog_id&&window.__catPick!==false){const cand=await cloud('rpc/catalog_near',{method:'POST',body:{plat:lat,plng:lng,radius_km:0.4,denom:null,lim:6}});
      if(cand&&cand.length){$('#csave').disabled=false;$('#cerr').innerHTML='<b style="color:inherit">Эта церковь уже есть в открытом каталоге?</b><br>Выбери её — страница будет связана с ней после проверки полномочий, без дубликата.'+cand.map(x=>`<button class="btn soft full catpick" data-cp="${x.id}" style="margin-top:6px;text-align:left">${esc(x.name)}<span class="small" style="display:block;opacity:.7">${esc([x.street,x.housenumber].filter(Boolean).join(' ')||x.city||'')} · ${Math.round(x.km*1000)} м</span></button>`).join('')+'<button class="lnk" id="catnone" style="display:block;margin-top:8px">Нет, это другая церковь</button>';
        $('#cerr').querySelectorAll('[data-cp]').forEach(b=>b.onclick=()=>{window.__catId=+b.dataset.cp;$('#cerr').textContent='Выбрано из каталога ✓ Нажми «Создать страницу»';});$('#catnone').onclick=()=>{window.__catPick=false;$('#cerr').textContent='Хорошо, создаём новую страницу. Нажми «Создать страницу»'};
        if(!window.__catId)return}}
    if(!c&&window.__catId){body.catalog_id=window.__catId}
    if(!c){const sim=await cloud('rpc/similar_churches',{method:'POST',body:{n:name,la:lat,lo:lng}});if(sim&&sim.length){$('#csave').disabled=false;$('#cerr').innerHTML='Такая церковь уже есть рядом: '+sim.map(x=>`<button class="lnk" data-op="${x.id}">${esc(x.name)}${x.verified?' ✔︎':''}</button>`).join(', ')+'. Попроси её представителя добавить тебя в служители.';$('#cerr').querySelectorAll('[data-op]').forEach(b=>b.onclick=()=>openChurch(+b.dataset.op));return}}
    const r=c?await cloud('churches?id=eq.'+c.id,{method:'PATCH',body}):await cloud('churches',{method:'POST',body});
    if(!r||!r[0]){$('#csave').disabled=false;return $('#cerr').textContent=/churches_catalog_uq/.test(cloud.err||'')?'Эту церковь из каталога уже добавил другой служитель — его заявка на проверке. Попроси администратора церкви добавить тебя в служители':cloud.err&&/церковь|каталог|служител/i.test(cloud.err)?cloud.err:'Не сохранилось. Проверь интернет'}
    const fromCat=!c&&body.catalog_id;window.__catId=null;window.__catPick=null;
    closeSheet();toast(c?'Страница обновлена ✓':'Страница церкви создана ✓ Ты её администратор');await syncChurches();
    if(fromCat){churchApplyForm({id:r[0].id});toast('Подтверди полномочия — после проверки церковь из каталога будет связана с твоей страницей')}else openChurch(r[0].id)};
  if($('#cdel'))$('#cdel').onclick=async()=>{if(!confirm('Удалить страницу церкви? Подписки и служители тоже удалятся.'))return;await cloud('churches?id=eq.'+c.id,{method:'DELETE'});closeSheet();toast('Страница удалена');syncChurches()}}

/* --- служители церкви: добавить, роль, полномочия --- */
function manageStaff(c,staff,profs){
  sheet(`<h2 style="margin-top:0">Служители · ${esc(c.name)}</h2>${staff.map(s=>{const p=profs.get(s.uid)||{};return `<div class="card" style="margin:8px 0"><div class="row"><b class="grow">${esc(p.name||'—')}${p.nick?` <span class="nick">@${esc(p.nick)}</span>`:''}</b>${s.uid!==c.created_by?`<button class="lnk" data-rm="${s.uid}" style="color:#e0334f">Убрать</button>`:''}</div>
    <select data-ti="${s.uid}" style="margin-top:6px">${Object.entries(ROLE_RU).filter(([k])=>k!=='member').map(([k,v])=>`<option value="${k}" ${s.title===k?'selected':''}>${v}</option>`).join('')}</select>
    <div style="margin-top:6px">${Object.entries(PERM_RU).map(([k,v])=>`<label class="small" style="display:flex;gap:8px;align-items:center;margin:4px 0"><input type="checkbox" data-pm="${s.uid}" value="${k}" ${(s.perms||[]).includes(k)?'checked':''}> ${v}</label>`).join('')}</div></div>`}).join('')}
   <h3>Добавить служителя</h3><div class="row"><input id="sadd" placeholder="@ник человека" class="grow"><button class="btn" id="sgo" style="flex:none">Добавить</button></div>
   <p class="small">Название роли (пастор, диакон…) и полномочия в приложении настраиваются отдельно.</p><button class="btn full" id="ssave" style="margin-top:12px">Сохранить</button>`);
  $('#sheet').querySelectorAll('[data-rm]').forEach(b=>b.onclick=async()=>{await cloud('church_staff?church_id=eq.'+c.id+'&uid=eq.'+b.dataset.rm,{method:'DELETE'});toast('Убран');openChurch(c.id)});
  $('#sgo').onclick=async()=>{const n=normNick($('#sadd').value);if(!n)return;const p=await cloud('profiles_public?select=uid,name&nick=eq.'+encodeURIComponent(n));if(!p||!p[0])return toast('Человек с таким ником не найден');
    const r=await cloud('church_staff',{method:'POST',body:{church_id:c.id,uid:p[0].uid,title:'minister',perms:[]}});if(r)toast('Добавлен ✓ Настрой роль и полномочия');openChurch(c.id)};
  $('#ssave').onclick=async()=>{for(const s of staff){const title=$(`[data-ti="${s.uid}"]`)?.value||s.title;const perms=[...document.querySelectorAll(`[data-pm="${s.uid}"]:checked`)].map(x=>x.value);
      await cloud('church_staff?church_id=eq.'+c.id+'&uid=eq.'+s.uid,{method:'PATCH',body:{title,perms}})}toast('Сохранено ✓');openChurch(c.id)}}

/* --- фильтр «Церкви» на карте --- */
Object.assign(window,{drawFeed,drawPins});
setTimeout(syncChurches,1100);setInterval(()=>{if(!document.hidden)syncChurches()},120000);
