/* ==== Экран входа: иконка показа пароля (Eye / EyeOff) и золотая рыбка ==== */
const EYE_SVG='<svg class="i-on" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/></svg>'+
 '<svg class="i-off" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10.6 5.1A9.9 9.9 0 0 1 12 5c6.4 0 10 7 10 7a17 17 0 0 1-2.6 3.5"/><path d="M6.6 6.6C3.7 8.4 2 12 2 12s3.6 7 10 7a9.7 9.7 0 0 0 5.4-1.6"/><path d="M9.9 9.9a3 3 0 0 0 4.2 4.2"/><path d="M3 3l18 18"/></svg>';
function pwEye(btn,inputs){if(!btn)return;btn.className='pweye';btn.removeAttribute('style');btn.innerHTML=EYE_SVG;btn.setAttribute('aria-pressed','false');btn.setAttribute('aria-label','Показать пароль');
  btn.onclick=e=>{e.preventDefault();const show=inputs()[0]&&inputs()[0].type==='password';inputs().forEach(i=>{if(i)i.type=show?'text':'password'});
    btn.classList.toggle('on',show);btn.setAttribute('aria-pressed',String(show));btn.setAttribute('aria-label',show?'Скрыть пароль':'Показать пароль')}}
const vA0draw=drawAuth;drawAuth=function(){vA0draw.apply(this,arguments);pwEye($('#aeye'),()=>[$('#apw'),$('#apw2')].filter(Boolean))};
// смена пароля (после письма восстановления): тот же значок и та же логика
const vA0setNP=setNewPass;setNewPass=function(){vA0setNP.apply(this,arguments);pwEye($('#npeye'),()=>[$('#np1'),$('#np2')].filter(Boolean))};
window.drawAuth=drawAuth;
try{drawAuth()}catch(e){}
// «Пропустить» на экране входа — рыбка сразу в готовом виде
(()=>{const s=$('#lskip');if(s)s.addEventListener('click',()=>{const g=document.querySelector('.gfish');if(g)g.classList.add('done')})})();
