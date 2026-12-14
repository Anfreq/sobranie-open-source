/* ==== 1. Выбор места на карте: метка по центру, поиск адреса с подсказками, «моё местоположение», подтверждение ==== */
const NOMI='https://nominatim.openstreetmap.org';   // бесплатный геокодер OpenStreetMap (без ключа), запросы редкие — с задержкой
async function revGeo(lat,lng){try{const j=await (await osmFetch(`${NOMI}/reverse?format=jsonv2&accept-language=ru&zoom=18&lat=${lat}&lon=${lng}`)).json();const a=j.address||{};
  const street=[a.road||a.pedestrian||a.footway||a.square,a.house_number].filter(Boolean).join(' ');
  return{addr:[street,a.city||a.town||a.village].filter(Boolean).join(', ')||j.display_name||'',area:a.suburb||a.city_district||a.neighbourhood||a.quarter||a.town||a.city||a.village||'',place:j.name||''}}catch(e){return null}}
function mapCenter(){try{if(MAPMODE==='gl'&&MAPGL){const c=MAPGL.getCenter();return{lat:c.lat,lng:c.lng}}if(L0)return L0.getCenter()}catch(e){}return{lat:54.3233,lng:10.1228}}
function mapGo(lat,lng,z=16){try{if(MAPMODE==='gl'&&MAPGL)MAPGL.flyTo({center:[lng,lat],zoom:z,speed:1.6,essential:true});else if(L0)L0.setView([lat,lng],z)}catch(e){}}
function mapOnMove(f){try{if(MAPMODE==='gl'&&MAPGL){MAPGL.on('moveend',f);return()=>MAPGL.off('moveend',f)}if(L0&&L0.on){L0.on('moveend',f);return()=>L0.off('moveend',f)}}catch(e){}return()=>{}}
function pickPlace(init,done,{publicGeocoding=true}={}){closeSheet();show('map');document.body.classList.add('picking');
  const ui=document.createElement('div');ui.id='pickui';
  ui.innerHTML=`<div class="pk-top glass"><input id="pkq" type="search" placeholder="Найти адрес или место" autocomplete="off" enterkeyhint="search"><div id="pksug"></div></div>
   <div class="pk-pin" aria-hidden="true"><span>📍</span><i></i></div>
   <div class="pk-bot glass"><p class="small" style="margin:0 0 2px">Двигай карту — метка в центре</p><b id="pkaddr">Определяю адрес…</b>
    <div class="row" style="gap:8px;margin-top:10px"><button class="btn soft" id="pkme" style="flex:none">📍 Моё местоположение</button><button class="btn grow" id="pkok">Подтвердить местоположение</button></div>
    <button class="lnk" id="pkno" style="display:block;margin:8px auto 0">Отмена</button></div>`;
  $('#ph').append(ui);let cur={...mapCenter(),addr:'',area:''},tm=null,seq=0;
  const upd=()=>{if(!ui.isConnected)return;clearTimeout(tm);const c=mapCenter(),my=++seq;cur={...c,addr:'',area:''};
    if(!publicGeocoding){$('#pkaddr').textContent='Точка сохранится по координатам';return}
    $('#pkaddr').textContent='Определяю адрес…';tm=setTimeout(async()=>{const g=await revGeo(c.lat,c.lng);if(my!==seq||!ui.isConnected)return;
    if(g){cur={...c,...g};$('#pkaddr').textContent=g.addr||'Адрес не найден — точка сохранится по координатам'}else $('#pkaddr').textContent='Нет связи с геокодером — точка сохранится по координатам'},650)};
  const off=mapOnMove(upd);
  if(init&&init.lat!=null)mapGo(init.lat,init.lng,16);else if(myPos)mapGo(myPos[0],myPos[1],16);
  const initial=setTimeout(upd,publicGeocoding?(init&&init.lat!=null?1200:300):0);
  let st=null;if(!publicGeocoding)ui.querySelector('.pk-top').remove();
  else $('#pkq').oninput=()=>{clearTimeout(st);const q=$('#pkq').value.trim();if(q.length<3){$('#pksug').innerHTML='';return}st=setTimeout(async()=>{const c=mapCenter();
    try{const r=await (await fetch(`${NOMI}/search?format=jsonv2&limit=5&accept-language=ru&addressdetails=1&viewbox=${c.lng-.4},${c.lat+.25},${c.lng+.4},${c.lat-.25}&q=${encodeURIComponent(q)}`)).json();if(!$('#pksug'))return;
      $('#pksug').innerHTML=r.length?r.map((x,i)=>`<button data-i="${i}">${esc(x.display_name.split(',').slice(0,3).join(','))}</button>`).join(''):'<p class="small" style="padding:8px 12px;margin:0">Ничего не нашлось</p>';
      $('#pksug').querySelectorAll('[data-i]').forEach(b=>b.onclick=()=>{const x=r[+b.dataset.i];$('#pksug').innerHTML='';$('#pkq').value='';$('#pkq').blur();mapGo(+x.lat,+x.lon,17)})}catch(e){$('#pksug').innerHTML='<p class="small" style="padding:8px 12px;margin:0">Нет связи</p>'}},500)};
  $('#pkme').onclick=()=>{if(!navigator.geolocation)return toast('Геолокация недоступна');$('#pkme').disabled=true;navigator.geolocation.getCurrentPosition(p=>{$('#pkme').disabled=false;myPos=[p.coords.latitude,p.coords.longitude];mapGo(myPos[0],myPos[1],17)},
    e=>{$('#pkme').disabled=false;toast(e.code===1?'Разреши доступ к геопозиции: Настройки → Safari → Геопозиция':'Не удалось определить местоположение')},{enableHighAccuracy:true,timeout:10000})};
  const close=v=>{clearTimeout(initial);clearTimeout(tm);clearTimeout(st);off();ui.remove();document.body.classList.remove('picking');done(v)};
  $('#pkok').onclick=()=>{const c=mapCenter();close({...cur,lat:c.lat,lng:c.lng})};$('#pkno').onclick=()=>close(null)}
