/* ==== Карта: международный поиск (наш каталог церквей + Photon, Nominatim по Enter), 3D-рельеф, маршрут на карте ====
   Бесплатные сервисы и их правила: Photon — «разумный объём» (debounce, минимум 3 символа, не чаще 1 запроса/с, кэш);
   Nominatim — только по нажатию «Искать» / Enter, не чаще 1 запроса/с, кэш; маршрут — FOSSGIS OSRM, не чаще 1 запроса/с, кэш;
   рельеф — AWS Terrain Tiles (Terrarium, Mapzen/Tilezen, с атрибуцией). Ключей и оплаты нет. */
const GEO={
  cache:new Map(),
  key:(k)=>'geo_'+k,
  get(k){if(this.cache.has(k))return this.cache.get(k);const all=store.get('geoCache',{});const v=all[k];if(v&&Date.now()-v.t<7*864e5){this.cache.set(k,v.d);return v.d}return null},
  put(k,d){this.cache.set(k,d);const all=store.get('geoCache',{});all[k]={t:Date.now(),d};const ks=Object.keys(all);if(ks.length>150)ks.sort((a,b)=>all[a].t-all[b].t).slice(0,ks.length-150).forEach(x=>delete all[x]);store.set('geoCache',all)},
  last:{photon:0,nomi:0,osrm:0},
  q:{},
  // очередь: одновременные запросы к одному сервису (подсказка + запрос без привязки) идут строго по одному в секунду
  slot(svc){return osmSlot(svc)}}   // общая очередь с osmFetch (app.js);
const GLANG=()=>(store.get('lang','ru')||'ru');
const PH_LANG=()=>{const l=GLANG();return ['de','en','fr'].includes(l)?l:'default'};
function srchCenter(){try{if(MAPGL){const c=MAPGL.getCenter();return [c.lat,c.lng]}if(L0){const c=L0.getCenter();return [c.lat,c.lng]}}catch(e){}return [54.33,10.14]}
const normQ=q=>q.trim().toLowerCase().replace(/ё/g,'е').replace(/\s+/g,' ');

// --- источники
async function srchCatalog(q){const k='cat|'+normQ(q);const c=GEO.get(k);if(c)return c;
  const pat='*'+q.trim().replace(/[*,()]/g,' ').replace(/\s+/g,'*')+'*';
  const r=await cloud('church_catalog?select=id,name,denomination,lat,lng,street,housenumber,city&dup_of=is.null&or=(name.ilike.'+encodeURIComponent(pat)+',city.ilike.'+encodeURIComponent(pat)+')&limit=6');
  const out=(r||[]).map(x=>({kind:'church',id:x.id,name:x.name||'Церковь',sub:[x.denomination&&((typeof DEN_RU!=='undefined'&&DEN_RU[x.denomination])||x.denomination),[x.street,x.housenumber].filter(Boolean).join(' '),x.city].filter(Boolean).join(' · '),lat:x.lat,lng:x.lng}));
  if(r)GEO.put(k,out);return out}
const PH_TYPE={city:'Город',town:'Город',village:'Посёлок',hamlet:'Посёлок',district:'Район',locality:'Район',suburb:'Район',county:'Округ',state:'Регион',country:'Страна',street:'Улица',house:'Адрес',other:'Место'};
function phItem(f){const p=f.properties||{},[lng,lat]=f.geometry.coordinates;const church=p.osm_key==='amenity'&&p.osm_value==='place_of_worship';
  const line=[p.type==='house'||p.housenumber?[p.street,p.housenumber].filter(Boolean).join(' '):(p.type!=='street'?p.street:''),p.district||p.locality,p.city&&p.city!==p.name?p.city:'',p.state&&p.type!=='state'?p.state:'',p.country&&p.type!=='country'?p.country:''].filter(Boolean);
  return{kind:church?'osmchurch':'place',name:p.name||[p.street,p.housenumber].filter(Boolean).join(' ')||'Место',sub:(church?'Церковь (OpenStreetMap)':PH_TYPE[p.type]||'Место')+(line.length?' · '+line.join(', '):''),lat,lng,ext:p.extent||null,type:p.type,osm:p.osm_type&&p.osm_id?p.osm_type+p.osm_id:null,pc:p.postcode||null}}
