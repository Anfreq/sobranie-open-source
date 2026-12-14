// «Собрание» — Библия: полный Синодальный перевод (1876, общественное достояние), три режима чтения как в Astra.
// Текст — из bible/NN.json (tools/bible_import.py, проверка test/bible_data.py), загружается по книге и хранится офлайн (sw.js, sob-bible-v1).
// Курсив (<i>…</i> — слова, добавленные переводчиками) выводится через DOM, без innerHTML. Ничего не придумывается и не пересказывается.
// Загружается по требованию (lazy/bible.js): в первом экране только вход (modules/b30_bible.js).
window.__lazy_bible=function({$,store,sheet,toast}){
const BIB={idx:null,books:{},mode:store.get('bibleMode','all'),fs:store.get('bibleFs',19),at:store.get('bibleAt',{b:43,c:3,v:16}),one:0,sel:null};
const BIB_URL=f=>new URL('bible/'+f,document.baseURI).href;
async function bibIndex(){if(BIB.idx)return BIB.idx;const r=await fetch(BIB_URL('index.json'));if(!r.ok)throw new Error('Библия не загрузилась');BIB.idx=await r.json();return BIB.idx}
async function bibBook(n){if(BIB.books[n])return BIB.books[n];const r=await fetch(BIB_URL(String(n).padStart(2,'0')+'.json'));if(!r.ok)throw new Error('Книга не загрузилась');BIB.books[n]=(await r.json()).c;return BIB.books[n]}
const bibMeta=n=>BIB.idx&&BIB.idx.books.find(x=>x.n===n);
// «Ин 3:16», «Пс 36:5-6», «Матфея 18:20» → {b,c,v,v2}
function bibParse(ref){if(!BIB.idx)return null;const m=String(ref||'').match(/^\s*(\d?\s?[А-Яа-яЁё]+)\s+(\d+):(\d+)(?:\s*[-–]\s*(\d+))?/);if(!m)return null;
  const k=m[1].replace(/\s/g,'');const full={'Матфея':'Мф','Евреям':'Евр','Псалом':'Пс'};const ab=full[k]||k;
  const b=BIB.idx.books.find(x=>x.ab===ab);return b?{b:b.n,c:+m[2],v:+m[3],v2:+(m[4]||m[3])}:null}
function bibText(el,t){String(t).split(/(<i>|<\/i>)/).reduce((it,part)=>{if(part==='<i>')return true;if(part==='</i>')return false;if(part){if(it){const e=document.createElement('em');e.textContent=part;el.appendChild(e)}else el.appendChild(document.createTextNode(part))}return it},false)}
const bibPlain=t=>String(t).replace(/<\/?i>/g,'');
const BIB_CSS=`
.bib{--bfs:19px}.bib-top{display:flex;align-items:center;gap:8px;margin:0 0 10px}.bib-top h2{margin:0;flex:1;font-family:Georgia,'Times New Roman',serif;font-weight:600;font-size:1.5rem;letter-spacing:-.01em}
.bib-ref{border:0;background:none;font:inherit;color:inherit;display:flex;align-items:center;gap:6px;padding:4px 0;cursor:pointer;text-align:left}
.bib-ref:after{content:'⌄';color:var(--a-gold,#926119);font-size:1.1rem}
.bib-tr{margin:0 0 12px;font-size:.8rem;opacity:.7}
.bib-seg{display:grid;grid-template-columns:repeat(3,1fr);gap:4px;padding:4px;border-radius:16px;background:light-dark(#f1efe9,#2a2c2d);margin-bottom:12px}
.bib-seg button{border:0;border-radius:12px;padding:10px 4px;background:none;font:inherit;font-weight:700;font-size:.9rem;color:inherit;cursor:pointer}
.bib-seg button[aria-pressed=true]{background:light-dark(#fff,#3a3c3e);color:var(--a-gold,#926119);box-shadow:0 1px 4px #0001}
.bib-body{font-family:Georgia,'Times New Roman',serif;font-size:var(--bfs);line-height:1.62}
.bib-v{display:block;padding:6px 10px;margin:0 -10px 4px;border-radius:14px;border-left:3px solid transparent;cursor:pointer;transition:background .2s}
.bib-v sup,.bib-book sup{font-family:Manrope,system-ui,sans-serif;font-size:.62em;font-weight:800;color:var(--a-gold,#926119);margin-right:5px}
.bib-v.sel{background:var(--a-soft,#f7ecd5);border-left-color:var(--a-gold,#926119)}.bib-v.mark sup:after{content:' 🔖';font-size:.9em}
.bib-book{text-align:justify;hyphens:auto}.bib-book span{cursor:pointer;border-radius:6px}.bib-book span.sel{background:var(--a-soft,#f7ecd5)}
.bib-one{min-height:42vh;display:flex;flex-direction:column;justify-content:center;font-size:calc(var(--bfs) * 1.25);text-align:center;padding:12px 6px;touch-action:pan-y;user-select:none}
.bib-one .n{font-family:Manrope,system-ui,sans-serif;font-size:.8rem;font-weight:800;color:var(--a-gold,#926119);margin-bottom:12px}
.bib-one-nav{font-family:Manrope,system-ui,sans-serif;font-size:1rem;display:flex;justify-content:space-between;gap:10px;margin-top:10px}
.bib-bar{position:sticky;bottom:-26px;z-index:2;display:flex;align-items:center;gap:6px;padding:10px 0 calc(30px + env(safe-area-inset-bottom,0px));margin-bottom:-26px;background:var(--a-surface,var(--bg,#fff));box-shadow:0 -10px 16px -12px #0003;border-top:1px solid var(--line,#e9e6df);margin-top:12px}
.bib-bar b{flex:1;font-size:.85rem}.bib-bar button,.bib-nav button{border:0;background:light-dark(#f1efe9,#2a2c2d);border-radius:12px;min-width:44px;min-height:44px;font:inherit;font-weight:700;cursor:pointer;color:inherit}
.bib-nav{display:flex;justify-content:space-between;gap:10px;margin-top:14px}.bib-nav button{flex:1;padding:0 12px}
.bib-pick{display:grid;grid-template-columns:repeat(auto-fill,minmax(52px,1fr));gap:8px}.bib-pick button{min-height:48px;border-radius:14px;border:1px solid var(--line,#e9e6df);background:none;font:inherit;font-weight:700;color:inherit;cursor:pointer}
.bib-books button{display:block;width:100%;text-align:left;padding:12px 6px;border:0;border-bottom:1px solid var(--line,#e9e6df);background:none;font:inherit;font-size:1rem;color:inherit;cursor:pointer}
.bib-books h3{margin:14px 0 4px;font-size:.8rem;text-transform:uppercase;letter-spacing:.06em;color:var(--a-gold,#926119)}
@media (prefers-reduced-motion:no-preference){.bib-one .t{animation:bibIn .35s cubic-bezier(.2,.9,.3,1)}}
@keyframes bibIn{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}
`;
(function(){const s=document.createElement('style');s.id='bible-css';s.textContent=BIB_CSS;document.head.appendChild(s)})();
function bibSave(){const m=bibMeta(BIB.at.b);if(m)BIB.at.ru=m.ru;store.set('bibleAt',BIB.at);store.set('bibleMode',BIB.mode);store.set('bibleFs',BIB.fs)}
const bibMarks=()=>store.get('bibleMarks',[]);
async function openBible(ref){
  try{await bibIndex()}catch(e){toast('Библия не загрузилась. Проверь интернет: прочитанные книги потом доступны без сети.');return}
  if(ref){const p=typeof ref==='string'?bibParse(ref):ref;if(p)BIB.at={b:p.b,c:p.c,v:p.v};BIB.sel=p&&p.v?[p.v,p.v2||p.v]:null}
  if(!bibMeta(BIB.at.b))BIB.at={b:43,c:3,v:16};
  if(!ref&&!store.get('bibleAt',null))BIB.sel=[16,16];   // первый раз — Ин 3:16, как в Astra
  sheet('<div class="bib" id="bib" aria-live="polite"><p class="small">Открываю…</p></div>');$('#sheet').classList.add('tall');bibDraw()}
async function bibDraw(){const host=$('#bib');if(!host)return;const meta=bibMeta(BIB.at.b);let ch;
  try{ch=(await bibBook(BIB.at.b))[BIB.at.c-1]}catch(e){host.innerHTML='<p class="small">Книга не загрузилась. Проверь интернет.</p>';return}
  if(!ch){BIB.at.c=1;return bibDraw()}
  host.style.setProperty('--bfs',BIB.fs+'px');host.textContent='';
  const top=document.createElement('div');top.className='bib-top';const h=document.createElement('h2');const rb=document.createElement('button');rb.className='bib-ref';rb.id='bibref';
  rb.textContent=meta.ru+' '+BIB.at.c;rb.setAttribute('aria-label','Выбрать книгу и главу: сейчас '+meta.ru+', глава '+BIB.at.c);rb.onclick=()=>bibBooks();h.appendChild(rb);
  const fm=document.createElement('button');fm.className='btn soft';fm.textContent='A−';fm.setAttribute('aria-label','Шрифт меньше');fm.onclick=()=>{BIB.fs=Math.max(15,BIB.fs-2);bibSave();host.style.setProperty('--bfs',BIB.fs+'px')};
  const fp=document.createElement('button');fp.className='btn soft';fp.textContent='A+';fp.setAttribute('aria-label','Шрифт больше');fp.onclick=()=>{BIB.fs=Math.min(30,BIB.fs+2);bibSave();host.style.setProperty('--bfs',BIB.fs+'px')};
  [fm,fp].forEach(b=>{b.style.cssText='min-height:40px;min-width:44px;padding:0 10px'});top.append(h,fm,fp);
  const tr=document.createElement('p');tr.className='bib-tr';tr.textContent='Синодальный перевод';
  const seg=document.createElement('div');seg.className='bib-seg';seg.setAttribute('role','group');seg.setAttribute('aria-label','Режим чтения');
  [['all','Все стихи'],['one','По одному'],['book','Книга']].forEach(([k,t])=>{const b=document.createElement('button');b.textContent=t;b.dataset.mode=k;b.setAttribute('aria-pressed',String(BIB.mode===k));b.onclick=()=>{BIB.mode=k;bibSave();bibDraw()};seg.appendChild(b)});
  const body=document.createElement('div');body.className='bib-body';body.id='bibbody';const marks=bibMarks();
  const isSel=v=>BIB.sel&&v>=BIB.sel[0]&&v<=BIB.sel[1];const isMark=v=>marks.some(m=>m.b===BIB.at.b&&m.c===BIB.at.c&&m.v===v);
  if(BIB.mode==='all'){ch.forEach((t,i)=>{const v=i+1;const s=document.createElement('span');s.className='bib-v'+(isSel(v)?' sel':'')+(isMark(v)?' mark':'');s.dataset.v=v;
      const n=document.createElement('sup');n.textContent=v;s.appendChild(n);bibText(s,t);s.onclick=()=>bibPick(v);body.appendChild(s)})}
  else if(BIB.mode==='book'){const p=document.createElement('p');p.className='bib-book';ch.forEach((t,i)=>{const v=i+1;const s=document.createElement('span');s.dataset.v=v;if(isSel(v))s.className='sel';
      const n=document.createElement('sup');n.textContent=v;s.appendChild(n);bibText(s,t);s.appendChild(document.createTextNode(' '));s.onclick=()=>bibPick(v);p.appendChild(s)});body.appendChild(p)}
  else{BIB.one=Math.min(Math.max(1,BIB.sel?BIB.sel[0]:BIB.at.v||1),ch.length);const box=document.createElement('div');box.className='bib-one';box.id='bibone';
    const n=document.createElement('div');n.className='n';n.textContent=meta.ru+' '+BIB.at.c+':'+BIB.one+' · '+BIB.one+' из '+ch.length;const t=document.createElement('div');t.className='t';bibText(t,ch[BIB.one-1]);box.append(n,t);
    let sx=null;box.onpointerdown=e=>{sx=e.clientX};box.onpointerup=e=>{if(sx==null)return;const dx=e.clientX-sx;sx=null;if(Math.abs(dx)>50)bibOne(dx<0?1:-1)};
    const nav=document.createElement('div');nav.className='bib-one-nav';const pb=document.createElement('button');pb.className='btn soft grow';pb.textContent='‹ Предыдущий';pb.onclick=()=>bibOne(-1);
    const nb=document.createElement('button');nb.className='btn soft grow';nb.textContent='Следующий ›';nb.onclick=()=>bibOne(1);nav.append(pb,nb);body.append(box,nav);BIB.sel=[BIB.one,BIB.one]}
  const nav=document.createElement('div');nav.className='bib-nav';const prev=document.createElement('button');prev.textContent='‹ Глава';prev.setAttribute('aria-label','Предыдущая глава');prev.onclick=()=>bibStep(-1);
  const next=document.createElement('button');next.textContent='Глава ›';next.setAttribute('aria-label','Следующая глава');next.onclick=()=>bibStep(1);nav.append(prev,next);
  host.append(top,tr,seg,body,nav);bibBar();
  if(BIB.sel&&BIB.mode!=='one'){const e=host.querySelector(`[data-v="${BIB.sel[0]}"]`);if(e)setTimeout(()=>e.scrollIntoView({block:'center'}),60)}
  if(BIB.sel)BIB.at.v=BIB.sel[0];bibSave()}
function bibPick(v){BIB.sel=BIB.sel&&BIB.sel[0]===v&&BIB.sel[1]===v?null:[v,v];
  document.querySelectorAll('#bib [data-v]').forEach(e=>e.classList.toggle('sel',!!BIB.sel&&+e.dataset.v===v));bibBar()}
async function bibOne(d){const ch=(await bibBook(BIB.at.b))[BIB.at.c-1];const v=BIB.one+d;if(v<1)return bibStep(-1,true);if(v>ch.length)return bibStep(1);BIB.sel=[v,v];bibDraw()}
async function bibStep(d,toEnd){const meta=bibMeta(BIB.at.b);let b=BIB.at.b,c=BIB.at.c+d;
  if(c<1){const pm=bibMeta(b-1);if(!pm)return;b--;c=pm.ch.length}else if(c>meta.ch.length){if(!bibMeta(b+1))return;b++;c=1}
  BIB.at={b,c,v:1};BIB.sel=toEnd?[bibMeta(b).ch[c-1],bibMeta(b).ch[c-1]]:null;await bibDraw();const s=$('#sheet');if(s)s.scrollTop=0}
function bibRefText(){const m=bibMeta(BIB.at.b);const s=BIB.sel;return m.ab+' '+BIB.at.c+':'+s[0]+(s[1]>s[0]?'–'+s[1]:'')}
async function bibBar(){const host=$('#bib');if(!host)return;let bar=$('#bibbar');if(!BIB.sel){if(bar)bar.remove();return}
  const ch=(await bibBook(BIB.at.b))[BIB.at.c-1];const txt=ch.slice(BIB.sel[0]-1,BIB.sel[1]).map(bibPlain).join(' ');const ref=bibRefText();
  if(!bar){bar=document.createElement('div');bar.className='bib-bar';bar.id='bibbar';host.appendChild(bar)}bar.textContent='';
  const b=document.createElement('b');b.textContent=ref;
  const mk=document.createElement('button');const on=bibMarks().some(m=>m.b===BIB.at.b&&m.c===BIB.at.c&&m.v===BIB.sel[0]);mk.textContent=on?'🔖':'＋🔖';mk.setAttribute('aria-label',on?'Убрать закладку':'Закладка');
  mk.onclick=()=>{let ms=bibMarks();const k={b:BIB.at.b,c:BIB.at.c,v:BIB.sel[0]};ms=on?ms.filter(m=>!(m.b===k.b&&m.c===k.c&&m.v===k.v)):[k,...ms].slice(0,200);store.set('bibleMarks',ms);toast(on?'Закладка убрана':'Закладка сохранена');
    document.querySelectorAll(`#bib .bib-v[data-v="${k.v}"]`).forEach(e=>e.classList.toggle('mark',!on));bibBar()};
  const cp=document.createElement('button');cp.textContent='Копировать';cp.setAttribute('aria-label','Копировать стих');
  cp.onclick=async()=>{const t=`«${txt}» (${ref}, Синодальный перевод)`;try{await navigator.clipboard.writeText(t);toast('Стих скопирован')}catch(e){toast('Не удалось скопировать')}};
  bar.append(b,mk,cp);
  if(navigator.share){const sh=document.createElement('button');sh.textContent='Поделиться';sh.onclick=()=>navigator.share({text:`«${txt}» (${ref}, Синодальный перевод)`}).catch(()=>{});bar.appendChild(sh)}}
function bibBooks(){const host=$('#bib');if(!host||!BIB.idx)return;host.textContent='';const h=document.createElement('h2');h.textContent='Книги';h.style.marginTop='0';
  const marks=bibMarks();const list=document.createElement('div');list.className='bib-books';
  if(marks.length){const h3=document.createElement('h3');h3.textContent='Закладки';list.appendChild(h3);marks.slice(0,10).forEach(m=>{const mt=bibMeta(m.b);if(!mt)return;const b=document.createElement('button');b.textContent='🔖 '+mt.ru+' '+m.c+':'+m.v;b.onclick=()=>{BIB.at={b:m.b,c:m.c,v:m.v};BIB.sel=[m.v,m.v];bibDraw()};list.appendChild(b)})}
  [['Ветхий Завет',false],['Новый Завет',true]].forEach(([t,nt])=>{const h3=document.createElement('h3');h3.textContent=t;list.appendChild(h3);
    BIB.idx.books.filter(x=>!!x.nt===nt).forEach(x=>{const b=document.createElement('button');b.textContent=x.ru;b.dataset.book=x.n;b.onclick=()=>bibChapters(x.n);list.appendChild(b)})});
  host.append(h,list)}
function bibChapters(n){const host=$('#bib');const m=bibMeta(n);host.textContent='';const h=document.createElement('h2');h.textContent=m.ru;h.style.marginTop='0';
  const g=document.createElement('div');g.className='bib-pick';m.ch.forEach((_,i)=>{const b=document.createElement('button');b.textContent=i+1;b.dataset.ch=i+1;b.setAttribute('aria-label','Глава '+(i+1));b.onclick=()=>{BIB.at={b:n,c:i+1,v:1};BIB.sel=null;bibDraw()};g.appendChild(b)});
  const back=document.createElement('button');back.className='btn soft full';back.textContent='‹ Все книги';back.style.marginTop='14px';back.onclick=bibBooks;host.append(h,g,back)}


return {openBible,bibParse,BIB};};
