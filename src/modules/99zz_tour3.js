/* ==== Обучение Ихти v3 + вызов Ихти свайпом от края ====
   Почему новый движок: старый оброс слоями обёрток с собственными таймерами — текст пропадал, подсветка считалась
   один раз во время полёта камеры, а обычный Ихти оставался на экране вторым. Здесь один цикл шагов, одно поколение (gen)
   отменяет всё прошлое, подсветка следит за объектом каждый кадр, на экране один Ихти.
   Голос: записанная мужская озвучка каждого шага (файлы voice/ixti/*.mp3), звук разблокируется в момент нажатия «Начать».
   Нет файла для текущего текста — мужской голос системы; нет и его — без звука (женский голос не используется никогда). */
const T3SIL='data:audio/mpeg;base64,SUQzBAAAAAAAI1RTU0UAAAAPAAADTGF2ZjYwLjE2LjEwMAAAAAAAAAAAAAAA//NwwAAAAAAAAAAAAEluZm8AAAAPAAAACAAAA/oAR0dHR0dHR0dHR0dHYmJiYmJiYmJiYmJifHx8fHx8fHx8fHx8fJaWlpaWlpaWlpaWlrGxsbGxsbGxsbGxsbHLy8vLy8vLy8vLy8vl5eXl5eXl5eXl5eXl////////////////AAAAAExhdmM2MC4zMQAAAAAAAAAAAAAAACQC1AAAAAAAAAP6yysejgAAAAAAAAAAAAAAAAD/80DEAAAAA0gAAAAATEFNRTMuMTAwVVVVVVVVVVVVVUxBTUUzLjEwMFVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVf/zQsRbAAADSAAAAABVVVVVVVVVVVVVVVVVVVVVVVVVVUxBTUUzLjEwMFVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVf/zQMSkAAADSAAAAABVVVVVVVVVVVVVVVVVVVVVVVVVTEFNRTMuMTAwVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV//NCxKMAAANIAAAAAFVVVVVVVVVVVVVVVVVVVVVVVVVVTEFNRTMuMTAwVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV//NAxKQAAANIAAAAAFVVVVVVVVVVVVVVVVVVVVVVVVVMQU1FMy4xMDBVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVX/80LEowAAA0gAAAAAVVVVVVVVVVVVVVVVVVVVVVVVVVVMQU1FMy4xMDBVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVX/80DEpAAAA0gAAAAAVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVf/zQsSjAAADSAAAAABVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVQ==';
const t3hash=s=>{let h=5381;for(const ch of String(s))h=((h<<5)+h+ch.codePointAt(0))>>>0;return h.toString(36)};
const T3V={on:store.get('tourvoice',true)};
const VA=new Audio();VA.preload='auto';VA.setAttribute('playsinline','');VA.setAttribute('webkit-playsinline','');
try{if(navigator.audioSession)navigator.audioSession.type='playback'}catch(e){}
let TS=null;  // состояние обучения
const TB=TUT_BASE;
const onScr=n=>{const s=$('#s-'+n);return!!(s&&s.classList.contains('on'))};
const sheetOn=()=>$('#sheet').classList.contains('on');
const tm=id=>meets.find(m=>m.id===id);
async function ensureMeet(id){if(!(sheetOn()&&window._mid===id&&$('#sheet .tutmark'))){closeSheet();if(!onScr('map'))show('map');openMeet(id);await t3sleep(450)}}
const t3sleep=ms=>new Promise(r=>setTimeout(r,ms));
const toMap=async()=>{if(sheetOn())closeSheet();if(!onScr('map'))show('map');await t3sleep(80)};

