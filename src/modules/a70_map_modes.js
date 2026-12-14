/* ==== Три режима карты — ТЗ «Карта нового поколения», этапы 3–4 (04.12.2026). Заменяет «Сравнение карт» (02.12.2026) ====
   «Карта»     — быстрая 2D: MapLibre 4.7.1, как раньше, без наклона. Так открывается приложение по умолчанию.
   «3D-город»  — MapLibre 6.20: объёмные здания с настоящей высотой из OpenStreetMap (render_height в плитках OpenFreeMap),
                 рельеф (AWS Terrain Tiles, если телефон потянет), небо и дымка у горизонта, наклон и вращение.
                 Фотореалистичных зданий нет: только объёмы из открытых данных.
   «Глобус»    — MapLibre 6.20, проекция globe и атмосфера; при приближении глобус сам переходит в подробную карту.
   6.20 загружается лениво — только когда выбран 3D-город или глобус (или он был выбран в прошлый раз). Старая карта
   удаляется (WebGL освобождается), камера, метки, GPS и маршрут сохраняются. Сбой 6.20 → обычная карта без перезагрузки. */
// 12.12.2026: 6.20 отдаётся со своего сервера (vendor), а не с unpkg — без стороннего CDN во время работы.
// 6.20 содержит исправление GHSA-jrc7-96c5-q579 (XSS через атрибуцию; исправлено в 6.4.1).
const MX_V='6.20.0',MX_BASE=new URL('vendor/maplibre-gl-'+MX_V+'/',document.baseURI).href;   // import() требует полный адрес или ./
// Обычная 2D-карта на 6.20 (подготовка обновления, решение Антона 12.12.2026): включается ?map=v6 или store mapFlatV6.
// По умолчанию выключено до проверки на настоящем телефоне; ?map=v4 — назад.
try{const u=new URL(location.href),q=u.searchParams.get('map');if(q==='v6'||q==='v4'){store.set('mapFlatV6',q==='v6');u.searchParams.delete('map');history.replaceState(history.state,'',u.pathname+(u.search||'')+u.hash)}}catch(e){}
const mxFlatV6=()=>store.get('mapFlatV6',false)===true;
const MX={engine:(window.maplibregl&&maplibregl.getVersion&&maplibregl.getVersion())||'4.7.1',mode:'flat',why:'',busy:false,mod:null,v4:window.maplibregl,t0:performance.now()};
const MX_MODES=[['flat','Карта','Быстрая, вид сверху'],['city','3D-город','Объёмные здания и рельеф'],['globe','Глобус','Вся Земля, вращай пальцем']];
const mxSaved=()=>{const m=store.get('mapMode','flat');return MX_MODES.some(x=>x[0]===m)?m:'flat'};
const mxV6=()=>/^6\./.test(MX.engine);
const mxRM=()=>matchMedia('(prefers-reduced-motion: reduce)').matches;
function mxStat(k,ms){const s=store.get('mapStats',{});s[k]=Math.round(ms);s[k+'_at']=Date.now();store.set('mapStats',s)}
function mxGL2(){try{return !!document.createElement('canvas').getContext('webgl2')}catch(e){return false}}
async function mxLoad(){if(MX.mod)return MX.mod;if(!mxGL2())throw new Error('на устройстве нет WebGL2');
  const mod=await Promise.race([import(MX_BASE+'maplibre-gl.mjs'),new Promise((_,no)=>setTimeout(()=>no(new Error('библиотека не загрузилась за 15 с')),15000))]);
  if(!mod||typeof mod.Map!=='function')throw new Error('библиотека не распознана');
  if(!document.querySelector('link[data-mapx]')){const l=document.createElement('link');l.rel='stylesheet';l.href=MX_BASE+'maplibre-gl.css';l.dataset.mapx='1';
    // сразу после стилей 4.7.1 и ДО стилей приложения: иначе .maplibregl-map{position:relative} перебивает .map{position:absolute;inset:0} — высота карты 0 (02.12.2026)
    const v4=document.querySelector('link[rel=stylesheet][href*="maplibre-gl@"]'),first=document.head.querySelector('link[rel=stylesheet],style');
    if(v4)v4.after(l);else if(first)first.before(l);else document.head.appendChild(l)}
  return MX.mod=mod}
