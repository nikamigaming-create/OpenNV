"""rings.py <glb> <mesh> <from> <to> <step>: the closed outlines met at each level, as centre x,z and breadth: where something is hollow or grown together."""
import sys,json,struct,numpy as np
from collections import defaultdict
b=open(sys.argv[1],'rb').read();n=struct.unpack('<I',b[12:16])[0];j=json.loads(b[20:20+n]);B=b[28+n:]
def acc(i):
    a=j['accessors'][i];v=j['bufferViews'][a['bufferView']];t={5126:'f4',5123:'u2',5125:'u4',5121:'u1'}[a['componentType']];w={'SCALAR':1,'VEC3':3}[a['type']];return np.frombuffer(B,t,a['count']*w,v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,w)
p=[m for m in j['meshes'] if sys.argv[2] in m['name']][0]['primitives'][0];P=acc(p['attributes']['POSITION']).astype(float);u,k=np.unique(P.round(6),axis=0,return_inverse=True);T=k.ravel()[acc(p['indices']).reshape(-1,3)];last=None
for h in np.arange(*map(float,sys.argv[3:6]))+1e-5:
    s=u[:,1]-h;links=defaultdict(list);at={}
    for t in T[(s[T].min(1)<0)&(s[T].max(1)>0)]:
        e=[tuple(sorted((t[a],t[(a+1)%3]))) for a in range(3) if s[t[a]]*s[t[(a+1)%3]]<0]
        if len(e)<2:continue
        for q in e:at[q]=u[q[0]]+(u[q[1]]-u[q[0]])*s[q[0]]/(s[q[0]]-s[q[1]])
        links[e[0]].append(e[1]);links[e[1]].append(e[0])
    seen=set();rings=[]
    for q in links:
        if q in seen:continue
        todo=[q];ring=[]
        while todo:
            c=todo.pop()
            if c in seen:continue
            seen.add(c);ring.append(at[c]);todo+=links[c]
        ring=np.array(ring);rings.append((round(float(ring[:,0].mean()),2),round(float(ring[:,2].mean()),2),round(float(np.ptp(ring[:,0])),2),round(float(np.ptp(ring[:,2])),2)))
    if len(rings)!=last:print(f'{h:.3f}',sorted(rings));last=len(rings)
