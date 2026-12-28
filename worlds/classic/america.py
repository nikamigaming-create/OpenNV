"""Four wastelands on one map of America, on an old green tube. Drawn here from scratch.

python -m worlds.classic.america map.png            the finished map
python -m worlds.classic.america map.mp4 [seconds]  the road drawing itself, for the trailer

The coast, the borders and the rivers are our own hand-set points on a conic projection. The two
Californian panels are the towns and roads of the built worlds, at the places the player walks to.
"""
import math,subprocess,sys
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFilter,ImageFont

W,H,SCALE=2560,1440,1900;FONT=Path('C:/Windows/Fonts')
GREEN,DIM,FAINT,AMBER,HOT=(92,255,132),(44,150,72),(22,80,40),(255,184,66),(255,240,200)

COAST=[(-124.7,48.4),(-124.1,46.9),(-124,46.2),(-124.1,44.6),(-124.4,43.3),(-124.55,42.8),(-124.2,42),(-124.1,41),(-124.4,40.4),(-123.8,39.3),(-123,38.3),(-122.5,37.8),(-122.5,37.2),(-121.9,36.95),(-121.8,36.6),(-121.9,36.3),(-121.3,35.7),(-120.7,35.15),(-120.6,34.55),(-119.3,34.2),(-118.5,34),(-118.4,33.75),(-117.9,33.6),(-117.3,33),(-117.1,32.53),
(-114.72,32.72),(-114.81,32.5),(-111.07,31.33),(-108.21,31.33),(-108.21,31.78),(-106.53,31.78),(-106.2,31.47),(-105,30.68),(-104.5,29.65),(-103.2,28.98),(-102.7,29.7),(-101.4,29.77),(-100.7,29.1),(-100.3,28.3),(-99.5,27.5),(-99.1,26.4),(-98.2,26.05),(-97.15,25.95),
(-97.4,26.9),(-97.3,27.6),(-96.5,28.35),(-95.2,29),(-94.7,29.35),(-93.85,29.7),(-92.3,29.55),(-91.3,29.3),(-90.6,29.1),(-90.1,29.15),(-89.4,28.95),(-89.1,29.1),(-89.5,29.6),(-89.6,30.18),(-88.5,30.35),(-88,30.25),(-87.2,30.35),(-86.2,30.4),(-85.6,30.05),(-85.3,29.7),(-84.4,29.95),(-84,30.1),(-83.4,29.6),(-82.8,29),(-82.65,28.4),(-82.8,27.8),(-82.5,27.3),(-82.1,26.6),(-81.8,26.1),(-81.2,25.2),(-80.6,25.15),(-80.3,25.5),
(-80.05,26.6),(-80.4,27.8),(-80.6,28.5),(-81.2,29.6),(-81.4,30.4),(-81.3,31.3),(-80.9,32),(-79.9,32.7),(-79.2,33.2),(-78.6,33.85),(-77.95,33.9),(-77.2,34.6),(-76.5,34.65),(-75.55,35.25),(-75.9,36.5),(-76,36.95),(-76.35,37.1),(-76.3,37.9),(-76.5,38.6),(-76.4,39.2),(-76.1,39.4),(-76.2,38.7),(-75.85,38),(-75.95,37.2),(-75.6,37.5),(-75.05,38.4),(-75.1,38.8),(-75.5,39.5),(-74.9,39.2),(-74.7,39),(-74.1,39.75),(-74,40.45),(-73.9,40.6),(-73,40.65),(-71.9,41.05),(-72.6,40.98),(-73.6,40.95),(-72.9,41.25),(-71.5,41.35),(-71.2,41.5),(-70.6,41.6),(-70,41.6),(-70,42),(-70.5,41.8),(-70.8,42.3),(-70.7,42.9),(-70.2,43.6),(-69,44.1),(-68.2,44.3),(-67,44.8),
(-67.8,45.7),(-67.8,47.07),(-68.3,47.35),(-69,47.4),(-70.05,46.4),(-70.3,45.9),(-71,45.3),(-71.5,45),(-74.7,45),(-75.8,44.4),(-76.4,44.1),(-76.2,43.6),(-77.5,43.25),(-79.05,43.27),(-78.9,42.85),(-79.8,42.25),(-81.3,41.75),(-82.5,41.4),(-83.3,41.7),(-83.1,42.2),(-82.5,42.6),(-82.45,43),(-82.6,43.9),(-83,44.07),(-83.9,43.65),(-83.3,44.3),(-83.4,45.1),(-84.7,45.75),(-85,45.4),(-85.6,44.9),(-86.2,44.7),(-86.5,43.9),(-86.2,42.9),(-86.6,42),(-87.3,41.62),(-87.8,42.3),(-87.9,43.2),(-87.5,44.3),(-87,45.2),(-87.9,44.6),(-87.6,45.1),(-86.8,45.8),(-85.5,46.1),(-84.7,45.95),(-84.1,46.2),(-84.6,46.47),(-85,46.75),(-86.1,46.65),(-87.4,46.5),(-88.2,47.4),(-88.9,47),(-90.4,46.6),(-90.8,46.95),(-92,46.7),(-91.2,47.25),(-89.6,48),(-90.8,48.2),(-92,48.35),(-93,48.6),(-94.6,48.7),(-95.15,49.38),(-95.15,49),(-122.75,49),(-122.5,48.4),(-122.3,47.5),(-122.8,47.2),(-122.7,48.1)]
STATES=[[(-124,46.25),(-123.2,46.15),(-122.8,45.7),(-121.2,45.65),(-119.3,45.93),(-119,46),(-116.92,46)],[(-124.2,42),(-111.05,42)],[(-120,42),(-120,39),(-114.63,35),(-114.57,34.8),(-114.15,34.27),(-114.5,33.5),(-114.72,32.72)],[(-114.63,35),(-114.7,36.1),(-114.05,36.2),(-114.05,42)],[(-117.04,49),(-117.04,46.4),(-116.92,46),(-116.5,45.5),(-117.2,44.4),(-117.03,43.8),(-117.03,42)],
[(-116.05,49),(-116.05,48),(-114.7,46.7),(-114.3,45.5),(-113.5,44.9),(-113,44.45),(-111.05,44.5)],[(-104.05,45),(-111.05,45),(-111.05,41),(-102.05,41),(-102.05,37)],[(-104.05,49),(-104.05,41)],[(-109.05,41),(-109.05,31.33)],[(-114.05,37),(-94.62,37)],[(-103,37),(-103.04,32),(-106.6,32),(-106.53,31.78)],[(-104.05,45.94),(-96.56,45.94)],[(-104.05,43),(-98.5,43),(-97.3,42.85),(-96.45,42.5)],[(-102.05,40),(-95.3,40)],
[(-103,36.5),(-100,36.5),(-100,34.56),(-98.1,34.1),(-96.5,33.8),(-94.48,33.64),(-94.04,33.55),(-94.04,31.99),(-93.55,31.2),(-93.7,30.1),(-93.85,29.7)],[(-94.48,33.64),(-94.43,35.4),(-94.62,36.5),(-94.62,39.1),(-95.3,40),(-95.8,40.6),(-95.9,41.3),(-96.45,42.5),(-96.45,45.3),(-96.56,45.94),(-97.2,49)],[(-96.45,43.5),(-91.2,43.5)],[(-95.77,40.58),(-91.7,40.6),(-91.4,40.4)],[(-94.62,36.5),(-90.15,36.5),(-90.37,36),(-89.7,36)],[(-94.04,33.02),(-91.17,33)],
[(-92,46.7),(-92.3,46.1),(-92.8,45.5),(-92.75,44.75),(-91.2,43.5),(-91.1,42.7),(-90.2,41.8),(-91.1,41.2),(-91.4,40.4),(-90.7,39),(-90.2,38.7),(-89.5,37.3),(-89.15,37),(-89.5,36.5),(-89.7,36),(-90.1,35),(-91.1,33.9),(-91.17,33),(-90.9,32.3),(-91.6,31),(-89.73,31),(-89.6,30.18)],[(-89.15,37),(-88.1,37.5),(-87.5,37.9),(-86.3,38),(-85.4,38.7),(-84.82,39.1),(-83.7,38.65),(-82.6,38.4),(-81.75,39.2),(-80.6,40.4),(-80.52,40.64),(-80.52,41.98)],
[(-87.53,41.7),(-87.53,39.3),(-87.5,37.9)],[(-86.8,41.76),(-84.8,41.7),(-83.45,41.73)],[(-84.8,41.7),(-84.82,39.1)],[(-89.5,36.5),(-88.07,36.5),(-88.07,36.65),(-83.68,36.6),(-81.7,36.59),(-75.9,36.55)],[(-90.3,35),(-83.1,35),(-82,33.5),(-81.1,32.1)],[(-88.2,35),(-88.45,31.9),(-88.4,30.35)],[(-85.6,35),(-85.15,32.8),(-85,31)],[(-87.55,30.3),(-87.6,31),(-85,31),(-84.86,30.7),(-82.2,30.57),(-81.5,30.7)],[(-83.1,35),(-82.3,35.2),(-81,35.1),(-79.7,34.8),(-78.55,33.86)],[(-84.3,35),(-83.1,35.75),(-81.7,36.59)],
[(-83.68,36.6),(-82,37.5),(-81.7,37.2),(-80.3,37.5),(-79.3,38.4),(-78.35,39.4),(-77.7,39.3),(-77.04,38.9),(-77.25,38.4),(-76.3,37.9)],[(-82,37.5),(-82.6,38.4)],[(-80.52,40.64),(-80.52,39.72),(-75.79,39.72),(-75.7,38.46),(-75.05,38.45)],[(-79.48,39.72),(-79.48,39.2),(-78.4,39.6),(-77.7,39.3)],[(-79.76,42.25),(-79.76,42),(-75.35,42),(-74.7,41.36),(-75.1,40.95),(-74.75,40.2),(-75.4,39.8)],[(-74.7,41.36),(-73.9,41)],[(-73.65,41),(-73.5,42.05),(-73.25,42.75),(-73.35,45)],[(-73.5,42.05),(-71.8,42.02),(-71.4,42),(-71.2,41.5)],[(-71.8,42.02),(-71.85,41.32)],[(-73.25,42.75),(-71.3,42.7),(-70.85,42.87)],[(-72.5,42.73),(-72,44.1),(-71.5,45)],[(-71,45.3),(-71,43.5),(-70.7,43.07)],[(-90.4,46.55),(-88.1,45.9),(-87.6,45.1)],[(-90.65,42.5),(-87.8,42.5)]]
RANGES=[[(-121.8,48.6),(-121.7,46.5),(-121.9,44),(-122.1,42.2)],[(-120.6,40),(-119.6,38),(-118.4,36.2)],[(-114.6,48.4),(-113.2,46.6),(-111,44.4),(-110,43)],[(-107.4,44.4),(-106.8,42.2)],[(-106.4,40.6),(-106.2,38.6),(-105.6,36.4)],[(-84,35.2),(-82,36.4),(-80,38),(-78.6,39.8),(-76.6,41.2)],[(-117,40.8),(-116,39)],[(-111.6,40.8),(-111.9,38.6)],[(-110,33.6),(-108.6,33.4)],[(-94,35.8),(-92,36.2)]]
DEAD=[('SEATTLE',-122.3,47.6,1),('DENVER',-104.98,39.74,1),('HOUSTON',-95.37,29.76,1),('CHICAGO',-87.65,41.85,1),('NEW ORLEANS',-90.07,29.95,0),('ATLANTA',-84.39,33.75,1),('MIAMI',-80.2,25.8,1),('NEW YORK',-74,40.7,1),('BOSTON',-71.06,42.36,1),('PITTSBURGH',-80,40.44,1),('MINNEAPOLIS',-93.27,44.98,1),('DALLAS',-96.8,32.78,1),('DETROIT',-83.05,42.33,0),('SALT LAKE',-111.9,40.76,1)]
# The eight districts of the Long Haul, west to east, on the ground they are named after.
ROAD=[('MOJAVE',-115.14,36.17),('SANDY VALLEY',-115.63,35.72),('COLORADO RIVER',-114.4,34.95),('HIGH DESERT',-110.7,35.1),('HIGH PLAINS',-101.8,35.25),('OZARKS',-93.6,36.75),('GREAT RIVERS',-89.6,38.4),('COAL COUNTRY',-81.9,37.9),('CAPITAL FRINGE',-78.1,38.7),('CAPITAL WASTELAND',-77.04,38.9)]
# Where the two newer games keep their places, in their own units, from the player's own game.
MOJAVE={'Mojave Outpost':(-83001,-101871),'Nipton':(-32672,-93824),'Primm':(-56752,-52992),'Goodsprings':(-70992,2560),'Red Rock Canyon':(-76022,67091),'Jacobstown':(-108427,96470),'Novac':(22205,-32624),'Helios One':(21998,-9950),'Black Mountain':(3171,11634),'The Strip':(-9670,86000),'Camp McCarran':(-19736,62000),'Nellis':(34322,125976),'Hoover Dam':(74712,24848),'The Fort':(90975,45082),'Bitter Springs':(73323,88910),'Camp Searchlight':(26319,-96652),'Cottonwood Cove':(63127,-82000)}
CAPITAL={'Megaton':(-3091,-22746),'Vault 101':(-13878,-8979),'Rivet City':(77583,-69073),'Tenpenny Tower':(-63562,-70106),'Galaxy News Radio':(50994,-20463),'The Capitol':(92816,-39008),'The Citadel':(37064,-53061),'Canterbury Commons':(73965,46036),'Arefu':(-43384,28505),'Big Town':(-15488,16418),'Little Lamplight':(-104480,10921),'Paradise Falls':(-35675,65451),'Oasis':(-10868,117842),'Raven Rock':(-113009,116675),'Republic of Dave':(79458,110826),'Old Olney':(40146,98854),'Minefield':(18322,56927),'Evergreen Mills':(-73173,-26562),'Girdershade':(-104915,-42884),'Bethesda':(24064,12608)}
SOUTH,NORTH=[(-120.6,34.55),(-119.3,34.2),(-118.5,34),(-117.9,33.6),(-117.1,32.53),(-114.9,32.75),(-114.6,34.7),(-117.2,36.9),(-119.4,36.4),(-121.2,35.7)],[(-122.5,37.3),(-123.1,38.4),(-123.9,39.4),(-124.35,40.4),(-124.1,41),(-124.2,42),(-124.4,42.9),(-119.4,42.9),(-118.3,40.4),(-118.8,38.4),(-120.6,37)]