function mxRehook(){const m=MAPGL;if(!m)return;
  // слои других модулей, которые вешаются при запуске: рельеф + маршрут (style.load), каталог церквей (moveend)
  m.on('style.load',()=>{try{applyTerrain();routeRedraw()}catch(e){}});
  if(typeof catLoad==='function')m.on('moveend',catLoad)}
// пересоздать карту на другом движке, сохранив камеру; ждём настоящей загрузки, иначе — назад
function mxSwap(mod){return new Promise((ok,no)=>{const old=MAPGL,cam=old?{center:old.getCenter(),zoom:old.getZoom(),bearing:old.getBearing(),pitch:old.getPitch()}:null;
  window.__mxBusy=true;if(old){try{old.remove()}catch(e){}MAPGL=null}MK=[];try{catClear()}catch(e){}$('#map').innerHTML='';   // метки и кэш каталога — заново на новой карте
  window.maplibregl=mod;MX.engine=(mod.getVersion&&mod.getVersion())||MX_V;const t0=performance.now();
  try{useGL();if(cam)MAPGL.jumpTo(cam);mxRehook()}catch(e){window.__mxBusy=false;return no(e)}
  let done=false;MAPGL.once('load',()=>{done=true;window.__mxBusy=false;mxStat(mxV6()?'v6':'v4',performance.now()-t0);try{drawPins()}catch(e){}try{window.__rtEnds&&ROUTE&&__rtEnds()}catch(e){}ok()});
  setTimeout(()=>{if(!done){window.__mxBusy=false;no(new Error('карта не загрузилась за 12 с'))}},12000)})}
function mxBack(why){MX.why=why;store.set('mapExpFail',{why,at:Date.now()});store.set('mapMode','flat');
  const v4=MX.v4;if(v4&&MAPGL&&window.maplibregl!==v4)mxSwap(v4).then(()=>mxApply('flat',false)).catch(()=>{try{useLeaflet()}catch(e){}});else mxApply('flat',false);
  toast('3D-город и глобус сейчас не загрузились ('+why+'). Показываю обычную карту');mxPaint()}
/* --- оформление режима на уже загруженной карте --- */
function mxCity(m){try{const dk=store.get('theme','light')==='dark';const L=m.getStyle().layers||[];
  L.filter(l=>l.type==='fill-extrusion').forEach(l=>{
    // высота — из данных OpenStreetMap (render_height); цвет светлеет с высотой — объём читается без «пластика»
    m.setPaintProperty(l.id,'fill-extrusion-color',['interpolate',['linear'],['coalesce',['get','render_height'],9],0,dk?'#2a303c':'#e7e1d6',25,dk?'#3a4152':'#ddd5e6',80,dk?'#4c5470':'#cfc6ea']);
    m.setPaintProperty(l.id,'fill-extrusion-opacity',.94);try{m.setPaintProperty(l.id,'fill-extrusion-vertical-gradient',true)}catch(e){}});
  if(m.setLight)m.setLight({anchor:'viewport',color:'#ffffff',intensity:.45,position:[1.4,200,35]})}catch(e){}}
function mxSky(m,mode){if(!m.setSky)return;const dk=store.get('theme','light')==='dark';try{
  if(mode==='globe')m.setSky({'atmosphere-blend':['interpolate',['linear'],['zoom'],0,1,5,1,7,0],'sky-color':dk?'#0b1430':'#7fb3ff','horizon-color':dk?'#24345e':'#cfe3ff','fog-color':dk?'#161b22':'#f3efe8','sky-horizon-blend':.5,'horizon-fog-blend':.5,'fog-ground-blend':.6});
  else if(mode==='city')m.setSky({'sky-color':dk?'#0b1020':'#a9d2ff','horizon-color':dk?'#2a3550':'#f6efe4','fog-color':dk?'#161b22':'#f3efe8','sky-horizon-blend':.7,'horizon-fog-blend':.6,'fog-ground-blend':.35,'atmosphere-blend':0});
  else m.setSky({'atmosphere-blend':0,'sky-horizon-blend':0,'horizon-fog-blend':0,'fog-ground-blend':1})}catch(e){}}