const toFeed=async()=>{if(sheetOn())closeSheet();if(!onScr('feed'))show('feed');await t3sleep(250)};
const toProf=async()=>{if(sheetOn())closeSheet();try{pfMenuClose()}catch(e){}if(!onScr('profile'))show('profile');await t3sleep(350)};
// 10 основных шагов. Остальное объясняют короткие подсказки при первом использовании функции (a20_hints.js)
const T3=[
 {id:'hi',center:true,t:'Привет. Я Ихти, твой помощник. За минуту покажу главное в «Собрании». Метки на карте во время обучения — учебные, потом они исчезнут.'},
 {id:'map',sel:'#map',live:true,prep:toMap,cam:'area',t:'Это карта. На ней церкви и собрания рядом с тобой. Зелёная метка — собрание идёт сейчас, синяя — скоро начнётся. Нажми на метку, чтобы открыть подробности.'},
 {id:'search',sel:'.search',prep:toMap,t:'Строка поиска находит собрания по названию, району и категории.'},
 {id:'add',sel:'#add',acc:true,prep:toMap,t:'Плюс — создать своё собрание: домашнюю группу, молитву или разбор Библии.'},
 {id:'addg',sel:'#add',guest:true,prep:toMap,t:'Плюс — создать своё собрание. Это доступно после регистрации.'},
 {id:'feed',sel:'.tab[data-go=feed]',prep:toMap,t:'Вкладка «Сейчас»: церкви и собрания рядом, ячейки, викторины и сообщения от церквей.'},
 {id:'pray',sel:'#padd',acc:true,prep:toFeed,t:'Стена молитв. Попроси молитвы, в том числе анонимно, и молись за других.'},
 {id:'prayg',sel:'#padd',guest:true,prep:toFeed,t:'Стена молитв. Читать и молиться за других можно сразу, а свою просьбу — после регистрации.'},
 {id:'chats',sel:'.tab[data-go=chats]',acc:true,prep:toFeed,t:'Во вкладке «Чаты» — переписка групп собраний и личные сообщения.'},
 {id:'chatsg',sel:'.tab[data-go=chats]',guest:true,prep:toFeed,t:'Во вкладке «Чаты» — переписка групп и личные сообщения. Писать можно после регистрации.'},
 {id:'prof',sel:'#s-profile .pf-head',acc:true,prep:toProf,t:'Это твой профиль. Нажми на фото, чтобы посмотреть или сменить его. Ниже — «Плоды служения»: отметки за участие в жизни приложения. Меню настроек — слева вверху.'},
 {id:'profg',sel:'#pedit',guest:true,prep:toProf,t:'Ты вошёл как гость. Зарегистрируйся — и появится профиль с фото, подписками и «Плодами служения».'},
 {id:'cal',sel:'#pfcal',prep:toProf,t:'Календарь: твои собрания, ячейки и богослужения по дням.'},
 {id:'ixcall',sel:'#ixstrip',prep:async()=>{await toMap();document.body.classList.add('t3-strip')},after:()=>document.body.classList.remove('t3-strip'),t:'Меня можно позвать в любой момент: потяни полоску у правого края экрана к центру. Чтобы спрятать — смахни меня обратно к краю. Готово, удачи!'}];
window.T3=T3;

/* ---------- голос ---------- */
function t3Url(st){const v=(window.IXV||{})[st.id];return v&&v===t3hash(st.t)?'voice/ixti/'+st.id+'.mp3?v='+v:null}
function t3Hush(){try{VA.pause()}catch(e){}try{speechSynthesis.cancel()}catch(e){}}
function t3Speak(st){t3Hush();if(!T3V.on||!st)return;const url=t3Url(st);
  if(url){VA.onerror=()=>t3Sys(st.t);VA.src=url;try{VA.currentTime=0}catch(e){}const p=VA.play();if(p&&p.catch)p.catch(()=>t3Sys(st.t));return}
  t3Sys(st.t)}
function t3Sys(text){let v=null;try{v=(typeof pickMale==='function')?pickMale():null}catch(e){}
  if(!v){const n=$('#t3note');if(n)n.textContent='Мужской голос на этом устройстве не найден — читаю текстом';return}
  try{const u=new SpeechSynthesisUtterance(text);u.voice=v;u.lang=v.lang;u.rate=.95;u.pitch=.95;speechSynthesis.speak(u)}catch(e){}}
// разблокировка звука iPhone/Android: строго внутри нажатия пользователя
function t3Unlock(){try{VA.src=T3SIL;const p=VA.play();if(p&&p.catch)p.catch(()=>{})}catch(e){}try{if(window.speechSynthesis){const u=new SpeechSynthesisUtterance(' ');u.volume=0;speechSynthesis.speak(u)}}catch(e){}TS&&(TS.unlocked=true)}
window.__t3voice=()=>({src:VA.src,paused:VA.paused,on:T3V.on});

