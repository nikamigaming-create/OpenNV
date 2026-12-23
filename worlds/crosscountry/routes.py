"""District road surveys, in units of 1024.

The two sides of a district can be quite different. The table records the
ends and lateral displacement of the stock routes, the landing of each
connector, and the alignment of the old regional gravel highway. There are
no fresh random numbers in the terrain sampler.
"""
import numpy as np
from dataclasses import dataclass

UNIT=1024
# Surveys read from the centre toward each boundary. The signed stations
# displace a lane and bring it back. End tangents agree across road plans.
# The first pair is the Vegas approach, the second the D.C. approach.
PAVEMENT=(
 (((43,47,-54,-58),(41,44,49,-53,-56,-60)),
  ((44,47,-54,-59),(40,45,48,-53,-56,-61))),
 (((41,44,47,-54,-59,-62),(40,46,-57,-61)),
  ((39,42,-46,50,-58,-62),(43,47,51,-55,-58,-61))),
 (((45,49,53,56,-61,-64,-67,-71),(41,47,-52,56,59,-63,-67,-70)),
  ((45,48,-53,-57,61,-70),(42,46,49,-57,-65,-69))),
 (((44,-71),(46,50,-70,-74)),
  ((43,47,-52,-55),(44,-72))),
 (((42,46,49,-54,-57,-62),(41,46,-52,55,-58,-63)),
  ((40,44,-51,-57),(41,45,49,-53,-59,-63))),
 (((42,49,-57,-67),(42,45,48,-61,-64,-68)),
  ((44,49,-55,60,-64,-70),(40,44,48,52,-58,-61,-65,-68))),
 (((45,48,51,-55,59,-66,-70,-74),(46,49,52,56,-61,-64,-68,-73)),
  ((45,49,-54,58,-62,66,-70,-74),(45,49,53,-59,-63,-70))),
 (((40,44,-49,-52,56,-60),(41,47,-55,-61)),
  ((44,48,-54,-59),(40,44,47,-56,-60,-63))),
)
def bends(r,side,alternate):
    survey=PAVEMENT[r.number-1][int(side<0)][int(alternate)]
    assert min(map(abs,survey))>=39 and max(map(abs,survey))<=r.half-20
    assert sum(1 if n>0 else -1 for n in survey)==0
    assert all(abs(v)-abs(u)>=3 for u,v in zip(survey,survey[1:]))
    return survey

@dataclass(frozen=True)
class Run:
    start:int
    end:int
    width:float
    shape:str
    landing:int
    def __post_init__(self):
        assert self.start>=13 and self.end-self.start>=22 and self.landing-self.end>=3

# Outward from the hub. A road can follow the escarpment, a farm section,
# a flood levee, a mining switchback, or the edges of a residential grid.
LOOPS=(
 (Run(15,42,7.4,'quarry',50), Run(18,48,5.6,'fans',58)),
 (Run(22,54,7.8,'water',58), Run(14,46,5.2,'bluff',49)),
 (Run(13,51,8.8,'mesa',55), Run(24,48,6.4,'fans',68)),
 (Run(20,56,8.0,'section',64), Run(13,40,5.0,'section',52)),
 (Run(13,45,6.9,'bluff',49), Run(14,50,8.7,'ridge',57)),
 (Run(21,47,5.2,'levee',62), Run(16,60,7.8,'water',65)),
 (Run(13,61,7.7,'ridge',66), Run(21,56,8.6,'shaft',64)),
 (Run(16,56,6.5,'belt',60), Run(16,43,8.5,'blocks',51)),
)
def halves(r):return LOOPS[r.number-1]
def section(r,side):return halves(r)[int(side<0)]
def ease(t):
    t=np.clip(t,0,1)
    return t*t*(3-2*t)
