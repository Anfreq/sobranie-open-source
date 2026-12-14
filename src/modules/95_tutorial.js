/* ==== Интерактивное обучение Ихти с учебными примерами ====
   Во время обучения на карте и в разделах появляются УЧЕБНЫЕ собрания, ячейка, церкви, молитвы и пользователь.
   Всё хранится только в памяти телефона и убирается после завершения/пропуска. В Supabase ничего не отправляется. */
const TUT_BASE=9e8, TUT_VER='2026.12.01-tut10';
let TUT=null;
// учебная область — вокруг тебя (или центра карты): метки всех 14 категорий в радиусе ~1 км
let TUT_O=[54.3233,10.1228];
const tO=(dy,dx)=>({lat:+(TUT_O[0]+dy*0.0009).toFixed(6),lng:+(TUT_O[1]+dx*0.0015).toFixed(6)});
const tutMeets=()=>[
 {id:TUT_BASE+1,tut:true,t:'Домашняя ячейка «Свет»',type:'home',cat:'cell',...tO(1.2,-1.6),area:'Учебная область',addr:'Учебный адрес, дом 1',time:'Сейчас · с 19:00',st:'live',lang:'Русский',host:'Андрей (пример)',n:9,place:'home',vis:'approved'},
 {id:TUT_BASE+2,tut:true,t:'Воскресное богослужение',type:'cross',cat:'service',...tO(2.6,1.2),area:'Учебная область',addr:'Учебный адрес, дом 2',time:'Вс, 10:00',st:'soon',lang:'Русский / немецкий',host:'Церковь «Благодать» (пример)',n:64},
 {id:TUT_BASE+3,tut:true,t:'Молитвенная встреча',type:'pray',cat:'prayer',...tO(-0.6,2.4),area:'Учебная область',addr:'Учебный адрес, дом 3',time:'Ср, 19:30',st:'soon',lang:'Русский',host:'Ольга (пример)',n:12},
 {id:TUT_BASE+4,tut:true,t:'Молодёжное прославление',type:'music',cat:'youth',...tO(-2.2,-2.6),area:'Учебная область',addr:'Учебный адрес, дом 4',time:'Пт, 19:30',st:'soon',lang:'Русский',host:'Даниил (пример)',n:18},
 {id:TUT_BASE+5,tut:true,t:'Разбор Евангелия от Иоанна',type:'book',cat:'bible',...tO(-3.2,0.4),area:'Учебная область',addr:'Учебный адрес, дом 5',time:'Вчера, 18:30',st:'past',lang:'Русский',host:'Пётр (пример)',n:7},
 {id:TUT_BASE+6,tut:true,t:'Вечер прославления',type:'music',cat:'worship',...tO(3.6,-0.8),area:'Учебная область',time:'Сб, 18:00',st:'soon',lang:'Русский',host:'Пример',n:30},
 {id:TUT_BASE+7,tut:true,t:'Евангелизация в центре',type:'mic',cat:'evangel',...tO(0.4,4.0),area:'Учебная область',time:'Сб, 12:00',st:'soon',lang:'Русский',host:'Пример',n:8},
 {id:TUT_BASE+8,tut:true,t:'Чай и общение',type:'home',cat:'fellowship',...tO(-1.4,-4.2),area:'Учебная область',time:'Чт, 18:00',st:'soon',lang:'Русский',host:'Пример',n:10},
 {id:TUT_BASE+9,tut:true,t:'Помощь пожилым',type:'cross',cat:'charity',...tO(4.4,2.8),area:'Учебная область',time:'Вт, 15:00',st:'soon',lang:'Русский',host:'Пример',n:5},
 {id:TUT_BASE+10,tut:true,t:'Прогулка у моря',type:'water',cat:'nature',...tO(-4.4,3.2),area:'Учебная область',time:'Вс, 15:00',st:'soon',lang:'Русский',host:'Пример',n:14},
 {id:TUT_BASE+13,tut:true,t:'Христианская конференция',type:'mic',cat:'conference',...tO(5.0,-3.0),area:'Учебная область',time:'Сб, 10:00',st:'soon',lang:'Русский',host:'Пример',n:120},
 {id:TUT_BASE+14,tut:true,t:'Семейный вечер',type:'home',cat:'family',...tO(-5.2,-1.2),area:'Учебная область',time:'Пт, 17:00',st:'soon',lang:'Русский',host:'Пример',n:16},
 {id:TUT_BASE+15,tut:true,t:'Детская воскресная школа',type:'home',cat:'kids',...tO(1.8,-5.0),area:'Учебная область',time:'Вс, 11:00',st:'soon',lang:'Русский',host:'Пример',n:11},
 {id:TUT_BASE+16,tut:true,t:'Встреча мужчин',type:'cross',cat:'other',...tO(-2.8,5.2),area:'Учебная область',time:'Пн, 19:00',st:'soon',lang:'Русский',host:'Пример',n:6}];
