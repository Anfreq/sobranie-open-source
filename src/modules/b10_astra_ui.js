/* ==== Интерфейс Astra — этапы 1–2 переноса (решение Антона 12.12.2026) ====
   Слой оформления поверх существующих функций: ни одна функция, запрос к серверу или данные не заменяются.
   Включение: переключатель «Новый интерфейс» в «Настройки и действия» профиля или ?ui=astra (?ui=classic — назад).
   По умолчанию — прежний интерфейс. Все правила ограничены html.ui-astra: выключение = полный откат без перезагрузки.
   Что берём у Astra: цвета, типографику Manrope, размеры, скругления, нижнюю панель с золотой «+»,
   шторки с полоской, которые тянутся пальцем (поднять выше / опустить / закрыть), размытие фона под окнами.
   Знак ΙΧΘΥΣ, Ихти и обучение — наши (решения 1, 2, 5). */
const UI_KEY='uiMode';
// ?ui=astra / ?ui=classic читается ОДИН раз при загрузке (иначе адрес перебивал бы переключатель)
try{const u=new URL(location.href),q=u.searchParams.get('ui');if(q==='astra'||q==='classic'){store.set(UI_KEY,q);
  u.searchParams.delete('ui');history.replaceState(history.state,'',u.pathname+(u.search||'')+u.hash)}}catch(e){}   // убираем из адреса: перезагрузка следует переключателю
function uiMode(){return store.get(UI_KEY,'classic')==='astra'?'astra':'classic'}
// оформление Astra — отдельный файл lazy/astra.css: грузится только при включённом новом интерфейсе.
// Пока он не загружен (первый запуск без кэша), экран скрыт не дольше 2 с — без мелькания прежнего вида.
function astraCss(){if(document.getElementById('astra-css-link'))return;const de=document.documentElement;const l=document.createElement('link');l.id='astra-css-link';l.rel='stylesheet';
  l.href=new URL('lazy/astra.css?v='+(window.APP_BUILD||''),document.baseURI).href;de.classList.add('astra-wait');const done=()=>{de.classList.remove('astra-wait');clearTimeout(t)};const t=setTimeout(done,2000);
  l.onload=done;l.onerror=()=>{done();l.remove()};document.head.appendChild(l)}
(function(){const s=document.createElement('style');s.textContent='html.astra-wait body{visibility:hidden}';document.head.appendChild(s)})();
function applyUiMode(){const on=uiMode()==='astra';if(on)astraCss();document.documentElement.classList.toggle('ui-astra',on);
  const mt=document.querySelector('meta[name=theme-color]');if(mt){if(!mt.dataset.classic)mt.dataset.classic=mt.content;mt.content=on?(document.documentElement.dataset.theme==='dark'?'#181a1b':'#fcfbf8'):mt.dataset.classic}
  return on}
function setUiMode(m){store.set(UI_KEY,m==='astra'?'astra':'classic');const on=applyUiMode();try{if(typeof closeSheet==='function')closeSheet()}catch(e){}
  try{toast(on?'Новый интерфейс включён':'Прежний интерфейс включён')}catch(e){}return on}
window.uiMode=uiMode;window.setUiMode=setUiMode;window.applyUiMode=applyUiMode;

applyUiMode();

/* --- шторка, которую тянут пальцем: полоска сверху (и любое место, когда содержимое прокручено к началу) ---
   вверх → высокая шторка; вниз немного → обратно; вниз далеко или резко → закрыть. Только в новом интерфейсе. */
const SHEET_DRAG={active:false,y0:0,t0:0,h0:0,dy:0,mode:''};
function sheetResetDrag(){const s=document.getElementById('sheet');if(!s)return;s.classList.remove('dragging','tall');s.style.transform='';s.style.minHeight=''}
function sheetDragStart(y,fromGrab){const s=document.getElementById('sheet');if(!s||!s.classList.contains('on')||!document.documentElement.classList.contains('ui-astra'))return false;
  if(!fromGrab&&s.scrollTop>0)return false;
  Object.assign(SHEET_DRAG,{active:true,y0:y,t0:performance.now(),h0:s.getBoundingClientRect().height,dy:0,mode:fromGrab?'grab':'content'});return true}
function sheetDragMove(y){if(!SHEET_DRAG.active)return false;const s=document.getElementById('sheet');const dy=y-SHEET_DRAG.y0;
  if(SHEET_DRAG.mode==='content'&&dy<0&&!SHEET_DRAG.dy)return false;   // из содержимого — только вниз; вверх прокручивает содержимое
  SHEET_DRAG.dy=dy;s.classList.add('dragging');
  if(dy>=0){s.style.transform=`translateY(${dy}px)`;s.style.minHeight=''}
  else{const maxH=s.parentElement.getBoundingClientRect().height-44;s.style.transform='';s.style.minHeight=Math.min(maxH,SHEET_DRAG.h0-dy)+'px'}
  return true}
