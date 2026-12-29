"""Time-grid transfer without fitting. Only the verify stage needs high-resolution paths."""
from pathlib import Path
from verify import read, check, load, verify_metrics
import csv,sys

mode,study,dest=sys.argv[1],Path(sys.argv[2]),Path(sys.argv[3])
policy=Path(__file__).resolve().parents[1]/'report/model/policy.txt'
threshold=float(policy.read_text().splitlines()[0].split()[-1])
for factor in (2,4):
    root=dest/str(factor)
    cases=root/'cases.csv'
    steps=16*factor
    if mode=='prepare':
        root.mkdir(parents=True,exist_ok=False)
        with open(study/'cases.csv',encoding='utf8') as f, open(cases,'w',encoding='utf8') as b:
            file=csv.reader(f)
            hdr=next(file)
            out=csv.writer(b,lineterminator='\n')
            out.writerow(hdr[:5]+[field+str(i) for i in range(1,steps+1) for field in ('dsigma_MPa_','tau_ratio_')])
            for r in file:
                check(len(r)==37,'expected 16 input blocks')
                out.writerow(r[:5]+[r[i+k] for i in range(5,len(r),2) for _ in range(factor) for k in range(2)])
        continue
    check(mode in {'verify','blind'},'unknown stage')
    rows=read(cases)
    if mode=='verify':
        ref_dir=study/'half' if factor==2 else root/'reference'
        ref,_=load(rows,ref_dir,'reference',threshold,steps)
    for m in ('agent','extrapolate','learned'):
        data,calls=load(rows,root/m,m,threshold,steps)
        if mode=='verify':
            verify_metrics(data,ref,root/('eval_'+m))
        print('verified',steps,m,len(rows),'paths',calls,'H')