const tutPrayers=()=>[
 {id:TUT_BASE+11,tut:true,who:'Марина (пример)',city:'Киль',country:'Германия',t:'Учебный пример: помолитесь за маму, завтра операция.',n:23,me:false,at:Date.now()-2*36e5,sup:[{who:'Ольга',t:'Молюсь за тебя 🙏',at:Date.now()-36e5}]},
 {id:TUT_BASE+12,tut:true,who:'Аноним (пример)',anon:true,city:'Гамбург',country:'Германия',t:'Учебный пример: ищу работу, нужна поддержка.',n:41,me:false,at:Date.now()-20*36e5,sup:[]}];
const TUT_CELL={id:TUT_BASE+21,tut:true,name:'Ячейка «Свет» (учебная)',leader:null,members:8,access:'closed',ckind:'permanent',lang:'Русский',area:'Гаарден',schedule:[{d:3,t:'19:00',n:'Встреча ячейки'}],lat:54.3245,lng:10.1585,about:'Это учебный пример ячейки: так выглядит страница настоящей ячейки.'};
const TUT_CHURCH={id:-(TUT_BASE+31),demo:true,tutc:true,name:'Церковь «Благодать» (учебная)',denomination:'Евангельская',langs:['Русский','Немецкий'],about:'Учебный пример страницы церкви.',addr:'Центр, Киль',lat:54.3233,lng:10.1394,verified:true,schedule:[{d:0,t:'10:00',n:'Богослужение'}]};
const isTut=id=>id>=TUT_BASE&&id<TUT_BASE+1e3;

function tutOn(keep){if(TUT)return;try{const c=myPos||(typeof mapCenter==='function'?(()=>{const m=mapCenter();return[m.lat,m.lng]})():null);if(c&&isFinite(c[0]))TUT_O=[c[0],c[1]]}catch(e){}TUT_CELL.lat=TUT_O[0]+0.0011;TUT_CELL.lng=TUT_O[1]-0.0024;TUT_CHURCH.lat=TUT_O[0]+0.0035;TUT_CHURCH.lng=TUT_O[1]+0.0002;try{TUT={keep:!!keep,meets,prayers:prayers.filter(p=>!p.tut),chats:chats.length}}catch(e){console.log('tutOn err',e);window.__tuterr=String(e);return};
  meets=tutMeets();prayers=[...tutPrayers(),...TUT.prayers];
  if(!chList.some(c=>c.tutc))chList.push(TUT_CHURCH);if(!cells.some(c=>c.tut))cells.push(TUT_CELL);
  document.body.classList.add('tutmode');filter='all';try{drawChips();drawPins()}catch(e){}
  try{if(L0){const b=meets.map(ll).concat([[TUT_CELL.lat,TUT_CELL.lng],[TUT_CHURCH.lat,TUT_CHURCH.lng]]);L0.fitBounds(b,{padding:[80,80]})}}catch(e){}
  if(!$('#tutbadge')){const t=document.createElement('div');t.id='tutbadge';t.textContent='🎓 Учебный режим · примеры не сохраняются';$('#ph').append(t)}}
function tutOff(){if(!TUT)return;const keep=TUT;TUT=null;
  meets=keep.meets;prayers=prayers.filter(p=>!p.tut);
  Object.keys(going).forEach(k=>{if(isTut(+k))delete going[k]});
  chats=chats.filter(c=>!c.tut&&!tutMeets().some(m=>m.t===c.name));
  chList=chList.filter(c=>!c.tutc);cells=cells.filter(c=>!c.tut);
  save();document.body.classList.remove('tutmode');$('#tutbadge')?.remove();closeSheet();
  try{drawChips();drawPins();drawFeedIfOpen()}catch(e){}try{syncMeets()}catch(e){}}