function mxApply(mode,fly=true){const m=MAPGL;MX.mode=mode;$('#map').dataset.mode=mode;document.body.dataset.mapMode=mode;
  map3d=mode==='city';store.set('map3d',map3d);mxPaint();if(!m)return;
  try{if(m.setProjection)m.setProjection({type:mode==='globe'&&mxV6()?'globe':'mercator'})}catch(e){}
  mxSky(m,mode);if(mode==='city')mxCity(m);
  // объёмные здания — только в 3D-городе (напрямую: сразу после смены проекции стиль ещё «не готов», и add3d() пропускал шаг)
  try{(m.getStyle().layers||[]).filter(l=>l.type==='fill-extrusion').forEach(l=>m.setLayoutProperty(l.id,'visibility',mode==='city'?'visible':'none'))}catch(e){}
  try{add3d();applyTerrain()}catch(e){}
  const d=fly&&!mxRM()?1600:0,z=m.getZoom();
  if(mode==='flat')m.easeTo({pitch:0,bearing:0,duration:d});
  else if(mode==='city')m.easeTo({pitch:60,bearing:-20,zoom:Math.max(z,15.6),duration:d?2000:0,essential:true});
  else{// вся Земля на экране: диаметр шара в MapLibre 6.20 ≈ 214·2^zoom px (замер) → ~78 % меньшей стороны экрана
    const c=m.getContainer(),side=Math.min(c.clientWidth||390,(c.clientHeight||700)-180),zg=Math.max(0,Math.log2(side*.78/214));
    m.easeTo({pitch:0,bearing:0,zoom:Math.min(z,zg),duration:d?2200:0,essential:true})}}
// при смене стиля (тема) — заново небо, проекция и здания
function mxStyleHook(){const m=MAPGL;if(!m||m.__mxHooked)return;m.__mxHooked=true;m.on('style.load',()=>{if(MAPGL!==m)return;try{if(m.setProjection)m.setProjection({type:MX.mode==='globe'&&mxV6()?'globe':'mercator'})}catch(e){}mxSky(m,MX.mode);if(MX.mode==='city')mxCity(m)})}
async function mxSet(mode,{start=false}={}){if(MX.busy)return;if(MAPMODE!=='gl'){if(mode!=='flat')toast('3D-город и глобус не работают на этом устройстве — нужна WebGL-карта');return}
  store.set('mapMode',mode);mxMenu(false);
  if(mode!=='flat'&&!mxV6()){MX.busy=true;mxPaint();const t0=performance.now();
    try{const mod=await mxLoad();await mxSwap(mod);mxStyleHook();store.set('mapExpFail',null)}
    catch(e){MX.busy=false;return mxBack(String(e&&e.message||e).slice(0,60))}
    MX.busy=false;mxStat('v6_full',performance.now()-t0)}
  mxStyleHook();mxApply(mode,!start);
  if(!start)toast(mode==='city'?'3D-город: двумя пальцами наклоняй и вращай карту':mode==='globe'?'Глобус: вращай Землю пальцем, приближай к городу':'Обычная карта')}
/* --- кнопка режима и меню --- */
const MX_IC={flat:'<path d="M3.5 6.5 9 4l6 2.5L20.5 4v13.5L15 20l-6-2.5L3.5 20z"/><path d="M9 4v13.5M15 6.5V20"/>',
  city:'<path d="M3 21h18"/><path d="M5 21V10l5-3v14"/><path d="M10 21V4l6 3v14"/><path d="M16 21v-9l3 1.5V21"/>',
  globe:'<circle cx="12" cy="12" r="8.6"/><path d="M3.4 12h17.2M12 3.4c2.4 2.4 3.6 5.3 3.6 8.6s-1.2 6.2-3.6 8.6c-2.4-2.4-3.6-5.3-3.6-8.6S9.6 5.8 12 3.4z"/>'};
const mxIcon=k=>`<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${MX_IC[k]}</svg>`;
function mxPaint(){const b=$('#map3d');if(!b)return;const cur=MX_MODES.find(x=>x[0]===MX.mode)||MX_MODES[0];
  b.innerHTML=MX.busy?'<span class="mx-spin" aria-hidden="true"></span>':mxIcon(cur[0]);b.classList.toggle('busy',MX.busy);
  b.setAttribute('aria-label','Вид карты: '+cur[1]+(MX.busy?' — загружаю…':'')+'. Нажми, чтобы выбрать');b.setAttribute('aria-haspopup','menu');b.title=cur[1]}
