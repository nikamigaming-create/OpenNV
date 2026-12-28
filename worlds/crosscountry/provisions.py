"""Native ingredients, work areas and localized exterior sounds.

Use the same scripted harvestables as the Mojave. Never add ingredients
from the trip controller, so picking a plant twice obeys the base game.
"""
from __future__ import annotations
import math
import random

# base form, picked item, yield and clearance around the root
CROPS={
    'yucca':(0x1093cf,0xeaca4,1,55),
    'barrel':(0x10ab6d,0xec01d,1,30),
    'pear':(0x10ab6f,0xec01e,2,74),
    'agave':(0x10ab71,0xec01c,2,22),
    'root':(0x15eb41,0x13b2b9,1,19),
    'broc':(0x15eb43,0x13b2ba,1,45),
    'pepper':(0x15f0ed,0x15f0e7,2,25),
    'pinto':(0x15f0ee,0x15f0e8,2,37),
    'maize':(0xe9acf,0xe9ad1,1,40),
    'leaf':(0xfb0ee,0xeaca3,1,31),
}

# Two cultivated rows by the houses. Two wild species at the end of the
# road. Tall plants prefer the back row. A smaller medicinal pair is left
# wild in the vicinity of each campfire.
PLANS=(
    (-2120,'pepper','pinto','yucca','barrel'),
    ( 1430,'agave','pinto','pear','agave'),
    (-1350,'pepper','maize','barrel','yucca'),
    ( 2340,'pinto','maize','leaf','broc'),
    ( 1840,'pinto','leaf','root','broc'),
    (-2260,'pepper','maize','leaf','root'),
    ( 1230,'pinto','leaf','broc','leaf'),
    (-2930,'pepper','pinto','root','broc'),
)

def cultivated(s,x,y,side):
    """Work the existing ground under the two rows. Keep both approaches flat."""
    t=s.terrain
    r=s.r
    rng=random.Random(80901+r.seed)
    i0=round((x-t.x0)/128)+1
    j0=round((y-t.y0)/128)+1
    for j in range(j0-2,j0+3):
        for i in range(i0-1,i0+2):
            u=t.x0+128*(i-1)-x
            v=t.y0+128*(j-1)-y
            strength=max(0,1-math.hypot(u/160,max(0,abs(v)-115)/145))
            if not strength:continue
            t.dirt[j,i]=max(t.dirt[j,i],strength)
            t.color[j,i]=(t.color[j,i]*(1-.28*strength)).round()
    # At this scale only the top 2-4 units of a soil mound are exposed.
    # Preserve the space for the pail and hand tools at the near corner.
    z=r.town_z
    for row in (-1,1):
        for k in range(7 if row<0 else 5):
            u=44*row+rng.randrange(-5,6)
            v=-120+40*k+rng.randrange(-3,4)
            s.stat(rng.choice((0x11673c,0x11673d)),x+side*u,y+v,z-2.5,
                   rng.randrange(360),scale=rng.uniform(.18,.21))
    for k in range(4):
        u,v=rng.choice((-1,1))*81,-93+k*62+rng.randint(-8,8)
        s.stat(0xf9dc1 if r.number>3 else 0xec019,x+side*u,y+v,z-1.3,
               rng.randrange(360),scale=rng.uniform(.25,.42))
    s.stat(0x127b45,x+44*side,y+105,z+18.9,37)
    # The pail stays put. The gnome, crate or tools beside it are loose.
    if r.number in (2,7):
        s.stat(0x5b634 if r.number==2 else 0x5b635,x+20*side,y+140,z+.9,90*side+19)
    elif r.number in (1,4,6):
        s.stat(0x340ad,x+20*side,y+139,z+8,90*side,pitch=90)
    else:
        s.stat(0x2216a,x+55*side,y+140,z+11,82)

