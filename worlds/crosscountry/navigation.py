"""Bake local NAVM triangles and reciprocal exterior seams for the walkable streets.

Each cell lives in The Long Haul. Never override the base game's pathing. A beam,
roadblock, cabinet or building cuts out ground before triangulation. The caller
supplies measured patches, so the mesh cannot bridge a ravine by accident.
"""
import math
from collections import defaultdict
from .records import rec,sub,P,u
from .atlas import CELL

STEP=128

def ground_tiles(scene):
    occupied={}
    for cx,cy,cz,w,d,mask in scene.navs:
        for ix in range(math.ceil((cx-w*.5)/STEP),math.floor((cx+w*.5)/STEP)):
            for iy in range(math.ceil((cy-d*.5)/STEP),math.floor((cy+d*.5)/STEP)):
                x,y=(ix+.5)*STEP,(iy+.5)*STEP
                if mask and mask(x,y):continue
                if any(a-24<=x+56 and b+24>=x-56 and c-24<=y+56 and e+24>=y-56 for a,b,c,e in scene.sites):continue
                occupied[(ix,iy)]=cz
    # Exclude corners stranded by a blocking prop.
    occupied={p:z for p,z in occupied.items()
              if any((p[0]+a,p[1]+b) in occupied for a,b in [(1,0),(-1,0),(0,1),(0,-1)])}
    return occupied

def bake(scene):
    occupied=ground_tiles(scene)
    buckets=defaultdict(list)
    for (ix,iy),z in sorted(occupied.items()):
        x,y=ix*STEP,iy*STEP
        cell=x//CELL,y//CELL
        v=[(x+a,y+b,z) for a,b in ((0,0),(STEP,0),(STEP,STEP),(0,STEP))]
        buckets[cell].extend(((v[0],v[1],v[2]),(v[2],v[3],v[0])))
    graph={}
    (x0,x1),(y0,y1)=scene.r.bounds
    def ident(c):return scene.r.world+0x800+((c[1]-y0)*(x1-x0)+(c[0]-x0))
    doors=defaultdict(list)
    scene.door_triangles={}
    for id_,x,y,z in getattr(scene,'ports',()):
        def closest():
            for cell,ts in buckets.items():
                for idx,t in enumerate(ts):
                    p=tuple(sum(c)/3 for c in zip(*t))
                    yield math.dist(p,(x,y,z)),cell,idx
        dist,cell,idx=min(closest())
        if dist>675:raise ValueError((scene.r.name,'no street by door',dist))
        doors[cell].append((id_,idx))
        scene.door_triangles[id_]=(ident(cell),idx)
    for c,ts in buckets.items():
        assert x0<=c[0]<x1 and y0<=c[1]<y1
        for i,t in enumerate(ts):
            for e in range(3):
                edge=(t[e],t[(e+1)%3])
                assert edge not in graph
                graph[edge]=(c,i)
    result={}
    for c,ts in buckets.items():
        vertex_ids={}
        adjacent=set()
        extern=[]
        tr=bytearray()
        for i,t in enumerate(ts):
            ids=[]
            edges=[]
            flags=0xc00 if any(j==i for _,j in doors[c]) else 0x800
            for e in range(3):
                v=t[e]
                ids.append(vertex_ids.setdefault(v,len(vertex_ids)))
                cell,j=graph.get((t[(e+1)%3],v),(c,-1))
                if cell==c:edges.append(j)
                else:
                    adjacent.add(ident(cell))
                    flags|=1<<e
                    edges.append(len(extern))
                    extern.append(P('<IIH',0,ident(cell),j))
            tr+=P('<6hI',*ids,*edges,flags)
        vx=b''.join(P('<3f',*p) for p in vertex_ids)
        axes=list(zip(*vertex_ids))
        low=[min(arr) for arr in axes]
        high=[max(arr) for arr in axes]
        means=[sum(arr)/len(arr) for arr in axes]
        grid=P('<I8fH',1,high[0]-low[0],high[1]-low[1],*low,*high,len(ts))+P(f'<{len(ts)}H',*range(len(ts)))
        result[c]=ident(c),len(vertex_ids),len(ts),vx,tr,grid,extern,doors[c]
        scene.meshes.append((ident(c),scene.r.world,c,means,sorted(adjacent)))
    return result

def append_patches(scene,x,y,cell):
    if not hasattr(scene,'paths'):scene.paths=bake(scene)
    if (x,y) not in scene.paths:return b''
    i,n,t,vx,tr,grid,extern,doors=scene.paths[(x,y)]
    data=sub('NVER',11)+sub('DATA',P('<6I',cell,n,t,len(extern),0,len(doors)))
    data+=sub('NVVX',vx)+sub('NVTR',tr)
    if doors:data+=sub('NVDP',b''.join(P('<IHH',k,j,0) for k,j in doors))
    data+=sub('NVGD',grid)
    if extern:data+=sub('NVEX',b''.join(extern))
    return rec('NAVM',i,data)

def index(meshes,doors=None):
    # The NAVI record is a per-plugin contribution. Do not copy other
    # worlds into it. Cell coordinates are stored Y then X, as in GRUP.
    items=sorted(meshes)
    links={i:set(adjacency) for i,_,_,_,adjacency in items}
    data=bytearray(sub('NVER',11))
    for i,world,(x,y),center,adjacency in items:
        data+=sub('NVMI',P('<IIIhh3fI',0,i,world,y,x,*center,0))
    for i,world,xy,center,adjacency in items:
        assert all(i in links[a] for a in adjacency)
        local=(doors or {}).get(i,())
        data+=sub('NVCI',u(i)+u(len(adjacency))+b''.join(map(u,adjacency))+
                  u(0)+u(len(local))+b''.join(map(u,local)))
    return rec('NAVI',0x14b92,data)
