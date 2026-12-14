/* ==== Умный Ихти (экспериментально, только тестовая версия) ====
   Вопрос → серверная функция /api/ihti (ключ Groq только на сервере Netlify) → короткий ответ + безопасные действия:
   открыть раздел, подсветить кнопку (тем же механизмом guide: текст, мужской голос и подсветка вместе), найти место на карте,
   запустить обучение, открыть форму собрания (заполняет и подтверждает сам пользователь).
   В модель уходит только текст вопроса, название экрана и несколько последних реплик — без имён, переписок, молитв и профилей.
   ИИ недоступен (нет ключа, лимит, нет сети, основная версия) → Ихти отвечает по встроенной справке, всё обычное работает. */
const IXAI={hist:[],busy:false,state:null};
const IXT={search:['map','.search'],add:['map','#add'],loc:['map','#loc'],filters:['map','#fltb'],near:['map','#nearch'],map3d:['map','#map3d'],
  prayers:['feed','#padd'],cells:['feed','#cellnew2'],calendar:['profile','#pfcal'],profile_menu:['profile','#pfmenub'],profile_edit:['profile','#pedit'],
  people_search:['profile','#pfsearch'],bell:['profile','.pf-top #bell'],tab_map:['map','.tab[data-go=map]'],tab_feed:['feed','.tab[data-go=feed]'],tab_chats:['chats','.tab[data-go=chats]'],tab_profile:['profile','.tab[data-go=profile]']};
const ixScreen=()=>{const s=document.querySelector('.screen.on');return s?s.id.replace(/^s-/,''):'map'};  // карта — это когда ни один экран не открыт
// проверка связи; причина недоступности (код ответа Groq или сервера) показывается в строке статуса
const ixWhy=j=>!j?'нет связи с сервером':j.reason==='nokey'?'ключ не найден на сервере':j.reason==='disabled'?'выключен в этой версии':j.status?('Groq '+j.status+(j.code?' · '+j.code:'')):j.code==='network'?'сервер не достучался до Groq':j.reason==='crash'?'ошибка серверной функции':j.reason==='limit'?'дневной лимит исчерпан':'';
async function ixPing(){try{const c=JSON.parse(sessionStorage.getItem('ixai')||'null');if(c&&Date.now()-c.t<60e3){IXAI.why=c.why||'';return IXAI.state=c.ok}}catch(e){}
  let ok=false,why='';try{const r=await fetch('/api/ihti',{method:'GET',credentials:'same-origin',cache:'no-store'});const j=await r.json().catch(()=>null);ok=!!(r.ok&&j&&j.ok);if(!ok)why=ixWhy(j)||('HTTP '+r.status)}catch(e){why='нет связи с сервером'}
  IXAI.why=why;try{sessionStorage.setItem('ixai',JSON.stringify({ok,why,t:Date.now()}))}catch(e){}return IXAI.state=ok}
const ixStatus=ok=>ok?'ИИ подключён (тестовая версия)':'ИИ сейчас недоступен'+(IXAI.why?' ('+IXAI.why+')':'')+' — отвечаю по встроенной справке';
// ответ без ИИ: встроенная справка + простые намерения
function ixLocal(q){const n=q.toLowerCase().replace(/ё/g,'е');
  const fm=n.match(/(?:найди|найти|покажи|где находится|где)\s+(.{3,60})/);if(fm&&!/собран|церк.*рядом|кнопк|календар|молитв|чат/.test(fm[1]))return{say:'Ищу на карте: '+fm[1].replace(/[?.!]+$/,''),actions:[{type:'search',query:fm[1].replace(/[?.!]+$/,'')}]};
  if(/^(привет|здравств|добр(ый|ое|ого)|хай|hi|hello|салют|мир тебе|шалом)/.test(n.trim()))return{say:'Привет! Я Ихти. Спроси, как найти собрание или церковь, попросить молитву, создать ячейку — или выбери вопрос ниже.'};
  if(/спасиб/.test(n))return{say:'Пожалуйста! Обращайся.'};
  if(/обучени|научи|покажи вс[её]|как пользоваться приложением/.test(n))return{say:'Запускаю обучение — покажу главное за минуту.',actions:[{type:'tutorial'}]};
  const words=n.split(/[^a-zа-я0-9]+/).filter(w=>w.length>3).map(w=>w.slice(0,Math.max(4,w.length-2)));let best=null,bs=0;
  (typeof HELP!=='undefined'?HELP:[]).forEach((h,i)=>{const hay=(h[1]+' '+(h[2]||'')).toLowerCase().replace(/ё/g,'е');const hw=hay.split(/[^a-zа-я0-9]+/);const s=words.filter(w=>hw.some(x=>x.startsWith(w))).length;if(s>bs){bs=s;best=i}});
  if(bs<Math.min(2,words.length))best=null;
  if(best!=null)return{say:HELP[best][2]||HELP[best][1],help:best};
  return{say:'Этого я пока не знаю. Выбери вопрос из списка ниже — или спроси по-другому.'}}
