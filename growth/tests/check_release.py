"""Secondary checks for the archived experiment. No model execution or Python packages."""
import hashlib, math, sys
from collections import Counter, defaultdict
from pathlib import Path
base=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(base/'tools'))
from verify import check, read, same, quant, value, xy
R=base/'report'

def seal(root,filename):
    lines=(root/filename).read_text().splitlines()
    for line in lines:
        digest,rel=line.split('  ',1)
        check(hashlib.sha256((root/rel).read_bytes()).hexdigest()==digest, rel)
    print('Verified',len(lines),'files in',root.name,filename)

def inputs():
    allgeom=set()
    for group,count in [('train',72),('cal',32),('test',128)]:
        plates=defaultdict(list)
        for q in read(base/'data'/(group+'.csv')):
            plates[q['id'][:-1]].append(q)
        check(len(plates)==count,'plate count')
        for name,rows in plates.items():
            check(Counter(r['id'][-1] for r in rows)==Counter('FAR'),name)
            for key in ('vertices_mm','hx_mm','hy_mm','r_mm','dsigma_MPa_1'):
                check(len({r[key] for r in rows})==1, name)
            shape=rows[0]['vertices_mm']
            check(shape not in allgeom,name)
            allgeom.add(shape)
            for q in rows:
                loads=[value(q,'tau_ratio_'+str(i+1)) for i in range(16)]
                check(all(value(q,'dsigma_MPa_'+str(i+1))==value(q,'dsigma_MPa_1')
                          for i in range(16)),name)
                if q['id'][-1]=='A':
                    check(all(x==-y for x,y in zip(loads,loads[1:])),name)
                if q['id'][-1]=='F':
                    check(len(set(loads))==1,name)
        if group!='test':
            states=read(R/group/'states.csv')
            check(len(states)==48*count and set(r['id'][:-1] for r in states)==set(plates),group)
            check(all(value(r,'min_U')>0 for r in states),'closed development crack')
    check(len(allgeom)==232,'geometry count')
    check(read(base/'data/demo.csv')[0] in read(base/'data/test.csv'),'demo input')
    print('Verified 232 distinct plates, F/A/R histories, development state coverage')

def evidence():
    metrics={q['group']:q for q in read(R/'eval/agent/summary.csv')}
    for g,n,m in [('ALL',384,309),('ZA',64,29)]:
        t=metrics[g]
        check(int(t['paths'])==n and int(t['H'])==m and int(t['joint_count'])==n,g)
        check(t['pass']=='1',g)
        same(value(t,'save_pct'),100*(1-m/(16*n)))
    check(metrics['ALL']['over_10pct_paths']=='70','per-path cap')
    check(metrics['ALL']['same_reversals']=='382','reversal count')
    check(metrics['ZA']['same_reversals']=='64','ZA reversal count')
    audit=read(R/'audit/steps.csv')
    log=read(R/'blind/agent/steps.csv')
    check(len(audit)==len(log)==6144,'audit coverage')
    skipped=[]
    for x,r in zip(audit,log):
        check((x['id'],x['step'],x['used'])==(r['id'],r['step'],r['H']),'audit order')
        same(value(x,'score_mm'),value(r,'score_mm'))
        high=value(x,'high_step_mm')
        delta=math.radians(value(x,'high_angle_deg')-value(r,'angle_deg'))
        err=math.hypot(high*math.sin(delta),high*math.cos(delta)-value(r,'step_mm'))
        same(err,value(x,'accepted_error_mm'))
        if x['used']=='1':check(err<2e-7,'refined mismatch')
        else:skipped.append(x);same(err,value(x,'proposal_error_mm'))
    hardest=sorted(audit,key=lambda v:-value(v,'proposal_error_mm'))[:309]
    check(sum(int(r['used']) for r in hardest)==63,'captured top ranks')
    missed=max(skipped,key=lambda x:value(x,'proposal_error_mm'))
    check(missed['id']=='Z-732903-0043A' and missed['step']=='2','largest missed error')
    print('Verified primary and ZA acceptance, local errors and missed high-risk steps')

def sensitivity():
    cases=read(R/'study/cases.csv')
    records=read(base/'data/test.csv')
    check(cases==[q for q in records if int(q['id'][-5:-1])<=4],'sensitivity subset')
    def pair(folder,variant,ref,n):
        test=defaultdict(list);truth=defaultdict(list)
        for q in read(variant):test[q['id']].append(q)
        for q in read(ref):truth[q['id']].append(q)
        met={q['id']:q for q in read(folder/'paths.csv')}
        check(set(test)==set(met)=={r['id'] for r in cases},'sensitivity path count')
        for k,a in test.items():
            b=truth[k]
            check(len(b)==n and len(a) in (n,2*n),'increment count')
            mult=len(a)//len(b)
            dd=[]
            for x,y in zip(a[mult-1::mult],b):
                check(x['cycles']==y['cycles'] and x['tau_ratio']==y['tau_ratio'],'pairing')
                check(x['dsigma_MPa']==y['dsigma_MPa'],'load')
                dd.append(math.dist(xy(x),xy(y)))
            same(max(dd),value(met[k],'max_mm'));same(dd[-1],value(met[k],'end_mm'))
        group=next(r for r in read(folder/'summary.csv') if r['group']=='ALL')
        same(value(group,'p95_max_mm'),quant([value(r,'max_mm') for r in met.values()]))
    s=R/'study'
    for v in ['half','dense','agent','agent_vs_dense']:
        pred=s/'agent.csv' if v.startswith('agent') else s/v/'steps.csv'
        ref=s/'dense/steps.csv' if v=='agent_vs_dense' else s/'reference.csv'
        pair(s/('eval_'+v),pred,ref,16)
    t=R/'time_transfer'
    pair(t/'4/eval_previous',t/'4/reference/steps.csv',s/'half/steps.csv',32)
    print('Verified all paired resolution comparisons at equal cycles')

def repeat():
    model=(R/'model/policy.txt').read_bytes()
    heldout={r['vertices_mm'] for p in ('train','cal','test') for r in read(base/'data'/(p+'.csv'))}
    for m,n in [('small',2),('repeat',128)]:
        f=R/m
        geometry={r['vertices_mm'] for r in read(f/'test.csv')}
        check(len(geometry)==n and not heldout.intersection(geometry),m)
        heldout.update(geometry)
        check((f/'model/policy.txt').read_bytes()==model,'model changed')
        q=next(r for r in read(f/'eval/agent/summary.csv') if r['group']=='ALL')
        check(int(q['steps'])==48*n,'coverage')
        if m=='small':check(q['H']=='24' and q['calls_ok']=='0','missing counterexample')
    for p in (R,R/'repeat'):
        a=read(p/'batch/batches.csv')
        d=read(p/'batch/histogram.csv')
        for row in a:
            b=[r for r in d if r['k_per_family']==row['k_per_family']]
            limit=int(row['allow_H'])
            check(sum(int(r['combinations']) for r in b)==int(row['combinations']),'total')
            check(sum(int(r['combinations']) for r in b if int(r['H'])>limit)==int(row['failed']),'tail count')
    print('Verified separate repeat, counterexample and batch counts')

if __name__=='__main__':
    seal(R,'blind.sha256')
    inputs()
    evidence()
    if '--primary' not in sys.argv:
        seal(R/'reflection','sealed.sha256')
        seal(R/'time_transfer','sealed.sha256')
        sensitivity()
        repeat()
    print('PASS: archived evidence')

