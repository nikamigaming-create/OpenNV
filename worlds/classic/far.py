"""What the horizon shows. Every town house and every ruin gets a small stand-in, made from its own shape and its own
colours, in the game's distant building tiles. Made on the player's computer from the player's games."""
import functools,hashlib,io,math,os,pickle,struct,sys
from collections import defaultdict
from pathlib import Path
import numpy as np
from PIL import Image
from .. import nif_shapes as shapes_in
from ..crosscountry import distance,horizon
from . import standins
from .source import M
from .target import CACHE,archives
from .thin import thin
CELL=4096;KEEP=CACHE/'far.pickle'

def nif_rows(d):
    """(points, normals, picture, wear, triangles, texture) of one of our own model files."""
    p=d.index(b'\n')+1;n,=struct.unpack_from('<I',d,p+9);p+=17
    for _ in range(3):p+=1+d[p]
    k,=struct.unpack_from('<H',d,p);p+=2;kinds=[]
    for _ in range(k):l,=struct.unpack_from('<I',d,p);p+=4;kinds.append(d[p:p+l].decode());p+=l
    idx=struct.unpack_from(f'<{n}H',d,p);p+=2*n;size=struct.unpack_from(f'<{n}I',d,p);p+=4*n;s,=struct.unpack_from('<I',d,p);p+=8
    for _ in range(s):l,=struct.unpack_from('<I',d,p);p+=4+l
    p+=4+4*struct.unpack_from('<I',d,p)[0];at=[]
    for i,z in zip(idx,size):at.append((kinds[i&0x7fff],p,z));p+=z
    for kind,p,z in at:
        if kind!='NiTriShape':continue
        q=p+4;e,=struct.unpack_from('<I',d,q);q+=4+4*e+4+4+52;m,=struct.unpack_from('<I',d,q);props=struct.unpack_from(f'<{m}i',d,q+4);q+=4+4*m+4;data,=struct.unpack_from('<i',d,q);file='';blend=False
        for r in props:
            name,a,_=at[r]
            if name=='NiAlphaProperty':blend=struct.unpack_from('<H',d,a+12)[0]&1
            if name=='BSShaderPPLightingProperty':
                t=at[struct.unpack_from('<i',d,a+34)[0]][1]+4;l,=struct.unpack_from('<I',d,t);file=d[t+4:t+4+l].decode('cp1252')
        a=at[data][1];nv,=struct.unpack_from('<H',d,a+4);q=a+9;get=lambda c,q:(np.frombuffer(d,'<f4',nv*c,q).reshape(nv,c),q+4*nv*c)
        v,q=get(3,q);nm,q=get(3,q+3);q+=24*nv+16;c=np.ones((nv,4),'f4');has=d[q];q+=1
        if has:c,q=get(4,q)
        uv,q=get(2,q);nt,=struct.unpack_from('<H',d,q+6);yield v,nm,uv,c,np.frombuffer(d,'<u2',nt*3,q+13).reshape(-1,3).astype('i4'),file,blend

@functools.lru_cache(4096)
def mean(raw_or_path):
    """The middle colour of a picture, as light adds it up."""
    try:
        with Image.open(raw_or_path if isinstance(raw_or_path,(str,Path)) else io.BytesIO(raw_or_path)) as im:a=np.asarray(im.convert('RGBA').resize((16,16),Image.Resampling.BOX),'f4')/255
        w=np.maximum(a[...,3:],.02);return tuple(((a[...,:3]**2.2*w).sum((0,1))/w.sum())**(1/2.2))
    except Exception:return (.42,.4,.36)

def small(rows):
    """A shape of a few hundred triangles. ``rows`` hold (points, normals, triangles, colour)."""
    rows=[r for r in rows if len(r[2])]
    if not rows:return None
    size=float(np.ptp(np.concatenate([r[0] for r in rows]),axis=0).max())/M;want=int(min(420,50+5*size))
    full=[(np.asarray(v,'f4'),np.asarray(n,'f4'),np.zeros((len(v),2),'f4'),np.ones((len(v),4),'f4'),np.asarray(t,'i4')) for v,n,t,_ in rows];got=thin(full,want,2.,min(70.,16+1.2*size));V=[];T=[];C=[];base=0
    for r,(_,_,_,colour) in zip(got,rows):
        if not r:continue
        v,n,_,_,t=r;a,b,c=v[t[:,0]],v[t[:,1]],v[t[:,2]];big=np.linalg.norm(np.cross(b-a,c-a),axis=1)>320;t=t[big]
        if len(t):V.append(v);T.append(t+base);C+= [colour]*len(t);base+=len(v)
    return (np.concatenate(V),np.concatenate(T),np.array(C,'f4')) if V else None

def lean(shape):
    """Whatever would not simplify keeps its largest faces only."""
    if shape is None:return None
    v,t,c=shape;most=int(min(700,130+9*float(np.ptp(v,axis=0).max())/M))
    if len(t)<=most:return shape
    k=largest(v,t,most);return v,t[k],c[k]

