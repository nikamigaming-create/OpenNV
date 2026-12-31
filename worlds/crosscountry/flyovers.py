"""Remnants of the old freeways and the Capital's lower beltway.

The main road and the low road at Fairfax cross at two different heights.
Keep the upper road's grade entirely independent of the dirt cut under it.
The ruined overhead roads have no fictitious driveable continuation.
"""
from __future__ import annotations
import math
from dataclasses import dataclass
import numpy as np
from .routes import UNIT as M,ease
from .records import marker

SPAN=0x1343ee
CURVE=0x1343ef
RAMP=0x1343f0
FREEWAY=0x337cd
BREACH=0x17639b

@dataclass(frozen=True)
class Ruin:
    model:int
    x:float
    y:float
    z:float
    yaw:float
    scale:float
    def at(self,u,v,h=0):
        theta=math.radians(self.yaw)
        c,s=self.scale*math.cos(theta),self.scale*math.sin(theta)
        return self.x+c*u+s*v,self.y-s*u+c*v,self.z+h*self.scale
    @property
    def size(self):
        # Uprights are closer together than the ragged ends of the spans.
        return (2980,1450) if self.model==CURVE else (2220,748)
    def distance(self,x,y):
        dx,dy=x-self.x,y-self.y
        theta=math.radians(self.yaw)
        c,s=math.cos(theta),math.sin(theta)
        w,h=self.size
        return np.maximum(np.abs(dx*c-dy*s)-w*self.scale,
                          np.abs(dx*s+dy*c)-h*self.scale)

def ruins(r):
    # The straight and the ramp have a column at the origin. Align the
    # carriageway between the first two piers. The curve has a central arch.
    sites={
     1:((CURVE,30,-10,.98),(RAMP,-34,185,1.14)),
     2:((SPAN,-30,5,1.12),),
     3:((RAMP,-37,176,1.19),),
     5:((CURVE,29,10,1.04),),
     6:((SPAN,-32,182,1.23),),
     7:((CURVE,-39,-13,.91),),
     8:((RAMP,29,-4,1.14),)}
    for model,station,yaw,scale in sites.get(r.number,()):
        dx=0 if model==CURVE else (810 if yaw<90 else -810)
        yield Ruin(model,dx*scale,station*M,-3,yaw,scale)
    if r.number==8:
        # The last broken interstate runs parallel to the high bridge. Both
        # cross the lower freeway. The four remaining piers straddle traffic.
        yield Ruin(CURVE,4352,r.bridge,65,90,1.48)

def beltway(r):
    if r.number!=8:return []
    path=[(-6*M,0),(-6*M,-14*M)]
    for k in range(1,34):
        a=math.pi*k/66
        path.append(((-4-2*math.cos(a))*M,(-14-2*math.sin(a))*M))
    path.append((r.lane,r.bridge))
    return path

def profile(t,x,y,segment):
    """Plan distance and scenery exclusions before painting the terrain."""
    r=t.r
    for ruin in ruins(r):
        np.minimum(t.lots,ruin.distance(x,y)-305,out=t.lots)
    if r.number!=8:return
    # Fillet the corner at a full two-tile radius. The line and the
    # collision survey use this same western approach.
    ax,ay=-4*M,-14*M
    dx=x-ax
    dy=y-ay
    quarter=np.where((dx<=0)&(dy<=0),np.abs(np.hypot(dx,dy)-2*M),1.e6)
    centre=np.minimum.reduce((segment(-6*M,0,-6*M,ay),quarter,
                               segment(ax,r.bridge,r.lane,r.bridge)))
    np.minimum(t.slips,centre,out=t.slips)
    pad=segment(ax,r.bridge,7*M,r.bridge)-1730
    np.minimum(t.lots,np.minimum(pad,centre-882),out=t.lots)
    t.belt=centre

