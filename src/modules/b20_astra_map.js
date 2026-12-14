// «Собрание» — новый интерфейс Astra, этап 3: карточка собрания с фото, поиск с миниатюрами, отклик меток.
// Только оформление под html.ui-astra. Функции, данные и кнопки карточки — прежние (openMeet и обёртки не подменяются).
// Фото: настоящее фото места (#mphoto) — если есть; иначе иллюстрация по типу собрания (наши картинки) с подписью «Иллюстрация».
const astraOn=()=>document.documentElement.classList.contains('ui-astra');
// фото в карточке собрания: вставляется после того, как прежние обёртки openMeet построили карточку
function astraMeetHero(id){if(!astraOn())return;const sh=$('#sheet');if(!sh||!sh.classList.contains('on')||$('#sheet .ah-hero'))return;
  const m=(typeof meets!=='undefined'?meets:[]).find(x=>x.id===id);if(!m||typeof phOf!=='function')return;const h=sh.querySelector('h2');if(!h)return;
  const top=h.previousElementSibling&&h.previousElementSibling.classList.contains('row')?h.previousElementSibling:h;
  const f=document.createElement('figure');f.className='ah-hero';const im=document.createElement('img');im.alt='';im.src=phOf(m);im.decoding='async';
  const cap=document.createElement('figcaption');cap.textContent='Иллюстрация';f.append(im,cap);top.before(f)}
{const vAOpen=openMeet;openMeet=function(id){const r=vAOpen.apply(this,arguments);try{astraMeetHero(id)}catch(e){}return r};window.openMeet=openMeet;}
// миниатюры собраний в результатах поиска
(function(){const box=$('#sres');if(!box)return;const mo=new MutationObserver(()=>{if(!astraOn()||typeof phOf!=='function')return;
  box.querySelectorAll('[data-sr][data-mid]:not([data-ah])').forEach(b=>{b.setAttribute('data-ah','1');const m=(typeof meets!=='undefined'?meets:[]).find(x=>String(x.id)===b.dataset.mid);const ic=b.querySelector('.ic');
    if(!m||!ic)return;ic.classList.add('ah-th');ic.textContent='';const im=document.createElement('img');im.alt='';im.src=phOf(m);im.decoding='async';ic.appendChild(im)})});
  mo.observe(box,{childList:true,subtree:true})})();
window.astraMeetHero=astraMeetHero;
