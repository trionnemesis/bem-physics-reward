"""Run after make. Check input handling and separation of training, deployment and reference."""
from pathlib import Path
from tempfile import TemporaryDirectory
import csv,subprocess
home=Path(__file__).resolve().parents[1]
def run(binary,*args,accept=False):
    q=subprocess.run([str(home/'build'/binary),*map(str,args)],text=True,capture_output=True)
    if (q.returncode==0)!=accept or q.returncode<0:
        raise ValueError((binary,q.returncode,q.stdout,q.stderr))
    if not accept and not q.stderr.strip():
        raise ValueError('rejection without message')
def changed(r,j,x):
    new=list(r);new[j]=x
    return new
with TemporaryDirectory() as tmp:
    tmp=Path(tmp)
    inp=tmp/'example.csv'
    # 'reflect cases' invokes the common strict reader without a full BEM run.
    header,row=list(csv.reader((home/'data/demo.csv').read_text().splitlines()))
    def write(rows):
        with inp.open('w',encoding='utf-8-sig',newline='') as f:
            csv.writer(f,lineterminator='\r\n').writerows(rows)
    write([header,row])
    run('reflect','cases',inp,tmp/'mirror.csv',accept=True)
    run('reflect','cases',tmp/'mirror.csv',tmp/'twice.csv',accept=True)
    # A valid opening near the lower edge must not intersect a dummy slit.
    lower=list(row)
    lower[1:4]=['0','-188','9']
    write([header,lower])
    run('reflect','cases',inp,tmp/'far.csv',accept=True)
    write([header,row])
    run('deploy','reference',inp,tmp/'out')
    run('reference','agent',inp,tmp/'out')
    run('labels',inp,tmp/'out')
    run('deploy','agent',inp,tmp/'out',tmp/'missing_model')
    bad=[
      [header], [header,row,row], [changed(header,35,'tau_ratio_16'),row],
      [header,row[:-1]], [header,row+['']], [header,changed(row,0,'lowercase')],
      [header,changed(row,3,'-1')],[header,changed(row,3,'110')],
      [header,changed(row,4,'-10:3|8:3')],[header,changed(row,4,'-9:-70|-11:-70')],
      [header,changed(row,4,'-9:-70|-9:-70')],[header,changed(row,4,'-9:-70|-8:-70|')],
      [header,changed(row,4,'-9:-70|101:-70')],[header,changed(row,4,'-9:-70|0:inf')],
      [header,changed(row,5,'0')],[header,changed(row,6,'0.7')],
      [header,changed(row,35,'nan')],[header,changed(row,36,'')],
    ]
    for example in bad:
        write(example)
        run('reflect','cases',inp,tmp/'mirror.csv')
    print('PASS: UTF-8 BOM, CRLF, '+str(len(bad))+' invalid cases and 4 invalid stage calls')

