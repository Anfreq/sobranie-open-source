// «Собрание» — новый интерфейс Astra, этап 7: экран SOBRANIE PRO (чёрный с золотом) БЕЗ оплаты (решение Антона 12.12.2026).
// Ничего не продаётся и не включается: нет цен, нет списаний, нет вызовов платёжных сервисов; все функции остаются бесплатными.
// Знак — наш ΙΧΘΥΣ (копия рисунка с экрана входа). Прежний openPro/MONEY не меняются.
let PROAPI=null;
async function openAstraPro(){try{if(!PROAPI){await lazyLoad('pro');PROAPI=window.__lazy_pro({$})}PROAPI.openAstraPro()}catch(e){toast('Экран не загрузился. Проверь интернет.')}}
function astraProPlace(){if(!document.documentElement.classList.contains('ui-astra'))return;const mb=document.querySelector('#pfmenu .pfm-body');if(!mb||mb.querySelector('#ahpro'))return;
  const b=document.createElement('button');b.className='ah-procard';b.id='ahpro';const s=document.createElement('span');s.className='grow';const t=document.createElement('b');t.textContent='SOBRANIE PRO';
  const sm=document.createElement('small');sm.textContent='Сейчас всё бесплатно';s.append(t,document.createElement('br'),sm);const ch=document.createElement('span');ch.textContent='›';ch.setAttribute('aria-hidden','true');b.append(s,ch);
  b.onclick=openAstraPro;const sw=mb.querySelector('#uiswitch');if(sw)sw.after(b);else mb.prepend(b)}
{const vPro=drawProfile;drawProfile=function(){const r=vPro.apply(this,arguments);try{astraProPlace()}catch(e){}return r};window.drawProfile=drawProfile;}
window.openAstraPro=openAstraPro;
