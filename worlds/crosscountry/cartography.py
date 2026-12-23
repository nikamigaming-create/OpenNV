"""Generate native world maps from the very same road and terrain samples.

All coordinates here are in game units. The x, y bounds in the texture
projection and the WRLD record must match for live quest and player icons.
"""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from .records import DATA,sub,P
from .atlas import REGIONS,Surface,M,CELL,crossover,spurs
from .switches import split
from .signs import font,dds

@dataclass(frozen=True)
class Chart:
    west:int
    north:int
    east:int
    south:int
    width:int=1024
    height:int=2048
    def cursor(self,x,y):
        # The native background has a 104/1024 border at *both* ends of
        # both axes. MNAM cells are inclusive. The north origin is its top.
        inset=104/1024
        def fit(t):return inset+(1-2*inset)*t
        return (fit((x/CELL-self.west)/(self.east-self.west+1)),
                fit((self.north+1-y/CELL)/(self.north-self.south+1)))
    def xy(self,x,y):
        u,v=self.cursor(x,y)
        return round(self.width*u),round(self.height*v)
    def header(self,r):
        return (sub('ICON',f'interface\\worldmap\\{r.key}_1024_no_map.dds')+
                sub('MNAM',P('<2I4h',self.width,self.height,self.west,self.north,self.east,self.south))+
                sub('ONAM',P('<3f',1,0,0)))
def paper(r):
    (a,b),(c,d)=r.bounds
    return Chart(a,d-1,b-1,c)

def routes(t):
    r=t.r
    from .flyovers import beltway
    if r.number==8:yield 'low',beltway(r)
    for lot in spurs.lots(r):
        for path in lot.lanes():yield 'link',path
    for _,path in spurs.backcountry(r):yield 'trail',path
    ys=np.arange(-r.mouths,r.mouths+1,128)
    for y in [r.fork,-r.fork,0]:yield 'link',[(0,y),(r.lane,y)]
    yield 'main',[(t.route(y)[0],y) for y in ys]
    for s in (-1,1):
        yield 'bend',[(t.route(y,False,True)[0],y) for y in ys if y*s>=37*M]
        yield 'link',list(zip(*crossover(r,s)))
    yield 'low',[(t.route(y,True)[0],y) for y in ys]
    for s in (-1,1):
        a,b=split(r,s)
        yield 'trail',[(t.route(y,True,True)[0],y) for y in ys if a<=y*s<=b]
    y=r.town_y
    yield 'spur',[(r.lane,y),(r.end_x,y)]
    yield 'spur',[(r.end_x,y-1550),(r.end_x,y+1550)]

def land(t,c):
    """Light travelling across the real slope. Contours at 320 units."""
    r=t.r
    field=np.asarray(t.heights[::-1,1:-1],dtype='f')*8
    (west,east),(south,north)=r.bounds
    a,b=c.xy(west*CELL,north*CELL)
    e,f=c.xy(east*CELL,south*CELL)
    center=np.asarray(Image.fromarray(field[1:-1]).resize((e-a,f-b),Image.Resampling.BICUBIC))
    height=np.pad(center,((b,c.height-f),(a,c.width-e)),mode='reflect')
    gy,gx=np.gradient(height)
    glow=(13*gx-15*gy)/np.sqrt(4+gx*gx+gy*gy)
    contour=(np.remainder(height+115,320)<22)
    relief=21+np.clip(height/r.peak*31,-6,41)+glow+21*contour
    if r.water>-4096:
        pools=height<r.water
        relief[pools]=80
    pic=Image.fromarray(np.clip(relief,4,89).astype('u1'))
    return pic

def draw_chart(t):
    r=t.r
    c=paper(r)
    pic=land(t,c)
    d=ImageDraw.Draw(pic)
    xy=c.xy
    for i in range(c.west-1,c.east+3,2):d.line([(xy(i*CELL,0)[0],0),(xy(i*CELL,0)[0],c.height)],48,1)
    for i in range(c.south-5,c.north+6,2):d.line([(0,xy(0,i*CELL)[1]),(c.width,xy(0,i*CELL)[1])],48,1)
    # Use two ink weights. The live map markers identify which course is open.
    for outline in (True,False):
        for k,points in routes(t):
            pts=[xy(*point) for point in points]
            width,color={'main':(12,249),'bend':(11,249),'low':(9,223),'link':(7,195),
                         'trail':(7,183),'spur':(8,225)}[k]
            d.line(pts,fill=7 if outline else color,width=width+6*outline,joint='curve')
    for y in (r.fork,0,-r.fork):
        for x in (0,r.lane):
            a,b=xy(x,y)
            d.ellipse((a-10,b-10,a+10,b+10),fill=10,outline=210,width=4)
    def tag(x,y,title,size=28,anchor='mm',color=255):
        pt=xy(x,y)
        face=font(size)
        d.text(pt,title,font=face,anchor=anchor,fill=color,stroke_width=5,stroke_fill=6)
    def stamp(x,y,point,size=22):
        a,b=xy(x,y)
        d.rounded_rectangle((a-118,b-20,a+118,b+20),7,fill=195)
        d.text((a,b),point,font=font(size),anchor='mm',fill=11)
    # The road runs north to west. Eastbound is the lower edge of the map.
    half=r.lane*.5
    stamp(half,r.bound+5800,'WEST    /    VEGAS',24)
    stamp(half,-r.bound-5800,'EAST    /    D.C.',24)
    if r.number==8:tag(5540,r.bridge-3400,'LOWER BELTWAY',22)
    side='rm' if r.side>0 else 'lm'
    other='lm' if r.side>0 else 'rm'
    for s in (-1,1):
        tag(-3020*r.side,s*(r.fork+850),r.high,28,side)
        tag(r.lane+2740*r.side,s*(r.fork+850),r.low,28,other)
        tag(-3690*r.side,s*int(r.bound*.62),'EXPRESS',23,side,175)
        tag(r.lane+10700*r.side,s*int(r.bound*.33),'TRAIL',23,other,175)
    # Data already carries the native region name above the viewport.
    # Short, high-contrast copy also fits when the window follows the
    # bypass cursor. Keep the real route clear under the Fairfax badge.
    cx,cy=xy(-6340*r.side,7390 if r.number==8 else 0)
    d.rounded_rectangle((cx-78,cy-29,cx+78,cy+29),9,fill=241,outline=7,width=4)
    d.text((cx,cy),f'PASS  {r.number:02}',font=font(34),anchor='mm',fill=3)
    tag(r.lane+2850*r.side,r.town_y+5950,r.town,34,other)
    tag(r.lane+3650*r.side,r.town_y-5380,r.end,33,other)
    tag(r.lane+3570*r.side,r.town_y-9590,'NO OUTLET',25,other,226)
    for s in (-1,1):
        y=s*(r.half-21)*M
        tag(r.lane+4390*r.side,y,'INTERCHANGE',22,other,166)
    return pic.convert('RGB')

def paths(r):
    folder=DATA/'textures/interface/worldmap'
    for scale in (1024,2048):yield folder/f'{r.key}_{scale}_no_map.dds'

def generate(t):
    im=draw_chart(t)
    a,b=paths(t.r)
    a.parent.mkdir(parents=True,exist_ok=True)
    # Resolution overrides in the engine may request either suffix.
    dds(im,b.stem,b.parent)
    dds(im.resize((512,1024),Image.Resampling.LANCZOS),a.stem,a.parent)

if __name__=='__main__':
    for r in REGIONS:generate(Surface(r))