/* ---------- оверлей ---------- */
function t3Build(){document.querySelectorAll('#t3').forEach(e=>e.remove());const o=document.createElement('div');o.id='t3';
  o.innerHTML=`<div class="t3-block"></div><div class="t3-block t3-b2"></div><div class="t3-block t3-b3"></div><div class="t3-block t3-b4"></div><div class="t3-hole"></div><div class="t3-hit"></div>
   <div class="t3-bub" role="dialog" aria-live="polite"><div class="t3-top"><span class="t3-mas">${MASCOT}</span><span class="t3-prog"></span>
     <button class="t3-ic" id="t3v" aria-label="Голос">${icn(T3V.on?'sound':'hide',18)}</button><button class="t3-ic" id="t3r" aria-label="Повторить">${icn('play',16)}</button><button class="t3-ic" id="t3x" aria-label="Закрыть">✕</button></div>
     <p class="t3-t"></p><p class="t3-note small" id="t3note"></p>
     <div class="t3-btns"><button class="t3-skip" id="t3s">Пропустить</button><span class="grow"></span><button class="btn soft" id="t3b">Назад</button><button class="btn" id="t3n">Далее</button></div></div>`;
  document.body.append(o);
  $('#t3n').onclick=()=>{if(t3Busy())return;const st=TS&&TS.list[TS.i];if(st&&st.id==='hi'&&!TS.unlocked)t3Unlock();if(st&&st.tap){st.tap();return t3Go(TS.i+1)}if(TS.i>=TS.list.length-1)return t3End(true);t3Go(TS.i+1)};
  $('#t3b').onclick=()=>{if(t3Busy())return;if(TS.i>0)t3Go(TS.i-1)};
  $('#t3s').onclick=()=>t3End(true);$('#t3x').onclick=()=>t3End(true);
  $('#t3r').onclick=()=>{if(!TS.unlocked)t3Unlock();t3Speak(TS.list[TS.i])};
  $('#t3v').onclick=()=>{T3V.on=!T3V.on;store.set('tourvoice',T3V.on);try{voiceOn=T3V.on}catch(e){}$('#t3v').innerHTML=icn(T3V.on?'sound':'hide',18);if(!T3V.on)t3Hush();else{if(!TS.unlocked)t3Unlock();t3Speak(TS.list[TS.i])}};
  o.querySelector('.t3-hit').onclick=()=>{if(t3Busy())return;const st=TS&&TS.list[TS.i];if(!st)return;if(st.tap)st.tap();if(TS.i>=TS.list.length-1)return t3End(true);t3Go(TS.i+1)};
  // подсветка следует за объектом каждый кадр (камера, прокрутка, панели браузера iOS)
  const hole=o.querySelector('.t3-hole'),hit=o.querySelector('.t3-hit'),bub=o.querySelector('.t3-bub'),blk=[...o.querySelectorAll('.t3-block')];let cur=null,paused=false;
  /* Следующий кадр планируется ВСЕГДА, даже если в кадре случилась ошибка: раньше одна ошибка останавливала цикл,
     и подсветка застывала навсегда (CI WebKit 02.12.2026, шаг «профиль»: 11×10 px между прошлой целью и центром). */
  const loop=()=>{if(!TS||!document.getElementById('t3'))return;try{frame()}catch(e){TS.lerr=String(e&&e.message||e).slice(0,120);TS.nerr=(TS.nerr||0)+1}
    if(TS){TS.lf=performance.now();TS.raf=requestAnimationFrame(loop)}};
  const frame=(snap)=>{if(!TS||!document.getElementById('t3'))return;TS.nf=(TS.nf||0)+1;let el=TS.el;let T;
    /* экран перерисовался (профиль догрузил данные) — старый элемент отсоединён; находим его заново,
       иначе подсветка сжималась в точку посреди экрана (CI WebKit 01.12.2026) */
    if((!el||!el.isConnected)&&!TS.busyStep){const st0=TS.list[TS.i];const n=st0&&!st0.center&&!st0.pin&&typeof st0.sel==='string'?[...document.querySelectorAll(st0.sel)].find(e=>e.getBoundingClientRect().width>0):null;if(n){TS.el=el=n}}   // и если элемент появился позже, чем его ждали (медленная отрисовка)
    if(el&&el.isConnected){const r=el.getBoundingClientRect();const pin=TS.pin;const pad=pin?14:8;
      if(pin){const s=Math.max(r.width,r.height)+pad*2;T={x:r.left+r.width/2-s/2,y:r.top+r.height/2-s/2,w:s,h:s,rad:s/2}}
      else T={x:r.left-pad,y:r.top-pad,w:r.width+pad*2,h:r.height+pad*2,rad:Math.min(18,(r.height+pad*2)/2)}}
    else{const W=innerWidth,H=(window.visualViewport?visualViewport.height:innerHeight);T={x:W/2,y:H/2,w:0,h:0,rad:0}}
    /* сглаживание по времени, а не по кадрам: при редких кадрах (WebKit, слабый телефон, экономия энергии) подсветка
       раньше отставала от кнопки на 40–370 px (CI 01.12.2026); теперь догоняет за ~0,3 с при любой частоте кадров */
    const now=performance.now(),dtm=Math.min(250,now-(TS.lt||now)),k=cur&&!snap?1-Math.exp(-dtm/80):1;TS.lt=now;
    /* snap: кадр от таймера-страховки (браузер не рисует кадры). Плавность тогда не видна, а сглаживание оставляло
       подсветку на 4 px позади кнопки, сдвинутой догрузкой профиля (CI WebKit 02.12.2026, шаг «cal») — ставим сразу точно */
    cur=cur&&Math.abs(T.x-cur.x)+Math.abs(T.y-cur.y)+Math.abs(T.w-cur.w)+Math.abs(T.h-cur.h)>1.5?{x:cur.x+(T.x-cur.x)*k,y:cur.y+(T.y-cur.y)*k,w:cur.w+(T.w-cur.w)*k,h:cur.h+(T.h-cur.h)*k,rad:cur.rad+(T.rad-cur.rad)*k}:T;
    hole.style.cssText=`transform:translate(${cur.x}px,${cur.y}px);width:${cur.w}px;height:${cur.h}px;border-radius:${cur.rad}px;opacity:${T.w?1:0}`;
    const st=TS.list[TS.i];
    /* Живой шаг (карта): затемнение не перекрывает подсвеченную область — метки, домики ячеек и сама карта
       получают настоящие касания. Раньше весь экран закрывал один слой .t3-block, и нажатие на метку на iPhone не доходило. */
    const live=!!(st&&st.live&&T.w);
    if(live){const W=innerWidth,H=Math.max(innerHeight,document.documentElement.clientHeight),x0=Math.max(0,T.x),y0=Math.max(0,T.y),x1=Math.min(W,T.x+T.w),y1=Math.min(H,T.y+T.h);
      blk[0].style.cssText=`inset:auto;left:0;top:0;width:${W}px;height:${y0}px`;blk[1].style.cssText=`inset:auto;left:0;top:${y1}px;width:${W}px;height:${Math.max(0,H-y1)}px`;
      blk[2].style.cssText=`inset:auto;left:0;top:${y0}px;width:${x0}px;height:${Math.max(0,y1-y0)}px`;blk[3].style.cssText=`inset:auto;left:${x1}px;top:${y0}px;width:${Math.max(0,W-x1)}px;height:${Math.max(0,y1-y0)}px`}
    else{blk[0].style.cssText='';for(let k=1;k<4;k++)blk[k].style.cssText='display:none'}
    // нажали метку на живом шаге → открылась карточка: обучение отходит в сторону, пока карточку не закроют
    const pz=live&&sheetOn();if(pz!==paused){paused=pz;o.classList.toggle('t3-pause',pz);if(pz)t3Hush()}
    // на остальных шагах нажатие по подсвеченной кнопке = «Далее» (касание не пропадает впустую)
    hit.style.cssText=st&&!live&&!st.center&&T.w?`transform:translate(${T.x}px,${T.y}px);width:${T.w}px;height:${T.h}px;border-radius:${T.rad}px`:'display:none';
        };
  TS.raf=requestAnimationFrame(loop);
  /* Страховка: WebKit (Safari/iPhone) может перестать вызывать requestAnimationFrame, хотя страница работает
     (CI 02.12.2026: «последний кадр 1480 мс назад, ошибок 0» — подсветка застыла на полпути). Если кадров нет
     дольше 150 мс, кадр выполняет таймер. Когда браузер рисует нормально, таймер ничего не делает. */
  const me=TS;clearInterval(me.wd);me.wd=setInterval(()=>{if(TS!==me||!document.getElementById('t3')){clearInterval(me.wd);return}
    if(performance.now()-(me.lf||0)>50){try{frame(true)}catch(e){me.lerr=String(e&&e.message||e).slice(0,120);me.nerr=(me.nerr||0)+1}me.lf=performance.now();me.wdn=(me.wdn||0)+1}},40);
  /* 04.12.2026 (CI WebKit, android-pixel7, шаг «Молитвы»): элемент сдвинулся при прокрутке, а кадра не было 96 мс — подсветка
     отстала на 28 px. Каждое событие прокрутки пересчитывает подсветку синхронно, без ожидания кадра и без порога по времени:
     один кадр на одно событие (проверяется счётчиком кадров TS.nf в тесте stage11). */
  if(!me.onsc){me.onsc=()=>{if(TS!==me||!document.getElementById('t3')){document.removeEventListener('scroll',me.onsc,true);return}
    try{frame(true)}catch(e){}me.lf=performance.now()};document.addEventListener('scroll',me.onsc,{capture:true,passive:true})}}

