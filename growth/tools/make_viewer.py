"""Build a standalone, network-free trajectory viewer from sealed CSV outputs."""
import csv,json,sys,math,statistics
from pathlib import Path
def read(file):
    with open(file,encoding="utf-8",newline="") as f:return list(csv.DictReader(f))
def roundnum(v):return round(float(v),10)
def series(cases,root):
    data={}
    cases=read(cases)
    for r in cases:
        verts=[list(map(roundnum,a.split(':'))) for a in r['vertices_mm'].split('|')]
        data[r['id']]={'v':verts,'h':[float(r[k]) for k in ['hx_mm','hy_mm','r_mm']],
                      's':roundnum(r['dsigma_MPa_1']),'load':[roundnum(r[f'tau_ratio_{i}']) for i in range(1,17)]}
    methods=['agent','learned','extrapolate','medium','periodic','matched']
    cols=['x_mm','y_mm','turn_deg','angle_deg','step_mm','growth_mm','dKI','dKII','dKtheta','score_mm','H']
    summaries={}
    for m in ['reference']+methods:
        steps=root/('truth' if m=='reference' else 'blind')/m/'steps.csv'
        for row in read(steps):
            data[row['id']].setdefault(m,[]).append([roundnum(row[k]) if row[k] else None for k in cols])
        if m!='reference':
            s=next(r for r in read(root/'eval'/m/'summary.csv') if r['group']=='ALL')
            summaries[m]=[roundnum(s[k]) for k in ('H','save_pct','p95_max_mm','angle_mae_deg','step_mape_pct',
                                                   'accuracy_ok','calls_ok','over_10pct_paths')]
    if (root/'audit/steps.csv').exists():
        for row in read(root/'audit/steps.csv'):
            data[row['id']].setdefault('audit',[]).append([roundnum(row[k]) for k in ['proposal_error_mm','accepted_error_mm']])
        for q in data.values():assert len(q['audit'])==16
    for q in data.values():
        for m in methods+['reference']:assert len(q[m])==16
    cut=float((root/'model/policy.txt').read_text().splitlines()[0].split()[-1])
    candidates=[r for r in read(root/'eval/agent/paths.csv') if r['group']=='ZA' and int(r['H'])>0]
    if not candidates:candidates=read(root/'eval/agent/paths.csv')
    middle=statistics.median(float(r['max_mm']) for r in candidates)
    initial=next((k for k in data if k=='Z-732903-0004A'), min(candidates,key=lambda x:abs(float(x['max_mm'])-middle))['id'])
    return {'cases':data,'threshold':cut,'summary':summaries,'initial':initial}
def build(cases,root,output):
    payload=series(cases,root)
    for key in ('repeat','small'):
        location=root/key
        if (location/'eval/matched/summary.csv').is_file():
            extra=series(location/'test.csv',location)
            if extra['threshold']!=payload['threshold']:raise ValueError('policy changed between cohorts')
            if set(payload['cases']).intersection(extra['cases']):raise ValueError('duplicate ID')
            payload[key]=extra
    # Resolution checks are optional. Use only the 24 cases with every level.
    if (root/'time_transfer/4/reference/steps.csv').is_file():
        check={q['id']:{} for q in read(root/'study/cases.csv')}
        for key,sub,steps in [('dense','study/dense',16),
                              ('ref32','study/half',32),('agent32','time_transfer/2/agent',32),
                              ('ref64','time_transfer/4/reference',64),('agent64','time_transfer/4/agent',64)]:
            for row in read(root/sub/'steps.csv'):
                check[row['id']].setdefault(key,[]).append([roundnum(row['x_mm']),roundnum(row['y_mm']),int(row['H'])])
            for q in check.values():assert len(q[key])==steps
        payload['resolution']=check
    text=(Path(__file__).resolve().parents[1]/'viewer/index.template.html').read_text(encoding='utf-8')
    text=text.replace('/*VIEWER*/','\n'.join((Path(__file__).resolve().parents[1]/'viewer'/n).read_text(encoding='utf-8') for n in ('reader.js','actions.js','resolution.js')))
    html=text.replace('/*PAYLOAD*/',json.dumps(payload,separators=(',',':'),allow_nan=False).replace('<','\\u003c'))
    output.parent.mkdir(parents=True,exist_ok=True);output.write_text(html,encoding='utf-8')
    print('Viewer:',len(payload['cases']),'primary paths, default',payload['initial'],output)
if __name__=='__main__':
    if len(sys.argv)!=4:sys.exit('make_viewer.py cases.csv run_directory viewer.html')
    build(*map(Path,sys.argv[1:]))