window.tutOn=tutOn;window.tutOff=tutOff;

// пока идёт обучение — не подгружать реальные данные поверх примеров
const v9Sync=syncMeets;syncMeets=async function(){if(TUT)return;return v9Sync.apply(this,arguments)};
const v9Pl=prayerList;prayerList=function(){return TUT?prayers.slice():v9Pl()};
// учебные данные никогда не уходят на сервер
const v9Cloud=cloud;cloud=async function(path,o={}){if(TUT&&o.method&&o.method!=='GET'&&/^(meet_reqs|prayer|chat_|messages|follows|cell_members)/.test(path)&&/\b9000000\d{2}\b/.test(JSON.stringify(o.body||{}))){return []}return v9Cloud(path,o)};

// карточки учебных собраний помечены
const v9OpenMeet=openMeet;openMeet=function(id){if(isTut(id))delete going[id];const r=v9OpenMeet(id);if(isTut(id))tutMeetUI(id);return r};
// учебная карточка: «Я приду» и «Чат группы» работают локально, без сервера и без окна регистрации
function tutMeetUI(id){const sh=$('#sheet');if(!sh)return;if(!sh.querySelector('.tutmark'))sh.insertAdjacentHTML('afterbegin','<div class="tutmark">🎓 Учебный пример — можно нажимать, ничего не сохраняется</div>');
  let g=$('#sheet #go');if(!g){const any=sh.querySelector('#ungo,[id^=ung]');const row=(any&&any.parentElement)||sh.querySelector('.row:last-of-type');if(any)any.remove();if(row){row.insertAdjacentHTML('afterbegin','<button class="btn grow" id="go">Я приду</button>');g=$('#sheet #go')}}
  if(g){g.onclick=e=>{e.stopImmediatePropagation();if(g.dataset.done)return;g.dataset.done='1';g.textContent='Заявка отправлена ✓ (пример)';g.disabled=true;toast('Это пример: ведущий одобрит заявку, и откроется точный адрес')}}
  if(!$('#sheet #tochat')&&g)g.insertAdjacentHTML('afterend','<button class="btn soft grow" id="tochat">Чат группы</button>');
  const c=$('#sheet #tochat');if(c)c.onclick=e=>{e.stopImmediatePropagation();toast('В настоящем собрании здесь откроется чат группы')};
  const sb=$('#sheet #share');if(sb)sb.onclick=e=>{e.stopImmediatePropagation();toast('В настоящем собрании здесь можно отправить ссылку другу')}}
window.openMeet=openMeet;

// ячейки: после загрузки сразу на карту; во время обучения учебная ячейка остаётся
const v9SC=syncCells;syncCells=async function(){await v9SC();if(TUT&&!cells.some(c=>c.tut))cells.push(TUT_CELL);try{drawPins()}catch(e){}};
// учебная ячейка: своя карточка без запросов к серверу
const v9OpenCell=openCell;openCell=async function(id){if(!isTut(id))return v9OpenCell(id);const c=TUT_CELL;
  sheet(`<div class="tutmark">🎓 Учебный пример ячейки</div><div style="margin:4px -6px 0;height:110px;border-radius:24px;background:linear-gradient(135deg,#9ee6c3,#7cc4ff 60%,#b49bff)"></div>
   <h2 style="margin:12px 0 2px">${esc(c.name)}</h2><p class="small" style="margin:0">Постоянная · вступление по заявке · ${esc(c.area)}</p>
   <div class="row" style="margin:12px 0;text-align:center"><div class="grow"><b>${c.members}</b><br><span class="small">участников</span></div><div class="grow"><b>1</b><br><span class="small">встреч впереди</span></div></div>
   <div class="row"><button class="btn grow" id="tcjoin">Подать заявку</button><button class="btn soft grow" id="tcchat">💬 Чат ячейки</button></div>
   <div class="card" style="margin-top:12px"><p style="margin:0">${esc(c.about)}</p></div>
   <h3 style="margin:14px 0 6px">Расписание</h3><div class="card row"><b class="grow">Встреча ячейки</b><span class="small">Ср, 19:00</span></div>
   <p class="small" style="margin-top:12px">Свою ячейку можно создать на экране «Сейчас» → «Ячейки» → «+ Создать».</p>`);
  $('#tcjoin').onclick=()=>{$('#tcjoin').textContent='Заявка отправлена ✓ (пример)';$('#tcjoin').disabled=true;toast('Это пример: лидер одобрит заявку, и откроется чат ячейки')};
  $('#tcchat').onclick=()=>toast('В настоящей ячейке здесь откроется общий чат участников')};
