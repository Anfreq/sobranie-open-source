/* ==== Звуковая система «Собрания» (SND), 02.12.2026 ====
   Одна архитектура для всех звуков: эффекты, голос Ихти, фон (эмбиенты).
   • Каталог SND_LIB: чтобы добавить звук — положить файл в src/public/sounds/ (имя с хешем) и одну строку сюда.
     Записанные фразы Ихти — та же схема, шина 'voice' (сейчас фразы лежат в assets.js как IHTI_AUDIO и подключены через ix:<ключ>).
   • Шины: voice / music / sfx → master. Громкость каждой и общий выключатель — store('snd'), раздел «Звуки» в профиле.
   • Голос важнее: пока говорит Ихти (наш голос, записанный голос обучения или голос телефона), музыка и эффекты
     приглушаются на −12 дБ, декоративные эффекты не запускаются, второй голос поверх первого не звучит.
   • iPhone/Safari/PWA: один AudioContext (общий с голосом Ихти, actx), запуск только после касания; до касания ничего
     не играет и не грузится. Приветствие — при первом касании, один раз за сеанс. Скрыли приложение — фон замолкает.
   • Файлы грузятся только при первом использовании (не все сразу), кэшируются сервис-воркером в отдельном кэше
     (не пропадают при обновлении приложения) и в памяти; длинный фон выгружается из памяти через минуту после остановки.
   • Без платных API и без внешних библиотек (Howler.js оценён и не нужен: см. навык sobranie-sounds). */
