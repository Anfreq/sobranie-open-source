/* ==== Карта: поиск адреса рядом с тобой, проверка «слишком далеко», фильтры, полёт к тебе, расстояние и маршрут ==== */
const hav=(a,b)=>{const R=6371,r=x=>x*Math.PI/180,dl=r(b[0]-a[0]),dn=r(b[1]-a[1]);const h=Math.sin(dl/2)**2+Math.cos(r(a[0]))*Math.cos(r(b[0]))*Math.sin(dn/2)**2;return 2*R*Math.asin(Math.sqrt(h))};
const homeRef=()=>{if(myPos)return myPos;const c=mapCenter();return[c.lat,c.lng]};
const kmTxt=k=>k<1?Math.round(k*1000/10)*10+' м':(k<10?k.toFixed(1).replace('.',','):Math.round(k))+' км';
const minTxt=m=>m<60?Math.max(1,Math.round(m))+' мин':Math.floor(m/60)+' ч '+(Math.round(m%60)?Math.round(m%60)+' мин':'');
window.hav=hav;

// 1) поиск адреса: сначала в радиусе ~100 км от тебя (или от карты), потом везде — и переспросить, если найдено далеко
const v98Geo=geocode;geocode=async function(q){const c=homeRef();
  try{const u=`https://nominatim.openstreetmap.org/search?format=jsonv2&limit=1&addressdetails=1&accept-language=ru&bounded=1&viewbox=${c[1]-1.4},${c[0]+.9},${c[1]+1.4},${c[0]-.9}&q=`+encodeURIComponent(q);
    const j=await(await osmFetch(u)).json();if(j&&j[0]){const a=j[0].address||{};return{lat:+j[0].lat,lng:+j[0].lon,area:a.suburb||a.city_district||a.neighbourhood||a.quarter||a.town||a.city||a.village||''}}}catch(e){}
  const g=await v98Geo(q);if(g&&g.lat!=null){const d=hav(c,[g.lat,g.lng]);if(d>150&&!confirm(`Адрес «${q}» найден далеко от тебя — примерно в ${Math.round(d)} км${g.area?' ('+g.area+')':''}. Использовать его?\n\nЕсли нет — уточни город в адресе или отметь точку на карте.`))return null}
  return g};
window.geocode=geocode;
// выбранная на карте точка тоже проверяется
const v98Pick=pickPlace;pickPlace=function(init,done,options){v98Pick(init,v=>{if(v&&v.lat!=null&&myPos){const d=hav(myPos,[v.lat,v.lng]);if(d>150&&!confirm(`Точка примерно в ${Math.round(d)} км от тебя. Всё верно?`))return done(null)}done(v)},options)};
window.pickPlace=pickPlace;

// 2) фильтр: если в выбранной категории ничего не видно на экране — плавно показать ближайшие
function inView(lat,lng){try{if(MAPMODE==='gl'&&MAPGL)return MAPGL.getBounds().contains([lng,lat]);if(L0)return L0.getBounds().contains([lat,lng])}catch(e){}return true}
function filtItems(f){const out=[];meets.forEach(m=>{const c=m.cat||TYPE2CAT[m.type];if(f==='live'?m.st==='live':c===f){const p=ll(m);out.push({p,t:m.t})}});
  if(f==='cell')(cells||[]).forEach(c=>{if(c.lat!=null)out.push({p:[c.lat,c.lng],t:c.name})});return out}
let v98LastF=filter;
const v98Draw=drawPins;drawPins=function(){v98Draw();const f=filter;if(f===v98LastF||window.__TUT)return void(v98LastF=f);v98LastF=f;
  if(f==='all'||f==='church'||(typeof TIME_CH!=='undefined'&&TIME_CH.includes(f)))return;const L=filtItems(f);if(!L.length)return toast('В этой категории пока ничего нет');
  if(L.some(x=>inView(x.p[0],x.p[1])))return;const ref=homeRef();L.sort((a,b)=>hav(ref,a.p)-hav(ref,b.p));const n=L[0];
  flyCine(n.p[0],n.p[1],13);toast(`Ближайшее: «${n.t}» — ${kmTxt(hav(ref,n.p))} от тебя`)};
window.drawPins=drawPins;

