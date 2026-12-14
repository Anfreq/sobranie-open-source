/* ==== Короткие подсказки Ихти при первом использовании функции ====
   Каждая показывается один раз. Отключаются переключателем «Подсказки о новых функциях» (Ихти → настройки)
   или кнопкой «Больше не показывать». Во время обучения и для учебных меток не показываются. */
const HINTS={
  meet:'В карточке собрания: «Я приду», маршрут пешком и на машине, чат группы. У закрытых собраний точный адрес откроется после одобрения ведущим.',
  church:'Цвет обводки церкви показывает, открыта ли она и идёт ли служба. Богослужения можно добавить в свой календарь.',
  filters:'Фильтры: язык, конфессия, расстояние, тип доступа и свободные места.',
  near:'«Рядом» показывает настоящие церкви вокруг тебя: радиус, конфессия, открытые сейчас и службы сегодня.',
  map3d:'Кнопка вида карты: обычная, 3D-город с объёмными зданиями или глобус всей Земли.',
  loc:'Эта кнопка показывает, где ты, и собрания рядом. Твоё местоположение другим пользователям не видно.',
  cell:'В ячейку подают заявку, лидер одобряет — и открывается общий чат ячейки.',
  quiz:'Составь вопросы и отправь ссылку — друзья смогут ответить даже без регистрации.',
  avatar:'Здесь можно поделиться профилем, скопировать ссылку и показать QR-код.',
  pfmenu:'Здесь подтверждение служения, страница церкви, тип аккаунта, приглашение друзей и выход.'};
function ixHint(key,delay=700){try{if(!HINTS[key]||store.get('ixTips',true)===false||store.get('hint_'+key,false))return;
  if(document.body.classList.contains('t3on')||$('#t3')||(typeof TUT!=='undefined'&&TUT))return;
  setTimeout(()=>{if(store.get('hint_'+key,false)||document.body.classList.contains('t3on')||$('#ixhint'))return;store.set('hint_'+key,true);
    const h=document.createElement('div');h.id='ixhint';h.setAttribute('role','status');
    h.innerHTML=`<span class="ixh-m" aria-hidden="true">${typeof MASCOT!=='undefined'?MASCOT:''}</span><div class="grow"><p>${esc(HINTS[key])}</p>
      <div class="ixh-b"><button class="lnk" id="ixhoff">Больше не показывать</button><button class="btn" id="ixhok">Понятно</button></div></div>`;
    document.body.appendChild(h);requestAnimationFrame(()=>h.classList.add('on'));
    const close=()=>{h.classList.remove('on');setTimeout(()=>h.remove(),260)};
    $('#ixhok').onclick=close;$('#ixhoff').onclick=()=>{store.set('ixTips',false);try{ixTips=false}catch(e){}const t=$('#pixt');if(t)t.checked=false;close();toast('Подсказки отключены. Включить — в настройках Ихти')};
    setTimeout(()=>{if(h.isConnected)close()},14000)},delay)}catch(e){}}
window.ixHint=ixHint;
// где показывать
(()=>{const wrap=(get,set,key,cond)=>{try{const f=get();if(typeof f!=='function')return;const w=function(){const r=f.apply(this,arguments);try{if(!cond||cond.apply(this,arguments))ixHint(key)}catch(e){}return r};set(w)}catch(e){}};
  wrap(()=>openMeet,v=>{openMeet=v},'meet',id=>{const m=meets.find(x=>x.id===id);return !!m&&!m.tut&&!m.demo});
  wrap(()=>openCatChurch,v=>{openCatChurch=v},'church');wrap(()=>openCell,v=>{openCell=v},'cell',id=>!(typeof TUT_CELL!=='undefined'&&id===TUT_CELL.id));
  wrap(()=>openAvatar,v=>{openAvatar=v},'avatar',(p,el,own)=>!!own);wrap(()=>pfMenuOpen,v=>{pfMenuOpen=v},'pfmenu');
  document.addEventListener('click',e=>{const t=e.target.closest&&e.target.closest('#fltb,#nearch,#map3d,#loc,#qnew');if(!t)return;
    ixHint({fltb:'filters',nearch:'near',map3d:'map3d',loc:'loc',qnew:'quiz'}[t.id],900)},true)})();
// подсказка не должна мешать вводу: при фокусе в поле — убираем
document.addEventListener('focusin',e=>{if(e.target.matches&&e.target.matches('input,textarea,select')){const h=$('#ixhint');if(h)h.remove()}});