/* ---------- шаги ---------- */
async function t3Wait(st,g){const t0=Date.now();while(Date.now()-t0<2600){if(!TS||TS.gen!==g)return null;let el=null;
    if(st.pin)el=document.querySelector(`.pin[data-mid="${st.pin}"]`);else if(st.sel)el=[...document.querySelectorAll(st.sel)].find(e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0});
    if(el)return el;await t3sleep(120)}return null}
const t3Off=()=>{const vh=window.visualViewport?visualViewport.height:innerHeight;return innerWidth>vh*1.15?[-Math.round(innerWidth*.22),0]:[0,-Math.round(vh*.08)]};
function t3Cam(st){try{if(st.pin){const m=tm(st.pin);if(m){flyCine(m.lat,m.lng,15.3,t3Off());return 1300}}
  if(st.cam==='area'){flyCine(TUT_O[0],TUT_O[1],14.4,t3Off());return 1300}if(st.cam==='wide'){flyCine(TUT_O[0],TUT_O[1],13.7);return 1100}}catch(e){}return 0}
function t3Route(on){try{if(MAPMODE==='gl'&&MAPGL){if(MAPGL.getLayer&&MAPGL.getLayer('t3route'))MAPGL.removeLayer('t3route');if(MAPGL.getSource&&MAPGL.getSource('t3route'))MAPGL.removeSource('t3route')}if(window._t3line){window._t3line.remove();window._t3line=null}
  if(!on)return;const m=tm(TB+1);if(!m)return;const co=[[TUT_O[1],TUT_O[0]],[TUT_O[1]+0.0006,TUT_O[0]+0.0004],[m.lng-0.0004,m.lat-0.0002],[m.lng,m.lat]];
  if(MAPMODE==='gl'&&MAPGL&&MAPGL.addSource){MAPGL.addSource('t3route',{type:'geojson',data:{type:'Feature',geometry:{type:'LineString',coordinates:co}}});MAPGL.addLayer({id:'t3route',type:'line',source:'t3route',paint:{'line-color':'#2f7bff','line-width':5,'line-dasharray':[1.2,1.2]}})}
  else if(L0&&window.L)window._t3line=L.polyline(co.map(c=>[c[1],c[0]]),{color:'#2f7bff',weight:5,dashArray:'8 8'}).addTo(L0)}catch(e){}}
