"""Individual trade signs at the eight working doorways.

Public faces look out toward the travel lane. Stay clear of the doorstep and
leave the original structural stairs, sills and railings visible.
"""
import math
from PIL import Image,ImageDraw
import numpy as np
from .printing import lettering,PAPER,BLUE,RED,GOLD,INK,BLACK
from .signs import MESH,TEX,dds,mesh,frames,geometry,FOLDER
from .records import SELF,sub,rec,P

# Local street (u,v), inward cant, scale. The sign points to the usable room,
# without replacing or disabling the exterior's original sign or architecture.
BOARD=((-1002,1636,14,.91),(-647,-1384,-6,.9),(-766,1670,-5,.86),
       (-963,-1675,12,.79),(979,2791,8,1),(-864,-2829,13,.98),
       (861,1431,-8,.88),(676,-2280,10,.92))

def paint(n):
    blue=(27,69,76)
    brick=(135,44,28)
    peach=(240,184,116)
    dark=(26,35,39)
    mint=(162,208,177)
    field,trim,face=[(blue,GOLD,PAPER),(dark,peach,mint),(brick,PAPER,PAPER),
        (PAPER,RED,BLUE),(blue,PAPER,PAPER),(GOLD,INK,INK),(PAPER,RED,BLUE),
        (dark,mint,PAPER)][n-1]
    im=Image.new('RGB',(1024,512),field)
    d=ImageDraw.Draw(im)
    d.rounded_rectangle((17,17,1006,494),16,outline=trim,width=10)
    def line(txt,y,h,x=52,end=972,style='bold',color=face):
        lettering(d,(x,y,end,y+h),txt,color,style)
    if n==1:
        d.polygon([(166,49),(297,49),(174,209),(271,209),
                   (65,462),(130,268),(52,268)],GOLD)
        line('DUNN',57,165,312,941,'big')
        line('& VELA',238,118,313,950,'big')
        line('LIGHT   •   POWER',392,61,315,952,'fine',GOLD)
    elif n==2:
        for a,b,z in [(95,152,47),(641,79,23),(695,225,45),(85,326,20)]:
            d.polygon([(a,b-z),(a+6,b-7),(a+z*.8,b),(a+6,b+7),
                       (a,b+z),(a-6,b+7),(a-z*.8,b),(a-6,b-7)],peach)
        line('Kingman',103,137,139,649,'ital',peach)
        line('MOTOR COURT',266,91,100,689)
        d.rounded_rectangle((756,49,963,461),85,fill=brick,outline=peach,width=9)
        line('6',155,246,777,937,'big',PAPER)
        line('ROOM',92,39,759,957,'fine',PAPER)
        d.line((202,403,586,403),mint,width=10)
    elif n==3:
        d.rectangle((44,48,978,163),fill=PAPER)
        line('A L B U Q U E R Q U E',63,80,55,973,'slab',brick)
        line('NIGHT OFFICE',193,146)
        line('TICKETS     •     TELEGRAPH',379,67,71,957,'fine',PAPER)
    elif n==4:
        for x in range(100,941,53):
            d.polygon([(x-15,42),(x,69),(x+15,42)],RED)
        line("AVERY'S",81,108,56,963,'big',RED)
        line('COLD STORE',204,147)
        line('USE CELLAR DOOR',391,59,53,975,'type',RED)
    elif n==5:
        for x in (77,843):
            for j in range(12):
                d.polygon([(x+12*j,52),(x+15+12*j,52),(x-6+12*j,85),(x-21+12*j,85)],
                          RED if j%2 else PAPER)
        line('PARISH',89,144,64,965,'slab')
        line('SORTING ROOM',248,96,66,970,'bold',GOLD)
        line('MAIL   IN   BACK',382,68,100,925,'type')
    elif n==6:
        for j in range(15):
            x=52+62*j
            d.polygon([(x,54),(x+26,54),(x+4,103),(x-22,103)],INK)
            d.polygon([(x,404),(x+26,404),(x+4,453),(x-22,453)],INK)
        line('INTAKE',125,152)
        line('RELIEF STATION',297,84,51,974,'slab')
    elif n==7:
        d.rectangle((48,68,298,443),fill=RED)
        d.polygon([(153,110),(195,110),(195,203),(268,203),(268,248),
                   (195,248),(195,290),(153,290),(153,248),(81,248),
                   (81,203),(153,203)],PAPER)
        for j in range(2):
            d.line((97,313+j*35,249,313+j*35),PAPER,width=11)
        line('FLINT',64,138,331,958,'big',RED)
        line('MINE RESCUE',227,107,329,966)
        line('FIRST AID',365,65,349,951,'type',RED)
    else:
        line('COUNTY',59,82,58,964,'slab',mint)
        line('MOTOR RECORDS',181,163)
        d.line((83,373,948,373),mint,6)
        line('PUBLIC ENTRANCE',397,53,60,969,'fine',mint)
    # Sun-faded enamel. Keep two bolt rows on the wooden rails.
    for x in (66,955):
        for y in (31,479):
            d.ellipse((x-10,y-8,x+10,y+8),fill=BLACK)
            d.ellipse((x-8,y-7,x+7,y+4),fill=(120,116,92))
            d.line((x-3,y-6,x+3,y+4),INK,width=3)
    rng=np.random.default_rng(501+n)
    for _ in range(130):
        x,y=map(int,rng.integers([0,0],[1024,512]))
        d.line((x,y,x+int(rng.integers(-52,52)),y+int(rng.integers(-8,8))),INK,
               width=int(rng.integers(1,4)))
    y,x=np.indices((512,1024))
    edge=np.minimum.reduce((x,1023-x,y,511-y))
    f=Image.fromarray(rng.random((60,120)).astype('f')).resize(im.size,Image.Resampling.BICUBIC)
    grain=rng.normal(0,7,edge.shape)
    wear=np.clip((np.array(f)+grain*.011+.57*np.exp(-edge/14)-.94)*3,0,1)[...,None]
    raw=np.array(im,dtype='f')*(1-wear)+wear*[99,54,37]
    raw=raw*(.99-y[...,None]/4550)+(grain-5)[...,None]
    return Image.fromarray(np.clip(raw,0,255).astype('uint8'))