def project(lon,lat):
    """Albers' equal-area cone, the usual one for the forty-eight states."""
    a,b,c,m=map(math.radians,(29.5,45.5,37.5,-96));n=(math.sin(a)+math.sin(b))/2;k=math.cos(a)**2+2*n*math.sin(a);r=lambda f:math.sqrt(k-2*n*math.sin(f))/n;t=n*(math.radians(lon)-m)
    x,y=r(math.radians(lat))*math.sin(t),r(c)-r(math.radians(lat))*math.cos(t);return 1280+x*SCALE,770-y*SCALE

def rough(points,step=9,amount=2.4,seed=5,closed=False):
    """A surveyor's line, not a ruler's: the same wobble every time."""
    rng=np.random.default_rng(seed);out=[];pts=list(points)+([points[0]] if closed else [])
    for (x0,y0),(x1,y1) in zip(pts,pts[1:]):
        n=max(1,int(math.hypot(x1-x0,y1-y0)/step));out+=[(x0+(x1-x0)*i/n+(rng.normal(0,amount) if i else 0),y0+(y1-y0)*i/n+(rng.normal(0,amount) if i else 0)) for i in range(n)]
    return out+[pts[-1]]

def geo(line):
    """Straight on the globe is bent on the cone, so take small steps."""
    out=[]
    for (x0,y0),(x1,y1) in zip(line,line[1:]):n=max(1,int(max(abs(x1-x0),abs(y1-y0))/.8));out+=[project(x0+(x1-x0)*i/n,y0+(y1-y0)*i/n) for i in range(n)]
    return out+[project(*line[-1])]