const SND_LIB={
  start:     {f:'sob-start.c256de95.mp3',bus:'sfx',vol:.55},                  // запуск: вода и пузырьки
  bubbles:   {f:'sob-bubbles.f24b09a0.mp3',bus:'sfx',vol:.45,deco:true},
  ihtiAppear:{f:'sob-ihti-appear.143faff4.mp3',bus:'sfx',vol:.35},
  ihtiHide:  {f:'sob-ihti-hide.8cb62275.mp3',bus:'sfx',vol:.3},
  ihtiTap:   {f:'sob-ihti-tap.30851eeb.mp3',bus:'sfx',vol:.22,deco:true},
  message:   {f:'sob-message.947d804a.mp3',bus:'sfx',vol:.4},
  notify:    {f:'sob-notify.35ca32e4.mp3',bus:'sfx',vol:.35},
  success:   {f:'sob-success.46ab2fd6.mp3',bus:'sfx',vol:.35},
  step:      {f:'sob-step.55fa335e.mp3',bus:'sfx',vol:.18,deco:true},
  tree:      {f:'sob-tree.fba3914a.mp3',bus:'music',vol:.5,loop:true,heavy:true}   // «Древо жизни»: листва (ждёт экрана)
};
const SND=(()=>{
  const DEF={on:true,voice:1,music:.6,sfx:.8};
  let S=Object.assign({},DEF,store.get('snd',{}));
  let g=null;                                   // узлы: master, шины, приглушение
  const bufs=new Map(),vbufs=new Map(),loading=new Map(),last=new Map(),live=new Set();let amb=null,voiceSrc=null,speaking=0,unlocked=false,greeted=false,ambWant=null;
  const log=[];const L=(e,x)=>{log.push([Math.round(performance.now()),e,x||'']);if(log.length>200)log.shift()};
  const lowMem=()=>(navigator.deviceMemory||8)<4;
  const reduce=()=>matchMedia('(prefers-reduced-motion: reduce)').matches;
  function ctx(){if(!unlocked)return null;try{if(!actx)unlockAudio()}catch(e){}return (typeof actx!=='undefined'&&actx)||null}
  function graph(){const c=ctx();if(!c)return null;if(g&&g.c===c)return g;
    const m=c.createGain(),mk=()=>{const n=c.createGain();n.connect(m);return n};m.connect(c.destination);
    const voice=mk(),music=mk(),sfx=mk(),duckM=c.createGain(),duckS=c.createGain();duckM.connect(music);duckS.connect(sfx);
    g={c,master:m,voice,music,sfx,duck:{music:duckM,sfx:duckS}};apply(0);return g}
  function apply(t=.08){if(!g)return;const now=g.c.currentTime,set=(p,v)=>{try{p.cancelScheduledValues(now);p.setValueAtTime(p.value,now);p.linearRampToValueAtTime(v,now+t)}catch(e){p.value=v}};
    set(g.master.gain,S.on?1:0);set(g.voice.gain,S.voice);set(g.music.gain,S.music);set(g.sfx.gain,S.sfx)}
  function duck(on){speaking=Math.max(0,speaking+(on?1:-1));if(!g)return;const v=speaking?.25:1,now=g.c.currentTime;   // −12 дБ
    for(const n of [g.duck.music,g.duck.sfx]){try{n.gain.cancelScheduledValues(now);n.gain.setValueAtTime(n.gain.value,now);n.gain.linearRampToValueAtTime(v,now+(speaking?.15:.45))}catch(e){n.gain.value=v}}L(speaking?'duck':'unduck')}
  async function load(id){if(bufs.has(id))return bufs.get(id);const it=SND_LIB[id];if(!it)throw Error('нет звука '+id);if(loading.has(id))return loading.get(id);
    const c=ctx();if(!c)throw Error('звук ещё не разблокирован');
    const p=(async()=>{const r=await fetch('sounds/'+it.f);if(!r.ok)throw Error('sounds '+r.status);const ab=await r.arrayBuffer();
      const b=await new Promise((ok,no)=>c.decodeAudioData(ab,ok,no));bufs.set(id,b);L('load',id);return b})();
    loading.set(id,p);try{return await p}finally{loading.delete(id)}}
  function out(it){const G=graph();return it.bus==='voice'?G.voice:it.bus==='music'?G.duck.music:G.duck.sfx}
  async function play(id,o={}){const it=SND_LIB[id];if(!it||!S.on||!(S[it.bus]>0))return null;
    if(it.deco&&(speaking||reduce()))return L('skip',id+(speaking?':voice':':reduce')),null;                // во время речи — без украшений
    const t=performance.now();if(t-(last.get(id)||0)<150)return L('skip',id+':rate'),null;last.set(id,t);   // не чаще 150 мс
    if(live.size>=4)return L('skip',id+':busy'),null;                                                  // не больше 4 эффектов разом
    if(!graph())return L('skip',id+':locked'),null;
    let b;try{b=await load(id)}catch(e){return L('err',id+': '+e.message),null}
    const G=graph(),s=G.c.createBufferSource(),v=G.c.createGain();s.buffer=b;s.connect(v);v.connect(out(it));
    const now=G.c.currentTime,vol=(o.vol??it.vol)*(reduce()?.7:1),fi=o.fadeIn||0;
    v.gain.setValueAtTime(fi?0:vol,now);if(fi)v.gain.linearRampToValueAtTime(vol,now+fi);
    s.start(now);live.add(s);s.onended=()=>live.delete(s);L('play',id);return s}
  async function ambient(id,on=true){ambWant=on?id:null;const it=SND_LIB[id];
    if(!on||!it||!S.on||!(S.music>0)||lowMem()){if(amb){const a=amb;amb=null;fadeStop(a,1.2);L('amb-off',a.id)}return}
    if(amb&&amb.id===id)return;if(amb){fadeStop(amb,.8);amb=null}if(!graph()||document.hidden)return;
    let b;try{b=await load(id)}catch(e){return L('err',id+': '+e.message)}if(ambWant!==id)return;
    const G=graph(),s=G.c.createBufferSource(),v=G.c.createGain();s.buffer=b;s.loop=true;s.loopStart=.05;s.loopEnd=Math.max(.1,b.duration-.05);   // без щелчка на стыке MP3
    s.connect(v);v.connect(out(it));const now=G.c.currentTime;v.gain.setValueAtTime(0,now);v.gain.linearRampToValueAtTime(it.vol,now+1.5);s.start(now,.05);
    amb={id,s,v};L('amb-on',id)}
  function fadeStop(a,t){try{const now=a.v.context.currentTime;a.v.gain.cancelScheduledValues(now);a.v.gain.setValueAtTime(a.v.gain.value,now);a.v.gain.linearRampToValueAtTime(0,now+t);a.s.stop(now+t+.05)}catch(e){}
    const id=a.id;setTimeout(()=>{if(!amb||amb.id!==id){if(SND_LIB[id]&&SND_LIB[id].heavy)bufs.delete(id)}},60000)}   // длинный фон — из памяти через минуту
  /* голос: одна фраза за раз; новая останавливает прежнюю (наш голос, записанный голос обучения, голос телефона) */
  async function voice(src){if(!S.on||!(S.voice>0))return null;stopVoices();const G=graph();if(!G)return null;
    let b;try{if(SND_LIB[src])b=await load(src);else{const u=String(src).startsWith('ix:')&&typeof IHTI_AUDIO!=='undefined'?IHTI_AUDIO[String(src).slice(3)]:src;
      if(!vbufs.has(u)){const ab=await (await fetch(u)).arrayBuffer();vbufs.set(u,await new Promise((ok,no)=>G.c.decodeAudioData(ab,ok,no)));if(vbufs.size>6)vbufs.delete(vbufs.keys().next().value)}b=vbufs.get(u)}}catch(e){L('err','voice: '+e.message)}
    if(!b)return null;const s=G.c.createBufferSource();s.buffer=b;s.connect(G.voice);duck(true);voiceSrc=s;s.onended=()=>{if(voiceSrc===s)voiceSrc=null;duck(false)};s.start();L('voice',String(src).slice(0,40));return s}
  function stopVoices(){if(voiceSrc){try{voiceSrc.stop()}catch(e){}voiceSrc=null}}
  function set(k,v){if(!(k in DEF))return;S[k]=k==='on'?!!v:Math.max(0,Math.min(1,+v));store.set('snd',S);apply();
    if(k==='on'||k==='music'){if(!S.on||!(S.music>0)){if(amb){fadeStop(amb,.6);amb=null}}else if(ambWant)ambient(ambWant,true)}
    if(k==='on'&&!S.on){stopVoices();try{if(window.tHush)tHush()}catch(e){}try{speechSynthesis.cancel()}catch(e){}}try{sndEl()}catch(e){}L('set',k+'='+S[k])}
  // первое касание: разблокировать звук; приветствие — один раз за сеанс
  function onGesture(){if(unlocked)return;unlocked=true;try{unlockAudio()}catch(e){}graph();
    try{greeted=sessionStorage.getItem('sob_greet')==='1'}catch(e){}
    if(!greeted){greeted=true;try{sessionStorage.setItem('sob_greet','1')}catch(e){}setTimeout(()=>{if(!speaking)play('start')},60)}}
  ['pointerup','touchend','click','keydown'].forEach(ev=>document.addEventListener(ev,onGesture,{passive:true,capture:true}));
  // свернули приложение — фон замолкает; вернулись — продолжается (если был включён)
  document.addEventListener('visibilitychange',()=>{if(document.hidden){if(amb){const a=amb;amb=null;fadeStop(a,.3);L('amb-hidden',a.id)}}else if(ambWant)ambient(ambWant,true)});
  return {play,ambient,voice,stopVoices,set,get:()=>Object.assign({},S),duck,lib:SND_LIB,log,_state:()=>({unlocked,speaking,amb:amb&&amb.id,loaded:[...bufs.keys()],live:live.size,ctx:!!g})}
})();
window.SND=SND;

