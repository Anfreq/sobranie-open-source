/* ==== Ихти — интерактивный помощник: меню, спрятать/вернуть, голос, пошаговые подсказки, новинки ==== */
const APPVER='2026.11.28-s5';
const NEWS=[['📅','Календарь собраний','День, неделя, месяц, история и экспорт в календарь телефона'],['🔁','Повторяющиеся собрания','Создай один раз — каждую неделю, по дням недели или по датам'],
 ['⚙','Фильтры карты','Сегодня, завтра, неделя, язык, конфессия, расстояние, свободные места'],['✔︎','Подтверждение служения и церквей','Официальные роли — только после проверки'],
 ['🏠','Домашние ячейки','Создай ячейку, приглашай людей, общий чат'],['👥','Подписчики и приватность','Как в Instagram: поиск людей, закрытый профиль, запросы']];
let ixHidden=store.get('ixHidden',false),ixTips=store.get('ixTips',true);
const IX=$('#ihelp'),PH=$('#ph');
function ixSpeak(t){if(window.ixSay)return window.ixSay(t)}   // единый мужской голос (96_picker_voice); голос по умолчанию не используется никогда

/* спрятать / вернуть с анимацией «уплывает за край» */
function ixPlaceAway(away){const pos=store.get('ihpos',{side:'r',y:.56}),W=PH.clientWidth,H=PH.clientHeight;const y=Math.min(H-180,Math.max(110,pos.y*H));
  IX.style.transition='transform .9s cubic-bezier(.5,0,.3,1),opacity .9s';IX.style.transform=`translate(${away?(pos.side==='l'?-90:W+30):(pos.side==='l'?14:W-68)}px,${y}px) ${away?'rotate('+(pos.side==='l'?'-':'')+'25deg)':''}`;IX.style.opacity=away?'0':'1';
  setTimeout(()=>{IX.style.transition='';IX.style.pointerEvents=away?'none':'';if(!away&&window.ixPlace)ixPlace()},950)}
function ixHide(){ixHidden=true;store.set('ixHidden',true);closeSheet();ixPlaceAway(true);toast('Ихти уплыла 🐟 Вернуть — Профиль → «Помощник Ихти»')}
function ixShow(){ixHidden=false;store.set('ixHidden',false);IX.style.display='';ixPlaceAway(false);setTimeout(()=>toast('Я снова здесь 🐟'),700)}
if(ixHidden){IX.style.opacity='0';IX.style.pointerEvents='none';setTimeout(()=>ixPlaceAway(true),50)}
window.ixShow=ixShow;window.ixHide=ixHide;
const v6Help=$('#help').onclick;$('#help').onclick=()=>{if(ixHidden)return ixShow();v6Help()};

/* долгое нажатие — меню управления */
let lpT=null,lpFired=false;
IX.addEventListener('pointerdown',e=>{lpFired=false;const x=e.clientX,y=e.clientY;clearTimeout(lpT);lpT=setTimeout(()=>{if(IX.classList.contains('drag'))return;lpFired=true;try{navigator.vibrate&&navigator.vibrate(15)}catch(_){}ixMenu()},550);
  const mv=ev=>{if(Math.hypot(ev.clientX-x,ev.clientY-y)>7)clearTimeout(lpT)};IX.addEventListener('pointermove',mv,{once:false});IX.addEventListener('pointerup',()=>{clearTimeout(lpT);IX.removeEventListener('pointermove',mv)},{once:true})});
