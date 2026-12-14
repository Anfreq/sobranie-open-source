// «Собрание» — новый интерфейс Astra, этап 6 (предварительно: окончательный вид профиля согласуем после работы Astra).
// Структура профиля прежняя (утверждённый этап 1): подписчики, подписки, запросы, галочка, редактирование, фото, роли — не трогаем.
// Здесь: «Плоды служения» как сетка достижений — полученные и следующие цели с прогрессом. Правила и числа — те же, что в 40_social.js.
const AW_RULES=[
  {t:'Первое собрание',ic:'⛪',k:'joined',n:1,hint:'Запишись на собрание'},
  {t:'10 собраний',ic:'🗓',k:'joined',n:10,hint:'Побывай на 10 собраниях'},
  {t:'Организатор',ic:'✦',k:'meetings',n:1,hint:'Проведи своё собрание'},
  {t:'Первая молитва за другого',ic:'🙏',k:'prayers',n:1,hint:'Помолись за чью-то просьбу'},
  {t:'Молился за 10',ic:'🕊',k:'prayers',n:10,hint:'Помолись за 10 просьб'},
  {t:'Молился за 50',ic:'🕯',k:'prayers',n:50,hint:'Помолись за 50 просьб'},
  {t:'Молился за 100',ic:'👑',k:'prayers',n:100,hint:'Помолись за 100 просьб'},
  {t:'10 подписчиков',ic:'👥',k:'followers',n:10,hint:'Собери 10 подписчиков'}];
function astraAwards(){if(!document.documentElement.classList.contains('ui-astra'))return;const box=$('#awards'),c=window.__awCounts;if(!box||!c)return;
  box.classList.add('ah-grid');box.textContent='';
  const done=AW_RULES.filter(r=>(c[r.k]||0)>=r.n),next=AW_RULES.filter(r=>(c[r.k]||0)<r.n);
  const tile=(r,on)=>{const d=document.createElement('div');d.className='ah-aw'+(on?'':' off');d.dataset.aw=r.t;const i=document.createElement('i');i.textContent=r.ic;i.setAttribute('aria-hidden','true');
    const w=document.createElement('div');const b=document.createElement('b');b.textContent=r.t;const s=document.createElement('span');
    if(on)s.textContent='Получено';else{const v=c[r.k]||0;s.textContent=r.hint+' · '+v+' из '+r.n;const bar=document.createElement('div');bar.className='bar';const e=document.createElement('em');e.style.width=Math.min(100,Math.round(v/r.n*100))+'%';bar.appendChild(e);w.append(b,s,bar);d.append(i,w);d.setAttribute('aria-label',r.t+': '+v+' из '+r.n);return d}
    w.append(b,s);d.append(i,w);d.setAttribute('aria-label',r.t+': получено');return d};
  done.forEach(r=>box.appendChild(tile(r,true)));next.slice(0,Math.max(2,4-done.length)).forEach(r=>box.appendChild(tile(r,false)))}
document.addEventListener('sob:awards',()=>{try{astraAwards()}catch(e){}});
window.astraAwards=astraAwards;
