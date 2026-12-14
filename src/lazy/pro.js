// SOBRANIE PRO без оплаты — загружается по требованию (lazy/pro.js); вход — modules/b60_astra_pro.js.
window.__lazy_pro=function({$}){
const st=document.createElement('style');st.id='astra-pro-css';st.textContent=`.apro{position:fixed;inset:0;z-index:80;background:radial-gradient(120% 70% at 50% 18%,#3a2c14 0%,#151412 55%,#0d0d0c 100%);color:#f6f1e6;overflow:auto;
  padding:calc(env(safe-area-inset-top,0px) + 18px) 22px calc(env(safe-area-inset-bottom,0px) + 24px);font-family:Manrope,system-ui,sans-serif;animation:aproIn .35s cubic-bezier(.2,.9,.3,1)}
.apro .top{display:flex;justify-content:space-between;align-items:center}.apro .ptag{color:#e5bc70;font-weight:800;font-size:.85rem;letter-spacing:.04em}
.apro .x{width:46px;height:46px;border-radius:50%;border:1px solid #ffffff30;background:#ffffff10;color:#f6f1e6;font-size:22px;cursor:pointer}
.apro .logo{display:grid;place-items:center;margin:22px 0 6px}.apro .logo text{opacity:1!important;fill:#e5bc70!important;font-family:Georgia,serif!important;font-size:22px!important;letter-spacing:.12em!important}.apro .logo svg{width:150px;height:auto;filter:drop-shadow(0 0 28px #e5bc7066)}
.apro h2{font-family:Georgia,'Times New Roman',serif;font-weight:400;letter-spacing:.12em;font-size:2rem;text-align:center;margin:10px 0 6px;color:#fff}.apro h2 em{font-style:normal;color:#e5bc70}
.apro .lead{text-align:center;opacity:.85;margin:0 0 18px;line-height:1.5}
.apro .free{border-top:1px solid #ffffff22;border-bottom:1px solid #ffffff22;padding:14px 0;margin:0 0 18px;line-height:1.55;opacity:.92}.apro .free b{color:#e5bc70;margin-right:6px}
.apro ul{list-style:none;padding:0;margin:0 0 18px}.apro li{display:flex;gap:12px;align-items:flex-start;padding:9px 0}.apro li i{font-style:normal;color:#e5bc70;font-size:20px;width:26px;text-align:center}
.apro li b{display:block}.apro li span{opacity:.7;font-size:.88rem}
.apro .plans{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin:6px 0 14px}.apro .plan{border:1px solid #ffffff2a;border-radius:20px;padding:14px;background:#ffffff08;text-align:left;color:inherit;font:inherit}
.apro .plan b{display:block;font-size:1.05rem}.apro .plan span{opacity:.7;font-size:.82rem}
.apro .cta{width:100%;min-height:54px;border:0;border-radius:18px;font:inherit;font-weight:800;font-size:1rem;background:linear-gradient(110deg,#f3d9a4,#e2b66a);color:#1c1810;opacity:.55;cursor:not-allowed}
.apro .note{text-align:center;opacity:.7;font-size:.85rem;margin:10px 0 0}
@keyframes aproIn{from{opacity:0;transform:translateY(16px)}to{opacity:1;transform:none}}
@media (prefers-reduced-motion:reduce){.apro{animation:none}}
  background:linear-gradient(100deg,#151412 30%,#3a2c14);text-align:left}`;document.head.appendChild(st);
// копия нашего знака ΙΧΘΥΣ: стили экрана входа переносятся в атрибуты, id градиентов — свои (знак на экране входа может быть скрыт)
function proFish(src){const c=src.cloneNode(true);c.removeAttribute('id');c.setAttribute('class','');c.setAttribute('aria-hidden','true');c.removeAttribute('role');
  const P=['fill','stroke','stroke-width','stroke-linecap','stroke-linejoin','opacity','font-family','font-size','font-weight','letter-spacing','filter'];
  const a=[src,...src.querySelectorAll('*')],b=[c,...c.querySelectorAll('*')];
  a.forEach((e,i)=>{if(i===0||e.closest('defs'))return;const cs=getComputedStyle(e);b[i].setAttribute('style',P.map(p=>p+':'+String(cs.getPropertyValue(p)).replace(/#gf/g,'#pgf')).join(';')+';animation:none')});
  c.querySelectorAll('[id]').forEach(e=>{e.id='p'+e.id});c.querySelectorAll('[filter]').forEach(e=>e.setAttribute('filter',e.getAttribute('filter').replace('#gf','#pgf')));return c}
function openAstraPro(){const old=$('#apro');if(old)old.remove();const d=document.createElement('div');d.className='apro';d.id='apro';d.setAttribute('role','dialog');d.setAttribute('aria-modal','true');d.setAttribute('aria-label','SOBRANIE PRO');
  const top=document.createElement('div');top.className='top';const tg=document.createElement('span');tg.className='ptag';tg.textContent='✦ FREE · всё бесплатно';
  const x=document.createElement('button');x.className='x';x.textContent='✕';x.setAttribute('aria-label','Закрыть');x.onclick=()=>d.remove();top.append(tg,x);
  const lg=document.createElement('div');lg.className='logo';const fish=document.querySelector('svg.ichthys');if(fish)lg.appendChild(proFish(fish));
  const h=document.createElement('h2');h.append('SOBRANIE ');const em=document.createElement('em');em.textContent='PRO';h.appendChild(em);
  const lead=document.createElement('p');lead.className='lead';lead.textContent='Подписка пока не продаётся. Этот экран — образец будущего оформления.';
  const fr=document.createElement('p');fr.className='free';const fb=document.createElement('b');fb.textContent='FREE';fr.append(fb,'Карта, собрания, молитвы, чаты, Библия, Ихти и все инструменты служителей — бесплатно. Всё, что уже есть в приложении, бесплатным и останется.');
  const ul=document.createElement('ul');[['✦','Поддержать проект','Когда появится Pro, он нужен будет для поддержки служения, а не для закрытия функций'],['🔒','Без скрытых списаний','Оплата не подключена: нажатие ничего не покупает']].forEach(([i,b,s])=>{const li=document.createElement('li');const ii=document.createElement('i');ii.textContent=i;ii.setAttribute('aria-hidden','true');const w=document.createElement('div');const bb=document.createElement('b');bb.textContent=b;const ss=document.createElement('span');ss.textContent=s;w.append(bb,ss);li.append(ii,w);ul.appendChild(li)});
  const pl=document.createElement('div');pl.className='plans';[['Месяц'],['Год']].forEach(([t])=>{const p=document.createElement('div');p.className='plan';const b=document.createElement('b');b.textContent=t;const s=document.createElement('span');s.textContent='Цена появится при выпуске';p.append(b,s);pl.appendChild(p)});
  const cta=document.createElement('button');cta.className='cta';cta.id='aprocta';cta.disabled=true;cta.textContent='Оплата пока не подключена';
  const note=document.createElement('p');note.className='note';note.textContent='Никаких платежей и подписок в этой версии нет.';
  d.append(top,lg,h,lead,fr,ul,pl,cta,note);document.body.appendChild(d);x.focus();
  d.addEventListener('keydown',e=>{if(e.key==='Escape')d.remove()})}
return {openAstraPro};};
