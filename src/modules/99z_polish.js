/* ==== Полировка интерфейса (по чек-листу unslop by @heydamir, CC BY 4.0) ====
   Фирменный розово-персиковый градиент остаётся в логотипе, Ихти и главной кнопке «+».
   Эмодзи в элементах управления → линейные иконки одного набора (18 px, обводка 1.6, цвет текста). */
const IP={
  cal:'<rect x="3.5" y="5" width="17" height="15.5" rx="2.5"/><path d="M3.5 10h17M8 3v4M16 3v4"/>',
  inbox:'<path d="M3.5 13.5 6 5.5h12l2.5 8v5a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2z"/><path d="M3.5 13.5h5l1.5 2.5h4l1.5-2.5h5"/>',
  church:'<path d="M12 2.5v4M10 4.5h4M6 21v-8l6-5 6 5v8M3.5 21h17M10 21v-4a2 2 0 0 1 4 0v4"/>',
  sliders:'<path d="M4 7h10M18 7h2M4 17h4M12 17h8"/><circle cx="16" cy="7" r="2"/><circle cx="10" cy="17" r="2"/>',
  pin:'<path d="M12 21s-7-6.2-7-11.5a7 7 0 0 1 14 0C19 14.8 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/>',
  walk:'<circle cx="13" cy="4" r="1.8"/><path d="m9 21 2.5-7.5L14 16v5M8.5 11l2-3.5 3 1 2 3.5h3M11.5 13.5 10 9"/>',
  car:'<path d="M5 17h14v-4.5l-1.8-4.3a2 2 0 0 0-1.8-1.2H8.6a2 2 0 0 0-1.8 1.2L5 12.5z"/><path d="M5 12.5h14"/><circle cx="8" cy="17" r="1.8"/><circle cx="16" cy="17" r="1.8"/>',
  phone:'<path d="M5 4h3.5l1.7 4.3-2.2 1.4a11 11 0 0 0 6.3 6.3l1.4-2.2L20 15.5V19a1.5 1.5 0 0 1-1.6 1.5C10.6 20 4 13.4 3.5 5.6A1.5 1.5 0 0 1 5 4z"/>',
  globe:'<circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17M12 3.5c2.5 2.6 3.5 5.4 3.5 8.5s-1 5.9-3.5 8.5c-2.5-2.6-3.5-5.4-3.5-8.5s1-5.9 3.5-8.5z"/>',
  chat:'<path d="M20.5 11.5a7.5 7.5 0 0 1-11 6.6L4 19.5l1.4-4.7A7.5 7.5 0 1 1 20.5 11.5z"/>',
  play:'<path d="M8 5.5v13l10-6.5z"/>',
  sound:'<path d="M4 9.5v5h3.5L12 18.5v-13L7.5 9.5z"/><path d="M15.5 9a4 4 0 0 1 0 6M18 6.5a7.5 7.5 0 0 1 0 11"/>',
  bell:'<path d="M6 16.5V11a6 6 0 0 1 12 0v5.5l1.5 2h-15z"/><path d="M10 20.5a2 2 0 0 0 4 0"/>',
  hide:'<path d="M3.5 12s3-6 8.5-6 8.5 6 8.5 6-3 6-8.5 6-8.5-6-8.5-6z"/><path d="M4 4l16 16"/>',
  search:'<circle cx="11" cy="11" r="6.5"/><path d="m16 16 4 4"/>',
  plus:'<path d="M12 5v14M5 12h14"/>',
  // категории
  service:'<path d="M12 3v18M7 8h10"/>',
  cell:'<path d="M4 11 12 4.5 20 11M6 9.5V20h12V9.5M10 20v-5h4v5"/>',
  prayer:'<path d="M12 21c-4-3-7-6-7-9.5A4 4 0 0 1 12 9a4 4 0 0 1 7 2.5C19 15 16 18 12 21z"/>',
  bible:'<path d="M5 4.5h11a2 2 0 0 1 2 2V20H7a2 2 0 0 1-2-2z"/><path d="M5 18a2 2 0 0 1 2-2h11M11 7.5v5M9 9.5h4"/>',
  youth:'<path d="M13 3 5 13.5h6L10 21l8-10.5h-6z"/>',
  worship:'<path d="M9 18V5.5l10-2V16"/><circle cx="6.5" cy="18" r="2.5"/><circle cx="16.5" cy="16" r="2.5"/>',
  evangel:'<path d="M4 10v4h3l8 4.5V5.5L7 10z"/><path d="M18 9.5a3.5 3.5 0 0 1 0 5"/>',
  fellowship:'<path d="M5 8.5h11v6a5 5 0 0 1-5 5h-1a5 5 0 0 1-5-5z"/><path d="M16 10h1.5a2.5 2.5 0 0 1 0 5H16M8 3.5v2M11 3.5v2"/>',
  charity:'<path d="M3.5 13.5h3l3 2h3a1.5 1.5 0 0 1 0 3h-4M6.5 20.5h9l5-4.5a1.5 1.5 0 0 0-2-2.2L15 16"/><path d="M14 10.5c-2-1.5-3.5-3-3.5-4.5a2 2 0 0 1 3.5-1.3A2 2 0 0 1 17.5 6c0 1.5-1.5 3-3.5 4.5z"/>',
  nature:'<path d="M5 19c0-8 5-13 14-14-1 9-6 14-14 14z"/><path d="M5 19c3-4 6-6.5 9-8"/>',
  conference:'<rect x="9" y="3.5" width="6" height="10" rx="3"/><path d="M6 11a6 6 0 0 0 12 0M12 17v3.5M9 20.5h6"/>',
  family:'<circle cx="8.5" cy="8" r="2.5"/><circle cx="16" cy="9" r="2"/><path d="M3.5 19a5 5 0 0 1 10 0M13.5 19a3.5 3.5 0 0 1 7 0"/>',
  kids:'<circle cx="12" cy="12" r="8.5"/><path d="M8.5 14a4 4 0 0 0 7 0M9 9.5h.01M15 9.5h.01"/>',
  other:'<circle cx="12" cy="12" r="3"/><circle cx="12" cy="12" r="8.5"/>'};