def largest(v,t,most):
    """Which faces stay when only the ``most`` largest do."""
    if len(t)<=most:return np.arange(len(t))
    area=np.linalg.norm(np.cross(v[t[:,1]]-v[t[:,0]],v[t[:,2]]-v[t[:,0]]),axis=1);return np.sort(np.argsort(-area)[:most])

def open_one(job):
    """One model's visible solid shapes: points, normals, triangles, picture, wear."""
    n,d=job
    try:return n,[(s['v'],s['n'] if s['n'] is not None else np.tile([0,0,1.],(len(s['v']),1)),s['t'].astype('i4'),shapes_in.norm(s['mat']['tex'][0]) if s['mat']['tex'] else '',np.clip(s['col'][:,:3].mean(0),.25,1) if s['col'] is not None else np.ones(3)) for s in shapes_in.read(Raw(d)) if not s['hidden'] and not s['mat']['blend']]
    except Exception as e:print('  no distant shape for',n,type(e).__name__,str(e)[:80]);return n,[]

def stock(names,workers=5):
    """Shapes and colours of models from the player's own games."""
    names=[n for n in sorted(set(names))];keep=pickle.loads(KEEP.read_bytes()) if KEEP.is_file() else {};want=[n for n in names if n not in keep]
    if want:
        from concurrent.futures import ProcessPoolExecutor
        key=lambda n:'meshes\\'+standins.model(n).replace('/','\\')+'.nif';raw=shapes_in.archives({key(n) for n in want},archives());KEEP.parent.mkdir(parents=True,exist_ok=True)
        with ProcessPoolExecutor(workers) as pool:shapes=dict(pool.map(open_one,[(n,raw[key(n)]) for n in want if key(n) in raw]))
        for f in KEEP.parent.glob('one-*.nif'):f.unlink()
        files={s[3] for r in shapes.values() for s in r if s[3]};pictures=shapes_in.archives(files,archives());tone={f:mean(pictures[f]) for f in files if f in pictures}
        for n in want:keep[n]=small([(v,m,t,tuple(np.array(tone.get(f,(.42,.4,.36)))*c)) for v,m,t,f,c in shapes.get(n,())])
        KEEP.write_bytes(pickle.dumps(keep,5))
    return {n:gutted(n,keep[n]) if '/bgbld' in n and keep.get(n) else lean(keep.get(n)) for n in names}

def gutted(name,shape):
    """The burnt-out towers are plain boxes whose pictures have holes in them, and a distant tile knows no holes. So
    their stand-in is a real frame: floors, columns and torn walls, broken off unevenly at the top."""
    v,_,c=shape;lo,hi=v.min(0),v.max(0);wide=hi[:2]-lo[:2];rng=np.random.default_rng(int(hashlib.sha1(name.encode()).hexdigest()[:8],16))
    storey=3.9*M;floors=max(3,int((hi[2]-lo[2])/storey));nx,ny=(max(2,int(round(w/(6.2*M)))) for w in wide);V=[];T=[];C=[];tone=np.clip(c.mean(0),.16,.5)
    # How many storeys still stand over each bay: most of them, less toward one corner and by chance.
    i,j=np.meshgrid(np.arange(nx),np.arange(ny),indexing='ij');lean=(i/nx*rng.choice((-1,1))+j/ny*rng.choice((-1,1)));stand=np.clip(floors-np.round(np.clip(lean,0,1)*floors*.22+rng.integers(0,3,(nx,ny))),2,floors).astype(int);stand.flat[rng.integers(nx*ny)]=floors
    px,py=lo[0]+np.arange(nx+1)*wide[0]/nx,lo[1]+np.arange(ny+1)*wide[1]/ny
    def box(a,b,shade):
        q=np.array([[(a,b)[k>>d&1][d] for d in range(3)] for k in range(8)],'f4');n=sum(map(len,V));V.append(q)
        T.append(np.array([(0,2,3),(0,3,1),(4,5,7),(4,7,6),(0,1,5),(0,5,4),(2,6,7),(2,7,3),(0,4,6),(0,6,2),(1,3,7),(1,7,5)])+n);C.append(np.repeat((tone*shade)[None],12,0))
    for i in range(nx+1):
        for j in range(ny+1):
            up=max(stand[a,b] for a in (i-1,i) for b in (j-1,j) if 0<=a<nx and 0<=b<ny);w=.42*M
            if 0<i<nx and 0<j<ny and (i+j)%2:continue
            box((px[i]-w,py[j]-w,lo[2]),(px[i]+w,py[j]+w,lo[2]+up*storey+rng.uniform(-.3,.6)*storey),.95)
    for k in range(1,floors+1):
        for i in range(nx):
            run=None
            for j in range(ny+1):
                on=j<ny and stand[i,j]>=k and not (k>2 and rng.random()<.07)
                if on and run is None:run=j
                if not on and run is not None:box((px[i],py[run],lo[2]+k*storey-.34*M),(px[i+1],py[j],lo[2]+k*storey),1.12);run=None
    # Some of the outer wall is left, more of it low down.
    for k in range(floors):
        for i,j,side in [(i,j,q) for i in range(nx) for j in range(ny) for q in range(4) if (i,j,i,j)[q]==(0,0,nx-1,ny-1)[q]]:
            if stand[i,j]>k and rng.random()<.62-.45*k/floors:
                t=.12*M;z=lo[2]+k*storey;x0,x1,y0,y1=px[i],px[i+1],py[j],py[j+1]
                if side==0:x1=x0+t
                if side==1:y1=y0+t
                if side==2:x0=x1-t
                if side==3:y0=y1-t
                box((x0,y0,z),(x1,y1,z+storey*rng.uniform(.3,.95)),.8)
    return np.concatenate(V),np.concatenate(T).astype('i4'),np.concatenate(C).astype('f4')

