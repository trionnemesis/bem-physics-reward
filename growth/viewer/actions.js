function infoForCalls(k){return dataset.summary[k][0]>0}
function changeSet(k,id){
 dataset=k==='main'?results:results[k];
 ids=Object.keys(dataset.cases);all=dataset.cases;
 for(const b of document.querySelectorAll('[data-set]'))b.setAttribute('aria-pressed',String(b.dataset.set===k));
 jump(id||dataset.initial);
}
for(const b of document.querySelectorAll('[data-set]')){
 const k=b.dataset.set;
 if(k!=='main'&&results[k]){
    document.querySelector('.cohorts').hidden=false;
    b.hidden=false;
 }
 b.onclick=()=>changeSet(k);
}
function show(){
 q=all[name];ref=q.reference;m=q[mode];errors=m.map((u,i)=>1000*dist(u,ref[i]));
 let calls=m.reduce((a,r)=>a+r[10],0);
 $('calls').innerHTML=calls+' <small>／ 16 步</small>';
 $('peak').innerHTML=fmt(Math.max(...errors),3)+' <small>µm</small>';
 put('relative',fmt(end(errors)*.1/end(ref)[5],4)+'%');
 put('angle',fmt(m.reduce((a,r,i)=>a+abs(r[3]-ref[i][3]),0)/16,3)+'°');
 $('most').disabled=!infoForCalls(mode);
 put('selected',names[mode]);put('name','試片 '+name);
 const info=dataset.summary[mode];
 $('batchInfo').className=info[5]&&info[6]?'':'attn';
 put('batchInfo',ids.length/3+' 塊試片　整批精度'+(info[5]?'達標':'未達標')+'，細算'+(info[6]?'省足 90%':'未省足 90%')+'。個別未省足的有 '+info[7]+' 條。');
 $('overview').innerHTML=names[mode]+'全批少算 <strong>'+fmt(info[1])+'%</strong><div class="white mini">'+ids.length+' 條路徑，使用 '+info[0].toLocaleString('en-US')+' ／ '+(ids.length*16).toLocaleString('en-US')+' 次細算</div>';
 put('foot','全批統計　'+names[mode]+'的逐條最大同步偏差第 95 百分位為 '+fmt(info[2]*1000,3)+' µm，平均方向差 '+fmt(info[3],3)+'°，平均絕對相對步長差 '+fmt(info[4],3)+'%。');
 put('count',s+' ／ 16');$('step').value=s;
 const a=m[s-1],b=ref[s-1];
 put('actiontitle','第 '+s+' 步　'+(s*20000).toLocaleString('en-US')+' 循環');
 const metrics=[['轉角 °',2,2],['方位角 °',3,2],['步長 mm',4,5],['新增弧長 mm',5,4],['ΔK<sub>I</sub>',6,3],['ΔK<sub>II</sub>',7,3],['ΔK<sub>θ</sub>',8,3]];
 $('compare').innerHTML=metrics.map(([k,i,n])=>'<tr><td>'+k+'</td><td>'+fmt(a[i],n)+'</td><td>'+fmt(b[i],n)+'</td></tr>').join('')+'<tr><td colspan="3" class="mini">應力強度範圍以 MPa√m 表示</td></tr>';
 let status;
 if(mode==='agent'){
    status=a[10]?'本步加密，採用 P 與 H 外推。':'本步沿用學習修正。';
    status+='風險分數 '+fmt(1000*a[9],4)+' µm，門檻 '+fmt(dataset.threshold*1000,4)+' µm。';
 }else if(mode==='periodic'||mode==='matched')status=(a[10]?'本步排定加密。':'本步採學習修正。')+(mode==='periodic'?'每條路徑只在第 8 步加密。':'隨機排程與代理有相同的全批細算次數。');
 else status=mode==='medium'?'本步只使用 M 網格。':mode==='extrapolate'?'本步使用 L、M 兩層外推。':'本步使用學習修正，停用加密。';
 $('decision').className=a[10]?'high':'';put('decision',status);
 put('audit',mode==='agent'&&q.audit?'事後核對同一起點的位移向量，原提案差 '+fmt(q.audit[s-1][0]*1000,4)+' µm，採用後差 '+fmt(q.audit[s-1][1]*1000,4)+' µm。':'');
 $('steps').querySelector('tbody').innerHTML=m.map((p,i)=>'<tr data-j="'+(i+1)+'" class="'+(i===s-1?'current':'')+'"><td><button aria-label="前往第 '+(i+1)+' 步">'+(i+1)+'</button></td><td>'+fmt(q.load[i],3)+'</td><td>'+fmt(p[3],3)+'°</td><td>'+fmt(ref[i][3],3)+'°</td><td>'+fmt(p[4],5)+'</td><td>'+fmt(ref[i][4],5)+'</td><td>'+fmt(errors[i],3)+'</td><td>'+(mode!=='agent'?'—':fmt(p[9]*1000,4))+'</td><td class="'+(p[10]?'fine':'')+'">'+(p[10]?'加密':'—')+'</td></tr>').join('');
 panel();graph();bars();
}
function loadChoices(preferred){
 const k=$('family').value,h=$('history').value,group=ids.filter(i=>i[0]===k&&i.endsWith(h));
 $('plateid').replaceChildren(...group.map(n=>new Option(n.slice(-5,-1),n)));
 name=group.find(n=>n===preferred||n.slice(-5,-1)===preferred.slice(-5,-1))||group[0];$('plateid').value=name;
}
function jump(id){
 pause();$('family').value=id[0];$('history').value=id.slice(-1);loadChoices(id);s=16;show();
}
function maxby(fn){let best=-1,key;for(let i of ids){let score=fn(all[i][mode],all[i].reference);if(score>best){best=score;key=i}}return key}
function pause(){clearInterval(timer);timer=null;put('play','播放')}
function go(k){pause();s=Math.max(1,Math.min(16,k));show()}
$('play').onclick=()=>{
 if(timer){pause();return}
 if(s===16){s=1;show()}
 put('play','暫停');
 timer=setInterval(()=>{s++;show();if(s>=16)pause()},650);
};
$('prev').onclick=()=>go(s-1);$('next').onclick=()=>go(s+1);
$('step').oninput=e=>go(Number(e.target.value));
$('zoom').onchange=graph;
$('method').onchange=e=>{pause();mode=e.target.value;show()};
$('family').onchange=$('history').onchange=()=>{pause();loadChoices(name);show()};
$('plateid').onchange=e=>{pause();name=e.target.value;show()};
$('worst').onclick=()=>jump(maxby((u,r)=>Math.max(...u.map((v,i)=>dist(v,r[i])))));
$('most').onclick=()=>jump(maxby(u=>u.reduce((a,v)=>a+v[10],0)));
$('errors').onclick=$('steps').onclick=e=>{
 const el=e.target.closest('[data-j]');if(el)go(Number(el.dataset.j));
};
window.addEventListener('keydown',e=>{
 if(['SELECT','INPUT','BUTTON'].includes(e.target.tagName)||e.ctrlKey||e.altKey||e.metaKey)return;
 if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();go(s+(e.key==='ArrowLeft'?-1:1))}
});
window.addEventListener('resize',()=>{if(q){graph();bars()}});
$('csv').onclick=()=>{
 const columns=['x_mm','y_mm','turn_deg','angle_deg','length_mm','growth_mm','dKI_MPa_sqrt_m','dKII_MPa_sqrt_m','dKtheta_MPa_sqrt_m'];
 const rows=[['id','method','step','cycles','stress_range_MPa','shear_ratio',...columns,'risk_mm','H',...columns.map(c=>'reference_'+c),'distance_um']];
 m.forEach((v,i)=>rows.push([name,mode,i+1,20000*(i+1),q.s,q.load[i],...v.slice(0,9),mode==='agent'?v[9]:'',v[10],...ref[i].slice(0,9),errors[i].toFixed(7)]));
 const file=new Blob([rows.map(r=>r.join(',')).join('\r\n')+'\r\n'],{type:'text/csv;charset=utf-8'});
 const a=document.createElement('a');a.download=name+'_'+mode+'.csv';a.href=URL.createObjectURL(file);
 document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),4000);
};
jump(results.initial);
