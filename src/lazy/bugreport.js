/* «Сообщить об ошибке» — часть по требованию. Что уходит на сервер, показывается человеку до отправки;
   в диагностику входят только: версия сборки, тип устройства (ios/android/desktop), режим, размер окна, язык, есть ли сеть и до 3 текстов ошибок.
   Никаких паролей, токенов, почты, координат, имён, содержимого чатов: сервер дополнительно очищает всё сам (миграция 030). */
window.__lazy_bugreport=function(D){const {$,esc,cloud,sheet,closeSheet,toast,realSess,isGuest,needAcc,errBuf}=D;
function diag(){const ua=navigator.userAgent||'';
  return {build:String(window.APP_BUILD||'').slice(0,40),platform:/iPhone|iPad|iPod/.test(ua)?'ios':/Android/.test(ua)?'android':/Win|Mac|Linux|CrOS/.test(ua)?'desktop':'other',
    display:(matchMedia('(display-mode: standalone)').matches||navigator.standalone)?'standalone':'browser',viewport:innerWidth+'x'+innerHeight,
    lang:String(navigator.language||'').slice(0,5),online:navigator.onLine!==false,errors:errBuf().slice(-3)}}
function open(){if(isGuest()||!realSess())return needAcc('Сообщать об ошибках');
  const d=diag();
  sheet(`<h2 style="margin-top:0">Сообщить об ошибке</h2><label for="bgt">Что случилось</label><textarea id="bgt" rows="5" maxlength="2000" placeholder="Что ты делал, что ожидал и что получилось"></textarea>
   <label class="row" style="margin-top:12px"><span class="grow small">Приложить технические данные (помогает найти причину). Пароли, почта, координаты и переписка не отправляются.</span><input type="checkbox" class="sw" id="bgd" checked aria-label="Приложить технические данные"></label>
   <pre class="small" id="bgp" style="white-space:pre-wrap;margin:8px 0 0;padding:8px;border-radius:8px;background:rgba(127,127,127,.12)">${esc(JSON.stringify(d,null,1))}</pre>
   <button class="btn full" id="bggo" style="margin-top:12px">Отправить</button>`);
  $('#bgd').onchange=()=>{$('#bgp').style.display=$('#bgd').checked?'block':'none'};
  $('#bggo').onclick=async()=>{const t=$('#bgt').value.trim();if(t.length<5)return toast('Опиши проблему хотя бы в нескольких словах');
    $('#bggo').disabled=true;const r=await cloud('rpc/submit_bug_report',{method:'POST',body:{p_text:t,p_diag:$('#bgd').checked?d:null}});
    if(r==null){$('#bggo').disabled=false;return toast(/rate/.test(cloud.err||'')?'Ты уже отправил несколько отчётов. Попробуй чуть позже':'Не получилось отправить. Проверь интернет')}
    closeSheet();toast('Спасибо! Отчёт отправлен ✓')};}
return {open}};