function ixRun(acts,say){acts=acts||[];const hl=acts.find(a=>a.type==='highlight'&&IXT[a.target]);
  setTimeout(()=>{for(const a of acts){try{
    if(a.type==='open'&&a!==hl){closeSheet();show(a.to==='cal'?'cal':a.to)}
    else if(a.type==='search'){closeSheet();show('map');setTimeout(()=>{const i=$('#msearch');if(!i)return;i.value=a.query;i.dispatchEvent(new Event('input',{bubbles:true}));if(window.__mapSearch)__mapSearch.run(false)},250)}
    else if(a.type==='tutorial'){closeSheet();if(typeof t3Start==='function')t3Start()}
    else if(a.type==='new_meeting'){closeSheet();show('map');setTimeout(()=>$('#add')&&$('#add').click(),250)}}catch(e){}}
    // подсветка: текст, голос и рамка показываются одновременно (guide)
    if(hl){const [scr,sel]=IXT[hl.target];guide([{go:()=>show(scr),sel,t:hl.text&&hl.text.length>8?hl.text:say}])}},hl?350:600)}
function ixMsg(role,text,extra){const log=$('#ixlog');if(!log)return;const d=document.createElement('div');d.className='ixm '+(role==='user'?'me':'ix');d.textContent=text;if(extra)d.append(extra);log.append(d);log.scrollTop=log.scrollHeight}
async function ixAsk(q){q=q.trim().slice(0,500);if(!q||IXAI.busy)return;IXAI.busy=true;ixMsg('user',q);const st=$('#ixst');if(st)st.textContent='Ихти думает…';
  let res=null;
  {try{const ac=new AbortController();const tm=setTimeout(()=>ac.abort(),12000);
    const r=await fetch('/api/ihti',{method:'POST',credentials:'same-origin',signal:ac.signal,headers:{'content-type':'application/json'},
      body:JSON.stringify({q,screen:ixScreen(),history:IXAI.hist.slice(-6),guest:isGuest(),lang:store.get('lang','ru')})});clearTimeout(tm);
    const j=await r.json().catch(()=>null);if(r.ok&&j&&j.say){res=j;IXAI.state=true;IXAI.why=''}else{IXAI.state=false;IXAI.why=ixWhy(j)||('HTTP '+r.status)}}catch(e){IXAI.state=false;IXAI.why='нет связи с сервером'}}
  const ai=!!res;if(!res)res=ixLocal(q);
  IXAI.hist.push({role:'user',content:q},{role:'assistant',content:res.say});IXAI.hist=IXAI.hist.slice(-8);
  let extra=null;if(res.help!=null&&HELP[res.help]&&HELP[res.help][4]){extra=document.createElement('button');extra.className='btn soft ixmb';extra.textContent=HELP[res.help][3]||'Показать';extra.onclick=()=>{closeSheet();HELP[res.help][4]()}}
  ixMsg('ix',res.say,extra);if(st)st.textContent=ai?'Отвечает ИИ · '+(res.model||'').replace('openai/',''):ixStatus(false);
  const hasHl=(res.actions||[]).some(a=>a.type==='highlight');if(!hasHl)try{ixSpeak(res.say)}catch(e){}
  if(res.actions&&res.actions.length)ixRun(res.actions,res.say);IXAI.busy=false}
const vAiHelp=openHelp;openHelp=function(){vAiHelp();const sh=$('#sheet');if(!sh||$('#ixai'))return;const h=sh.querySelector('h2');const head=h&&h.closest('.row');
  const box=document.createElement('div');box.id='ixai';box.className='ixai';
  box.innerHTML=`<div id="ixlog" class="ixlog" aria-live="polite"></div><form id="ixf" class="ixf"><input id="ixq" placeholder="Спроси Ихти о приложении…" maxlength="500" autocomplete="off" enterkeyhint="send" aria-label="Вопрос Ихти"><button class="btn" aria-label="Отправить">➤</button></form><p class="small ixst" id="ixst"></p>`;
  (head||sh.firstElementChild).after(box);
  IXAI.hist.forEach(m=>ixMsg(m.role,m.content));
  $('#ixf').onsubmit=e=>{e.preventDefault();const i=$('#ixq');const v=i.value;i.value='';ixAsk(v)};
  const st=$('#ixst');if(IXAI.state==null){st.textContent='';ixPing().then(ok=>{if($('#ixst')&&!$('#ixst').textContent)$('#ixst').textContent=ixStatus(ok)})}
  else st.textContent=ixStatus(IXAI.state)};
window.openHelp=openHelp;window.ixAsk=ixAsk;window.__ixai=IXAI;window.__HELP=HELP;   // для автотестов подсказок