window.openCell=openCell;

// учебный пользователь: подписка на примере
function tutUser(){let fol=false;const draw=()=>sheet(`<div class="tutmark">🎓 Учебный профиль</div><div class="row" style="gap:14px;margin-top:6px"><span class="ava" style="width:64px;height:64px;font-size:26px;display:grid;place-items:center;border-radius:50%;background:linear-gradient(145deg,#ffb15c,#ff5f7e);color:#fff">О</span>
   <div class="grow"><h2 style="margin:0">Ольга (пример)</h2><span class="nick">@olga_primer</span><br><span class="tag">✔︎ Лидер ячейки</span></div></div>
   <div class="row stats" style="margin:14px 0;text-align:center"><div class="grow"><b>${fol?129:128}</b><br><span class="small">подписчиков</span></div><div class="grow"><b>64</b><br><span class="small">подписок</span></div><div class="grow"><b>12</b><br><span class="small">собраний</span></div></div>
   <div class="row"><button class="btn grow ${fol?'soft':''}" id="tufol">${fol?'Отписаться':'Подписаться'}</button><button class="btn soft grow" id="tumsg">Написать</button></div>
   <p class="small" style="margin-top:10px">Найти людей: Профиль → «Найти людей по имени или @нику». Значок ✔︎ — служение подтверждено администрацией.</p>`);
  draw();const bind=()=>{$('#tufol').onclick=()=>{fol=!fol;draw();bind();toast(fol?'Подписка оформлена ✓ (пример)':'Ты отписался (пример)')};$('#tumsg').onclick=()=>toast('В настоящем профиле откроется личный чат')};bind()}
window.tutUser=tutUser;

// метки учебной ячейки и реальных ячеек на карте
const v9DrawPins=drawPins;drawPins=function(){v9DrawPins();if(!L0||!['all','cell'].includes(filter))return;
  cells.forEach(c=>{if(c.lat==null)return;const html=`<div class="cpin${c.tut?' tutcell':''}" title="${esc(c.name)}"><span>🏠</span>${c.tut?'<i>учебная</i>':''}</div>`;try{MK.push(mkPin([c.lat,c.lng],html,46,()=>openCell(c.id)))}catch(e){}});
  if(TUT){document.querySelectorAll('.lpin').forEach(p=>{const s=p.querySelector('.pin');if(s&&isTut(+s.dataset.mid))p.classList.add('tutpin')})}};
window.drawPins=drawPins;

/* сценарий обучения: старый маршрут + новые учебные шаги */
const fix=(id,t)=>{const s=TOUR.find(x=>x.id===id);if(s)s.t=t};
fix('map','Это карта. Сейчас на ней учебные примеры — с ними можно всё попробовать. Настоящие собрания вернутся после обучения.');
fix('soon','Цветная метка со временем — собрание скоро начнётся. Цвет и значок показывают категорию: богослужение, молитва, молодёжь…');
fix('come','Кнопка «Я приду»: ведущий одобрит заявку, и тебе откроется точный адрес. Смотри — нажимаю на примере.');
fix('chips','Фильтры: сегодня, завтра, неделя и 14 категорий — богослужения, ячейки, молитва, молодёжь, Библия…');
fix('add','Плюс — создать своё собрание: место на карте, лимит мест, кто может прийти, и повтор каждую неделю.');
const come=TOUR.find(x=>x.id==='come');if(come)come.act=true;
const at=id=>TOUR.findIndex(x=>x.id===id);
TOUR.splice(at('loc'),0,
 {id:'flt',sel:'#fltb',go:'map',close:true,t:'«Фильтры»: язык, конфессия, расстояние, тип доступа и свободные места. Сбросить — одной кнопкой.'},
 {id:'cellpin',pin:'.tutcell',go:'map',pulse:true,t:'Домик — домашняя ячейка (учебная). Сейчас откроем её.'},
 {id:'cellinfo',open:()=>openCell(TUT_CELL.id),sel:'#sheet #tcjoin',inSheet:true,demo:true,act:true,t:'В ячейку подают заявку — лидер одобрит, и откроется общий чат. Создать свою ячейку может любой верующий.'},
 {id:'chpin',open:()=>{closeSheet();show('map')},sel:'.chpin',go:'map',close:true,t:'Фиолетовая метка ⛪ — церковь. На её странице: расписание, служители, маршрут. Галочка ✔︎ — церковь подтверждена.'},
 {id:'udemo',open:tutUser,sel:'#sheet #tufol',inSheet:true,demo:true,act:true,t:'Это профиль человека. «Подписаться» — и его новости будут приходить тебе. Смотри, подписываюсь на примере.'},
 {id:'ucls',sel:'#map',go:'map',close:true,t:'Ещё больше — в профиле: поиск людей, приватность, подтверждение служения и календарь.'});
