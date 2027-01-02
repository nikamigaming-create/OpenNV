"""A person's own desk: the furniture that was painted into their picture in the old game, and them sitting at it.

The model is the one OpenNV made (through core.py). Its wood, leather and small colours are painted here from nothing.
"""
import io,json,struct
import numpy as np
from PIL import Image
from . import core
from .nif import Mesh,Skin,static,P
M=70.
# Which way they look, in the old game's six directions, and how far behind their spot the chair is, in metres.
DESKS={'gizmo':dict(asset='gizmo_desk',faces=2,back=.45,title="Gizmo's Desk")}
HOME='FCWorlds\\people\\'
SIDE=512


def cloud(seed,wide,tall):
    """Soft random clouds that repeat at the edges."""
    f=np.fft.fftfreq(SIDE)[:,None]*tall,np.fft.fftfreq(SIDE)[None]*wide
    a=np.fft.ifft2(np.fft.fft2(np.random.default_rng(seed).normal(size=(SIDE,SIDE)))*np.exp(-2*np.pi**2*(f[0]**2+f[1]**2))).real
    return (a-a.mean())/a.std()


def picture(kind):
    """Colour and height of a square metre."""
    if kind=='wood':
        y=np.arange(SIDE)[:,None]/SIDE
        bend=cloud(1,90,26)
        ring=np.sin(2*np.pi*(y*9+bend*.45))
        fine=cloud(2,60,.8)
        pore=np.clip(cloud(3,16,.6)-1.2,0,2)
        h=.5*ring+.35*fine
        t=np.clip(.5+.2*h+.10*cloud(4,120,60),0,1)[...,None]
        return np.array([58,22,14])*(1-t)+np.array([142,68,42])*t-pore[...,None]*20,h*.25-pore*.8
    if kind=='leather':
        g=np.abs(cloud(5,3,3))**.6
        w=cloud(6,30,30)
        t=np.clip(.55+.16*w+.2*(g-.8),0,1)[...,None]
        return np.array([88,54,20])*(1-t)+np.array([176,122,54])*t,g*.8+w*.15
    n=cloud(7,1.2,1.2)*.4+cloud(8,18,18)*.6
    return np.repeat((226+8*n)[...,None],3,2),n*.1


