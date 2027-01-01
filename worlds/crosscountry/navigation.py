"""Bake NAVM triangles and reciprocal exterior seams for the streets and the country.

Each cell lives in The Long Haul. Never override the base game's pathing. A beam,
roadblock, cabinet or building cuts out ground before triangulation. The towns
supply measured flat patches, and ``walkable`` lays tiles over the land between them.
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

def triangles(scene):
    """Every walkable triangle, in the square of the land where it lies."""
    from .walkable import polygons
    streets=ground_tiles(scene)
    buckets=defaultdict(list)
    def add(*corners):
        x,y=(sum(p[k] for p in corners)/3 for k in (0,1))
        buckets[math.floor(x/CELL),math.floor(y/CELL)].append(corners)
    for (ix,iy),z in sorted(streets.items()):
        a,b,c,d=((x*STEP,y*STEP,z) for x,y in ((ix,iy),(ix+1,iy),(ix+1,iy+1),(ix,iy+1)))
        add(a,b,c)
        add(c,d,a)
    for ring in polygons(scene,streets):
        if len(ring)==4:
            a,b,c,d=ring
            add(a,b,c)
            add(c,d,a)
            continue
        middle=tuple(sum(p[k] for p in ring)/len(ring) for k in range(3))
        for p,q in zip(ring,ring[1:]+ring[:1]):add(p,q,middle)
    return buckets

def lookup(vertices,faces):
    """The table that leads the game from a spot to the few triangles there: about eight of them to a square."""
    low,high=[min(v) for v in zip(*vertices)],[max(v) for v in zip(*vertices)]
    n=min(12,max(1,math.ceil(math.sqrt(len(faces)/8))))
    wide,deep=(high[0]-low[0])/n,(high[1]-low[1])/n
    squares=[[] for _ in range(n*n)]
    for k,face in enumerate(faces):
        xs,ys=([vertices[v][axis]-low[axis] for v in face] for axis in (0,1))
        for j in range(max(0,int(min(ys)/deep)),min(n-1,int(max(ys)/deep))+1):
            for i in range(max(0,int(min(xs)/wide)),min(n-1,int(max(xs)/wide))+1):
                squares[j*n+i].append(k)
    return P('<I8f',n,wide,deep,*low,*high)+b''.join(P(f'<H{len(s)}H',len(s),*s) for s in squares)

def nearest(buckets,x,y,z):
    """(how far, square, number) of the triangle that lies closest to a door."""
    def near():
        for cell in {(math.floor((x+a)/CELL),math.floor((y+b)/CELL)) for a in (-700,0,700) for b in (-700,0,700)}:
            for number,t in enumerate(buckets.get(cell,())):
                yield math.dist([sum(c)/3 for c in zip(*t)],(x,y,z)),cell,number
    return min(near(),default=(math.inf,None,None))

def bake(scene):
    buckets=triangles(scene)
    graph={}
    (x0,x1),(y0,y1)=scene.r.bounds
    def ident(c):return scene.r.world+0x800+((c[1]-y0)*(x1-x0)+(c[0]-x0))
    assert ident((x1-1,y1-1))<scene.r.world+0x1000
    doors=defaultdict(list)
    scene.door_triangles={}
    for id_,x,y,z in getattr(scene,'ports',()):
        dist,cell,idx=nearest(buckets,x,y,z)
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
        faces=[]
        tr=bytearray()
        by_door={j for _,j in doors[c]}
        for i,t in enumerate(ts):
            edges=[]
            flags=0xc00 if i in by_door else 0x800
            faces.append([vertex_ids.setdefault(v,len(vertex_ids)) for v in t])
            for e in range(3):
                cell,j=graph.get((t[(e+1)%3],t[e]),(c,-1))
                if cell==c:edges.append(j)
                else:
                    adjacent.add(ident(cell))
                    flags|=1<<e
                    edges.append(len(extern))
                    extern.append(P('<IIH',0,ident(cell),j))
            tr+=P('<6hI',*faces[-1],*edges,flags)
        vertices=list(vertex_ids)
        means=[sum(arr)/len(arr) for arr in zip(*vertices)]
        vx=b''.join(P('<3f',*p) for p in vertices)
        result[c]=ident(c),len(vertices),len(ts),vx,tr,lookup(vertices,faces),extern,doors[c]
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