/* Photon. Почему раньше на iPhone не находились штаты и адреса: запрос шёл с сильной привязкой к центру карты
   (location_bias_scale=0.3 при zoom по умолчанию 16 — у Photon чем меньше это число, тем сильнее важна близость),
   поэтому «Schleswig-Holstein» или «California» уступали ближайшим улицам и кафе с таким названием, а пустой ответ
   кэшировался на 7 дней. Теперь: мягкая привязка (радиус по масштабу карты), отдельный запрос без привязки для названий
   стран/земель/городов, ранжирование по точному совпадению и типу, пустые и ошибочные ответы не кэшируются. */
const PH_ERR={at:0};
const hasNum=q=>/\d/.test(q);
const PC_RE=/(^|\s)(\d{4,6})(?=\s|,|$)/;
async function phFetch(q,biased){const [la,ln]=srchCenter();let z=10;try{z=Math.round((MAPGL&&MAPGL.getZoom)?MAPGL.getZoom():(L0?L0.getZoom():10))}catch(e){}
  z=Math.max(4,Math.min(12,z||10));const k='ph2|'+PH_LANG()+'|'+normQ(q)+'|'+(biased?la.toFixed(0)+','+ln.toFixed(0)+'|'+z:'world');const c=GEO.get(k);if(c)return c;
  const u='https://photon.komoot.io/api/?q='+encodeURIComponent(q.trim().replace(/\s+/g,' '))+'&limit='+(biased?8:6)+'&lang='+PH_LANG()+(biased?`&lat=${la.toFixed(1)}&lon=${ln.toFixed(1)}&zoom=${z}&location_bias_scale=0.6`:'');
  let r;try{r=await osmFetch(u,6000)}catch(e){PH_ERR.at=Date.now();throw e}
  if(!r.ok){PH_ERR.at=Date.now();throw new Error('photon '+r.status)}
  const j=await r.json();const out=(j.features||[]).filter(f=>f&&f.geometry&&f.geometry.coordinates).map(phItem);if(out.length)GEO.put(k,out);return out}
const PH_RANK={country:4,state:3.6,city:3,town:2.6,county:2.2,village:1.6,hamlet:1.2,district:1.2,suburb:1.2,locality:1.1,street:.6,house:.6,other:.4};
function phRank(q,list){const nq=normQ(q).replace(/[-,]/g,' ').replace(/\s+/g,' '),num=hasNum(q),pc=(q.match(PC_RE)||[])[2];const seen=new Set();
  return list.filter(it=>{const key=it.osm||(it.name+'|'+it.lat.toFixed(3)+','+it.lng.toFixed(3));if(seen.has(key))return false;seen.add(key);return true})
   .map((it,i)=>{const nn=normQ(it.name||'').replace(/[-,]/g,' ').replace(/\s+/g,' ');let sc=(PH_RANK[it.type]||.4)-i*.05;
     if(nn===nq)sc+=6;else if(nn.startsWith(nq)||nq.startsWith(nn+' '))sc+=3;else if(nn.includes(nq))sc+=1.5;
     if(num){if(it.type==='house')sc+=5;if(it.type==='street')sc+=2;if(pc&&it.pc===pc)sc+=4;if(pc&&String(it.name).trim()===pc)sc+=9}   // «24105 Kiel» → сам индекс выше зданий
     else if(it.type==='house'||it.type==='other')sc-=4.5;   // «Kyiv»: кафе и дома с таким названием ниже самого города (проверено на Photon 01.12.2026)
     // «сильное» совпадение: город/земля/страна с тем же названием — такой результат показываем выше церквей каталога
     it._strong=nn===nq&&/^(country|state|city|town|county)$/.test(it.type);
     return[sc,it]}).sort((a,b)=>b[0]-a[0]).map(x=>x[1])}
