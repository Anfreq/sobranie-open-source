/* ==== Этап 4: фильтры карты, повторяющиеся мероприятия, календарь, ICS ==== */
const TZ=(()=>{try{return Intl.DateTimeFormat().resolvedOptions().timeZone||'Europe/Berlin'}catch(e){return 'Europe/Berlin'}})();
const dayStart=d=>{const x=new Date(d);x.setHours(0,0,0,0);return x};
const sameDay=(a,b)=>dayStart(a).getTime()===dayStart(b).getTime();
const WDS=['Вс','Пн','Вт','Ср','Чт','Пт','Сб'];

/* ---------- 1. Фильтры карты ---------- */
let MF=store.get('mapF',{when:'all',lang:'',denom:'',dist:0,access:'',free:false});
const TIME_CH=['today','tomorrow','week'];
CH.splice(2,0,['today','Сегодня'],['tomorrow','Завтра'],['week','Неделя']);
const chOf=m=>m.church_id?chList.find(c=>c.id===m.church_id):null;
function timeOk(m,w){if(!m.starts)return w==='today'?m.st!=='past':w!=='tomorrow';const s=new Date(m.starts),n=new Date();
  if(w==='today')return sameDay(s,n)||stOf(m)==='live';if(w==='tomorrow')return sameDay(s,new Date(Date.now()+864e5));
  if(w==='week'){const e=dayStart(n);e.setDate(e.getDate()+7);return (m.ends||m.starts+2*36e5)>=Date.now()&&s<e}return true}
function passF(m){if(m.cancelled)return false;
  if(MF.lang&&!String(m.lang||'').toLowerCase().includes(MF.lang.toLowerCase()))return false;
  if(MF.denom){const c=chOf(m);if(MF.denom==='—'?!!c:(!c||c.denomination!==MF.denom))return false}
  if(MF.dist&&myPos&&km(myPos,ll(m))>MF.dist)return false;
  if(MF.access&&((window.isOpenM&&isOpenM(m))?'all':m.vis==='all'?'approved':(m.vis||'approved'))!==MF.access)return false;
  if(MF.free&&m.cap&&m.n>=m.cap)return false;
  return true}
const nF=()=>['lang','denom','access'].filter(k=>MF[k]).length+(MF.dist?1:0)+(MF.free?1:0);
const v4DrawPins=drawPins;
drawPins=function(){const saved=meets,f=filter;let list=meets.filter(passF);if(TIME_CH.includes(f)){list=list.filter(m=>timeOk(m,f));filter='all'}
  meets=list;try{v4DrawPins()}finally{meets=saved;filter=f}
  if(TIME_CH.includes(f)||f==='live'){}};
const v4DrawChips=drawChips;
drawChips=function(){v4DrawChips();const c=$('#chips');if(!c||$('#fltb'))return;const n=nF();
  c.insertAdjacentHTML('afterbegin',`<button class="chip glass ${n?'on':''}" id="fltb" aria-label="Фильтры">⚙ Фильтры${n?' · '+n:''}</button>`);$('#fltb').onclick=e=>{e.stopPropagation();openFilters()}};
function openFilters(){const langs=[...new Set(meets.map(m=>(m.lang||'').split(/[\/,]/)[0].trim()).filter(Boolean))].sort();const dens=[...new Set(chList.map(c=>c.denomination).filter(d=>d&&d!=='Не указывать'))].sort();
  sheet(`<h2 style="margin-top:0">Фильтры</h2>
   <label for="flang">Язык</label><select id="flang"><option value="">Любой</option>${langs.map(l=>`<option ${MF.lang===l?'selected':''}>${esc(l)}</option>`).join('')}</select>
   <label for="fden">Конфессия</label><select id="fden"><option value="">Любая</option><option value="—" ${MF.denom==='—'?'selected':''}>Без церкви (независимые)</option>${dens.map(d=>`<option ${MF.denom===d?'selected':''}>${esc(d)}</option>`).join('')}</select>
   <label for="fdist">Расстояние от меня</label><select id="fdist">${[[0,'Любое'],[1,'до 1 км'],[3,'до 3 км'],[5,'до 5 км'],[10,'до 10 км'],[25,'до 25 км'],[50,'до 50 км']].map(([v,t])=>`<option value="${v}" ${+MF.dist===v?'selected':''}>${t}</option>`).join('')}</select>
   ${myPos?'':'<p class="small" style="margin:4px 0 0">Чтобы фильтровать по расстоянию, нажми «Где я» на карте.</p>'}
   <label for="facc">Тип доступа</label><select id="facc"><option value="">Любой</option><option value="all" ${MF.access==='all'?'selected':''}>Открыто всем</option><option value="approved" ${MF.access==='approved'?'selected':''}>По заявке</option><option value="invite" ${MF.access==='invite'?'selected':''}>По приглашению</option></select>
   <label class="row" style="margin-top:14px"><span class="grow">Только со свободными местами</span><input type="checkbox" class="sw" id="ffree" ${MF.free?'checked':''}></label>
   <div class="row" style="margin-top:16px;gap:8px"><button class="btn soft grow" id="freset">Сбросить всё</button><button class="btn grow" id="fapply">Показать</button></div>`);
  $('#fapply').onclick=()=>{MF={...MF,lang:$('#flang').value,denom:$('#fden').value,dist:+$('#fdist').value,access:$('#facc').value,free:$('#ffree').checked};store.set('mapF',MF);closeSheet();show('map');drawChips();drawPins();
    const n=meets.filter(passF).length;toast(n?`Найдено: ${n}`:'Ничего не нашлось — смягчи фильтры')};
  $('#freset').onclick=()=>{MF={when:'all',lang:'',denom:'',dist:0,access:'',free:false};store.set('mapF',MF);filter='all';closeSheet();drawChips();drawPins();toast('Фильтры сброшены')}}
