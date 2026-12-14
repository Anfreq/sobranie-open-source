/* ==== Социальная система профиля: реальные счётчики, запросы, поиск, приватность ==== */
const v4DrawProfile=drawProfile;
drawProfile=function(){v4DrawProfile();if(!realSess())return;const nd=$('#nfd');
  if(nd){const b=nd.closest('[data-pp]');b.dataset.pp='meetings';b.querySelector('.small').textContent='собраний'}
  cloud('rpc/social_counts',{method:'POST',body:{u:me()}}).then(r=>{const c=r&&r[0];if(!c||!$('#nfr'))return;$('#nfr').dataset.real=1;$('#nfr').textContent=c.followers;$('#nfg').textContent=c.following;$('#nfd').textContent=c.meetings;
    if(c.requests>0&&!$('#freq')){const b=document.createElement('button');b.id='freq';b.className='btn soft full';b.style.marginTop='10px';b.textContent=`Запросы на подписку · ${c.requests}`;b.onclick=openRequests;$('#nfr').closest('.row').after(b)}});
  const st=$('#nfr')&&$('#nfr').closest('.row');if(st)st.onclick=e=>{const b=e.target.closest('[data-pp]');if(!b)return;e.stopPropagation();if(b.dataset.pp==='meetings')return openMyMeets();openPeople(me(),b.dataset.pp,b.dataset.pp==='followers'?'Подписчики':'Подписки')};
  const P=prof();const box=document.createElement('div');
  box.innerHTML=`<button class="btn soft full" id="psearch" style="margin-top:10px">🔎 Найти людей по имени или @нику</button>
   <h2>Приватность</h2><div class="card pv">
    <label class="row" style="margin:0"><span class="grow">Закрытый профиль<br><span class="small">Подписываются только после твоего одобрения</span></span><input type="checkbox" class="sw" id="pvpriv" ${P.private?'checked':''}></label>
    <label class="row" style="margin:10px 0 0"><span class="grow">Показывать мои подписки и подписчиков</span><input type="checkbox" class="sw" id="pvlist" ${P.show_lists!==false?'checked':''}></label>
    <label for="pvdm">Кто может написать мне первым</label><select id="pvdm"><option value="all">Все</option><option value="followers">Только те, на кого я подписан</option><option value="none">Никто</option></select>
    <button class="lnk" id="pvblk" style="margin-top:10px">Заблокированные</button></div>`;
  const anc=$('#s-profile .stats')||($('#nfr')&&$('#nfr').closest('.row'));(anc?anc.parentElement:$('#s-profile')).insertBefore(box,anc?anc.nextSibling:null);
  $('#pvdm').value=P.dm_from||'all';$('#psearch').onclick=openSearch;$('#pvblk').onclick=openBlocked;
  const savePv=async k=>{const body={uid:me(),name:P.name||user.name,private:$('#pvpriv').checked,show_lists:$('#pvlist').checked,dm_from:$('#pvdm').value};saveProf({...prof(),...body});
    const r=await cloud('profiles?on_conflict=uid',{method:'POST',prefer:'resolution=merge-duplicates,return=minimal',body});toast(r?'Сохранено ✓':'Не сохранилось. Проверь интернет')};
  ['pvpriv','pvlist','pvdm'].forEach(i=>$('#'+i).onchange=()=>savePv(i));
  cloud('rpc/my_profile',{method:'POST',body:{}}).then(r=>{const x=r&&r[0];if(!x||!$('#pvpriv'))return;$('#pvpriv').checked=!!x.private;$('#pvlist').checked=x.show_lists!==false;$('#pvdm').value=x.dm_from||'all';saveProf({...prof(),private:x.private,show_lists:x.show_lists,dm_from:x.dm_from})})};

/* свои подписчики: можно удалить */
const v4OpenPeople=openPeople;
openPeople=async function(uid,which,title){await v4OpenPeople(uid,which,title);if(uid!==me()||which!=='followers')return;
  $('#sheet').querySelectorAll('[data-u]').forEach(b=>{const x=document.createElement('button');x.className='lnk';x.textContent='Удалить';x.style.cssText='color:#e0334f;margin:-4px 0 8px auto;display:block';
    x.onclick=async e=>{e.stopPropagation();if(!confirm('Удалить из подписчиков? Человек не получит уведомление.'))return;const r=await cloud('follows?follower=eq.'+b.dataset.u+'&followee=eq.'+me(),{method:'DELETE'});if(r){b.remove();x.remove();toast('Удалён из подписчиков')}};b.after(x)})};

async function openRequests(){const r=await cloud('follows?select=follower,created_at&status=eq.wait&followee=eq.'+me()+'&order=created_at.desc');const ids=(r||[]).map(x=>x.follower);
  const ps=ids.length?await cloud('profiles_public?select=uid,name,nick,photo,verified&uid=in.'+inList(ids)):[];
  sheet(`<h2 style="margin-top:0">Запросы на подписку</h2>${(ps||[]).length?ps.map(p=>`<div class="card row" style="margin:6px 0">${avaHtml(p,40)}<button class="lnk grow" style="text-align:left;text-decoration:none" data-u="${p.uid}"><b>${esc(p.name||'—')}</b>${p.nick?` <span class="nick">@${esc(p.nick)}</span>`:''}</button><button class="btn" style="height:36px" data-fok="${p.uid}">Принять</button><button class="btn soft" style="height:36px" data-fno="${p.uid}">✕</button></div>`).join(''):'<p class="small">Запросов нет</p>'}`);
  $('#sheet').onclick=async e=>{const u=e.target.closest('[data-u]');if(u){$('#sheet').onclick=null;return openUser(u.dataset.u)}const ok=e.target.closest('[data-fok]'),no=e.target.closest('[data-fno]');if(!ok&&!no)return;
    if(ok)await cloud('follows?follower=eq.'+ok.dataset.fok+'&followee=eq.'+me(),{method:'PATCH',body:{status:'ok'}});else await cloud('follows?follower=eq.'+no.dataset.fno+'&followee=eq.'+me(),{method:'DELETE'});$('#sheet').onclick=null;openRequests()}}

