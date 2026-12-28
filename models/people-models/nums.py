import sys; sys.path.insert(0,'.')
from mutant import *
m=Mutant('harry1','harry2')
b=m.points(next(s for s in m.shapes if s['name']=='NEW_UV_lo:0'),m.rest)
for x in np.arange(.15,.75,.05):
    q=b[np.abs(b[:,0]-x)<.025]; q=q[q[:,2]>1.6]; print(round(x,2),'top',q[:,2].max().round(3),'low',q[:,2].min().round(3),'y',q[:,1].min().round(3),q[:,1].max().round(3), 'y at top', q[q[:,2].argmax(),1].round(3))
h=b[(np.abs(b[:,0])<.03)&(b[:,2]>2.05)]
for y in np.arange(-.05,.36,.03):
    q=h[np.abs(h[:,1]-y)<.02]; print('y',round(y,2),'z', q[:,2].max().round(3) if len(q) else None)
for n in ('PouldronL02:0','PouldronR01:0','NEW_SM_HeadGear01:0','NEW_UV_lo_bands01:0'):
    v=m.points(next(s for s in m.shapes if s['name']==n),m.rest); print(n,v.min(0).round(2),v.max(0).round(2))
