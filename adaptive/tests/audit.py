"""Optional stdlib-only, independent check. Run with python3 tests/audit.py.
This recomputes responses and counting from CSVs, without importing C++ code.
"""
from pathlib import Path
from collections import Counter
import csv
import hashlib
import math
import sys

root=Path(__file__).resolve().parents[1]
base=Path(sys.argv[1]) if len(sys.argv)>1 else root/'report'
def rows(p):
    with open(p,encoding='utf-8',newline='') as f:
        yield from csv.DictReader(f)
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def mask(a):
    return 1 + sum(1<<j for j in range(1,5) if a[j]>=.95)
def bit(m,j):
    return bool(m&(1<<j))
def need(values,half):
    v=sum(1<<j for j in range(1,5) if abs(values[j]-.95)<=half)
    return v+int(v>0)
def driving(v):
    i,b,j,d=v
    assert i>0 and j>0
    def mts(k1,k2):
        # Equivalent trigonometric evaluation of the stationary tensile branch.
        angle=-2*math.atan2(2*k2,k1+math.sqrt(k1*k1+8*k2*k2))
        return math.cos(angle/2)*(k1*(1+math.cos(angle))-3*k2*math.sin(angle))/2
    return (max(math.hypot(i,b),math.hypot(j,d)),max(mts(i,b),mts(j,d)))
def grid(path):
    d={}
    for r in rows(path):
        k,j=r['id'],int(r['action'])
        assert 0<=j<=4 and float(r['opening'])>0 and 0<=float(r['balance'])<.002
        assert k in geometry and j not in d.setdefault(k,{})
        d[k][j]=driving([float(r[c]) for c in ('RI','RII','LI','LII')])
    return d
def info(t,k,version):
    return {j:t[k][0][version]/p[version] for j,p in t[k].items()}
def near(x,y,eps=5e-10):
    assert abs(x-y)<eps,(x,y)
def old_grid_check():
    old={}
    for n in (24,32,96):
        ids={}
        for r in rows(root/'data'/f'pilot{n}.csv'):
            k=r['id']
            assert r['split'] in ('train','val')
            assert k not in geometry
            ids.setdefault(k,set()).add(int(r['action']))
            old[k]=r['split']
        assert len(ids)==960 and all(len(r)==5 for r in ids.values())
    assert Counter(old.values())==dict(train=840,val=120)
def group_list(g):
    return (g,'ABC','ALL') if g!='D' else ('D','ALL')
def plan():
    data=list(rows(root/'data/holdout/cases.csv'))
    assert Counter(d['group'] for d in data)==dict(A=4800,B=4800,C=4800,D=1440)
    assert all(n==480 for n in Counter((r['group'],r['batch']) for r in data).values())
    shapes=set()
    for d in data:
        g=d['group']
        x,y,a,phi,hx,hy=map(float,(d[v] for v in ('x_mm','d_mm','a_mm','angle_deg','hx_mm','hy_mm')))
        assert x!=int(x)
        if g in 'AD':
            assert 30<x<68 and 42<y<108 and 10<a<20 and phi==0 and (hx,hy)==(0,100)
        elif g=='B':
            assert 30<x<68 and 50<y<112 and 8<a<21 and 5<abs(phi)<20 and (hx,hy)==(0,100)
        else:
            assert 34<x<68 and 72<y<132 and (6<a<10 or 20<a<23) and 5<abs(phi)<20
            assert (hx,hy) in [(-12,90),(12,105)]
        shapes.add((x,y,a,phi,hx,hy))
    assert len(shapes)==len(data)==len(set(r['id'] for r in data))
    return {d['id']:d for d in data}
def calibrate(tag,index):
    cal=next(r for r in rows(base/'models/calibration.csv') if r['criterion']==tag)
    pilot={}
    for n in (24,32,96):
        pilot[n]={(r['id'],int(r['action'])):tuple(float(r[z]) for z in ('RI','RII','LI','LII'))
                  for r in rows(root/'data'/f'pilot{n}.csv') if r['split']=='train'}
    pairs=[(v24,v32,v96) for k in pilot[32] for v24,v32,v96 in zip(*(pilot[h][k] for h in (24,32,96)))]
    near(float(cal['alpha']),math.fsum((b-a)*(c-b) for a,b,c in pairs)/math.fsum((b-a)**2 for a,b,c in pairs))
    return cal
