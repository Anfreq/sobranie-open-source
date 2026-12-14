/* ==== Этап 1: профиль в стиле Instagram + просмотр и редактирование аватарки + ссылка и QR профиля ====
   Ничего из существующего не удаляется: все прежние блоки профиля переставляются, а настройки и действия
   переезжают в меню «Настройки и действия» (кнопка слева вверху). */
const PF_IC={
  menu:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"><path d="M4 7h16M4 12h16M4 17h16"/></svg>',
  search:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"><circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/></svg>',
  bell:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M6 16V11a6 6 0 0 1 12 0v5l1.5 2h-15z"/><path d="M10 20.5a2 2 0 0 0 4 0"/></svg>',
  share:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12 15V4M8 8l4-4 4 4"/><path d="M5 12v6.5A1.5 1.5 0 0 0 6.5 20h11a1.5 1.5 0 0 0 1.5-1.5V12"/></svg>',
  link:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M10 14a4.5 4.5 0 0 0 6.4 0l3-3a4.5 4.5 0 0 0-6.4-6.4l-1 1"/><path d="M14 10a4.5 4.5 0 0 0-6.4 0l-3 3a4.5 4.5 0 0 0 6.4 6.4l1-1"/></svg>',
  qr:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"><rect x="4" y="4" width="6" height="6" rx="1"/><rect x="14" y="4" width="6" height="6" rx="1"/><rect x="4" y="14" width="6" height="6" rx="1"/><path d="M14 14h2v2h-2zM18 18h2v2h-2zM14 18h2M18 14h2" stroke-linecap="round"/></svg>',
  pencil:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M4 20h4L19 9a2.8 2.8 0 0 0-4-4L4 16z"/><path d="M13.5 6.5l4 4"/></svg>',
  cal:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="5" width="16" height="15" rx="3"/><path d="M4 10h16M9 3v4M15 3v4"/></svg>',
  chev:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 6l6 6-6 6"/></svg>',
  back:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M15 6l-6 6 6 6"/></svg>',
  x:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M6 6l12 12M18 6L6 18"/></svg>',
  img:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect x="3.5" y="4.5" width="17" height="15" rx="3"/><circle cx="9" cy="10" r="1.8"/><path d="M20 16l-5-5-8 8.5"/></svg>',
  cam:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M4 8.5A1.5 1.5 0 0 1 5.5 7H8l1.5-2h5L16 7h2.5A1.5 1.5 0 0 1 20 8.5v9a1.5 1.5 0 0 1-1.5 1.5h-13A1.5 1.5 0 0 1 4 17.5z"/><circle cx="12" cy="13" r="3.5"/></svg>',
  trash:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M5 7h14M10 7V5h4v2M7 7l1 13h8l1-13"/></svg>'};
const pfI=k=>PF_IC[k];

/* ---- ссылка на профиль: …/#u=ник (или id) ---- */
function profileLink(p){const id=p&&(p.nick||p.uid);return id?location.origin+location.pathname+'#u='+encodeURIComponent(id):''}
function myProfileRef(){const P=prof();return{nick:P.nick||null,uid:realSess()?me():null,name:P.name||(user&&user.name)||'',photo:P.photo||null}}
async function shareProfile(p){const url=profileLink(p);if(!url)return toast('Ссылка появится после входа по почте');const text=`${p.name||'Профиль'} в приложении «Собрание»`;
  if(navigator.share){try{await navigator.share({title:text,text,url});return}catch(e){if(e&&e.name==='AbortError')return}}copyLink(url)}
function copyLink(url){if(!url)return toast('Ссылка появится после входа по почте');const ok=()=>toast('Ссылка скопирована ✓');
  try{navigator.clipboard.writeText(url).then(ok,()=>fallback())}catch(e){fallback()}
  function fallback(){const t=document.createElement('textarea');t.value=url;t.setAttribute('readonly','');t.style.cssText='position:fixed;left:-999px;top:0';document.body.appendChild(t);t.select();t.setSelectionRange(0,url.length);let r=false;try{r=document.execCommand('copy')}catch(e){}t.remove();r?ok():toast(url)}}
// открытие профиля по ссылке #u=… (после входа)
function pfLinkCheck(){const m=location.hash.match(/(?:^#|&)u=([^&]+)/);if(!m)return;const ref=decodeURIComponent(m[1]);let tries=0;
  history.replaceState(null,'',location.pathname+location.search);
  const go=async()=>{if(++tries>90)return;const L=$('#login');const ready=typeof user!=='undefined'&&user&&(!L||L.classList.contains('off'));if(!ready)return setTimeout(go,1000);
    let uid=/^[0-9a-f-]{36}$/i.test(ref)?ref:null;if(!uid){const r=await cloud('profiles_public?select=uid&nick=eq.'+encodeURIComponent(ref.toLowerCase())+'&limit=1');uid=r&&r[0]&&r[0].uid}
    if(!uid)return toast('Профиль по ссылке не найден');if(realSess()&&uid===me())return show('profile');openUser(uid)};
  setTimeout(go,1200)}
pfLinkCheck();window.addEventListener('hashchange',pfLinkCheck);

/* ---- полноэкранный просмотр аватарки ---- */
function avaLetter(name){return esc(((name||'Г').trim()[0]||'Г').toUpperCase())}
function openAvatar(p,fromEl,own){$('#avv')?.remove();const v=document.createElement('div');v.id='avv';v.setAttribute('role','dialog');v.setAttribute('aria-label','Фото профиля');
  v.innerHTML=`<div class="avv-bg"></div><button class="avv-x" aria-label="Закрыть">${pfI('x')}</button>
   <div class="avv-photo">${p.photo?`<img src="${esc(p.photo)}" alt="Фото профиля">`:`<span>${avaLetter(p.name)}</span>`}
     ${own?`<button class="avv-pen" aria-label="Изменить фото">${pfI('pencil')}</button>`:''}</div>
   <p class="avv-name">${esc(p.name||'')}${p.nick?`<br><span>@${esc(p.nick)}</span>`:''}</p>
   <div class="avv-acts">
     <button data-a="share"><i>${pfI('share')}</i><span>Поделиться</span></button>
     <button data-a="copy"><i>${pfI('link')}</i><span>Ссылка</span></button>
     <button data-a="qr"><i>${pfI('qr')}</i><span>QR-код</span></button>
     ${own?`<button data-a="edit"><i>${pfI('pencil')}</i><span>Фото</span></button>`:''}</div>`;
  document.body.appendChild(v);const ph=v.querySelector('.avv-photo');
  // плавное увеличение из маленькой аватарки
  const reduce=matchMedia('(prefers-reduced-motion: reduce)').matches;
  if(fromEl&&!reduce){const a=fromEl.getBoundingClientRect(),b=ph.getBoundingClientRect();const k=a.width/b.width;
    ph.style.transform=`translate(${a.left+a.width/2-(b.left+b.width/2)}px,${a.top+a.height/2-(b.top+b.height/2)}px) scale(${k})`;ph.style.transition='none';void ph.offsetWidth;ph.style.transition='';ph.style.transform=''}
  requestAnimationFrame(()=>v.classList.add('on'));
  const close=()=>{if(!v.isConnected)return;v.classList.remove('on');if(fromEl&&!reduce&&fromEl.isConnected){const a=fromEl.getBoundingClientRect(),b=ph.getBoundingClientRect();ph.style.transform=`translate(${a.left+a.width/2-(b.left+b.width/2)}px,${a.top+a.height/2-(b.top+b.height/2)}px) scale(${a.width/b.width})`}
    setTimeout(()=>v.remove(),reduce?0:300);document.removeEventListener('keydown',esc_)};
  const esc_=e=>{if(e.key==='Escape')close()};document.addEventListener('keydown',esc_);
  v.querySelector('.avv-bg').onclick=close;v.querySelector('.avv-x').onclick=close;v.addEventListener('click',e=>{if(e.target===v)close()});
  // жест: смахнуть вниз — закрыть
  let sy=null;v.addEventListener('pointerdown',e=>{if(e.target.closest('button'))return;sy=e.clientY});v.addEventListener('pointermove',e=>{if(sy==null)return;const d=Math.max(0,e.clientY-sy);ph.style.transition='none';ph.style.transform=`translateY(${d}px) scale(${1-Math.min(d,300)/1500})`;v.style.setProperty('--avd',String(1-Math.min(d,300)/400))});
  const up=e=>{if(sy==null)return;const d=e.clientY-sy;sy=null;ph.style.transition='';v.style.removeProperty('--avd');if(d>90)close();else ph.style.transform=''};v.addEventListener('pointerup',up);v.addEventListener('pointercancel',up);
  v.querySelector('.avv-acts').onclick=e=>{const b=e.target.closest('[data-a]');if(!b)return;const a=b.dataset.a;
    if(a==='share')shareProfile(p);if(a==='copy')copyLink(profileLink(p));if(a==='qr')openQR(p);if(a==='edit')photoMenu(()=>{close()})};
  if(own)v.querySelector('.avv-pen').onclick=()=>photoMenu(()=>close())}
window.openAvatar=openAvatar;

/* ---- QR-код профиля ---- */
function openQR(p){const url=profileLink(p);if(!url)return toast('QR-код появится после входа по почте');$('#avqr')?.remove();
  let cv;try{cv=QR.canvas(url,8,4)}catch(e){return toast('Не получилось создать QR-код')}
  const w=document.createElement('div');w.id='avqr';w.innerHTML=`<div class="avq-card"><button class="avv-x" aria-label="Закрыть">${pfI('x')}</button>
    <div class="avq-code"></div><p class="avq-name">${esc(p.name||'')}${p.nick?` · @${esc(p.nick)}`:''}</p><p class="small avq-url">${esc(url)}</p>
    <div class="row" style="gap:8px;margin-top:12px"><button class="btn soft grow" data-q="save">Сохранить</button><button class="btn grow" data-q="share">Поделиться</button></div></div>`;
  w.querySelector('.avq-code').appendChild(cv);cv.setAttribute('role','img');cv.setAttribute('aria-label','QR-код ссылки на профиль');document.body.appendChild(w);requestAnimationFrame(()=>w.classList.add('on'));
  const close=()=>{w.classList.remove('on');setTimeout(()=>w.remove(),250)};w.onclick=e=>{if(e.target===w)close()};w.querySelector('.avv-x').onclick=close;
  w.querySelector('[data-q=save]').onclick=()=>{const a=document.createElement('a');a.href=cv.toDataURL('image/png');a.download='sobranie-qr-'+(p.nick||'profile')+'.png';document.body.appendChild(a);a.click();a.remove()};
  w.querySelector('[data-q=share]').onclick=()=>cv.toBlob(async b=>{const f=new File([b],'sobranie-qr.png',{type:'image/png'});
    if(navigator.canShare&&navigator.canShare({files:[f]})){try{await navigator.share({files:[f],title:'QR-код профиля',text:url});return}catch(e){if(e&&e.name==='AbortError')return}}shareProfile(p)},'image/png')}
window.openQR=openQR;

/* ---- фото: галерея, камера, кадрирование, удаление ---- */
function photoMenu(after){if(isGuest())return needAcc('Добавлять фото профиля');const P=prof();
  sheet(`<h2 style="margin-top:0">Фото профиля</h2>
   <button class="pf-row" id="phg"><i>${pfI('img')}</i><span class="grow">${P.photo?'Заменить из галереи':'Выбрать из галереи'}</span>${pfI('chev')}</button>
   <button class="pf-row" id="phc"><i>${pfI('cam')}</i><span class="grow">Сделать фото</span>${pfI('chev')}</button>
   ${P.photo?`<button class="pf-row" id="phz"><i>${pfI('pencil')}</i><span class="grow">Масштаб и кадр</span>${pfI('chev')}</button>
   <button class="pf-row danger" id="phd"><i>${pfI('trash')}</i><span class="grow">Удалить фото</span></button>`:''}`);
  const pick=cap=>{const i=document.createElement('input');i.type='file';i.accept='image/*';if(cap)i.setAttribute('capture','user');i.style.display='none';document.body.appendChild(i);
    i.onchange=()=>{const f=i.files&&i.files[0];i.remove();if(!f)return;const r=new FileReader();r.onload=()=>{closeSheet();cropPhoto(r.result,after)};r.readAsDataURL(f)};i.click()};
  $('#phg').onclick=()=>pick(false);$('#phc').onclick=()=>pick(true);
  if($('#phz'))$('#phz').onclick=()=>{closeSheet();cropPhoto(P.photo,after)};
  if($('#phd'))$('#phd').onclick=()=>{sheet(`<h2 style="margin-top:0">Удалить фото?</h2><p>Вместо фото будет показана первая буква имени. Новое фото можно добавить в любой момент.</p>
     <div class="row" style="gap:8px"><button class="btn soft grow" id="phno">Отмена</button><button class="btn grow" id="phyes" style="background:#e0334f">Удалить</button></div>`);
    $('#phno').onclick=()=>photoMenu(after);$('#phyes').onclick=()=>{saveProf({...prof(),photo:null});closeSheet();toast('Фото удалено');if(after)after();drawProfile()}}}
window.photoMenu=photoMenu;
function cropPhoto(src,after){$('#avcrop')?.remove();const w=document.createElement('div');w.id='avcrop';
  w.innerHTML=`<div class="avc-top"><button class="lnk" id="avcno">Отмена</button><b>Масштаб и кадр</b><button class="lnk" id="avcok" style="font-weight:700">Готово</button></div>
   <div class="avc-stage"><img alt="" draggable="false"><div class="avc-mask"></div></div>
   <div class="avc-zoom"><span>−</span><input type="range" id="avcz" min="1" max="4" step="0.01" value="1" aria-label="Масштаб"><span>+</span></div>
   <p class="small" style="text-align:center;margin:8px 0 0">Двигай фото пальцем, меняй масштаб ползунком или двумя пальцами</p>`;
  document.body.appendChild(w);requestAnimationFrame(()=>w.classList.add('on'));
  const img=w.querySelector('img'),stage=w.querySelector('.avc-stage'),zr=$('#avcz');let S=0,iw=0,ih=0,z=1,x=0,y=0,base=1;
  const clamp=()=>{const sw=iw*base*z,sh=ih*base*z;x=Math.min(0,Math.max(S-sw,x));y=Math.min(0,Math.max(S-sh,y))};
  const paint=()=>{clamp();img.style.width=iw*base*z+'px';img.style.height=ih*base*z+'px';img.style.transform=`translate(${x}px,${y}px)`};
  img.onload=()=>{S=stage.clientWidth;iw=img.naturalWidth;ih=img.naturalHeight;base=S/Math.min(iw,ih);x=(S-iw*base)/2;y=(S-ih*base)/2;paint()};img.src=src;
  const zoomTo=(nz,cx,cy)=>{nz=Math.min(4,Math.max(1,nz));const k=nz/z;x=cx-(cx-x)*k;y=cy-(cy-y)*k;z=nz;zr.value=z;paint()};
  zr.oninput=()=>zoomTo(+zr.value,S/2,S/2);
  const pts=new Map();let last=null,pinch=null;
  stage.addEventListener('pointerdown',e=>{stage.setPointerCapture(e.pointerId);pts.set(e.pointerId,{x:e.clientX,y:e.clientY});if(pts.size===2){const [a,b]=[...pts.values()];pinch={d:Math.hypot(a.x-b.x,a.y-b.y),z}}else last={x:e.clientX,y:e.clientY}});
  stage.addEventListener('pointermove',e=>{if(!pts.has(e.pointerId))return;pts.set(e.pointerId,{x:e.clientX,y:e.clientY});
    if(pts.size===2&&pinch){const [a,b]=[...pts.values()],r=stage.getBoundingClientRect();zoomTo(pinch.z*Math.hypot(a.x-b.x,a.y-b.y)/pinch.d,(a.x+b.x)/2-r.left,(a.y+b.y)/2-r.top)}
    else if(last){x+=e.clientX-last.x;y+=e.clientY-last.y;last={x:e.clientX,y:e.clientY};paint()}});
  const end=e=>{pts.delete(e.pointerId);if(pts.size<2)pinch=null;last=pts.size===1?{...[...pts.values()][0]}:null};stage.addEventListener('pointerup',end);stage.addEventListener('pointercancel',end);
  const close=()=>{w.classList.remove('on');setTimeout(()=>w.remove(),250)};
  $('#avcno').onclick=close;
  $('#avcok').onclick=()=>{if(!S)return;const O=480,c=document.createElement('canvas');c.width=c.height=O;const g=c.getContext('2d');const k=O/S;
    g.drawImage(img,x*k,y*k,iw*base*z*k,ih*base*z*k);const data=c.toDataURL('image/jpeg',.85);saveProf({...prof(),photo:data});close();toast('Фото обновлено ✓');if(after)after();drawProfile()}}
window.cropPhoto=cropPhoto;

/* ---- раскладка профиля ---- */
function pfCollapse(id,title,sub,content,open){const d=document.createElement('section');d.className='pf-coll'+(open?' open':'');d.id=id;
  d.innerHTML=`<button class="pf-coll-h" aria-expanded="${open?'true':'false'}"><span class="grow"><b>${title}</b>${sub?`<span class="small">${sub}</span>`:''}</span><i class="pf-chev">${pfI('chev')}</i></button><div class="pf-coll-b"></div>`;
  const b=d.querySelector('.pf-coll-b');content.forEach(n=>n&&b.appendChild(n));
  d.querySelector('.pf-coll-h').onclick=()=>{const o=!d.classList.contains('open');d.classList.toggle('open',o);d.querySelector('.pf-coll-h').setAttribute('aria-expanded',String(o));store.set('pfc_'+id,o)};
  return d}
function pfMenuOpen(){const m=$('#pfmenu');if(!m)return;m.classList.add('on');m.setAttribute('aria-hidden','false');m.scrollTop=0}
function pfMenuClose(){const m=$('#pfmenu');if(!m)return;m.classList.remove('on');m.setAttribute('aria-hidden','true')}
window.pfMenuOpen=pfMenuOpen;
// колокольчик уведомлений — только в профиле, справа вверху (тот же элемент #bell, счётчик и функции сохранены)
function pfBellPlace(){try{if(typeof paintBell==='function')paintBell()}catch(e){}const b=$('#bell'),slot=$('#pfbellslot');if(b&&slot&&b.parentElement!==slot)slot.appendChild(b)}
window.pfBellPlace=pfBellPlace;
function pfBellDot(){const b=$('#pfbell');if(!b)return;const n=(typeof notifs!=='undefined'?notifs:[]).filter(x=>!x.read).length;b.classList.toggle('dot',n>0)}

function pfLayout(){const S=$('#s-profile');if(!S||S.querySelector('.pf-head'))return;const P=prof(),u=user||{name:'Гость'};
  const kids=[...S.children];const take=n=>{if(n&&n.parentElement)n.remove();return n||null};
  const cardBy=t=>[...S.querySelectorAll('.card')].find(c=>{const s=c.querySelector(':scope>span.small');return s&&s.textContent.trim()===t});
  const h2By=t=>[...S.querySelectorAll('h2')].find(h=>h.textContent.trim()===t);
  // декоративные настройки, которые ничего не делали (согласовано: убрать / вернутся рабочими на этапе 5)
  const deco=[];const hide=$('#hide');if(hide){deco.push(hide.closest('.card'));const nx=hide.closest('.card').nextElementSibling;if(nx&&nx.querySelector('input[aria-label="Адрес только одобренным"]'))deco.push(nx);deco.push(h2By('Безопасность'))}
  ['Собрания моей церкви','Стих дня','Служение рядом'].forEach(a=>{const i=S.querySelector(`input[aria-label="${a}"]`);if(i)deco.push(i.closest('.card'))});deco.push(h2By('Уведомления'));
  deco.forEach(n=>n&&n.remove());
  const cover=S.querySelector('.pcover');const name=S.querySelector('h1');const center=name&&name.parentElement;
  const nick=center&&(center.querySelector('p.nick')||center.querySelector('#pnick'));const roleLine=center&&[...center.querySelectorAll(':scope>p.small')].find(p=>!p.classList.contains('nick'));
  const soc=center&&[...center.children].find(c=>c.querySelector&&c.querySelector('a.sico'));
  const stats=$('#nfr')&&$('#nfr').closest('.row');const pedit=$('#pedit');const psearch=$('#psearch'),pcal=$('#pcal');
  const fill=$('#pfill')&&$('#pfill').closest('.card');const about=cardBy('О себе'),mins=cardBy('Моё служение'),verse=cardBy('Любимый стих'),langs=cardBy('Языки');
  const awH=h2By('Награды'),aw=$('#awards');const pvCard=S.querySelector('.card.pv:not(#pix)'),pvH=h2By('Приватность');const pix=$('#pix'),pixH=h2By('Помощник Ихти');
  const tosrv=$('#tosrv')&&$('#tosrv').closest('.card');const subs=h2By('Для подписчиков');const subsBox=subs&&subs.parentElement!==S?take(subs.parentElement):null;if(subsBox)subsBox.classList.add('pf-subs');
  const freq=$('#freq');
  // --- шапка
  const top=document.createElement('div');top.className='pf-top';
  top.innerHTML=`<button class="pf-ib" id="pfmenub" aria-label="Настройки и действия">${pfI('menu')}</button><span class="grow"></span>
    <button class="pf-ib" id="pfsearch" aria-label="Найти людей">${pfI('search')}</button><span id="pfbellslot"></span>`;
  const head=document.createElement('div');head.className='pf-head';
  head.innerHTML=`<button class="pf-ava" id="pfava" aria-label="Открыть фото профиля">${P.photo?`<img src="${esc(P.photo)}" alt="">`:`<span>${avaLetter(P.name||u.name)}</span>`}</button><div class="pf-hr"></div>`;
  const hr=head.querySelector('.pf-hr');const nm=document.createElement('div');nm.className='pf-name';nm.innerHTML=`<h1>${esc(P.name||u.name)}</h1>`;hr.appendChild(nm);
  if(nick){take(nick);nm.appendChild(nick)}
  if(stats){take(stats);stats.classList.add('pf-stats');hr.appendChild(stats)}
  const info=document.createElement('div');info.className='pf-info';
  if(roleLine){take(roleLine);info.appendChild(roleLine)}
  [about,mins,verse,langs].forEach(n=>{if(n){take(n);info.appendChild(n)}});if(soc){take(soc);soc.classList.add('pf-soc');info.appendChild(soc)}
  if(fill){take(fill);info.appendChild(fill)}if(tosrv){take(tosrv);info.appendChild(tosrv)}
  // --- плоды служения: горизонтальная лента
  const awards=document.createElement('section');awards.className='pf-awards';if(aw){take(awH);take(aw);awards.innerHTML='<div class="pf-sec-h"><b>Плоды служения</b></div>';aw.classList.add('pf-aw-row');awards.appendChild(aw)}
  // --- кнопки
  const acts=document.createElement('div');acts.className='pf-acts';
  if(pedit){take(pedit);pedit.className='btn soft grow';pedit.removeAttribute('style');pedit.textContent=isGuest()?'Зарегистрироваться':'Редактировать';acts.appendChild(pedit)}
  const shb=document.createElement('button');shb.className='btn soft grow';shb.id='pfshare';shb.textContent='Поделиться';acts.appendChild(shb);
  const calb=document.createElement('button');calb.className='pf-row pf-cal';calb.id='pfcal';calb.innerHTML=`<i>${pfI('cal')}</i><span class="grow"><b>Мой календарь собраний</b><span class="small">Мои собрания, ячейки и записи</span></span>${pfI('chev')}`;
  if(pcal)take(pcal);if(psearch)take(psearch);
  // --- приватность и Ихти — раскрывающиеся блоки
  const pvBlock=pvCard?pfCollapse('pfpriv','Настройки приватности','Профиль, подписчики, сообщения, блокировки',[take(pvCard)],store.get('pfc_pfpriv',false)):null;if(pvH)pvH.remove();
  let ixBlock=null;if(pix){take(pix);if(pixH)pixH.remove();const extra=document.createElement('div');extra.className='pf-ix-acts';
    extra.innerHTML=`<button class="btn soft grow" id="pfixcall">Позвать Ихти</button><button class="btn soft grow" id="pfixtour">Пройти обучение повторно</button>`;
    ixBlock=pfCollapse('pfix','Настройки помощника Ихти','Показ, голос, подсказки, обучение',[pix,extra],store.get('pfc_pfix',false))}
  // --- всё остальное (служение, тип аккаунта, панель создателя, пригласить, выход, удаление, «скоро»…) — в меню
  const menu=document.createElement('div');menu.id='pfmenu';menu.setAttribute('aria-hidden','true');menu.setAttribute('role','dialog');menu.setAttribute('aria-label','Настройки и действия');
  menu.innerHTML=`<div class="pfm-top"><button class="pf-ib" id="pfmback" aria-label="Назад">${pfI('back')}</button><b>Настройки и действия</b><span style="width:40px"></span></div><div class="pfm-body"></div>`;
  const mb=menu.querySelector('.pfm-body');
  if(cover)cover.remove();if(center&&center.isConnected&&center.parentElement===S){[...center.children].forEach(c=>{if(c!==name)mb.appendChild(c)});center.remove()}
  [...S.children].forEach(n=>mb.appendChild(n));
  [...mb.querySelectorAll(':scope>div')].forEach(d=>{if(!d.textContent.trim()&&!d.querySelector('input,button,select,canvas,img'))d.remove()});
  // сборка
  S.append(top,head,info);if(aw)S.append(awards);S.append(acts);if(subsBox){S.append(subsBox)}S.append(calb);if(freq){take(freq);head.after(freq)}
  if(pvBlock)S.append(pvBlock);if(ixBlock)S.append(ixBlock);
  const old=$('#pfmenu');if(old)old.remove();document.body.appendChild(menu);
  // действия
  $('#pfmenub').onclick=pfMenuOpen;$('#pfmback').onclick=pfMenuClose;
  $('#pfsearch').onclick=()=>{if(typeof openSearch==='function'&&realSess())openSearch();else needAcc('Искать людей')};
  pfBellPlace();
  $('#pfava').onclick=e=>{if(isGuest())return needAcc('Добавлять фото профиля');openAvatar(myProfileRef(),e.currentTarget,true)};
  $('#pfshare').onclick=()=>shareProfile(myProfileRef());
  $('#pfcal').onclick=()=>{try{calF='mine'}catch(e){}show('cal')};
  if($('#pfixcall'))$('#pfixcall').onclick=()=>{try{IXD.summon()}catch(e){ixShow&&ixShow()}const s=$('#pixs');if(s)s.checked=true};
  if($('#pfixtour'))$('#pfixtour').onclick=()=>{if(typeof t3Start==='function')t3Start()};
  // запрос на подписку появляется позже — переносим его под шапку
  if(!pfLayout.mo){pfLayout.mo=new MutationObserver(()=>{const f=$('#freq'),h=$('#s-profile .pf-head');if(f&&h&&f.previousElementSibling!==h)h.after(f)});pfLayout.mo.observe(S,{childList:true,subtree:true})}}
const vPFdraw=drawProfile;drawProfile=function(){vPFdraw.apply(this,arguments);try{pfLayout()}catch(e){console.error('profile layout',e)}};
window.drawProfile=drawProfile;
// меню закрывается при переходе на другой экран
const vPFshow=show;show=function(n){if(n!=='profile')pfMenuClose();return vPFshow.apply(this,arguments)};window.show=show;
// чужой профиль: нажатие на аватарку — полноэкранный просмотр без инструментов редактирования
const vPFuser=openUser;openUser=async function(uid){const r=await vPFuser.apply(this,arguments);const sh=$('#sheet');if(!sh||!uid)return r;
  const av=sh.querySelector('.row>img,.row>.ava,.row>span');const p=await cloud('profiles_public?select=uid,name,nick,photo&uid=eq.'+uid);const pr=(p&&p[0])||{uid};
  if(av&&!av.dataset.avv){av.dataset.avv=1;av.style.cursor='zoom-in';av.setAttribute('role','button');av.setAttribute('aria-label','Открыть фото профиля');av.onclick=()=>openAvatar(pr,av,false)}return r};
window.openUser=openUser;
window.prof=prof;
// колокольчик пересоздаётся при обновлении уведомлений — возвращаем его в профиль
try{const vPB=paintBell;paintBell=function(){const r=vPB.apply(this,arguments);const b=$('#bell'),slot=$('#pfbellslot');if(b&&slot&&b.parentElement!==slot)slot.appendChild(b);return r};window.paintBell=paintBell}catch(e){}
