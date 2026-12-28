"""Names every piece that hangs in the air: islands that touch nothing which stands on the ground."""
import sys, bpy, numpy as np
from mathutils.bvhtree import BVHTree
from collections import defaultdict
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=sys.argv[-1])
V=[];F=[];M=[];key={}
for o in bpy.data.objects:
    if o.type!='MESH': continue
    m=o.data; ids=[]
    for v in m.vertices:
        p=o.matrix_world@v.co; k=(round(p.x,3),round(p.y,3),round(p.z,3))
        if k not in key: key[k]=len(V); V.append(k)
        ids.append(key[k])
    for p in m.polygons: F.append([ids[i] for i in p.vertices]); M.append(m.materials[p.material_index].name)
parent=list(range(len(V)))
def find(a):
    while parent[a]!=a: parent[a]=parent[parent[a]]; a=parent[a]
    return a
for f in F:
    for i in f[1:]: parent[find(i)]=find(f[0])
isl=defaultdict(list)
for n,f in enumerate(F): isl[find(f[0])].append(n)
P=np.array(V); parts=[]
for r,fs in isl.items():
    vs=sorted({i for n in fs for i in F[n]}); mp={v:i for i,v in enumerate(vs)}
    pts=P[vs]; parts.append((pts.min(0),pts.max(0),pts,BVHTree.FromPolygons(pts.tolist(),[[mp[i] for i in F[n]] for n in fs]),M[fs[0]],len(fs)))
lo=np.array([p[0] for p in parts]); hi=np.array([p[1] for p in parts]); e=.15
def touch(a,b):
    A,B=parts[a],parts[b]
    if A[3].overlap(B[3]): return True
    if len(A[2])>len(B[2]): A,B=B,A
    if any(B[3].find_nearest(p,e)[0] is not None for p in A[2].tolist()): return True
    return any(A[3].find_nearest(p,e)[0] is not None for p in B[2][((B[2]>A[0]-e)&(B[2]<A[1]+e)).all(1)].tolist())
held=np.zeros(len(parts),bool); q=[i for i in range(len(parts)) if lo[i][2]<.1]; held[q]=True
while q:
    a=q.pop(); c=np.flatnonzero(~held&(lo<=hi[a]+e).all(1)&(hi>=lo[a]-e).all(1))
    for b in c:
        if touch(a,b): held[b]=True; q.append(int(b))
bad=[i for i in range(len(parts)) if not held[i]]
print('ISLANDS',len(parts),'LOOSE',len(bad))
for i in sorted(bad,key=lambda i:-np.prod(hi[i]-lo[i]+.05))[:45]: print('LOOSE',parts[i][4],parts[i][5],lo[i].round(1),hi[i].round(1))
