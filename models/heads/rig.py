"""Local check only: reads the dumped skeletons, gives world matrices in metres (z up, looking along +y)."""
import json,numpy as np
from pathlib import Path
HERE=Path(__file__).parent; U=.01428
def mat(at,rot=None,q=None,scale=1.):
    m=np.eye(4)
    if q is not None:
        w,x,y,z=np.array(q)/np.linalg.norm(q)
        m[:3,:3]=[[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]]
    else: m[:3,:3]=np.array(rot).reshape(3,3)
    m[:3,:3]*=scale; m[:3,3]=np.array(at)*U; return m
def load(who): return json.loads((HERE/'ref'/f'{who}.json').read_text())
def world(d,clip=None):
    out={};glob=[];pose=d['clips'][clip]['pose'] if clip else {};target=d['clips'][clip]['target'] if clip else None
    for b in d['bones']:
        p=pose.get(b['name']); at=b['at'];q=None;s=b['scale']
        if p:
            if p['at'] is not None:at=p['at']
            if p['q'] is not None:q=p['q']
            if p['scale'] is not None:s=p['scale']
        m=np.eye(4) if b['name']==target and f'{target} NonAccum' in pose else mat(at,b['rot'],q,s)          # as ClassicCreatureBody.ClearRoot has it
        g=m if b['parent']<0 else glob[b['parent']]@m
        glob.append(g);out.setdefault(b['name'],g)
    return out
if __name__=='__main__':
    import sys
    np.set_printoptions(precision=3,suppress=True)
    d=load(sys.argv[1]);r=world(d);par={b['name']:d['bones'][b['parent']]['name'] if b['parent']>=0 else '' for b in d['bones']}
    clips=[world(d,c) for c in sys.argv[2:]]
    print('clips',list(d['clips']))
    for n,m in r.items():
        inv=''
        if n in d['binds']:
            b=d['binds'][n];i=np.linalg.inv(mat(b['at'],b['rot'],scale=b['scale']));inv=f"bind {i[:3,3]} off {np.abs(i-m).max():.3f}"
        print(f"{n:28s} <{par[n]:22s} {m[:3,3]} x{m[:3,0]} {inv}",*[c[n][:3,3] for c in clips])
