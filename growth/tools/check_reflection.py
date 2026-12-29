from pathlib import Path
from verify import load,read,verify_metrics
import sys
root=Path(sys.argv[1])
cases=read(root/'upper.csv')
policy=Path(__file__).resolve().parents[1]/'report/model/policy.txt'
threshold=float(policy.read_text().splitlines()[0].split()[-1])
ref,_=load(cases,root/'reference','reference',threshold)
for mode in ('direct','normalized'):
    data,count=load(cases,root/mode,'agent',threshold)
    verify_metrics(data,ref,root/('eval_'+mode))
    print('Checked',mode,len(data),'reflected paths. H =',count)