/* --- голоса, которые уже есть в приложении: приглушение фона и «один голос за раз» --- */
const SND_EL=[];   // голосовые элементы приложения: громкость голоса и общий выключатель действуют и на них (iOS не даёт менять громкость элемента — там только вкл/выкл)
function sndEl(){const s=SND.get();for(const a of SND_EL){try{a.muted=!s.on||!(s.voice>0);a.volume=Math.max(0,Math.min(1,s.voice))}catch(e){}}}
(()=>{const watch=a=>{if(!a||a.__snd)return;a.__snd=1;SND_EL.push(a);let on=false;const st=v=>{if(v!==on){on=v;SND.duck(v)}};
    a.addEventListener('playing',()=>{SND.stopVoices();st(true)});['pause','ended','emptied','error'].forEach(e=>a.addEventListener(e,()=>st(false)))};
  try{watch(window.tAudio)}catch(e){}try{if(typeof VA!=='undefined')watch(VA)}catch(e){}
  sndEl();
  if(window.speechSynthesis&&!speechSynthesis.__snd){const ss=speechSynthesis,sp=ss.speak.bind(ss);ss.__snd=1;
    ss.speak=u=>{const S0=SND.get();if(!S0.on||!(S0.voice>0))return;try{u.volume=Math.min(u.volume??1,S0.voice)}catch(e){}let on=false;const st=v=>{if(v!==on){on=v;SND.duck(v)}};try{u.addEventListener('start',()=>{SND.stopVoices();st(true)});u.addEventListener('end',()=>st(false));u.addEventListener('error',()=>st(false))}catch(e){}return sp(u)}}})();

