/* ==== Стабильность обучения: учебные данные никогда не сохраняются как настоящие ==== */
// 1) при запуске убрать учебные данные, если приложение закрыли посреди обучения
(function tutPurge(){try{const bad=x=>x&&(x.tut||isTut(+x.id));
  const m0=meets.length,p0=prayers.length,c0=chats.length;
  meets=meets.filter(m=>!bad(m));prayers=prayers.filter(p=>!bad(p));chats=chats.filter(c=>!c.tut&&!tutMeets().some(m=>m.t===c.name));
  let gch=false;Object.keys(going).forEach(k=>{if(isTut(+k)){delete going[k];gch=true}});
  cells=cells.filter(c=>!c.tut);chList=chList.filter(c=>!c.tutc);
  if(gch||m0!==meets.length||p0!==prayers.length||c0!==chats.length)save()}catch(e){}})();
// 2) пока идёт обучение, в память телефона пишутся только настоящие данные
const v99set=store.set;store.set=function(k,v){if(TUT){try{
  if(k==='meets')v=(TUT.meets||[]).filter(m=>!m.tut);
  else if(k==='prayers')v=(v||[]).filter(p=>!p.tut);
  else if(k==='chats')v=(v||[]).filter(c=>!c.tut&&!tutMeets().some(m=>m.t===c.name));
  else if(k==='going'){const o={};Object.keys(v||{}).forEach(x=>{if(!isTut(+x))o[x]=v[x]});v=o}}catch(e){}}
  return v99set.call(store,k,v)};
// 3) во время обучения фильтры карты не прячут учебные метки; после — фильтры пользователя возвращаются
const v99On=tutOn;tutOn=function(keep){if(TUT)return;let mf=null;try{mf=MF;MF={when:'all',lang:'',denom:'',dist:0,access:'',free:false}}catch(e){}
  Object.keys(going).forEach(k=>{if(isTut(+k))delete going[k]});v99On(keep);if(TUT)TUT.mf=mf;else if(mf)try{MF=mf}catch(e){}};
const v99Off=tutOff;tutOff=function(){const mf=TUT&&TUT.mf;v99Off();if(mf)try{MF=mf;drawChips();drawPins()}catch(e){}};
window.tutOn=tutOn;window.tutOff=tutOff;
// 4) шаг «нажми на домик», а карточка уже открыта — сразу к рассказу о карточке (не ждём повторного действия)
const v99Step=tourStep;tourStep=function(){const st=TOUR[tourI];if(!$('#tour'))return;
  if(st&&st.wait&&$('#sheet').classList.contains('on')&&$('#sheet .tutmark')&&$('#sheet #share')){const i=TOUR.findIndex(x=>x.id==='info');if(i>tourI){tourI=i}}
  // на «кнопочных» шагах экран прокручиваем к началу, чтобы прошлые действия не мешали
  const s2=TOUR[tourI];if(s2&&s2.go&&s2.go!==(window._scr||'')&&!s2.inSheet){try{const sc=$('#s-'+s2.go);if(sc&&s2.sel&&!document.querySelector(s2.sel))sc.scrollTop=0}catch(e){}}
  return v99Step()};
// 5) «Показать всё обучение заново»: полный сброс — данные, флаги шагов, карточки, позиция
const v99Restart=tourRestart;tourRestart=function(){try{$('#tour')?.remove();tHush();if(TUT)tutOff()}catch(e){}TOUR.forEach(s=>{delete s._o;delete s._m;if(s._orig)Object.assign(s,s._orig)});tourI=0;v99Restart()};
window.tourRestart=tourRestart;
const v99Menu=ixMenu;ixMenu=function(){v99Menu();const b=$('#ixtour');if(b)b.onclick=tourRestart};
const v99Help=openHelp;openHelp=function(){v99Help();const b=$('#trs');if(b)b.onclick=tourRestart};
Object.assign(window,{tourStep,ixMenu,openHelp});
try{Object.defineProperty(window,'__tGen',{get:()=>tGen,configurable:true})}catch(e){}