def dds(a):
    """With every smaller size, so that it does not shimmer."""
    im=Image.fromarray(np.clip(a,0,255).astype('u1'))
    out=b''
    n=0
    while True:
        f=io.BytesIO()
        im.save(f,format='DDS',pixel_format='DXT5' if a.shape[2]==4 else 'DXT1')
        b=f.getvalue()
        out+=b if not n else b[128:]
        n+=1
        if im.width<=4:
            break
        im=im.resize((im.width//2,)*2,Image.BOX)
    h=bytearray(out)
    h[8:12]=P('<I',struct.unpack_from('<I',h,8)[0]|0x20000)
    h[28:32]=P('<I',n)
    h[108:112]=P('<I',0x401008)
    return bytes(h)


def paint(folder):
    folder.mkdir(parents=True,exist_ok=True)
    for kind,shine in (('wood',150),('leather',95),('plain',120)):
        c,h=picture(kind)
        gx,gy=((np.roll(h,-1,k)-np.roll(h,1,k))*1.6 for k in (1,0))
        n=np.dstack([-gx,-gy,np.ones_like(h)])
        n/=np.linalg.norm(n,axis=2,keepdims=True)
        (folder/f'desk_{kind}.dds').write_bytes(dds(c))
        (folder/f'desk_{kind}_n.dds').write_bytes(dds(np.dstack([n*127+128,np.full_like(h,shine)])))
# Picture, tint, shine and glow by the names OpenNV gave the materials.


LOOK={'wood_red':('wood',(1,1,1),.35),'wood_dark':('wood',(.62,.60,.62),.3),'leather':('leather',(1,1,1),.2),'leather_dark':('leather',(.42,.36,.34),.2),'brass':('plain',(.78,.56,.22),.9),
      'cloth_white':('plain',(.86,.82,.70),0),'olive':('plain',(.10,.42,.20),.5,(.05,.24,.10)),'black':('plain',(.07,.07,.08),.6),'steel':('plain',(.62,.64,.64),.8),'glass_green':('plain',(.16,.42,.26),.8)}


def load(raw):
    n,=struct.unpack_from('<I',raw,12)
    j=json.loads(raw[20:20+n])
    data=raw[28+n:]
    def get(i):
        a=j['accessors'][i]
        v=j['bufferViews'][a['bufferView']]
        t=np.dtype({5126:'<f4',5123:'<u2',5125:'<u4',5121:'u1'}[a['componentType']])
        k={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[a['type']]
        assert v.get('byteStride',t.itemsize*k)==t.itemsize*k
        b=np.frombuffer(data,t,a['count']*k,v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,k)
        return b/np.iinfo(t).max if a.get('normalized') else b
    for m in j['meshes']:
        for p in m['primitives']:
            yield j['materials'][p['material']]['name'],get(p['attributes']['POSITION']),get(p['attributes']['NORMAL']),get(p['attributes']['TEXCOORD_0']),get(p['attributes']['COLOR_0']),get(p['indices']).reshape(-1,3).astype(int)


def box(lo,hi):
    v=np.array([[(lo,hi)[a>>k&1][k] for k in range(3)] for a in range(8)],float)*M
    return v,np.array([[0,2,1],[1,2,3],[4,5,6],[5,7,6],[0,1,4],[1,5,4],[2,6,3],[3,6,7],[0,4,2],[2,4,6],[1,3,5],[3,7,5]])


def model(who):
    """The desk with its chair where the origin is, looking along +y, and where one sits down on it."""
    meshes=[]
    for name,p,n,uv,c,t in load(core.asset(DESKS[who]['asset'])):
        # a second foot of the lamp, left on the floor under the desk
        if name=='brass':
            t=t[p[t][:,:,1].max(1)>.24]
        kind,tint,shine,*glow=LOOK[name]
        turn=lambda a:np.c_[a[:,0],-a[:,2],a[:,1]]
        shade=(.5+.5*c[:,0:1])*(1+.35*c[:,1:2])
        col=np.c_[np.clip(shade*np.array(tint),0,1),np.ones(len(p))]
        meshes.append(Mesh(Skin(f'textures\\{HOME}desk_{kind}.dds',f'textures\\{HOME}desk_{kind}_n.dds',shine=shine,gloss=30.,glow=glow[0] if glow else (0,0,0)),turn(p)*M,turn(n),uv.astype(float),col,t))
    solid=[box(*b) for b in (((-1.04,.40,.76),(1.04,1.32,.83)),((-.98,.44,0),(-.45,1.28,.76)),((.45,.44,0),(.98,1.28,.76)),((-.45,1.2,.1),(.45,1.28,.76)),((-.38,-.42,0),(.38,-.30,1.36)))]
    at=0
    V=[]
    T=[]
    for v,t in solid:
        V.append(v)
        T.append(t+at)
        at+=len(v)
    # Sitting down from the left or the right, as at the game's own office chairs.
    seats=[((-51.,-1.,0.),1570,11),((51.,-1.,0.),4712,12)]
    return static('GizmoDesk',meshes,(np.concatenate(V),np.concatenate(T)),seats=seats),meshes


def furnish(folk, who, town, spot, folder, home):
    """The desk, its lamplight and the order to sit there, as records. Gives where the person starts and which way they look."""
    import math
    from ..crosscountry import records as R
    from ..crosscountry.records import sub,rec,ref
    from .source import TURN
    from .target import sources
    from .people import STEP
    d=DESKS[who]
    furn,pack,here,light,glow=ids(folk.own)
    way=TURN@np.array([STEP[d['faces']][0],0,STEP[d['faces']][1]])
    way=way[:2]/np.linalg.norm(way[:2])
    yaw=math.degrees(math.atan2(*way))%360
    x,y=np.array(spot[:2])-way*d['back']*M
    z=spot[2]-6
    raw,meshes=model(who)
    (folder/'meshes/FCWorlds/people').mkdir(parents=True,exist_ok=True)
    (folder/f'meshes/FCWorlds/people/{who}_desk.nif').write_bytes(raw)
    paint(folder/'textures/FCWorlds/people')
    lo=np.floor(np.min([m.v.min(0) for m in meshes],0)).astype(int)
    hi=np.ceil(np.max([m.v.max(0) for m in meshes],0)).astype(int)
    made=folk.own_records
    name=f'{folk.key}{who.title()}'
    made['FURN']+=rec('FURN',furn,sub('EDID',name+'Desk')+sub('OBND',P('<6h',*lo,*hi))+sub('FULL',d['title'])+sub('MODL',f'{HOME}{who}_desk.nif')+sub('MNAM',P('<I',0x40000003)))
    # A warm bulb under the green shade. Its light is kept short, so that the room stays an office at dusk.
    made['LIGH']+=rec('LIGH',light,sub('EDID',name+'Lamp')+sub('OBND',bytes(12))+sub('DATA',P('<iI4BIffIf',-1,190,255,190,110,0,0,1.,90.,0,0.))+sub('FNAM',P('<f',1.3)))
    order=next(r for i,r in next(sources()).named(b'PACK') if R.text(dict(r)[b'EDID'])=='PrimmNashStool')
    out=b''
    for k,v in order:
        if k==b'EDID':
            v=(name+'Sits').encode()+b'\0'
        if k in (b'PLDT',b'PTDT'):
            v=v[:4]+R.u(here)+v[8:]
        out+=sub(k.decode(),v)
    made['PACK']+=rec('PACK',pack,out)
    side=np.array([way[1],-way[0]])
    lamp=np.array([x,y])+way*.80*M+side*.48*M
    town.put(home, ref(here, furn, (float(x), float(y), z), yaw, name=name+'Desk1', persist=True))
    town.put(home, ref(glow, light, (*lamp, z + M), name=name+'Lamp1', persist=True))
    return (float(x),float(y),z+6),yaw


def ids(own):
    return tuple(own|0x33e000+i for i in range(5))
