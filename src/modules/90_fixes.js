/* ==== Исправления: поле ввода чата внизу (как в Telegram), клавиатура, ячейки без координат ==== */
const v8Show=show;show=function(n){v8Show(n);document.body.classList.toggle('inchat',n==='chat');if(n==='chat')setTimeout(chatBottom,30)};
window.show=show;
function chatBottom(){const s=$('#s-chat');if(s)s.scrollTop=s.scrollHeight}
try{new MutationObserver(()=>{if(document.body.classList.contains('inchat'))chatBottom()}).observe($('#s-chat'),{childList:true,subtree:true})}catch(e){}
// клавиатура на iPhone: подгоняем высоту приложения под видимую область, поле ввода поднимается над клавиатурой
(function(){const vv=window.visualViewport;if(!vv)return;const fit=()=>{const kb=window.innerHeight-vv.height;document.documentElement.style.setProperty('--vvh',vv.height+'px');
  document.body.classList.toggle('kbopen',kb>120);if(kb>120){window.scrollTo(0,0);if(document.body.classList.contains('inchat'))setTimeout(chatBottom,50)}};
  vv.addEventListener('resize',fit);vv.addEventListener('scroll',fit);fit()})();
// мои ячейки без координат (созданные раньше) — ставим район по центру карты один раз
setTimeout(async()=>{if(!realSess())return;try{await syncCells();const mine=cells.filter(c=>isLeader(c)&&c.lat==null);for(const c of mine){const p=myPos||(L0?[L0.getCenter().lat,L0.getCenter().lng]:null);if(!p)continue;
  await cloud('cells?id=eq.'+c.id,{method:'PATCH',body:{lat:p[0],lng:p[1]},prefer:'return=minimal'})}if(mine.length){await syncCells();toast('Твоя ячейка теперь на карте ✓')}}catch(e){}},3000);
