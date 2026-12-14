/* ==== Подсказки Ихти после новой раскладки профиля ====
   Найдено тестом stage18 (01.12.2026): пошаговые подсказки вели к кнопкам, которых нет на экране —
   #psearch заменён на #pfsearch, «Служение»/«Мои церкви» живут в меню профиля, «Приватность» — в свёрнутом блоке,
   а '[data-ch]' находил первую (скрытую) церковь в меню вместо видимой в «Сейчас». Подсветка не появлялась.
   Решение: синонимы старых селекторов, выбор первого ВИДИМОГО элемента и автоматическое открытие меню или блока,
   где лежит нужная кнопка. Сами подсказки и тексты не меняются. */
const GUIDE_ALIAS={'#psearch':'#pfsearch','#pcal':'#pfcal'};
const gVisible=e=>{if(!e||e.offsetParent===null)return false;const m=e.closest('#pfmenu');if(m&&!m.classList.contains('on'))return false;
  const c=e.closest('.pf-coll');if(c&&!c.classList.contains('open')&&!e.closest('.pf-coll-h'))return false;const r=e.getBoundingClientRect();return r.width>0&&r.height>0};
// если рядом нет ни одной церкви (нет геопозиции/данных) — подсвечиваем сам раздел «Церкви рядом», а не пустоту
const GUIDE_FALLBACK={'[data-ch]':()=>[...document.querySelectorAll('#s-feed h2')].find(h=>/Церкви рядом/.test(h.textContent))};
function gFind(sel){const all=[...document.querySelectorAll(sel)];return all.find(gVisible)||(GUIDE_FALLBACK[sel]&&GUIDE_FALLBACK[sel]())||all.find(e=>e.closest('#pfmenu')||e.closest('.pf-coll'))||all[0]||null}
function gReveal(el){if(!el)return;const c=el.closest('.pf-coll');if(c&&!c.classList.contains('open')){const h=c.querySelector('.pf-coll-h');if(h)h.click()}
  if(el.closest('#pfmenu')&&typeof pfMenuOpen==='function'&&!$('#pfmenu').classList.contains('on'))pfMenuOpen()}
const vGuideFix=guide;guide=function(steps,i=0){
  const fixed=(steps||[]).map(st=>{if(!st||typeof st.sel!=='string')return st;const sel=GUIDE_ALIAS[st.sel]||st.sel;const go0=st.go;
    return {...st,go:()=>{if(go0)go0();setTimeout(()=>{const e=gFind(sel);if(e&&!gVisible(e))gReveal(e)},120)},sel:()=>gFind(sel)}});
  return vGuideFix(fixed,i)};
window.guide=guide;