/* двойное нажатие «Далее» перескакивало через шаг (найдено тестом stage8, 01.12.2026): пока шаг ещё готовится
   или прошло меньше 450 мс с прошлого перехода — повторное нажатие игнорируется */
let t3LastGo=0;
function t3Busy(){const b=document.querySelector('#t3 .t3-bub');return (b&&b.classList.contains('busy'))||Date.now()-t3LastGo<450}
async function t3Go(i){t3LastGo=Date.now();if(TS)TS.busyStep=true;if(!TS)return;const g=++TS.gen;const prev=TS.list[TS.i];if(prev&&prev.after&&TS.i!==i)try{prev.after()}catch(e){}
  TS.i=Math.max(0,Math.min(i,TS.list.length-1));const st=TS.list[TS.i];t3Hush();TS.el=null;TS.pin=!!st.pin;
  const bub=$('#t3 .t3-bub');bub.classList.add('busy');$('#t3note').textContent='';
  $('#t3b').style.visibility=TS.i>0?'visible':'hidden';$('#t3n').textContent=st.id==='hi'?'Начать':TS.i===TS.list.length-1?'Готово':st.tap?'Открыть':'Далее';$('#t3s').style.visibility=TS.i===TS.list.length-1||st.id==='hi'?'hidden':'visible';
  try{if(st.prep)await st.prep()}catch(e){}if(!TS||TS.gen!==g)return;
  const wait=t3Cam(st);if(wait)await t3sleep(wait);if(!TS||TS.gen!==g)return;
  const el=st.center?null:await t3Wait(st,g);if(!TS||TS.gen!==g)return;
  if(el&&!st.pin){const sc=el.closest('.sheet,.screen');if(sc){const vh=()=>window.visualViewport?visualViewport.height:innerHeight;const r=el.getBoundingClientRect();if(r.top<80||r.bottom>vh()-200){el.scrollIntoView({block:'center',behavior:'smooth'});await t3sleep(380);
    /* WebKit (Safari/iPhone) мог не прокрутить «Сейчас» к кнопке молитвы — объект оставался за экраном (найдено в CI 01.12.2026).
       Проверяем и при необходимости прокручиваем ближайший прокручиваемый контейнер напрямую. */
    const r2=el.getBoundingClientRect();if(r2.top<0||r2.bottom>vh()){let p=el.parentElement;while(p&&!(p.scrollHeight>p.clientHeight+4&&/(auto|scroll)/.test(getComputedStyle(p).overflowY)))p=p.parentElement;
      const box=p||document.scrollingElement;const pr=p?p.getBoundingClientRect().top:0;box.scrollTop+=r2.top-pr-Math.max(80,(vh()-r2.height)/2);await t3sleep(60)}}}}
  if(!TS||TS.gen!==g)return;TS.el=el;TS.busyStep=false;t3Route(!!st.route);
  $('#t3 .t3-t').textContent=st.t;
  {const vh=window.visualViewport?visualViewport.height:innerHeight,vw=innerWidth,land=vw>vh*1.15;let side='mid';
   if(el){const r=el.getBoundingClientRect(),h=bub.offsetHeight||180,sw=Math.min(vw*.42,380),fw=Math.min(vw-24,520);
     // кандидаты положения окна; берём то, где окно меньше всего закрывает объект (место выбирается один раз на шаг)
     const C=[['bottom',(vw-fw)/2,vh-h-16,fw],['top',(vw-fw)/2,12,fw]];if(land)C.unshift(['right',vw-12-sw,(vh-h)/2,sw],['left',12,(vh-h)/2,sw]);
     const ov=([,x,y,w])=>Math.max(0,Math.min(x+w,r.right)-Math.max(x,r.left))*Math.max(0,Math.min(y+h,r.bottom)-Math.max(y,r.top));
     const pref=land?((r.left+r.width/2)>vw/2?['left','right']:['right','left']):((r.top+r.height/2)>vh*.5?['top','bottom']:['bottom','top']);
     C.sort((a,b)=>ov(a)-ov(b)||(pref.indexOf(a[0])<0?9:pref.indexOf(a[0]))-(pref.indexOf(b[0])<0?9:pref.indexOf(b[0])));side=C[0][0]}
   bub.classList.toggle('t3-up',side==='top');bub.classList.toggle('t3-mid',side==='mid');bub.classList.toggle('t3-l',side==='left');bub.classList.toggle('t3-r',side==='right')
   // окно всё ещё закрывает объект (маленький экран) — прокручиваем объект в свободную часть
   if(el&&(side==='top'||side==='bottom')){const sc=el.closest('.sheet,.screen');if(sc){const r=el.getBoundingClientRect(),h=bub.offsetHeight||180;let d=0;
     if(side==='bottom'){const lim=vh-h-28;if(r.bottom>lim)d=Math.min(r.bottom-lim,r.top-8)}else{const lim=12+h+16;if(r.top<lim)d=-Math.min(lim-r.top,vh-8-r.bottom)}
     if(Math.abs(d)>2){sc.scrollBy({top:d,behavior:'smooth'});await t3sleep(380)}}}}   // место окна выбирается один раз на шаг — кнопки не «прыгают» под пальцем
  if(!TS||TS.gen!==g)return;
  $('#t3 .t3-prog').textContent=`Шаг ${TS.i+1} из ${TS.list.length}`;$('#t3 .t3-t').textContent=st.t;bub.classList.remove('busy');
  if(st.id==='hi'&&!TS.unlocked)$('#t3note').textContent='Нажми «Начать» — и я буду рассказывать голосом';else t3Speak(st);
  if(st.act)setTimeout(()=>{if(TS&&TS.gen===g)try{st.act(el)}catch(e){}},1500)}
