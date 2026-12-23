"""Reinforce the surviving basement entrances in seven shell houses.

Every frame shares its local axes with the native basement door. Preserve
the actual sloping hatch and latch, leaving its whole front edge accessible.
"""
import math
import numpy as np
from PIL import Image,ImageDraw
from .printing import lettering,INK,PAPER,BLUE,RED,GOLD,TEAL,BLACK
from .signs import MESH,TEX,geometry,frames,dds,mesh,FOLDER
from .records import SELF,P,sub,rec

# Call sign or family name on the first board, hours or instructions below.
HOUSES={
    'kitchen':('DISPATCH','COFFEE   •   ALL NIGHT',RED,PAPER,'slab'),
    'pantry':('AVERY’S','MIND THE STEPS',BLUE,PAPER,'big'),
    'farm':('Brick Farm','RING TWICE',PAPER,INK,'ital'),
    'board':('WESTCOTT','ROOMS   •   NO CREDIT',TEAL,PAPER,'serif'),
    'lamps':('LAMP OIL','BRING A BOTTLE',INK,GOLD,'big'),
    'coal':('HOUSE  17','NIGHT SHIFT ASLEEP',BLACK,PAPER,'type'),
    'game':('DRIVERS','CARDS  •  HOT MEALS',GOLD,RED,'bold'),
}

def boards():
    for i,name in enumerate(HOUSES):
        yield SELF+0x16a0+i,name,'cellar'+name

def paint(k,n):
    a,b,bg,fg,font=HOUSES[k]
    rng=np.random.default_rng(731+n)
    im=Image.new('RGB',(1024,512),bg)
    d=ImageDraw.Draw(im)
    if k=='farm':
        for x in (67,951):
            d.line((x,99,x,222),fg,8)
            for z in (134,169,204):
                d.polygon(((x,z),(x-21,z-25),(x-18,z),(x,z+14),(x+18,z),(x+21,z-25)),fg)
    elif k in ('pantry','game','board'):
        for y in (32,283,471):d.line((31,y,993,y),fg,7)
    elif k=='lamps':
        for x in (72,951):
            d.polygon(((x,71),(x-28,193),(x,226),(x+28,193)),fg)
    elif k=='kitchen':
        for j in range(21):
            for y in (0,448):
                s=18+47*j
                d.rectangle((s,y+(j%2)*25,s+46,y+(j%2)*25+24),fill=fg)
    lettering(d,(100,66,924,250),a,fg,font)
    lettering(d,(63,345,961,442),b,fg,'fine' if k!='coal' else 'type')
    for x in (42,982):
        for y in (123,377):
            d.ellipse((x-11,y-11,x+12,y+12),fill=INK)
            d.ellipse((x-10,y-10,x+8,y+8),fill=(93,84,70))
            d.line((x-6,y+5,x+6,y-5),INK,width=3)
    y,x=np.indices((512,1024))
    edge=np.minimum.reduce((x,1023-x,y,511-y,abs(y-314)))
    grain=np.asarray(Image.fromarray(rng.normal(0,1,(232,14)).astype('f')).resize(im.size))
    wear=np.clip((grain+1.68*np.exp(-edge/14)+rng.normal(0,.38,edge.shape)-1.17)*1.6,0,1)
    base=np.array(im,dtype='f')*(1-wear[...,None])+wear[...,None]*[92,67,49]
    base+=(-9*grain+rng.normal(0,5,edge.shape)-15*np.exp(-edge/8))[...,None]
    return Image.fromarray(np.clip(base,0,255).astype('uint8'))

def generate():
    for i,(_,k,name) in enumerate(boards()):
        dds(paint(k,i),name)
        data,node=mesh()
        low=86+(i%3)*9
        top=low+84
        # Timber jambs sit outside the opening. The lower assembly disappears
        # into the soil at the foot of the sloping door, not the player's path.
        wood=[((-84,-5,low),(84,2,low+31)),((-84,-5,low+33),(84,2,top))]
        metal=[]
        for x in (-75,75):
            wood.extend([((x-6,2,-20),(x+6,14,top+5)),
                         ((x-7,-14,-16),(x+7,34,36)),
                         ((x-7,-44,-16),(x+7,-14,21)),
                         ((x-7,-72,-16),(x+7,-44,9))])
            for z in (3,65,top-18):metal.append(((x-7,1,z),(x+7,15,z+6)))
        if k in ('kitchen','board','game'):
            wood.append(((-94,-34,top+5),(94,18,top+10)))
            for x in (-75,75):
                wood.append(((x-5,-30,top),(x+5,5,top+5)))
        node.add_child(frames('Sleepers',wood,'creosote'))
        node.add_child(frames('Ties',metal))
        for a,b in ((0,31),(33,84)):
            v,w=1-a/84,1-b/84
            node.add_child(geometry('Brush lettering',[(-84,-5.25,low+a),(84,-5.25,low+a),
                 (84,-5.25,low+b),(-84,-5.25,low+b)],[(0,-1,0)]*4,[(0,1,2),(0,2,3)],
                 [(0,v),(1,v),(1,w),(0,w)],name,.055))
        with (MESH/(name+'.nif')).open('wb') as f:data.write(f)

def definitions():
    data=bytearray()
    for i,_,name in boards():
        for file in (MESH/(name+'.nif'),TEX/(name+'.dds')):
            if not file.is_file():raise FileNotFoundError(file)
        data.extend(rec('STAT',i,sub('EDID','FCW'+name)+
                    sub('OBND',P('<6h',-94,-72,-20,94,34,198))+
                    sub('MODL',FOLDER+chr(92)+name+'.nif')))
    return bytes(data)

def place(scene,door,room):
    x,y,z,yaw=door
    c,s=math.cos(math.radians(yaw)),math.sin(math.radians(yaw))
    def at(u,v,h):return x+c*u+s*v,y-s*u+c*v,z-17.25+h
    obj=next(i for i,k,_ in boards() if k==room)
    scene.stat(obj,*at(0,0,0),yaw)
    # A real lamp beside the entrance, not a floating locator. Mount the
    # lantern and cap on the left or right jamb clear of the actual latch.
    side=1 if room in ('farm','game','lamps') else -1
    scene.stat(0x10b187,*at(75*side,-5,36),yaw+12)
    scene.stat(0x3c73,*at(75*side,-25,73))