def font(size,face='AGENCYB.TTF'):return ImageFont.truetype(str(FONT/face),size)
def write(d,x,y,s,size,color,anchor='mm',gap=.08,face='AGENCYB.TTF',halo=True):
    f=font(size,face);g=size*gap;w=sum(map(f.getlength,s))+g*(len(s)-1);x-={'l':0,'m':w/2,'r':w}[anchor[0]]
    if halo:d.rectangle((x-6,y-size*.56,x+w+6,y+size*.56),fill=(3,12,6,215))
    for c in s:d.text((x,y),c,font=f,fill=color,anchor='l'+anchor[1]);x+=f.getlength(c)+g
def dashes(d,pts,color,width,on=15,off=9):
    s=0
    for (x0,y0),(x1,y1) in zip(pts,pts[1:]):
        n=math.hypot(x1-x0,y1-y0);t=0
        while t<n:
            k=s%(on+off);u=min(n,t+(on-k if k<on else on+off-k)+.01)
            if k<on:d.line((x0+(x1-x0)*t/n,y0+(y1-y0)*t/n,x0+(x1-x0)*u/n,y0+(y1-y0)*u/n),fill=color,width=width)
            s+=u-t;t=u
def blast(d,x,y,r,color=DIM):
    for k in (1,.62,.28):d.ellipse((x-r*k,y-r*k,x+r*k,y+r*k),outline=color,width=2)
    for a in range(0,360,45):c,s=math.cos(math.radians(a)),math.sin(math.radians(a));d.line((x+c*r*1.12,y+s*r*1.12,x+c*r*1.5,y+s*r*1.5),fill=color,width=2)
