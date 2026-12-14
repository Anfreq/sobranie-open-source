/* ==== QR-код без внешних сервисов: байтовый режим, уровень коррекции M, версии 1–10 ==== */
const QR=(()=>{
  const EC={1:[10,[[1,16]]],2:[16,[[1,28]]],3:[26,[[1,44]]],4:[18,[[2,32]]],5:[24,[[2,43]]],6:[16,[[4,27]]],7:[18,[[4,31]]],8:[22,[[2,38],[2,39]]],9:[22,[[3,36],[2,37]]],10:[26,[[4,43],[1,44]]]};
  const AL={2:[6,18],3:[6,22],4:[6,26],5:[6,30],6:[6,34],7:[6,22,38],8:[6,24,42],9:[6,26,46],10:[6,28,50]};
  const EXP=new Array(512),LOG=new Array(256);{let x=1;for(let i=0;i<255;i++){EXP[i]=x;LOG[x]=i;x<<=1;if(x&256)x^=0x11d}for(let i=255;i<512;i++)EXP[i]=EXP[i-255]}
  const mul=(a,b)=>a&&b?EXP[LOG[a]+LOG[b]]:0;
  function gen(n){let g=[1];for(let i=0;i<n;i++){const ng=new Array(g.length+1).fill(0);for(let j=0;j<g.length;j++){ng[j]^=g[j];ng[j+1]^=mul(g[j],EXP[i])}g=ng}return g}
  function rs(data,n){const g=gen(n),r=new Array(n).fill(0);for(const d of data){const f=d^r[0];r.shift();r.push(0);if(f)for(let j=0;j<n;j++)r[j]^=mul(g[j+1],f)}return r}
  const MASK=[(r,c)=>(r+c)%2===0,(r)=>r%2===0,(r,c)=>c%3===0,(r,c)=>(r+c)%3===0,(r,c)=>(Math.floor(r/2)+Math.floor(c/3))%2===0,(r,c)=>(r*c)%2+(r*c)%3===0,(r,c)=>((r*c)%2+(r*c)%3)%2===0,(r,c)=>((r+c)%2+(r*c)%3)%2===0];
  function encode(text){
    const bytes=[...new TextEncoder().encode(text)];let v=1;
    for(;v<=10;v++){const dc=EC[v][1].reduce((s,[n,k])=>s+n*k,0);if(4+(v<10?8:16)+8*bytes.length<=dc*8)break}
    if(v>10)throw new Error('QR: слишком длинная ссылка');
    const [ecn,groups]=EC[v],dc=groups.reduce((s,[n,k])=>s+n*k,0);
    const bits=[];const put=(val,len)=>{for(let i=len-1;i>=0;i--)bits.push((val>>>i)&1)};
    put(4,4);put(bytes.length,v<10?8:16);bytes.forEach(b=>put(b,8));
    put(0,Math.min(4,dc*8-bits.length));while(bits.length%8)bits.push(0);
    const data=[];for(let i=0;i<bits.length;i+=8){let b=0;for(let j=0;j<8;j++)b=b<<1|bits[i+j];data.push(b)}
    for(let p=0;data.length<dc;p++)data.push(p%2?0x11:0xEC);
    const blocks=[];let o=0;groups.forEach(([n,k])=>{for(let i=0;i<n;i++){const d=data.slice(o,o+k);o+=k;blocks.push({d,e:rs(d,ecn)})}});
    const out=[],mx=Math.max(...blocks.map(b=>b.d.length));
    for(let i=0;i<mx;i++)blocks.forEach(b=>{if(i<b.d.length)out.push(b.d[i])});
    for(let i=0;i<ecn;i++)blocks.forEach(b=>out.push(b.e[i]));
    const N=17+4*v,M=[...Array(N)].map(()=>new Array(N).fill(false)),F=[...Array(N)].map(()=>new Array(N).fill(false));
    const set=(x,y,d)=>{M[y][x]=!!d;F[y][x]=true};
    const finder=(x,y)=>{for(let dy=-1;dy<=7;dy++)for(let dx=-1;dx<=7;dx++){const xx=x+dx,yy=y+dy;if(xx<0||yy<0||xx>=N||yy>=N)continue;const dist=Math.max(Math.abs(dx-3),Math.abs(dy-3));set(xx,yy,dist!==2&&dist!==4)}};
    finder(0,0);finder(N-7,0);finder(0,N-7);
    for(let i=8;i<N-8;i++){set(6,i,i%2===0);set(i,6,i%2===0)}
    const al=AL[v]||[];al.forEach(cy=>al.forEach(cx=>{if((cx===6&&cy===6)||(cx===6&&cy===al.at(-1))||(cx===al.at(-1)&&cy===6))return;for(let dy=-2;dy<=2;dy++)for(let dx=-2;dx<=2;dx++)set(cx+dx,cy+dy,Math.max(Math.abs(dx),Math.abs(dy))!==1)}));
    // резерв под формат и версию
    for(let i=0;i<9;i++){F[8][i]=F[i][8]=true}for(let i=0;i<8;i++){F[8][N-1-i]=true;F[N-1-i][8]=true}
    if(v>=7){let r=v;for(let i=0;i<12;i++)r=(r<<1)^((r>>>11)*0x1F25);const vb=v<<12|r;for(let i=0;i<18;i++){const b=(vb>>>i)&1,a=N-11+i%3,c=Math.floor(i/3);set(a,c,b);set(c,a,b)}}
    // данные: змейкой снизу справа
    const db=[];out.forEach(b=>{for(let i=7;i>=0;i--)db.push((b>>>i)&1)});let k=0;
    for(let right=N-1;right>=1;right-=2){if(right===6)right=5;for(let vert=0;vert<N;vert++)for(let j=0;j<2;j++){const x=right-j,up=((right+1)&2)===0,y=up?N-1-vert:vert;if(!F[y][x]){M[y][x]=k<db.length?!!db[k]:false;k++}}}
    const fmt=m=>{const d=(0<<3)|m;let r=d;for(let i=0;i<10;i++)r=(r<<1)^((r>>>9)*0x537);return ((d<<10)|r)^0x5412};
    const draw=(G,m)=>{const f=fmt(m),bit=i=>((f>>>i)&1)===1,s=(x,y,b)=>{G[y][x]=b};
      for(let i=0;i<=5;i++)s(8,i,bit(i));s(8,7,bit(6));s(8,8,bit(7));s(7,8,bit(8));for(let i=9;i<15;i++)s(14-i,8,bit(i));
      for(let i=0;i<8;i++)s(N-1-i,8,bit(i));for(let i=8;i<15;i++)s(8,N-15+i,bit(i));s(8,N-8,true)};
    const score=G=>{let p=0;const line=get=>{for(let a=0;a<N;a++){let run=1;for(let b=1;b<=N;b++){if(b<N&&get(a,b)===get(a,b-1))run++;else{if(run>=5)p+=3+run-5;run=1}}
        for(let b=0;b+10<N;b++){const pat=[1,0,1,1,1,0,1,0,0,0,0].map(Boolean);const ok1=pat.every((q,i)=>get(a,b+i)===q),ok2=pat.every((q,i)=>get(a,b+10-i)===q);if(ok1)p+=40;if(ok2)p+=40}}};
      line((a,b)=>G[a][b]);line((a,b)=>G[b][a]);
      for(let y=0;y<N-1;y++)for(let x=0;x<N-1;x++){const c=G[y][x];if(c===G[y][x+1]&&c===G[y+1][x]&&c===G[y+1][x+1])p+=3}
      let dark=0;G.forEach(r=>r.forEach(c=>{if(c)dark++}));const t=N*N;p+=10*Math.max(0,Math.ceil(Math.abs(dark*20-t*10)/t)-1);return p};
    let best=null,bs=Infinity;
    for(let m=0;m<8;m++){const G=M.map((r,y)=>r.map((c,x)=>F[y][x]?c:(c!==MASK[m](y,x))));draw(G,m);const sc=score(G);if(sc<bs){bs=sc;best=G}}
    return best}
  function canvas(text,px=6,quiet=4,dark='#1b1410',light='#ffffff'){const G=encode(text),N=G.length,S=(N+quiet*2)*px,c=document.createElement('canvas');c.width=c.height=S;const x=c.getContext('2d');
    x.fillStyle=light;x.fillRect(0,0,S,S);x.fillStyle=dark;for(let r=0;r<N;r++)for(let q=0;q<N;q++)if(G[r][q])x.fillRect((q+quiet)*px,(r+quiet)*px,px,px);return c}
  return{encode,canvas}})();
window.QR=QR;
