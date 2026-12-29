"""Recompute all N192 secondary actions and counters using only CSV data and stdlib."""
import csv
from pathlib import Path
import hashlib
from collections import Counter
import math
import sys

root=Path(__file__).resolve().parents[1]
d=Path(sys.argv[1]) if len(sys.argv)>1 else root/'report/extra'
def rows(path):
    with open(d/path,encoding="utf-8",newline='') as f:
        yield from csv.DictReader(f)
def grid(path):
    raw={}
    for r in rows(path):
        i,j=r["id"],int(r["action"])
        assert i in geometries and j not in raw.setdefault(i,{})
        assert 0<float(r['opening']) and 0<=float(r['balance'])<.002
        raw[i][j]=max(math.hypot(float(r[p+"I"]),float(r[p+"II"])) for p in ('R','L'))
    return {i:{j:g[0]/v for j,v in g.items()} for i,g in raw.items()}
def bits(r):return sum(1<<j for j in r)
def label(v):return sum(1<<j for j,y in v.items() if y>=.95)
def add(mask,j):return mask|1|(1<<j)
def close(a,b):assert abs(a-b)<1.e-9,(a,b)
if not __debug__:raise RuntimeError('run without -O')
for line in (d/'committed.sha256').read_text().splitlines():
    h,name=line.split()
    assert hashlib.sha256((d/name).read_bytes()).hexdigest()==h
geometries={r['id']:r for r in rows('cases.csv')}
assert Counter(v['group'] for v in geometries.values())=={'E':480,'F':480}
for i,r in geometries.items():
    x,y,a,p,h,k=[float(r[j]) for j in ('x_mm','d_mm','a_mm','angle_deg','hx_mm','hy_mm')]
    assert (h,k)==(8,97) and 7<abs(p)<20 and 31<x<67 and 60<y<115 and 8<a<22
    close((x*1000)%1,.25)
co,lo,hi,ref=[grid(p) for p in ('blind/n32.csv','blind/n24.csv','blind/queried192.csv','oracle/n192.csv')]
assert set(co)==set(ref)==set(geometries)
gates={(r['id'],int(r['action'])):r for r in rows('blind/gate.csv')}
decisions={r['id']:r for r in rows('blind/decisions.csv')}
summary={(r['group'],r['method']):r for r in rows('eval/summary.csv')}
comparisons={(r['id'],r['method']):r for r in rows('eval/comparison.csv')}
assert len(gates)==3840 and len(decisions)==960 and len(comparisons)==4800
for key in ('E','F'):
    ids=[i for i in geometries if i[0]==key]
    order=sorted((abs(co[i][j]-.95),n,j) for n,i in enumerate(ids) for j in range(1,5))
    budget=sum(len(hi.get(i,{})) for i in ids)
    mask=Counter()
    for _,n,j in order:
        if not budget:break
        cost=1 if mask[n] else 2
        if cost>budget:continue
        mask[n]=add(mask[n],j);budget-=cost
    assert budget<=1
    for name in ('adjusted','nominal','coarse','matched_budget','full'):
        learn=name in ('adjusted','nominal')
        stat=Counter()
        for n,i in enumerate(ids):
            assert len(co[i])==len(ref[i])==5
            if key=='F':assert min(abs(co[i][j]-.95) for j in range(1,5))<=.003
            for j,v in hi.get(i,{}).items():close(v,ref[i][j])
            q,m,predict=0,0,{0:1.}
            for j in range(1,5):
                r=gates[i,j];close(float(r['S32']),co[i][j]);use=int(r["uses24"])
                y,u=float(r['center96']),float(r['width96'])
                shift=3/32*(y-co[i][j]) if use else 0
                close(float(r['center192']),y+shift);close(float(r['width192']),u+abs(shift))
                assert int(r['nominal_query'])==(abs(y-.95)<=u)
                assert int(r['adjusted_query'])==(abs(y+shift-.95)<=u+abs(shift))
                if learn:
                    if use:m=add(m,j)
                    if int(r[name+'_query']):q=add(q,j)
                    predict[j]=y+shift if name=='adjusted' else y
                else:
                    q=31 if name=='full' else mask[n] if name=='matched_budget' else 0
                    predict[j]=co[i][j]
                if q&(1<<j):predict[j]=hi[i][j] if learn else ref[i][j]
            if learn:assert m==bits(lo.get(i,{}))
            t,y=label(ref[i]),label(predict)
            a,b=y.bit_length()-1,t.bit_length()-1
            if name=='adjusted':
                assert q==bits(hi.get(i,{}))==int(decisions[i]['n192_mask'])
                assert y==int(decisions[i]['accepted_mask']) and a==int(decisions[i]['action'])
            v=comparisons[i,name]
            assert (q,m,a,b)==tuple(int(v[k]) for k in ('query_mask','low_mask','choice','answer'))
            stat['n']+=1;stat['n32']+=5*(name!='full')
            stat['n24']+=m.bit_count();stat['n192']+=q.bit_count()
            stat['correct']+=a==b;stat['unsafe']+=ref[i][a]<.95;stat['under']+=a<b and ref[i][a]>=.95
            stat['wrong_labels']+=(y^t).bit_count()
            e=[abs(predict[j]-ref[i][j]) for j in range(1,5)]
            stat['S_mae']+=sum(e)/1920;stat['S_max_error']=max(stat['S_max_error'],*e)
        line=summary[key,name]
        for k,v in stat.items():close(v,float(line[k]))
        close(100*(1-stat['n192']/2400),float(line['saved_pct']))
        assert int(line['strict_pass'])==(stat['n192']<=240 and stat['correct']==480)
    print(key,'PASS: all five methods, paired calls, extrapolation, decisions and N192 comparisons')