IX.addEventListener('click',e=>{if(lpFired){e.stopImmediatePropagation();e.preventDefault();lpFired=false}},true);
IX.addEventListener('contextmenu',e=>e.preventDefault());
function ixMenu(){sheet(`<div class="row" style="gap:12px">${MASCOT}<div><h2 style="margin:0">Ихти</h2><p class="small" style="margin:2px 0 0">Управление помощником</p></div></div>
  <button class="hq" id="ixq"><b>💬 Задать вопрос</b></button>
  <button class="hq" id="ixtour"><b>▶ Обучение по приложению</b></button>
  <label class="row card" style="margin:8px 0"><span class="grow">🔊 Голос Ихти</span><input type="checkbox" class="sw" id="ixv" ${voiceOn?'checked':''}></label>
  <label class="row card" style="margin:8px 0"><span class="grow">✨ Подсказки о новых функциях</span><input type="checkbox" class="sw" id="ixt" ${ixTips?'checked':''}></label>
  <button class="btn soft full" id="ixhide" style="margin-top:6px">🫧 Спрятать Ихти</button>
  <p class="small" style="text-align:center">Перетаскивай Ихти в любое место. Долгое нажатие — это меню.</p>`);
  $('#ixq').onclick=openHelp;$('#ixtour').onclick=()=>{closeSheet();startTour(true)};$('#ixhide').onclick=ixHide;
  $('#ixv').onchange=e=>{voiceOn=e.target.checked;store.set('tourvoice',voiceOn);if(!voiceOn)tHush();else ixSpeak('Голос включён')};
  $('#ixt').onchange=e=>{ixTips=e.target.checked;store.set('ixTips',ixTips)}}
window.ixMenu=ixMenu;

/* не перекрывать поля ввода, клавиатуру и открытые карточки */
const ixDim=()=>{const a=document.activeElement,typing=a&&/^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName)&&a.type!=='checkbox';const sh=$('#sheet')&&$('#sheet').classList.contains('on');IX.classList.toggle('ixdim',!!(typing||sh))};
document.addEventListener('focusin',ixDim);document.addEventListener('focusout',()=>setTimeout(ixDim,50));
try{new MutationObserver(ixDim).observe($('#sheet'),{attributes:true,attributeFilter:['class']})}catch(e){}

/* пошаговые подсказки: открываем раздел, подсвечиваем кнопку, ведём по шагам */
function guide(steps,i=0){$('#ixg')?.remove();const st=steps[i];if(!st)return;closeSheet();if(st.go)st.go();
  setTimeout(()=>{const el=typeof st.sel==='function'?st.sel():st.sel?document.querySelector(st.sel):null;if(el&&el.scrollIntoView)el.scrollIntoView({block:'center',behavior:'smooth'});
    /* подсветку ставим, когда плавная прокрутка закончилась (кнопка перестала двигаться), а не через фиксированные 350 мс:
       на медленном телефоне прокрутка длиннее, и подсветка оказывалась мимо кнопки (stage18 под нагрузкой, 02.12.2026) */
    guideSettle(el).then(()=>{if(!document.body.contains(PH))return;const g=document.createElement('div');g.id='ixg';const P=PH.getBoundingClientRect();let hole='',bub='top:38%';
      if(el&&el.offsetParent!==null){const r=el.getBoundingClientRect(),x=r.left-P.left-6,y=r.top-P.top-6,w=r.width+12,h=r.height+12;hole=`<div class="ixhole" style="left:${x}px;top:${y}px;width:${w}px;height:${h}px"></div>`;bub=y>P.height*.55?`bottom:${P.height-y+14}px`:`top:${y+h+14}px`}
      g.innerHTML=`${hole||'<div class="ixshade"></div>'}<div class="ixbub" style="${bub}"><div class="row" style="gap:10px;align-items:flex-start">${MASCOT}<p style="margin:0;flex:1">${esc(st.t)}</p></div>
        <div class="row" style="margin-top:10px;gap:8px"><span class="small grow">${i+1} из ${steps.length}</span><button class="btn soft" id="ixgx" style="height:36px">Закрыть</button>${i<steps.length-1?'<button class="btn" id="ixgn" style="height:36px">Дальше ›</button>':'<button class="btn" id="ixgx2" style="height:36px">Понятно ✓</button>'}</div></div>`;
      PH.append(g);ixSpeak(st.t);
      const end=()=>{g.remove();tHush()};$('#ixgx').onclick=end;if($('#ixgx2'))$('#ixgx2').onclick=end;if($('#ixgn'))$('#ixgn').onclick=()=>{g.remove();guide(steps,i+1)};
      const hl=g.querySelector('.ixhole');if(hl&&st.tap!==false)hl.onclick=()=>{g.remove();try{el.click()}catch(e){}if(i<steps.length-1)setTimeout(()=>guide(steps,i+1),500)}
      // кнопка сдвинулась (прокрутка пальцем, догрузка экрана) — подсветка следует за ней
      if(hl&&el){const fol=()=>{if(!g.isConnected){document.removeEventListener('scroll',fol,true);removeEventListener('resize',fol);return}const P2=PH.getBoundingClientRect(),r=el.getBoundingClientRect();
        hl.style.left=(r.left-P2.left-6)+'px';hl.style.top=(r.top-P2.top-6)+'px';hl.style.width=(r.width+12)+'px';hl.style.height=(r.height+12)+'px'};
        document.addEventListener('scroll',fol,{capture:true,passive:true});addEventListener('resize',fol,{passive:true})}})},st.go?450:50)}