async function srchPhoton(q,onMore){const tq=(typeof exoQ==='function'&&exoQ(q))||q;   // «Штутгарт» → Stuttgart (Photon не знает русских названий)
  const regionish=!hasNum(tq)&&tq.trim().length>=4;
  const mark=l=>{l.weak=hasCyr(q)&&tq===q&&!l.some(x=>x._strong||normQ(x.name||'').startsWith(normQ(q)));l.tq=tq;return l};
  const a=await phFetch(tq,true);let list=mark(phRank(tq,a));
  if(regionish&&onMore){phFetch(tq,false).then(b=>{if(b&&b.length)onMore(mark(phRank(tq,[...a,...b])))}).catch(()=>{})}
  return list}
async function srchNominatim(q){const k='nm|'+GLANG()+'|'+normQ(q);const c=GEO.get(k);if(c)return c;
  try{const r=await osmFetch('https://nominatim.openstreetmap.org/search?format=jsonv2&limit=6&addressdetails=1&accept-language='+GLANG()+',en&q='+encodeURIComponent(q.trim()));if(!r.ok)return [];const j=await r.json();
    const out=j.map(x=>({kind:x.category==='amenity'&&x.type==='place_of_worship'?'osmchurch':'place',name:(x.name||x.display_name.split(',')[0]),sub:x.display_name.split(',').slice(1,4).join(',').trim(),lat:+x.lat,lng:+x.lon,ext:x.boundingbox?[+x.boundingbox[2],+x.boundingbox[1],+x.boundingbox[3],+x.boundingbox[0]]:null,type:x.addresstype||x.type}));if(out.length)GEO.put(k,out);return out}catch(e){return []}}

// --- перелёт к найденному
function goPlace(it){const z=it.type==='country'?5:it.type==='state'?7:['city','town','county'].includes(it.type)?11:['village','district','suburb','locality'].includes(it.type)?13:it.type==='street'?15:17;
  try{if(MAPGL&&it.ext&&it.ext.length===4&&['country','state','city','town','county','district','village'].includes(it.type)){MAPGL.fitBounds([[it.ext[0],it.ext[3]],[it.ext[2],it.ext[1]]],{padding:60,duration:1600,maxZoom:15});return}}catch(e){}
  try{flyCine(it.lat,it.lng,z)}catch(e){mapGo(it.lat,it.lng,z)}
  if(it.kind==='place'||it.kind==='osmchurch'){try{if(window._srchMark)window._srchMark.remove();window._srchMark=mkPin([it.lat,it.lng],'<div class="srch-pin" aria-hidden="true"></div>',30)}catch(e){}}}

