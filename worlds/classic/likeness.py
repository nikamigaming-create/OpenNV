"""Shape New Vegas's own head until it matches an old portrait.

The head, its shape sliders and the portrait are all read from the player's games. What comes out is a short row of
slider numbers for one person, in the form both games already store for everybody.
"""
import io,struct,time
from functools import lru_cache
from pathlib import Path
import numpy as np
from PIL import Image
time.clock=time.perf_counter  # PyFFI 2.2.3
from pyffi.formats.nif import NifFormat as N
from ..cinematic.crossing_assets import BSA
from ..crosscountry import records as R
from .target import DATA as HOME,sources
EVEN=50
_mesh=None
def mesh():
    global _mesh
    if _mesh is None:_mesh=BSA(HOME/'Fallout - Meshes.bsa')
    return _mesh
def model(name):
    d=N.Data();d.read(io.BytesIO(mesh().read(name)));g=max((g for r in d.roots for g in r.tree() if isinstance(g,(N.NiTriShape,N.NiTriStrips))),key=lambda g:g.data.num_vertices)
    return np.array([(q.x,q.y,q.z) for q in g.data.vertices]),np.array(g.data.get_triangles()),np.array([(q.u,q.v) for q in g.data.uv_sets[0]])
def sliders(name,count):
    """The 50 even and 30 uneven shape sliders, as moves of every point."""
    raw=mesh().read(name);n,even,odd=struct.unpack('<3I',raw[8:20]);assert raw[:8]==b'FREGM002' and len(raw)==64+(even+odd)*(4+6*n)
    row=np.frombuffer(raw,np.dtype([('s','<f4'),('d','<i2',(n,3))]),even+odd,64);return (row['s'][:,None,None]*row['d'].astype('f8'))[:,:count]
class Head:
    def __init__(self):
        p='meshes/characters/head/headhuman';self.points,self.faces,self.uv=model(p+'.nif');self.moves=sliders(p+'.egm',len(self.points))
    def shape(self,numbers):return self.points+np.tensordot(numbers,self.moves[:len(numbers)],1)
def turn(yaw,pitch,roll):
    a,b,c=yaw,pitch,roll;ca,sa,cb,sb,cc,sc=np.cos(a),np.sin(a),np.cos(b),np.sin(b),np.cos(c),np.sin(c)
    return np.array([[cc,0,sc],[0,1,0],[-sc,0,cc]])@np.array([[1,0,0],[0,cb,-sb],[0,sb,cb]])@np.array([[ca,-sa,0],[sa,ca,0],[0,0,1]])
