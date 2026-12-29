const $=k=>document.getElementById(k), put=(id,text)=>{$(id).textContent=text};
const fmt=(v,n=2)=>Number(v).toFixed(n),abs=Math.abs,dist=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
let dataset=results,ids=Object.keys(dataset.cases),all=dataset.cases;
const names={agent:'自適應代理',learned:'學習修正',medium:'單網格',extrapolate:'雙網格外推',periodic:'固定加密',matched:'隨機加密'};
const ink='#163648',teal='#00746b',rust='#bb4826',muted='#627882',line='#dfe8ec';
const tx=(x,y,a,fill=muted,anchor='middle',size=11)=>'<text x="'+x+'" y="'+y+'" font-size="'+size+'" fill="'+fill+'" text-anchor="'+anchor+'">'+a+'</text>';
const ln=(x1,y1,x2,y2,c,w=1,extra='')=>'<line x1="'+x1+'" y1="'+y1+'" x2="'+x2+'" y2="'+y2+'" stroke="'+c+'" stroke-width="'+w+'" '+extra+'/>';
const dot=(x,y,r,c,fill='#fff',w=2)=>'<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+fill+'" stroke="'+c+'" stroke-width="'+w+'"/>';
const curve=(v,X,Y,c,w,more='')=>'<polyline points="'+v.map(a=>[X(a[0]),Y(a[1])].join(',')).join(' ')+'" fill="none" stroke="'+c+'" stroke-width="'+w+'" stroke-linejoin="round" stroke-linecap="round" '+more+'/>';
const rect=(x,y,w,h,fill,more='')=>'<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" fill="'+fill+'" '+more+'/>';
const end=a=>a[a.length-1];
let name=results.initial,mode='agent',s=16,timer=null,errors=[],m,ref,q;
function panel(){
 let x=a=>42+.35*a,y=b=>77.5-.35*b,h=q.h;
 let g=rect(7,7.5,70,140,'#e5edef','stroke="#7796a5"');
 if(h[2]>0)g+=dot(x(h[0]),y(h[1]),.35*h[2],'#89a0af','white',1);
 g+=curve(q.v,x,y,ink,2.2)+curve([end(q.v),...m.slice(0,s)],x,y,rust,2.4)+dot(x(end(q.v)[0]),y(end(q.v)[1]),2.3,teal,teal,1);
 $('plate').setAttribute('viewBox','0 0 84 155');$('plate').innerHTML=g;
 const l=q.v.slice(1).reduce((u,p,i)=>u+dist(p,q.v[i]),0);
 $('spec-data').innerHTML='初始弧長 '+fmt(l)+' mm<br>'+(h[2]?'孔半徑 '+h[2]+' mm<br>孔心 ('+h[0]+', '+h[1]+') mm':'無圓孔')+'<br>拉應力範圍<br><b>'+fmt(q.s)+' MPa</b><br>本步剪拉比 '+fmt(q.load[s-1],3);
}
function unit(scale){
 let u=Math.pow(10,Math.floor(Math.log10(scale)));
 return [1,2,2.5,5,10].find(j=>j*u>=scale)*u;
}
function graph(){
 const svg=$('path'),W=Math.max(240,svg.clientWidth),H=svg.clientHeight;
 svg.setAttribute('viewBox','0 0 '+W+' '+H);
 const x0=end(q.v)[0],y0=end(q.v)[1],local=a=>[a[0]-x0,a[1]-y0];
 const showAll=$('zoom').value==='all',mul=showAll?1:Number($('zoom').value);
 const a=[[0,0],...ref.map(local)],b=[[0,0],...m.map((u,i)=>[ref[i][0]-x0+mul*(u[0]-ref[i][0]),ref[i][1]-y0+mul*(u[1]-ref[i][1])])];
 const previous=q.v.map(local);
 const windowed=[...a,...b,...(showAll?previous:[])];
 const x=windowed.map(u=>u[0]),y=windowed.map(u=>u[1]);
 let lx=Math.min(...x),hx=Math.max(...x),ly=Math.min(...y),hy=Math.max(...y);
 const dx=Math.max(.1,hx-lx);lx-=dx*(showAll?.04:.11);hx+=dx*.045;
 const left=W<440?34:45,right=W-12,top=19,bottom=H-31;
 const k=Math.min((right-left)/(hx-lx),(bottom-top)/(hy-ly+.075*dx));
 const X=u=>(left+right)/2+(u-(hx+lx)/2)*k,Y=v=>(top+bottom)/2-(v-(hy+ly)/2)*k;
 const gap=unit(58/k),digits=gap>=1?(gap%1===0?0:1):Math.max(1,-Math.floor(Math.log10(gap))+(gap/Math.pow(10,Math.floor(Math.log10(gap)))===2.5?1:0));
 let g='<defs><clipPath id="inside">'+rect(left,top,right-left,bottom-top,'white')+'</clipPath></defs>';
 for(let i=-20;i<=20;i++){
   let v=i*gap,u=X(v),z=Y(v),st=fmt(v,digits);
   if(u>=left-1&&u<=right+1)g+=ln(u,top,u,bottom,i===0?'#b4c9d1':line)+tx(u,bottom+16,st);
   if(z>=top&&z<=bottom)g+=ln(left,z,right,z,i===0?'#b4c9d1':line)+tx(left-6,z+4,st,muted,'end');
 }
 g+=tx(left,11,'Δy (mm)',muted,'start')+tx(right,H-1,'Δx (mm)',muted,'end');
 g+='<g clip-path="url(#inside)">'+curve(previous,X,Y,'#90a1ab',3);
 if(mul!==1)for(let i=1;i<=s;i++)g+=ln(X(a[i][0]),Y(a[i][1]),X(b[i][0]),Y(b[i][1]),'#9cb9bc',1.1);
 g+=curve(b.slice(0,s+1),X,Y,teal,3.8)+curve(a.slice(0,s+1),X,Y,ink,1.8,'stroke-dasharray="6 5"');
 g+=dot(X(0),Y(0),3.1,ink,'white',1.5);
 for(let i=1;i<=s;i++){
   let hi=m[i-1][10];
   g+=dot(X(b[i][0]),Y(b[i][1]),hi?4.6:2.25,hi?rust:teal,hi?'#fff7ef':'white',hi?2.1:1.3);
 }
 g+=dot(X(a[s][0]),Y(a[s][1]),3.1,ink,ink,1)+dot(X(b[s][0]),Y(b[s][1]),6.5,m[s-1][10]?rust:teal,'none',2.1)+'</g>';
 svg.innerHTML=g;
 $('zoomnote').className=mul===1?'note':'note warn';
 put('zoomnote',mul===1?'以初始右尖端為原點，兩軸等比例。線條接近重合時可切換偏差放大。':'僅供辨識。相對全程細算的位移差已放大 '+mul+' 倍，實際偏差請讀下方數值。');
}
function bars(){
 const svg=$('errors'),W=Math.max(240,svg.clientWidth),H=svg.clientHeight;
 svg.setAttribute('viewBox','0 0 '+W+' '+H);
 const x=42,w=(W-x-6)/16,y=H-23;
 const h=unit(Math.max(.01,...errors)/4),n=Math.ceil(Math.max(.01,...errors)/h),Y=a=>y-a/(h*n)*(y-15);
 let g=rect(x+(s-1)*w,5,w,y-1,'#ecf2f5','rx="3"');
 for(let i=0;i<=n;i++)g+=ln(x,Y(i*h),W-5,Y(i*h),line)+tx(x-5,Y(i*h)+4,fmt(i*h,h<.1?2:h<1||h%1!==0?1:0),muted,'end',10.5);
 errors.forEach((e,i)=>{
   let k=x+(i+.5)*w,c=m[i][10]?rust:teal,top=Y(e);
   g+='<g data-j="'+(i+1)+'" style="cursor:pointer"><title>第 '+(i+1)+' 步　'+fmt(e,3)+' µm</title>';
   g+=rect(k-w*.29,top,w*.58,y-top,c,'rx="1.8" opacity="'+(i+1===s?1:.76)+'"')+tx(k,y+16,i+1,i+1===s?ink:muted,'middle',W<400?10:11.5);
   if(m[i][10])g+=dot(k,top-4,2.5,rust,'white',1.5);
   g+=rect(k-.5*w,0,w,H,'transparent')+'</g>';
 });
 svg.innerHTML=g;
 put('err-summary','第 '+s+' 步相差 '+fmt(errors[s-1],3)+' µm');
}