def generate():
    for n in range(1,9):
        name=f'front{n}'
        dds(paint(n),name)
        data,node=mesh()
        wood=[((-114,-3,111),(114,3,226))]
        for x in (-85,85):wood.append(((x-5,3,-18),(x+5,14,220)))
        for z in (120,215):wood.append(((-108,14,z),(108,19,z+6)))
        node.add_child(frames('Pine',wood,'creosote'))
        node.add_child(geometry('Enamel',[(-112,-3.2,112),(112,-3.2,112),(112,-3.2,224),(-112,-3.2,224)],
                         [(0,-1,0)]*4,[(0,1,2),(0,2,3)],[(0,1),(1,1),(1,0),(0,0)],name,
                         .27 if n in (7,8) else .18))
        with (MESH/(name+'.nif')).open('wb') as f:data.write(f)

def definitions():
    data=bytearray()
    for n in range(1,9):
        name=f'front{n}'
        for file in (MESH/(name+'.nif'),TEX/(name+'.dds')):
            if not file.is_file():raise FileNotFoundError(file)
        data.extend(rec('STAT',SELF+0x1400+n,sub('EDID','FCW'+name)+
                    sub('OBND',P('<6h',-114,-4,-18,114,19,226))+
                    sub('MODL',FOLDER+chr(92)+name+'.nif')))
    return bytes(data)

def place(scene):
    r=scene.r
    u,v,cant,k=BOARD[r.number-1]
    x,y=r.lane+r.side*u,r.town_y+v
    yaw=(math.copysign(90,u)+cant)*r.side
    scene.stat(SELF+0x1400+r.number,x,y,yaw=yaw,scale=k,dz=-2)
    scene.landmarks.append(('shopfront',x,y,r.town_z-2,yaw,114*k,20*k,False))
    a=math.radians(yaw)
    c,s=abs(math.cos(a)),abs(math.sin(a))
    w,h=(114*c+20*s)*k,(114*s+20*c)*k
    scene.sites.append((x-w,x+w,y-h,y+h))
    if math.dist((x,y),scene.entry[2][:2])<114*k+106:raise ValueError(r.name)
