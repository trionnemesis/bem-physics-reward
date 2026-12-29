"""Supplementary statistics for a complete held-out test. Python >=3.9, no packages."""
import csv, math, statistics as st, random, sys
from pathlib import Path
from collections import defaultdict
from verify import read, quant
root=Path(sys.argv[1] if len(sys.argv)>1 else 'report')
out=root/'analysis';out.mkdir(parents=True,exist_ok=True)
def save(path,header,data):
    with open(out/path,'w',encoding='utf-8',newline='') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(header.split(','));w.writerows(data)
mean=st.fmean
def p(x,f):return sorted(x)[max(0,math.ceil(f*len(x))-1)]
def index(rows):return {r['id']:r for r in rows}
modes=['agent','medium','extrapolate','learned','periodic','matched']
allmetrics={m:index(read(root/'eval'/m/'paths.csv')) for m in modes}
names=list(allmetrics['agent'])
assert all(set(a)==set(names) for a in allmetrics.values())

def profile():
    rows=read(root/'eval/agent/steps.csv')
    results=[]
    for hist in ['ALL','F','A','R','ZA']:
        for j in range(1,17):
            sub=[r for r in rows if int(r['step'])==j and (hist=='ALL' or (r['id'][0]+r['id'][-1]).endswith(hist))]
            if not sub:continue
            x=[float(a['separation_mm']) for a in sub]
            results.append([hist,j,len(sub),sum(int(a['H']) for a in sub),mean(x),quant(x),max(x),mean(float(a['abs_angle_deg']) for a in sub),mean(float(a['step_ape_pct']) for a in sub)])
    save('profile.csv','group,step,n,H,mean_mm,p95_mm,max_mm,angle_mae_deg,step_mape_pct',results)

def bootstrap():
    plates=defaultdict(list)
    for i,name in enumerate(names):plates[name[:-1]].append(i)
    families=[[v for k,v in plates.items() if k[0]==g] for g in 'SZ']
    assert len(families[0])==len(families[1])>0 and all(len(v)==3 for v in plates.values())
    def column(mode,col):return [float(allmetrics[mode][n][col]) for n in names]
    calls=column('agent','H');err=column('agent','max_mm');rel=column('agent','end_pct')
    ang=column('agent','angle_mae_deg');seg=column('agent','step_mape_pct')
    others=[column(m,'max_mm') for m in modes[1:]]
    labels=['save_pct','p95_max_mm','p95_end_pct','angle_mae_deg','step_mape_pct','mean_max_mm']
    labels+=['mean_max_agent_minus_'+m+'_mm' for m in modes[1:]]
    def compute(ids):
        def pick(x):return [x[i] for i in ids]
        m=mean(pick(err))
        return [100*(1-mean(pick(calls))/16),quant(pick(err)),quant(pick(rel)),mean(pick(ang)),mean(pick(seg)),m]+[m-mean(pick(o)) for o in others]
    def onlyza(ids):return [i for i in ids if names[i][0]=='Z' and names[i][-1]=='A']
    rng=random.Random(731771);rows=[];n=5000
    strata=[('ALL',lambda x:x),('ZA',onlyza)]
    sims={g:[] for g,_ in strata}
    for r in range(n):
        ids=[i for fam in families for _ in fam for i in rng.choice(fam)]
        for g,keep in strata:sims[g].append(compute(keep(ids)))
    for g,keep in strata:
        point=compute(keep(list(range(len(names)))))
        for j,label in enumerate(labels):
            a=[r[j] for r in sims[g]]
            rows.append([g,label,point[j],p(a,.025),p(a,.975),n,731771])
    save('bootstrap.csv','group,metric,estimate,q025,q975,reps,seed',rows)

def risk():
    f=root/'audit/steps.csv'
    if not f.exists():return
    records=read(f);assert len(records)==len(names)*16
    outrows=[]
    for g in ['ALL','S','Z','F','A','R','SF','SA','SR','ZF','ZA','ZR']:
        rs=[r for r in records if g=='ALL' or g in (r['id'][0]+r['id'][-1])]
        if not rs:continue
        raw=[float(r['proposal_error_mm']) for r in rs]
        chosen=[e for e,r in zip(raw,rs) if int(r['used'])]
        skipped=[e for e,r in zip(raw,rs) if not int(r['used'])]
        final=[float(r['accepted_error_mm']) for r in rs]
        count=len(chosen);top=sorted(range(len(rs)),key=lambda i:-raw[i])[:count]
        def avg(x):return mean(x) if x else ''
        outrows.append([g,len(rs),count,avg(chosen),avg(skipped),mean(raw),mean(final),
                        100*sum(chosen)/sum(raw),100*sum(v*v for v in chosen)/sum(v*v for v in raw),
                        quant(raw),quant(final),max(raw),max(final),sum(int(rs[j]['used']) for j in top)])
    save('risk.csv','group,steps,H,chosen_mean_mm,skipped_mean_mm,raw_mean_mm,accepted_mean_mm,sum_captured_pct,sse_captured_pct,raw_p95_mm,accepted_p95_mm,raw_worst_mm,accepted_worst_mm,selected_in_top_H',outrows)
    ordered=sorted(records,key=lambda r:float(r['score_mm']))
    dec=[]
    for i in range(10):
        z=ordered[i*len(ordered)//10:(i+1)*len(ordered)//10]
        dec.append([i+1,len(z),mean(float(r['score_mm']) for r in z),mean(float(r['proposal_error_mm']) for r in z),sum(int(r['used']) for r in z)])
    save('risk_deciles.csv','decile,n,mean_score_mm,mean_error_mm,H',dec)

def static():
    home=Path(__file__).resolve().parents[1]/'report'
    f=index([r for r in read(home/'fem.csv') if float(r['scale'])==.65])
    rs=[]
    for r in read(root/'static.csv' if (root/'static.csv').exists() else home/'static.csv'):
        if not r['ext_FI']:continue
        z=f[r['id']]
        a,b=[float(r[k]) for k in ['ext_FI','ext_FII']]
        c,d=[float(z[k]) for k in ['FI_85','FII_85']]
        turn=lambda x,y:math.degrees(2*math.atan2(-2*y,x+math.hypot(x,math.sqrt(8)*y)))
        rs.append([r['id'],r['N'],r['m'],a,b,c,d,max(abs(a-c),abs(b-d)),abs(turn(a,b)-turn(c,d)),max(abs(c-float(z['FI_58'])),abs(d-float(z['FII_58'])))])
    save('static.csv','id,N,m,bem_I,bem_II,fem_I,fem_II,max_abs_F,abs_angle_deg,fem_radius_sensitivity',rs)

profile();bootstrap();risk()
if '--paths-only' not in sys.argv:
    static()
print('Supplementary statistics written to',out)