// 3) кинематографичный полёт к тебе: отдаление → разворот → мягкое приближение с наклоном
function flyCine(lat,lng,z=15.5,off){try{if(MAPMODE==='gl'&&MAPGL){const far=hav([MAPGL.getCenter().lat,MAPGL.getCenter().lng],[lat,lng])>3;
    MAPGL.flyTo({center:[lng,lat],zoom:z,...(off?{offset:off}:{}),pitch:window.MAP3D===false?0:(MAPGL.getPitch()>5?55:0),bearing:MAPGL.getPitch()>5?-18:0,duration:far?3200:2000,curve:1.7,speed:.9,essential:true,easing:t=>t<.5?4*t*t*t:1-Math.pow(-2*t+2,3)/2})}
  else if(L0)L0.flyTo([lat,lng],Math.round(z),{duration:2.2,easeLinearity:.15})}catch(e){mapGo(lat,lng,z)}}
window.flyCine=flyCine;
const meDot='<div class="me-wrap"><i class="me-ring"></i><i class="me-ring r2"></i><div class="me-dot"></div></div>';
function showMe(p){try{if(meMark)meMark.remove();meMark=mkPin(p,meDot,22)}catch(e){}}
window.showMe=showMe;
$('#loc').onclick=async()=>{const b=$('#loc');b.classList.add('busy');const p=await locateMe();b.classList.remove('busy');if(!p)return;showMe(p);flyCine(p[0],p[1],15.5);toast('Ты на карте. Собрания отсортированы по расстоянию')};
if(myPos)setTimeout(()=>{try{showMe(myPos)}catch(e){}},1500);

// 4) карточка собрания: расстояние, время в пути и кнопка «Маршрут» — линия строится на нашей карте (OSRM), без перехода в другие приложения
/* «Открыть в Google Картах» — только отдельная необязательная ссылка; основной маршрут — на нашей карте (ТЗ 03.12.2026) */
const gmapLink=(P,inline)=>`${inline?'':'<div class="trip-links">'}<a class="lnk small" id="gmaps" target="_blank" rel="noopener" href="https://www.google.com/maps/search/?api=1&query=${(+P[0]).toFixed(5)},${(+P[1]).toFixed(5)}">Открыть в Google Картах</a>${inline?'':'</div>'}
   <p class="small trip-note">Время примерное. Для маршрута твоя геопозиция (округлённо) отправляется в бесплатный сервис OSRM (FOSSGIS) и не сохраняется в «Собрании».</p>`;
function tripHTML(m,exact){const FROM=myPos||(typeof TUT!=='undefined'&&TUT&&m.tut?TUT_O:null);   // в обучении — от центра учебной области
const P=exact&&exact.lat!=null?[exact.lat,exact.lng]:ll(m);const hidden=!exact&&!!m.vis&&!(window.isOpenM?isOpenM(m):m.vis==='all');
  if(!FROM)return `<div class="trip bare" id="trip"><button class="btn soft full" type="button" data-rtgo="${P[0]},${P[1]}" data-rtt="${esc(m.t||m.name||'')}">🧭 Показать маршрут на карте</button>
   <div class="trip-links"><button class="lnk small" id="tripme" type="button">Узнать расстояние</button>${gmapLink(P,true)}</div></div>`;
  const k=hav(FROM,P)*1.25,w=k/4.8*60,c=k/28*60+3;
  return `<div class="trip" id="trip"><div class="tripk"><b>${kmTxt(k)}</b><span>${window.icn?icn('walk',16,'lead'):''}≈ ${minTxt(w)}</span><span>${window.icn?icn('car',16,'lead'):''}≈ ${minTxt(c)}</span></div>
   ${k>300?`<p class="small" style="margin:4px 0 6px;color:#c2410c">Метка очень далеко от тебя (${Math.round(k/1.25)} км)${m.mine?'. Если это ошибка — нажми «Изменить» и выбери место заново на карте.':'.'}</p>`:''}
   ${hidden?'<p class="small" style="margin:4px 0 6px">Маршрут до района. Точный адрес откроется после одобрения заявки.</p>':''}
   <button class="btn soft full" type="button" data-rtgo="${P[0]},${P[1]}" data-rtt="${esc(m.t||m.name||'')}">🧭 Показать маршрут на карте</button>
   ${gmapLink(P)}</div>`}
function tripPut(m,exact){const sh=$('#sheet');if(!sh||!sh.classList.contains('on'))return;const old=$('#trip');const h=tripHTML(m,exact);
  if(old)old.outerHTML=h;else{const a=$('#maddr')||sh.querySelector('.row');if(a)a.insertAdjacentHTML(a.id==='maddr'?'afterend':'beforebegin',h);else return}
  const b=$('#tripme');if(b)b.onclick=async()=>{const p=await locateMe(b);if(p){showMe(p);tripPut(m,exact)}}}
