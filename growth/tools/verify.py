"""Independent recheck of CSV records. Python 3 standard library only.
Usage: python3 tools/verify.py data/test.csv report
       python3 tools/verify.py <cases.csv> <run_dir> [--blind]
Report layout: blind/<mode>/steps.csv, truth/reference/steps.csv, eval/<mode>/...
"""
from pathlib import Path
import csv,math,sys,statistics

def read(path):
    with open(path,encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))

def value(r,k):
    v=float(r[k])
    if not math.isfinite(v):raise ValueError(k)
    return v

def xy(r,prefix=""):
    return tuple(value(r,v+prefix+"_mm") for v in "xy")

def quant(x):
    return sorted(x)[math.ceil(.95*len(x))-1]

def same(x,y,tol=5e-8):
    if abs(x-y)>tol*max(1,abs(y)):raise ValueError((x,y))

def check(ok,s):
    if not ok:raise ValueError(s)

def load(cases,folder,mode,threshold,steps=16):
    check(steps in {16,32,64},"unsupported increment count")
    cycles=320000//steps
    rows=read(folder/"steps.csv")
    check(len(rows)==steps*len(cases),"missing steps")
    grouped={}
    for r in rows:grouped.setdefault(r["id"],[]).append(r)
    check(list(grouped)==[q['id'] for q in cases],"wrong trajectory list")
    for q in cases:
        name=q["id"]
        trace=grouped[name]
        check(len(trace)==steps,name)
        geom=[tuple(map(float,w.split(":"))) for w in q["vertices_mm"].split("|")]
        grown=0.
        for j,r in enumerate(trace,1):
            d=lambda k:value(r,k)
            check(d("step")==j and d("cycles")==j*cycles and d("min_U")>0,name)
            same(d("dsigma_MPa"),value(q,"dsigma_MPa_"+str(j)))
            same(d("tau_ratio"),value(q,"tau_ratio_"+str(j)))
            start=xy(r,"0")
            tip=xy(r)
            same(math.dist(start,geom[-1]),0)
            path_length=sum(math.dist(a,b) for a,b in zip(geom,geom[1:]))
            phi=math.atan2(start[1]-geom[-2][1],start[0]-geom[-2][0])
            same(math.degrees(phi),d("previous_deg"))
            hi=int(d("H"))
            check(hi in [0,1] and hi==d("P")==d("refine") and not d("D"),"call trace")
            if mode=="reference":check(hi==1 and not d("M") and not d("L"),"reference")
            else:
                check(d("M")==1 and d("L")==int(mode!="medium"),mode)
                if mode=="agent":
                    check(hi==int(d("score_mm")>threshold or d("guard")>0),"policy threshold")
                elif mode=="periodic":check(hi==(j==8),"periodic")
                elif mode!="matched":check(hi==0,"nonadaptive")
            for m in ["I","II"]:
                if hi: f=2*d("H_"+m)-d("P_"+m)
                elif mode=="medium":f=d("M_"+m)
                elif mode=="extrapolate":f=2*d("M_"+m)-d("L_"+m)
                else:f=d("pred_"+m)
                same(f,d("F"+m))
                same(f*d("dsigma_MPa")*math.sqrt(math.pi*path_length/2000.),d("dK"+m))
            k1,k2=d("dKI"),d("dKII")
            # Independent angular condition plus maximum and sign checks.
            t=math.radians(d("turn_deg"))
            same(k1*math.sin(t)+k2*(3*math.cos(t)-1),0)
            check(abs(t)<math.radians(71) and t*k2<=1.e-10,"MTS maximum")
            drive=math.cos(t/2)*(k1*(1+math.cos(t))/2-1.5*k2*math.sin(t))
            same(drive,d("dKtheta"))
            da=1.e-8*cycles*drive**3
            same(da,d("step_mm"));same(da,math.dist(start,tip))
            same(math.degrees(t+phi),d("angle_deg"))
            same(tip[0],start[0]+da*math.cos(phi+t));same(tip[1],start[1]+da*math.sin(phi+t))
            grown+=da;same(grown,d("growth_mm"))
            check(start[0]<tip[0]<100 and abs(tip[1])<200,"domain")
            geom.append(tip)
    tm=read(folder/"timing.csv")[0]
    check(int(tm["paths"])==len(cases) and int(tm["steps"])==len(rows),"timing dimensions")
    for k in ("L","M","P","H","D"):
        check(sum(int(r[k]) for r in rows)==int(tm[k]),"count mismatch")
    return grouped,int(tm["H"])

def verify_metrics(data,ref,folder):
    metrics={r["id"]:r for r in read(folder/"paths.csv")}
    groups={r["group"]:r for r in read(folder/"summary.csv")}
    check(set(metrics)==set(data)==set(ref),"evaluation coverage")
    totals={}
    for name,rows in data.items():
        angles=[];length=[];distances=[];growth=0
        for a,b in zip(rows,ref[name]):
            angles.append(abs(math.remainder(value(a,"angle_deg")-value(b,"angle_deg"),360)))
            length.append(100*abs(value(a,"step_mm")/value(b,"step_mm")-1.))
            distances.append(math.dist(xy(a),xy(b)))
            growth+=value(b,"step_mm")
        vals=dict(max_mm=max(distances),end_mm=distances[-1],end_pct=100*distances[-1]/growth,
                  angle_mae_deg=statistics.mean(angles),step_mape_pct=statistics.mean(length),
                  rmse_mm=math.sqrt(statistics.mean(d*d for d in distances)),
                  H=sum(int(a['H']) for a in rows))
        for k,v in vals.items():same(value(metrics[name],k),v)
        for g in dict.fromkeys(("ALL",name[0],name[-1],name[0]+name[-1])):
            totals.setdefault(g,[]).append(vals)
    for g,v in totals.items():
        get=lambda k:[x[k] for x in v]
        pct=100*(1.-sum(get("H"))/(len(next(iter(ref.values())))*len(v)))
        m=quant(get("max_mm"));e=quant(get("end_pct"))
        am=statistics.mean(get("angle_mae_deg"));lm=statistics.mean(get("step_mape_pct"))
        for k,z in [("p95_max_mm",m),("p95_end_pct",e),("angle_mae_deg",am),("step_mape_pct",lm),("H",sum(get("H"))),("save_pct",pct),("pass",int(m<=.1 and e<=1 and am<=1 and lm<=1 and pct>=90))]:
            same(value(groups[g],k),z)

def main():
    cases=read(sys.argv[1]);root=Path(sys.argv[2])
    blind="--blind" in sys.argv
    threshold=float((root/"model/policy.txt").read_text().splitlines()[0].split()[-1])
    if not blind:ref,_=load(cases,root/"truth/reference","reference",threshold)
    count={}
    for mode in ("agent","learned","medium","extrapolate","periodic","matched"):
        path=root/"blind"/mode
        if not path.is_dir():continue
        data,count[mode]=load(cases,path,mode,threshold)
        if not blind:verify_metrics(data,ref,root/"eval"/mode)
        print(mode,"verified",len(data)*16,"steps, H =",count[mode])
    check("agent" in count,"missing deployment")
    if "matched" in count:check(count["matched"]==count["agent"],"budget mismatch")
    print("PASS: independent ledger and mechanics checks"+("" if blind else ", paired metrics checked"))
if __name__=="__main__":main()