// --- поле поиска (заменяет прежние обработчики, поиск собраний сохранён)
(function(){const old=$('#msearch'),box=$('#sres');if(!old||!box)return;const inp=old.cloneNode(true);old.replaceWith(inp);
  const norm=t=>String(t||'').toLowerCase().replace(/ё/g,'е');let seq=0,tm=null,lastQ='';
  const row=(it,i)=>`<button data-sr="${i}"${it.kind==='meet'&&it.m?` data-mid="${esc(String(it.m.id))}"`:''}><span class="ic">${it.kind==='meet'?svg(it.m.type):it.kind==='church'||it.kind==='osmchurch'?(window.icn?icn('church',18):'⛪'):(window.icn?icn('pin',18):'📍')}</span><span class="grow"><b>${esc(it.name)}</b><br><span class="small">${esc(it.sub||'')}</span></span></button>`;
  let items=[];
  const render=(meetsR,cat,places,loading,more,note,exact)=>{const top=places.filter(p=>p._strong).slice(0,2),rest=places.filter(p=>!top.includes(p));
    items=[...meetsR,...top,...cat,...rest];if(!inp.value.trim()){box.hidden=true;return}box.hidden=false;
    const sec=(t,arr,off)=>arr.length?`<p class="sr-h">${t}</p>`+arr.map((it,i)=>row(it,i+off)).join(''):'';
    const exactBtn=exact?`<button class="sr-more" data-more="1"><span class="ic">${window.icn?icn('pin',18):'📍'}</span><span class="grow"><b>${/\d/.test(inp.value)?'Найти точный адрес':'Найти точно'}</b><br><span class="small">${esc(inp.value.trim())}</span></span></button>`:'';
    box.innerHTML=exactBtn+sec('Собрания',meetsR,0)+sec('Места',top,meetsR.length)+sec('Церкви из каталога',cat,meetsR.length+top.length)+sec(top.length?'Ещё места':'Места по всему миру',rest,meetsR.length+top.length+cat.length)+
      (loading?'<p class="small sr-load">Ищу по всему миру…</p>':'')+(note?`<p class="small sr-load">${note}</p>`:'')+(!items.length&&!loading&&!note&&!exact?`<p class="small" style="padding:10px;margin:0">Ничего не нашли. Нажми «Искать везде» или попробуй другое написание.</p>`:'')+
      (more&&!exact?`<button class="sr-more" data-more="1"><span class="ic">${window.icn?icn('search',18):'🔎'}</span><span class="grow"><b>Искать везде</b><br><span class="small">Подробный поиск адреса на любом языке</span></span></button>`:'')+
      '<p class="sr-attr">Поиск: © OpenStreetMap · Photon · Nominatim</p>'};
  const run=async(deep)=>{const q=inp.value.trim(),my=++seq;if(!q){box.hidden=true;return}
    const nq=norm(q);const meetsR=meets.filter(m=>!m.tut&&norm(m.t+' '+m.area+' '+TYPES[m.type]+' '+m.host+' '+m.time).includes(nq)).slice(0,4).map(m=>({kind:'meet',m,name:m.t,sub:`${m.area||''} · ${m.st==='live'?'Идёт сейчас':m.st==='soon'?'Скоро':'Прошло'} · ${m.time||''}`}));
    if(q.length<3){render(meetsR,[],[],false,false);return}
    render(meetsR,[],[],true,false);
    const catP=srchCatalog(q).catch(()=>[]);
    if(deep){const [cat,nm]=await Promise.all([catP,srchNominatim(q)]);if(my!==seq)return;
      render(meetsR,cat,nm.slice(0,6),false,false,nm.length?'':'Точный поиск ничего не нашёл. Проверь написание или добавь город.');return}
    let phErr=false,places=[];
    const more=list=>{if(my!==seq)return;places=list;draw()};
    let cat=[];const draw=()=>{const num=hasNum(q);const hn=(q.match(/(?:^|\s)(\d+[a-zA-Z]?)(?=\s|,|$)/)||[])[1];
      const exact=(num&&!places.some(p=>p.type==='house'&&(!hn||String(p.name).includes(hn))))||!!places.weak;   // кириллица без перевода и без совпадений → точный поиск (Nominatim понимает русские названия)
      render(meetsR,cat,places.slice(0,6),false,phErr||!places.length,phErr?'Подсказки по миру сейчас недоступны. Нажми «Искать везде» — поиск пойдёт через другой бесплатный сервис.':'',exact)};
    try{const r=await Promise.all([catP,srchPhoton(q,more)]);cat=r[0];places=r[1]}catch(e){phErr=true;cat=await catP}
    if(my!==seq)return;draw()};
  inp.addEventListener('input',()=>{clearTimeout(tm);const q=inp.value.trim();if(q===lastQ)return;lastQ=q;if(q.length<3)return run(false);tm=setTimeout(()=>run(false),450)});
  inp.addEventListener('focus',()=>{if(inp.value.trim())run(false)});
  box.addEventListener('click',e=>{const mo=e.target.closest('[data-more]');if(mo){e.stopPropagation();return run(true)}const b=e.target.closest('[data-sr]');if(!b)return;const it=items[+b.dataset.sr];if(!it)return;box.hidden=true;inp.blur();
    if(it.kind==='meet'){try{if(L0)L0.setView(ll(it.m),15)}catch(e){}openMeet(it.m.id)}
    else if(it.kind==='church'){goPlace({...it,type:'house'});setTimeout(()=>{try{openCatChurch(it.id)}catch(e){}},900)}
    else goPlace(it)});
  document.addEventListener('click',e=>{if(!e.target.closest('.search')&&!e.target.closest('#sres'))box.hidden=true});
  inp.addEventListener('keydown',e=>{if(e.key==='Escape'){inp.value='';box.hidden=true;inp.blur()}if(e.key==='Enter'){e.preventDefault();clearTimeout(tm);run(true)}});
  window.__mapSearch={run,items:()=>items}})();