window.__T3=()=>TS&&{nf:TS.nf||0,i:TS.i,id:TS.list[TS.i].id,n:TS.list.length,ids:TS.list.map(s=>s.id),el:!!TS.el,text:$('#t3 .t3-t')&&$('#t3 .t3-t').textContent,busy:$('#t3 .t3-bub').classList.contains('busy'),lf:TS.lf?Math.round(performance.now()-TS.lf):-1,wdn:TS.wdn||0,lerr:TS.lerr||'',nerr:TS.nerr||0};

function t3Start(){t3End(false,true);
  try{document.querySelectorAll('#tour,.tghost,.tripple,.tspark,.tfinger,#ph>.ixnote').forEach(e=>e.remove())}catch(e){}
  try{closeSheet()}catch(e){}if(!onScr('map'))show('map');
  let cam0=null;try{const c=mapCenter();cam0=[c.lat,c.lng,MAPMODE==='gl'&&MAPGL?MAPGL.getZoom():(L0?L0.getZoom():13)]}catch(e){}
  try{tutOn(true)}catch(e){}try{drawPins()}catch(e){}
  const guest=isGuest();TS={i:0,gen:0,cam0,unlocked:false,list:T3.filter(s=>!(s.guest&&!guest)&&!(s.acc&&guest))};
  document.body.classList.add('t3on');t3Build();
  const act=navigator.userActivation?navigator.userActivation.isActive:false;if(act)t3Unlock();
  t3Go(0)}
