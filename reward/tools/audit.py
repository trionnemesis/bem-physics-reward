"""Independent arithmetic checks using only the Python standard library."""
import sys,csv,statistics,math,collections
from pathlib import Path
P=Path(__file__).resolve().parents[1]
out=Path(sys.argv[1]) if len(sys.argv)>1 else P/'report'
geom=out if (out/'n96.csv').exists() else P/'data'
def read(p):
    with open(p) as f:return list(csv.DictReader(f))
def matrix(n):
    rows=read(geom/f'n{n}.csv')
    assert len(rows)==7200
    d={}
    for t in rows:
        k=t['id'];j=int(t['action'])
        x,dy,half=map(int,k.split('_'))
        group = ('far' if dy>=102 else 'interior' if x in (36,44,54,64) else
                 'val' if x in (40,60) else 'train')
        assert group==t['split'] and j==len(d.get(k,[]))
        assert float(t['balance'])<.002
        assert abs(math.pi*float(t['r_mm'])**2/80000-j*.05)<1e-9
        a=math.hypot(float(t['RI']),float(t['RII']))
        b=math.hypot(float(t['LI']),float(t['LII']))
        peak=max(a,b)
        assert abs(float(t['driving'])-peak)<1e-9 and float(t['open_lb'])>0
        d.setdefault(k,[]).append((peak,t['split']))
        assert abs(float(t['retention'])-d[k][0][0]/peak)<1e-9
        assert float(t['reward'])==(j/4 if d[k][0][0]/peak>=.95 else -1)
    assert len(d)==1440
    return {k:[v[0][0]/a[0] for a in v] for k,v in d.items()}
def opt(v):return max(j for j,x in enumerate(v) if x>=.95)
a,b,c=map(matrix,[32,64,96])
for p,q in [(a,b),(b,c),(a,c)]:
    print('mesh max abs S difference, changed cases',max(abs(x-y) for k in p for x,y in zip(p[k],q[k])),sum(opt(p[k])!=opt(q[k]) for k in p))
pred=collections.defaultdict(list)
for z in read(out/'predictions.csv'):
    i=z['id']; j=int(z['chosen']);x=c[i][j]
    assert abs(x-float(z['retention']))<1e-8 and opt(c[i])==int(z['best'])
    assert float(z['reward'])==(j/4 if x>=.95 else -1)
    pred[z['method']].append(z)
assert len(pred)>=13, 'incomplete methods'
summary=read(out/'summary.csv')
assert len(summary)==3*len(pred)
for t in summary:
    rows=[v for v in pred[t['method']] if t['split'] in ('both',v['split'])]
    n=len(rows)
    assert n==int(t['n'])==len(set(r['id'] for r in rows))
    assert abs(statistics.mean(float(r['reward']) for r in rows)-float(t['mean_reward']))<1e-9
    assert sum(float(r['retention'])<.95 for r in rows)==int(t['violations'])
    assert sum(r['chosen']==r['best'] for r in rows)==int(t['optimal'])
    assert abs(sum(5*int(r['chosen']) for r in rows if float(r['retention'])>=.95)/n-float(t['accepted_mass_pct']))<1e-8
    assert sum(float(r['retention'])>=.95 and r['chosen']=='4' for r in rows)==int(t['pass20'])
    assert sum(float(r['retention'])<.952 for r in rows)==int(t['below_952'])
for method in ['exact','sft','frozen']:
    if method+'_alt' in pred:
        first={r['id']:r['chosen'] for r in pred[method]}
        print('changed choice under rewording',method,sum(first[r['id']]!=r['chosen'] for r in pred[method+'_alt']))
print('PASS: all physical label arithmetic and every summary row independently reconstructed.')

def read_map(p):
    return {(v['id'],int(v['action'])):v for v in read(p)}
def k_mts(i,ii):
    # Find the maximum numerically, with no analytic angle formula.
    def stress(th):
        z=math.cos(th/2)
        return i*z**3 - 3*ii*math.sin(th/2)*z**2
    lo,hi=-math.pi/2,math.pi/2
    for _ in range(64):
        l=(2*lo+hi)/3
        r=(lo+2*hi)/3
        if stress(l)<stress(r):lo=l
        else:hi=r
    th=(lo+hi)/2
    return stress(th),abs(math.degrees(th))

if (out/'kink.csv').is_file():
    raw=read_map(geom/'n96.csv')
    kink=read_map(out/'kink.csv')
    assert len(kink)==len(raw)==7200
    mts={}
    for key in c:
        peaks=[]
        for j in range(5):
            t,u=raw[key,j],kink[key,j]
            k1,k2,k3,k4=(float(t[col]) for col in ('RI','RII','LI','LII'))
            v,theta=max(k_mts(k1,k2),k_mts(k3,k4))
            peaks.append(v)
            assert abs(theta-float(u['abs_angle_deg']))<.0001
            assert abs(peaks[0]/v-float(u['MTS_S']))<1e-8
        mts[key]=[peaks[0]/p for p in peaks]
        for j in range(5):
            assert opt(mts[key])==int(kink[key,j]['MTS_choice'])
            assert opt(c[key])==int(kink[key,j]['straight_choice'])
    for t in read(out/'sensitivity.csv'):
        name=t['method']
        rr=pred[name] if name!='MTS_oracle' else pred['oracle']
        pairs=[(mts[z['id']],int(z['chosen']) if name!='MTS_oracle' else opt(mts[z['id']])) for z in rr]
        assert len(pairs)==int(t['n'])==480
        assert sum(s[j]<.95 for s,j in pairs)==int(t['violations_MTS'])
        assert sum(j==opt(s) for s,j in pairs)==int(t['optimal_MTS'])
        assert abs(sum(j/4 if s[j]>=.95 else -1 for s,j in pairs)/480-float(t['mean_reward_MTS']))<1e-9
        assert abs(sum(5*j for s,j in pairs if s[j]>=.95)/480-float(t['accepted_mass_pct_MTS']))<1e-8
        assert sum(j==4 and s[j]>=.95 for s,j in pairs)==int(t['pass20_MTS'])
    err=max(abs(float(z['FEM_MTS_S'])-float(z['BEM_MTS_S'])) for z in read(P/'data/interaction.csv'))
    print('PASS: MTS numeric maximization, 7200 cases, FEM comparison max delta S',err)
if (out/'transfer.csv').is_file():
    first={r['id']:int(r['chosen']) for r in pred['exact']}
    recs=read(out/'transfer_choices.csv')
    assert len(recs)==8*480
    for t in read(out/'transfer.csv'):
        r=[v for v in recs if (v['template'],v['method'])==(t['template'],t['method'])]
        assert len(set(z['id'] for z in r))==len(r)==480
        decisions=[int(z['chosen']) for z in r]
        pairs=[(c[z['id']],j) for z,j in zip(r,decisions)]
        assert sum(j!=first[z['id']] for z,j in zip(r,decisions))==int(t['changed_from_exact'])
        assert all(int(t[v])==decisions.count(j) for j,v in enumerate('ABCDE'))
        assert sum(s[j]<.95 for s,j in pairs)==int(t['violations'])
        assert sum(j==opt(s) for s,j in pairs)==int(t['optimal'])
        assert abs(sum(j/4 if s[j]>=.95 else -1 for s,j in pairs)/480-float(t['reward']))<1e-9
    print('PASS: all template transfer counts and rewards')
