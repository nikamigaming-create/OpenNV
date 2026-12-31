"""Report floor/road sockets from owned geometry, without exporting any meshes."""
import io, json, sys, time
from functools import lru_cache
import numpy as np
time.clock=time.perf_counter          # PyFFI still asks for it, Python no longer has it
from pyffi.formats.nif import NifFormat as N
from ..cinematic.crossing_assets import BSA, norm
from .records import WORK, MO, GAME

def read_nif(raw):
    data=N.Data();data.read(io.BytesIO(raw));return data

@lru_cache
def palette():
    return {int(i):v for i,v in json.loads((WORK/'palette.json').read_text()).items()}

@lru_cache
def archives():
    base=MO/'mods/Tale of Two Wastelands 3.4'
    # TTW revises whole kits. In particular, the old motel was one mesh,
    # while the current kit is three separately placed wings.
    return [BSA(p) for p in (base/'YUPTTW - Main.bsa',base/'TaleOfTwoWastelands - Main.bsa',
                            base/'Fallout - Meshes.bsa',base/'Fallout3 - Meshes.bsa',
                            GAME/'Update.bsa',GAME/'Fallout - Meshes.bsa') if p.is_file()]

def geometry(i):
    tag,editor,model,*_=palette()[i]
    name='meshes\\'+model.replace('/','\\').lower()
    source=next((a for a in archives() if norm(name) in a.index),None)
    if not source:raise KeyError((editor,name))
    data=read_nif(source.read(name))
    chunks=[]
    for b in data.get_global_iterator():
        if isinstance(b,N.NiTriBasedGeom) and b.data and b.data.num_vertices:
            v=np.array([[p.x,p.y,p.z,1] for p in b.data.vertices])
            mat=np.array(b.get_transform(relative_to=data.roots[0]).as_list())
            indexes=np.array(list(b.data.get_triangles()),dtype=int)
            if indexes.size:chunks.append((v@mat)[indexes,:3])
    return np.concatenate(chunks)

def levels(tris):
    a=tris[:,1]-tris[:,0]
    b=tris[:,2]-tris[:,0]
    n=np.cross(a,b)
    flat=(n[:,2]>0)&(np.ptp(tris[:,:,2],axis=1)<5)
    xy=tris[flat].mean(axis=1)
    from collections import Counter
    area=Counter()
    for z,w in zip(xy[:,2],n[flat,2]):
        area[round(z/2)*2]+=w*.5
    return [(int(z),round(float(w)/1e3,1)) for z,w in area.most_common(5)]

if __name__=='__main__':
    for s in sys.argv[1:]:
        i=int(s,16)
        try:tri=geometry(i)
        except Exception as ex:
            print(s,ex)
            continue
        v=tri.reshape((-1,3))
        print(s,palette()[i][1],v.min(0).round(1).tolist(),v.max(0).round(1).tolist(),levels(tri))
        if 'WastelandRoad' in palette()[i][1]:
            for a in (0,1):
                for x in (v[:,a].min(),v[:,a].max()):
                    p=v[np.abs(v[:,a]-x)<1]
                    print('xy'[a],round(x,1),'end',p.min(0).round(1).tolist(),p.max(0).round(1).tolist())
