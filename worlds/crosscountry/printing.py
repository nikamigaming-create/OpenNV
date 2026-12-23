"""Original prints for the places on the road.

These are paper and painted wood statics, with weathered edges
and an offset from the surveyed wall. No UI layer or worldspace pop-ups.
"""
import math

from PIL import Image, ImageDraw, ImageFont
import numpy as np
from .records import sub,rec,P,SELF
from .signs import MESH,TEX,FOLDER,geometry,frames,mesh,dds

PAPER=(212,195,152)
BLUE=(24,54,61)
RED=(144,47,29)
TEAL=(40,86,82)
GOLD=(224,162,79)
INK=(39,35,31)
BLACK=(22,30,32)
FACES={'bold':'impact','serif':'georgiab','slab':'ROCKB','big':'ROCKEB',
       'fine':'FRAMDCN','hand':'segoeprb','ital':'georgiaz','type':'courbd'}

def print_id(n):return SELF+0x1600+n
def assets():
    for n in range(1,11):
        name=f'print{n:02d}'
        yield n,name,MESH/(name+'.nif'),TEX/(name+'.dds')

def lettering(d,box,line,ink,style='fine',align=.5):
    x,y,x2,y2=box
    for size in range(int((y2-y)*1.62),9,-2):
        font=ImageFont.truetype('C:/Windows/Fonts/'+FACES[style]+'.ttf',size)
        l,t,r,b=font.getbbox(line)
        if r-l<=x2-x and b-t<=y2-y:break
    d.text((int(x+(x2-x-r+l)*align-l),int(y+(y2-y-b+t)*.5-t)),line,font=font,fill=ink)

