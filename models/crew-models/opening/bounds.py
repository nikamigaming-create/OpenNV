import sys,json,struct,os
import numpy as np
def mat(n):
    if 'matrix' in n: return np.array(n['matrix']).reshape(4,4).T
    m=np.eye(4); q=n.get('rotation',[0,0,0,1]); x,y,z,w=q
    r=np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
    m[:3,:3]=r*np.array(n.get('scale',[1,1,1])); m[:3,3]=n.get('translation',[0,0,0]); return m
for f in sys.argv[1:]:
    p=f if os.path.exists(f) else 'runtime/assets/classic/props/'+f+'.glb'
    b=open(p,'rb').read(); n=struct.unpack('<I',b[12:16])[0]; g=json.loads(b[20:20+n]); lo=np.full(3,1e9); hi=-lo; names=[]
    def go(i,m):
        k=g['nodes'][i]; m=m@mat(k); names.append(k.get('name',''))
        if 'mesh' in k:
            for pr in g['meshes'][k['mesh']]['primitives']:
                a=g['accessors'][pr['attributes']['POSITION']]
                for c in np.array(np.meshgrid(*zip(a['min'],a['max']))).T.reshape(-1,3):
                    v=(m@np.r_[c,1])[:3]; np.minimum(lo,v,out=lo); np.maximum(hi,v,out=hi)
        for c in k.get('children',[]): go(c,m)
    for i in g['scenes'][0]['nodes']: go(i,np.eye(4))
    print(os.path.basename(p)[:-4],round(len(b)/1e6,1),'MB',lo.round(2),hi.round(2),' '.join(names)[:150])