def finish(t,bed,x,y):
    """Seat abutments on the LAND itself. The torn ends hang in open air."""
    r=t.r
    for ruin in ruins(r):
        if ruin.y==r.bridge:continue
        d=ruin.distance(x,y)
        mix=ease((1440-d)/1440)
        # Blend down into the existing pavement recess. Preserve every
        # native road socket and the car's original wheel path.
        floor=-16*(1-ease((np.abs(x)-350)/222))
        bed+=mix*(floor-bed)
    if r.number!=8:return
    # A sweeping feeder drops away from the diner, levels before the curve,
    # crosses under the bridge and joins Valley Road at grade.
    grade=144+880*ease((y+13720)/9650)
    east=ease((x-8*M)/(2*M))
    grade=grade*(1-east)+t.low[:,None]*east
    along=ease((x+5*M)/950)*ease((8*M-x)/950)
    radius=620+along*870
    d=t.belt
    weight=ease((radius+1472-d)/1472)
    # Avoid touching adjoining town parcels or creating a new step in a
    # high road socket on either bank. High pavement is above this cut.
    weight*=ease((-y-2440)/1380)
    weight*=1-ease((x-11*M)/820)
    # The upper bridge ends 2560 units from the channel centreline. The
    # lower beltway's shoulder blend used to cut into the first curved
    # piece there. Fade that blend out before the end of each abutment,
    # keeping the divided road and both of its verges at their own grade.
    bank=ease((np.abs(y-r.bridge)-1664)/832)
    weight*=1-bank*(1-ease((np.abs(x)-704)/1344))
    # Cut a shallow recess under the divided highway kit. Feather the two
    # exposed lane ends to wheel height and embed the eroded shoulder.
    edge=np.minimum(x+4*M,7*M-x)
    recess=ease((edge+12)/206)*ease((1424-d)/300)
    blend=ease((196-np.abs(edge))/180)*ease((756-d)/398)
    level=grade-16*recess+8*blend
    bed+=weight*(level-bed)
    # The eastern arched ruin has solid lower footings below the lower deck.
    # Do not cut the shoulders where they meet that road.
    side=np.maximum(np.abs(x-4750)-2310,np.abs(y-r.bridge)-4570)
    around=ease((1140-side)/1140)*ease((d-1200)/555)
    bed+=around*(132-bed)

def place(scene):
    from .roadside import rubble
    r,t=scene.r,scene.terrain
    for j,ruin in enumerate(ruins(r)):
        scene.stat(ruin.model,ruin.x,ruin.y,ruin.z,ruin.yaw,scale=ruin.scale)
        # Measured resting heights on intact fragments. Wrecks are static,
        # salvaged shells. They should never reset or drop through the deck.
        if ruin.model==CURVE:
            stranded=[(-917,244,2063,1,0x225e8,56),(-1512,-119,2040,21,0x225fe,58)]
        elif ruin.model==SPAN:
            stranded=[(105,374,2061,-6,0x225fe,58),(-662,259,2057,18,0x225e8,56),
                      (281,-311,2056,-9,0x17150c,2)]
        else:stranded=[(-1365,302,2278,16,0x225fe,58)]
        for u,v,h,yaw,car,foot in stranded:
            x,y,z=ruin.at(u,v,h-4)
            scene.stat(car,x,y,z+foot,ruin.yaw+yaw)
        if ruin.y!=r.bridge:
            sign=-1 if ruin.y>0 else 1
            edge=1 if ruin.x>=0 else -1
            for a,b,kind in ((591,-1660,'tin'),(843,-1824,'blue'),(635,1520,'tires')):
                rubble(scene,kind,a*edge,ruin.y+b*sign,81 if kind!='tires' else 9)
            # One visible road closure on the collapsed approach.
            if ruin.model==RAMP:
                u,v,h=ruin.at(3590,0)
                scene.sign(0x1105,u,v,ruin.yaw-90,1.21)
    if r.number!=8:return
    y=r.bridge
    for i in range(-4,7):
        x=i*M+M//2
        scene.stat(BREACH if i==-3 else FREEWAY,x,y,144)
    # A jackknifed carrier has scraped the south armco. Keep the outer
    # tires away from the usable lane and the curve entry at the western end.
    for i,u,v,theta,h in [(0x225e8,1255,-674,-6,55),(0x17150c,1917,-671,8,1),
                          (0x225fe,5503,690,172,58),(0x225e8,-1205,737,188,55)]:
        scene.stat(i,u,y+v,144+h,theta)
    for u,turn in ((-1280,0),(6280,180)):
        scene.stat(0x172563,u,y,149,turn)
    # Lay out the approach signs on the driver's side of each turn.
    scene.sign(0x1411,-6575,-3107,180,1.21)
    scene.sign(0x1412,r.lane-534,y+1830,180,1.22)
    scene.sign(0x1413,r.lane-533,y-1800,0,1.22)
    scene.sign(0x1414,-5608,-7366,0,1.13)
    scene.sign(0x1415,8170,y-524,90,1.18)
    scene.fixed+=marker(r.world+0x718,'Lower Beltway',(1506,y+676,168),icon=10,visible=False)
    scene.pick(0x719,0x34,'BeltEast',8300,y+343,t.ground(8300,y+343)+18,-90)
    scene.pick(0x71a,0x34,'BeltWest',-5820,-5500,t.ground(-5820,-5500)+18,180)
