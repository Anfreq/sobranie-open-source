// «Собрание» — Библия (Синодальный перевод): вход. Сама читалка — src/lazy/bible.js, загружается при первом открытии
// (первый экран не тяжелеет — проверка stage32_load). Данные — bible/NN.json, офлайн-кэш sob-bible-v1.
function lazyLoad(name){return lazyLoad[name]||(lazyLoad[name]=new Promise((ok,no)=>{const s=document.createElement('script');
  s.src=new URL('lazy/'+name+'.js?v='+(window.APP_BUILD||''),document.baseURI).href;s.onload=()=>ok();s.onerror=()=>{delete lazyLoad[name];s.remove();no(new Error('не загрузилось: '+name))};document.head.appendChild(s)}))}
window.lazyLoad=lazyLoad;
let BIBAPI=null;
async function bibApi(){if(BIBAPI)return BIBAPI;await lazyLoad('bible');BIBAPI=window.__lazy_bible({$,store,sheet,toast});window.bibParse=BIBAPI.bibParse;window.__bible=BIBAPI.BIB;return BIBAPI}
async function openBible(ref){try{const a=await bibApi();return a.openBible(ref)}catch(e){toast('Библия не загрузилась. Проверь интернет: прочитанные книги потом доступны без сети.')}}
window.openBible=openBible;
const BIBE_CSS=`.ab-bible{display:flex;align-items:center;gap:14px;width:100%;text-align:left;border:0;border-radius:22px;padding:16px;margin:4px 0 16px;cursor:pointer;color:inherit;font:inherit;background:var(--a-surface,#fff);box-shadow:var(--a-shadow,0 3px 14px #29240f12)}
.ab-bible i{width:48px;height:48px;border-radius:14px;display:grid;place-items:center;background:var(--a-warm,linear-gradient(137deg,#eac580,#b78433));color:#fff;font-style:normal;font-size:24px;flex:none}
.ab-bible b{display:block;font-size:1.05rem}.ab-bible span{font-size:.85rem;opacity:.7}`;
(function(){const s=document.createElement('style');s.id='bible-entry-css';s.textContent=BIBE_CSS;document.head.appendChild(s)})();
// Вход в Библию: в новом интерфейсе — карточка вверху «Сейчас» и нажатие на ссылку «Стиха дня». В прежнем — без изменений вида.
{const vBibFeed=drawFeed;drawFeed=function(){const r=vBibFeed.apply(this,arguments);try{if(document.documentElement.classList.contains('ui-astra'))bibFeedCard()}catch(e){}return r};window.drawFeed=drawFeed;}
function bibFeedCard(){const fd=$('#s-feed');if(!fd||$('#abbible'))return;const h=fd.querySelector('h1');if(!h)return;
  const b=document.createElement('button');b.className='ab-bible';b.id='abbible';const i=document.createElement('i');i.textContent='📖';
  const d=document.createElement('div');const t=document.createElement('b');t.textContent='Библия';const s=document.createElement('span');
  const at=store.get('bibleAt',null);s.textContent=at&&at.ru?'Продолжить: '+at.ru+' '+at.c:'Синодальный перевод · три режима чтения';
  d.append(t,document.createElement('br'),s);b.append(i,d);b.onclick=()=>openBible();h.after(b)}
// новый интерфейс: нажатие на ссылку «Стиха дня» (например «Пс 36:5-6») открывает это место в Библии
document.addEventListener('click',e=>{if(!document.documentElement.classList.contains('ui-astra'))return;const v=e.target.closest('#verse .vref');if(!v)return;
  e.stopPropagation();e.preventDefault();const ref=v.textContent.trim();openBible(ref)},true);