/* ==== Полный сброс обучения: каждый повторный запуск — как первый ==== */
function tutRouteOff(){try{if(MAPMODE==='gl'&&MAPGL){if(MAPGL.getLayer&&MAPGL.getLayer('tutroute'))MAPGL.removeLayer('tutroute');if(MAPGL.getSource&&MAPGL.getSource('tutroute'))MAPGL.removeSource('tutroute')}if(window._tutLine){window._tutLine.remove();window._tutLine=null}}catch(e){}}
function tutTeardown(){tGen++;try{tHush()}catch(e){}
  ['#tour','.tghost','.tripple','.tspark','.tfinger','.ixnote','#tbub'].forEach(q=>document.querySelectorAll(q).forEach(e=>e.remove()));
  document.querySelectorAll('.tpress,.tutpin').forEach(e=>e.classList.remove('tpress','tutpin'));
  try{closeSheet()}catch(e){}tutRouteOff();
  try{if(TUT)tutOff()}catch(e){}document.body.classList.remove('tutmode');
  TOUR.forEach(s=>{delete s._o;delete s._m;delete s._fl;if(s._orig){Object.assign(s,s._orig);delete s._orig}});
  try{fishPos=null;IX.style.left='';IX.style.top='';IX.style.right='';IX.style.bottom='';IX.style.transform=''}catch(e){}
  document.querySelectorAll('.screen').forEach(sc=>{try{sc.scrollTop=0}catch(e){}});
  tourI=0}
window.tutTeardown=tutTeardown;
const v99Restart2=tourRestart;tourRestart=function(){tutTeardown();setTimeout(()=>v99Restart2(),60)};
window.tourRestart=tourRestart;
const v99End=endTour;endTour=function(){const r=v99End.apply(this,arguments);tutRouteOff();TOUR.forEach(s=>{delete s._fl});document.querySelectorAll('.tghost,.tripple,.tspark,.tfinger').forEach(e=>e.remove());return r};
window.endTour=endTour;

/* ==== Камера в обучении: перед рассказом о метке плавно подлетаем к ней (зелёная — значит зелёная) ==== */
function tutTarget(st){if(!st||!st.pin||!TUT)return null;const q=st.pin;let L=meets.filter(m=>m.tut);
  if(/\.live/.test(q))L=L.filter(m=>m.st==='live');else if(/\.soon/.test(q))L=L.filter(m=>m.st==='soon');else if(/\.past/.test(q))L=L.filter(m=>m.st==='past');
  const ty=q.match(/data-ty=([a-z]+)/);if(ty)L=L.filter(m=>m.type===ty[1]);return L[0]||null}
const v99Step3=tourStep;tourStep=function(){const st=TOUR[tourI];if(!$('#tour'))return;
  if(st&&!st._fl&&TUT&&(st.pin||st.id==='map'||st.id==='legend'||st.id==='chips')){st._fl=1;const m=st.pin?tutTarget(st):null;const g=++tGen,my=tourI;
    try{if(m){$('#tbub')&&($('#tbub').style.opacity='0');flyCine(m.lat,m.lng,15.4)}else{flyCine(TUT_O[0],TUT_O[1],14.2)}}catch(e){}
    return setTimeout(()=>{if(tGen===g&&tourI===my&&$('#tour'))tourStep()},m?1300:900)}
  const r=v99Step3();
  // учебный маршрут: пунктир от центра учебной области до домашней ячейки
  if(st&&st.id==='route'&&TUT){try{const m=meets.find(x=>x.id===TUT_BASE+1);const co=[[TUT_O[1],TUT_O[0]],[TUT_O[1]+0.0006,TUT_O[0]+0.0004],[m.lng-0.0004,m.lat-0.0002],[m.lng,m.lat]];tutRouteOff();
      if(MAPMODE==='gl'&&MAPGL&&MAPGL.addSource){MAPGL.addSource('tutroute',{type:'geojson',data:{type:'Feature',geometry:{type:'LineString',coordinates:co}}});MAPGL.addLayer({id:'tutroute',type:'line',source:'tutroute',paint:{'line-color':'#2f7bff','line-width':5,'line-dasharray':[1.2,1.2]}})}
      else if(L0&&window.L)window._tutLine=L.polyline(co.map(c=>[c[1],c[0]]),{color:'#2f7bff',weight:5,dashArray:'8 8'}).addTo(L0)}catch(e){}}
  else if(st&&st.id!=='route')tutRouteOff();
  return r};
window.tourStep=tourStep;
