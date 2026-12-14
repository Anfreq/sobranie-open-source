/* ==== Карта «Собрания», этап 2 ТЗ (03.12.2026): фирменные метки, GPS «Следовать за мной», маршрут в стиле «Собрания» ====
   Всё — на маркерах MapLibre и GeoJSON-слоях: так же работает в 2D, 3D и будущем глобусе (MapLibre 5+ projection globe).
   Координаты объектов не меняются. Точная позиция пользователя хранится только на устройстве, в базу не отправляется. */
var BR_IC={
  church:'<path d="M12 2.8v18.4M6.4 8.2h11.2"/>',
  service:'<circle cx="12" cy="6.6" r="2.6"/><circle cx="5.3" cy="9.4" r="2.1"/><circle cx="18.7" cy="9.4" r="2.1"/><path d="M7.4 20.2v-2.4a4.6 4.6 0 0 1 9.2 0v2.4"/><path d="M2.4 19v-1.3a3.3 3.3 0 0 1 4.8-2.9"/><path d="M21.6 19v-1.3a3.3 3.3 0 0 0-4.8-2.9"/>',
  cell:'<path d="M3.4 11.2 12 4l8.6 7.2"/><path d="M5.9 9.4V20h12.2V9.4"/><path d="M12 11.6v5.4M9.6 13.6h4.8"/>',
  prayer:'<path d="M12 3.6c-1.4 1.8-3.4 5-3.4 8v3.1l-3.3 3.4c-.6.6-.2 1.7.7 1.7H11l1-1.1"/><path d="M12 3.6c1.4 1.8 3.4 5 3.4 8v3.1l3.3 3.4c.6.6.2 1.7-.7 1.7H13l-1-1.1"/><path d="M12 3.6v15.2"/>',
  bible:'<path d="M5 4.6A2.1 2.1 0 0 1 7.1 2.5H19v15.8H7.1A2.1 2.1 0 0 0 5 20.4z"/><path d="M5 20.4a2.1 2.1 0 0 0 2.1 2.1H19"/><path d="M12 6v8M9.2 8.8h5.6"/>',
  youth:'<path d="M13.2 2.5 4.8 13.6h6.4l-1 7.9 8.4-11.1h-6.4z"/>',
  worship:'<path d="M9 18V5.2l11-2.2v12.6"/><circle cx="6" cy="18" r="3"/><circle cx="17" cy="15.6" r="3"/>',
  evangel:'<path d="M3.4 10v4h3.2l7 4.2V5.8l-7 4.2z"/><path d="M16.8 9.2a4 4 0 0 1 0 5.6M19.3 6.7a7.5 7.5 0 0 1 0 10.6"/>',
  fellowship:'<path d="M4.4 8.4h12.4v4.8a5.6 5.6 0 0 1-5.6 5.6h-1.2a5.6 5.6 0 0 1-5.6-5.6z"/><path d="M16.8 9.6h1.4a2.5 2.5 0 0 1 0 5h-1.4M8.4 2.8c-.6.8-.6 1.7 0 2.6M12.4 2.8c-.6.8-.6 1.7 0 2.6"/>',
  charity:'<path d="M12 20.2s-7.6-4.6-7.6-10.2A4.3 4.3 0 0 1 12 7.4a4.3 4.3 0 0 1 7.6 2.6c0 5.6-7.6 10.2-7.6 10.2z"/>',
  nature:'<path d="M5 19.4C5 11.2 10 5 20 4c-1 10.2-7.2 15.4-15 15.4z"/><path d="M5 19.4l8.2-8.2"/>',
  conference:'<rect x="9" y="2.8" width="6" height="11.4" rx="3"/><path d="M5.8 11.2a6.2 6.2 0 0 0 12.4 0M12 17.4v3.8M8.6 21.2h6.8"/>',
  family:'<circle cx="7.8" cy="5.8" r="2.4"/><circle cx="16.2" cy="5.8" r="2.4"/><circle cx="12" cy="12.4" r="1.9"/><path d="M3.8 20.2v-5a4 4 0 0 1 4-4M20.2 20.2v-5a4 4 0 0 0-4-4M9.6 20.2v-1.6a2.4 2.4 0 0 1 4.8 0v1.6"/>',
  kids:'<path d="M12 3.2l2.6 5.5 6 .7-4.4 4.1 1.1 5.9L12 16.6l-5.3 2.8 1.1-5.9-4.4-4.1 6-.7z"/>',
  other:'<path d="M12 3.4c.8 4.6 3.9 7.7 8.6 8.6-4.7.9-7.8 4-8.6 8.6-.8-4.6-3.9-7.7-8.6-8.6 4.7-.9 7.8-4 8.6-8.6z"/>',
  flag:'<path d="M6.2 21.2V3.4"/><path d="M6.2 4h11.4l-2.6 4.2 2.6 4.2H6.2"/>'};
