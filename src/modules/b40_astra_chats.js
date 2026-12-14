// «Собрание» — новый интерфейс Astra, этап 5: чаты, сообщения, уведомления. Только оформление под html.ui-astra:
// разметку, запросы, опрос сообщений, отправку и права не меняем (openSrvChat, drawChats, openNotifs — прежние).
// кнопка «Отправить» в новом интерфейсе — значок; подпись для VoiceOver сохраняется
(function(){const mo=new MutationObserver(()=>{const b=document.querySelector('#s-chat #ms');if(b&&!b.getAttribute('aria-label'))b.setAttribute('aria-label',(b.textContent||'Отправить').trim()||'Отправить')});
  const s=$('#s-chat');if(s)mo.observe(s,{childList:true,subtree:true})})();
