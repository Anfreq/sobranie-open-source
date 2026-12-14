/* ==== PWA: установка, проверка обновлений, окно «Доступно обновление», тестовая версия ==== */
const BUILD=window.APP_BUILD||'dev';
const isStandalone=()=>matchMedia('(display-mode: standalone)').matches||navigator.standalone===true;
const isTestSite=/^(test|staging)--|deploy-preview-/.test(location.hostname);
if(isTestSite){const t=document.createElement('div');t.textContent='ТЕСТОВАЯ ВЕРСИЯ';t.style.cssText='position:fixed;top:0;left:50%;transform:translateX(-50%);z-index:99;background:#ff9f1c;color:#111;font:700 11px Manrope,sans-serif;padding:3px 10px;border-radius:0 0 10px 10px;letter-spacing:.08em';document.body.append(t)}
let swReg=null;
if('serviceWorker' in navigator&&(location.protocol==='https:'||location.hostname==='localhost')){
  /* страница уже новой версии (index.html всегда из сети), а новый воркер ждёт закрытия всех вкладок — включаем его тихо,
     без окна и без перезагрузки: иначе не удаляются старые кэши и не работают новые правила (найдено 02.12.2026) */
  let silentSwap=false;
  const swapIfCurrent=async r=>{try{if(!r.waiting||!navigator.serviceWorker.controller||$('#updm'))return;
    const v=await (await fetch('version.json?t='+Date.now(),{cache:'no-store'})).json();
    if(v.version&&v.version===BUILD&&r.waiting){silentSwap=true;r.waiting.postMessage('SKIP_WAITING')}}catch(e){}};
  navigator.serviceWorker.register('sw.js').then(r=>{swReg=r;swapIfCurrent(r);r.addEventListener('updatefound',()=>{const w=r.installing;w&&w.addEventListener('statechange',()=>{if(w.state==='installed'&&navigator.serviceWorker.controller){swapIfCurrent(r);checkUpdate(true)}})})}).catch(()=>{});
  let reloading=false;navigator.serviceWorker.addEventListener('controllerchange',()=>{if(reloading||silentSwap){silentSwap=false;return}reloading=true;location.reload()})}
async function checkUpdate(force){if(location.protocol!=='https:'&&location.hostname!=='localhost')return;try{
  const r=await fetch('version.json?t='+Date.now(),{cache:'no-store'});if(!r.ok)return;const v=await r.json();
  if(!v.version||v.version===BUILD)return;if(!force&&store.get('updLater','')===v.version&&Date.now()-store.get('updLaterAt',0)<6*36e5)return;
  // уже нажимали «Обновить» на эту версию — не показываем окно повторно сразу после перезагрузки
  if(store.get('updTried','')===v.version&&Date.now()-store.get('updTriedAt',0)<10*60e3)return;
  if(swReg)swReg.update().catch(()=>{});showUpdate(v)}catch(e){}}
function showUpdate(v){if($('#updm'))return;const d=document.createElement('div');d.id='updm';
  d.innerHTML=`<div class="updc"><div class="row" style="gap:12px;align-items:center">${MASCOT}<div><h2 style="margin:0">Доступно обновление</h2><p class="small" style="margin:2px 0 0">Версия ${esc(v.version)}</p></div></div>
   <ul>${(v.notes||[]).map(n=>`<li>${esc(n)}</li>`).join('')}</ul>
   <div class="row" style="gap:8px"><button class="btn soft grow" id="updl">Позже</button><button class="btn grow" id="updn">Обновить сейчас</button></div></div>`;
  ($('#ph')||document.body).append(d);
  $('#updl').onclick=()=>{store.set('updLater',v.version);store.set('updLaterAt',Date.now());d.remove()};
  $('#updn').onclick=async()=>{$('#updn').disabled=true;$('#updn').textContent='Обновляю…';store.set('updTried',v.version);store.set('updTriedAt',Date.now());
    try{if(swReg){if(!swReg.waiting)await Promise.race([swReg.update(),new Promise(r=>setTimeout(r,3000))]);const w=swReg.waiting||swReg.installing;
      if(w){w.postMessage('SKIP_WAITING');setTimeout(()=>location.reload(),2500);return}}}catch(e){}
    location.reload()}}
setTimeout(()=>checkUpdate(false),5000);setInterval(()=>{if(!document.hidden)checkUpdate(false)},30*60e3);document.addEventListener('visibilitychange',()=>{if(!document.hidden)checkUpdate(false)});
/* подсказка «Добавить на экран Домой» (iPhone не показывает её сам) */
setTimeout(()=>{if(isStandalone()||location.protocol!=='https:'||store.get('a2hs',0)>2)return;const ios=/iPhone|iPad|iPod/.test(navigator.userAgent);
  store.set('a2hs',store.get('a2hs',0)+1);const b=document.createElement('div');b.className='a2hs';
  b.innerHTML=`<b>Установи «Собрание» как приложение</b><br><span class="small">${ios?'В Safari нажми «Поделиться» ⬆︎ → «На экран „Домой“»':'Меню браузера ⋮ → «Установить приложение»'}</span><button class="lnk" aria-label="Закрыть">✕</button>`;
  ($('#ph')||document.body).append(b);b.querySelector('button').onclick=()=>b.remove();setTimeout(()=>b.remove(),15000)},20000);
window.checkUpdate=checkUpdate;window.showUpdate=showUpdate;