function openSearch(){sheet(`<h2 style="margin-top:0">Найти людей</h2><input id="sq" placeholder="Имя или @ник" autocomplete="off"><div id="sres" style="margin-top:8px"></div>`);let t=null;
  $('#sq').oninput=()=>{clearTimeout(t);t=setTimeout(async()=>{const q=$('#sq').value.trim().replace(/^@/,'').replace(/[,()*%\\:."']/g,' ').trim().slice(0,40);const box=$('#sres');if(!box)return;if(q.length<2){box.innerHTML='<p class="small">Введи хотя бы 2 буквы</p>';return}
    const enc=encodeURIComponent('*'+q+'*');const r=await cloud(`profiles_public?select=uid,name,nick,photo,verified,kind&or=(name.ilike.${enc},nick.ilike.${enc})&limit=30`);if(!$('#sres'))return;
    $('#sres').innerHTML=r==null?'<p class="small">Нет связи</p>':r.filter(p=>p.uid!==me()).length?r.filter(p=>p.uid!==me()).map(p=>`<button class="card row" data-u="${p.uid}" style="width:100%;border:0;text-align:left;cursor:pointer;margin:6px 0">${avaHtml(p,40)}<span class="grow"><b>${esc(p.name||'—')}</b>${vmark(p)}${p.nick?` <span class="nick">@${esc(p.nick)}</span>`:''}<br><span class="small">${[kindLbl(p.kind)].filter(Boolean).map(esc).join(' · ')}</span></span>›</button>`).join(''):'<p class="small">Никого не нашли</p>'},300)};
  $('#sheet').onclick=e=>{const u=e.target.closest('[data-u]');if(u){$('#sheet').onclick=null;openUser(u.dataset.u)}};setTimeout(()=>$('#sq')?.focus(),60)}
window.openSearch=openSearch;

async function openBlocked(){const r=await cloud('blocks?select=blocked');const ids=(r||[]).map(x=>x.blocked);const ps=ids.length?await cloud('profiles_public?select=uid,name,nick&uid=in.'+inList(ids)):[];
  sheet(`<h2 style="margin-top:0">Заблокированные</h2>${(ps||[]).length?ps.map(p=>`<div class="card row" style="margin:6px 0"><span class="grow"><b>${esc(p.name||'—')}</b>${p.nick?' @'+esc(p.nick):''}</span><button class="btn soft" style="height:36px" data-ub="${p.uid}">Разблокировать</button></div>`).join(''):'<p class="small">Никого</p>'}`);
  $('#sheet').onclick=async e=>{const b=e.target.closest('[data-ub]');if(!b)return;await cloud('blocks?blocked=eq.'+b.dataset.ub,{method:'DELETE'});myBlocked.delete(b.dataset.ub);store.set('myBlocked',[...myBlocked]);$('#sheet').onclick=null;openBlocked()}}

function openMyMeets(){const my=meets.filter(m=>m.mine).sort((a,b)=>(b.starts||0)-(a.starts||0));
  sheet(`<h2 style="margin-top:0">Мои собрания · ${my.length}</h2><p class="small" style="margin:0">Показаны собрания за последние полтора дня и будущие. Счётчик в профиле — за всё время.</p>${my.map(m=>`<button class="card row" data-mm="${m.id}" style="width:100%;border:0;text-align:left;cursor:pointer;margin:6px 0"><span class="grow"><b>${esc(m.t)}</b><br><span class="small">${esc(timeOf(m))}${m.wait?' · заявок: '+m.wait:''}</span></span>›</button>`).join('')||'<p class="small">Пока нет</p>'}`);
  $('#sheet').querySelectorAll('[data-mm]').forEach(b=>b.onclick=()=>openMeet(+b.dataset.mm))}
Object.assign(window,{drawProfile,openPeople});
/* награды — только заработанные, по данным сервера */
const v4bDrawProfile=drawProfile;
drawProfile=function(){v4bDrawProfile();const b=$('#awards');if(!b||!realSess())return;
  Promise.all([cloud('prayer_hits?select=prayer_id&uid=eq.'+me()+'&limit=1000'),cloud('meet_reqs?select=meet_id&status=eq.ok&uid=eq.'+me()+'&limit=1000'),cloud('rpc/social_counts',{method:'POST',body:{u:me()}})]).then(([ph,rq,sc])=>{const box=$('#awards');if(!box)return;
    const n=(ph||[]).length,g=(rq||[]).length,c=(sc&&sc[0])||{};const A=[];
    window.__awCounts={prayers:n,joined:g,meetings:c.meetings||0,followers:c.followers||0};   // для раздела достижений нового интерфейса (те же числа)
    if(g>=1)A.push('Первое собрание');if(g>=10)A.push('10 собраний');if((c.meetings||0)>=1)A.push('Организатор');if(n>=1)A.push('Первая молитва за другого');[10,50,100].forEach(k=>{if(n>=k)A.push('Молился за '+k)});if((c.followers||0)>=10)A.push('10 подписчиков');
    box.innerHTML=A.length?A.map(t=>`<span class="badge">${esc(t)}</span>`).join(''):'<span class="small">Пока нет наград. Помолись за кого-то или запишись на собрание</span>';
    document.dispatchEvent(new CustomEvent('sob:awards'))})};
window.drawProfile=drawProfile;
