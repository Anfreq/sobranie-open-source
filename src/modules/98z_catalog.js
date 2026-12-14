/* ==== Каталог существующих церквей (OpenStreetMap, © участники OSM, ODbL) ====
   Только чтение из Supabase: метки грузятся для видимой области карты, при отдалении — группами.
   Статусы считаются только по достоверным часам (opening_hours / service_times). Нет данных — «Расписание неизвестно». */
const DEN_RU={catholic:'Католическая',roman_catholic:'Католическая',old_catholic:'Старокатолическая',evangelical:'Евангелическая',lutheran:'Евангелическо-лютеранская',protestant:'Протестантская',
  reformed:'Реформатская',orthodox:'Православная',russian_orthodox:'Русская православная',greek_orthodox:'Греческая православная',serbian_orthodox:'Сербская православная',romanian_orthodox:'Румынская православная',
  baptist:'Баптистская',pentecostal:'Пятидесятническая',new_apostolic:'Новоапостольская',methodist:'Методистская',adventist:'Адвентистская',seventh_day_adventist:'Адвентистская',mennonite:'Меннонитская',
  free_church:'Свободная церковь',evangelical_free:'Свободная евангелическая',anglican:'Англиканская',apostolic:'Апостольская',jehovahs_witness:'Свидетели Иеговы',mormon:'Мормоны',
  'the_church_of_jesus_christ_of_latter-day_saints':'Мормоны',salvation_army:'Армия спасения',quaker:'Квакеры',coptic_orthodox:'Коптская',armenian_apostolic:'Армянская апостольская',
  syriac_orthodox:'Сирийская православная',nondenominational:'Внеконфессиональная',christian_community:'Христианская община'};
const DEN_GROUPS=[['','Все конфессии'],['catholic,roman_catholic','Католические'],['evangelical,lutheran,protestant,reformed','Евангелические'],['orthodox,russian_orthodox,greek_orthodox,serbian_orthodox,romanian_orthodox','Православные'],
  ['baptist','Баптистские'],['pentecostal','Пятидесятнические'],['new_apostolic','Новоапостольские'],['methodist','Методистские'],['free_church,evangelical_free','Свободные церкви'],['adventist,seventh_day_adventist','Адвентистские'],['mennonite','Меннонитские']];
const denRu=d=>d?(DEN_RU[d]||d.replace(/_/g,' ')):'';

/* ---------- часы и статусы (местное время церкви — Германия) ---------- */
const WDK=['Su','Mo','Tu','We','Th','Fr','Sa'],WDRU={Su:'Вс',Mo:'Пн',Tu:'Вт',We:'Ср',Th:'Чт',Fr:'Пт',Sa:'Сб'};
function berlinNow(d=new Date()){try{const p=Object.fromEntries(new Intl.DateTimeFormat('en-GB',{timeZone:'Europe/Berlin',weekday:'short',hour:'2-digit',minute:'2-digit',hour12:false}).formatToParts(d).map(x=>[x.type,x.value]));
  return{wd:WDK.indexOf(p.weekday.slice(0,2)),min:(+p.hour%24)*60+(+p.minute)}}catch(e){return{wd:d.getDay(),min:d.getHours()*60+d.getMinutes()}}}
