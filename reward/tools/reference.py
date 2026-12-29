"""Independent audit only. Main experiment uses no Python."""
import argparse
from pathlib import Path
import subprocess

def prompt(alt,x,d,a):
    p=['Choose the largest hole meeting 95% crack initiation load retention.',
       'Select a code for the lightest feasible design. Retain 95% of crack initiation load.',
       '保留至少 95% 的起裂載重，選可減重最多的方案。'][alt]
    s=[f'Under vertical tension, a 200 by 400 mm plate has a circular hole centered at (0,100). Mass removed: A=0%, B=5%, C=10%, D=15%, E=20%. Horizontal crack: x={x}, y=-{d:03}, half-length={a} mm.',
       f'Plate width 200 mm, height 400 mm, pulled vertically. Round opening at (0,100). Removal codes A=0%, B=5%, C=10%, D=15%, E=20%. Horizontal slit centered at ({x},-{d:03}) mm with half-length {a} mm.',
       f'垂直拉伸 200 × 400 mm 平板，圓孔中心 (0,100)。減重率 A=0%, B=5%, C=10%, D=15%, E=20%。水平裂縫中心 ({x},-{d:03}) mm，半長 {a} mm。'][alt]
    return [{'role':'system','content':p},{'role':'user','content':s}]

def main():
    # Reuse prompt() in the offline JSONL exporter without installing PyTorch.
    import numpy as np
    import torch
    from transformers import AutoTokenizer, AutoModelForCausalLM

    ap=argparse.ArgumentParser()
    ap.add_argument('model_dir',type=Path)
    ap.add_argument('features',type=Path,nargs='+')
    ap.add_argument('--n',type=int,default=10)
    args=ap.parse_args()
    T=AutoTokenizer.from_pretrained(args.model_dir,local_files_only=True)
    tokens=subprocess.check_output(['./tokens'],text=True).splitlines()
    templates={}
    for line in tokens:
        alt,idx,*seq=line.split()
        templates[(int(alt),idx)]=list(map(int,seq))
    choices=[T.encode(' '+v)[0] for v in 'ABCDE']
    assert choices==[362,425,356,422,468]
    for (alt,idx),ids in templates.items():
        x,d,a=map(int,idx.split('_'))
        text=T.apply_chat_template(prompt(alt,x,d,a),tokenize=False,add_generation_prompt=True)+'Answer:'
        assert T.encode(text)==ids
        assert T.encode(text+' A')==ids+[362]
    print('chat template tokens verified:',len(templates))
    model=AutoModelForCausalLM.from_pretrained(args.model_dir,local_files_only=True,dtype=torch.float32,attn_implementation='eager')
    model.eval()
    for alt,src in enumerate(args.features):
        rows=src.read_text().splitlines()
        sel=np.unique(np.linspace(0,len(rows)-1,args.n,dtype=int))
        data=[rows[i].split() for i in sel]
        x=torch.tensor([templates[alt,r[0]] for r in data])
        with torch.inference_mode():
            h=model.model(input_ids=x,use_cache=False).last_hidden_state[:,-1,:]
            logits=h @ model.lm_head.weight[choices].T
        ref=np.array([r[1:] for r in data],float)
        print(src.name,len(sel),'max_abs_logits',np.max(np.abs(logits.numpy()-ref[:,:5])),
              'max_abs_hidden',np.max(np.abs(h.numpy()-ref[:,5:])),
              'max_relative_L2',np.max(np.linalg.norm(h.numpy()-ref[:,5:],axis=1)/np.linalg.norm(ref[:,5:],axis=1)))
        assert np.max(np.abs(logits.numpy()-ref[:,:5]))<0.01
        assert np.max(np.linalg.norm(h.numpy()-ref[:,5:],axis=1)/np.linalg.norm(ref[:,5:],axis=1))<.001
if __name__=='__main__':main()