def draw(points,faces,uv=None,skin=None,size=420,spin=np.eye(3),scale=None,light=(-.4,.75,.5)):
    """A plain picture of a head from the front, to look at while fitting."""
    v=(points-points.mean(0))@spin.T;scale=scale or size*.8/np.ptp(v[:,2]);x=size/2+v[:,0]*scale*-1;y=size/2-(v[:,2]-(v[:,2].max()+v[:,2].min())/2)*scale;z=v[:,1]
    n=np.cross(v[faces[:,1]]-v[faces[:,0]],v[faces[:,2]]-v[faces[:,0]]);vn=np.zeros_like(v)
    for k in range(3):np.add.at(vn,faces[:,k],n)
    vn/=np.linalg.norm(vn,axis=1,keepdims=True)+1e-9;light=np.array(light)/np.linalg.norm(light);lum=np.clip(vn@light,0,1)*.8+.25;img=np.full((size,size,3),60.);deep=np.full((size,size),-1e9);who=np.full((size,size),-1)
    for t,(a,b,c) in enumerate(faces):
        x0,x1=int(max(0,min(x[a],x[b],x[c]))),int(min(size-1,max(x[a],x[b],x[c]))+1);y0,y1=int(max(0,min(y[a],y[b],y[c]))),int(min(size-1,max(y[a],y[b],y[c]))+1)
        if x1<=x0 or y1<=y0:continue
        gx,gy=np.meshgrid(np.arange(x0,x1),np.arange(y0,y1));area=(x[b]-x[a])*(y[c]-y[a])-(x[c]-x[a])*(y[b]-y[a])
        if abs(area)<1e-9:continue
        w1=((gx-x[a])*(y[c]-y[a])-(x[c]-x[a])*(gy-y[a]))/area;w2=((x[b]-x[a])*(gy-y[a])-(gx-x[a])*(y[b]-y[a]))/area;w0=1-w1-w2;zz=w0*z[a]+w1*z[b]+w2*z[c];ok=(w0>=-1e-6)&(w1>=-1e-6)&(w2>=-1e-6)&(zz>deep[y0:y1,x0:x1])
        if not ok.any():continue
        l=w0*lum[a]+w1*lum[b]+w2*lum[c];col=np.full((*l.shape,3),190.)
        if skin is not None:
            q=w0[...,None]*uv[a]+w1[...,None]*uv[b]+w2[...,None]*uv[c];h,w=skin.shape[:2];col=skin[np.clip((q[...,1]%1*h).astype(int),0,h-1),np.clip((q[...,0]%1*w).astype(int),0,w-1)].astype(float)
        img[y0:y1,x0:x1][ok]=np.clip(col*l[...,None],0,255)[ok];deep[y0:y1,x0:x1][ok]=zz[ok];who[y0:y1,x0:x1][ok]=t
    return Image.fromarray(img.astype('u1')),(x,y,z,deep)

# Points on the head by where they lie on it (side, up), found on the front of the unshaped head; and the outline at a height.
SPOTS={'top':149,'brow':62,'browOL':505,'browIL':463,'eyeOL':None,'eyeIL':None,'tip':710,'base':709,'alaL':None,'mouthL':None,'lipT':None,'lipB':584,'chin':35}
# A brow or a smile in a portrait is a look on the face, not its shape.
SURE={'browO':.25,'browI':.25,'mouth':.45,'lip':.6}
@lru_cache(None)
def population():
    """What the shape of a real person in the game is made of, by sex: a race's numbers and the person's own."""
    race={};out={'m':[],'f':[]}
    for src in sources():
        for i,r in src.named(b'RACE'):
            sex=None
            for k,v in r:
                if k in (b'MNAM',b'FNAM'):sex='m' if k==b'MNAM' else 'f'
                if k in (b'FGGS',b'FGGA',b'FGTS') and sex:race.setdefault(i,{}).setdefault(sex,{})[k]=np.frombuffer(v,'<f4').astype(float)
            race.setdefault(i,{})['name']=R.text(dict(r)[b'EDID'])
        break
    for i,r in next(sources()).named(b'NPC_'):
        d=dict(r)
        if b'TPLT' in d or b'FGGS' not in d or b'RNAM' not in d:continue
        sex='f' if R.ui(d[b'ACBS'][:4])&1 else 'm';k=race.get(R.ui(d[b'RNAM'][:4]),{})
        if not k.get('name','').startswith(('Caucasian','AfricanAmerican','Hispanic','Asian')) or 'Child' in k['name'] or sex not in k:continue
        out[sex].append(np.concatenate([np.frombuffer(d[t],'<f4')+k[sex][t] for t in (b'FGGS',b'FGGA')]))
    return race,{s:np.array(v) for s,v in out.items()}