// разбор подмножества формата OSM: «Mo-Fr 09:00-18:00; Sa 10:00-12:00; Su off», «24/7», «Su 10:00,18:00». Всё сложнее — null (неизвестно).
function ohParse(s){if(!s)return null;s=String(s).trim();if(s==='24/7')return{all:true,r:[]};if(/\b(PH|SH|Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec|week|sunrise|sunset|easter|dawn|dusk)\b|\[|"/i.test(s))return null;
  const D='(?:Mo|Tu|We|Th|Fr|Sa|Su)',DL=`${D}(?:\\s*-\\s*${D})?(?:\\s*,\\s*${D}(?:\\s*-\\s*${D})?)*`,TM='\\d{1,2}:\\d{2}(?:\\s*-\\s*\\d{1,2}:\\d{2}\\+?)?',TL=`${TM}(?:\\s*,\\s*${TM})*`;
  const RX=new RegExp(`^[\\s;,]*(${DL})?\\s*:?\\s*(${TL}|off|closed)`,'i');const r=[];let rest=s;
  while(rest.replace(/[\s;,]+/g,'')){const m=rest.match(RX);if(!m)return null;rest=rest.slice(m[0].length);
    let days=[0,1,2,3,4,5,6];if(m[1]){days=[];for(const seg of m[1].split(',')){const [a,b]=seg.trim().split(/\s*-\s*/);const i=WDK.indexOf(a),j=b?WDK.indexOf(b):i;if(i<0||j<0)return null;for(let k=i;;k=(k+1)%7){days.push(k);if(k===j)break}}}
    if(/^(off|closed)$/i.test(m[2])){r.push({days,off:true});continue}
    const times=m[2].split(',').map(t=>{const q=t.trim().match(/^(\d{1,2}):(\d{2})(?:\s*-\s*(\d{1,2}):(\d{2}))?/);return{a:+q[1]*60+ +q[2],b:q[3]!=null?+q[3]*60+ +q[4]:null}});
    // несколько правил на одни и те же дни складываются (Su 10:00, Su 18:00)
    const same=r.find(x=>!x.off&&x.days.join()===days.join());if(same)same.times.push(...times);else r.push({days,times})}
  return r.length?{r}:null}
function ohDay(P,wd){if(!P)return null;if(P.all)return[{a:0,b:1440}];let t=null;for(const x of P.r)if(x.days.includes(wd))t=x.off?[]:x.times.slice();return t&&t.sort((p,q)=>p.a-q.a)}
const hhmm=m=>String(Math.floor(m/60)%24).padStart(2,'0')+':'+String(m%60).padStart(2,'0');
// статус: service (идёт служба) → open → soon → closed → unknown
function churchStatus(c,now=berlinNow()){const O=ohParse(c.opening_hours),S=ohParse(c.service_times);
  if(S){const t=ohDay(S,now.wd)||[];for(const x of t){const end=x.b!=null?x.b:x.a+60;if(now.min>=x.a&&now.min<end)return{k:'service',e:'🔵',t:'Идёт богослужение',d:'началось в '+hhmm(x.a)+(x.b!=null?', до '+hhmm(x.b):'')}}}
  if(O){const t=ohDay(O,now.wd);if(t)for(const x of t){if(x.b!=null&&now.min>=x.a&&now.min<x.b)return{k:'open',e:'🟢',t:'Открыто сейчас',d:'до '+hhmm(x.b)}}}
  const soon=[];if(S)for(const x of ohDay(S,now.wd)||[])if(x.a>now.min&&x.a-now.min<=60)soon.push('богослужение в '+hhmm(x.a));
  if(O)for(const x of ohDay(O,now.wd)||[])if(x.a>now.min&&x.a-now.min<=60)soon.push('откроется в '+hhmm(x.a));
  if(soon.length)return{k:'soon',e:'🟡',t:'Скоро',d:soon[0]};
  if(O)return{k:'closed',e:'🔴',t:'Закрыто',d:nextOpen(O,now)};
  const nx=S?ohNextService(S,now):null;return{k:'unknown',e:'⚪',t:'Расписание неизвестно',d:nx?'Ближайшее богослужение: '+nx.txt:'Часы работы не указаны в открытых данных'}}
function nextOpen(O,now){for(let k=0;k<8;k++){const wd=(now.wd+k)%7;for(const x of ohDay(O,wd)||[])if(k>0||x.a>now.min)return'откроется '+(k===0?'сегодня':k===1?'завтра':WDRU[WDK[wd]])+' в '+hhmm(x.a)}return''}
function ohNextService(S,now,skip=0){let n=0;for(let k=0;k<8;k++){const wd=(now.wd+k)%7;for(const x of ohDay(S,wd)||[])if(k>0||x.a>now.min){if(n++<skip)continue;return{k,wd,a:x.a,b:x.b,txt:(k===0?'сегодня':k===1?'завтра':WDRU[WDK[wd]])+' в '+hhmm(x.a)}}}return null}
function serviceToday(c){const S=ohParse(c.service_times);return!!(S&&(ohDay(S,berlinNow().wd)||[]).length)}
window.churchStatus=churchStatus;window.ohParse=ohParse;

/* ---------- слой на карте ---------- */
let CK=[],catT=null,catSeq=0,catCache=new Map();
function mapZoom(){try{if(MAPMODE==='gl'&&MAPGL)return MAPGL.getZoom();if(L0)return L0.getZoom()}catch(e){}return 13}
function mapBox(){try{if(MAPMODE==='gl'&&MAPGL){const b=MAPGL.getBounds();const c=(v,a)=>Math.max(-a,Math.min(a,v));   // на глобусе границы могут выходить за ±180/±90
    return[c(b.getSouth(),85),c(b.getWest(),180),c(b.getNorth(),85),c(b.getEast(),180)]}if(L0){const b=L0.getBounds();return[b.getSouth(),b.getWest(),b.getNorth(),b.getEast()]}}catch(e){}
  const c=mapCenter(),z=mapZoom(),dy=180/Math.pow(2,z)*2.2,dx=dy*1.7;return[c.lat-dy,c.lng-dx,c.lat+dy,c.lng+dx]}
const catOn=()=>sbOn()&&!window.__TUT&&(filter==='all'||filter==='church');
/* Этап 5 (04.12.2026): без лишних запросов и пересоздания меток. Раньше каждый сдвиг карты заново запрашивал каталог
   и пересоздавал все метки церквей (6 запросов на 8 небольших сдвигов). Теперь область грузится с запасом (+50 % с каждой
   стороны) и минуту не запрашивается повторно, пока вид внутри неё; метки обновляются точечно (по id и виду метки). */
let CKM=new Map(),catLast=null;
function catClear(){CK.forEach(m=>{try{m.remove()}catch(e){}});CK=[];CKM=new Map();catLast=null}
async function catLoad(){clearTimeout(catT);catT=setTimeout(catLoadNow,350)}
const catInside=(o,i)=>o&&i[0]>=o[0]&&i[1]>=o[1]&&i[2]<=o[2]&&i[3]<=o[3];
async function catLoadNow(force){if(!catOn()){catClear();return}const [a,b,c,d]=mapBox(),z=mapZoom();
  const tier=z<11?'g'+Math.round(z*2):z>=15?'name':z>=14?'hi':'mid';
  // церкви со своей страницей в «Собрании» рисуются отдельно — если их список изменился, кэш недействителен (иначе двойная метка)
  const ownSig=(typeof allChurches==='function'?allChurches():[]).filter(a=>a.catalog_id&&a.verified&&a.lat!=null).map(a=>a.catalog_id).sort().join(',');
  if(!force&&catLast&&catLast.tier===tier&&catLast.own===ownSig&&!catLast.full&&catInside(catLast.box,[a,b,c,d])&&Date.now()-catLast.at<60000){window.__catSkip=(window.__catSkip||0)+1;return}
  const my=++catSeq,mh=(c-a)*.5,mw=(d-b)*.5,box=[Math.max(-85,a-mh),Math.max(-180,b-mw),Math.min(85,c+mh),Math.min(180,d+mw)];
  if(z<11){const cell=Math.max((c-a)/7,(d-b)/7/1.6);const g=await cloud('rpc/catalog_grid',{method:'POST',body:{lat1:box[0],lng1:box[1],lat2:box[2],lng2:box[3],cell}});if(my!==catSeq||!g)return;catClear();
    g.forEach(x=>{const n=+x.n;const s=n>999?(n/1000).toFixed(1).replace('.',',')+' тыс':n;CK.push(mkPin([x.lat,x.lng],`<span class="ccl${n>99?' big':''}"><b>⛪</b>${s}</span>`,n>99?52:44,()=>flyCine(x.lat,x.lng,Math.min(z+2.5,14)),n+' церквей рядом. Приблизить'))});
    catLast={tier,box,at:Date.now(),full:false,own:ownSig};return}
  const lim=z>=14?600:350;const r=await cloud('rpc/catalog_bbox',{method:'POST',body:{lat1:box[0],lng1:box[1],lat2:box[2],lng2:box[3],lim}});if(my!==catSeq||!r)return;
  if(CK.length&&!CKM.size)catClear();   // были кластеры сетки — убрать
  // без двойных меток: церковь каталога, у которой есть проверенная страница в «Собрании», уже нарисована как церковь приложения
  const own=new Set((typeof allChurches==='function'?allChurches():[]).filter(a=>a.catalog_id&&a.verified&&a.lat!=null).map(a=>+a.catalog_id));
  const next=new Map();
  r.forEach(c=>{catCache.set(c.id,c);if(own.has(+c.id))return;const st=churchStatus(c);
    const html=(typeof churchPinHTML==='function'&&churchPinHTML(c,st.k,{data:`data-cat="${c.id}"`,name:z>=15,ver:!!c.claimed}))||`<span class="cpin2 st-${st.k}${c.claimed?' ver':''}" data-cat="${c.id}" title="${esc(c.name)}"><i>⛪</i>${z>=15?`<em>${esc(c.name.slice(0,22))}</em>`:''}</span>`;
    const old=CKM.get(c.id);if(old&&old.html===html){next.set(c.id,old);CKM.delete(c.id);return}
    next.set(c.id,{html,m:mkPin([c.lat,c.lng],html,34,()=>openCatChurch(c.id),c.name+(st.t?', '+st.t:''))})});
  CKM.forEach(o=>{try{o.m.remove()}catch(e){}});CKM=next;CK=[...next.values()].map(o=>o.m);
  catLast={tier,box,at:Date.now(),full:r.length>=lim,own:ownSig}}
window.catLoad=catLoad;
function catHook(){try{if(MAPMODE==='gl'&&MAPGL){MAPGL.on('moveend',catLoad)}else if(L0){L0.on('moveend',catLoad)}}catch(e){}catLoad()}
setTimeout(catHook,1200);
const v98zDraw=drawPins;drawPins=function(){v98zDraw();catLoad()};window.drawPins=drawPins;
// статусы меняются со временем — обновлять раз в минуту
setInterval(()=>{if(CK.length&&mapZoom()>=11&&!document.hidden)catLoadNow(true)},60000);   // в фоне не опрашиваем

/* ---------- карточка церкви ---------- */
async function openCatChurch(id){const lite=catCache.get(id)||{};
  sheet(`<p class="small">Загружаю…</p>`);const r=await cloud('church_catalog?select=*&id=eq.'+id);const c=(r&&r[0])||lite;if(!c||!c.name)return sheet('<p>Не удалось загрузить данные церкви. Проверь интернет.</p>');
  catCache.set(id,c);const st=churchStatus(c),adr=[[c.street,c.housenumber].filter(Boolean).join(' '),[c.postcode,c.city].filter(Boolean).join(' ')].filter(Boolean).join(', ');
  const S=ohParse(c.service_times),now=berlinNow(),nx=[];if(S){for(let i=0;i<3;i++){const n=ohNextService(S,now,i);if(n)nx.push(n)}}
  const saved=(store.get('calChurches',{})||{})[id];
  sheet(`<div class="cc-head"><div class="cc-ic st-${st.k}">${window.icn?icn('church',24):'⛪'}</div><div class="grow"><h2 style="margin:0">${esc(c.name)}</h2><p class="small" style="margin:2px 0 0">${esc(denRu(c.denomination)||'Конфессия не указана')}${c.claimed_church_id||c.claimed?' · <b style="color:#16a34a">✓ есть страница в «Собрании»</b>':''}</p></div></div>
   <div class="cc-st st-${st.k}"><b><i class="stdot st-${st.k}"></i>${st.t}</b>${st.d?`<span>${esc(st.d)}</span>`:''}</div>
   ${adr?`<p style="margin:10px 0 0">📍 ${esc(adr)}</p>`:''}
   <div id="maddr" style="display:none"></div>
   ${c.service_times?`<div class="card" style="margin-top:10px"><b>Богослужения</b><p class="small" style="margin:4px 0">${esc(c.service_times)}</p>${nx.length?`<p class="small" style="margin:0">Ближайшие: ${nx.map(n=>n.txt).join(' · ')}</p>`:''}</div>`:''}
   ${c.opening_hours?`<div class="card" style="margin-top:8px"><b>Часы открытия здания</b><p class="small" style="margin:4px 0 0">${esc(c.opening_hours)}</p></div>`:''}
   ${!c.service_times&&!c.opening_hours?'<p class="small" style="margin-top:10px">Расписание и часы работы в открытых данных не указаны. Уточняй на сайте или по телефону.</p>':''}
   <div class="row" style="gap:8px;margin-top:10px;flex-wrap:wrap">${c.phone?`<a class="btn soft grow" href="tel:${esc(c.phone.replace(/[^\d+]/g,''))}">📞 Позвонить</a>`:''}${c.website?`<a class="btn soft grow" target="_blank" rel="noopener" href="${esc(/^https?:/.test(c.website)?c.website:'https://'+c.website)}">🌐 Сайт</a>`:''}</div>
   ${nx.length?`<button class="btn soft full" id="ccal" style="margin-top:8px">${saved?'✓ Богослужения в моём календаре — убрать':'📅 Добавить богослужения в мой календарь'}</button>`:''}
   <div id="ccstaff"></div>
   ${c.claimed_church_id||c.claimed?'<button class="btn full" id="cclaim" style="margin-top:8px">Открыть страницу церкви</button>':''}
   <p class="small" style="margin:12px 0 0;opacity:.75">Источник: <a href="${esc(c.source_url||'https://www.openstreetmap.org')}" target="_blank" rel="noopener">${esc(c.source||'OpenStreetMap')}</a> · ${esc(c.license||'© участники OpenStreetMap, ODbL')}${c.updated_at?' · обновлено '+new Date(c.updated_at).toLocaleDateString('ru-RU'):''}. Нашёл ошибку — её можно исправить в OpenStreetMap.</p>`);
  tripPut({lat:c.lat,lng:c.lng,t:c.name,vis:'all',place:'church'},{lat:c.lat,lng:c.lng});
  if($('#ccal'))$('#ccal').onclick=()=>{const m=store.get('calChurches',{})||{};if(m[id])delete m[id];else m[id]={id,name:c.name,service_times:c.service_times,lat:c.lat,lng:c.lng,area:c.city||''};store.set('calChurches',m);toast(m[id]?'Богослужения добавлены в календарь ✓':'Убрано из календаря');openCatChurch(id)};
  if($('#cclaim'))$('#cclaim').onclick=()=>{closeSheet();openChurch(c.claimed_church_id||c.claimed)};
  // служители из официальных источников (имя, должность, служебные контакты) — только с источником и датой проверки
  const stf=await cloud('church_public_contacts?select=name,role,email,phone,source_url,checked_on&catalog_id=eq.'+id+'&order=id');const box=$('#ccstaff');
  if(box&&stf&&stf.length)box.innerHTML=`<div class="card" style="margin-top:10px"><b>Служители</b>${stf.map(p=>`<div class="ccp"><span><b>${esc(p.name)}</b><span class="small"> · ${esc(p.role)}</span></span>${p.email?`<a class="small" href="mailto:${esc(p.email)}">${esc(p.email)}</a>`:''}${p.phone?`<a class="small" href="tel:${esc(p.phone.replace(/[^\d+]/g,''))}">${esc(p.phone)}</a>`:''}</div>`).join('')}
     <p class="small" style="margin:6px 0 0;opacity:.7">Из открытых данных церкви: ${[...new Set(stf.map(p=>p.source_url))].map(u=>`<a href="${esc(u)}" target="_blank" rel="noopener">${esc(u.replace(/^https?:\/\/(www\.)?/,'').split('/')[0])}</a>`).join(', ')} · проверено ${new Date(stf[0].checked_on).toLocaleDateString('ru-RU')}</p></div>`}
window.openCatChurch=openCatChurch;

/* ---------- «Церкви рядом»: радиус, конфессия, открытые, службы сегодня ---------- */
let NF=store.get('nearF',{r:10,den:'',open:false,today:false});
async function openNearChurches(){const p=myPos||homeRef();const R=[5,10,25,50,100,500,1000];
  sheet(`<h2 style="margin-top:0">Церкви рядом</h2><p class="small" style="margin:0 0 8px">${myPos?'От твоего местоположения':'От центра карты — нажми «Где я», чтобы искать от тебя'}</p>
   <div class="nf-row">${R.map(k=>`<button class="chip ${NF.r===k?'on':''}" data-nr="${k}">${k} км</button>`).join('')}</div>
   <select id="nfden" style="margin:8px 0">${DEN_GROUPS.map(([v,t])=>`<option value="${v}" ${NF.den===v?'selected':''}>${t}</option>`).join('')}</select>
   <div class="nf-row"><button class="chip ${NF.open?'on':''}" id="nfopen"><i class="stdot st-open"></i>Открыто сейчас</button><button class="chip ${NF.today?'on':''}" id="nftoday"><i class="stdot st-service"></i>Служба сегодня</button></div>
   <div id="nflist"><p class="small">Ищу…</p></div>`);
  const save=()=>{store.set('nearF',NF);openNearChurches()};
  document.querySelectorAll('[data-nr]').forEach(b=>b.onclick=()=>{NF.r=+b.dataset.nr;save()});$('#nfden').onchange=e=>{NF.den=e.target.value;save()};
  $('#nfopen').onclick=()=>{NF.open=!NF.open;save()};$('#nftoday').onclick=()=>{NF.today=!NF.today;save()};
  const r=await cloud('rpc/catalog_near',{method:'POST',body:{plat:p[0],plng:p[1],radius_km:NF.r,denom:NF.den||null,lim:NF.r>100?300:120}});const box=$('#nflist');if(!box)return;
  if(r==null)return box.innerHTML='<p class="small">Каталог пока недоступен. Проверь интернет.</p>';
  let L=r.map(c=>({...c,st:churchStatus(c)}));if(NF.open)L=L.filter(c=>c.st.k==='open'||c.st.k==='service');if(NF.today)L=L.filter(serviceToday);
  box.innerHTML=L.length?L.map(c=>`<button class="nrow" data-cc="${c.id}"><span class="cc-ic sm st-${c.st.k}">${window.icn?icn('church',18):'⛪'}</span><span class="grow"><b>${esc(c.name)}</b><span class="small"><i class="stdot st-${c.st.k}"></i>${c.st.t} · ${esc(denRu(c.denomination)||'')}${c.city?' · '+esc(c.city):''}</span></span><span class="small nkm">${kmTxt(c.km)}</span></button>`).join('')
    :`<p class="small">${r.length?'Ничего не подходит под фильтры. Часы работы известны не у всех церквей.':'В этом радиусе церквей в каталоге нет — увеличь радиус.'}</p>`;
  box.querySelectorAll('[data-cc]').forEach(b=>b.onclick=()=>{const c=L.find(x=>x.id===+b.dataset.cc);catCache.set(c.id,c);closeSheet();flyCine(c.lat,c.lng,16);setTimeout(()=>openCatChurch(c.id),900)});
  if(L.length)box.insertAdjacentHTML('beforeend','<p class="small" style="opacity:.7;margin-top:10px">Данные: © участники OpenStreetMap (ODbL)</p>')}
window.openNearChurches=openNearChurches;
// кнопка «Церкви рядом» в фильтрах карты
const v98zChips=drawChips;drawChips=function(){v98zChips();const c=$('#chips');if(!c||$('#nearch'))return;c.insertAdjacentHTML('afterbegin','<button class="chip glass" id="nearch">'+(window.icn?icn('church',16,'lead'):'')+'Рядом</button>');$('#nearch').onclick=e=>{e.stopPropagation();openNearChurches()}};
window.drawChips=drawChips;try{drawChips()}catch(e){}

/* ---------- календарь: богослужения выбранных церквей каталога ---------- */
const v98zList=calList;calList=function(){const L=v98zList();if(calF==='inv')return L;const add=[];const now=Date.now();
  Object.values(store.get('calChurches',{})||{}).forEach(c=>{const S=ohParse(c.service_times);if(!S)return;const d0=dayStart(new Date());d0.setDate(d0.getDate()-7);
    for(let i=0;i<63;i++){const d=new Date(d0);d.setDate(d0.getDate()+i);for(const x of ohDay(S,d.getDay())||[]){const s=new Date(d);s.setHours(Math.floor(x.a/60),x.a%60,0,0);
      add.push({id:'k'+c.id+'_'+(+s),catId:c.id,t:c.name,type:'cross',cat:'service',area:c.area||'',lat:c.lat,lng:c.lng,starts:+s,ends:+s+(x.b!=null?(x.b-x.a)*6e4:36e5),church:true,series_id:'church'})}}});
  const F=calF==='past'?add.filter(m=>m.ends<now):add.filter(m=>m.ends>=now-864e5);return L.concat(calF==='mine'?[]:F).sort((a,b)=>a.starts-b.starts)};
const v98zCalEv=calEvent;calEvent=function(id){if(typeof id==='string'&&id[0]==='k'){const m=calList().find(x=>x.id===id);if(m)return openCatChurch(m.catId)}return v98zCalEv(id)};
const v98zDrawCal=drawCal;drawCal=async function(){await v98zDrawCal();const s=$('#s-cal');if(!s)return;s.querySelectorAll('[data-cm]').forEach(b=>{const v=b.dataset.cm;if(/^k\d/.test(v))b.onclick=e=>{e.stopPropagation();calEvent(v)}})};
window.drawCal=drawCal;