var BR_COL={church:'#d39a2c',flag:'#7b5cff'};
function brCol(cat){if(BR_COL[cat])return BR_COL[cat];try{if(CAT_VIS[cat])return CAT_VIS[cat][1]}catch(e){}return '#8a8fa0'}
function brIcon(k){return `<svg class="bp-i" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${BR_IC[k]||BR_IC.other}</svg>`}
/* фирменная метка-капля: цвет категории, белая обводка, белый линейный значок; статус — кольцо/подпись */
function brandPin(kind,{st='',extra='',data='',title='',lbl='',col=null}={}){
  return `<span class="bpin k-${kind}${st?' st-'+st:''}${extra?' '+extra:''}" style="--pc:${col||brCol(kind)}" ${data}${title?` title="${esc(title)}"`:''}><span class="bp-s"><i class="bp-ring"></i><span class="bp-h">${brIcon(kind)}</span></span>${lbl}</span>`}
// собрание: категория → значок; статус (идёт/скоро/прошло) — подпись и пульс, как раньше
function pinHTML(m){if(!BR_IC)return '';   // при самом первом рисовании модуль ещё не загружен — старая метка, через миг перерисуется
  let cat;try{cat=catOf(m)}catch(e){cat=m.cat||TYPE2CAT[m.type]}cat=cat||'other';
  return brandPin(cat,{st:m.st,data:`data-ty="${m.type}" data-mid="${m.id}" data-cat2="${cat}"`,lbl:pinLbl(m)})}
// церковь (каталог и страницы церквей): золотая с крестом, кольцо — статус (открыта / служба / закрыта)
function churchPinHTML(c,stk,{data='',name=false,ver=false,cls=''}={}){if(!BR_IC)return '';
  return brandPin('church',{st:stk,extra:'ch'+(ver?' ver':'')+(cls?' '+cls:''),data,title:c.name,lbl:name?`<em class="bp-n">${esc(String(c.name).slice(0,22))}</em>`:''})}
Object.assign(window,{brandPin,pinHTML,churchPinHTML,brIcon});

/* --- выбранная метка: подсветка, пока открыта её карточка --- */
function brSel(q){document.querySelectorAll('.bpin.sel').forEach(e=>e.classList.remove('sel'));if(!q)return;const e=document.querySelector(q);if(e){e.classList.add('sel');const w=e.closest('.lpin');if(w)w.style.zIndex=5}}
const vBrOpenMeet=openMeet;openMeet=function(id){const r=vBrOpenMeet.apply(this,arguments);brSel(`.bpin[data-mid="${id}"]`);return r};window.openMeet=openMeet;
const vBrOpenCat=openCatChurch;openCatChurch=function(id){const r=vBrOpenCat.apply(this,arguments);brSel(`.bpin[data-cat="${id}"]`);return r};window.openCatChurch=openCatChurch;
const vBrClose=closeSheet;closeSheet=function(){vBrClose.apply(this,arguments);document.querySelectorAll('.bpin.sel').forEach(e=>{e.classList.remove('sel');const w=e.closest('.lpin');if(w)w.style.zIndex=''})};window.closeSheet=closeSheet;

