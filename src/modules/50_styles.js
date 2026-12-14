/* ==== раскладка зон для стилей разделов ==== */
const CAT_VIS={service:['✝️','#7b61ff'],cell:['🏠','#14a3b8'],prayer:['🙏','#5b8cff'],bible:['📖','#c58b3a'],youth:['⚡','#ff7a45'],worship:['🎵','#e2559b'],evangel:['📣','#ff9f1c'],fellowship:['☕','#a8714a'],charity:['🤝','#e5484d'],nature:['🌿','#6a9e2f'],conference:['🎤','#5b6cff'],family:['👨‍👩‍👧','#f08c4b'],kids:['🧸','#e0a400'],other:['✨','#8a8fa0']};
const catOf=m=>m.cat||TYPE2CAT[m.type]||'other';
function evIcon(m,size=48){const [e,c]=CAT_VIS[catOf(m)]||CAT_VIS.other;const live=stOf(m)==='live';
  return `<span class="evi${live?' live':''}" style="--c:${c};width:${size}px;height:${size}px"><span>${e}</span></span>`}
function evRow(m){const st=stOf(m);const where=[m.area,(window.PLACE_RU&&m.place&&m.place!=='other')?PLACE_RU[m.place].replace(/^\S+\s/,''):''].filter(Boolean).join(' · ');
  return `${evIcon(m)}<span class="evt"><b>${esc(m.t)}${!m.srv?' <span class="tag" style="font-size:10px;padding:1px 6px">пример</span>':''}</b><span class="small">${esc(where||'Место не указано')}</span><span class="small evtime${st==='live'?' on':''}">${st==='live'?'● ':''}${esc(timeOf(m))}${myPos&&m.lat!=null?' · '+km(myPos,ll(m)).toFixed(1)+' км':''}</span></span>`}
Object.assign(window,{evIcon,evRow,CAT_VIS});
function zoneFeed(){const fd=$('#s-feed');if(!fd)return;
  // компактные горизонтальные карточки на всю ширину: объёмная цветная иконка слева, текст справа
  fd.querySelectorAll('button.card[data-m]').forEach(c=>{const m=meets.find(x=>x.id===+c.dataset.m);if(!m||c.dataset.ev)return;c.dataset.ev=1;c.classList.add('evc');c.innerHTML=evRow(m)});
  // молитвы и библейские вопросы — свои зоны
  const wrap=(startTest,cls)=>{const h=[...fd.querySelectorAll(':scope > h2')].find(startTest);if(!h||h.closest('.'+cls))return;const sec=document.createElement('section');sec.className=cls;h.before(sec);let n=h;
    while(n){const nx=n.nextElementSibling;sec.append(n);if(!nx||nx.tagName==='H2'||nx.tagName==='SECTION'||(nx.tagName==='DIV'&&nx.querySelector(':scope > .row > h2, :scope > h2')))break;n=nx}};
  wrap(h=>/Стена молитв/.test(h.textContent),'pray-zone');
  if(!realSess()){const ph=fd.querySelector('.pray-zone h2');if(ph&&!ph.querySelector('.tag'))ph.insertAdjacentHTML('beforeend',' <span class="tag" style="font-size:11px">демо-примеры</span>')}wrap(h=>/вопрос|Викторин|Библ/i.test(h.textContent),'bible-zone')}
const v5DrawFeed=drawFeed;drawFeed=function(){v5DrawFeed();try{zoneFeed()}catch(e){}};
window.drawFeed=drawFeed;
/* рабочий режим: никаких примеров с вымышленными цифрами (они остаются только в демо гостя) */
function dropDemo(){if(!realSess())return;const n=meets.length;meets=meets.filter(m=>m.srv||m.tut);if(meets.length!==n){try{drawPins();drawFeedIfOpen()}catch(e){}}}
dropDemo();const v5EnterAs=enterAs;enterAs=function(u){v5EnterAs(u);setTimeout(()=>{dropDemo();syncMeets();try{syncChurches()}catch(e){}},400)};