window.pickPlace=pickPlace;
// форма собрания: выбор места — через новый режим, данные формы не теряются
pickOnMap=function(cb){const D=meetDraft||{};pickPlace(D.lat!=null?{lat:D.lat,lng:D.lng}:null,v=>{if(v){D.lat=v.lat;D.lng=v.lng;if(v.addr&&!(D.addr||'').trim())D.addr=v.addr;D.area=v.area||D.area;D.picked=v.addr||'Точка на карте'}cb(v?v.lat:null,v?v.lng:null)},{publicGeocoding:!privateMeetingPlace(D.place,D.vis)})};
const v96MeetForm=meetForm;meetForm=function(pre){v96MeetForm(pre);const D=meetDraft;if(!D||!$('#fpick'))return;
  if(D.lat!=null)$('#fpick').innerHTML=`✓ ${esc(D.picked||'Точка выбрана')} — изменить`;
  if(D.place==='home')$('#fpick').insertAdjacentHTML('afterend','<p class="small" style="margin:4px 0 0">🔒 Точный адрес дома увидят только те, кого ты одобришь. На карте — только район.</p>')};
window.meetForm=meetForm;
// не геокодировать заново, если точка выбрана на карте
const v96Geo=geocode;geocode=async function(q){const D=meetDraft;if(D&&D.lat!=null&&D.addr&&q===D.addr.trim())return{lat:D.lat,lng:D.lng,area:D.area||''};return v96Geo(q)};

/* ==== 2. Голос Ихти: один женский русский голос, без случайных переключений ==== */
/* Голос Ихти: только один мужской русский голос системы (бесплатно, без внешних API).
   Женские голоса не используются никогда. Выбранный голос запоминается и не меняется между шагами. */
const FEMALE_RU=/milena|милена|katya|катя|katerina|катерина|yelena|elena|елена|alena|алёна|алена|irina|ирина|svetlana|светлана|dariya|daria|дарья|anna|анна|google русский|ru-ru-(standard|wavenet|neural2)-[ace]|x-(ruc|dfc|ruf)|female|женск|svetlana|polina|полина|ekaterina|екатерина/i;
const MALE_RU=/yuri|юрий|pavel|павел|dmitr|дмитр|maxim|максим|\bmale\b|мужск|ru-ru-(standard|wavenet|neural2)-[bd]|x-rud/i;
const MALE_PREF=[/yuri.*(enhanced|premium|улучш)|юрий.*(улучш)/i,/dmitr.*(natural|online)/i,/yuri|юрий/i,/pavel|павел/i,/dmitr|дмитр/i,/./];
let ixVoice=null,voiceHint=false;
function ruVoices(){try{return speechSynthesis.getVoices().filter(v=>/^ru/i.test(v.lang))}catch(e){return[]}}
function pickMale(){if(!window.speechSynthesis)return null;const vs=ruVoices();if(!vs.length)return null;
  const male=vs.filter(v=>MALE_RU.test(v.name)&&!FEMALE_RU.test(v.name));if(!male.length)return null;
  const saved=store.get('ixVoiceM','');const s=male.find(v=>v.name===saved);if(s)return s;   // уже выбранный голос не меняем
  for(const re of MALE_PREF){const v=male.find(x=>re.test(x.name));if(v){store.set('ixVoiceM',v.name);return v}}return null}
