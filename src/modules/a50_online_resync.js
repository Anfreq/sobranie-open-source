/* ==== Восстановление после обрыва связи ====
   Найдено тестом stage20 (01.12.2026): после возвращения интернета приложение писало «Связь вернулась», но данные
   (собрания, чаты, уведомления, молитвы) обновлялись только при следующем плановом опросе. Теперь при событии
   'online' всё основное перечитывается сразу — один раз, с небольшой паузой, чтобы сеть успела подняться. */
let reSyncT=null;
addEventListener('online',()=>{clearTimeout(reSyncT);reSyncT=setTimeout(()=>{
  for(const f of [()=>syncMeets(),()=>syncChats(),()=>typeof syncNotifs==='function'&&syncNotifs(),()=>syncPrayers(true)]){try{const p=f();if(p&&p.catch)p.catch(()=>{})}catch(e){}}
},700)});