/* ждём, пока элемент перестанет двигаться (2 одинаковых замера подряд через 60 мс), но не дольше 1,6 с */
function guideSettle(el){return new Promise(res=>{if(!el)return setTimeout(res,350);const t0=performance.now();let prev=null,same=0;
  const tick=()=>{const r=el.getBoundingClientRect(),k=Math.round(r.top)+','+Math.round(r.left);same=k===prev?same+1:0;prev=k;
    if((same>=2&&performance.now()-t0>=250)||performance.now()-t0>1600)return res();setTimeout(tick,60)};setTimeout(tick,60)})}
window.guide=guide;
const pf=()=>show('profile'),fd=()=>show('feed'),mp=()=>show('map');
const NEWQ=[
 ['🐟','Почему тебя зовут Ихти?',null,'Узнать',ixStory],
 ['⛪','Как найти церковь?','Церкви рядом — на экране «Сейчас» и на карте (фильтр «Церкви»).','Показать',()=>guide([{go:fd,sel:'[data-ch]',t:'Здесь «Церкви рядом». Нажми на карточку — откроется страница церкви: расписание, служители, маршрут.'},{go:mp,sel:'[data-f="church"]',t:'А на карте включи фильтр «Церкви» — останутся только церкви.'}])],
 ['➕','Как создать церковь?','Профиль → «Создать страницу церкви». Новая страница сначала «Не подтверждена».','Показать',()=>guide([{go:pf,sel:'#chnew2',t:'Нажми «Создать страницу церкви»: название, адрес, расписание, контакты. Ты станешь её представителем.'}])],
 ['✔︎','Как подтвердить церковь?','Открой страницу своей церкви → «Подать заявку на подтверждение». Приложи сайт, почту или документы — администрация проверит.','Показать',()=>guide([{go:pf,sel:'#mych',t:'В «Мои церкви» открой свою церковь.'},{sel:null,t:'Внизу страницы церкви — «Подать заявку на подтверждение». После проверки появится галочка ✔︎.'}])],
 ['🎓','Как подтвердить своё служение?','Профиль → «Подать заявку на подтверждение служения». Роль появится только после проверки.','Показать',()=>guide([{go:pf,sel:'#rvreq',t:'Нажми здесь, выбери роль (пастор, лидер ячейки…) и добавь, чем подтвердить. Каждую роль проверяют отдельно.'}])],
 ['🏠','Как создать ячейку?','Любой верующий может создать ячейку — «Сейчас» → «Ячейки» → «+ Создать» или в профиле.','Показать',()=>guide([{go:fd,sel:'#cellnew2',t:'Нажми «+ Создать»: название, район, день встречи, правила. Чат ячейки появится сам.'}])],
 ['💌','Как пригласить друзей?','Открой собрание и нажми «Поделиться». Для собраний «по приглашению» — пригласи по @нику.','Показать',()=>guide([{go:fd,sel:'#s-feed [data-m]',t:'Открой собрание — внизу кнопка «Поделиться собранием»: отправь ссылку в WhatsApp или Telegram.'}])],
 ['🤝','Как найти компанию для посещения церкви?','Скоро появится «Не хочу идти один». Пока: открой церковь → «Связаться» или напиши в чат собрания.','Показать',()=>guide([{go:fd,sel:'[data-ch]',t:'Открой церковь и нажми «Связаться» — представитель церкви встретит тебя. Функция «Не хочу идти один» — в следующем обновлении.'}])],
 ['📖','Как пользоваться Библией?','«Стих дня» — на карте. Полная Библия (Синодальный перевод) с тремя режимами чтения и закладками — в новом интерфейсе: карточка «Библия» в разделе «Сейчас» или нажатие на ссылку стиха дня. Прочитанные книги доступны без сети.','Показать',()=>guide([{go:mp,sel:'#verse',t:'Это стих дня — он меняется каждый день. Полная Библия (Синодальный перевод) — карточка «Библия» в «Сейчас» в новом интерфейсе.'}])],
 ['📅','Как пользоваться календарём?','Профиль → «Мой календарь собраний»: день, неделя, месяц, мои собрания, история и экспорт в календарь телефона.','Показать',()=>guide([{go:pf,sel:'#pfcal',t:'Нажми «Мой календарь собраний».'},{go:()=>show('cal'),sel:'.calseg',t:'Переключай день, неделю и месяц.'},{sel:'#calics',t:'«ICS» — добавить свои собрания в календарь iPhone или Android, с напоминанием за час.'}])],
 ['👥','Как найти подписчиков и друзей?','Профиль → «Найти людей по имени или @нику». Подпишись — и человек увидит тебя в подписчиках.','Показать',()=>guide([{go:pf,sel:'#psearch',t:'Нажми и введи имя или @ник.'}])],
 ['🙏','Как попросить о молитве?','«Сейчас» → «Стена молитв» → «Попросить молитву». Можно анонимно.','Показать',()=>guide([{go:fd,sel:'#padd',t:'Нажми «Попросить молитву» — напиши просьбу, можно анонимно.'}])],
 ['🔒','Как настроить приватность?','Профиль → «Приватность»: закрытый профиль, кто видит списки, кто может писать.','Показать',()=>guide([{go:pf,sel:'#pvpriv',t:'Закрытый профиль — подписываются только после твоего одобрения. Ниже — кто может писать тебе первым.'}])],
 ['✨','Что нового в приложении?',null,'Смотреть',openNews]];