/* ==== GPS: «Где я» → «Следовать за мной» → выключить ==== */
const RM=()=>matchMedia('(prefers-reduced-motion: reduce)').matches;
const GPS={mode:'off',watch:null,fix:null,shown:null,acc:null,head:null,shownHead:null,anim:0,mk:null,leafAcc:null,manual:null,seq:0};
const ME_HTML='<div class="me2" aria-hidden="true"><i class="me2-cone"></i><i class="me2-pulse"></i><i class="me2-dot"></i></div>';
function meEl(){return GPS.mk&&(GPS.mk.getElement?GPS.mk.getElement():GPS.mk._icon)}
function meDraw(p){ // одна метка «Я»: создаётся один раз, дальше только двигается
  try{if(!GPS.mk||(MAPMODE==='gl'&&GPS.mkMap!==MAPGL)||(MAPMODE!=='gl'&&!meEl())){if(GPS.mk)GPS.mk.remove();
      if(MAPMODE==='gl'&&MAPGL){const el=document.createElement('div');el.className='me2w';el.innerHTML=ME_HTML;el.setAttribute('role','img');el.setAttribute('aria-label','Ты здесь');
        GPS.mk=new maplibregl.Marker({element:el,anchor:'center',rotationAlignment:'map',pitchAlignment:'map'}).setLngLat([p[1],p[0]]).addTo(MAPGL);GPS.mkMap=MAPGL;el.setAttribute('aria-label','Ты здесь')}
      else if(L0&&window.L)GPS.mk=L.marker(p,{icon:L.divIcon({className:'me2w',html:ME_HTML,iconSize:[22,22],iconAnchor:[11,11]}),interactive:false,keyboard:false}).addTo(L0)}
    if(GPS.mk.setLngLat)GPS.mk.setLngLat([p[1],p[0]]);else GPS.mk.setLatLng(p);
    const e=meEl();if(e){const c=e.querySelector('.me2');c.classList.toggle('head',GPS.shownHead!=null);c.classList.toggle('stale',GPS.mode==='off');
      if(GPS.shownHead!=null)c.style.setProperty('--hd',GPS.shownHead+'deg')}}catch(e){}}
// круг точности: GeoJSON-полигон (рисуется и на глобусе), в запасной 2D-карте — L.circle
function accPoly(p,r){const n=64,R=6378137,pts=[];for(let i=0;i<=n;i++){const a=i/n*2*Math.PI,dx=r*Math.cos(a),dy=r*Math.sin(a);
  pts.push([p[1]+dx/(R*Math.cos(p[0]*Math.PI/180))*180/Math.PI,p[0]+dy/R*180/Math.PI])}return {type:'Feature',geometry:{type:'Polygon',coordinates:[pts]},properties:{}}}
function accDraw(){const p=GPS.shown,r=GPS.acc;try{
  if(MAPMODE==='gl'&&MAPGL&&MAPGL.isStyleLoaded&&MAPGL.isStyleLoaded()){
    const data=p&&r&&GPS.mode!=='off'?accPoly(p,Math.min(r,3000)):{type:'FeatureCollection',features:[]};
    if(MAPGL.getSource('me-acc'))MAPGL.getSource('me-acc').setData(data);
    else{MAPGL.addSource('me-acc',{type:'geojson',data});const dk=document.documentElement.classList.contains('dark');
      MAPGL.addLayer({id:'me-acc-fill',type:'fill',source:'me-acc',paint:{'fill-color':'#ff5f8f','fill-opacity':dk?.16:.12}});
      MAPGL.addLayer({id:'me-acc-line',type:'line',source:'me-acc',paint:{'line-color':'#ff5f8f','line-opacity':.45,'line-width':1.5}})}}
  else if(L0&&window.L&&MAPMODE!=='gl'){if(GPS.leafAcc){GPS.leafAcc.remove();GPS.leafAcc=null}
    if(p&&r&&GPS.mode!=='off')GPS.leafAcc=L.circle(p,{radius:Math.min(r,3000),color:'#ff5f8f',weight:1.5,opacity:.45,fillColor:'#ff5f8f',fillOpacity:.12,interactive:false}).addTo(L0)}}catch(e){}}