/* --- где звучит --- */
// успешные действия и уведомления — по тем же сообщениям, что видит человек (toast «… ✓» и «🔔 …»)
{const vT=toast;toast=function(t){try{const s=String(t);if(s.startsWith('🔔'))SND.play('notify');else if(/✓\s*$|✓\s/.test(s))SND.play('success')}catch(e){}return vT.apply(this,arguments)};window.toast=toast}
// Ихти: появление, исчезновение, касание
{const vS=window.ixShow,vH=window.ixHide;if(vS)window.ixShow=ixShow=function(){SND.play('ihtiAppear');return vS.apply(this,arguments)};
 if(vH)window.ixHide=ixHide=function(){SND.play('ihtiHide');return vH.apply(this,arguments)};
 const ih=document.getElementById('ihelp');if(ih)ih.addEventListener('click',()=>SND.play('ihtiTap'))}
// обучение: мягкий звук перехода между шагами (во время речи не звучит — голос важнее)
if(typeof t3Go==='function'){const vG=t3Go;t3Go=function(){SND.play('step');return vG.apply(this,arguments)}}

/* --- раздел «Звуки» в профиле --- */
function sndCard(){const s=SND.get(),row=(k,t)=>`<label class="snd-row"><span>${t}</span><input type="range" min="0" max="100" step="5" value="${Math.round(s[k]*100)}" data-snd="${k}" aria-label="${t}"></label>`;
  const d=document.createElement('section');d.className='card snd-card';d.id='sndcard';
  d.innerHTML=`<label class="row" style="margin:0"><span class="grow"><b>Звуки приложения</b><br><span class="small">Вода, Ихти, уведомления. Голос Ихти приглушает остальное.</span></span><input type="checkbox" class="sw" id="sndon" ${s.on?'checked':''} aria-label="Звуки приложения"></label>
    <div class="snd-vols"${s.on?'':' hidden'}>${row('voice','Голос Ихти')}${row('music','Фон и музыка')}${row('sfx','Звуковые эффекты')}</div>`;
  d.querySelector('#sndon').onchange=e=>{SND.set('on',e.target.checked);d.querySelector('.snd-vols').hidden=!e.target.checked;if(e.target.checked)SND.play('bubbles')};
  d.querySelectorAll('[data-snd]').forEach(r=>r.onchange=()=>{SND.set(r.dataset.snd,r.value/100);if(r.dataset.snd==='sfx')SND.play('ihtiTap')});
  return d}
if(typeof drawProfile==='function'){const vD=drawProfile;drawProfile=function(){const r=vD.apply(this,arguments);try{const S=document.getElementById('s-profile');
    if(S&&!document.getElementById('sndcard')){const pix=document.getElementById('pix');const c=sndCard();if(pix&&pix.parentElement)pix.after(c);else S.appendChild(c)}}catch(e){console.error('snd card',e)}return r};window.drawProfile=drawProfile}
