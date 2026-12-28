"""holes.py <glb> ...: counts, for every mesh and each separate piece of it, open edges and the tunnels that run through it."""
import sys,json,struct,numpy as np
for file in sys.argv[1:]:
    b=open(file,'rb').read();n=struct.unpack('<I',b[12:16])[0];j=json.loads(b[20:20+n]);B=b[28+n:]
    def acc(i):
        a=j['accessors'][i];v=j['bufferViews'][a['bufferView']];t={5126:'f4',5123:'u2',5125:'u4',5121:'u1'}[a['componentType']];w={'SCALAR':1,'VEC3':3}[a['type']];return np.frombuffer(B,t,a['count']*w,v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,w)
    for m in j['meshes']:
        for p in m['primitives']:
            P=acc(p['attributes']['POSITION']);u,k=np.unique(P.round(6),axis=0,return_inverse=True);T=k.ravel()[acc(p['indices']).reshape(-1,3)];T=T[(T[:,0]!=T[:,1])&(T[:,1]!=T[:,2])&(T[:,0]!=T[:,2])]
            root=np.arange(len(u))
            while True:
                low=np.minimum.reduce([root[T[:,0]],root[T[:,1]],root[T[:,2]]]);new=root.copy()
                for a in range(3):np.minimum.at(new,T[:,a],low)
                new=new[new]
                if (new==root).all():break
                root=new
            E=np.sort(np.vstack([T[:,[0,1]],T[:,[1,2]],T[:,[2,0]]]),1);E,c=np.unique(E,axis=0,return_counts=True);out=[]
            for r in np.unique(root[T[:,0]]):
                e=root[E[:,0]]==r;f=(root[T[:,0]]==r).sum();v=(root==r).sum();open_=int((c[e]==1).sum())
                if f>150:out.append((int(f),'open edges',open_,'tunnels',float((2-(v-e.sum()+f))/2),'at',u[root==r].mean(0).round(3).tolist()))
            print(m['name'],[o for o in out if o[2] or o[4]] or 'whole')