// плавное движение метки и поворот «луча» направления (кратчайший угол); с «уменьшением движения» — сразу
function gpsAnimate(to,head){cancelAnimationFrame(GPS.anim);const from=GPS.shown||to,h0=GPS.shownHead;
  let dh=head==null||h0==null?0:((head-h0+540)%360)-180;
  if(RM()||!GPS.shown){GPS.shown=to;GPS.shownHead=head;meDraw(to);accDraw();return}
  const t0=performance.now(),D=650;const step=now=>{const k=Math.min(1,(now-t0)/D),e=1-Math.pow(1-k,3);
    GPS.shown=[from[0]+(to[0]-from[0])*e,from[1]+(to[1]-from[1])*e];GPS.shownHead=head==null?null:(h0==null?head:(h0+dh*e+360)%360);
    meDraw(GPS.shown);if(k<1)GPS.anim=requestAnimationFrame(step);else accDraw()};GPS.anim=requestAnimationFrame(step)}
function gpsFollowCam(p,first){if(GPS.mode!=='follow')return;try{
  if(MAPMODE==='gl'&&MAPGL){if(first)return flyCine(p[0],p[1],Math.max(15.5,MAPGL.getZoom()));
    GPS.camMove=true;MAPGL.easeTo({center:[p[1],p[0]],duration:RM()?0:800,essential:true});setTimeout(()=>GPS.camMove=false,850)}
  else if(L0)L0.setView(p,first?16:L0.getZoom(),{animate:!RM()})}catch(e){}}
function gpsOnFix(pos){const c=pos.coords,p=[c.latitude,c.longitude];const first=!GPS.fix;
  GPS.fix={p,t:Date.now(),acc:c.accuracy};GPS.acc=c.accuracy;myPos=p;store.set('pos',p);   // только на устройстве, не в базу
  // направление — только если устройство его даёт и человек движется (иначе «луч» прыгает на месте)
  const head=(c.heading!=null&&!isNaN(c.heading)&&(c.speed==null||c.speed>0.6))?c.heading:(GPS.head!=null&&(c.speed==null||c.speed>0.6)?GPS.head:null);GPS.head=head;
  gpsAnimate(p,head);gpsFollowCam(p,first);gpsBtn()}
function gpsBtn(){const b=$('#loc');if(!b)return;b.dataset.gps=GPS.mode;b.setAttribute('aria-pressed',String(GPS.mode==='follow'));
  b.setAttribute('aria-label',GPS.mode==='follow'?'Следую за тобой. Нажми, чтобы выключить':GPS.mode==='free'?'Вернуться ко мне и следовать':'Где я');b.title=b.getAttribute('aria-label')}
function gpsMsg(text,opts={}){const ex=$('#gpsmsg');if(ex)ex.remove();const d=document.createElement('div');d.id='gpsmsg';d.className='rt-err float';d.setAttribute('role','alert');
  d.innerHTML=`<span class="grow">${esc(text)}</span>${opts.pick?'<button class="btn soft" type="button" data-gp="pick">Указать на карте</button>':''}<button class="pf-ib" type="button" data-gp="x" aria-label="Закрыть">✕</button>`;
  document.body.appendChild(d);d.querySelector('[data-gp=x]').onclick=()=>d.remove();
  const pk=d.querySelector('[data-gp=pick]');if(pk)pk.onclick=()=>{d.remove();pickPlace(myPos?{lat:myPos[0],lng:myPos[1]}:null,v=>{if(!v)return;GPS.manual=[v.lat,v.lng];myPos=GPS.manual;
    toast('Начальная точка выбрана — маршруты будут строиться от неё');if(typeof opts.after==='function')opts.after(GPS.manual)},{publicGeocoding:false})};
  setTimeout(()=>d.isConnected&&d.remove(),15000)}
function gpsWatch(){if(GPS.watch!=null||!navigator.geolocation)return;
  GPS.watch=navigator.geolocation.watchPosition(gpsOnFix,e=>{if(e.code===1){gpsStop(true);gpsMsg('Нет доступа к геопозиции. '+(typeof geoErr==='function'?geoErr(e):'')+' Можно указать начальную точку вручную.',{pick:true})}},
    {enableHighAccuracy:true,maximumAge:3000,timeout:20000})}