function t3End(done,silent){if(!TS){document.body.classList.remove('t3on','t3-strip');return}const st=TS.list[TS.i];if(st&&st.after)try{st.after()}catch(e){}
  cancelAnimationFrame(TS.raf);clearInterval(TS.wd);t3Hush();t3Route(false);const cam0=TS.cam0;TS=null;
  document.querySelectorAll('#t3').forEach(e=>e.remove());document.body.classList.remove('t3on','t3-strip');
  try{closeSheet()}catch(e){}try{tutOff()}catch(e){}try{show('map');drawPins()}catch(e){}
  try{if(cam0)flyCine(cam0[0],cam0[1],cam0[2])}catch(e){}
  if(done){store.set('tour2_'+pkey(),true);store.set('tutVer',typeof TUT_VER!=='undefined'?TUT_VER:'');if(!silent)setTimeout(()=>toast('Обучение завершено. Позвать меня — потяни полоску у правого края'),400)}
  try{IXD.reset()}catch(e){}}
// все старые входы в обучение ведут в новый движок
startTour=function(force){if(!user||!$('#login').classList.contains('off'))return;if(!force&&store.get('tour2_'+pkey(),false))return;t3Start()};
tourRestart=function(){t3Start()};endTour=function(){t3End(true)};tourStep=function(){};
Object.assign(window,{startTour,tourRestart,endTour,tourStep,t3Start,t3End});
try{const v=ixMenu;ixMenu=function(){v();const b=$('#ixtour');if(b)b.onclick=()=>{closeSheet();t3Start()}};window.ixMenu=ixMenu}catch(e){}
try{const v=openHelp;openHelp=function(){v();const b=$('#trs');if(b)b.onclick=()=>{closeSheet();t3Start()}};window.openHelp=openHelp}catch(e){}