def garden(s):
    r=s.r
    midd,a,b,c,d=PLANS[r.number-1]
    rng=random.Random(r.seed*143+836)
    excluded=list(s.sites)+list(s.landings)
    def avoid(x,y,pad):
        excluded.append((x-pad,x+pad,y-pad,y+pad))
    for p in s.bystanders:avoid(*p['point'][:2],104)
    sign=1 if r.town_y>=0 else -1
    for u,v in ((470,-1270),(-462,-1920),(478,1900),(-478,597),(-659,1034),(-663,914)):
        avoid(r.lane+r.side*u,r.town_y+sign*v,121)
    for k in s.workshops.values():avoid(*k['view'][:2],67)

    def positions(dead,preferred,w,h,two_sided=False):
        ox=r.end_x if dead else r.lane
        sites=[]
        for v in range(-3216,3217,56):
            if abs(v)<(1020 if dead else 496)+h:continue
            for step in (1,-1):
                if not dead and step<0 and abs(r.town_y+v)<h+475:continue
                for u in range(506+w,1836,64):
                    score=abs(v-preferred)+abs(u-684)*1.85+(0 if step==1 else 411)
                    sites.append((score,ox+step*r.side*u,r.town_y+v,step*r.side))
        for _,x,y,side in sorted(sites):
            # The far row is picked from the opposite side of the bed.
            l=x-w-(93 if side>0 or two_sided else 0)
            f=x+w+(93 if side<0 or two_sided else 0)
            if any(l<v2+7 and f>v1-7 and y-h<t2+7 and y+h>t1-7 for v1,v2,t1,t2 in excluded):continue
            if any(abs(s.terrain.ground(i,j)-r.town_z)>.1 for i in (l,x,f)
                   for j in range(y-h,y+h+54,54)):continue
            excluded.append((l,f,y-h,y+h))
            s.landings.append(excluded[-1])
            yield x,y,side
        raise ValueError((r.name,'No crop frontage',dead,preferred,w,h))

    s.garden=[]
    def plant(name,x,y,dir,dead,group):
        obj,item,count,width=CROPS[name]
        slot=len(s.garden)
        if any(abs(s.terrain.ground(x+u,y+v)-r.town_z)>.3
               for u in (-width,0,width) for v in (-width,0,width)):raise ValueError((r.name,'Slope',x,y))
        z=r.town_z-(.7 if name=='pepper' else .15)
        s.pick(0xc200+slot,obj,'Crop'+str(slot),x,y,z,rng.randrange(360))
        s.garden.append(dict(id=r.world+0xc200+slot,base=obj,crop=name,item=item,count=count,
                            point=[x,y,z],view=[x-dir*103,y,r.town_z],dead=dead,group=group))

    # Stepped rows, open on both long sides for access. A small pail marks
    # the missing plant in one row. No platforms, cut terrain or planter box.
    x,y,side=next(positions(False,midd,94,170,two_sided=True))
    for j in range(4):
        plant(a,x-44*side+rng.randint(-3,3),y-120+80*j,side,False,'kitchen')
    for j in range(3):
        plant(b,x+44*side+rng.randint(-3,3),y-120+80*j,-side,False,'kitchen')
    cultivated(s,x,y,side)
    x,y,side=next(positions(False,-1870*sign,60,104))
    plant('root',x-17*side,y-63,side,False,'herbs')
    plant('broc',x+12*side,y+27,side,False,'herbs')
    plant('root',x-24*side,y+82,side,False,'herbs')
    for j,(name,spot) in enumerate(((c,midd),(d,-midd))):
        radius=CROPS[name][3]
        x,y,side=next(positions(True,spot,radius+29,3*radius+26))
        for k in range(3):
            plant(name,x+side*(19 if k==1 else -15),y+(k-1)*(2*radius+11)+rng.randint(-4,4),
                  side,True,'wild')

def sounds(s):
    # Native mono object emitters. Use the actual site of the source so
    # their distance and stereo pan change as the player walks past.
    r=s.r
    for dead in (False,True):
        view=[p for p in s.landmarks if bool(p[-1])==dead]
        for kind in ('plant','mill','water','intake','pump','engine','signal','boiler','silo'):
            found=next((item for item in view if item[0]==kind),None)
            if not found:continue
            _,x,y,_,angle,*_=found
            if kind in ('water','intake'):sound=0x15e24f
            elif kind=='mill':sound=0x1271f9
            elif kind=='silo':sound=0x140102
            else:sound=0x174c5c if kind in ('signal','engine') else 0x152d8f
            s.stat(sound,x,y,r.town_z+(180 if kind=='mill' else 65))
            break
        # Timed cricket call, normally inaudible in daylight. Keep it away
        # from conversations and behind the houses, on a different verge.
        crop=next(t for t in s.garden if t['dead']==dead)
        x,y,_=crop['point']
        s.stat(0x50e77 if dead else 0x50e76,x,y,r.town_z+13)
    if r.water>-4096:
        s.stat(0x9871b,512*r.side,r.bridge,r.water+12)
