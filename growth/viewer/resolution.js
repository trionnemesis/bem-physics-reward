// Supplementary trajectories are stored separately. These controls never
// change the selected main-trial method until "locate" is explicitly used.
if(results.resolution){
 const trials=results.resolution,box=$('timeCheck'),list=$('resCase'),view=$('resType');
 const historyNames={F:'固定',A:'交替',R:'不規則'};
 box.hidden=false;
 const labels=Object.keys(trials);
 list.replaceChildren(...labels.map(k=>new Option(k+'　'+historyNames[k.slice(-1)],k)));
 list.value=trials[results.initial]?results.initial:labels[0];
 const gap=(a,b)=>a.map((x,i)=>1000*dist(x,b[(i+1)*(b.length/a.length)-1]));
 function plot(){
    if(!box.open)return;
    const id=list.value,extra=trials[id],main=results.cases[id],start=end(main.v);
    const a=main.reference,b=extra.ref32,c=extra.ref64;
    const curves=[
        ['16 步','c16',a,ink,'stroke-dasharray="9 4"'],
        ['32 步','c32',b,rust,'stroke-dasharray="4 3"'],
        ['64 步','c64',c,teal,'']
    ];
    let graphs=curves;
    if(view.value!=='refs'){
        const kind=view.value, dense=kind==='dense',r=dense?a:kind==='agent32'?b:c;
        graphs=[
          [dense?'主參考':'全程細算','c16',r,ink,'stroke-dasharray="7 5"'],
          [dense?'更細網格':'代理','c64',extra[kind],teal,'']
        ];
    }
    $('resLegend').innerHTML=graphs.map(([label,cls,,clr,dash])=>'<span class="'+cls+'"><svg aria-hidden="true" width="30" height="10" style="display:inline;vertical-align:baseline">'+ln(0,6,29,6,clr,2.7,dash)+'</svg> '+label+'</span>').join('');
    const path=$('sectionPath'),W=Math.max(240,path.clientWidth),H=path.clientHeight;
    path.setAttribute('viewBox','0 0 '+W+' '+H);
    const xx=graphs.flatMap(g=>[start,...g[2]]).map(p=>p[0]-start[0]),
          yy=graphs.flatMap(g=>[start,...g[2]]).map(p=>p[1]-start[1]);
    const X1=Math.min(...xx),X2=Math.max(...xx),Y1=Math.min(...yy),Y2=Math.max(...yy);
    const l=39,r=W-12,t=18,d=H-31,k=.93*Math.min((r-l)/(X2-X1),(d-t)/Math.max(.01,Y2-Y1));
    const X=v=>(l+r)/2+(v-(X1+X2)/2)*k,Y=v=>(t+d)/2-(v-(Y1+Y2)/2)*k;
    const div=unit(49/k);
    let h='';
    for(let j=-32;j<=32;j++){
       const val=j*div,mark=Number(val.toPrecision(4)),x=X(val),y=Y(val);
       if(x>=l&&x<=r)h+=ln(x,t,x,d,line)+tx(x,d+15,mark);
       if(y>=t&&y<=d)h+=ln(l,y,r,y,line)+tx(l-6,y+4,mark,muted,'end');
    }
    h+=tx(l,11,'Δy (mm)',muted,'start')+tx(r,H-1,'Δx (mm)',muted,'end');
    for(const [label,cls,pts,col,dash] of [...graphs].reverse()){
       const path0=[start,...pts].map(u=>[u[0]-start[0],u[1]-start[1]]);
       h+=curve(path0,X,Y,col,dash?1.9:3.45,dash);
       path0.slice(1).forEach((z,i)=>{h+='<g><title>'+label+'　第 '+(i+1)+' 步</title>'+dot(X(z[0]),Y(z[1]),dash?1.9:1.4,col,col,.5)+'</g>'});
    }
    path.innerHTML=h+dot(X(0),Y(0),3,ink);
    $('policyGap').innerHTML=[[main.agent,a,10],[extra.agent32,b,2],[extra.agent64,c,2]].map(([p,ref,h])=>{
       const count=p.reduce((z,d)=>z+d[h],0),top=Math.max(...gap(p,ref));
       return '<tr><td>'+p.length+'</td><td>'+count+'</td><td>'+fmt((1-count/p.length)*100)+'%</td><td>'+fmt(top,3)+'</td></tr>';
    }).join('');
    $('refGap').innerHTML=[['16 與 32 步',a,b],['32 與 64 步',b,c],['16 步網格加密',a,extra.dense]].map(([label,u,v])=>{
       let z=gap(u,v);
       return '<tr><td>'+label+'</td><td>'+fmt(Math.max(...z),3)+'</td><td>'+fmt(end(z),3)+'</td></tr>';
    }).join('');
 }
 box.addEventListener('toggle',plot);
 list.onchange=view.onchange=plot;
 $('locate').onclick=()=>{mode='agent';$('method').value=mode;changeSet('main',list.value);document.querySelector('.cohorts').scrollIntoView({block:'start'})};
 window.addEventListener('resize',plot);
}
