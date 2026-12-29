"""Compare free calibration rollout with stored teacher demonstrations."""
import csv,math,sys
from pathlib import Path
from verify import read,value,quant,xy,load
def main():
    root=Path(sys.argv[1])
    cases=read(sys.argv[2])
    threshold=float((root/"model/policy.txt").read_text().splitlines()[0].split()[-1])
    paths,count=load(cases,root/"cal/policy","agent",threshold)
    teacher=read(root/"cal/states.csv")
    dists=[]
    for i,q in enumerate(cases):
        v=[]
        for j,row in enumerate(paths[q['id']]):
            a=teacher[16*i+j]
            assert row["id"]==a["id"] and row["step"]==a["step"]
            v.append(math.dist(xy(a),xy(row)))
        dists.append(max(v))
    out=csv.writer(sys.stdout,lineterminator='\n')
    out.writerow(['paths','steps','H','p95_max_mm','worst_mm'])
    out.writerow([len(cases),len(teacher),count,quant(dists),max(dists)])
if __name__=='__main__':main()