function gpsStop(quiet){if(GPS.watch!=null&&navigator.geolocation)navigator.geolocation.clearWatch(GPS.watch);GPS.watch=null;GPS.mode='off';gpsBtn();accDraw();
  if(GPS.shown)meDraw(GPS.shown);if(!quiet)toast('Слежение за местоположением выключено')}
async function gpsStart(){if(!navigator.geolocation||window.isSecureContext===false)return gpsMsg('Геолокация недоступна на этом устройстве или в этом браузере. Можно указать начальную точку вручную.',{pick:true});
  const b=$('#loc');b&&b.classList.add('busy');const my=++GPS.seq;
  try{const pos=await getPos();if(my!==GPS.seq)return;GPS.mode='follow';gpsOnFix(pos);gpsWatch();toast('Следую за тобой. Нажми ещё раз, чтобы выключить')}
  catch(e){gpsMsg('Не удалось определить местоположение. '+(typeof geoErr==='function'?geoErr(e):'')+' Можно указать начальную точку вручную.',{pick:true})}
  finally{b&&b.classList.remove('busy')}}
function gpsTap(){if(GPS.mode==='off')return gpsStart();
  if(GPS.mode==='free'){GPS.mode='follow';gpsBtn();if(GPS.shown)gpsFollowCam(GPS.shown,false);return}
  gpsStop()}
// человек сам сдвинул карту — продолжаем показывать позицию, но камера больше не держится за ним
function gpsHookMap(){const m=MAPGL;if(!m||m.__gpsHooked)return;m.__gpsHooked=true;
  m.on('dragstart',()=>{if(GPS.mode==='follow'){GPS.mode='free';gpsBtn()}});
  m.on('style.load',()=>{if(m.getSource('me-acc'))return;accDraw();try{routeRedraw()}catch(e){}})}
(function gpsInit(){const b=$('#loc');if(b){b.onclick=gpsTap;gpsBtn()}
  const t=()=>{if(MAPGL)gpsHookMap();else if(L0&&L0.on&&!L0.__gpsHooked){L0.__gpsHooked=true;L0.on('dragstart',()=>{if(GPS.mode==='follow'){GPS.mode='free';gpsBtn()}})}};t();setInterval(t,1500);
  // в фоне не тратим батарею: останавливаем слежение и включаем снова при возврате
  document.addEventListener('visibilitychange',()=>{if(GPS.mode==='off')return;if(document.hidden){if(GPS.watch!=null){navigator.geolocation.clearWatch(GPS.watch);GPS.watch=null}}else gpsWatch()})})();
// старые вызовы «показать меня» (карточки, «Церкви рядом», выбор места) — на новую метку
showMe=function(p){if(!p)return;if(!GPS.fix||Date.now()-GPS.fix.t>60000){GPS.shown=null}gpsAnimate(p,GPS.head)};window.showMe=showMe;
window.__gps={state:()=>({mode:GPS.mode,watch:GPS.watch,shown:GPS.shown,acc:GPS.acc,head:GPS.shownHead,manual:GPS.manual,fix:GPS.fix&&GPS.fix.p}),tap:gpsTap};

/* ==== маршрут в стиле «Собрания»: фиолетово-розовая линия со светлой обводкой, плавное появление, значки начала и конца ==== */
let RT_DEST=null,RT_START=null,RT_ANIM=0;
function rtLayers(m,mode){['route-line','route-case'].forEach(l=>m.getLayer(l)&&m.removeLayer(l));
  const dk=document.documentElement.classList.contains('dark');
  m.addLayer({id:'route-case',type:'line',source:'route',layout:{'line-cap':'round','line-join':'round'},paint:{'line-color':dk?'#e9e4ff':'#ffffff','line-width':['interpolate',['linear'],['zoom'],10,6,16,12],'line-opacity':.95}});
  if(mode==='walk')m.addLayer({id:'route-line',type:'line',source:'route',layout:{'line-cap':'round','line-join':'round'},paint:{'line-color':'#7b5cff','line-width':['interpolate',['linear'],['zoom'],10,3.5,16,7],'line-dasharray':[0,1.6]}});
  else m.addLayer({id:'route-line',type:'line',source:'route',layout:{'line-cap':'round','line-join':'round'},paint:{'line-width':['interpolate',['linear'],['zoom'],10,3.5,16,7],'line-color':'#7b5cff',
    'line-gradient':['interpolate',['linear'],['line-progress'],0,'#ff5f8f',1,'#7b5cff']}})}