const icn=(k,sz=18,cls='')=>`<svg class="icn ${cls}" width="${sz}" height="${sz}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${IP[k]||IP.other}</svg>`;
window.icn=icn;

// плитка категории: плоская, тон категории 14 %, линейная иконка цветом категории; «идёт сейчас» — зелёная точка статуса
if(typeof evIcon==='function'){evIcon=function(m,size=48){const k=catOf(m);const c=(CAT_VIS[k]||CAT_VIS.other)[1];const live=stOf(m)==='live';
  return `<span class="evi flat${live?' live':''}" style="--c:${c};width:${size}px;height:${size}px">${icn(IP[k]?k:'other',Math.round(size*.46))}${live?'<i class="evdot"></i>':''}</span>`};window.evIcon=evIcon}

// эмодзи в кнопках и заголовках → иконки (только элементы управления; текст пользователей, стихи и сообщения не трогаем)
const EMO=[[/^📅\s*/,'cal'],[/^✉️\s*/,'inbox'],[/^⛪\s*/,'church'],[/^⚙\s*/,'sliders'],[/^📍\s*/,'pin'],[/^🚶\s*/,'walk'],[/^🚗\s*/,'car'],[/^📞\s*/,'phone'],[/^🌐\s*/,'globe'],
  [/^💬\s*/,'chat'],[/^▶\s*/,'play'],[/^🔊\s*/,'sound'],[/^✨\s*/,'bell'],[/^🫧\s*/,'hide'],[/^🔎\s*/,'search'],[/^🧭\s*/,'pin']];
function deEmoji(root){if(!root)return;root.querySelectorAll('button,a.btn,.chip,h2,h3,b,.small,span,p,label').forEach(el=>{if(el.dataset.icn||el.closest('.ixstory,.pcard,.msg,.bubble,.verse,.tleg'))return;
  const n=el.firstChild;if(!n||n.nodeType!==3)return;for(const [re,k] of EMO){if(re.test(n.nodeValue)){n.nodeValue=n.nodeValue.replace(re,'');el.insertAdjacentHTML('afterbegin',icn(k,16,'lead'));el.dataset.icn=1;break}}})}
window.deEmoji=deEmoji;
const pol=()=>{['#chips','#s-feed','#s-cal','#sheet','#s-profile'].forEach(q=>deEmoji(document.querySelector(q)))};
const mo=new MutationObserver(()=>{clearTimeout(mo.t);mo.t=setTimeout(pol,40)});
['#chips','#s-feed','#s-cal','#sheet','#s-profile'].forEach(q=>{const e=document.querySelector(q);if(e)mo.observe(e,{childList:true,subtree:true})});
setTimeout(()=>{['#s-cal'].forEach(q=>{const e=document.querySelector(q);if(e)mo.observe(e,{childList:true,subtree:true})});pol()},1500);

// одна подсказка за раз: приглашение пройти обучение важнее «новинок»; без ✨ и 🎓
new MutationObserver(()=>{const tips=[...document.querySelectorAll('#ph>.ixnote')];tips.forEach(t=>{if(/^[✨🎓]\s*/u.test(t.textContent))t.textContent=t.textContent.replace(/^[✨🎓]\s*/u,'')});
  if(window.IXD&&IXD.state==='on')tips.forEach(t=>t.remove());
  if(tips.length>1){const keep=tips.find(t=>/Обучение/.test(t.textContent))||tips[0];tips.forEach(t=>{if(t!==keep)t.remove()})}}).observe(document.getElementById('ph')||document.body,{childList:true});
