"""tunnels.py <script> [step]: sculpts a person's head without Blender and says at which heights something unplanned is hollow or stands free."""
import sys;from unittest.mock import MagicMock
for m in ('bpy','bmesh','mathutils','mathutils.kdtree','mathutils.bvhtree'):sys.modules[m]=MagicMock()
who=sys.argv[1];step=float(sys.argv[2]) if len(sys.argv)>2 else .12;sys.argv=['tunnels','--'];import numpy as np,importlib
K=importlib.import_module(who);s=K.sculpt(step);q=s.q;t=np.sort(np.vstack([q[:,[0,1]],q[:,[1,2]],q[:,[2,3]],q[:,[3,0]]]),1);e=np.unique(t,axis=0);n=len(np.unique(q))
print(who,'points',n,'tunnels less further pieces',(2-(n-len(e)+len(q)))/2)
lo,hi=s.p.min(0),s.p.max(0);h=.12;ax=[np.arange(lo[i]-.3,hi[i]+.3,h) for i in range(2)];X,Y=np.meshgrid(*ax,indexing='ij')
def islands(M):
    """The separate patches of a yes-no picture: how many cells each has and where its middle is."""
    L=np.where(M,np.arange(M.size).reshape(M.shape),-1)
    while True:
        N=L.copy()
        for a in (0,1):
            for d in (1,-1):
                R=np.roll(L,d,a);N=np.where(M&(R>=0),np.maximum(N,R),N)
        N=np.where(M,N.ravel()[np.maximum(N,0)],-1)
        if (N==L).all():break
        L=N
    out=[]
    for l in np.unique(L[L>=0]):i=np.argwhere(L==l);out.append((len(i),float(ax[0][i[:,0]].mean().round(1)),float(ax[1][i[:,1]].mean().round(1))))
    return sorted(out,reverse=True)
last=None
for z in np.arange(-14,12,.3):
    P=np.stack([X.ravel(),Y.ravel(),np.full(X.size,z)],1).astype(np.float32);M=(K.solid(P)<0).reshape(X.shape);solid=[i for i in islands(M) if i[0]>3];holes=[i for i in islands(~M)[1:] if i[0]>3]
    if (len(solid),len(holes))!=last:print(f'height {z:5.1f} solid',solid[:6],'hollow',holes[:6]);last=(len(solid),len(holes))
