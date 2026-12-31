import sys,json,numpy as np
sys.path.insert(0,'D:/code/OpenNV/local/heads')
import rig
U=.0142875*100
f=sys.argv[1];d=json.load(open(f))
def M(t):m=np.eye(4);m[:3,:3]=np.array(t['r'],float).reshape(3,3)*t['s'];m[:3,3]=t['t'];return m
W={}
for b in d['bones']:
    p=b['parent'];W[b['name']]=(W[p] if p in W else np.eye(4))@M(b['local'])
for n in ('Bip01 Head','Bip01 Neck','Bip01 Neck1','Bip01 Spine2'):print(n,(W[n][:3,3]*U).round(2) if n in W else None)
R=rig.world(rig.load('human'))
for n in ('Bip01 Head','Bip01 Neck','Bip01 Neck1','Bip01 Spine2'):print('rig',n,(R[n][:3,3]*100).round(2) if n in R else None)
print([(q['role'],q['name'],len(q['v'])//3) for q in d['shapes']])
for q in d['shapes']:
    v=np.array(q['v'],float).reshape(-1,3);v1=np.c_[v,np.ones(len(v))]
    if q['role']=='head' and q['skin']:
        out=np.zeros((len(v),3));t=np.zeros(len(v))
        for b in q['skin']['bones']:
            i=np.array(b['v'],int);w=np.array(b['w'],float);out[i]+=((v1[i]@(W[b['name']]@M(b['bind'])).T)[:,:3])*w[:,None];t[i]+=w
        P=out/np.maximum(t,1e-6)[:,None]*U
        print('head',P.min(0).round(1),P.max(0).round(1),[b['name'] for b in q['skin']['bones']])
        for z in np.arange(P[:,2].min(),P[:,2].max(),1.5):
            k=np.abs(P[:,2]-z)<.8
            if k.sum()>3:print(f'{z:.1f} halfwidth {np.abs(P[k,0]).max():.1f} back {P[k,1].min():.1f} front {P[k,1].max():.1f}')
