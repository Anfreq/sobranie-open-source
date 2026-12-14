/* ==== Точное место для организатора (решение Антона 02.12.2026) ====
   Сервер публикует у закрытых собраний и ячеек только центр квадрата ~500 м; точная точка лежит в закрытых таблицах
   (meet_private, cell_private), которые по правилам RLS читают организатор, лидер и одобренные участники.
   Здесь организатор и лидер видят на карте СВОИ собрания и ячейки в точном подтверждённом месте.
   Остальным пользователям ничего не меняется: чужие точные точки не запрашиваются.
   Работает и без миграций 012/013: если закрытой таблицы ещё нет, запрос просто ничего не возвращает. */
const EXACT={meets:{},cells:{}};
function exactApply(){let n=0;
  meets.forEach(m=>{const e=m.srv&&m.mine&&EXACT.meets[m.sid];if(e&&(m.lat!==e.lat||m.lng!==e.lng)){m.lat=e.lat;m.lng=e.lng;m.exact=true;n++}});
  cells.forEach(c=>{const e=isLeader(c)&&EXACT.cells[c.id];if(e&&(c.lat!==e.lat||c.lng!==e.lng)){c.lat=e.lat;c.lng=e.lng;c.exact=true;n++}});
  if(n){try{drawPins()}catch(e){}}return n}
async function exactLoadMeets(){if(!realSess())return;
  const ids=meets.filter(m=>m.srv&&m.mine&&!isOpenM(m)).map(m=>m.sid).filter(Boolean);if(!ids.length)return;
  const r=await cloud('meet_private?select=meet_id,lat,lng&meet_id=in.'+inList(ids));if(!Array.isArray(r))return;
  r.forEach(x=>{if(x&&x.lat!=null&&x.lng!=null&&isFinite(x.lat)&&isFinite(x.lng))EXACT.meets[x.meet_id]={lat:+x.lat,lng:+x.lng}});exactApply()}
async function exactLoadCells(){if(!realSess())return;const u=me();
  const ids=cells.filter(c=>isLeader(c)&&c.id!=null&&!c.tut).map(c=>c.id);if(!ids.length)return;
  const r=await cloud('cell_private?select=cell_id,lat,lng&cell_id=in.'+inList(ids));if(!Array.isArray(r))return;
  r.forEach(x=>{if(x&&x.lat!=null&&x.lng!=null&&isFinite(x.lat)&&isFinite(x.lng))EXACT.cells[x.cell_id]={lat:+x.lat,lng:+x.lng}});exactApply()}
const vExSyncMeets=syncMeets;syncMeets=async function(){const r=await vExSyncMeets.apply(this,arguments);try{await exactLoadMeets()}catch(e){}return r};
const vExSyncCells=syncCells;syncCells=async function(){const r=await vExSyncCells.apply(this,arguments);try{await exactLoadCells()}catch(e){}return r};
// приметы места закрытого собрания (миграция 013): «Ориентир» и фото — тем, кто видит точный адрес
const vExOpenSrvMeet=openSrvMeet;openSrvMeet=async function(m,keep){const p=vExOpenSrvMeet.apply(this,arguments);
  setTimeout(async()=>{if(!m||!m.srv||window._mid!==m.id||isOpenM(m))return;if(!(m.mine||going[m.id]==='ok'))return;
    const r=await cloud('meet_place_private?select=note,photo&meet_id=eq.'+m.sid);const a=Array.isArray(r)&&r[0];if(!a||window._mid!==m.id)return;
    const sh=$('#sheet');if(!sh)return;
    if(a.note&&!m.pnote&&!$('#mpnote')){const box=$('#maddr')||sh.querySelector('h2');if(box){const q=document.createElement('p');q.id='mpnote';q.className='small';q.style.margin='8px 0 0';q.textContent='🧭 '+a.note;box.after(q)}}
    if(a.photo&&/^(https:|data:image\/)/.test(a.photo)&&!$('#mphoto')){const h=sh.querySelector('h2');if(h){const im=document.createElement('img');im.id='mphoto';im.alt='Фото места';im.src=a.photo;im.style.cssText='width:100%;max-height:200px;object-fit:cover;border-radius:20px;margin:4px 0 10px';h.before(im)}}},350);
  return p};
// правка закрытого собрания: подставить «Ориентир» из закрытой таблицы, чтобы не потерять его при сохранении
const vExEditMeet=editMeet;editMeet=async function(m){const r=await vExEditMeet.apply(this,arguments);
  try{if(m&&m.srv&&m.mine&&!isOpenM(m)&&$('#en')&&!$('#en').value){const p=await cloud('meet_place_private?select=note&meet_id=eq.'+m.sid);if(Array.isArray(p)&&p[0]&&p[0].note&&$('#en')&&!$('#en').value)$('#en').value=p[0].note}}catch(e){}
  return r};
window.__exact={meet:sid=>{const m=meets.find(x=>x.sid===sid);return m?{lat:m.lat,lng:m.lng,exact:!!m.exact}:null},cell:id=>{const c=cells.find(x=>x.id===id);return c?{lat:c.lat,lng:c.lng,exact:!!c.exact}:null},cache:EXACT,
  sync:async()=>{await syncMeets();await syncCells()},open:sid=>openSrvMeet(meets.find(m=>m.sid===sid)),edit:sid=>editMeet(meets.find(m=>m.sid===sid),'one')};   // для тестов