routeRedraw=function(){const m=MAPGL;if(!m||!ROUTE||typeof m.isStyleLoaded!=='function'||!m.isStyleLoaded())return;try{
  const full={type:'Feature',geometry:ROUTE.geo,properties:{}};const cs=ROUTE.geo.coordinates;
  if(!m.getSource('route'))m.addSource('route',{type:'geojson',data:full,lineMetrics:true,attribution:'Маршрут: OSRM · FOSSGIS · © OpenStreetMap'});
  if(!m.getLayer('route-line')||m.__rtMode!==ROUTE.mode){rtLayers(m,ROUTE.mode);m.__rtMode=ROUTE.mode}
  cancelAnimationFrame(RT_ANIM);
  // плавное появление: линия «прорисовывается» от начала к концу (0,7 с); при «уменьшении движения» — сразу целиком
  if(RM()||cs.length<3||ROUTE.__shown){m.getSource('route').setData(full);ROUTE.__shown=true}
  else{const t0=performance.now(),D=700;const step=now=>{const k=Math.min(1,(now-t0)/D),e=1-Math.pow(1-k,3),n=Math.max(2,Math.ceil(cs.length*e));
      try{m.getSource('route')&&m.getSource('route').setData({type:'Feature',geometry:{type:'LineString',coordinates:cs.slice(0,n)},properties:{}})}catch(_){}
      if(k<1)RT_ANIM=requestAnimationFrame(step);else ROUTE.__shown=true};RT_ANIM=requestAnimationFrame(step)}}catch(e){}};
window.routeRedraw=routeRedraw;
function rtEnds(){try{RT_DEST&&RT_DEST.remove();RT_START&&RT_START.remove();RT_DEST=RT_START=null;if(!ROUTE)return;
  const cs=ROUTE.geo.coordinates,end=cs[cs.length-1],st=cs[0];
  const dEl=document.createElement('div');dEl.className='lpin rt-dest-w';dEl.style.width='44px';dEl.style.height='56px';
  dEl.innerHTML=brandPin('flag',{extra:'rt-dest',title:ROUTE.title||'Назначение'});dEl.setAttribute('role','img');dEl.setAttribute('aria-label','Назначение'+(ROUTE.title?': '+ROUTE.title:''));
  const sEl=document.createElement('div');sEl.className='rt-start';sEl.setAttribute('role','img');sEl.setAttribute('aria-label','Начало маршрута');
  if(MAPMODE==='gl'&&MAPGL){const dl=dEl.getAttribute('aria-label');RT_DEST=new maplibregl.Marker({element:dEl,anchor:'bottom'}).setLngLat(end).addTo(MAPGL);dEl.setAttribute('aria-label',dl);
    if(ROUTE.manual){RT_START=new maplibregl.Marker({element:sEl,anchor:'center'}).setLngLat(st).addTo(MAPGL);sEl.setAttribute('aria-label','Начало маршрута')}}
  else if(L0&&window.L){RT_DEST=L.marker([end[1],end[0]],{icon:L.divIcon({className:'lpin rt-dest-w',html:dEl.innerHTML,iconSize:[44,56],iconAnchor:[22,56]})}).addTo(L0);
    if(ROUTE.manual)RT_START=L.marker([st[1],st[0]],{icon:L.divIcon({className:'rt-start',html:'',iconSize:[18,18],iconAnchor:[9,9]})}).addTo(L0)}}catch(e){}}
const vBrRtClear=routeClear;routeClear=function(){cancelAnimationFrame(RT_ANIM);vBrRtClear.apply(this,arguments);try{RT_DEST&&RT_DEST.remove();RT_START&&RT_START.remove()}catch(e){}RT_DEST=RT_START=null;try{if(MAPGL)MAPGL.__rtMode=null}catch(e){}};window.routeClear=routeClear;
window.__rtEnds=rtEnds;
window.__syncChurches=()=>syncChurches();   // для теста двойных меток церквей (stage34)