// --- 3D-рельеф: только в режиме 3D и только на телефонах, которые его потянут
const TERRAIN_OK=(()=>{const apple=/iPhone|iPad|Macintosh/.test(navigator.userAgent),mem=navigator.deviceMemory,cores=navigator.hardwareConcurrency,reduce=matchMedia('(prefers-reduced-motion: reduce)').matches;
  if(reduce)return false;if(mem!=null&&mem<4)return false;if(!apple&&cores&&cores<4)return false;return true})();
function applyTerrain(){const m=MAPGL;if(!m||typeof m.isStyleLoaded!=='function'||!m.isStyleLoaded()||typeof m.setTerrain!=='function')return;try{
  const on=!!(map3d&&TERRAIN_OK&&store.get('terrain',true));
  if(on&&!m.getSource('dem'))m.addSource('dem',{type:'raster-dem',tiles:['https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png'],encoding:'terrarium',tileSize:256,maxzoom:13,
    attribution:'<a href="https://github.com/tilezen/joerd/blob/master/docs/attribution.md" target="_blank" rel="noopener">Рельеф: Mapzen/Tilezen, AWS Terrain Tiles</a>'});
  if(on&&!m.getLayer('hills')){const first=(m.getStyle().layers||[]).find(l=>l.type==='symbol'||l.type==='fill-extrusion');
    m.addLayer({id:'hills',type:'hillshade',source:'dem',maxzoom:16,paint:{'hillshade-exaggeration':.25,'hillshade-shadow-color':'rgba(60,50,80,.35)','hillshade-highlight-color':'rgba(255,245,225,.3)','hillshade-illumination-anchor':'map'}},first&&first.id)}
  if(m.getLayer('hills'))m.setLayoutProperty('hills','visibility',on?'visible':'none');
  m.setTerrain(on?{source:'dem',exaggeration:1.25}:null)}catch(e){}}
window.applyTerrain=applyTerrain;
(()=>{const hook=()=>{if(!MAPGL)return setTimeout(hook,500);MAPGL.on('style.load',()=>{applyTerrain();routeRedraw()});if(typeof MAPGL.isStyleLoaded==='function'&&MAPGL.isStyleLoaded())applyTerrain()};hook();
  const b=$('#map3d');if(b)b.addEventListener('click',()=>setTimeout(applyTerrain,30))})();

// --- маршрут на карте (FOSSGIS OSRM), навигация — по-прежнему в Картах телефона
let ROUTE=null, routeRequest=0;
async function osrm(from,to,mode){const prof=mode==='walk'?'routed-foot/route/v1/foot':'routed-car/route/v1/driving';
  const r4=v=>(+v).toFixed(4);const k=`rt|${mode}|${r4(from[0])},${r4(from[1])}|${r4(to[0])},${r4(to[1])}`;const c=GEO.get(k);if(c)return c;
  const u=`https://routing.openstreetmap.de/${prof}/${r4(from[1])},${r4(from[0])};${r4(to[1])},${r4(to[0])}?overview=full&geometries=geojson&alternatives=false&steps=false`;
  const r=await osmFetch(u,12000);if(!r.ok)throw new Error('route '+r.status);const j=await r.json();const rt=j.routes&&j.routes[0];if(!rt)throw new Error('no route');
  const out={geo:rt.geometry,dist:rt.distance,dur:rt.duration};GEO.put(k,out);return out}
window.__osrm=osrm;   // для проверки тайм-аута маршрута в тестах
window.__mapgl=()=>MAPGL;   // для теста маршрута (stage33): линия рисуется на настоящей карте
function routeRedraw(){const m=MAPGL;if(!m||!ROUTE||typeof m.isStyleLoaded!=='function'||!m.isStyleLoaded())return;try{const data={type:'Feature',geometry:ROUTE.geo,properties:{}};
  if(m.getSource('route'))m.getSource('route').setData(data);else{m.addSource('route',{type:'geojson',data,attribution:'Маршрут: OSRM · FOSSGIS · © OpenStreetMap'});
    m.addLayer({id:'route-case',type:'line',source:'route',layout:{'line-cap':'round','line-join':'round'},paint:{'line-color':'#ffffff','line-width':9,'line-opacity':.9}});
    m.addLayer({id:'route-line',type:'line',source:'route',layout:{'line-cap':'round','line-join':'round'},paint:{'line-color':ROUTE.mode==='walk'?'#22a565':'#2f6fe4','line-width':5,'line-dasharray':ROUTE.mode==='walk'?[0.1,1.6]:[1]}})}
  m.setPaintProperty('route-line','line-color',ROUTE.mode==='walk'?'#22a565':'#2f6fe4');m.setPaintProperty('route-line','line-dasharray',ROUTE.mode==='walk'?[0.1,1.6]:[1])}catch(e){}}