paint3d=mxPaint;window.paint3d=paint3d;
function mxMenu(open){let mn=$('#mxmenu');const b=$('#map3d');if(open===false||(open==null&&mn)){if(mn)mn.remove();b&&b.setAttribute('aria-expanded','false');return}
  mn=document.createElement('div');mn.id='mxmenu';mn.className='glass';mn.setAttribute('role','menu');mn.setAttribute('aria-label','Вид карты');
  mn.innerHTML=MX_MODES.map(([k,t,s])=>`<button type="button" role="menuitemradio" aria-checked="${MX.mode===k}" data-mx="${k}" class="${MX.mode===k?'on':''}">${mxIcon(k)}<span><b>${t}</b><small>${s}</small></span></button>`).join('');
  $('#ph').appendChild(mn);b&&b.setAttribute('aria-expanded','true');
  mn.querySelectorAll('[data-mx]').forEach(x=>x.onclick=e=>{e.stopPropagation();mxSet(x.dataset.mx)});
  const f=mn.querySelector('.on')||mn.querySelector('button');try{f.focus({preventScroll:true})}catch(e){}}
document.addEventListener('click',e=>{if($('#mxmenu')&&!e.target.closest('#mxmenu,#map3d'))mxMenu(false)});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&$('#mxmenu')){mxMenu(false);$('#map3d')&&$('#map3d').focus()}});
(()=>{const b=$('#map3d');if(b)b.onclick=e=>{e.stopPropagation();if(MAPMODE!=='gl')return toast('3D-город и глобус не загрузились на этом устройстве. Открой приложение в Safari или Chrome по ссылке');mxMenu()}})();
/* --- запуск: первая карта всегда быстрая 4.7.1; если в прошлый раз выбран 3D-город или глобус — подгружаем 6.20 после первого экрана --- */
(function mxStart(){const want=mxSaved();MX.mode='flat';
  if(MAPGL&&MAPMODE==='gl'){const t0=MX.t0;try{if(MAPGL.loaded())mxStat('v4',performance.now()-t0);else MAPGL.once('load',()=>mxStat('v4',performance.now()-t0))}catch(e){}}
  if(want==='flat'&&mxFlatV6()){MX.mode='flat';mxPaint();   // 2D на 6.20: после первого экрана, сбой → прежняя 4.7.1
    const go=()=>setTimeout(async()=>{if(MX.busy||mxV6())return;MX.busy=true;const t0=performance.now();
      try{const mod=await mxLoad();await mxSwap(mod);mxStyleHook();MX.busy=false;mxApply('flat',false);mxStat('v6_flat',performance.now()-t0)}
      catch(e){MX.busy=false;mxBack(String(e&&e.message||e).slice(0,60))}},300);
    if(MAPGL&&MAPGL.loaded&&MAPGL.loaded())go();else if(MAPGL)MAPGL.once('load',go);return}
  if(want==='flat'){mxPaint();const go=()=>{if(MAPGL)mxApply('flat',false)};if(MAPGL&&MAPGL.loaded&&MAPGL.loaded())go();else if(MAPGL)MAPGL.once('load',go);return}
  MX.mode=want;mxPaint();const go=()=>setTimeout(()=>mxSet(want,{start:true}),300);if(MAPGL&&MAPGL.loaded&&MAPGL.loaded())go();else if(MAPGL)MAPGL.once('load',go)})();
window.__mapx={flatV6:mxFlatV6,state:()=>({engine:MX.engine,mode:MX.mode,busy:MX.busy,why:MX.why,saved:mxSaved(),stats:store.get('mapStats',{}),fail:store.get('mapExpFail',null),
  projection:(()=>{try{const p=MAPGL&&MAPGL.getProjection&&MAPGL.getProjection();return p&&p.type||'mercator'}catch(e){return 'mercator'}})()}),set:(m)=>mxSet(m),apply:mxApply};
