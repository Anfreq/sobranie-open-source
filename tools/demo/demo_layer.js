/* ДЕМО-СЛОЙ «Собрания»: подменяет ВСЕ запросы к серверу (/rest/v1, /auth/v1, /storage/v1, /functions) вымышленными данными.
   Ни один запрос не уходит на настоящую базу: в сборке нет её адреса, а fetch для этих путей отвечает здесь же.
   Данные выдуманы (адреса example.test, имена вымышленные). Записи «успешны», но нигде не сохраняются. */
(function(){
  'use strict';
  var U='00000000-0000-0000-0000-00000000000a', B='00000000-0000-0000-0000-00000000000b', C='00000000-0000-0000-0000-00000000000c';
  var now=Date.now(), iso=function(ms){return new Date(ms).toISOString()};
  var H=3600e3, D=86400e3;
  var MEETS=[
   {id:11,uid:B,t:'Вечерняя молитва в парке',type:'pray',category:'prayer',place_kind:'park',place_note:'у фонтана',capacity:10,going:3,lat:54.3233,lng:10.1394,area:'Центр',lang:'Русский',host:'Борис',nick:'boris',about:'Короткая молитва и чай. Приходите, кто может.',starts_at:iso(now-1800e3),ends_at:iso(now+H),vis:'all'},
   {id:12,uid:B,t:'Домашняя ячейка «Свет»',type:'home',category:'cell',place_kind:'home',capacity:6,going:4,lat:54.3380,lng:10.1500,area:'Гаарден',lang:'Русский',host:'Борис',nick:'boris',about:'Адрес — после одобрения ведущим.',starts_at:iso(now+D),ends_at:iso(now+D+2*H),vis:'approved'},
   {id:13,uid:U,t:'Разбор Евангелия от Иоанна',type:'book',category:'bible',place_kind:'cafe',capacity:8,going:2,lat:54.3140,lng:10.1210,area:'Вик',lang:'Русский',host:'Демо',nick:'demo',about:'Читаем по главе, обсуждаем.',starts_at:iso(now+2*D),ends_at:iso(now+2*D+2*H),vis:'all'},
   {id:14,uid:C,t:'Прославление и чай',type:'worship',category:'worship',place_kind:'church',capacity:40,going:12,lat:54.3290,lng:10.1330,area:'Центр',lang:'Deutsch / Русский',host:'Лидия',nick:'lidia',about:'Открытая встреча, всех ждём.',starts_at:iso(now+3*D),ends_at:iso(now+3*D+2*H),vis:'all'}
  ];
  var PROFILES={}; PROFILES[B]={uid:B,name:'Борис',nick:'boris',kind:'pastor',verified:true,private:false}; PROFILES[C]={uid:C,name:'Лидия',nick:'lidia',kind:'member',verified:false,private:false}; PROFILES[U]={uid:U,name:'Демо',nick:'demo',kind:'member',verified:false,private:false};
  var CELLS=[{id:3,name:'Ячейка «Свет»',leader:B,members:5,access:'closed',ckind:'permanent',lang:'Русский',area:'Гаарден',schedule:[{d:3,t:'19:00',n:'Встреча'}],lat:54.338,lng:10.15}];
  var NOTES=[{id:1,kind:'meets',title:'Новая встреча рядом',body:'«Вечерняя молитва в парке» — сегодня',ref:'meet:11',read:false,created_at:iso(now-2*H)}];
  function b64(s){return btoa(unescape(encodeURIComponent(s))).replace(/=+$/,'').replace(/\+/g,'-').replace(/\//g,'_')}
  function jwt(){return b64('{"alg":"HS256"}')+'.'+b64(JSON.stringify({sub:U,exp:Math.floor(now/1000)+86400,is_anonymous:false,email:'demo@example.test'}))+'.demo'}
  function resp(d,s){return new Response(d===null?'':JSON.stringify(d),{status:s||200,headers:{'content-type':'application/json'}})}
  function rest(path,m){
    if(m!=='GET'&&m!=='HEAD'){ if(/^meets/.test(path)) return resp([{id:99}]); if(/^rpc\//.test(path)) return resp(null); return resp([{id:1}]); }
    if(/^meets\?select=place_photo/.test(path)) return resp([{place_photo:null}]);
    if(/^meets/.test(path)) return resp(MEETS);
    if(/^rpc\/meet_hosts/.test(path)) return resp(MEETS.map(function(x){return {id:x.id,host:x.host,nick:x.nick}}));
    if(/^rpc\/social_counts/.test(path)) return resp([{followers:12,following:7,meetings:4,requests:0,i_follow:null,follows_me:false}]);
    if(/^rpc\/is_mod/.test(path)) return resp(false);
    if(/^rpc\//.test(path)) return resp([]);
    if(/^notifications/.test(path)) return resp(NOTES);
    if(/^cells\?select/.test(path)) return resp(CELLS);
    if(/^profiles_public/.test(path)){ var m1=/uid=eq\.([0-9a-f-]+)/.exec(path); if(m1&&PROFILES[m1[1]]) return resp([PROFILES[m1[1]]]); return resp(Object.keys(PROFILES).map(function(k){return PROFILES[k]})); }
    return resp([]);
  }
  var real=window.fetch.bind(window);
  window.fetch=function(input,init){
    var url=typeof input==='string'?input:(input&&input.url)||''; var m=((init&&init.method)||(input&&input.method)||'GET').toUpperCase();
    var a=/\/rest\/v1\/(.*)$/.exec(url); if(a) return Promise.resolve(rest(a[1],m));
    if(/\/auth\/v1\//.test(url)){
      if(/\/settings/.test(url)) return Promise.resolve(resp({external:{email:true,google:false,phone:false},mailer_autoconfirm:true}));
      if(/grant_type=password|grant_type=refresh_token/.test(url)) return Promise.resolve(resp({access_token:jwt(),refresh_token:'demo',expires_in:86400,token_type:'bearer',user:{id:U,email:'demo@example.test',email_confirmed_at:iso(now-30*D),user_metadata:{full_name:'Демо'}}}));
      return Promise.resolve(resp({}));
    }
    if(/\/storage\/v1\//.test(url)||/\/\.netlify\/functions\//.test(url)||/\/api\//.test(url)) return Promise.resolve(resp({demo:true}));
    return real(input,init);
  };
  try{
    localStorage.setItem('sob_privOk',JSON.stringify('demo@example.test'));
    localStorage.setItem('sob_lang','"ru"');
    localStorage.setItem('sob_tour2_demo@example.test','true');
  }catch(e){}
  function banner(){
    var d=document.createElement('div'); d.id='demoBanner';
    d.style.cssText='position:fixed;left:0;right:0;top:0;z-index:99999;background:#1c1c1e;color:#f5e6b8;font:600 11px/1.2 system-ui,sans-serif;padding:3px 8px;opacity:.92;pointer-events:none;text-align:center';
    d.textContent='ДЕМО · вымышленные данные · база не подключена';
    document.body.appendChild(d);
  }
  document.addEventListener('DOMContentLoaded',function(){banner();
    var n=0,t=setInterval(function(){ n++;
      var id=document.getElementById('aid'),pw=document.getElementById('apw'),go=document.getElementById('ago');
      if(id&&pw&&go&&id.offsetParent){ id.value='demo@example.test'; pw.value='demo-password'; go.click(); clearInterval(t); }
      else if(n>60) clearInterval(t);
    },250);
  });
})();