def check(tag,index):
    p=base/'blind'/tag
    cal=calibrate(tag,index)
    coarse=grid(p/'n32.csv')
    lower=grid(p/'n24.csv')
    live=grid(p/'queried96.csv')
    decisions={z['id']:z for z in rows(p/'decisions.csv')}
    gates={z['id']:z for z in rows(p/'gate.csv')}
    assert set(geometry)==set(gates)==set(decisions)==set(coarse)==set(truth)
    traces=iter(rows(p/'bands.csv'))
    claims={(z['group'],z['method']):z for z in rows(base/'eval'/tag/'summary.csv')}
    sums={key:Counter() for key in claims}
    for k,z in geometry.items():
        y=info(truth,k,index);cr=info(coarse,k,index)
        assert len(y)==len(cr)==5
        if z['group']=='D' and index==0:
            assert min(abs(cr[j]-.95) for j in range(1,5))<=.003
        oracle=mask(y);lm=need(cr,float(cal['screen']))
        assert lm==int(gates[k]['low_mask'])==sum(1<<j for j in lower.get(k,{}))
        hm=0;forecast={0:1.};linear={0:1.}
        for j in range(1,5):
            r=next(traces)
            assert r['id']==k and int(r['action'])==j and int(r['uses24'])==bit(lm,j)
            near(float(r['S32']),cr[j]);p0=float(r['projection'])
            linear[j]=p0;forecast[j]=float(r['center'])
            near(p0+float(r['residual_prediction']),forecast[j])
            if bit(lm,j):
                width=(2*float(cal['q'+str(j*5)])+2*float(r['tree_sd'])+.05*abs(p0-cr[j]))*(1.5 if z['group'] in 'BC' else 1.)
            else:
                width=float(cal['screen']);near(p0,cr[j])
            near(width,float(r['width']))
            query=bit(lm,j) and abs(forecast[j]-.95)<=width
            assert query==bool(int(r['request96']))
            if query:hm|=(1<<j)|1
        assert hm==int(gates[k]['fine_mask'])==sum(1<<j for j in live.get(k,{}))
        assert hm.bit_count()==int(decisions[k]['fine_calls'])
        assert lm.bit_count()==int(decisions[k]['low_calls'])
        for j in live.get(k,{}):
            near(live[k][j][index],truth[k][j][index],1.e-8)
        for name,v,m,u in [('coarse',cr,0,0),('old_band',cr,need(cr,.006),0),
                           ('calibrated_band',cr,need(cr,float(cal['old_minimal_halfband'])),0),
                           ('linear_only',linear,0,lm),('forest_only',forecast,0,lm),
                           ('agent',forecast,hm,lm)]:
            pred={j:y[j] if bit(m,j) else v[j] for j in range(5)}
            labels=mask(pred)
            action=labels.bit_length()-1
            best=oracle.bit_length()-1
            if name=='agent':
                assert action==int(decisions[k]['action']) and labels==int(decisions[k]['accepted_mask'])
            for key in group_list(z['group']):
                stat=sums[key,name]
                stat['n']+=1;stat['n32']+=5;stat['n24']+=u.bit_count()
                stat['n96']+=m.bit_count();stat['geometries_refined']+=int(m!=0)
                stat['correct']+=action==best;stat['unsafe']+=not bit(oracle,action)
                stat['under']+=action<best and bit(oracle,action)
                stat['wrong_action_labels']+=(oracle^labels).bit_count()
                stat['false_positive']+=(labels&~oracle).bit_count()
                stat['false_negative']+=(oracle&~labels).bit_count()
                stat['S_mae']+=sum(abs(pred[j]-y[j]) for j in range(1,5))
                stat['S_max_error']=max(stat['S_max_error'],max(abs(pred[j]-y[j]) for j in range(1,5)))
    assert next(traces,None) is None
    for key,stat in sums.items():
        if not stat:continue
        expected=claims[key]
        for field,v in stat.items():
            if field.startswith('S_'):
                near(v/(4*stat['n']) if field=='S_mae' else v,float(expected[field]))
            else:
                assert int(expected[field])==v,(key,field,v,expected[field])
        near(float(expected['saved_pct']),100*(1-stat['n96']/(5*stat['n'])))
        near(float(expected['agreement_pct']),100*stat['correct']/stat['n'])
    print(tag,'PASS: calls, error bands, no-hole pairing, exact matches, classification, false approvals and S errors')
def dense():
    folder=base/'dense'
    if not (folder/'n192.csv').exists():return
    g=grid(folder/'n192.csv')
    assert len(g)==480
    rows_detail=list(rows(folder/'comparison.csv'))
    assert len(rows_detail)==960
    for z in rows_detail:
        k=z['id'];version=int(z['criterion']=='mts')
        a=info(truth,k,version);b=info(g,k,version)
        assert mask(a).bit_length()-1==int(z['choice96'])
        assert mask(b).bit_length()-1==int(z['choice192'])
        near(max(abs(a[j]-b[j]) for j in range(1,5)),float(z['max_abs_S_delta']))
    print('N192 audit PASS: all 480 paired cases')
if __name__=='__main__':
    if not __debug__:raise RuntimeError('run without -O')
    geometry=plan()
    old_grid_check()
    print('PASS: 15,840 distinct off-grid cracks and 960 old calibration/training geometries')
    for s in (base/'blind/committed.sha256').read_text().splitlines():
        h,name=s.split()
        assert h==digest(base/'blind'/name)
    truth=grid(base/'oracle/n96.csv')
    check('straight',0)
    check('mts',1)
    dense()