window.openFilters=openFilters;
const v4DrawFeed=drawFeed;drawFeed=function(){v4DrawFeed();document.querySelectorAll('#s-feed button.card[data-m]').forEach(c=>{const m=meets.find(x=>x.id===+c.dataset.m);if(m&&m.cancelled)c.remove()})};

/* ---------- 2. Повторяющиеся мероприятия ---------- */
const REP_RU={none:'Не повторять',daily:'Каждый день',weekly:'Каждую неделю',biweekly:'Каждые две недели',monthly:'Каждый месяц',weekdays:'По выбранным дням недели',custom:'По своему расписанию (даты)'};
const MAXOCC=40, HORIZON=84;   // не больше 40 встреч и 12 недель вперёд за раз — без бесконечных строк
// Время серии считается в ЕЁ часовом поясе (tz), а не в поясе телефона: организатор может уехать.
// Несуществующее время (переход на летнее) сдвигается вперёд на величину перехода; время, которое
// бывает дважды (переход на зимнее), — первое из двух. Так же делает iCalendar (RFC 5545).
const _tzf={};
function tzParts(t,tz){const f=_tzf[tz]||(_tzf[tz]=new Intl.DateTimeFormat('en-US',{timeZone:tz,hourCycle:'h23',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',second:'2-digit'}));
  const p={};for(const x of f.formatToParts(new Date(t)))p[x.type]=x.value;return{y:+p.year,m:+p.month-1,d:+p.day,h:+p.hour%24,mi:+p.minute,s:+p.second}}
function tzOffset(t,tz){const p=tzParts(t,tz);return Date.UTC(p.y,p.m,p.d,p.h,p.mi,p.s)-Math.floor(t/1000)*1000}
function zonedTime(y,m,d,h,mi,tz){const w=Date.UTC(y,m,d,h,mi);
  const c=[w-tzOffset(w-864e5/2,tz),w-tzOffset(w+864e5/2,tz)].filter(t=>tzOffset(t,tz)===w-t);
  return new Date(c.length?Math.min(...c):w-tzOffset(w-864e5/2,tz))}
function occDates(rule,first,startHM,fromDate,tz){tz=tz||TZ;const [h,mi]=startHM.split(':').map(Number);const out=[];
  const ymd=s=>s.split('-').map(Number);
  const until=rule.until?(([y,m,d])=>zonedTime(y,m-1,d,23,59,tz))(ymd(rule.until)):null;
  const lim=new Date(Math.max(Date.now(),+first)+HORIZON*864e5);const end=until&&until<lim?until:lim;const total=rule.count||9999;
  const mk=(y,m,d)=>zonedTime(y,m,d,h,mi||0,tz);let k=0;
  if(rule.freq==='custom'){(rule.dates||[]).map(s=>{const[y,m,d]=ymd(s);return mk(y,m-1,d)}).sort((a,b)=>a-b).forEach(d=>{if(d>=fromDate&&out.length<MAXOCC)out.push(d)});return out}
  const f=tzParts(+first,tz),f0=Date.UTC(f.y,f.m,f.d),fwd=new Date(f0).getUTCDay(),fdom=f.d;
  for(let i=0;out.length<MAXOCC&&k<total;i++){const c=new Date(f0+i*864e5),y=c.getUTCFullYear(),m=c.getUTCMonth(),d=c.getUTCDate(),wd=c.getUTCDay();
    const x=mk(y,m,d);if(x>end)break;let take=false;
    if(rule.freq==='daily')take=true;else if(rule.freq==='weekly')take=wd===fwd;else if(rule.freq==='biweekly')take=wd===fwd&&i%14===0;
    else if(rule.freq==='monthly')take=d===fdom;else if(rule.freq==='weekdays')take=(rule.days||[]).includes(wd);
    if(take){k++;if(x>=fromDate)out.push(x)}}
  return out}
window.occDates=occDates;

// поле «Повторять» в форме собрания
const v4MeetForm=meetForm;
meetForm=function(pre){v4MeetForm(pre);const D=meetDraft;if(!D||!$('#fdu')||D.editId)return;D.rep=D.rep||'none';D.days=D.days||[];
  const box=document.createElement('div');box.innerHTML=`<label for="frep">Повторять</label><select id="frep">${Object.entries(REP_RU).map(([k,t])=>`<option value="${k}" ${D.rep===k?'selected':''}>${t}</option>`).join('')}</select>
   <div id="frepx"></div>`;$('#fdu').after(box);
  const draw=()=>{const r=$('#frep').value;D.rep=r;const x=$('#frepx');
    x.innerHTML=r==='weekdays'?`<div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:8px">${[1,2,3,4,5,6,0].map(i=>`<button class="chip ${D.days.includes(i)?'on':''}" data-wd="${i}" type="button">${WDS[i]}</button>`).join('')}</div>`:
     r==='custom'?`<label for="fdates">Даты через запятую</label><input id="fdates" placeholder="например: 2026-12-05, 2026-12-19" value="${esc(D.dates||'')}">`:'';
    if(r!=='none'&&r!=='custom')x.insertAdjacentHTML('beforeend',`<label for="funtil">До какой даты (необязательно)</label><input id="funtil" type="date" value="${esc(D.until||'')}"><p class="small" style="margin:4px 0 0">Встречи создаются на 12 недель вперёд и продлеваются сами, пока серия активна.</p>`);
    x.querySelectorAll('[data-wd]').forEach(b=>b.onclick=()=>{const i=+b.dataset.wd;D.days=D.days.includes(i)?D.days.filter(z=>z!==i):[...D.days,i];b.classList.toggle('on')})};
  $('#frep').onchange=draw;draw();
  const save=$('#fsave'),orig=save.onclick;
  save.onclick=async()=>{const rep=$('#frep').value;if(rep==='none')return orig();
    if(privateMeetingPlace($('#fp').value,$('#fv').value)&&($('#fa').value.trim()||$('#flx').checked)&&D.lat==null)return $('#ferr').textContent=privatePointRequired;
    D.dates=$('#fdates')?.value||'';D.until=$('#funtil')?.value||'';
    const rule={freq:rep};if(rep==='weekdays'){if(!D.days.length)return $('#ferr').textContent='Выбери дни недели';rule.days=D.days}
    if(rep==='custom'){rule.dates=D.dates.split(/[,;\s]+/).map(x=>x.trim()).filter(x=>/^\d{4}-\d{2}-\d{2}$/.test(x));if(!rule.dates.length)return $('#ferr').textContent='Укажи даты в виде 2026-12-05'}
    if(D.until)rule.until=D.until;
    // проверяем поля обычной формой: она создаст первую встречу; дальше — остальные встречи серии
    const t=$('#ft').value.trim();if(t.length<2)return $('#ferr').textContent='Напиши название';
    const first=new Date($('#fdt').value+'T00:00');if(isNaN(first))return $('#ferr').textContent='Проверь дату';const hm0=$('#fh').value||'19:00',dur=Math.round(parseFloat($('#fdu').value)*60);
    const dates=occDates(rule,first,hm0,new Date());if(!dates.length)return $('#ferr').textContent='По этому правилу нет будущих дат';
    save.disabled=true;$('#ferr').textContent=`Создаю серию: ${dates.length} встреч…`;
    const sr=await cloud('meet_series',{method:'POST',body:{rule,tz:TZ,start_local:hm0,dur_min:dur}});if(!sr||!sr[0]){save.disabled=false;return $('#ferr').textContent='Не получилось создать серию: '+(cloud.err||'нет связи')}
    window._seriesPlan={id:sr[0].id,dates,dur};
    // первая дата — в обычную форму, остальное допишет seriesAfterCreate
    const d0=dates[0];$('#fdt').value=d0.getFullYear()+'-'+two(d0.getMonth()+1)+'-'+two(d0.getDate());D.series_id=sr[0].id;save.disabled=false;orig()}};
window.meetForm=meetForm;
// после создания первой встречи — остальные встречи серии одним запросом
const v4CloudForSeries=cloud;
cloud=async function(path,o={}){
  const bp=String(path).split('?')[0]; // контракт: первая встреча пишется как meets?select=id — сравниваем путь без строки запроса
  if(bp==='meets'&&o.method==='POST'&&!Array.isArray(o.body)&&window._seriesPlan&&o.body&&!o.body.series_id){o.body.series_id=window._seriesPlan.id;o.body.tz=TZ}
  const r=await v4CloudForSeries(path,o);
  if(bp==='meets'&&o.method==='POST'&&!Array.isArray(o.body)&&window._seriesPlan&&r&&r[0]){const P=window._seriesPlan;window._seriesPlan=null;
    const b=o.body,rest=P.dates.slice(1).map(d=>({...b,starts_at:d.toISOString(),ends_at:new Date(+d+P.dur*6e4).toISOString()}));
    if(rest.length){const rr=await v4CloudForSeries('meets?select=id',{method:'POST',body:rest});
      if(rr&&rr.length){const pv=await v4CloudForSeries('meet_private?select=addr,lat,lng&meet_id=eq.'+r[0].id);window._seriesPriv={ids:rr.map(x=>x.id),first:r[0].id}}
      toast(`Серия создана ✓ ${1+(rr?rr.length:0)} встреч`)}}
  if(path==='meet_private'&&o.method==='POST'&&window._seriesPriv&&o.body&&o.body.meet_id===window._seriesPriv.first){const S=window._seriesPriv;window._seriesPriv=null;
    await v4CloudForSeries('meet_private',{method:'POST',body:S.ids.map(id=>({...o.body,meet_id:id}))})}
  return r};

// продление активных серий (только у организатора), чтобы всегда было ~12 недель вперёд
async function extendSeries(){if(!realSess())return;const ss=await cloud('meet_series?select=*&active=eq.true&uid=eq.'+me());if(!ss||!ss.length)return;
  for(const s of ss){const last=await cloud('meets?select='+MEET_COLS+'&series_id=eq.'+s.id+'&order=starts_at.desc&limit=1');const L=last&&last[0];if(!L)continue;
    if(Date.parse(L.starts_at)>Date.now()+42*864e5)continue;const from=new Date(Date.parse(L.starts_at)+6e4);
    const first=new Date(L.starts_at);const dates=occDates(s.rule,first,s.start_local,from,s.tz).filter(d=>+d>Date.parse(L.starts_at));if(!dates.length)continue;
    const base={...L};['id','created_at','going','is_exception','status'].forEach(k=>delete base[k]);
    const hh=(await meetHosts([L.id])).get(L.id)||{};base.host=hh.host||'';base.nick=hh.nick||'';
    const rows=await cloud('meets?select=id',{method:'POST',body:dates.map(d=>({...base,starts_at:d.toISOString(),ends_at:new Date(+d+s.dur_min*6e4).toISOString()}))});
    const pv=await cloud('meet_private?select=addr,lat,lng&meet_id=eq.'+L.id);if(rows&&pv&&pv[0])await cloud('meet_private',{method:'POST',body:rows.map(x=>({meet_id:x.id,...pv[0]}))})}}
setTimeout(extendSeries,4000);

// для организатора: изменить / отменить встречу или всю серию
const v4Host=window.meetHostExtras;
window.meetHostExtras=async function(m){await v4Host(m);const sh=$('#sheet');if(!sh||window._mid!==m.id||$('#medit'))return;const del=$('#mdel');const box=document.createElement('div');
  box.innerHTML=`<div class="row" style="gap:8px;margin-top:12px;flex-wrap:wrap"><button class="btn soft grow" id="medit">✏️ Изменить</button><button class="btn soft grow" id="mcancel" style="color:#e0334f">${m.cancelled?'↩︎ Вернуть':'Отменить'}</button></div>
   ${m.series_id?'<p class="small" style="margin:6px 0 0">🔁 Это встреча из серии — можно изменить только её или всю серию.</p>':''}`;
  const hc=(await meetHosts([m.sid])).get(m.sid)||{};
  if(window._mid!==m.id||$('#medit'))return;
  box.insertAdjacentHTML('afterbegin',`<div class="card row" style="margin-top:12px"><span class="grow">Показывать моё имя<br><span class="small">Выключено по умолчанию: имя ведущего видят только те, кому разрешён доступ к собранию</span></span><input type="checkbox" class="sw" id="mhostpub" ${hc.consent?'checked':''} aria-label="Показывать моё имя"></div>`);
  (del||sh.lastElementChild).before(box);
  $('#mhostpub').onchange=async e=>{const on=e.target.checked;e.target.disabled=true;
    const r=await cloud('meets?id=eq.'+m.sid,{method:'PATCH',prefer:'return=minimal',body:{host_public:on}});
    e.target.disabled=false;
    if(r===null){e.target.checked=!on;return toast('Не сохранилось. Проверь интернет')}
    window._hmCache=null;toast(on?'Имя видно тем, кому разрешён доступ':'Имя скрыто от всех')};
  $('#medit').onclick=()=>m.series_id?askScope('Изменить',sc=>editMeet(m,sc)):editMeet(m,'one');
  $('#mcancel').onclick=()=>{if(m.cancelled)return setStatus(m,'one','active');m.series_id?askScope('Отменить',sc=>setStatus(m,sc,'cancelled')):(confirm('Отменить собрание? Участники получат уведомление.')&&setStatus(m,'one','cancelled'))}};
function askScope(verb,cb){sheet(`<h2 style="margin-top:0">${verb}</h2><button class="btn full" id="sc1">Только эту встречу</button><button class="btn soft full" id="sc2" style="margin-top:8px">Эту и все следующие в серии</button>`);$('#sc1').onclick=()=>cb('one');$('#sc2').onclick=()=>cb('series')}
async function setStatus(m,scope,st){const q=scope==='series'?`meets?series_id=eq.${m.series_id}&starts_at=gte.${new Date(Math.min(m.starts,Date.now())).toISOString()}&select=id`:'meets?id=eq.'+m.sid+'&select=id';
  const r=await cloud(q,{method:'PATCH',body:{status:st,...(scope==='one'&&m.series_id?{is_exception:true}:{})}});
  if(scope==='series'&&st==='cancelled')await cloud('meet_series?id=eq.'+m.series_id,{method:'PATCH',body:{active:false}});
  if(!r)return toast(cloud.err||'Не получилось');closeSheet();toast(st==='cancelled'?`Отменено ✓ ${r.length>1?r.length+' встреч · ':''}участники получат уведомление`:'Собрание снова в силе ✓');syncMeets()}
async function editMeet(m,scope,draft={}){const s=new Date(m.starts),dv=s.getFullYear()+'-'+two(s.getMonth()+1)+'-'+two(s.getDate()),dur=Math.round(((m.ends||m.starts+72e5)-m.starts)/6e4);
  const pv=await cloud('meet_private?select=addr,lat,lng&meet_id=eq.'+m.sid);const addr=(pv&&pv[0]&&pv[0].addr)||'',pex=pv&&pv[0]&&pv[0].lat!=null?pv[0]:null;
  sheet(`<h2 style="margin-top:0">${scope==='series'?'Изменить серию':'Изменить встречу'}</h2>
   <label for="et">Название</label><input id="et" value="${esc(m.t)}" maxlength="80">
   <div class="row">${scope==='one'?`<div class="grow"><label for="ed">Дата</label><input id="ed" type="date" value="${dv}"></div>`:''}<div class="grow"><label for="eh">Начало</label><input id="eh" type="time" value="${two(s.getHours())}:${two(s.getMinutes())}"></div><div class="grow"><label for="edu">Минут</label><input id="edu" type="number" min="15" max="1440" value="${dur}"></div></div>
   <label for="ea2">Адрес</label><input id="ea2" value="${esc(addr)}">
   <button class="btn soft full" id="epick" style="margin-top:8px">${draft.point?'✓ Точка выбрана — изменить':'📍 Указать точку на карте'}</button>
   <label for="en">Ориентир</label><input id="en" value="${esc(m.pnote||'')}" maxlength="300">
   ${m.vis!=='invite'?`<label for="evis">Кто может прийти</label><select id="evis"><option value="all" ${m.vis==='all'?'selected':''}>Открыто всем</option><option value="approved" ${!isOpenM(m)&&m.vis!=='all'?'selected':''}>Закрытое — по заявке</option></select>
   <label id="elxw" style="display:${m.vis==='all'?'flex':'none'}"><input type="checkbox" id="elx" ${isOpenM(m)?'checked':''}> Показать точное место на карте всем</label>`:''}
   <label for="eab">Описание</label><textarea id="eab" rows="3" maxlength="600">${esc(m.about||'')}</textarea>
   <p class="small">Участники получат уведомление о переносе или смене места.</p><p class="small" id="eerr" style="color:#d33;min-height:18px"></p><button class="btn full" id="esave">Сохранить</button>`);
  const editFields=['et','ed','eh','edu','ea2','en','evis','eab'];
  for(const id of editFields){if($('#'+id)&&draft[id]!=null)$('#'+id).value=draft[id]}
  if($('#elx')&&draft.consent!=null)$('#elx').checked=draft.consent;
  const visibility=()=>$('#evis')?.value||m.vis;
  const privatePlace=()=>privateMeetingPlace(m.place,visibility())||privateMeetingPlace(m.place,m.vis);
  {const ev=$('#evis'),w=$('#elxw');if(ev&&w){ev.onchange=()=>{w.style.display=ev.value==='all'?'flex':'none'};ev.onchange()}}
  $('#epick').onclick=()=>{
    const fields=Object.fromEntries(editFields.map(id=>[id,$('#'+id)?.value]));
    const consent=$('#elx')?.checked;
    pickPlace(draft.point||pex||(m.lat!=null?{lat:m.lat,lng:m.lng}:null),
      point=>editMeet(m,scope,{...fields,consent,point:point||draft.point}),
      {publicGeocoding:!privatePlace()})};
  $('#esave').onclick=async()=>{const [h,mi]=$('#eh').value.split(':').map(Number),du=Math.max(15,+$('#edu').value||120),body={t:$('#et').value.trim()||m.t,about:$('#eab').value.trim()||null,place_note:$('#en').value.trim()||null};
    const nv=visibility(),lx=nv==='all'&&!!($('#elx')&&$('#elx').checked);const opening=lx&&!isOpenM(m);
    const na0=$('#ea2').value.trim(),addressChanged=na0!==addr;
    if(privatePlace()&&na0&&addressChanged&&!draft.point)return $('#eerr').textContent=privatePointRequired;
    if(nv!==m.vis)body.vis=nv;if(lx!==isOpenM(m))body.loc_exact=lx;   // согласие на точное место — явная галочка, для любого типа места
    if(opening&&m.place==='home'&&!confirm('Точное место станет видно всем, а собрание проходит у тебя дома.\n\nТочный адрес и место на карте увидят все пользователи «Собрания», в том числе гости.\n\nПоказать точное место?'))return $('#eerr').textContent='Не сохранено. Можно снять галочку точного места.';
    $('#esave').disabled=true;let rows=[];
    if(previewDb&&!(await cloud('meet_place_private?select=meet_id&limit=0'))){$('#esave').disabled=false;return $('#eerr').textContent='На тестовой базе нужны миграции 012 и 013. Собрание не сохранено.'}
    const g0=draft.point||(!privatePlace()&&na0&&addressChanged?await geocode(na0):null);
    if(!privatePlace()&&na0&&addressChanged&&!g0){$('#esave').disabled=false;return $('#eerr').textContent='Не удалось найти адрес. Уточни его или отметь точку на карте.'}
    const point=g0||(opening?pex:null);if(point){body.lat=point.lat;body.lng=point.lng}
    if(scope==='one'){const d=new Date($('#ed').value+'T00:00');d.setHours(h,mi||0,0,0);rows=[{id:m.sid,starts:d}]}
    else{const fut=await cloud(`meets?select=id,starts_at&series_id=eq.${m.series_id}&is_exception=eq.false&starts_at=gte.${new Date(Math.min(m.starts,Date.now())).toISOString()}`);rows=(fut||[]).map(x=>{const d=new Date(x.starts_at);d.setHours(h,mi||0,0,0);return{id:x.id,starts:d}});
      await cloud('meet_series?id=eq.'+m.series_id,{method:'PATCH',body:{start_local:two(h)+':'+two(mi||0),dur_min:du}})}
    for(const r of rows){await cloud('meets?id=eq.'+r.id,{method:'PATCH',prefer:'return=minimal',body:{...body,starts_at:r.starts.toISOString(),ends_at:new Date(+r.starts+du*6e4).toISOString(),...(scope==='one'&&m.series_id?{is_exception:true}:{})}});
      if(addressChanged||g0){await cloud('meet_private?meet_id=eq.'+r.id,{method:'PATCH',body:{addr:na0||null,...(g0?{lat:g0.lat,lng:g0.lng}:{})}})}}
    closeSheet();toast(`Сохранено ✓ ${rows.length>1?rows.length+' встреч':''}`);syncMeets()}}

window.editMeet=editMeet;
/* ---------- 3. Календарь ---------- */
let calV=store.get('calV','week'),calD=dayStart(new Date()),calF='all',calExtra=[],remind=store.get('remind',{});
function ensureCal(){if($('#s-cal'))return;const s=document.createElement('section');s.className='screen';s.id='s-cal';$('#s-feed').after(s)}
const v4Show=show;show=function(n){if(n==='cal'){ensureCal();v4Show('cal');document.querySelectorAll('.tab').forEach(t=>t.classList.remove('on'));drawCal();return}v4Show(n)};
window.show=show;window.openCal=()=>show('cal');
async function loadCalExtra(){if(!realSess()){calExtra=[];return}
  const [rq,inv,fol]=await Promise.all([cloud('meet_reqs?select=meet_id,status&uid=eq.'+me()),cloud('meet_invites?select=meet_id&uid=eq.'+me()),cloud('church_follows?select=church_id&uid=eq.'+me())]);
  const ids=[...new Set([...(rq||[]).map(x=>x.meet_id),...(inv||[]).map(x=>x.meet_id)])],chs=(fol||[]).map(x=>x.church_id);
  const since=new Date(Date.now()-120*864e5).toISOString();
  const [a,b,c]=await Promise.all([ids.length?cloud('meets?select='+MEET_COLS+'&id=in.'+inList(ids)):[],cloud('meets?select='+MEET_COLS+'&uid=eq.'+me()+'&starts_at=gte.'+since+'&order=starts_at.desc&limit=300'),chs.length?cloud('meets?select='+MEET_COLS+'&church_id=in.'+inList(chs)+'&starts_at=gte.'+since+'&limit=300'):[]]);
  const inv2=new Set((inv||[]).map(x=>x.meet_id)),rqm=new Map((rq||[]).map(x=>[x.meet_id,x.status])),chset=new Set(chs);
  const map=new Map();[...(a||[]),...(b||[]),...(c||[])].forEach(r=>map.set(r.id,r));
  const hmC=await meetHosts([...map.keys()]);
  calExtra=[...map.values()].map(r=>({id:SRV+r.id,sid:r.id,srv:true,t:r.t,type:r.type,cat:r.category,place:r.place_kind,area:r.area||'',lat:r.lat,lng:r.lng,lang:r.lang,vis:r.vis,hok:('loc_exact' in r)?!!r.loc_exact:(r.place_kind!=='home'||!!r.home_addr_ok),starts:Date.parse(r.starts_at),ends:r.ends_at?Date.parse(r.ends_at):null,
    mine:r.uid===me(),going:rqm.get(r.id)||null,invited:inv2.has(r.id),church:chset.has(r.church_id),church_id:r.church_id,cancelled:r.status==='cancelled',series_id:r.series_id,host:(hmC.get(r.id)||{}).host||'',n:r.going||0}))}
function calList(){const base=new Map();[...meets.filter(m=>m.starts),...calExtra].forEach(m=>{const o=base.get(m.id)||{};base.set(m.id,{...o,...m,going:m.going||o.going||going[m.id]||null})});
  let L=[...base.values()];
  if(calF==='mine')L=L.filter(m=>m.mine||m.going==='ok'||m.going==='wait');if(calF==='church')L=L.filter(m=>m.church);if(calF==='inv')L=L.filter(m=>m.invited);
  if(calF==='past')L=L.filter(m=>(m.ends||m.starts+72e5)<Date.now()&&(m.mine||m.going==='ok'));else if(calF!=='all')L=L.filter(m=>(m.ends||m.starts+72e5)>=Date.now()-864e5);
  return L.sort((a,b)=>a.starts-b.starts)}
function calRow(m){const st=stOf(m),s=new Date(m.starts);return `<button class="calrow ${st}" data-cm="${m.id}">${window.evIcon?evIcon(m,40):''}<span class="evt"><b>${esc(m.t)}</b><span class="small">${hm(s)}${m.ends?'–'+hm(new Date(m.ends)):''} · ${esc(m.area||'')}</span>
  <span class="small">${st==='cancelled'?'<b style="color:#e0334f">Отменено</b>':st==='live'?'<b style="color:#16a34a">● Идёт сейчас</b>':st==='past'?'Завершено':''}${m.mine?' · ты ведёшь':m.going==='ok'?' · ты идёшь':m.going==='wait'?' · заявка':''}${m.invited?' · приглашение':''}${m.church?' · церковь':''}${m.series_id?' · 🔁':''}${remind[m.id]?' · 🔔':''}</span></span></button>`}
async function drawCal(){const s=$('#s-cal');if(!s)return;if(!s.dataset.ld){s.dataset.ld=1;s.innerHTML='<h1>Календарь</h1><p class="small">Загружаю…</p>';await loadCalExtra()}
  const L=calList(),T=dayStart(new Date());
  const head=`<div class="row" style="align-items:center"><h1 class="grow" style="margin:0">Календарь</h1><button class="btn soft" id="calics" style="height:38px" title="Экспорт в календарь телефона">⤓ ICS</button></div>
   <div class="calseg">${[['day','День'],['week','Неделя'],['month','Месяц']].map(([k,t])=>`<button class="${calV===k?'on':''}" data-cv="${k}">${t}</button>`).join('')}</div>
   <div style="display:flex;gap:6px;overflow-x:auto;padding:4px 0 8px">${[['all','Все'],['mine','Мои'],['church','Мои церкви'],['inv','Приглашения'],['past','История']].map(([k,t])=>`<button class="chip ${calF===k?'on':''}" data-cf="${k}">${t}</button>`).join('')}</div>
   <div class="row calnav"><button class="lnk" id="calp" aria-label="Назад">‹</button><b class="grow" style="text-align:center">${calTitle()}</b><button class="lnk" id="caln" aria-label="Вперёд">›</button></div>
   ${sameDay(calD,T)?'':'<button class="lnk small" id="caltoday" style="display:block;margin:0 auto 6px">Сегодня</button>'}`;
  let body='';
  if(calV==='month'){const f=new Date(calD.getFullYear(),calD.getMonth(),1),st=new Date(f);st.setDate(1-((f.getDay()+6)%7));
    body=`<div class="calgrid">${['Пн','Вт','Ср','Чт','Пт','Сб','Вс'].map(d=>`<span class="cgh">${d}</span>`).join('')}${Array.from({length:42},(_,i)=>{const d=new Date(st);d.setDate(st.getDate()+i);const ev=L.filter(m=>sameDay(m.starts,d));
      return `<button class="cgd${d.getMonth()!==calD.getMonth()?' out':''}${sameDay(d,T)?' today':''}${sameDay(d,calD)?' sel':''}" data-cd="${+d}"><span>${d.getDate()}</span><i>${ev.slice(0,3).map(m=>`<em style="background:${(window.CAT_VIS&&CAT_VIS[m.cat||TYPE2CAT[m.type]||'other']||['','#999'])[1]}${m.cancelled?';opacity:.35':''}"></em>`).join('')}</i></button>`}).join('')}</div>
      <h3 style="margin:14px 0 6px">${calD.toLocaleDateString('ru-RU',{day:'numeric',month:'long',weekday:'long'})}</h3>${L.filter(m=>sameDay(m.starts,calD)).map(calRow).join('')||'<p class="small">Нет собраний</p>'}`}
  else{const days=calV==='day'?1:7,st=new Date(calD);if(calV==='week')st.setDate(calD.getDate()-((calD.getDay()+6)%7));
    body=Array.from({length:days},(_,i)=>{const d=new Date(st);d.setDate(st.getDate()+i);const ev=L.filter(m=>sameDay(m.starts,d));if(calV==='week'&&!ev.length&&!sameDay(d,T))return `<div class="calday empty"><span>${WDS[d.getDay()]} ${d.getDate()}</span><span class="small">—</span></div>`;
      return `<div class="calday${sameDay(d,T)?' today':''}"><span>${d.toLocaleDateString('ru-RU',{weekday:'short',day:'numeric',month:'short'})}${sameDay(d,T)?' · сегодня':''}</span>${ev.map(calRow).join('')||'<p class="small" style="margin:4px 0">Нет собраний</p>'}</div>`}).join('')}
  if(calF==='past'){body=`<h3 style="margin:8px 0 6px">История: где ты был и что вёл</h3>${L.slice().reverse().map(calRow).join('')||'<p class="small">Пока пусто</p>'}`}
  s.innerHTML=head+body+(!realSess()?'<p class="small" style="margin-top:14px">Демо-режим: показаны примеры. Войди по почте — тут будут твои собрания, церкви и приглашения.</p>':'');
  s.onclick=e=>{const t=e.target;const v=t.closest('[data-cv]');if(v){calV=v.dataset.cv;store.set('calV',calV);return drawCal()}const f=t.closest('[data-cf]');if(f){calF=f.dataset.cf;return drawCal()}
    const d=t.closest('[data-cd]');if(d){calD=dayStart(+d.dataset.cd);return drawCal()}const m=t.closest('[data-cm]');if(m)return calEvent(+m.dataset.cm);
    if(t.id==='calp'||t.id==='caln'){const k=t.id==='calp'?-1:1;if(calV==='month')calD=new Date(calD.getFullYear(),calD.getMonth()+k,1);else calD.setDate(calD.getDate()+k*(calV==='week'?7:1));return drawCal()}
    if(t.id==='caltoday'){calD=dayStart(new Date());return drawCal()}if(t.id==='calics')return icsDownload(L.filter(m=>!m.cancelled&&(m.ends||m.starts)>=Date.now()&&(m.mine||m.going==='ok'||m.going==='wait')),'sobranie-moi-sobraniya')}}
function calTitle(){if(calV==='month')return calD.toLocaleDateString('ru-RU',{month:'long',year:'numeric'});if(calV==='day')return calD.toLocaleDateString('ru-RU',{weekday:'long',day:'numeric',month:'long'});
  const st=new Date(calD);st.setDate(calD.getDate()-((calD.getDay()+6)%7));const en=new Date(st);en.setDate(st.getDate()+6);return st.getDate()+' '+st.toLocaleDateString('ru-RU',{month:'short'})+' – '+en.getDate()+' '+en.toLocaleDateString('ru-RU',{month:'short'})}
function calEvent(id){const m=calList().find(x=>x.id===id);if(!m)return;
  sheet(`<div class="row" style="gap:12px">${evIcon(m,52)}<div class="grow"><h2 style="margin:0">${esc(m.t)}</h2><p class="small" style="margin:2px 0 0">${esc(timeOf(m))}</p></div></div>
   <div class="row" style="gap:8px;margin-top:14px;flex-wrap:wrap"><button class="btn grow" id="ceopen">Открыть собрание</button><button class="btn soft grow" id="ceics">📅 В календарь телефона</button></div>
   ${m.starts>Date.now()&&!m.cancelled?`<label class="row" style="margin-top:14px"><span class="grow">Напомнить за 1 час<br><span class="small">Пока приложение открыто — уведомление; в календаре телефона — всегда (через ICS)</span></span><input type="checkbox" class="sw" id="cerem" ${remind[m.id]?'checked':''}></label>`:''}`);
  $('#ceopen').onclick=()=>{closeSheet();openMeet(m.id)};$('#ceics').onclick=()=>icsDownload([m],'sobranie-'+(m.sid||m.id));
  if($('#cerem'))$('#cerem').onchange=async e=>{if(e.target.checked){remind[m.id]={at:m.starts-36e5,t:m.t};try{if(window.Notification&&Notification.permission==='default')await Notification.requestPermission()}catch(_){}}else delete remind[m.id];store.set('remind',remind);toast(e.target.checked?'Напомню за час ✓':'Напоминание выключено')}}
setInterval(()=>{const n=Date.now();Object.entries(remind).forEach(([id,r])=>{if(r.at<=n&&r.at>n-36e5&&!r.done){r.done=1;store.set('remind',remind);const t='Через час: '+r.t;toast('🔔 '+t);try{if(window.Notification&&Notification.permission==='granted')new Notification('Собрание',{body:t})}catch(e){}}})},30000);

/* ICS: стандартный файл календаря — открывается в календаре iPhone и Android */
const icsEsc=t=>String(t||'').replace(/\\/g,'\\\\').replace(/\n/g,'\\n').replace(/[,;]/g,c=>'\\'+c);
const icsDt=ms=>new Date(ms).toISOString().replace(/[-:]/g,'').replace(/\.\d{3}/,'');
function icsText(list){const L=['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//Sobranie//RU','CALSCALE:GREGORIAN','METHOD:PUBLISH'];
  list.forEach(m=>{L.push('BEGIN:VEVENT','UID:sobranie-'+(m.sid||m.id)+'@sobranie.app','DTSTAMP:'+icsDt(Date.now()),'DTSTART:'+icsDt(m.starts),'DTEND:'+icsDt(m.ends||m.starts+72e5),'SUMMARY:'+icsEsc(m.t),
    'LOCATION:'+icsEsc(m.area||''),'DESCRIPTION:'+icsEsc((m.about?m.about+'\n':'')+'Приложение «Собрание». Точный адрес — в приложении после одобрения.'),
    'BEGIN:VALARM','TRIGGER:-PT1H','ACTION:DISPLAY','DESCRIPTION:'+icsEsc(m.t),'END:VALARM','END:VEVENT')});
  L.push('END:VCALENDAR');return L.join('\r\n')}
function icsDownload(list,name){if(!list.length)return toast('Нечего добавлять — нет будущих собраний');const b=new Blob([icsText(list)],{type:'text/calendar;charset=utf-8'}),u=URL.createObjectURL(b),a=document.createElement('a');
  a.href=u;a.download=name+'.ics';document.body.append(a);a.click();setTimeout(()=>{URL.revokeObjectURL(u);a.remove()},4000);toast(list.length>1?`Файл календаря: ${list.length} собраний`:'Открой файл — собрание добавится в календарь')}
Object.assign(window,{icsText,icsDownload,drawCal});

/* кнопки входа в календарь */
/* 01.12.2026: кнопка «Календарь» убрана из раздела «Сейчас» — календарь открывается из профиля (#pfcal) */
const v4DrawProfileCal=drawProfile;drawProfile=function(){v4DrawProfileCal();const a=$('#psearch');if(a&&!$('#pcal')){a.insertAdjacentHTML('afterend','<button class="btn soft full" id="pcal" style="margin-top:8px">📅 Мой календарь собраний</button>');$('#pcal').onclick=()=>show('cal')}};
Object.assign(window,{drawPins,drawChips,drawFeed,drawProfile});
drawChips();