window.tripUpd=(m,a)=>{if(a&&a.lat!=null)tripPut(m,a)};
const v98Open=openMeet;openMeet=function(id){const r=v98Open.apply(this,arguments);const go=()=>{const m=meets.find(x=>x.id===id)||(typeof calList==='function'?calList().find(x=>x.id===id):null);if(m&&(m.lat!=null||m.x!=null)&&!$('#trip'))tripPut(m,null)};
  setTimeout(go,60);setTimeout(go,700);return r};
window.openMeet=openMeet;

/* ==== Календарь: всегда свежие данные, открывается на сегодня, свои ячейки и регулярные встречи, цветные точки ==== */
let calCells=[];
const v98Load=loadCalExtra;loadCalExtra=async function(){await v98Load();calCells=[];if(!realSess())return;
  try{const mm=await cloud('cell_members?select=cell_id,status&uid=eq.'+me());const ok=new Set((mm||[]).filter(x=>x.status==='ok').map(x=>x.cell_id));
    if(!cells.length)await syncCells();
    /* расписание групп — из карточки (018): список групп расписание не отдаёт */
    const full=await Promise.all((cells||[]).filter(c=>isLeader(c)||ok.has(c.id)).map(async c0=>{const rr=await cloud('rpc/cell_detail',{method:'POST',body:{p_id:c0.id}});return{...c0,...((Array.isArray(rr)&&rr[0])||{})}}));
    full.forEach(c=>{(c.schedule||[]).forEach((s,si)=>{const [h,mi]=String(s.t||'19:00').split(':').map(Number);
      const d0=dayStart(new Date());d0.setDate(d0.getDate()-14);for(let i=0;i<84;i++){const d=new Date(d0);d.setDate(d0.getDate()+i);if(d.getDay()!==+s.d)continue;d.setHours(h||19,mi||0,0,0);
        calCells.push({id:'c'+c.id+'_'+si+'_'+(+d),cell:c.id,t:c.name+(s.n&&s.n!=='Встреча ячейки'?' · '+s.n:''),type:'home',cat:'cell',area:c.area||'',lat:c.lat,lng:c.lng,starts:+d,ends:+d+2*36e5,mine:isLeader(c),going:isLeader(c)?null:'ok',series_id:'cell',isCell:true})}})})}catch(e){}};
const v98List=calList;calList=function(){let L=v98List();let C=calCells.slice();
  if(calF==='church'||calF==='inv')C=[];else if(calF==='past')C=C.filter(m=>m.ends<Date.now());else C=C.filter(m=>m.ends>=Date.now()-864e5);
  return L.concat(C).sort((a,b)=>a.starts-b.starts)};
// открыть ячейку из календаря
const v98CalEv=calEvent;calEvent=function(id){if(typeof id==='string'||isNaN(id)){const m=calCells.find(x=>x.id===id);if(m)return openCell(m.cell);return}return v98CalEv(id)};
if(!store.get('calV',null))calV='month';
const v98Show=show;show=function(n){if(n==='cal'){calD=dayStart(new Date());const s=$('#s-cal');if(s)delete s.dataset.ld}return v98Show(n)};
window.show=show;window.openCal=()=>show('cal');
// после создания/изменения собрания или ячейки календарь обновится при следующем открытии
const v98Draw2=drawCal;drawCal=async function(){await v98Draw2();const s=$('#s-cal');if(!s)return;
  // клик по ячейке-встрече: data-cm у неё строковый
  s.querySelectorAll('[data-cm]').forEach(b=>{const v=b.dataset.cm;if(/^c\d/.test(v)){b.onclick=e=>{e.stopPropagation();calEvent(v)}}});
  s.querySelectorAll('.cgd').forEach(d=>{if(d.querySelector('em'))d.classList.add('has')});
  if(!s.dataset.cdh){s.dataset.cdh=1;s.addEventListener('click',e=>{if(e.target.closest('[data-cd]'))window._calScroll=1},true)}
  const h3=s.querySelector('.calgrid+h3');if(h3){h3.classList.add('calday-h');if(window._calScroll){window._calScroll=0;setTimeout(()=>h3.scrollIntoView({behavior:'smooth',block:'start'}),60)}}
  // недельный вид тоже с цветными точками у дат
  s.querySelectorAll('.calday>span:first-child').forEach(sp=>{const row=sp.parentElement;const ev=row.querySelectorAll('.calrow').length;if(ev&&!sp.querySelector('.cdots')){const i=document.createElement('i');i.className='cdots';for(let k=0;k<Math.min(ev,3);k++)i.appendChild(document.createElement('em'));sp.appendChild(i)}})};
window.drawCal=drawCal;
window.__cal={get D(){return calD},set D(v){calD=v},list:()=>calList(),today:()=>sameDay(calD,new Date()),dayStart:x=>dayStart(x)};
window.__setFilter=f=>{filter=f;drawPins()};