function routeClear(){routeRequest++;ROUTE=null;try{const m=MAPGL;if(m){['route-line','route-case'].forEach(l=>m.getLayer(l)&&m.removeLayer(l));if(m.getSource('route'))m.removeSource('route')}}catch(e){}$('#rtbar')?.remove()}
window.routeClear=routeClear;
/* «Маршрут» строится на НАШЕЙ карте (просьба Антона 03.12.2026): карточка закрывается, линия пути (OSRM),
   расстояние и время. Без геопозиции или при ошибке сервиса — сообщение внутри «Собрания», никаких переходов
   в Google/Apple Карты. Тест полного пути: test/stage33_route.py (обычный и 3D-режим). */
let RT_LEAF=null;
function rtMsg(near,text,retry){document.querySelectorAll('.rt-err').forEach(e=>e.remove());
  const p=document.createElement('div');p.className='rt-err';p.setAttribute('role','alert');
  p.innerHTML=`<span class="grow">${esc(text)}</span>${retry?'<button class="btn soft" type="button">Повторить</button>':''}`;
  if(retry)p.querySelector('button').onclick=()=>{const b=p.querySelector('button');p.remove();retry(near&&near.isConnected?near:null)};
  const sh=$('#sheet');if(near&&near.isConnected&&sh&&sh.contains(near))(near.closest('.trip')||near).after(p);
  else{p.classList.add('float');document.body.appendChild(p);setTimeout(()=>p.remove(),12000)}
  return p}
const rtKm=d=>d>=1000?(d/1000).toFixed(d<10000?1:0).replace('.',',')+' км':Math.max(10,Math.round(d/10)*10)+' м';
const rtMin=s=>{const mn=Math.max(1,Math.round(s/60));return mn<60?mn+' мин':Math.floor(mn/60)+' ч '+(mn%60?mn%60+' мин':'')};
function rtLeaf(){try{if(RT_LEAF){RT_LEAF.remove();RT_LEAF=null}if(!ROUTE||MAPMODE==='gl'||!L0||!window.L||typeof L0.addLayer!=='function')return;
  RT_LEAF=L.polyline(ROUTE.geo.coordinates.map(([x,y])=>[y,x]),{color:'#7b5cff',weight:6,opacity:.95,dashArray:ROUTE.mode==='walk'?'1 10':null,lineCap:'round'}).addTo(L0)}catch(e){}}
function rtFit(){const cs=ROUTE.geo.coordinates;let a=[180,90],b=[-180,-90];cs.forEach(([x,y])=>{a=[Math.min(a[0],x),Math.min(a[1],y)];b=[Math.max(b[0],x),Math.max(b[1],y)]});
  try{if(MAPMODE==='gl'&&MAPGL)MAPGL.fitBounds([a,b],{padding:{top:150,bottom:230,left:50,right:50},duration:1200,maxZoom:16,pitch:map3d?55:0});
    else if(RT_LEAF)L0.fitBounds(RT_LEAF.getBounds(),{paddingTopLeft:[40,150],paddingBottomRight:[40,230],maxZoom:16})}catch(e){}}
function rtBar(){const R=ROUTE;$('#rtbar')?.remove();const bar=document.createElement('div');bar.id='rtbar';bar.className='glass';bar.setAttribute('role','status');
  const other=R.mode==='walk'?'car':'walk';
  bar.innerHTML=`<div class="grow"><b>${rtKm(R.dist)} · ${rtMin(R.dur)}</b><span class="small">${R.mode==='walk'?'Пешком':'На машине'}${R.title?' · '+esc(R.title):''}${R.mode==='car'?' · без учёта пробок':''}</span></div>
    <button class="btn soft" id="rtmode" type="button" aria-label="${other==='walk'?'Показать маршрут пешком':'Показать маршрут на машине'}">${window.icn?icn(other,16,'lead'):''}${other==='walk'?'Пешком':'На машине'}</button><button class="pf-ib" id="rtx" type="button" aria-label="Убрать маршрут">✕</button>`;
  document.body.appendChild(bar);$('#rtx').onclick=routeClear;$('#rtmode').onclick=()=>routeTo(R.to,{mode:other,title:R.title,btn:$('#rtmode'),...(R.manual?{from:R.from,manual:true}:{})})}