def plateau(t,a,b):return ease(t/a)*ease((1-t)/b)
def profile(p,t,r):
    # Be tangent to the road at both ends. Keep a passing lane around the
    # closure even at the narrowest spiral of the mine road.
    wave=np.sin(np.pi*t)**2
    if p.shape=='section':return plateau(t,.29,.29)
    if p.shape=='water':return plateau(t,.37,.4)*(.88-.14*np.cos(3*np.pi*t)+.09*np.sin(6*np.pi*t))
    if p.shape=='mesa':return plateau(t,.44,.25)*(.95-.12*np.sin(np.pi*t*6))
    if p.shape=='bluff':return plateau(t,.31,.5)*(.83+.21*np.cos(4*np.pi*t))
    if p.shape=='ridge':return plateau(t,.32,.31)*(.87+.24*np.sin(5*np.pi*t)+.11*np.sin(9*np.pi*t))
    if p.shape=='shaft':return plateau(t,.35,.4)*(.92-.23*np.sin(6*np.pi*t))
    if p.shape=='levee':return plateau(t,.37,.26)*(.98+.12*np.cos(np.pi*t))
    if p.shape=='blocks':return plateau(t,.37,.33)*(.8+.23*ease((t-.4)*6))
    if p.shape=='belt':return np.sin(np.pi*t)**1.45
    if p.shape=='fans':return wave*(.97+.18*np.cos(4*np.pi*t)+.09*np.sin(8*np.pi*t))
    return wave*(1+.11*np.sin(t*13+r.seed)+.05*np.cos(t*17+r.number))

def stock_offset(r,y):
    shift=np.zeros_like(y,dtype=float)
    for j,p in enumerate(halves(r)):
        side=1-2*j
        t=np.clip((y*side/UNIT-p.start)/(p.end-p.start),0,1)
        shift+=profile(p,t,r)*p.width*UNIT
    return shift*r.side

def axis(r,y):
    """Local geology and land use give the gravel road its own sightlines."""
    u=y/UNIT
    n=r.number
    if n==1:return 1.3*np.sin(u/4.65+17)+.73*np.cos(u/2.71+1)+.19*np.sin(u/.98)
    if n==2:return .9+1.86*np.cos(u/8.8+1.46)+.95*np.sin(u/3.61+.27)
    if n==3:return .4+1.9*np.sin(u/8.5+.2)+.91*np.sin(u/3.02-2.17)+.4*np.cos(u/1.56)
    if n==4:return 1.7*ease((u-23)/7)-1.6*ease((-u-38)/8)
    if n==5:return 1.62*np.cos(u/4.25)+1.12*np.sin(u/2.89)+.38*np.sin(u/1.45)
    if n==6:return .83+1.95*np.cos(u/10.4+1.2)+.52*np.sin(u/4.4+.88)
    if n==7:return 1.11+1.12*np.sin(u/2.34)+1.42*np.cos(u/4.9+.2)+.26*np.cos(u/1.22)
    return -1.45*ease((u-17)/6)+3.35*ease((u-40)/11)+2.55*ease((-u-31)/8)-1.82*ease((-u-58)/6)

def crossing(r,sign,land):
    p=section(r,sign)
    t=np.linspace(0,1,151)
    start=sign*(r.half-16)*UNIT
    end=sign*p.landing*UNIT
    top=land(r,np.array([end]))[0][0]
    # Preserve an approximately right-angle throat so that an arriving
    # vehicle can see all the way across the junction before turning.
    if r.number in (4,8):
        x=top*(.47*ease(t/.31)+.53*ease((t-.68)/.32))+.055*top*(t-.5)*np.sin(t*np.pi)**2
        y=start+(end-start)*ease((t-.12)/.76)
    elif r.number in (2,6):
        x=top*(.68*ease(t)+.32*t)+r.side*850*np.sin(t*3*np.pi)*np.sin(np.pi*t)**2
        y=start+(end-start)*ease((t-.055)/.89)
    else:
        amp=(565,0,1220,0,1280,0,1150,0)[r.number-1]
        x=top*(.65*ease(t)+.35*t)+r.side*amp*np.sin(4*np.pi*t)*np.sin(np.pi*t)**2
        y=start+(end-start)*ease((t-.06)/.88)
    return x,y
