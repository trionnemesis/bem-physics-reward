"""Compare every embedded trajectory and aggregate to the CSV record, without a browser."""
from pathlib import Path
import csv, math, json, sys

base = Path(__file__).resolve().parents[1]
report = base / 'report'
target = Path(sys.argv[1]) if len(sys.argv) > 1 else base / 'thesis/BEM_Path.html'
text = target.read_text(encoding="utf-8")
start = text.index('const results=') + len('const results=')
payload, stop = json.JSONDecoder().raw_decode(text, start)
if text[stop] != ';' or '/*PAYLOAD*/' in text:
    raise ValueError("incomplete embedded JSON")

def check(ok,what):
    if not ok: raise ValueError(what)

def read(file):
    with file.open(encoding='utf8',newline='') as f:
        yield from csv.DictReader(f)

def equal(x,y):
    return (x is None and not y) or (x is not None and y!='' and abs(float(x)-float(y))<5.01e-11)

def verify_cols(values,row,names):
    check(len(values)==len(names),'column count')
    for x,k in zip(values,names):
        check(equal(x,row[k]),(row.get('id'),row.get('step'),k,x,row[k]))

def steps(file,series,tag,n,cols):
    seen=set()
    for row in read(file):
        k,j=row['id'],int(row['step'])-1
        check((k,j) not in seen and 0<=j<n and len(series[k][tag])==n,(k,tag,j))
        seen.add((k,j))
        verify_cols(series[k][tag][j],row,cols)
    check(len(seen)==len(series)*n,(file,'incomplete trace'))
    return len(seen)

def cohort(part,folder,test):
    series=part['cases']
    cases=list(read(test))
    check(len(cases)==len(series) and part['initial'] in series,'case ids')
    check(float((folder/'model/policy.txt').read_text().splitlines()[0].split()[-1])==part['threshold'],'gate')
    for r in cases:
        q=series[r['id']]
        verify_cols(q['h'],r,['hx_mm','hy_mm','r_mm'])
        vertices=r['vertices_mm'].split('|')
        check(len(q['v'])==len(vertices),'vertex count')
        for a,b in zip(q['v'], vertices):
            check(all(equal(x,y) for x,y in zip(a,b.split(':'))),r['id'])
        verify_cols(q['load'],r,['tau_ratio_'+str(i+1) for i in range(16)])
        check(all(equal(q['s'],r['dsigma_MPa_'+str(i+1)]) for i in range(16)),'load range')
    cols='x_mm y_mm turn_deg angle_deg step_mm growth_mm dKI dKII dKtheta score_mm H'.split()
    total=0
    for m in ['agent','learned','medium','extrapolate','periodic','matched','reference']:
        total+=steps(folder/('truth' if m=='reference' else 'blind')/m/'steps.csv',series,m,16,cols)
        if m=='reference': continue
        full=next(x for x in read(folder/'eval'/m/'summary.csv') if x['group']=='ALL')
        verify_cols(part['summary'][m],full,
                    'H save_pct p95_max_mm angle_mae_deg step_mape_pct accuracy_ok calls_ok over_10pct_paths'.split())
        for row in read(folder/'eval'/m/'paths.csv'):
            name=row['id']
            curve=series[name]
            distances=[math.hypot(a[0]-b[0],a[1]-b[1]) for a,b in zip(curve[m],curve['reference'])]
            check(abs(max(distances)-float(row['max_mm']))<1.5e-10,name)
            check(abs(distances[-1]-float(row['end_mm']))<1.5e-10,name)
            check(sum(r[10] for r in curve[m])==int(row['H']),name)
    if (folder/'audit/steps.csv').exists():
        steps(folder/'audit/steps.csv',series,'audit',16,['proposal_error_mm','accepted_error_mm'])
    return total

total=cohort(payload,report,base/'data/test.csv')
for key in ['repeat','small']:
    if (report/key/'eval/matched/summary.csv').exists():
        total+=cohort(payload[key],report/key,report/key/'test.csv')
parts=payload['resolution']
check(len(parts)==24,'resolution paths')
for tag,f,n in [('dense','study/dense',16),('ref32','study/half',32),('agent32','time_transfer/2/agent',32),
                ('ref64','time_transfer/4/reference',64),('agent64','time_transfer/4/agent',64)]:
    total+=steps(report/f/'steps.csv',parts,tag,n,['x_mm','y_mm','H'])
print('PASS: viewer agrees with CSV for',total,'solver steps, as well as audits and aggregate metrics.')