NEWQ.slice().reverse().forEach(q=>HELP.unshift(q));   // новые вопросы сверху, все прежние сохранены
const v6OpenHelp=openHelp;openHelp=function(){v6OpenHelp();const sh=$('#sheet');sh.querySelectorAll('[data-h]').forEach(b=>{const q=HELP[+b.dataset.h];if(q&&!q[2])b.onclick=()=>{closeSheet();q[4]()}});
  sh.insertAdjacentHTML('beforeend','<button class="lnk" id="ixm" style="display:block;margin:10px auto 0">⚙ Управление Ихти</button>');$('#ixm').onclick=ixMenu};
window.openHelp=openHelp;

/* «Почему тебя зовут Ихти?» — анимированная расшифровка ΙΧΘΥΣ (рус. — Синодальный перевод, Мф 4:19 сверено) */
function ixStory(){sheet(`<div class="ixstory"><div class="row" style="gap:12px">${MASCOT}<h2 style="margin:0">Почему я Ихти?</h2></div>
  <p>«Ихтис» (ἰχθύς) — по-гречески «рыба». А ещё это первые буквы короткого исповедания веры первых христиан:</p>
  <div class="ixw">${'ΙΧΘΥΣ'.split('').map((l,i)=>`<span style="--i:${i}">${l}</span>`).join('')}</div>
  ${[['Ι','Ἰησοῦς','Иисус'],['Χ','Χριστός','Христос'],['Θ','Θεοῦ','Божий'],['Υ','Υἱός','Сын'],['Σ','Σωτήρ','Спаситель']].map(([l,g,r],i)=>`<div class="ixl" style="--i:${i}"><b>${l}</b><span><b>${r}</b><br><span class="small">${g}</span></span></div>`).join('')}
  <p class="ixsum"><b>Иисус Христос, Божий Сын, Спаситель.</b></p>
  <p class="small">Во времена гонений христиане рисовали рыбу как тайный знак — по нему узнавали своих и отмечали места встреч. Рыба напоминает и слова Иисуса ученикам-рыбакам: «идите за Мною, и Я сделаю вас ловцами человеков» (Мф 4:19).</p>
  <p class="small">Поэтому я — маленькая рыбка, которая помогает христианам находить друг друга.</p></div>`);
  ixSpeak('Ихтис по-гречески — рыба. Это первые буквы слов: Иисус Христос, Божий Сын, Спаситель.')}