TOUR.splice(at('quiz'),0,{id:'cal',sel:'#tocal',go:'feed',t:'«Календарь»: твои собрания по дням, неделям и месяцам, приглашения, история и добавление в календарь телефона.'});
const pc=TOUR.find(x=>x.id==='pcard');if(pc){pc.t='Это учебная молитва. Нажми на неё — можно помолиться и написать слово поддержки. Свою просьбу отправляют кнопкой «Попросить молитву».'}

// движок: шаги с open и act, плавный переход и чистка в конце
const v9Step=tourStep;tourStep=function(){const st=TOUR[tourI];if(st&&st.open&&!st._o){st._o=1;tGen++;tAt=Date.now();const g=tGen;try{st.open()}catch(e){}return setTimeout(()=>{if($('#tour')&&tGen===g)tourStep()},500)}
  v9Step();if(TUT){const b=$('#tbub');if(b&&!b.querySelector('.tutline'))b.insertAdjacentHTML('afterbegin','<span class="tutline">🎓 Учебный режим · примеры не сохраняются</span><br>')}if(st&&st.act&&TOUR[tourI]===st){const my=tourI,g=tGen;setTimeout(()=>{if(tourI!==my||tGen!==g||!$('#tour'))return;const el=document.querySelector(st.sel);if(el&&!el.disabled&&!el.dataset.done&&!/Отмен|Отпис|отправлен|✓|Ты записан|Ждём/i.test(el.textContent))el.click()},1500)}};
const v9Start=startTour;startTour=function(force){TOUR.forEach(s=>delete s._o);tutOn();v9Start(force);if(!$('#tour'))tutOff()};
const v9End=endTour;endTour=function(){v9End();tutOff();store.set('tutVer',TUT_VER)};
try{new MutationObserver(()=>{if(TUT&&!TUT.keep&&!$('#tour'))setTimeout(()=>{if(TUT&&!TUT.keep&&!$('#tour'))tutOff()},400)}).observe($('#ph'),{childList:true})}catch(e){}
$('#help').onclick=()=>{if(window.ixShow&&store.get('ixHidden',false))return ixShow();startTour(true)};
Object.assign(window,{startTour,endTour,tourStep});
// новое в обучении — предложить пройти снова
setTimeout(()=>{if(user&&store.get('tutVer','')!==TUT_VER&&store.get('ixTips',true)&&store.get('tour2_'+pkey(),false)&&!$('#tour')){
  const b=document.createElement('button');b.className='ixnote';b.style.cssText='left:12px;right:12px;bottom:112px';b.textContent='🎓 Обучение обновилось: учебные примеры на карте. Пройти?';$('#ph').append(b);
  b.onclick=()=>{b.remove();startTour(true)};setTimeout(()=>b.remove(),10000)}},6000);
// для автотестов и отладки
[['TOUR',()=>TOUR],['tourI',()=>tourI,v=>{tourI=v}],['prayers',()=>prayers],['chList',()=>chList],['cells',()=>cells],['chats',()=>chats],['going',()=>going],['meets',()=>meets]].forEach(([k,g,s])=>{try{if(!Object.getOwnPropertyDescriptor(window,k))Object.defineProperty(window,k,{get:g,set:s||undefined,configurable:true})}catch(e){}});
try{Object.defineProperty(window,'__TUT',{get:()=>TUT,configurable:true})}catch(e){}
