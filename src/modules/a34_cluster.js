/* ==== Группировка меток собраний при отдалении (ТЗ, этап 5 — 04.12.2026) ====
   Метки ближе 46 px друг к другу плавно «втягиваются» в один фирменный кружок с числом, при приближении — разлетаются
   обратно. Координаты не меняются: метки остаются на своих местах и просто скрываются внутри группы.
   Нажатие на группу приближает карту к её меткам; если они в одном месте (одна церковь) — список собраний.
   Работает в 2D, 3D-городе, на глобусе и в запасной 2D-карте. Церкви каталога группирует сервер (при отдалении). */
const CL={mk:[],t:0,hooked:new WeakSet(),runs:0};
const CL_R=46;
function clItems(){const out=[];
  (MAPMODE==='gl'?MK:(layer&&layer.getLayers?layer.getLayers():[])).forEach(m=>{try{
    const el=m.getElement?m.getElement():m._icon;if(!el)return;const inner=el.querySelector('.bpin[data-mid]');if(!inner)return;
    const ll=m.getLngLat?m.getLngLat():m.getLatLng();out.push({m,el,inner,ll:[ll.lat,ll.lng],live:inner.classList.contains('st-live'),sel:inner.classList.contains('sel')})}catch(e){}});return out}
function clPx(ll){if(MAPMODE==='gl'){const p=MAPGL.project([ll[1],ll[0]]);return [p.x,p.y]}const p=L0.latLngToContainerPoint(ll);return [p.x,p.y]}
function clLL(px){if(MAPMODE==='gl'){const l=MAPGL.unproject(px);return [l.lat,l.lng]}const l=L0.containerPointToLatLng(px);return [l.lat,l.lng]}
function clOff(){return !!document.getElementById('t3')||!!window.__TUT||document.body.classList.contains('t3on')}   // обучение — без групп: метки должны быть видны
function clClearMk(){CL.mk.forEach(o=>{try{const e=o.m.getElement?o.m.getElement():o.m._icon;if(e&&!matchMedia('(prefers-reduced-motion: reduce)').matches){const b=e.querySelector('.bclu');b&&b.classList.add('out');setTimeout(()=>o.m.remove(),260)}else o.m.remove()}catch(e){}});CL.mk=[]}
function clRun(){CL.runs++;if(!(MAPMODE==='gl'?MAPGL:L0))return;const items=clItems();clClearMk();
  const free=it=>{it.inner.classList.remove('clu-in');it.el.removeAttribute('aria-hidden');it.el.style.pointerEvents='';if(it.el.getAttribute('role')==='button')it.el.tabIndex=0};
  if(clOff()||items.length<2){items.forEach(free);return}
  items.forEach(it=>it.px=clPx(it.ll));
  // жадная группировка: сначала идущие сейчас (они станут «центром» группы), выбранная метка всегда остаётся отдельно
  const order=[...items].sort((a,b)=>(b.live-a.live));const groups=[];
  order.forEach(it=>{if(it.sel){groups.push([it]);return}
    const g=groups.find(g=>!g[0].sel&&Math.hypot(g.cx-it.px[0],g.cy-it.px[1])<CL_R);
    if(g){g.push(it);g.cx=g.reduce((s,x)=>s+x.px[0],0)/g.length;g.cy=g.reduce((s,x)=>s+x.px[1],0)/g.length}else{const n=[it];n.cx=it.px[0];n.cy=it.px[1];groups.push(n)}});
  groups.forEach(g=>{if(g.length<2){free(g[0]);return}
    g.forEach(it=>{it.inner.style.setProperty('--clx',(g.cx-it.px[0]).toFixed(1)+'px');it.inner.style.setProperty('--cly',(g.cy-it.px[1]).toFixed(1)+'px');
      it.inner.classList.add('clu-in');it.el.setAttribute('aria-hidden','true');it.el.tabIndex=-1;it.el.style.pointerEvents='none'});
    const live=g.some(x=>x.live),n=g.length,c=clLL([g.cx,g.cy+28]);   // +28 px: центр капли, а не остриё
    const html=`<span class="bclu${live?' live':''}${n>9?' big':''}"><b>${n}</b></span>`;
    const lab=`${n} ${n%10===1&&n%100!==11?'собрание':(n%10>=2&&n%10<=4&&(n%100<10||n%100>=20))?'собрания':'собраний'} рядом${live?', есть идущие сейчас':''}. Нажми, чтобы посмотреть`;
    const m=mkPin(c,html,48,()=>clOpen(g),lab);CL.mk.push({m,g})})}
function clOpen(g){const pts=g.map(x=>x.ll);let a=[90,180],b=[-90,-180];pts.forEach(p=>{a=[Math.min(a[0],p[0]),Math.min(a[1],p[1])];b=[Math.max(b[0],p[0]),Math.max(b[1],p[1])]});
  const spread=Math.hypot((b[0]-a[0])*111000,(b[1]-a[1])*111000*Math.cos(a[0]*Math.PI/180));const z=mapZoom();
  if(spread<25||z>=17.5){   // все в одном месте — список, приближать бесполезно
    const ids=g.map(x=>x.inner.dataset.mid);const ms=ids.map(id=>meets.find(m=>String(m.id)===id)).filter(Boolean);
    sheet(`<h2 style="margin:0 0 10px">${g.length} собраний в этом месте</h2>`+ms.map(m=>`<button class="btn soft full clu-row" type="button" data-clm="${m.id}" style="margin-top:8px;justify-content:flex-start;text-align:left">${esc(m.t)}<span class="small" style="margin-left:auto">${esc(pinLbl?(pinLbl(m).replace(/<[^>]+>/g,'')):'')}</span></button>`).join(''));
    document.querySelectorAll('[data-clm]').forEach(b=>b.onclick=()=>openMeet(isNaN(+b.dataset.clm)?b.dataset.clm:+b.dataset.clm));return}
  try{if(MAPMODE==='gl')MAPGL.fitBounds([[a[1],a[0]],[b[1],b[0]]],{padding:{top:160,bottom:240,left:60,right:60},maxZoom:17,duration:matchMedia('(prefers-reduced-motion: reduce)').matches?0:900});
    else L0.fitBounds([a,b],{paddingTopLeft:[60,160],paddingBottomRight:[60,240],maxZoom:17})}catch(e){}}
function clSoon(){clearTimeout(CL.t);CL.t=setTimeout(clRun,60)}
function clHook(){const m=MAPMODE==='gl'?MAPGL:L0;if(!m||CL.hooked.has(m)||typeof m.on!=='function')return;CL.hooked.add(m);
  ['zoomend','pitchend','rotateend','resize'].forEach(ev=>{try{m.on(ev,clSoon)}catch(e){}});clSoon()}
let clWasOff=clOff();setInterval(()=>{clHook();const o=clOff();if(o!==clWasOff){clWasOff=o;clSoon()}},1500);clHook();   // обучение закончилось — снова группы
const vClDraw=drawPins;drawPins=function(){const r=vClDraw.apply(this,arguments);clSoon();return r};window.drawPins=drawPins;
window.__clu={run:clRun,state:()=>({groups:CL.mk.map(o=>o.g.length),runs:CL.runs,hidden:document.querySelectorAll('.bpin.clu-in').length})};
