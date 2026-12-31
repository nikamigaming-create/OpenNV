"""Four independent choices in each save's regional road plan.

The expressway actually trades two sets of collidable asphalt. The stock trail
has two channels and one washout in each half. XESP ties the road mesh, smoke,
wrecks, detour arrows and map pins to the *same* switch in the save.
"""
from __future__ import annotations
import math
import random
import numpy as np
from .records import SELF,sub,P,marker
from .atlas import REGIONS,M,crossover
from .routes import section
from .roadside import STYLE,NAMES,tolls

CHOICES=('NorthBend','SouthBend','NorthWash','SouthWash')
def key(r,index):return r.world+0x500+index
def parent(r,index,when):
    return sub('XESP',P('<II',key(r,index),int(not when)))
def hardtop(scene):
    r,t=scene.r,scene.terrain
    for p in t.parts:
        yield p,b'' if p in t.fixed else parent(r,int(p.y<0),False)
    for p in t.alternate:
        if p not in t.fixed:yield p,parent(r,int(p.y<0),True)

def choose_plan(r):
    """One die per unknown district. Keep the four choices on re-entry.

    A repeat must change the route for players who take only one road.
    Draw each pair of switches independently. Reject a carry-over in either
    pair, leaving three alternatives on each road after the first crossing.
    Encounter rolls are independent. Avoid a day/night schedule phasing all
    eight districts into repeating pairs of events.
    """
    k=r.key
    code=f'''let fcRoll := GetRandomPercent
let fcUpper := (fcRoll + FCWSeed + {r.seed} * FCWTrip) % 4
let fcRoll := GetRandomPercent
let fcLower := (fcRoll + FCWSeed + {r.seed} + FCWNight) % 4
if eval {k}Layout > 0
    if eval fcUpper == (({k}Layout - 1) % 4)
        let fcUpper := (fcUpper + 1 + ((GetRandomPercent) % 3)) % 4
    endif
    if eval fcLower == (floor (({k}Layout - 1) / 4))
        let fcLower := (fcLower + 1 + ((GetRandomPercent) % 3)) % 4
    endif
endif
let fcPlan := fcUpper + fcLower * 4
let {k}Layout := fcPlan + 1
'''
    for i,name in enumerate(CHOICES):
        code+=f'''if eval fcPlan % 2
    {k}{name}.Enable
else
    {k}{name}.Disable
endif
let fcPlan := floor (fcPlan / 2)
'''
    code+=f'''let fcRoll := GetRandomPercent
let {k}Threat := (fcRoll + FCWSeed + {r.seed} + FCWHour * 5 + FCWNight * 3) % 6'''
    return code

def split(r,side):
    p=section(r,side)
    return p.start*M,p.end*M
def wash(t,sign,alt):
    """Choose gentle ground near the middle of the separated tracks."""
    r=t.r
    start,stop=split(r,sign)
    center=(start+stop)*.5
    def quality(y):
        x,h=t.route(y,True,alt)
        a,za=t.route(y-280,True,alt)
        b,zb=t.route(y+280,True,alt)
        return abs(zb-za)+.26*abs(a+b-2*x)+.001*abs(abs(y)-center)+.021*abs(b-a)
    y=min((sign*(int(center)+dy) for dy in range(-4608,4609,128)),key=quality)
    x=t.route(y,True,alt)[0]
    return x,y,t.ground(x,y)

def link_points(t,sign):
    x,y=crossover(t.r,sign)
    return [(float(px),float(py),t.ground(px,py)) for px,py in zip(x,y)]

def frame(t,y,alt=False):
    x=t.route(y,True,alt)[0]
    dx=t.route(y+128,True,alt)[0]-t.route(y-128,True,alt)[0]
    a=math.atan2(dx,256)
    def at(right,forward=0):
        return x+right*math.cos(a)+forward*math.sin(a),y-right*math.sin(a)+forward*math.cos(a)
    return at,math.degrees(a)