function sheetDragEnd(){if(!SHEET_DRAG.active)return;SHEET_DRAG.active=false;const s=document.getElementById('sheet');const dy=SHEET_DRAG.dy;
  const v=dy/Math.max(1,performance.now()-SHEET_DRAG.t0);s.classList.remove('dragging');s.style.minHeight='';
  if(!dy){s.style.transform='';return}
  if(dy>SHEET_DRAG.h0*0.33||v>0.7){s.style.transform='';s.classList.remove('tall');closeSheet();return}
  if(dy>60&&s.classList.contains('tall')){s.classList.remove('tall')}
  else if(dy<-50||v<-0.6){s.classList.add('tall')}
  s.style.transform=''}
window.__sheetDrag={start:sheetDragStart,move:sheetDragMove,end:sheetDragEnd,state:SHEET_DRAG};
(function(){const s=document.getElementById('sheet');if(!s)return;
  // полоска: указатель (мышь, перо, палец); touch-action:none на полоске
  s.addEventListener('pointerdown',e=>{if(!e.target.closest||!e.target.closest('.grab'))return;if(sheetDragStart(e.clientY,true)){try{e.target.setPointerCapture(e.pointerId)}catch(_){}}});
  s.addEventListener('pointermove',e=>{if(SHEET_DRAG.active&&SHEET_DRAG.mode==='grab')sheetDragMove(e.clientY)});
  s.addEventListener('pointerup',()=>{if(SHEET_DRAG.mode==='grab')sheetDragEnd()});
  s.addEventListener('pointercancel',()=>{if(SHEET_DRAG.mode==='grab')sheetDragEnd()});
  // содержимое, прокрученное к началу: палец вниз тянет шторку (touch, чтобы перехватить у прокрутки)
  s.addEventListener('touchstart',e=>{if(e.target.closest&&e.target.closest('.grab'))return;if(e.target.closest&&e.target.closest('input,textarea,select,[contenteditable],.mapl,canvas'))return;
    sheetDragStart(e.touches[0].clientY,false)},{passive:true});
  s.addEventListener('touchmove',e=>{if(SHEET_DRAG.active&&SHEET_DRAG.mode==='content'&&sheetDragMove(e.touches[0].clientY))e.preventDefault()},{passive:false});
  s.addEventListener('touchend',()=>{if(SHEET_DRAG.mode==='content')sheetDragEnd()});
})();
// каждое новое окно открывается в обычной высоте; закрытие сбрасывает перетаскивание
{const vSheet=sheet;sheet=function(){sheetResetDrag();return vSheet.apply(this,arguments)};window.sheet=sheet;}
{const vClose=closeSheet;closeSheet=function(){SHEET_DRAG.active=false;const r=vClose.apply(this,arguments);const s=document.getElementById('sheet');if(s){s.classList.remove('tall','dragging');s.style.minHeight=''}return r};window.closeSheet=closeSheet;}

/* --- плавный вход экранов: класс на миг при показе секции .screen --- */
(function(){const mo=new MutationObserver(ms=>{if(!document.documentElement.classList.contains('ui-astra'))return;
  for(const m of ms){const el=m.target;if(!(el.classList&&el.classList.contains('screen')))continue;
    const shown=getComputedStyle(el).display!=='none';if(shown&&!el.dataset.astraShown){el.dataset.astraShown='1';el.classList.remove('astra-in');void el.offsetWidth;el.classList.add('astra-in');setTimeout(()=>el.classList.remove('astra-in'),260)}
    else if(!shown)delete el.dataset.astraShown}});
  document.querySelectorAll('.screen').forEach(sc=>mo.observe(sc,{attributes:true,attributeFilter:['class','style']}))})();

/* --- переключатель в «Настройки и действия» профиля --- */
function uiSwitchRow(){const d=document.createElement('label');d.className='uiswitch';d.id='uiswitch';
  d.innerHTML=`<span class="grow" style="flex:1"><b>Новый интерфейс</b><small>Оформление Astra. Функции и данные те же. Можно вернуть прежний в любой момент.</small></span><input type="checkbox" id="uiswitchcb" role="switch" aria-label="Новый интерфейс">`;
  const cb=d.querySelector('input');cb.checked=uiMode()==='astra';cb.onchange=()=>setUiMode(cb.checked?'astra':'classic');return d}
function uiSwitchPlace(){const mb=document.querySelector('#pfmenu .pfm-body');if(!mb||mb.querySelector('#uiswitch'))return;mb.prepend(uiSwitchRow())}
{const vDP=drawProfile;drawProfile=function(){const r=vDP.apply(this,arguments);try{uiSwitchPlace()}catch(e){}return r};window.drawProfile=drawProfile;}
