"""A small, fast writer for static FNV meshes: NIF 20.2.0.7, user 11, stream 34.

The constant part of the Havok body comes from PyFFI once, so its layout is not
guessed here. Everything else is written straight from arrays.
"""
import io,os,struct,subprocess,time
from dataclasses import dataclass
from functools import lru_cache
import numpy as np
P=struct.pack
HAVOK=1/6.9991
VERSION=0x14020007

@dataclass
class Skin:
    diffuse:str
    normal:str=''
    alpha:int=-1        # alpha test threshold, or -1
    blend:bool=False
    glow:tuple=(0,0,0)
    gloss:float=10.
    shine:float=.0
    colours:bool=True
    light:str=''        # what shines, when it is not the whole picture

@dataclass
class Mesh:
    skin:Skin
    v:np.ndarray
    n:np.ndarray
    uv:np.ndarray
    c:np.ndarray|None
    t:np.ndarray

def unit(v):return v/np.maximum(np.linalg.norm(v,axis=1,keepdims=True),1e-7)

def split(mesh,limit=60000):
    """Vertex counts are 16 bit. Cut large meshes along their triangle order."""
    if len(mesh.v)<=limit and len(mesh.t)<=limit:yield mesh;return
    for i in range(0,len(mesh.t),limit//3):
        t=mesh.t[i:i+limit//3];keep,back=np.unique(t,return_inverse=True)
        yield Mesh(mesh.skin,mesh.v[keep],mesh.n[keep],mesh.uv[keep],None if mesh.c is None else mesh.c[keep],back.reshape(-1,3))

def tangents(m):
    a,b,c=(m.v[m.t[:,i]] for i in range(3));p,q,r=(m.uv[m.t[:,i]] for i in range(3))
    e,f=b-a,c-a;s,u=q-p,r-p
    k=s[:,0]*u[:,1]-u[:,0]*s[:,1];k=np.where(np.abs(k)<1e-9,1e-9,k)[:,None]
    along=(e*u[:,1:2]-f*s[:,1:2])/k;across=(f*s[:,0:1]-e*u[:,0:1])/k
    out=[]
    for d in (along,across):
        d=unit(d);acc=np.zeros_like(m.v)
        for i in range(3):np.add.at(acc,m.t[:,i],d)
        acc-=m.n*(acc*m.n).sum(1,keepdims=True);bad=np.linalg.norm(acc,axis=1)<1e-5
        if bad.any():
            side=np.cross(m.n[bad],[0.,0,1]);flat=np.linalg.norm(side,axis=1)<1e-3;side[flat]=(1,0,0);acc[bad]=side
        out.append(unit(acc).astype('<f4'))
    return out

def shape_data(m):
    lo,hi=m.v.min(0),m.v.max(0);mid=(lo+hi)/2;t,b=tangents(m)
    raw=P('<iHBBB',0,len(m.v),0,0,1)+m.v.astype('<f4').tobytes()+P('<HB',0x1001,1)+m.n.astype('<f4').tobytes()
    # The game keeps the way down the picture first, then the way across it.
    raw+=b.tobytes()+t.tobytes()+P('<4f',*mid,float(np.linalg.norm(m.v-mid,axis=1).max()))
    raw+=P('<B',m.c is not None)+(m.c.astype('<f4').tobytes() if m.c is not None else b'')+m.uv.astype('<f4').tobytes()
    return raw+P('<HiHIB',0,-1,len(m.t),len(m.t)*3,1)+m.t.astype('<u2').tobytes()+P('<H',0)

@lru_cache(None)
def body():
    """Fixed fields of a static body and its collision object, from PyFFI."""
    time.clock=time.perf_counter
    from pyffi.formats.nif import NifFormat as N
    d=N.Data(version=VERSION,user_version=11,user_version_2=34);d.header.endian_type=1
    root=N.BSFadeNode();root.scale=1;root.rotation.set_identity();d.roots=[root]
    o=N.bhkCollisionObject();root.collision_object=o;o.target=root;o.flags=1
    b=N.bhkRigidBody();o.body=b
    b.havok_col_filter.layer=1;b.havok_col_filter_copy.layer=1;b.collision_response=1;b.collision_response_2=1
    b.process_contact_callback_delay=0xffff;b.process_contact_callback_delay_2=0xffff
    b.linear_damping=.1;b.angular_damping=.05;b.friction=.5;b.restitution=.4;b.max_linear_velocity=104.4;b.max_angular_velocity=31.57
    b.penetration_depth=.15;b.motion_system=7;b.deactivator_type=1;b.solver_deactivation=1;b.quality_type=1
    stream=io.BytesIO();d.write(stream);raw=stream.getvalue()
    types=[bytes(x).decode() for x in d.header.block_types];index=list(d.header.block_type_index);sizes=list(d.header.block_size)
    end=len(raw)-8;blocks={}
    for i in range(len(sizes)-1,-1,-1):blocks[types[index[i]]]=raw[end-sizes[i]:end];end-=sizes[i]
    return blocks

def mopp(v,t):
    """Ask PyFFI's mopper for the bounding tree. Input and output are Havok units."""
    import pyffi
    tool=os.path.join(os.path.dirname(pyffi.__file__),'utils','mopper.exe')
    lines=[str(len(v))]+['%.6f %.6f %.6f'%tuple(p) for p in v]+['',str(len(t))]+['%d %d %d'%tuple(p) for p in t]+['','0','']
    out=subprocess.run([tool,'--'],input='\n'.join(lines).encode(),capture_output=True,timeout=120).stdout
    try:
        words=out[out.index(b'-' if out.lstrip()[:1]==b'-' else out.split()[0]):].split()
        origin=[float(w) for w in words[:3]];scale=float(words[3]);size=int(words[4])
        code=bytes(int(w) for w in words[5:5+size]);count=int(words[5+size]);welding=[int(w) for w in words[6+size:6+size+count]]
    except (ValueError,IndexError) as e:raise RuntimeError('mopper failed: '+repr(out[:200])) from e
    if len(code)!=size or len(welding)!=len(t):raise RuntimeError('mopper stopped early')
    return origin,scale,code,welding

def weld(v,t,step=.5):
    """Join corners and drop slivers, which the collision compiler refuses."""
    grid=np.rint(v/step).astype('i8');_,first,back=np.unique(grid,axis=0,return_index=True,return_inverse=True);back=back.reshape(-1)
    v=v[first];t=back[t];ok=(t[:,0]!=t[:,1])&(t[:,1]!=t[:,2])&(t[:,2]!=t[:,0]);t=t[ok]
    area=np.linalg.norm(np.cross(v[t[:,1]]-v[t[:,0]],v[t[:,2]]-v[t[:,0]]),axis=1);t=t[area>2]
    if len(t):t=t[np.unique(np.sort(t,axis=1),axis=0,return_index=True)[1]]
    keep,back=np.unique(t,return_inverse=True)
    return v[keep],back.reshape(-1,3)

def collision(v,t,material=0):
    """Blocks for a fixed triangle body, bottom first, or nothing when no triangle is left."""
    v,t=weld(np.asarray(v,'f8'),np.asarray(t))
    if not 0<len(t)<65000 or len(v)>65000:return None if not len(t) else False
    h=v*HAVOK;origin,scale,code,welding=mopp(h,t)
    tri=np.empty(len(t),dtype=[('t','<u2',3),('w','<u2')]);tri['t']=t;tri['w']=welding
    data=P('<I',len(t))+tri.tobytes()+P('<IB',len(v),0)+h.astype('<f4').tobytes()+P('<HBBHII',1,1,0,0,len(v),material)
    return data,(origin,scale,code,material)

class File:
    def __init__(self):self.blocks=[];self.strings=[]
    def text(self,s):
        if s not in self.strings:self.strings.append(s)
        return self.strings.index(s)
    def add(self,kind,raw):self.blocks.append((kind,bytes(raw)));return len(self.blocks)-1
    def bytes(self):
        kinds=list(dict.fromkeys(k for k,_ in self.blocks));out=bytearray(b'Gamebryo File Format, Version 20.2.0.7\n')
        out+=P('<IBIII',VERSION,1,11,len(self.blocks),34)
        for s in (b'Filthy Casuals',b'',b''):out+=P('<B',len(s)+1)+s+b'\0'
        out+=P('<H',len(kinds))+b''.join(P('<I',len(k))+k.encode() for k in kinds)
        out+=b''.join(P('<H',kinds.index(k)) for k,_ in self.blocks)+b''.join(P('<I',len(r)) for _,r in self.blocks)
        out+=P('<II',len(self.strings),max([len(s) for s in self.strings]+[0]))+b''.join(P('<I',len(s))+s.encode('cp1252') for s in self.strings)+P('<I',0)
        return bytes(out+b''.join(r for _,r in self.blocks)+P('<Ii',1,0))

def shapes(f,name,meshes,shine,hidden=()):
    """Writes meshes into a file and gives their numbers there. ``shine`` keeps the sets of pictures that are written already."""
    children=[];pieces=[p for m in meshes if len(m.t) for p in split(m)]
    for i,m in enumerate(pieces):
        s=m.skin;key=repr(s)
        if key not in shine:
            textures=[s.diffuse,s.normal,(s.light or s.diffuse) if any(s.glow) else '','','','']
            shine[key]=f.add('BSShaderTextureSet',P('<I',6)+b''.join(P('<I',len(x))+x.encode('cp1252') for x in textures))
        # Shapes may share textures, but the game keeps what it has to draw on the shader property: of two shapes that
        # share one property, it draws one.
        flags=0x82000000|(1 if s.shine else 0);more=1|(0x20 if s.colours else 0)|(8 if s.blend and s.colours else 0)
        look=f.add('BSShaderPPLightingProperty',P('<iIi',-1,0,-1)+P('<HIIIfIififf',1,1,flags,more,1.,3,shine[key],0.,0,4.,1.))
        stuff=f.add('NiMaterialProperty',P('<iIi',-1,0,-1)+P('<3f3f3f',*([s.shine]*3),*s.glow,s.gloss,1.,1.))
        props=[stuff,look]
        if s.blend:props.append(f.add('NiAlphaProperty',P('<iIiHB',-1,0,-1,4845,max(0,s.alpha))))
        elif s.alpha>=0:props.append(f.add('NiAlphaProperty',P('<iIiHB',-1,0,-1,4844,s.alpha)))
        data=f.add('NiTriShapeData',shape_data(m))
        label=f'{name}:{i}'
        head=P('<iIiHH',f.text(label),0,-1,15 if label in hidden else 14,8)+P('<12ff',0,0,0,1,0,0,0,1,0,0,0,1,1)+P('<I',len(props))+b''.join(P('<i',p) for p in props)+P('<i',-1)
        children.append(f.add('NiTriShape',head+P('<iiIiB',data,-1,0,-1,0)))
    return children

def static(name,meshes,solid=None,material=0,seats=(),nodes=(),hidden=()):
    """One still model. ``solid`` is (vertices, triangles) of what stops people and cars.

    ``nodes``: (name, place, meshes) for parts that a script turns or hides, and for places that a script asks for.
    ``hidden``: shape names initially flagged APP_CULLED, for interchangeable parts.
    """
    f=File();f.blocks.append(None);shine={};children=shapes(f,name,meshes,shine,hidden)
    for title,at,parts in nodes:
        held=shapes(f,title,parts,shine,hidden)
        children.append(f.add('NiNode',P('<iIiHH',f.text(title),0,-1,14,8)+P('<12ff',*at,1,0,0,0,1,0,0,0,1,1)+P('<IiI',0,-1,len(held))+b''.join(P('<i',x) for x in held)+P('<I',0)))
    if not children:raise ValueError(name+' has nothing to draw')
    if set(hidden).difference(f.strings):raise ValueError(name+' has an unknown hidden part')
    hit=-1
    if solid is not None and len(solid[1]):
        made=collision(*solid,material)
        if made:
            data,(origin,scale,code,stuff)=made;one=f.add('hkPackedNiTriStripsData',data)
            two=f.add('bhkPackedNiTriStripsShape',P('<IIfI3fff3ffi',0,0,.1,0,1,1,1,0,.1,1,1,1,0,one))
            three=f.add('bhkMoppBvTreeShape',P('<iI',two,stuff)+bytes(8)+P('<f',1.)+P('<I3ff',len(code),*origin,scale)+code)
            fixed=bytearray(body()['bhkRigidBody']);fixed[:4]=P('<i',three);four=f.add('bhkRigidBody',fixed)
            hit=f.add('bhkCollisionObject',P('<iHi',0,1,four))
    root=P('<i',f.text(name));extra=[]
    if hit>=0:extra=[f.add('BSXFlags',P('<iI',f.text('BSX'),2))]
    # Where to stand to sit down on it: place, way (thousandths of a turn's angle) and which side that is.
    if seats:extra.append(f.add('BSFurnitureMarker',P('<iI',f.text('FRN'),len(seats))+b''.join(P('<3fHBB',*at,way,side,side) for at,way,side in seats)))
    root+=P('<I',len(extra))+b''.join(P('<i',x) for x in extra)+P('<iHH',-1,14,8)+P('<12ff',0,0,0,1,0,0,0,1,0,0,0,1,1)+P('<Ii',0,hit)
    f.blocks[0]=('BSFadeNode',root+P('<I',len(children))+b''.join(P('<i',x) for x in children)+P('<I',0))
    return f.bytes()

def check(raw):
    """Read a mesh back with PyFFI and write it again: every byte must survive."""
    time.clock=time.perf_counter
    from pyffi.formats.nif import NifFormat as N
    d=N.Data();d.read(io.BytesIO(raw));out=io.BytesIO();d.write(out);return d,out.getvalue()