def closure(scene,n,alt):
    t,r=scene.terrain,scene.r
    sign=(-1)**n
    # The selected trail is passable. The *other* trail is visibly blocked.
    condition=parent(r,n+2,not alt)
    x,y,z=wash(t,sign,alt)
    at,a=frame(t,y,alt)
    s='North' if n==0 else 'South'
    scene.fixed+=marker(r.world+0x540+n*2+alt,s+' washout - '+('stock trail' if alt else r.low),
                        (x,y,z+20),icon=12,parent=condition,name=r.key+s+'Closed'+str(int(alt)))
    # Solid barriers sit on the LAND surface with a broad visible silhouette.
    for j in range(-5,6):
        scene.stat(0xbe80b,*at(j*158,58*(j%2)),yaw=a+90,extra=condition,dz=-2)
    for dx,dy,turn in ((-281,238,11),(120,-199,-15),(485,257,22)):
        scene.stat(0x225e8,*at(dx,dy),yaw=a+turn,extra=condition,dz=49)
    scene.stat(0x3d5b0,*at(18,241),extra=condition)
    scene.stat(0x71fed,*at(18,241),extra=condition,dz=107,scale=1.65)
    for d in (-1,1):
        ay=y-d*1540
        local,angle=frame(t,ay,alt)
        scene.sign(0x1109,*local(446*d),angle+(180 if d<0 else 0),extra=condition)
        for j in range(2,5):
            local,angle=frame(t,y-d*j*321,alt)
            scene.stat(0x1dd62,*local(-364*d),extra=condition,dz=-2)
    start,stop=split(r,sign)
    # Give the driver room to choose the correct side before the split.
    for d,which in ((sign,start),(-sign,stop)):
        before,theta=frame(t,sign*which-d*920)
        right=r.side*d>0
        idx=(0x110a+int(right)) if not alt else (0x110c+int(right))
        scene.sign(idx,*before(552*d),theta+(180 if d<0 else 0),extra=condition)
        # Follow the open branch. Mark posts from both directions.
        for delta in (1750,2440,3050,4100,5420):
            nextpoint,_=frame(t,sign*which+d*delta,not alt)
            scene.stat(0x1dd62,*nextpoint(r.side*(413 if not alt else -413)),extra=condition,dz=-2)

def landmarks(scene,n):
    t,r=scene.terrain,scene.r
    s=(-1)**n
    rng=random.Random(r.seed*72+n)
    # The old pavement lies buried under a slide on the unused shelf. Make
    # sure it never intrudes on the drivable alignment, even on a tight jog.
    for v in (0,1):
        condition=parent(r,n,v)
        wide=[(abs(t.main[i]-t.alt[i]),int(y)) for i,y in enumerate(t.axis) if y*s>37000]
        _,y=max(wide,key=lambda p:(p[0],-abs(abs(p[1])-r.bound*.61)))
        x,z=t.route(y,False,v)
        name=('North' if n==0 else 'South')+(' ridge' if x*r.side<0 else ' inside')+' - '+r.high
        scene.fixed+=marker(r.world+0x550+n*2+v,name,(x,y,z+25),icon=10,parent=condition,
                            name=r.key+CHOICES[n]+str(v))
        for gap,yy in wide[::5]:
            used=t.route(yy,False,v)[0]
            xx=t.route(yy,False,not v)[0]
            if gap<=812:continue
            away=1 if xx>used else -1
            xx+=away*rng.randint(-64,240)
            if gap>1140 and rng.random()<.37:
                scene.stat(0x11987b,xx,yy,dz=-48,yaw=rng.randrange(360),scale=1.18,extra=condition)
            else:
                scene.stat(rng.choice(STYLE[r.number-1][0]),xx,yy,dz=-9,yaw=rng.randrange(360),extra=condition)
        # Somebody lit fires where the two branches part, so that a driver sees which one is open. Further on
        # there is only one now and then.
        apart=sorted(yy for gap,yy in wide if gap>=100)
        for from_end in range(0,len(apart)//2,5):
            if from_end>16 and rng.random()<.86:continue
            for yy in (apart[from_end],apart[-1-from_end]):
                x,_=t.route(yy,False,v)
                off=math.copysign(426+rng.uniform(0,70),x)
                scene.stat(0x1dd62,x+off,yy+rng.uniform(-190,190),dz=-1,extra=condition)
    # The steep diagonal connectors have their own street furniture.
    a=link_points(t,s)
    x,y,z=a[0]
    for d in (1,-1):
        scene.sign(0 if d==1 else 1,525*d,y-d*1450,0 if d==1 else 180)
    for j in range(11,len(a)-10,7):
        x,y,z=a[j]
        dx,dy=a[j+1][0]-a[j-1][0],a[j+1][1]-a[j-1][1]
        theta=math.atan2(dx,dy)
        def at(distance):return x+math.cos(theta)*distance,y-math.sin(theta)*distance
        for d in (1,-1):
            px,py=at(460*d)
            if t.clearance(px,py)<232:continue
            if j in (11,137):
                scene.sign(0x110f,px,py,math.degrees(theta)+180*(j>50))
            elif j%3==0:scene.stat(0x3d5b0,px,py)
            else:scene.stat(0x1dd62,px,py,dz=-2)
    p=list(tolls(t))[n]
    scene.id(0x560+n,NAMES[r.number-1][n],(p.x,p.y,p.z+32),7)

def build(scene):
    for n,name in enumerate(CHOICES):
        scene.pick(0x500+n,0x34,name,0,n*12,-112,flags=0x800)
    for n in (0,1):
        landmarks(scene,n)
        for alt in (False,True):closure(scene,n,alt)