def fit(head,marks,people,weight=1.,steps=40):
    """Slider numbers, and how the head is turned, that put the head's points on the portrait's. ``marks`` are in picture points."""
    ids=points(head);mean=people.mean(0);u,s,vt=np.linalg.svd(people-mean,full_matrices=False);keep=s>s[0]*.03;basis=vt[keep]*(s[keep]/np.sqrt(len(people)))[:,None];moves=np.tensordot(basis,head.moves,1);home=head.points+np.tensordot(mean,head.moves,1)
    names=[k for k in marks if k in ids];goal=np.array([marks[k] for k in names],float);sides=[(k,v) for k,v in marks.items() if k.startswith('side')];tall=marks['chin'][1]-(marks['eyeIL'][1]+marks['eyeIR'][1])/2;unit=tall/100
    rim=np.array([i for i in range(len(home)) if i<1000 and home[i,1]>-3 and home[i,2]>home[ids['chin'],2]-1.2]);x=np.zeros(6+len(basis));trust=np.array([SURE.get(k.rstrip('LR'),1.) for k in names])[:,None];x[3]=tall/(home[ids['eyeIL'],2]-home[ids['chin'],2]);x[4:6]=(np.array(marks['eyeIL'])+marks['eyeIR'])/2
    centre=(home[ids['eyeIL']]+home[ids['eyeIR']])/2
    def place(x):
        v=(home+np.tensordot(x[6:],moves,1)-centre)@turn(*x[:3]).T;return np.c_[x[4]-v[:,0]*x[3],x[5]-v[:,2]*x[3]]
    def edge(q):
        out=[]
        for k,(sx,sy) in sides:
            near=rim[np.abs(q[rim,1]-sy)<tall*.07];out.append(near[np.argmin(q[near,0]) if sx<x[4] else np.argmax(q[near,0])])
        return out
    def miss(x,rims):
        q=place(x);return np.concatenate([((q[[ids[k] for k in names]]-goal)*trust/unit/3).ravel(),[(q[i,0]-v[0])/unit/4 for i,(k,v) in zip(rims,sides)],x[6:]*weight,x[:3]*np.array([3.,9.,9.])])
    for _ in range(steps):
        rims=edge(place(x));r=miss(x,rims);J=np.empty((len(r),len(x)))
        for j in range(len(x)):
            e=np.zeros(len(x));e[j]=1e-3 if j<3 else 1e-2;J[:,j]=(miss(x+e,rims)-r)/e[j]
        x=x+.7*np.linalg.solve(J.T@J+1e-6*np.eye(len(x)),-J.T@r)
    q=place(x);off=np.linalg.norm(q[[ids[k] for k in names]]-goal,axis=1)/unit
    return mean+x[6:]@basis,x,dict(zip(names,off.round(1))),float(np.sqrt((x[6:]**2).mean()))
def fitted(who,race):
    """One person's face as the shared cast writes it: the sliders on top of those of their race."""
    from .portraits import MARKS
    sex,_,marks=MARKS[who];races,people=population();numbers=fit(Head(),marks,people[sex],.6)[0]
    plain=next(r for r in races.values() if r['name']==race)[sex];own=(numbers-np.concatenate([plain[b'FGGS'],plain[b'FGGA']])).round(4).tolist()
    return dict(Even=own[:EVEN],Uneven=own[EVEN:])
_ids=None
def points(head):
    global _ids
    if _ids is None:
        # Read off a front view of the unshaped head, 1000 points high; the other side is its mirror.
        p=head.points;scale=800/np.ptp(p[:,2]);mid=(p[:,2].max()+p[:,2].min())/2;c=p.mean(0);front=p[:,1]>2;seen={'eyeOL':(393,382),'eyeIL':(464,390),'alaL':(456,474),'mouthL':(437,556),'lipT':(500,526)};out={k:v for k,v in SPOTS.items() if v is not None}
        for k,(x,y) in seen.items():
            d=np.hypot(500-(p[:,0]-c[0])*scale-x,500-(p[:,2]-mid)*scale-y)+~front*1e4;near=np.where(d<d.min()+4)[0];out[k]=int(near[np.argmax(p[near,1])])
        for k in [k for k in out if k.endswith('L')]:out[k[:-1]+'R']=int(np.argmin(np.linalg.norm(p-p[out[k]]*[-1,1,1],axis=1)))
        _ids=out
    return _ids