async function routeTo(to,o={}){const btn=o.btn||null;
  if(!to||to[0]==null||!isFinite(to[0])||!isFinite(to[1]))return rtMsg(btn,'У этого места нет точки на карте, поэтому маршрут построить нельзя.');
  if(btn){if(btn.disabled)return;btn.disabled=true;btn.dataset.t=btn.innerHTML;btn.textContent='Строю маршрут…'}
  const request=++routeRequest;
  const done=()=>{if(btn&&btn.isConnected&&btn.dataset.t!=null){btn.disabled=false;btn.innerHTML=btn.dataset.t;delete btn.dataset.t}};
  const again=b=>routeTo(to,{...o,btn:b});
  // начало: точка, выбранная вручную (если геопозиция запрещена) → свежая позиция «Следовать за мной» → запрос геопозиции
  let from=o.from||null;const G=window.__gps&&__gps.state();
  if(!from&&G&&G.manual)from=G.manual;
  if(!from&&G&&G.fix&&G.mode!=='off')from=G.fix;
  if(!from){try{const p=await getPos();if(request!==routeRequest){done();return}from=[p.coords.latitude,p.coords.longitude];myPos=from;store.set('pos',from)}
    catch(e){done();if(request!==routeRequest)return;const m=rtMsg(btn,'Маршрут не построен. '+(typeof geoErr==='function'?geoErr(e):'Нет доступа к геопозиции.')+' Можно указать начальную точку вручную.',again);
      const pk=document.createElement('button');pk.className='btn soft';pk.type='button';pk.textContent='Указать начало';pk.dataset.rtpick='1';
      pk.onclick=()=>{m.remove();pickPlace(myPos?{lat:myPos[0],lng:myPos[1]}:null,v=>{if(v&&request===routeRequest)routeTo(to,{...o,btn:null,from:[v.lat,v.lng],manual:true})},{publicGeocoding:false})};m.appendChild(pk);return}}
  const mode=o.mode||(hav(from,to)<2?'walk':'car');let R;
  try{R=await osrm(from,to,mode)}
  catch(e){done();if(request!==routeRequest)return;return rtMsg(btn,navigator.onLine===false?'Нет интернета, маршрут не загрузился. Проверь связь и нажми «Повторить».':'Маршрут не загрузился: сервис маршрутов сейчас не отвечает. Попробуй ещё раз через минуту.',again)}
  done();if(request!==routeRequest)return;document.querySelectorAll('.rt-err').forEach(e=>e.remove());
  ROUTE={...R,mode,to,from,title:o.title||'',manual:!!(o.manual||(G&&G.manual&&from===G.manual))};closeSheet();show('map');routeRedraw();rtLeaf();rtFit();rtBar();
  try{window.__rtEnds&&__rtEnds()}catch(e){}try{if(!ROUTE.manual&&typeof showMe==='function')showMe(from)}catch(e){}
  return ROUTE}
window.routeTo=routeTo;
const vRtClear=routeClear;routeClear=function(){vRtClear();try{if(RT_LEAF){RT_LEAF.remove();RT_LEAF=null}}catch(e){}};window.routeClear=routeClear;
window.showRoute=(to,mode,title)=>routeTo(to,{mode,title});
// все кнопки «Маршрут» в карточках: data-rtgo="широта,долгота", data-rtt — название места
document.addEventListener('click',e=>{const b=e.target.closest&&e.target.closest('[data-rtgo]');if(!b)return;e.preventDefault();
  const [la,ln]=String(b.dataset.rtgo).split(',').map(Number);routeTo([la,ln],{title:b.dataset.rtt||'',btn:b})});
