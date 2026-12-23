"""Weathered paint directly on measured door skins and masonry.

Only working entrances get a mark. No collision, backing board, glow or
interaction proxy. The visible entrance is still the native door.
"""
import math
import numpy as np
from PIL import Image,ImageDraw
from .signs import N,MESH,TEX,mesh,geometry,dds,FOLDER
from .printing import lettering
from .records import SELF,P,sub,rec

# Outward yaw relative to door, across, up, out from the pivot, width,
# height. The faces are 0.3 to 0.55 units off a real plane. The blank
# hotel door has no other number plate to contradict the painted one.
PLANE={
    'clinic':(90,0,112,.16,76,39),
    'pump':(-90,-65,118,6.34,67,34),
    'motel':(-90,0,121,3.34,28,32),
    'court':(90,21,121,1.34,32,21),
    'station':(-89.83,88,15,-4.54,66,34),
    'intake':(180,-131,30,17.5,54,33),
}
# District, main room or side street, shell, top line, bottom line, style.
LABELS=(
 (1,-1,'pump','D & V','ELECTRIC','slab'),
 (1,0,'station','CREW','BUNKS','bold'),
 (1,1,'clinic','BLOOD','DONORS','cross'),
 (1,2,'clinic','HIGH','VOLTAGE','bolt'),
 (2,-1,'motel','6','','number'),
 (2,0,'motel','3','','number'),
 (2,1,'motel','8','','number'),
 (2,2,'pump','9 MILE','TOWING','bold'),
 (3,-1,'station','NIGHT','OFFICE','slab'),
 (3,1,'intake','NO','DRINKING','bold'),
 (3,2,'station','MESA','SIGNAL','slab'),
 (4,0,'clinic','SEED','EXCHANGE','slab'),
 (4,1,'intake','SUMP','04','bold'),
 (5,0,'pump','PARCEL','INSPECTION','slab'),
 (5,2,'pump','DEAD','LETTERS','type'),
 (6,-1,'intake','RELIEF','STATION','bold'),
 (6,0,'clinic','INFIRMARY','24 HOURS','cross'),
 (6,1,'pump','SHIP','STORES','slab'),
 (7,-1,'clinic','MINE','RESCUE','cross'),
 (8,-1,'court','MOTOR','RECORDS','type'),
 (8,0,'pump','WRECKER','BAY','bold'),
 (8,2,'pump','TRIAGE','WALK IN','cross'),
)

def marks():
    for j,(n,idx,shell,a,b,face) in enumerate(LABELS):
        # 1700..1707 are the live regional brush meshes.
        yield SELF+0x1720+j,f'ink{n}{idx+1}',n,idx,shell,a,b,face

def swatch(a,b,face,seed):
    rng=np.random.default_rng(seed)
    w,h=(384,432) if face=='number' else (768,384)
    mask=Image.new('L',(w,h))
    draw=ImageDraw.Draw(mask)
    left=12
    ink=(243,225,175)
    if face=='number':
        ink=(130,108,76)
        lettering(draw,(14,14,w-14,h-14),a,255,'big')
    else:
        if face in ('cross','bolt'):
            if face=='cross':
                draw.rectangle((62,110,121,274),fill=255)
                draw.rectangle((11,161,172,221),fill=255)
            else:
                draw.polygon([(89,55),(175,55),(112,163),(169,163),(40,338),(74,210),(11,210)],fill=255)
            left=197
            face='bold'
        lettering(draw,(left,25,w-12,187),a,255,face)
        lettering(draw,(left,219,w-12,355),b,255,'fine' if face=='type' else face)
        line=draw.line
        line((left+3,203,w-19,200),fill=255,width=6)
    for _ in range(22):
        x=int(rng.integers(0,w))
        y=int(rng.integers(0,h))
        draw.line((x,y,x+int(rng.integers(-9,10)),y+int(rng.integers(8,128))),fill=0,width=int(rng.integers(1,5)))
    def flakes(s):
        lo=Image.fromarray(rng.integers(0,256,(h//s,w//s),dtype='uint8'))
        return np.asarray(lo.resize((w,h),Image.Resampling.BICUBIC),dtype=float)/255
    texture=.36*flakes(27)+.44*flakes(5)+.20*flakes(2)
    tone=(np.asarray(ink)[None,None,:]*(.62+.38*texture[:,:,None])).astype('uint8')
    opacity=(np.asarray(mask)*(texture>.275)).astype('uint8')
    return Image.fromarray(np.dstack((tone,opacity)))

def generate():
    for i,name,_,_,shell,a,b,face in marks():
        dds(swatch(a,b,face,i),name,cutout=True)
        *_,w,h=PLANE[shell]
        u,v=w/2,h/2
        data,root=mesh()
        surface=geometry('Paint',[(-u,0,-v),(u,0,-v),(u,0,v),(-u,0,v)],
                         [(0,-1,0)]*4,[(0,1,2),(0,2,3)],[(0,1),(1,1),(1,0),(0,0)],name)
        prop=N.NiAlphaProperty()
        prop.flags=4844
        prop.threshold=117
        surface.add_property(prop)
        root.add_child(surface)
        with (MESH/(name+'.nif')).open('wb') as f:data.write(f)

def definitions():
    data=bytearray()
    for i,name,_,_,shell,*_ in marks():
        for p in (MESH/(name+'.nif'),TEX/(name+'.dds')):
            if not p.is_file():raise FileNotFoundError(p)
        *_,w,h=PLANE[shell]
        u,v=math.ceil(w/2),math.ceil(h/2)
        data+=rec('STAT',i,sub('EDID','FCW'+name)+sub('OBND',P('<6h',-u,-1,-v,u,1,v))+
                  sub('MODL',FOLDER+chr(92)+name+'.nif'))
    return bytes(data)

def stamp(scene):
    for i,name,n,idx,shell,*_ in marks():
        if n!=scene.r.number:continue
        x,y,z,yaw=scene.entry[1] if idx<0 else scene.shops[idx]['door']
        turn,u,h,d,w,height=PLANE[shell]
        outside=yaw+turn
        s,c=math.sin(math.radians(outside)),math.cos(math.radians(outside))
        scene.stat(i,x-c*u+s*d,y+s*u+c*d,z+h,(outside+180)%360)