/* ==== Ихти: вызов свайпом от правого края, полоска у края, перетаскивание, смахивание обратно ==== */
let IXD_t=null;
const IXD=(()=>{const ph=$('#ph');const old=$('#ihelp');const ix=old.cloneNode(true);old.replaceWith(ix);ix.classList.remove('ixdim');ix.style.opacity='';
  const strip=document.createElement('div');strip.id='ixstrip';strip.setAttribute('role','button');strip.setAttribute('aria-label','Позвать Ихти');strip.innerHTML='<i></i>';ph.append(strip);
  let pos=store.get('ixd',{x:null,y:.55}),state='away',idle=null;
  const W=()=>ph.clientWidth,H=()=>ph.clientHeight,lim=y=>Math.min(H()-170,Math.max(96,y));
  const setX=(x,y,anim)=>{ix.style.transition=anim?'transform .55s cubic-bezier(.22,1,.36,1),opacity .3s':'none';ix.style.transform=`translate(${x}px,${y}px)`};
  const homeX=()=>pos.x==null?W()-74:Math.min(W()-62,Math.max(8,pos.x*W()));
  // свободное место по вертикали: полоска и Ихти не должны закрывать кнопки карты, вкладки, поиск и «Стих дня»
  const busy=()=>{const P=ph.getBoundingClientRect();return['#loc','#map3d','#add','#chips','.top','.tabs','#verse','.fab','#sheet.on','.ixnote'].flatMap(q=>[...ph.querySelectorAll(q)]).filter(e=>e.offsetParent!==null&&getComputedStyle(e).visibility!=='hidden'&&e!==ix&&e!==strip).map(e=>{const r=e.getBoundingClientRect();return{l:r.left-P.left-6,t:r.top-P.top-6,r:r.right-P.left+6,b:r.bottom-P.top+6}})};
  const hits=(x,y,w,h,R)=>R.some(r=>x<r.r&&x+w>r.l&&y<r.b&&y+h>r.t);
  function freeY(pref,x,w,h){const R=busy(),a=88,z=H()-h-96;pref=Math.min(z,Math.max(a,pref));if(!hits(x,pref,w,h,R))return pref;
    for(let d=8;d<H();d+=8){for(const y of[pref-d,pref+d])if(y>=a&&y<=z&&!hits(x,y,w,h,R))return y}return pref}
  const sy=()=>freeY(pos.y*H(),homeX(),56,56);
  const stripY=()=>freeY(pos.y*H(),W()-34,30,70);
  function layoutStrip(){strip.style.top=stripY()+'px'}
  function away(anim=true){state='away';setX(W()+12,stripY(),anim);ix.style.opacity='0';ix.style.pointerEvents='none';strip.classList.toggle('off',!!ixHidden);layoutStrip();clearTimeout(idle)}
  function summon(){if(ixHidden){ixHidden=false;store.set('ixHidden',false)}document.querySelectorAll('#ph>.ixnote').forEach(e=>e.remove());state='on';ix.style.pointerEvents='';ix.style.opacity='1';setX(homeX(),sy(),true);strip.classList.add('off');bump()}
  function bump(){clearTimeout(idle);idle=setTimeout(()=>{if(state==='on'&&!$('#sheet').classList.contains('on')&&!document.body.classList.contains('t3on'))away()},25000)}
  // полоска: тянем к центру — Ихти выезжает за пальцем; короткое нажатие — тоже вызывает
  let sd=null;
  strip.addEventListener('pointerdown',e=>{sd={x:e.clientX,y:e.clientY,t:Date.now()};try{strip.setPointerCapture(e.pointerId)}catch(_){}e.preventDefault()});
  strip.addEventListener('pointermove',e=>{if(!sd)return;const dx=Math.max(0,sd.x-e.clientX);ix.style.opacity=String(Math.min(1,dx/60));ix.style.pointerEvents='none';setX(Math.max(homeX(),W()+12-dx*1.2),stripY(),false)});
  const sup=e=>{if(!sd)return;const dx=sd.x-e.clientX,quick=Date.now()-sd.t<300&&Math.abs(dx)<8;sd=null;if(dx>36||quick)summon();else away()};
  strip.addEventListener('pointerup',sup);strip.addEventListener('pointercancel',()=>{sd=null;away()});
  // Ихти: нажатие — меню; перетаскивание — переместить; к правому краю — спрятать
  let d=null,moved=false;
  ix.addEventListener('pointerdown',e=>{if(state!=='on')return;const r=ix.getBoundingClientRect(),p=ph.getBoundingClientRect();d={x:e.clientX,y:e.clientY,ox:r.left-p.left,oy:r.top-p.top,t:Date.now(),lx:e.clientX,lt:Date.now(),vx:0};moved=false;try{ix.setPointerCapture(e.pointerId)}catch(_){}bump()});
  ix.addEventListener('pointermove',e=>{if(!d)return;const dx=e.clientX-d.x,dy=e.clientY-d.y;if(!moved&&Math.hypot(dx,dy)<7)return;moved=true;ix.classList.add('drag');
    const now=Date.now();d.vx=(e.clientX-d.lx)/Math.max(1,now-d.lt);d.lx=e.clientX;d.lt=now;setX(d.ox+dx,d.oy+dy,false)});
  const iup=e=>{if(!d)return;ix.classList.remove('drag');const r=ix.getBoundingClientRect(),p=ph.getBoundingClientRect();const fling=d.vx>.6;d=null;
    if(!moved){openMenu();return}
    if(fling||r.left-p.left+r.width/2>W()-34){pos.y=(r.top-p.top)/H();store.set('ixd',pos);away();return}
    pos={x:(r.left-p.left)/W(),y:(r.top-p.top)/H()};store.set('ixd',pos);setX(homeX(),sy(),true);bump()};
  ix.addEventListener('pointerup',iup);ix.addEventListener('pointercancel',iup);
  ix.addEventListener('click',e=>{e.preventDefault();e.stopImmediatePropagation()},true);
  ix.addEventListener('contextmenu',e=>e.preventDefault());
  function openMenu(){try{ixMenu()}catch(e){}bump()}
  addEventListener('resize',()=>{if(state==='on')setX(homeX(),sy(),false);else away(false)});
  away(false);setTimeout(()=>{if(state==='away')layoutStrip()},1500);
  // при смене экрана (карта/лента/профиль) место может освободиться или заняться
  new MutationObserver(()=>{clearTimeout(IXD_t);IXD_t=setTimeout(()=>{if(state==='away')layoutStrip()},120)}).observe(ph,{attributes:true,subtree:true,attributeFilter:['class']});
  return{summon,away,reset:()=>{away(false)},get state(){return state},el:ix,strip}})();
window.IXD=IXD;
// старые функции показа/скрытия ведут в новую систему
ixShow=function(){ixHidden=false;store.set('ixHidden',false);IXD.summon()};ixHide=function(){ixHidden=true;store.set('ixHidden',true);try{closeSheet()}catch(e){}IXD.away();toast('Ихти спрятан. Вернуть — Профиль → «Помощник Ихти»')};
ixPlaceAway=function(away){away?IXD.away():IXD.summon()};window.ixPlace=()=>{};
Object.assign(window,{ixShow,ixHide,ixPlaceAway});
/* живой шаг карты: касания доходят только до самой карты (метки, домики ячеек, жесты карты) и открытой карточки;
   вкладки, поиск и кнопки поверх карты в этот момент не уводят из обучения */
document.addEventListener('click',e=>{try{if(!TS||!document.getElementById('t3'))return;const st=TS.list[TS.i];if(!st||!st.live)return;
  const t=e.target;if(!t.closest||t.closest('#t3')||t.closest('#sheet')||t.closest('#map .maplibregl-canvas-container,#map .maplibregl-marker,#map .lpin,#map .pin,#map .leaflet-marker-icon,#map .leaflet-pane'))return;
  e.preventDefault();e.stopImmediatePropagation()}catch(err){}},true);
