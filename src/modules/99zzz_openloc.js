/* ==== Открытые места: точный адрес ячеек, маршрут; закрытые — по выбору организатора ==== */
// карточка ячейки: точный адрес (открытая — всем; закрытая — лидеру и одобренным) + расстояние и маршрут
const vOLopen=openCell;openCell=async function(id){await vOLopen.apply(this,arguments);const c=cells.find(x=>x.id===id);const sh=$('#sheet');if(!c||!sh)return;
  const p=await cloud('cell_private?select=addr,lat,lng&cell_id=eq.'+id);const a=p&&p[0];if(!$('#sheet')||!sh.classList.contains('on'))return;
  const row=sh.querySelector('.row[style*="margin-top:12px"]')||sh.querySelector('.row');if(!row||$('#maddr'))return;
  const open=c.access==='open';const box=document.createElement('div');box.className='lock';box.id='maddr';box.style.marginTop='12px';
  box.innerHTML=a&&(a.addr||a.lat!=null)?`📍 Адрес встреч: <b>${esc(a.addr||'точка на карте')}</b><br><span class="small">${open&&c.loc_exact?'Открытая ячейка — адрес виден всем':'Виден лидеру и участникам ячейки'}</span>`
    :open&&c.loc_exact?`Район: <b>${esc(c.area||'—')}</b>`:`Район: <b>${esc(c.area||'—')}</b>. Точный адрес увидят участники после одобрения лидером`;
  row.before(box);const m={lat:c.lat,lng:c.lng,vis:open?'all':'approved',place:'home',hok:open&&!!(c.loc_exact||(a&&a.lat!=null)),t:c.name};
  if((a&&a.lat!=null)||c.lat!=null){try{tripPut(m,a&&a.lat!=null?{lat:a.lat,lng:a.lng}:(open&&c.loc_exact?{lat:c.lat,lng:c.lng}:null))}catch(e){}}};
window.openCell=openCell;
// редактирование ячейки: подставить сохранённый адрес
const vOLedit=editCell;editCell=function(c){window._cellPriv=null;vOLedit.apply(this,arguments);const box=$('#cad');if(!box)return;
  const acc=$('#cac'),h=()=>{const t=$('#cadh');if(t)t.textContent=acc&&acc.value==='open'?'Открытая ячейка: точный адрес и маршрут увидят все. Если это дом — перед сохранением спросим подтверждение.':'Закрытая: на карте — только район, точный адрес увидят одобренные участники.'};
  if(acc)acc.addEventListener('change',h);h();
  if(c&&c.id)cloud('cell_private?select=addr,lat,lng&cell_id=eq.'+c.id).then(r=>{const a=r&&r[0];window._cellPriv=a||null;if(a&&$('#cad')&&!$('#cad').value)$('#cad').value=a.addr||''})};
window.editCell=editCell;
// совместимость: если на сервере ещё нет миграции 012 (нет полей согласия) — повторяем запрос без них, по старым правилам
const vOLcloud=cloud;cloud=async function(path,o={}){const r=await vOLcloud(path,o);
  if(!previewDb&&r==null&&o&&o.body&&/home_addr_ok|loc_exact/.test(cloud.err||vOLcloud.err||'')){const strip=b=>{const x={...b};delete x.home_addr_ok;delete x.loc_exact;return x};
    return vOLcloud(path,{...o,body:Array.isArray(o.body)?o.body.map(strip):strip(o.body)})}
  return r};