function openNews(){store.set('ixSeen',APPVER);sheet(`<div class="row" style="gap:12px">${MASCOT}<h2 style="margin:0">Что нового</h2></div>${NEWS.map(([e,t,d])=>`<div class="card row" style="gap:12px;margin:8px 0"><span style="font-size:24px">${e}</span><span><b>${t}</b><br><span class="small">${d}</span></span></div>`).join('')}
  <label class="row" style="margin-top:12px"><span class="grow small">Показывать подсказки о новинках</span><input type="checkbox" class="sw" id="nwtips" ${ixTips?'checked':''}></label>`);
  $('#nwtips').onchange=e=>{ixTips=e.target.checked;store.set('ixTips',ixTips)}}
window.openNews=openNews;window.ixStory=ixStory;
setTimeout(()=>{if(ixTips&&!ixHidden&&user&&store.get('ixSeen','')!==APPVER&&!$('#tour')&&!$('#sheet').classList.contains('on')){
  const b=document.createElement('button');b.className='ixnote';b.textContent='✨ Есть новинки — показать?';PH.append(b);const r=IX.getBoundingClientRect(),P=PH.getBoundingClientRect();
  b.style.top=(r.top-P.top-46)+'px';b.style[r.left-P.left>P.width/2?'right':'left']='12px';b.onclick=()=>{b.remove();openNews()};setTimeout(()=>b.remove(),9000)}},3500);

/* профиль: настройки помощника */
const v6DrawProfile=drawProfile;drawProfile=function(){v6DrawProfile();if($('#pix'))return;const pv=$('#s-profile .pv')||$('#s-profile .card:last-of-type');if(!pv)return;const d=document.createElement('div');
  d.innerHTML=`<h2>Помощник Ихти</h2><div class="card pv" id="pix"><label class="row" style="margin:0"><span class="grow">Показывать Ихти на экране</span><input type="checkbox" class="sw" id="pixs" ${ixHidden?'':'checked'}></label>
   <label class="row" style="margin:10px 0 0"><span class="grow">Голос Ихти</span><input type="checkbox" class="sw" id="pixv" ${voiceOn?'checked':''}></label>
   <label class="row" style="margin:10px 0 0"><span class="grow">Подсказки о новых функциях</span><input type="checkbox" class="sw" id="pixt" ${ixTips?'checked':''}></label></div>`;
  pv.after(d);$('#pixs').onchange=e=>e.target.checked?ixShow():(ixHidden=true,store.set('ixHidden',true),ixPlaceAway(true));$('#pixv').onchange=e=>{voiceOn=e.target.checked;store.set('tourvoice',voiceOn)};$('#pixt').onchange=e=>{ixTips=e.target.checked;store.set('ixTips',ixTips)}};
window.drawProfile=drawProfile;