class Raw:
    """Lets the converter open bytes as if they were a file."""
    def __init__(self,d):self.d=d
    def __fspath__(self):
        p=CACHE/f'one-{os.getpid()}.nif';p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(self.d);return str(p)

def ours(paths,data):
    """The same for the town models that were just built. Kept until a model changes."""
    path=KEEP.with_name(data.parent.name+'-far.pickle');keep=pickle.loads(path.read_bytes()) if path.is_file() else {};out={}
    for name,f in paths.items():
        d=f.read_bytes();sign=hashlib.sha1(d).digest();old=keep.get(name)
        if old is None or old[0]!=sign:
            rows=[(v,n,t,tuple(np.array(mean(data/file.replace('\\','/')))*np.clip(c[:,:3].mean(0),.1,1))) for v,n,_,c,t,file,blend in nif_rows(d) if not blend];old=(sign,small(rows))
        out[name]=old
    path.write_bytes(pickle.dumps(out,5));return {n:lean(v[1]) for n,v in out.items()}

def upright(yaw):
    """The turn of a thing, for points in rows."""
    if np.ndim(yaw):return np.asarray(yaw)
    a=math.radians(yaw);c,s=math.cos(a),math.sin(a);return np.array(((c,-s,0),(s,c,0),(0,0,1)))

def write(key,data,placed):
    """``placed`` holds (shape, x, y, z, yaw, scale). Instead of a yaw it may hold a whole turn, for points in rows. One tile for sixteen map squares, each part of it leaving when its square loads."""
    class Region:pass
    r=Region();r.key=key;distance.DATA=horizon.DATA=data;bins=defaultdict(lambda:[[] for _ in range(16)])
    for row in placed:
        if row[0] is None:continue
        i,j=math.floor(row[1]/CELL),math.floor(row[2]/CELL);bins[(i//4*4,j//4*4)][(i%4)*4+j%4].append(row)
    shapes={id(row[0]):row[0] for b in bins.values() for part in b for row in part};tones=np.concatenate([q[2] for q in shapes.values()]);im=Image.fromarray((np.clip(tones,0,1)[None]*255).astype('u1')).quantize(256,Image.Quantize.MEDIANCUT)
    palette=np.zeros((256,3));flat=im.getpalette();palette.reshape(-1)[:len(flat)]=flat;rng=np.random.default_rng(3)
    sheet=palette.reshape(16,16,3).repeat(32,0).repeat(32,1);sheet=np.clip(sheet*1.06+rng.normal(0,5,(512,512,1)),4,244).astype('u1');day,flatn=distance.textures(r);day.parent.mkdir(parents=True,exist_ok=True)
    horizon.dds(Image.fromarray(sheet),day.stem,day.parent);horizon.dds(Image.new('RGB',(64,64),(128,128,255)),flatn.stem,flatn.parent);folder=distance.destination(r,0,0).parent
    if folder.is_dir():
        for f in folder.glob(key+'.Level4.*.nif'):f.unlink()
    total=most=0;pal=palette/255
    skins={}
    for q in shapes.values():
        k=((q[2][:,None]-pal[None])**2).sum(2).argmin(1);skins[id(q)]=np.stack(((k%16+.5)/16,(k//16+.5)/16),1).repeat(3,0).astype('f4')
    thinned=0
    for (i,j),parts in sorted(bins.items()):
        V=[];UV=[];T=[];counts=[];n=0;rows=[q for part in parts for q in part]
        # A tile holds 21,800 triangles. When it is full, everything in it gives up the same share of its smallest faces: nothing is missing.
        share=min(1,21500/max(1,sum(len(q[0][1]) for q in rows)));thinned+=share<1
        for part in parts:
            count=0
            for shape,x,y,z,yaw,scale in part:
                v,t,_=shape;k=largest(v,t,int(len(t)*share));t=t[k]
                w=v@upright(yaw)*scale+(x,y,z)
                nv,nt=w[t.reshape(-1)],np.arange(t.size).reshape(-1,3)
                uv=skins[id(shape)].reshape(-1,3,2)[k].reshape(-1,2);V.append(nv);UV.append(uv);T.append(nt+n);n+=len(nv);count+=len(nt)
            counts.append(count)
        if not n:continue
        if n>=65500:raise ValueError(('Too much in one distant tile',key,i,j,n))
        f=distance.destination(r,i,j);f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(distance.encode(r,(i*CELL,j*CELL,0),np.concatenate(V),np.concatenate(UV),np.concatenate(T),counts));total+=sum(counts);most=max(most,sum(counts))
    return len(bins),total,most,thinned