def zone(size,poly,color,step=13):
    """Slanting pen strokes inside a border."""
    m=Image.new('L',size,0);ImageDraw.Draw(m).polygon(poly,fill=255);h=Image.new('L',size,0);d=ImageDraw.Draw(h)
    for k in range(-size[1],size[0],step):d.line((k,size[1],k+size[1],0),fill=150,width=2)
    out=Image.new('RGBA',size,(*color,0));out.putalpha(Image.fromarray(np.minimum(np.asarray(m),np.asarray(h))));ImageDraw.Draw(out).line(poly+[poly[0]],fill=(*color,255),width=4,joint='curve');return out

def places(campaign,skip=()):
    """An old world as it is built: every town where the player finds it, and the roads between."""
    if isinstance(campaign,dict):return list(campaign.items()),[]
    from .source import Land
    land=Land(campaign);return [(p['name'],land.world(p['at'])) for p in land.said['places'] if not p.get('of') and p['name'] not in skip],[[land.world(q) for q in road] for road in land.said['roads']]

def panel(d,campaign,title,box,color,skip=()):
    towns,roads=places(campaign,skip);x0,y0,x1,y1=box;p=np.array([t[1] for t in towns],'f8');lo,hi=p.min(0),p.max(0);inner=(x0+62,y0+92,x1-62,y1-44)
    at=lambda q:(inner[0]+(q[0]-lo[0])/(hi[0]-lo[0])*(inner[2]-inner[0]),inner[3]-(q[1]-lo[1])/(hi[1]-lo[1])*(inner[3]-inner[1]))
    d.rectangle(box,fill=(4,16,8,255),outline=color,width=3);d.rectangle((x0+6,y0+6,x1-6,y1-6),outline=FAINT,width=1)
    for k in range(1,8):d.line((x0+(x1-x0)*k/8,y0+58,x0+(x1-x0)*k/8,y1-7),fill=(10,40,20),width=1);d.line((x0+7,y0+58+(y1-y0-58)*k/8,x1-7,y0+58+(y1-y0-58)*k/8),fill=(10,40,20),width=1)
    write(d,(x0+x1)/2,y0+33,title,34,color,halo=False);d.line((x0+6,y0+58,x1-6,y0+58),fill=color,width=2)
    for road in roads:
        pts=[at(q) for q in road]
        if all(x0<a<x1 and y0+58<b<y1 for a,b in pts):dashes(d,pts,DIM,2,8,6)
    taken=[(at(q)[0]-9,at(q)[1]-9,at(q)[0]+9,at(q)[1]+9) for _,q in towns]
    for name,q in sorted(towns,key=lambda t:-t[1][1]):
        x,y=at(q);d.ellipse((x-6,y-6,x+6,y+6),fill=color,outline=HOT,width=1);s=name.upper();f=font(19);w=sum(map(f.getlength,s))+1.2*(len(s)-1)
        for side,dx,dy in (('l',13,0),('r',-13,0),('m',0,-23),('m',0,23),('l',11,20),('r',-11,20),('l',11,-20),('r',-11,-20),('m',30,-23),('m',-30,-23),('m',30,23),('m',-30,23)):
            a=x+dx-{'l':0,'m':w/2,'r':w}[side];r=(a-3,y+dy-11,a+w+3,y+dy+11)
            if a>x0+10 and a+w<x1-10 and y+dy>y0+72 and y+dy<y1-14 and not any(r[0]<t[2] and t[0]<r[2] and r[1]<t[3] and t[1]<r[3] for t in taken):break
        taken.append(r);write(d,x+dx,y+dy,s,19,HOT,side+'m',.06)

