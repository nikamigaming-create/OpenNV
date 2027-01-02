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
PLACE=52                                             # where a body's own place is written
LAYER,LAYER_AGAIN,MOTION=4,36,212                    # and what it meets, and how it moves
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

@dataclass(frozen=True)
class Found:
    """How a shape looks that was read from a file: (kind, name, bytes after the name, the set of pictures or nothing) of each property."""
    props:tuple
    @property
    def blend(self):return any(kind=='NiAlphaProperty' and raw[ALPHA]&1 for kind,_,raw,_ in self.props)
ALPHA,PICTURES=8,30                                  # where, after the name, the alpha has its flags and the shader its pictures

@dataclass
class Mesh:
    skin:Skin
    v:np.ndarray
    n:np.ndarray
    uv:np.ndarray
    c:np.ndarray|None
    t:np.ndarray
    ways:tuple|None=None # down and across the picture at each point, or worked out when it is written

def unit(v):return v/np.maximum(np.linalg.norm(v,axis=1,keepdims=True),1e-7)

def split(mesh,limit=60000):
    """Vertex counts are 16 bit. Cut large meshes along their triangle order."""
    if len(mesh.v)<=limit and len(mesh.t)<=limit:yield mesh;return
    for i in range(0,len(mesh.t),limit//3):
        t=mesh.t[i:i+limit//3];keep,back=np.unique(t,return_inverse=True)
        yield Mesh(mesh.skin,mesh.v[keep],mesh.n[keep],mesh.uv[keep],None if mesh.c is None else mesh.c[keep],back.reshape(-1,3),mesh.ways and tuple(w[keep] for w in mesh.ways))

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
    lo,hi=m.v.min(0),m.v.max(0);mid=(lo+hi)/2;down,across=m.ways or tangents(m)[::-1]
    raw=P('<iHBBB',0,len(m.v),0,0,1)+m.v.astype('<f4').tobytes()+P('<HB',0x1001,1)+m.n.astype('<f4').tobytes()
    # The game keeps the way down the picture first, then the way across it.
    raw+=down.astype('<f4').tobytes()+across.astype('<f4').tobytes()+P('<4f',*mid,float(np.linalg.norm(m.v-mid,axis=1).max()))
    raw+=P('<B',m.c is not None)+(m.c.astype('<f4').tobytes() if m.c is not None else b'')+m.uv.astype('<f4').tobytes()
    return raw+P('<HiHIB',0,-1,len(m.t),len(m.t)*3,1)+m.t.astype('<u2').tobytes()+P('<H',0)

STILL=dict(layer=1,motion=7,deactivator=1,solver=1,quality=1)
MOVED=dict(layer=2,motion=6,deactivator=2,solver=2,quality=2)   # what an animation moves about, such as a door

@lru_cache(None)
def body(kind='STILL'):
    """Fixed fields of a body and its collision object, from PyFFI."""
    time.clock=time.perf_counter
    from pyffi.formats.nif import NifFormat as N
    d=N.Data(version=VERSION,user_version=11,user_version_2=34);d.header.endian_type=1
    root=N.BSFadeNode();root.scale=1;root.rotation.set_identity();d.roots=[root]
    o=N.bhkCollisionObject();root.collision_object=o;o.target=root;o.flags=1
    b=N.bhkRigidBody();o.body=b
    as_=globals()[kind];b.havok_col_filter.layer=as_['layer'];b.havok_col_filter_copy.layer=as_['layer'];b.collision_response=1;b.collision_response_2=1
    b.process_contact_callback_delay=0xffff;b.process_contact_callback_delay_2=0xffff
    b.linear_damping=.1;b.angular_damping=.05;b.friction=.5;b.restitution=.4;b.max_linear_velocity=104.4;b.max_angular_velocity=31.57
    b.penetration_depth=.15;b.motion_system=as_['motion'];b.deactivator_type=as_['deactivator'];b.solver_deactivation=as_['solver'];b.quality_type=as_['quality']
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
    for again in (True,True,False):                      # a build that is paused for a while runs out of time through no fault of its own
        try:out=subprocess.run([tool,'--'],input='\n'.join(lines).encode(),capture_output=True,timeout=120).stdout;break
        except subprocess.TimeoutExpired:
            if not again:raise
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
    return body_of(*weld(np.asarray(v,'f8'),np.asarray(t)),material)

def body_of(v,t,material=0,layer=STILL['layer']):
    """The same for corners that are joined already, which then stay where they are. ``material``: one for all, or rows of
    how many corners are of which. ``layer``: what the body meets."""
    if not 0<len(t)<65000 or len(v)>65000:return None if not len(t) else False
    h=v*HAVOK;origin,scale,code,welding=mopp(h,t);rows=[(len(v),material)] if isinstance(material,int) else material
    tri=np.empty(len(t),dtype=[('t','<u2',3),('w','<u2')]);tri['t']=t;tri['w']=welding
    data=P('<I',len(t))+tri.tobytes()+P('<IB',len(v),0)+h.astype('<f4').tobytes()+P('<H',len(rows))+b''.join(P('<BBHII',layer,0,0,*row) for row in rows)
    return data,(origin,scale,code,rows[0][1],layer)

class File:
    def __init__(self):self.blocks=[];self.strings=[]
    def text(self,s):
        if s not in self.strings:self.strings.append(s)
        return self.strings.index(s)
    def add(self,kind,raw):self.blocks.append((kind,bytes(raw)));return len(self.blocks)-1
    def found(self,kind,name,raw,pictures):
        """A property of another file, as it was there."""
        if pictures is not None:raw=raw[:PICTURES]+P('<i',self.add('BSShaderTextureSet',pictures))+raw[PICTURES+4:]
        return self.add(kind,P('<i',self.text(name) if name else -1)+raw)
    def bytes(self):
        kinds=list(dict.fromkeys(k for k,_ in self.blocks));out=bytearray(b'Gamebryo File Format, Version 20.2.0.7\n')
        out+=P('<IBIII',VERSION,1,11,len(self.blocks),34)
        for s in (b'Filthy Casuals',b'',b''):out+=P('<B',len(s)+1)+s+b'\0'
        out+=P('<H',len(kinds))+b''.join(P('<I',len(k))+k.encode() for k in kinds)
        out+=b''.join(P('<H',kinds.index(k)) for k,_ in self.blocks)+b''.join(P('<I',len(r)) for _,r in self.blocks)
        out+=P('<II',len(self.strings),max([len(s) for s in self.strings]+[0]))+b''.join(P('<I',len(s))+s.encode('cp1252') for s in self.strings)+P('<I',0)
        return bytes(out+b''.join(r for _,r in self.blocks)+P('<Ii',1,0))

def dressed(f,s,shine):
    """The blocks that say how a shape looks. ``shine`` holds the sets of pictures that are written already."""
    key=repr(s)
    if key not in shine:
        textures=[s.diffuse,s.normal,s.diffuse if any(s.glow) else '','','','']
        shine[key]=f.add('BSShaderTextureSet',P('<I',6)+b''.join(P('<I',len(x))+x.encode('cp1252') for x in textures))
    # Shapes may share textures, but the game keeps what it has to draw on the shader property: of two shapes that
    # share one property, it draws one.
    # How much of a corner shows is no help: tried in the game with every mark that its own models have, it draws such a shape whole or not at all.
    flags=0x82000000|(1 if s.shine else 0);more=1|(0x20 if s.colours else 0)
    look=f.add('BSShaderPPLightingProperty',P('<iIi',-1,0,-1)+P('<HIIIfIififf',1,1,flags,more,1.,3,shine[key],0.,0,4.,1.))
    stuff=f.add('NiMaterialProperty',P('<iIi',-1,0,-1)+P('<3f3f3f',*([s.shine]*3),*s.glow,s.gloss,1.,1.))
    props=[stuff,look]
    if s.blend:props.append(f.add('NiAlphaProperty',P('<iIiHB',-1,0,-1,4845,max(0,s.alpha))))
    elif s.alpha>=0:props.append(f.add('NiAlphaProperty',P('<iIiHB',-1,0,-1,4844,s.alpha)))
    return props

def shapes(f,name,meshes):
    """The blocks of everything that is drawn. Answers the shapes among them."""
    children=[];shine={};pieces=[p for m in meshes if len(m.t) for p in split(m)]
    if not pieces:raise ValueError(name+' has nothing to draw')
    for i,m in enumerate(pieces):
        props=[f.found(*one) for one in m.skin.props] if isinstance(m.skin,Found) else dressed(f,m.skin,shine)
        data=f.add('NiTriShapeData',shape_data(m))
        head=P('<iIiHH',f.text(f'{name}:{i}'),0,-1,14,8)+STAND+P('<I',len(props))+b''.join(P('<i',p) for p in props)+P('<i',-1)
        children.append(f.add('NiTriShape',head+P('<iiIiB',data,-1,0,-1,0)))
    return children

STAND=P('<12ff',0,0,0,1,0,0,0,1,0,0,0,1,1)          # at the middle, not turned, in full size

def static(name,meshes,solid=None,material=0,seats=()):
    """One still model. ``solid`` is (vertices, triangles) of what stops people and cars."""
    return still(name,meshes,collision(*solid,material) if solid is not None and len(solid[1]) else None,seats)

def still(name,meshes,made=None,seats=(),more=()):
    """The same with a body that ``collision`` or ``body_of`` has made, and with ``more`` of them."""
    f=File();f.blocks.append(None);children=shapes(f,name,meshes)
    hit=held(f,made,0) if made else -1
    for one in more:
        node=len(f.blocks);f.blocks.append(None);children.append(node)
        f.blocks[node]=('NiNode',P('<iIiHH',f.text(f'{name}:{len(children)-1}'),0,-1,14,8)+STAND+P('<Ii',0,held(f,one,node))+P('<II',0,0))
    root=P('<i',f.text(name));extra=[]
    if made or more:extra=[f.add('BSXFlags',P('<iI',f.text('BSX'),2))]
    # Where to stand to sit down on it: place, way (thousandths of a turn's angle) and which side that is.
    if seats:extra.append(f.add('BSFurnitureMarker',P('<iI',f.text('FRN'),len(seats))+b''.join(P('<3fHBB',*at,way,side,side) for at,way,side in seats)))
    root+=P('<I',len(extra))+b''.join(P('<i',x) for x in extra)+P('<iHH',-1,14,8)+STAND+P('<Ii',0,hit)
    f.blocks[0]=('BSFadeNode',root+P('<I',len(children))+b''.join(P('<i',x) for x in children)+P('<I',0))
    return f.bytes()

def held(f,made,node):
    """The blocks of one fixed body that belongs to ``node``."""
    data,(origin,scale,code,stuff,layer)=made;one=f.add('hkPackedNiTriStripsData',data)
    two=f.add('bhkPackedNiTriStripsShape',P('<IIfI3fff3ffi',0,0,.1,0,1,1,1,0,.1,1,1,1,0,one))
    three=f.add('bhkMoppBvTreeShape',P('<iI',two,stuff)+bytes(8)+P('<f',1.)+P('<I3ff',len(code),*origin,scale)+code)
    fixed=bytearray(body()['bhkRigidBody']);fixed[:4]=P('<i',three);fixed[LAYER]=fixed[LAYER_AGAIN]=layer;four=f.add('bhkRigidBody',fixed)
    return f.add('bhkCollisionObject',P('<iHi',node,1,four))

@dataclass(frozen=True)
class Swing:
    """How a door opens: turned about its hinge in degrees, or pushed aside in units, and how long that takes."""
    turn:float=0.
    slide:tuple=(0.,0.,0.)
    seconds:float=1.

LINEAR,QUADRATIC,BY_AXES=1,2,4                       # kinds of keys
ONCE=2                                               # a movement that stops at its end
NEVER=P('<2f',3.4028235e38,-3.4028235e38)            # the times of a controller that its sequences set
UNSET=P('<8f',*[-3.4028235e38]*8)                    # a place and turn that only the keys give
ANIMATED=0x29                                        # collision that follows a node
LOOSE=0xb                                            # BSX: animated, with collision that can move
YIELDS='KFAccumRoot = \r\n'

def moved(swing,opening):
    """The keys of one way through a door's movement, slow at both ends."""
    a,b=(0,1) if opening else (1,0);end=swing.seconds;keys=lambda v:P('<II',2,QUADRATIC)+P('<4f',0,v*a,0,0)+P('<4f',end,v*b,0,0)
    turns=keys(0.)+keys(0.)+keys(float(np.radians(swing.turn)))
    steps=[(t,3*t*t-2*t*t*t) for t in np.linspace(0,1,9)]
    ways=P('<II',len(steps),LINEAR)+b''.join(P('<4f',t*end,*(c*(a+(b-a)*k) for c in swing.slide)) for t,k in steps) if any(swing.slide) else P('<I',0)
    return P('<II',1,BY_AXES)+turns+ways+P('<I',0)

def door(name,meshes,swing):
    """One door that opens and closes. It hangs at the middle of the model. A box round it stops people."""
    f=File();f.blocks.append(None);leaf='Door';title=f.text(name)
    manager,targets=1,2;f.blocks+=[None,None]
    children=shapes(f,name,meshes);names=[f'{name}:{i}' for i in range(len(children))]
    lo,hi=np.min([m.v.min(0) for m in meshes],0)*HAVOK,np.max([m.v.max(0) for m in meshes],0)*HAVOK;half=np.maximum((hi-lo)/2,.03);middle=(lo+hi)/2
    shape=f.add('bhkBoxShape',P('<If8x3ff',0,min(.1,float(half.min())/2),*half,float(half.min())))
    fixed=bytearray(body('MOVED')['bhkRigidBody']);fixed[:4]=P('<i',shape);fixed[PLACE:PLACE+12]=P('<3f',*middle);solid=f.add('bhkRigidBodyT',fixed)
    node=len(f.blocks)+2
    hit=f.add('bhkCollisionObject',P('<iHi',node,ANIMATED,solid))
    kept=f.add('NiStringExtraData',P('<ii',f.text('UPB'),f.text('Unyielding = 1\r\n'+YIELDS)))
    assert f.add('NiNode',P('<iIi',f.text(leaf),1,kept)+P('<iHH',-1,14,8)+STAND+P('<Ii',0,hit)+P('<I',len(children))+b''.join(P('<i',c) for c in children)+P('<I',0))==node
    ways=[]
    for said,opening in (('Open',True),('Close',False)):
        keys=f.add('NiTransformData',moved(swing,opening));move=f.add('NiTransformInterpolator',UNSET+P('<i',keys))
        marks=f.add('NiTextKeyExtraData',P('<iI',-1,2)+P('<fi',0,f.text('start'))+P('<fi',swing.seconds,f.text('end')))
        link=P('<iiB5i',move,targets,0,f.text(leaf),-1,f.text('NiTransformController'),-1,-1)
        ways.append(f.add('NiControllerSequence',P('<iII',f.text(said),1,1)+link+P('<fiIfffii',1.,marks,ONCE,1.,0.,swing.seconds,manager,title)+P('<H',0)))
    held=[(leaf,node),*zip(names,children)];known=f.add('NiDefaultAVObjectPalette',P('<iI',0,len(held))+b''.join(P('<I',len(n))+n.encode()+P('<i',i) for n,i in held))
    f.blocks[manager]=('NiControllerManager',P('<iHff',targets,0x4c,1.,0.)+NEVER+P('<iBI',0,0,2)+b''.join(P('<i',w) for w in ways)+P('<i',known))
    f.blocks[targets]=('NiMultiTargetTransformController',P('<iHff',-1,0x6c,1.,0.)+NEVER+P('<iHi',0,1,node))
    extra=[f.add('BSXFlags',P('<iI',f.text('BSX'),LOOSE)),f.add('NiStringExtraData',P('<ii',f.text('UPB'),f.text(YIELDS)))]
    f.blocks[0]=('BSFadeNode',P('<iI',title,len(extra))+b''.join(P('<i',x) for x in extra)+P('<iHH',manager,14,8)+STAND+P('<Ii',0,-1)+P('<IiI',1,node,0))
    return f.bytes()

@dataclass
class Still:
    """What stands in a file of a still model: its shapes, and by layer its bodies as (corners, triangles, rows of how many corners are of which material)."""
    meshes:list
    bodies:dict

def blocks_of(raw):
    """(kind, bytes) of every block of a file, and the strings beside them."""
    at=raw.index(b'\n')+1;many,=struct.unpack_from('<I',raw,at+9);at+=17
    for _ in range(3):at+=1+raw[at]
    def word(at):long,=struct.unpack_from('<I',raw,at);return raw[at+4:at+4+long].decode('cp1252'),at+4+long
    count,=struct.unpack_from('<H',raw,at);at+=2;kinds=[];strings=[]
    for _ in range(count):one,at=word(at);kinds.append(one)
    which=struct.unpack_from(f'<{many}H',raw,at);sizes=struct.unpack_from(f'<{many}I',raw,at+2*many);at+=6*many
    count,=struct.unpack_from('<I',raw,at);at+=8
    for _ in range(count):one,at=word(at);strings.append(one)
    at+=4+4*struct.unpack_from('<I',raw,at)[0];out=[]
    for kind,size in zip(which,sizes):out.append((kinds[kind&0x7fff],raw[at:at+size]));at+=size
    return out,strings

SHAPES={'NiTriShape','NiTriStrips'}
LOOKS={'BSShaderPPLightingProperty','NiMaterialProperty','NiAlphaProperty','NiStencilProperty'}
BODY={'bhkCollisionObject':6,'bhkRigidBody':0,'bhkMoppBvTreeShape':0,'bhkPackedNiTriStripsShape':52,'hkPackedNiTriStripsData':None}    # where each leads to the next
PLACED='bhkRigidBodyT'                               # a body with a place of its own in the model
STANDS={'BSFadeNode','NiNode','NiTriShapeData','NiTriStripsData','BSShaderTextureSet','BSXFlags','NiStringExtraData',*SHAPES,*LOOKS,*BODY,PLACED}

def drawn(raw):
    """How many shapes of a model the game draws, one by one."""
    return sum(kind in SHAPES and not Node(row).hidden for kind,row in blocks_of(raw)[0])

def read(raw):
    """A still model of ours or of the game. Answers nothing if more is in it than shapes and one body of triangles that never moves."""
    blocks,strings=blocks_of(raw);kinds=[kind for kind,_ in blocks]
    if not set(kinds)<=STANDS or kinds[0]!='BSFadeNode':return None
    meshes=[];bodies={}
    def walk(at,turn,place):
        kind,row=blocks[at];node=Node(row);turn,place=node.turn*node.scale@turn,node.place@turn+place
        if node.hidden:return True
        if kind in SHAPES:
            mesh=_mesh(blocks,strings,row,node,turn,place)
            if mesh:meshes.append(mesh)
            return mesh is not None
        if node.props:return False
        if node.body>=0:
            solid=_solid(blocks,node.body)
            if not solid:return False
            layer,corners,*rest=solid;bodies.setdefault(layer,[]).append((corners@turn+place,*rest))
        return all(walk(child,turn,place) for child in struct.unpack_from(f'<{struct.unpack_from("<I",row,node.end)[0]}i',row,node.end+4) if child>=0)
    return Still(meshes,{layer:one_body(rows) for layer,rows in bodies.items()}) if walk(0,np.eye(3),np.zeros(3)) and meshes else None

def one_body(bodies):
    """Several bodies as one, in which the corners of a kind lie together."""
    parts={}
    for corners,triangles,materials in bodies:
        first=0
        for many,material in materials:
            mine=triangles[(triangles[:,0]>=first)&(triangles[:,0]<first+many)];parts.setdefault(material,[]).append((corners[first:first+many],mine-first));first+=many
    rows=[row for _,rows in sorted(parts.items()) for row in rows];start=np.cumsum([0]+[len(corners) for corners,_ in rows])
    return np.concatenate([corners for corners,_ in rows]),np.concatenate([t+n for (_,t),n in zip(rows,start)]),tuple((sum(len(corners) for corners,_ in rows),material) for material,rows in sorted(parts.items()))

class Node:
    """The head that every block with a place in the model has."""
    def __init__(self,row):
        many,=struct.unpack_from('<I',row,4);at=8+4*many;controller,flags,_=struct.unpack_from('<iHH',row,at);at+=8
        self.hidden=bool(flags&1);self.place=np.array(struct.unpack_from('<3f',row,at));self.turn=np.array(struct.unpack_from('<9f',row,at+12)).reshape(3,3).T;self.scale,many=struct.unpack_from('<fI',row,at+48)
        self.props=struct.unpack_from(f'<{many}i',row,at+56);self.body,=struct.unpack_from('<i',row,at+56+4*many);self.end=at+60+4*many

def _solid(blocks,at):
    """The body of a model, if it stands still and is made of triangles."""
    chain=[];placed=False
    for kind,leads in BODY.items():
        found,row=blocks[at];placed|=found==PLACED
        if found!=kind and (found,kind)!=(PLACED,'bhkRigidBody'):return None
        chain.append(row);at=struct.unpack_from('<i',row,leads)[0] if leads is not None else -1
    fixed=chain[1];row=chain[-1];layer=fixed[LAYER]
    if fixed[MOTION]!=STILL['motion']:return None
    many,=struct.unpack_from('<I',row);rows=np.frombuffer(row,np.dtype([('t','<u2',3),('w','<u2')]),many,4);at=4+8*many
    count,=struct.unpack_from('<I',row,at);corners=np.frombuffer(row,'<f4',3*count,at+5).reshape(-1,3);at+=5+12*count
    parts=[struct.unpack_from('<BBHII',row,at+2+12*n) for n in range(struct.unpack_from('<H',row,at)[0])]
    if placed:x,y,z,_,*q=struct.unpack_from('<8f',fixed,PLACE);corners=corners@spun(*q)+(x,y,z)
    return (layer,corners/HAVOK,rows['t'].astype('i4'),tuple((n,material) for *_,n,material in parts)) if {part[0] for part in parts}=={layer} else None

def spun(x,y,z,w):
    """The turn that a quaternion stands for, for points in rows."""
    return np.array([[1-2*(y*y+z*z),2*(x*y+z*w),2*(x*z-y*w)],[2*(x*y-z*w),1-2*(x*x+z*z),2*(y*z+x*w)],[2*(x*z+y*w),2*(y*z-x*w),1-2*(x*x+y*y)]])

def _mesh(blocks,strings,row,node,turn,place):
    """One drawn shape where it is in the model. Answers nothing if it is not lit like the others."""
    props=[]
    for at in node.props:
        kind,raw=blocks[at]
        if kind not in LOOKS:return None
        name,=struct.unpack_from('<i',raw);raw=raw[4:];pictures=None
        if kind=='BSShaderPPLightingProperty':pictures=blocks[struct.unpack_from('<i',raw,PICTURES)[0]][1];raw=raw[:PICTURES]+bytes(4)+raw[PICTURES+4:]
        props.append((kind,strings[name] if name>=0 else '',raw,pictures))
    data,skin=struct.unpack_from('<2i',row,node.end);kind,raw=blocks[data];n,=struct.unpack_from('<H',raw,4);sets,wound=struct.unpack_from('<HB',raw,9+12*n)
    if skin>=0 or not wound or sets&0xf001!=0x1001 or 'BSShaderPPLightingProperty' not in {prop[0] for prop in props}:return None
    along=lambda rows:rows if (turn==np.eye(3)).all() else unit(rows@turn)
    at=9
    def take(wide):nonlocal at;rows=np.frombuffer(raw,'<f4',n*wide,at).reshape(n,wide);at+=4*n*wide;return rows
    v=take(3);at+=3;normals=take(3);ways=take(3),take(3);at+=16;coloured=raw[at];at+=1;colours=take(4) if coloured else None;uv=take(2);at+=6
    if kind=='NiTriShapeData':many,=struct.unpack_from('<H',raw,at);t=np.frombuffer(raw,'<u2',3*many,at+7).reshape(-1,3).astype('i4')
    else:t=unwound(raw,at+2)
    return Mesh(Found(tuple(props)),v@turn+place,along(normals),uv,colours,t,tuple(along(way) for way in ways))

def unwound(raw,at):
    """The triangles of strips, in which every other one is wound the other way."""
    many,=struct.unpack_from('<H',raw,at);lengths=struct.unpack_from(f'<{many}H',raw,at+2);at+=3+2*many;out=[]
    for long in lengths:
        strip=np.frombuffer(raw,'<u2',long,at).astype('i4');at+=2*long;t=np.stack((strip[:-2],strip[1:-1],strip[2:]),1);t[1::2]=t[1::2,[1,0,2]]
        out.append(t[(t[:,0]!=t[:,1])&(t[:,1]!=t[:,2])&(t[:,2]!=t[:,0])])
    return np.concatenate(out)

def check(raw):
    """Read a mesh back with PyFFI and write it again: every byte must survive."""
    time.clock=time.perf_counter
    from pyffi.formats.nif import NifFormat as N
    d=N.Data();d.read(io.BytesIO(raw));out=io.BytesIO();d.write(out);return d,out.getvalue()
