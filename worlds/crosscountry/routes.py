"""District road surveys, in units of 1024.

The two sides of a district can be quite different. The table records the
ends and lateral displacement of the stock routes, the landing of each
connector, and the alignment of the old regional gravel highway. There are
no fresh random numbers in the terrain sampler.
"""
import numpy as np
from dataclasses import dataclass

UNIT=1024
# Every bend of the main road: (first tile, how long it runs aslant), read from the centre toward each end. Above 0 it swings away
# from the low road, below 0 toward it, and whatever goes out comes back. A bend turns by 30 degrees, runs on aslant for so
# many tiles and turns back. The first pair is the Vegas side, the second the D.C. side; of each pair a trip gets one.
BENDS=(
 ((((42,8),(56,-8)),((43,5),(52,-5))),
  (((41,-5),(50,5)),((42,9),(55,-9)))),
 ((((42,7),(60,-7)),((41,-5),(50,5))),
  (((44,9),(58,-9)),((42,5),(54,-5)))),
 ((((42,5),(51,-5),(62,5),(71,-5)),((45,9),(63,-9))),
  (((41,-5),(49,5),(58,6),(68,-6)),((43,10),(60,-10)))),
 # The Straight keeps its name: one long swing round the great crater, and hardly anything else.
 ((((44,5),(71,-5)),((45,-5),(55,5))),
  (((43,9),(66,-9)),((44,5),(70,-5)))),
 ((((41,5),(48,-5),(56,5),(63,-5)),((43,8),(55,-8))),
  (((41,-5),(48,5),(56,5),(64,-5)),((42,7),(53,-7)))),
 ((((43,9),(64,-9)),((42,-5),(54,5))),
  (((42,-5),(56,5)),((44,8),(61,-8)))),
 # Coal Country climbs until far out. Its tolls stand on the short flat before the first bend.
 ((((44,5),(51,-5),(59,7),(69,-7)),((44,-5),(52,5),(60,8),(71,-8))),
  (((44,7),(54,-7),(65,6),(74,-6)),((44,-5),(51,5),(59,9),(71,-9)))),
 ((((42,-5),(51,5)),((43,8),(56,-8))),
  (((43,6),(54,-6)),((41,5),(49,-5),(57,5),(64,-5)))),
)
# The straight pieces of the kit fit aslant without being stretched or squeezed only over these lengths.
FITS=5,6,7,8,9,10
def tiles(aslant):
    """How many tiles of the road a bend takes: one for each of its two turns, and what it runs aslant between them."""
    return abs(aslant)+2
def bends(r,side,alternate):
    survey=BENDS[r.number-1][int(side<0)][int(alternate)]
    assert sum(aslant for _,aslant in survey)==0
    end=41
    for first,aslant in survey:
        assert abs(aslant) in FITS and first>=end and first+tiles(aslant)<=r.half-17,(r.name,first,aslant)
        end=first+tiles(aslant)
        # Toward the low road there is room only until the link between the two roads begins.
        assert aslant>0 or min(0,sum(a for f,a in survey if f<=first))==0 or end<=section(r,side).landing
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