const pickFemale=pickMale; // старое имя оставлено для совместимости — теперь возвращает только мужской голос
store.set('ixVoice','');
if(window.speechSynthesis){ixVoice=pickMale();try{speechSynthesis.addEventListener('voiceschanged',()=>{if(!ixVoice)ixVoice=pickMale()})}catch(e){speechSynthesis.onvoiceschanged=()=>{if(!ixVoice)ixVoice=pickMale()}}}
let ixSpeakT=null;
function ixSay(text){tHush();if(!voiceOn||!text||!window.speechSynthesis)return;if(!ixVoice)ixVoice=pickMale();
  if(!ixVoice){if(!voiceHint){voiceHint=true;toast(/iphone|ipad|mac/i.test(navigator.userAgent)?'Мужской русский голос не установлен. iPhone: Настройки → Универсальный доступ → Устное содержимое → Голоса → Русский → «Юрий» (улучшенный). Ихти пока молчит, подсказки остаются текстом.':'Мужской русский голос не найден на устройстве — Ихти молчит, подсказки остаются текстом.')}return}
  clearTimeout(ixSpeakT);ixSpeakT=setTimeout(()=>{try{speechSynthesis.cancel();const u=new SpeechSynthesisUtterance(text.replace(/[^\p{L}\p{N}\s.,!?:;«»"'’—–-]/gu,' ').replace(/\s+/g,' ').trim());
    const fresh=ruVoices().find(v=>v.name===ixVoice.name);if(!fresh&&ruVoices().length)return;   // голос пропал — молчим, а не переключаемся на другой
    u.voice=fresh||ixVoice;u.lang=(fresh||ixVoice).lang;u.rate=.94;u.pitch=.95;speechSynthesis.speak(u)}catch(e){}},80)}
window.ixSay=ixSay;
// записанный мужской голос больше не используется (файлы сохранены, но не звучат) — везде один голос
tSay=function(){const txt=[...document.querySelectorAll('#tbub .tt .words,#tbub .tleg span')].map(e=>e.innerText).join('. ');ixSay(txt)};
ixSpeak=function(t){ixSay(t)};window.ixSpeak=ixSpeak;window.tSay=tSay;
const v96Hush=tHush;tHush=function(){clearTimeout(ixSpeakT);v96Hush()};
// разблокировать речь на iPhone при первом касании
document.addEventListener('touchend',function once(){try{if(window.speechSynthesis&&!speechSynthesis.speaking){const u=new SpeechSynthesisUtterance(' ');u.volume=0;speechSynthesis.speak(u)}}catch(e){}document.removeEventListener('touchend',once)},{passive:true});

/* ==== 3. Обучение: все шаги по порядку, прогресс «Шаг N из M», полный сброс ==== */
findPin=function(q){const ph=$('#ph').getBoundingClientRect();return [...document.querySelectorAll(q)].find(p=>{const r=p.getBoundingClientRect();return r.width&&r.top>ph.top+60&&r.bottom<ph.bottom-90&&r.left>ph.left+4&&r.right<ph.right-4})||null};
const applicable=()=>TOUR.filter(s=>!s.start&&!s.end&&!(s.guest&&!isGuest())&&!(s.acc&&isGuest()));
const v96Step=tourStep;tourStep=function(){let st=TOUR[tourI];if(!st||!$('#tour'))return v96Step();
  // шаги про карточку собрания: если карточка закрыта — открываем учебное собрание
  if(st.inSheet&&!$('#sheet').classList.contains('on')&&['info','come','gchat','gshare'].includes(st.id)&&!st._m){st._m=1;show('map');openMeet(TUT_BASE+1);return setTimeout(()=>{if($('#tour'))tourStep()},450)}
  // метка или кнопка не найдена — не пропускаем шаг, показываем подсказку без подсветки
  let swapped=null;if(!st.inSheet&&!st.guest&&!st.acc&&(st.sel||st.pin)&&(!st.open||st._o)){const q=st.pin||st.sel;const el=st.pin?findPin(q):document.querySelector(q);
    if(!el){swapped=st;TOUR[tourI]={...st,sel:null,pin:null,wait:false,_orig:st}}}
  v96Step();if(swapped)TOUR[tourI]===undefined||TOUR.forEach((s,i)=>{if(s._orig===swapped)TOUR[i]=swapped});
  st=TOUR[tourI];const A=applicable(),k=A.findIndex(s=>s===st||s===st._orig);
  const pr=$('#tbub .tprog');if(pr&&k>=0&&!$('#tbub .tstep'))pr.insertAdjacentHTML('beforebegin',`<p class="tstep">Шаг ${k+1} из ${A.length}</p>`)};
function tourRestart(){store.set('tour2_'+pkey(),false);store.set('tutVer','');TOUR.forEach(s=>{delete s._o;delete s._m});closeSheet();if(store.get('ixHidden',false)&&window.ixShow)ixShow();show('map');setTimeout(()=>startTour(true),300)}
window.tourRestart=tourRestart;
const v96Start=startTour;startTour=function(f){TOUR.forEach(s=>{delete s._o;delete s._m});v96Start(f)};
const v96Menu=ixMenu;ixMenu=function(){v96Menu();const b=$('#ixtour');if(b){b.innerHTML='<b>▶ Показать всё обучение заново</b>';b.onclick=tourRestart}};
const v96Help=openHelp;openHelp=function(){v96Help();const sh=$('#sheet');if(sh&&!$('#trs'))sh.insertAdjacentHTML('beforeend','<button class="btn full" id="trs" style="margin-top:10px">▶ Показать всё обучение заново</button>'),$('#trs').onclick=tourRestart};
Object.assign(window,{tourStep,startTour,ixMenu,openHelp,meetForm,findPin});
window.__voiceReset=()=>{ixVoice=null;voiceOn=true;store.set('ixVoiceM','')};window.__ixVoice=()=>ixVoice&&ixVoice.name;window.__draft=()=>meetDraft;