def sheet(n):
    rng=np.random.default_rng(928+n)
    im=Image.new('RGB',(1024,512),PAPER)
    d=ImageDraw.Draw(im)
    def label(box,s,color,style='fine',align=.5):lettering(d,box,s,color,style,align)
    def wheel(x,y,rad,paint,count=12):
        for j in range(count):
            a=j*math.tau/count
            d.line((x,y,x+rad*math.cos(a),y+rad*math.sin(a)),paint,6)
        for r,w in [(rad+8,15),(rad-12,4),(23,12)]:d.ellipse((x-r,y-r,x+r,y+r),outline=paint,width=w)
    def edge(ink,m=18):d.rectangle((m,m,1023-m,511-m),outline=ink,width=6)
    if n==1:
        d.rectangle((0,0,1024,512),BLUE)
        edge(PAPER)
        label((47,40,971,101),'DUNN   &   VELA     /     NIGHT BOARD',PAPER,'slab')
        d.line((65,140,959,140),GOLD,5)
        for x,tag,i in ((191,'GROUND',1),(512,'LINE',3),(833,'DYNAMO',2)):
            d.ellipse((x-86,157,x+86,329),outline=PAPER,width=7)
            label((x-63,175,x+63,305),str(i),GOLD,'slab')
            label((x-150,365,x+150,447),tag,PAPER,'bold')
        d.line((278,239,421,239),PAPER,6)
        d.line((600,239,745,239),PAPER,6)
    elif n==2:
        d.rectangle((0,0,1024,512),TEAL)
        for i in range(9):
            x=808+(i%3)*72
            y=66+(i//3)*59
            d.polygon(((x-25,y),(x-4,y-5),(x,y-29),(x+4,y-5),(x+25,y),(x+5,y+4),(x,y+29),(x-4,y+4)),fill=GOLD)
        d.ellipse((108,123,593,638),fill=GOLD)
        d.polygon(((0,266),(125,219),(267,301),(418,252),(541,291),(680,229),(799,266),(1024,216),(1024,512),(0,512)),fill=RED)
        d.rectangle((0,331,1023,511),fill=BLUE)
        label((52,56,748,258),'Kingman',BLUE,'ital')
        label((45,46,741,248),'Kingman',PAPER,'ital')
        label((47,366,725,468),'M O T O R    C O U R T',PAPER,'fine')
        d.rounded_rectangle((781,248,977,484),12,fill=PAPER)
        label((792,269,966,311),'ROOM',RED,'slab')
        label((792,326,966,460),'6',RED,'big')
        edge(PAPER,14)
    elif n==3:
        d.rectangle((24,22,1000,137),fill=BLUE)
        label((48,42,981,117),'ALBUQUERQUE     /     NIGHT SERVICE',PAPER,'bold')
        for j,(a,b,c) in enumerate([('23.10','KINGMAN','WEST'),('02.24','RELAY MESA','HOLD'),('05.15','AMARILLO','EAST')]):
            y=154+j*109
            d.line((26,y+93,997,y+93),BLUE,3)
            for x,X,txt in ((44,286,a),(316,751,b),(774,972,c)):
                label((x,y+12,X,y+72),txt,RED if j==1 else INK,'type',0)
        d.line((290,137,290,476),BLUE,4)
        d.line((750,137,750,476),BLUE,4)
        edge(BLUE)
    elif n==4:
        d.rectangle((0,0,1023,511),RED)
        d.ellipse((57,57,456,455),fill=PAPER)
        for x in (169,239,309):
            d.line((x,133,x,383),TEAL,9)
            for k in range(5):
                for s in (-1,1):
                    y=190+k*36
                    d.polygon(((x,y),(x+26*s,y-30),(x+26*s,y-3),(x,y+20)),fill=TEAL)
        label((490,61,954,145),'AVERY',PAPER,'big')
        label((470,170,977,280),'COLD STORE',PAPER,'bold')
        d.line((500,300,937,300),PAPER,6)
        label((471,330,969,444),'Leave a bowl.',GOLD,'hand')
        edge(PAPER)
    elif n==5:
        for x in range(0,1050,58):
            d.polygon(((x-18,0),(x+8,0),(x-2,25),(x-28,25)),fill=RED if x%116 else BLUE)
            d.polygon(((x-18,486),(x+8,486),(x-2,512),(x-28,512)),fill=RED if x%116 else BLUE)
        label((41,52,975,155),'PARISH   POST',BLUE,'slab')
        d.line((46,188,970,188),BLUE,7)
        label((51,215,975,315),'FORWARDING OFFICE',RED,'bold')
        label((49,360,974,449),'Night mail goes out at dawn',INK,'type')
    elif n==6:
        d.rectangle((0,0,1024,512),GOLD)
        for x in range(-96,1160,112):
            for y in (0,452):d.polygon(((x,y),(x+56,y),(x+8,y+60),(x-48,y+60)),fill=BLACK)
        wheel(212,254,132,BLACK)
        label((428,94,951,196),'FERRY INTAKE',BLACK,'bold')
        label((435,245,937,418),'4 FT',BLACK,'big')
    elif n==7:
        d.rectangle((45,54,426,451),fill=RED)
        for rect in ((181,116,284,398),(92,202,379,307)):d.rectangle(rect,fill=PAPER)
        label((467,68,948,160),'FLINT',RED,'big')
        label((461,184,969,323),'RESCUE',BLUE,'bold')
        label((467,354,965,427),'Nobody left below',INK,'ital')
        edge(RED,17)
    elif n==8:
        edge(BLUE)
        d.rectangle((32,33,993,164),fill=BLUE)
        label((43,49,963,135),'COUNTY    MOTOR    RECORDS',PAPER,'bold')
        wheel(211,328,102,BLUE,8)
        label((418,218,923,297),'PASSENGERS',RED,'slab')
        label((405,327,944,420),'File by name',INK,'type')
        d.line((370,201,370,451),BLUE,6)
    else:
        dest='KINGMAN' if n==9 else 'RIVER'
        color=BLUE if n==9 else RED
        d.rectangle((0,0,1023,511),fill=color)
        edge(PAPER)
        label((46,60,979,298),'WEST' if n==9 else 'EAST',PAPER,'bold')
        label((44,343,979,444),dest,GOLD,'slab')
    a=np.array(im,dtype='f')
    x,y=np.meshgrid(np.arange(1024),np.arange(512))
    creases=(np.exp(-np.abs(x-512)/4)+np.exp(-np.abs(y-256)/3))
    grain=rng.normal(0,6,(512,1024))+.9*np.sin(y*.6)
    noise=Image.fromarray(rng.integers(0,256,(40,80),dtype='uint8')).resize(im.size,Image.Resampling.BICUBIC)
    worn=np.asarray(noise,dtype='f')/255
    rim=np.minimum(np.minimum(x,1023-x),np.minimum(y,511-y))
    wear=np.clip(1.45*worn-np.minimum(.4,rim/17)-.85+grain*.016+creases*.29,0,1)
    a=a*(1-wear[...,None])+wear[...,None]*np.array([124,103,72])
    a+=(grain+creases*12-8*worn-20*np.exp(-rim/11))[...,None]
    return Image.fromarray(np.clip(a,0,255).astype('uint8'))

def generate():
    for n,name,path,_ in assets():
        dds(sheet(n),name)
        data,root=mesh()
        root.add_child(frames('Painted back',[((-80,-1.1,-40),(80,4,40))],'creosote'))
        root.add_child(geometry('Printed face',[(-80,-1.45,-40),(80,-1.45,-40),(80,-1.45,40),(-80,-1.45,40)],
                   [(0,-1,0)]*4,[(0,1,2),(0,2,3)],[(0,1),(1,1),(1,0),(0,0)],name,.06))
        with path.open('wb') as out:data.write(out)

def definitions():
    data=bytearray()
    for n,name,path,image in assets():
        if not (path.exists() and image.exists()):raise ValueError(name)
        data.extend(rec('STAT',print_id(n),sub('EDID','FCW'+name)+sub('OBND',P('<6h',-80,-2,-40,80,4,40))+
                        sub('MODL',FOLDER+chr(92)+name+'.nif')))
    return bytes(data)

if __name__=='__main__':generate()