def paper():
    """Everything that does not move."""
    pic=Image.new('RGBA',(W,H),(3,12,6,255));d=ImageDraw.Draw(pic)
    for x in range(0,W,80):d.line((x,0,x,H),fill=(7,30,15),width=1)
    for y in range(0,H,80):d.line((0,y,W,y),fill=(7,30,15),width=1)
    coast=rough(geo(COAST+[COAST[0]]),amount=2.);land=Image.new('RGBA',(W,H),(0,0,0,0));k=ImageDraw.Draw(land);k.polygon(coast,fill=(11,46,23,255));mask=Image.new('L',(W,H),0);ImageDraw.Draw(mask).polygon(coast,fill=255)
    rng=np.random.default_rng(3);cloud=sum(np.asarray(Image.fromarray((rng.random((H//s+2,W//s+2))*255).astype('u1')).resize((W,H),Image.BICUBIC),'f4')*w for s,w in ((180,.5),(60,.3),(14,.2)))/255
    tone=np.asarray(land,'f4');tone[...,:3]*=(.55+.95*cloud)[...,None];land=Image.fromarray(np.clip(tone,0,255).astype('u1'));pic.alpha_composite(land)
    for n in range(1,5):
        ring=np.asarray(mask.filter(ImageFilter.MaxFilter(n*14+1)));edge=(ring>0)&(np.asarray(Image.fromarray(ring).filter(ImageFilter.MinFilter(3)))==0);a=np.asarray(pic).copy();a[edge]=(10+0*n,58-9*n,28-4*n,255);pic=Image.fromarray(a)
    d=ImageDraw.Draw(pic)
    for s in STATES:dashes(d,geo(s),FAINT,2,10,7)
    for i,s in enumerate(RANGES):
        line=geo(s);r=np.random.default_rng(i)
        for x,y in rough(line,24,9,i):h=float(r.uniform(9,17));d.line((x-h,y+h*.6,x,y-h*.6,x+h,y+h*.6),fill=DIM,width=2,joint='curve');d.line((x,y-h*.6,x+h*.25,y+h*.5),fill=FAINT,width=2)
    d.line(coast,fill=GREEN,width=4,joint='curve')
    for name,lon,lat,up in DEAD:x,y=project(lon,lat);blast(d,x,y,11);write(d,x,y-29 if up else y+29,name,18,DIM)
    pic.alpha_composite(zone((W,H),geo(SOUTH+[SOUTH[0]]),AMBER));pic.alpha_composite(zone((W,H),geo(NORTH+[NORTH[0]]),GREEN));d=ImageDraw.Draw(pic)
    skip=('Klamath Toxic Caves','Den Slave Run','Ghost Farm','Reno Stables','Raiders');panel(d,'fallout-2','FALLOUT 2',(34,150,540,752),GREEN,skip);panel(d,'fallout-1','FALLOUT 1',(34,782,540,1384),AMBER);panel(d,CAPITAL,'FALLOUT 3',(2020,150,2526,752),GREEN);panel(d,MOJAVE,'NEW VEGAS',(2020,782,2526,1384),AMBER)
    n,s=project(-122.9,41.2),project(-119.4,35);dashes(d,[(540,430),n],GREEN,2,6,6);dashes(d,[(540,1060),s],AMBER,2,6,6);c,v=project(-76.8,39.2),project(-114.8,36.4);dashes(d,[(2020,470),c],GREEN,2,6,6);dashes(d,[(2020,1120),(1760,1190),(1000,1190),(v[0]+26,v[1]+60)],AMBER,2,6,6)
    write(d,1280,64,'T4WVR',84,HOT,gap=.12,face='impact.ttf');write(d,1280,128,'TALE OF FOUR WASTELANDS',32,AMBER,gap=.26)
    write(d,287,60,'ONE ROAD',48,GREEN,gap=.16);write(d,287,108,'FOUR WASTELANDS',28,DIM,gap=.2)
    write(d,2273,60,'PLACES',48,AMBER,gap=.16);write(d,2273,108,'WORTH THE WALK',28,DIM,gap=.2);write(d,1280,1330,'THE LONG HAUL: EIGHT DISTRICTS, REROLLED ON EVERY CROSSING',26,AMBER,gap=.10);x=800
    for mark,s in (('road','THE ROAD'),('blast','LOST CITY'),('peak','HIGH GROUND')):
        if mark=='road':d.line((x-46,1384,x-10,1384),fill=AMBER,width=7)
        elif mark=='blast':blast(d,x-28,1384,10)
        else:d.line((x-42,1392,x-28,1374,x-14,1392),fill=DIM,width=2)
        write(d,x,1384,s,22,DIM,'lm',halo=False);x+=360
    return pic

def track():
    """The Long Haul from Washington to Nevada, then on to both Californias."""
    main=rough(geo([(a,b) for _,a,b in ROAD][::-1]),16,2.2,8);v=main[-1];sandy=project(*ROAD[1][1:]);return main,rough([sandy,project(-117.2,35.2)],12,1.4,2),rough([sandy,project(-117.3,37.4),project(-119.6,38.9)],12,1.6,3)

def ink(pic,share=1.,names=1.):
    """The road as far as it has got, and the names it has passed."""
    d=ImageDraw.Draw(pic);main,one,two=track();parts=((main,0,.72),(one,.74,.86),(two,.8,1.))
    for line,a,b in parts:
        n=int(len(line)*max(0,min(1,(share-a)/(b-a))))
        if n>1:d.line(line[:n],fill=(120,62,8),width=17,joint='curve');d.line(line[:n],fill=AMBER,width=8,joint='curve');dashes(d,line[:n],HOT,2,10,12)
        if 1<n<len(line):x,y=line[n-1];d.ellipse((x-13,y-13,x+13,y+13),fill=HOT)
    here=[project(a,b) for _,a,b in ROAD];step=[1-i/(len(ROAD)-1) for i in range(len(ROAD))]
    for i,(name,_,_) in enumerate(ROAD):
        if share<step[i]*.72:continue
        x,y=here[i];big=i in (0,len(ROAD)-1)
        if big:
            d.ellipse((x-17,y-17,x+17,y+17),fill=(3,12,6),outline=HOT,width=5);d.ellipse((x-7,y-7,x+7,y+7),fill=HOT)
        else:d.polygon((x,y-12,x+12,y,x,y+12,x-12,y),fill=(3,12,6),outline=AMBER);d.ellipse((x-4,y-4,x+4,y+4),fill=AMBER)
        u,v,side,size={0:(24,-46,'l',32),9:(66,20,'l',30),1:(-34,46,'m',19),2:(16,84,'l',19),3:(16,38,'m',21),4:(0,38,'m',21),5:(0,40,'m',21),6:(-6,-34,'m',21),7:(-26,36,'m',21),8:(-10,40,'m',19)}[i]
        if i in (1,2):d.line((x,y+13,x+u+(20 if side=='l' else 0),y+v-13),fill=AMBER,width=2)
        if i==9:
            write(d,x+u,y+v,'CAPITAL',size,HOT,side+'m');write(d,x+u,y+v+34,'WASTELAND',size,HOT,side+'m')
        else:write(d,x+u,y+v,name,size,HOT if big else AMBER,side+'m')
        if big:write(d,x+u,y+v-34,('NEW VEGAS','FALLOUT 3')[i>0],22,GREEN,side+'m')
    for (lon,lat),name,sub,color,t in (((-121.3,41.1),'FALLOUT 2','NORTHERN CALIFORNIA',GREEN,.95),((-118.75,36.05),'FALLOUT 1','SOUTHERN CALIFORNIA',AMBER,.86)):
        if share<t:continue
        x,y=project(lon,lat);write(d,x,y-4,name,32,HOT);write(d,x,y+25,sub,15,color,gap=.05)
    return pic

def tube(pic,phase=0.):
    """Glow, lines and a dark rim, like the glass it would be read on."""
    a=np.asarray(pic.convert('RGB'),'f4');small=pic.convert('RGB').resize((W//4,H//4),Image.BILINEAR);glow=np.asarray(small.filter(ImageFilter.GaussianBlur(5)).resize((W,H),Image.BILINEAR),'f4');y,x=np.linspace(-1,1,H)[:,None],np.linspace(-1,1,W)[None]
    lines=.90+.10*np.cos(np.arange(H)*math.tau/4)[:,None];roll=1+.05*np.exp(-((y-((phase*2.2)%2.6-1.3))/.16)**2);rim=np.clip(1.16-.34*(x**2+y**2)**1.25,.25,1)
    return Image.fromarray(np.clip((a*.94+glow*.62)*(lines*roll*rim)[...,None],0,255).astype('u1'))

def film(out,seconds=5.,size=(1920,1080),fps=24):
    base=paper();n=round(seconds*fps);p=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{size[0]}x{size[1]}','-r',str(fps),'-i','-','-c:v','libx264','-crf','15','-preset','medium','-pix_fmt','yuv420p',str(out)],stdin=subprocess.PIPE)
    for i in range(n):p.stdin.write(tube(ink(base.copy(),min(1,max(0,(i/fps-.35)/(seconds-1.5)))),i/fps/seconds).resize(size,Image.LANCZOS).tobytes())
    p.stdin.close()
    if p.wait():raise SystemExit('No film of the map')

if __name__=='__main__':
    out=Path(sys.argv[1])
    if out.suffix=='.mp4':film(out,float(sys.argv[2]) if len(sys.argv)>2 else 5.)
    else:tube(ink(paper())).save(out)
