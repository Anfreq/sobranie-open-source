/* ==== Геопозиция: надёжное «Моё местоположение» (iPhone/Safari/PWA) + выбор места для ячейки ==== */
function getPos(){return new Promise((ok,no)=>{if(!navigator.geolocation)return no({code:9});
  if(window.isSecureContext===false)return no({code:8});   // геопозиция работает только по https (и localhost)
  // сначала точно по GPS (свежая позиция), и только если GPS не ответил — по сети/Wi-Fi. Координаты не округляем
  navigator.geolocation.getCurrentPosition(p=>ok(p),e1=>{if(e1.code===1)return no(e1);
    navigator.geolocation.getCurrentPosition(ok,e2=>no(e2),{enableHighAccuracy:false,timeout:10000,maximumAge:60000})},{enableHighAccuracy:true,timeout:15000,maximumAge:10000})})}
function geoErr(e){const ios=/iPhone|iPad|iPod/.test(navigator.userAgent),pwa=matchMedia('(display-mode: standalone)').matches||navigator.standalone;
  if(e.code===1&&ios&&/CriOS/.test(navigator.userAgent))return 'Нет доступа к геопозиции. В Chrome на iPhone: Настройки iPhone → Chrome → Геопозиция → «При использовании». Затем в Chrome обнови страницу и нажми «Разрешить». Проверь, что включено: Настройки → Конфиденциальность → Службы геолокации';
  if(e.code===1&&ios&&/FxiOS|EdgiOS/.test(navigator.userAgent))return 'Нет доступа к геопозиции. Настройки iPhone → этот браузер → Геопозиция → «При использовании», затем обнови страницу';
  if(e.code===1)return ios?(pwa?'Нет доступа к геопозиции. Настройки iPhone → Конфиденциальность → Службы геолокации → включи их и для «Сайты Safari» выбери «При использовании»':'Нет доступа к геопозиции. Нажми «аА» в адресной строке Safari → Настройки веб-сайта → Геопозиция → Разрешить. И проверь: Настройки → Конфиденциальность → Службы геолокации → Сайты Safari'):'Разреши доступ к геопозиции в настройках браузера для этого сайта';
  if(e.code===8)return 'Геопозиция работает только по ссылке https — открой приложение по ссылке, а не файлом';
  if(e.code===9)return 'На этом устройстве нет геолокации';
  return 'Не удалось определить место (слабый сигнал). Выйди ближе к окну или найди адрес в поиске сверху'}
async function locateMe(btn){if(btn){btn.disabled=true;btn.dataset.t=btn.textContent;btn.textContent='⏳ Ищу тебя…'}
  try{const p=await getPos();myPos=[p.coords.latitude,p.coords.longitude];store.set('pos',myPos);return myPos}
  catch(e){toast(geoErr(e));return null}finally{if(btn){btn.disabled=false;btn.textContent=btn.dataset.t}}}
window.getPos=getPos;window.locateMe=locateMe;
// главная кнопка «Где я» на карте
$('#loc').onclick=async()=>{const p=await locateMe();if(!p)return;try{if(L0){if(meMark)meMark.remove();meMark=mkPin(p,'<div class="me-dot"></div>',20);mapGo(p[0],p[1],15)}}catch(e){}toast('Ты на карте. Собрания отсортированы по расстоянию')};
// режим выбора места: «Моё местоположение»
const v97Pick=pickPlace;pickPlace=function(init,done,options){v97Pick(init,done,options);const b=$('#pkme');if(b)b.onclick=async()=>{const p=await locateMe(b);if(!p)return;mapGo(p[0],p[1],17);try{if(meMark)meMark.remove();meMark=mkPin(p,'<div class="me-dot"></div>',20)}catch(e){}}};
window.pickPlace=pickPlace;

// ячейка: выбрать место на карте (форма не теряется), на карте — только район со сдвигом ~300 м
let cellDraft=null;
const v97EditCell=editCell;editCell=function(c){v97EditCell(c);const D=cellDraft;cellDraft=null;
  if(D){[['cnm','name'],['cab2','about'],['cac','access'],['ckd','ckind'],['clg','lang'],['car','area'],['cad','addr'],['csd','sd'],['cst','st'],['crl','rules'],['cch','ch']].forEach(([id,k])=>{const el=$('#'+id);if(el&&D[k]!=null)el.value=D[k]});
    window._cellPick=D.pick||null}else window._cellPick=null;
  const ar=$('#car');if(!ar)return;const P=window._cellPick;
  ar.insertAdjacentHTML('afterend',`<button class="btn soft full" id="cpick" style="margin-top:8px">${P?'✓ '+esc(P.area||'Место выбрано')+' — изменить':'📍 Указать место на карте'}</button>`);
  $('#cpick').onclick=()=>{const g=id=>($('#'+id)||{}).value;cellDraft={name:g('cnm'),about:g('cab2'),addr:g('cad'),access:g('cac'),ckind:g('ckd'),lang:g('clg'),area:g('car'),sd:g('csd'),st:g('cst'),rules:g('crl'),ch:g('cch'),pick:window._cellPick};
    pickPlace(window._cellPick||(c&&c.lat!=null?{lat:c.lat,lng:c.lng}:null),v=>{if(v){window._cellPick={lat:v.lat,lng:v.lng,area:v.area};if(v.area&&cellDraft)cellDraft.area=v.area;if(cellDraft)cellDraft.pick=window._cellPick}editCell(c)},{publicGeocoding:false})};};
window.editCell=editCell;
