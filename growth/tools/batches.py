"""Exact conditional budget distribution, sampling whole plates without replacement.

Runs after deployment, does not need stepwise errors. For a plate with h fine calls,
update the coefficients of prod_i (1 + z * u**h_i) by subset cardinality.
Usage: python3 tools/batches.py report/blind/agent/paths.csv output_dir
"""
from collections import Counter, defaultdict
from csv import DictReader, writer
from pathlib import Path
from math import comb
from itertools import product
import sys

def counts(calls):
    dp=[Counter({0:1})]+[Counter() for _ in calls]
    for i,h in enumerate(calls):
        for k in range(i+1,0,-1):
            for subtotal,multiplicity in dp[k-1].items():
                dp[k][subtotal+h]+=multiplicity
    for k,dist in enumerate(dp):
        if sum(dist.values())!=comb(len(calls),k):
            raise ValueError('subset counting error')
    return dp

def combine(a,b):
    joined=Counter()
    for left,n in a.items():
        for right,m in b.items():
            joined[left+right]+=n*m
    return joined

def present(src,dest):
    with src.open(encoding='utf-8') as f: rows=list(DictReader(f))
    byplate=defaultdict(dict)
    for r in rows:
        a=r['id']
        if a[-1] in byplate[a[:-1]]:raise ValueError('duplicate history')
        if int(r['M'])!=16 or int(r['H'])!=int(r['P']):raise ValueError('wrong design')
        byplate[a[:-1]][a[-1]]=int(r['H'])
    if not all(set(q)==set('FAR') for q in byplate.values()):raise ValueError('incomplete plate')
    values=[[sum(d.values()) for s,d in byplate.items() if s[0]==key] for key in 'SZ']
    if not len(values[0])==len(values[1])==64 or len(byplate)!=128:raise ValueError('expected 64+64 plates')
    d,e=map(counts,values)
    dest.mkdir(parents=True,exist_ok=True)
    with (dest/'batches.csv').open('w',encoding='utf8',newline='') as file, \
         (dest/'histogram.csv').open('w',encoding='utf8',newline='') as hist:
        w=writer(file,lineterminator='\n');freq=writer(hist,lineterminator='\n')
        w.writerow('k_per_family,plates,paths,step_count,allow_H,combinations,failed,miss_pct,mean_save_pct,worst_save_pct,largest_H'.split(','))
        freq.writerow(['k_per_family','H','combinations','meets_budget'])
        for k in (1,2,4,8,16,32,48,64):
            z=combine(d[k],e[k])
            if k==1 and z!=Counter(a+b for a,b in product(*values)):
                raise ValueError('direct pair check failed')
            n=comb(64,k)**2
            if sum(z.values())!=n:raise ValueError('combination count')
            denom=96*k
            # Integer inequality. Equality with the budget is allowed.
            misses=sum(v for h,v in z.items() if 10*h>denom)
            avg=sum(h*v for h,v in z.items())/n
            if abs(avg-sum(sum(x) for x in values)*k/64)>1e-10:raise ValueError('expectation check')
            w.writerow([k,2*k,6*k,denom,denom//10,n,misses,100*misses/n,
                        100*(1-avg/denom),100*(1-max(z)/denom),max(z)])
            for h in sorted(z):freq.writerow([k,h,z[h],int(10*h<=denom)])
            print(k,'each, miss fraction (%)',format(100*misses/n,'.8g'))
if __name__=='__main__':
    present(Path(sys.argv[1]),Path(sys.argv[2]))

