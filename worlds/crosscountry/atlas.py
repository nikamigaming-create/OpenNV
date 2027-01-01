"""The Long Haul. One continuous north/south road graph per region.

Westbound is +Y. Main tarmac, the old haul road and town streets join at
surveyed sockets. The dead end is a separate spur. Each drawing uses the same
datum for LAND, road meshes, houses, approaches and the traffic probes.
"""
import math
import itertools
from dataclasses import dataclass
from functools import cached_property

import numpy as np

from .records import SELF
from . import routes,spurs,landforms,tunnels

M=1024
CELL=4096
GAP=128
TOWN=11264
TIP=21504
RAMP=0x87254
# The broken pier projects 126.5 units of invisible collision through
# a deck at its intended height. Seat the complete, full-height pier
# under the underside. Its highest rendered and rigid points are 1912.3
# and 1856.3. The deck crown rises 5.4 units at the outer wheel paths.
PIER = 0x395a
PIER_Z = -1920
DECK = 0x2c9b3
DECK_Z = -5


def bridge_supports(region):
    if region.bridge is None:
        return
    # Both lower freeway lanes remain open through the Fairfax approach.
    for delta in ((-1792, 1792) if region.number == 8 else (-1536, 0, 1536)):
        yield PIER, 0, region.bridge + delta, region.ridge + PIER_Z, 90


WHOLE=0x1dd45
PATCHED=0x1ee8f
# Layout opcodes only. The actual road kit has shallow, level circular
# bends. The damaged wave pieces have holes across a tire path.
WEST=-2
EAST=2
ARC=0xe5a6d
STEP=549
THREE={-1:0x1dd4a,1:0x1dd55}
FULL=0x1dd4b
ROADS=(WHOLE,PATCHED,ARC,RAMP,FULL,*THREE.values())
# Measured centre samples of WastelandRoadRamp512Str01. Anchor both
# endpoints exactly to the shared grade and smooth the potholes under it.
GRADE=(256,250,240,219,200,183,160,135,110,90,68,43,17,-15,-47,-83,-120,-143,-166,-193,-211,-229,-240,-249,-256)


def highway_joint(x):
    # The road itself carries no duplicate Havok surface. Support the
    # centre lane at the same grade on both sides of every world joint.
    return -32 * ease((np.abs(x) - 384) / 128) + .09 * np.maximum(0, np.abs(x) - 512)


# Region, town, signed dead-end, danger zone, through routes, road half-length,
# side of the haul road, travel profiles, landscape, sky and peak height.
@dataclass(frozen=True)
class Region:
    number:int
    name:str
    town:str
    end:str
    cut:str
    high:str
    low:str
    half:int
    side:int
    rise:int
    soil:int
    hill:int
    trail:int
    sky:int
    peak:int
    seed:int
    @property
    def key(self):return f'FCWR{self.number}'
    @property
    def world(self):return SELF+0x10000*self.number
    @property
    def bound(self):return self.half*M
    @property
    def fork(self):return self.bound-8*M
    @property
    def mouths(self):return self.bound-2*M
    @property
    def ridge(self):return 512*self.rise
    @property
    def lane(self):return TOWN*self.side
    @property
    def town_y(self):return (0,-4096,3072,0,4096,-2048,4096,-3072)[self.number-1]
    @property
    def town_z(self):return (0,128,256,0,128,0,384,128)[self.number-1]
    @property
    def end_x(self):return TIP*self.side
    @property
    def bridge(self):return {2:16*M,5:-16*M,6:16*M,8:-16*M}.get(self.number)
    @property
    def water(self):return -260 if self.number in (2,6) else -4096
    @property
    def top(self):return 2048
    @property
    def bottom(self):return 0
    @property
    def bounds(self):
        return ((-6,10) if self.side==1 else (-10,6)),(-self.half//4-2,self.half//4+2)

REGIONS=(
    Region(1,'Sandy Valley','Freight Yard','Black Cable','Mill Crest','West Pass','Quarry Road',
           84,1,2,0x2fae4,0x38a28,0x20524,0x8809b,3050,17),
    Region(2,'The Colorado','Kingman Motor Court','Culvert Nine','Rustwater Bridge','River Steel','Oatman Grade',
           88,-1,1,0x2fae4,0x1356b2,0x103ff4,0x8809b,3680,71),
    Region(3,'The High Desert','Albuquerque Depot','Relay Mesa','The Rail Cut','Route 66','Depot Road',
           96,1,3,0x2fae3,0x38a26,0xbc119,0x8809b,4270,27),
    Region(4,'The High Plains','Amarillo Elevator','Deadweight','Windmill Straight','The Straight','Elevator Road',
           100,-1,1,0x357b8,0x357ba,0x15459,0x8809b,1250,33),
    Region(5,'The Ozarks','Tulsa Exchange','Dead Letter','The Stockade','The Turnpike','Exchange Road',
           88,1,2,0x15457,0x357b6,0x15455,0x17907,2870,67),
    Region(6,'The Great Rivers','Saint Louis Wharf','Intake Row','The Levee','Interstate 64','Low Water',
           96,1,1,0x1545f,0x1545a,0x103ff4,0x17907,2130,95),
    Region(7,'Coal Country','Charleston Works','Last Shift','The Tipple','Coal Pike','Ridge Road',
           100,-1,4,0x357ba,0x14c70,0xbc119,0x17907,4640,41),
    Region(8,'Capital Fringe','Fairfax Motor Pool','County Line','The Burn','Interstate 66','Valley Road',
           88,1,2,0x15457,0x9565c,0x1f958,0x17907,2340,52),
)
def ease(t):
    t=np.clip(t,0,1)
    return t*t*(3-2*t)
def rkey(n):return REGIONS[n-1].key

@dataclass(frozen=True)
class Part:
    base:int
    x:int
    y:int
    z:int
    yaw:int
    north:int
    south:int
    a:int
    b:int
    start:int
    end:int

TURN=math.radians(30)                            # what each arc of the kit turns by

def reach(aslant):
    """How far to the side a bend takes the road."""
    return STEP+abs(aslant)*M*math.tan(TURN)

def road_models(p):
    """Place two matched 30-degree arcs, and the straight run aslant between them.

    Each arc has a remote pivot at the centre of its circle. Match BOTH
    measured end positions to the survey. The small scale correction is
    common to both directions, including the collision mesh.
    """
    if p.base not in (WEST,EAST):
        yield p.base,p.x,p.y,p.z,p.yaw,1.
        return
    d=1 if p.b>p.a else -1
    a=complex(0,-2048)
    b=complex(-1023.524,-1772.384)
    delta=complex(d*STEP/2,-M)
    start,finish=complex(p.a,p.north),complex(p.b,p.south)
    for j,begin in enumerate((start,finish-delta)):
        u,v=(a,b) if j==int(d>0) else (b,a)
        transform=delta/(v-u)
        pivot=begin-u*transform
        turn=-math.degrees(math.atan2(transform.imag,transform.real))
        yield ARC,pivot.real,pivot.imag,p.z,turn,abs(transform)
    begin,end=start+delta,finish-delta
    if abs(end-begin)<1:return
    count=round(abs(end-begin)/M)
    scale=abs(end-begin)/count/M*1.006                # a hand's breadth over its neighbours, or a hair of light shows between them
    for n in range(count):
        middle=begin+(end-begin)*(n+.5)/count
        yield PATCHED if (n+p.north//M)%5==2 else WHOLE,middle.real,middle.imag,p.z,90-d*math.degrees(TURN),scale

def turn_fraction(p,t):
    if p.base not in (WEST,EAST):return ease(t)
    # A circular centre line has a tangent at either end, and between the two the road runs straight.
    size=(p.north-p.south)/M
    u=np.clip(t,0,1)*size
    first=(2-np.sqrt(4-np.clip(u,0,1)**2))/(2-math.sqrt(3))*STEP/2
    last=(2-np.sqrt(4-np.clip(size-u,0,1)**2))/(2-math.sqrt(3))*STEP/2
    whole=abs(p.b-p.a)
    aslant=STEP/2+(u-1)*M*math.tan(TURN)
    return np.where(u<1,first,np.where(u>size-1,whole-last,aslant))/whole

def trunk(r,alternate=False,through=False):
    """Work from road sockets. Curves displace the next socket by STEP.
    On ramps the high end is local -X. A right/left tee has a Y axis stem.
    """
    chunks={}
    def place(low,size,model,shift=0):
        """A piece over ``size`` tiles from ``low`` on. Keyed by its northern tile, where the walk down the road meets it."""
        assert not any(low<=top and low+size>top-wide+1 for top,(wide,*_) in chunks.items())
        chunks[low+size-1]=size,model,shift
    def bend(sign,first,aslant,outward):
        """``outward`` is the way the road goes to the side while it leads away from the centre."""
        size=routes.tiles(aslant)
        shift=-sign*outward*reach(aslant)
        place(first if sign>0 else -first-size+1,size,EAST if shift>0 else WEST,shift)
    # Slopes are kept clear of junctions and stops.
    for sign in (1,-1):
        for j in range(r.rise):
            place(sign*(20+5*j)-1,3,sign)
        for first,aslant in () if through else routes.bends(r,sign,alternate):
            bend(sign,first,aslant,-r.side if aslant>0 else r.side)
        # A second change of direction on the descent.
        if r.half>=88:
            swing=r.side*(-1 if alternate else 1)
            bend(sign,6,0,swing)
            bend(sign,12,0,-swing)
    x=z=0
    mid=r.half
    while mid>=-r.half:
        size,model,shift=chunks.get(mid,(1,None,0))
        n=mid*M+M//2
        s=n-size*M
        px,py,pz,angle=x,(s+n)//2,z,90
        last=x
        finish=z
        if model in (WEST,EAST):
            last=0 if abs(x+shift)<1e-6 else x+shift
            px=(x+last)/2
        elif model:
            finish+=model*512
            pz+=model*256
            angle=270 if model==1 else 90
            model=RAMP
        elif abs(mid*M) in (r.fork,(r.half-16)*M) or mid==0:
            model=FULL if mid*M in spurs.sockets(r) else THREE[r.side]
            angle=0
            assert x==0
        else:
            model=PATCHED if ((mid*7+r.seed)%17)<6 else WHOLE
        yield Part(model,px,py,pz,angle,n,s,x,last,z,finish)
        x,z=last,finish
        mid-=size
    assert (mid,x,z)==(-r.half-1,0,0)

def crossover(r,side):
    """Sample the curved link from a hardtop T junction to the gravel road."""
    return routes.crossing(r,side,valley)

def valley(r,y):
    nearest=np.minimum(np.abs(np.abs(y)-r.fork),np.maximum(0,np.abs(y)-10300))
    amplitude=ease(nearest/7400)*ease((r.fork-np.abs(y))/5500)
    offset=amplitude*routes.axis(r,y)*r.side*M
    rises=(320+112*r.rise)*np.sin(y/8140+r.number)
    dz=np.maximum(-170,r.town_z+amplitude*(rises+210*np.sin(y/3920)))
    return r.lane+offset,dz*ease((r.fork-np.abs(y))/7700)

class Surface:
    """The generated height field is also the terrain sampler for props."""
    def __init__(self,r,through=False):
        """``through`` is the survey of the long road in one piece, which keeps straight on beside its railway."""
        self.r=r
        self.parts=list(trunk(r,False,through))
        self.alternate=list(trunk(r,True,through))
        self.fixed=set(self.parts)&set(self.alternate)
        (lo,hi),(bot,top)=r.bounds
        self.x0,self.y0=lo*CELL,bot*CELL
        x=np.arange(self.x0-128,hi*CELL+129,128)[None,:]
        y=np.arange(self.y0-128,top*CELL+129,128)[:,None]
        self.axis=y[:,0]
        main,z,fill=self.trunk_profile(y,self.parts)
        alt,z2,fill2=self.trunk_profile(y,self.alternate)
        assert np.array_equal(z,z2)
        self.alt=alt[:,0]
        bypass,low=valley(r,y)
        offset=routes.stock_offset(r,y)
        self.detour=(bypass+offset)[:,0]
        self.main,self.level=main[:,0],z[:,0]
        self.branch,self.low=bypass[:,0],low[:,0]
        # Join the branch to both entries and the central pass. Grade the
        # crossing shoulder to meet the mesh and the low-side terrain.
        aside=np.abs(x-main)/self.slant(self.main)[:,None],np.abs(x-alt)/self.slant(self.alt)[:,None]
        m=np.minimum(*aside)
        fill=np.maximum(fill,fill2)
        b=np.abs(x-bypass)
        # Keep a full wheel lane even in the tightest part of the switchback.
        width=self.slant(self.detour)[:,None]
        track=np.abs(x-bypass-offset)/width
        # Calculate distance in the local rectangle for every line segment.
        # A grid sample near a junction can belong to either approach.
        saddle=np.full_like(m,40000)
        for sign in (-1,1):
            cx,cy=crossover(r,sign)
            for ax,ay,bx,by in zip(cx,cy,cx[1:],cy[1:]):
                ix=np.searchsorted(x[0],[min(ax,bx)-5800,max(ax,bx)+5800])
                iy=np.searchsorted(self.axis,[min(ay,by)-5800,max(ay,by)+5800])
                xx,yy=x[:,ix[0]:ix[1]]-ax,y[iy[0]:iy[1]]-ay
                dx,dy=bx-ax,by-ay
                projection=np.clip((xx*dx+yy*dy)/(dx*dx+dy*dy),0,1)
                view=saddle[iy[0]:iy[1],ix[0]:ix[1]]
                np.minimum(view,np.hypot(xx-dx*projection,yy-dy*projection),out=view)
        self.saddle=saddle
        relx=x*r.side
        def segment(a,b,c,d):
            return np.hypot(x-np.clip(x,min(a,c),max(a,c)),y-np.clip(y,min(b,d),max(b,d)))
        north=segment(0,r.fork,r.lane,r.fork)
        south=segment(0,-r.fork,r.lane,-r.fork)
        lane=segment(0,0,r.lane,0)
        spur=segment(r.lane,r.town_y,r.end_x,r.town_y)
        # Main town has two cross-streets. The last street leads to a
        # fenced court in the dead-end town. Avoid orphaned paved stubs.
        plaza=segment(r.lane,r.town_y-2750,r.lane,r.town_y+2750)
        head=segment(r.end_x,r.town_y-1510,r.end_x,r.town_y+1510)
        turns=segment(r.end_x,r.town_y,r.end_x,r.town_y)
        self.dmain=m
        self.dlow=b
        self.slips,self.lots=spurs.sculpt(r,x,y,segment)
        from . import flyovers
        flyovers.profile(self,x,y,segment)
        self.dvalley=np.minimum.reduce([north,south,lane,spur,b,track,saddle,self.slips])
        self.droad=np.minimum(m,self.dvalley)
        self.onroad=np.minimum(self.droad,head)
        # Only paint the shared part of the carriageway. At the split the
        # actual enabled road model is the only layer of asphalt.
        paved=np.minimum.reduce([np.maximum(*aside),north,south,plaza,spur,head])
        self.drive=paved
        # Long shelves along the carriageway and flat town parcels blend
        # into the surrounding sloped terrain. No wooden fill pieces.
        pad=np.minimum(plaza-2860,head-2700)
        self.parcel=pad
        shoulder=np.minimum.reduce([self.onroad-840,pad,turns-1580,self.lots])
        self.shoulder=shoulder
        # Grade from the true road centre even when the trunk has jogged
        # toward the bypass. Keep both vignettes of the shoulder level.
        inner=np.maximum(main*r.side,alt*r.side)
        normal=ease((relx-inner-800)/np.maximum(3600,bypass*r.side-inner-1600))
        dz=z+(low-z)*normal
        dz+=(r.town_z-low)*ease((relx-TOWN+3400)/1950)*ease((7500-np.abs(y-r.town_y))/1800)
        # The western bridge approach and eastern freeway include a
        # real cut under the deck. Ground stays below the concrete.
        d=m
        height,ridges,self.grass=landforms.escarpment(r,x,y,shoulder,main,alt,bypass)
        self.grass*=ease(pad/370)*ease(self.lots/370)
        # The edges of a stretch rise too, but not along a ruler.
        drift=landforms.bands(height.shape,r.seed*67+13)(7300,6100)
        height+=landforms.swell(r,height.shape,shoulder)
        height+=np.minimum(1100+500*drift,np.maximum(0,np.abs(y)-r.bound+540)*.33)
        height+=np.minimum(1200+700*drift,np.maximum(0,np.maximum((lo+1)*CELL-x,x-(hi-1)*CELL)+2600*np.maximum(0,drift))*.31)
        # End zones are true cuts. The dead-end cannot quietly turn into
        # a second through road beyond the turnaround.
        height+=ease((relx-TIP-2700)/2800)*535
        height+=ease(np.clip(shoulder+470,0,1220)/1220)*34*landforms.rough(r,height.shape)
        height+=landforms.rained(r,dz+height,shoulder)
        # Keep all four support corners level inside every parcel.
        flat=ease(-pad/400)
        height*=1-np.maximum(flat,ease(-self.lots/400))
        dz=dz*(1-flat)+flat*r.town_z
        bed=(dz+height)-(1-ease((d-350)/222))*(16+fill)
        # Never let the bevel on a lateral hardtop entrance become a
        # surprise step for a vehicle turning off the trunk.
        bed-=16*(1-ease((np.minimum(north,south)-350)/195))*ease((m-340)/180)
        if r.bridge is not None:
            # The deck keeps the high road at grade above the riverbed.
            # Ease to a rock wall before reaching the separate haul road.
            wander=landforms.bands(height.shape,r.seed*83+7);far=ease((np.abs(x)-1300)/3600)
            channel=y-r.bridge-275*np.sin(x/1650)-2100*far*wander(5200,90000)
            cut=ease((2432+900*far*wander(1500,1700)-np.abs(channel))/(1420+500*far*wander(2300,1100)))*ease((6800+1500*wander(900,1100)-relx)/(2300+1300*wander(1300,700)))
            floor=r.water-270 if r.water>-4096 else r.ridge-830
            bed=bed*(1-cut)+(floor+64*np.sin(y/256+x/520))*cut
            gorge=cut>.02
        else:gorge=False
        flyovers.finish(self,bed,x,y)
        from . import mainstreet
        mainstreet.seat(self,bed,segment)
        from . import blasts,countries,passes,stages
        before=bed.copy()
        passes.rise(self,x,y,bed)
        range_=bed!=before
        stages.claim(self,x,y,() if through else stages.spots(r))          # the scenes belong to the road with its bends
        stages.shape(self,x,y,bed)
        self.blast=blasts.press(self,x,y,bed)
        if not through:
            # A wall that is meant to be there begins a good way from the road, or there would be no room for its rocks.
            keep=countries.sheer(self,bed.shape)|range_
            far=np.maximum(keep&(self.onroad>1050),ease((self.onroad-3800)/1400))
            steepest=landforms.STEEP+(landforms.CLIFF-landforms.STEEP)*far
            steepest[(self.lots<900)&(self.onroad>700)]=landforms.CARRIES   # or the hill would slide away from under a yard
            steepest[np.broadcast_to(gorge,bed.shape)]=landforms.WALL
            loose=(self.onroad>500)&(pad>200)&(self.lots>0)&~passes.held(r,x,y)
            bowls,great=np.zeros(bed.shape,bool),np.zeros(bed.shape,bool)
            for hole in self.blast:
                off=np.hypot(x-hole.x,y-hole.y)/hole.wide
                bowls|=off<1.25
                if hole.wide>1300:great|=(off<1.25)&(off>.6)    # a small one has steep sides all round, and nobody takes it for a wall
            landforms.settled(bed,loose&~bowls,steepest)        # what slid into a crater would fill it
            landforms.settled(bed,loose&great,np.maximum(steepest,landforms.RIM))
        landforms.worn(bed,(self.onroad>700)&(pad>200)&(self.lots>200)&~passes.held(r,x,y))
        if not through:countries.flood(self,bed)
        self.heights=np.rint(bed/8).astype('int16')
        self.normals=self.make_normals()                    # of the mountain, also where the trench of a tunnel goes through it
        self.paint(x,y,ridges,through)
        self.mountain=self.heights
        if not through:
            self.heights=tunnels.trench(r,x,y,self.heights,self.level[:,None]//8-2).astype('int16')
            tunnels.floor(self,x,y)
            self.country.settle(lambda window:len(self.roads(window)),self.mountain_shares)

    def slant(self,line):
        """How much longer a step along a road is than a step due north, row by row."""
        return np.hypot(1,np.gradient(line,128))

    def heading(self,y,branch=False,alt=False):
        """Which way a road leads at ``y``, in degrees from north toward east."""
        return math.degrees(math.atan2(self.route(y+128,branch,alt)[0]-self.route(y-128,branch,alt)[0],256))

    def beside(self,y,right,ahead=0,branch=False,alt=False):
        """The spot so far to the right of a road and ahead on it, as somebody sees it who goes north there."""
        turn=math.radians(self.heading(y,branch,alt))
        x=self.route(y,branch,alt)[0]
        return x+right*math.cos(turn)+ahead*math.sin(turn),y-right*math.sin(turn)+ahead*math.cos(turn)

    def trunk_profile(self,y,parts):
        main=np.zeros(y.shape)
        z=np.zeros(y.shape)
        fill=np.zeros(y.shape)
        for part in parts:
            p=(y<=part.north)&(y>=part.south)
            t=(part.north-y[p])/(part.north-part.south)
            main[p]=part.a+(part.b-part.a)*turn_fraction(part,t)
            if part.base==RAMP:
                heights=np.array(GRADE if part.start>part.end else GRADE[::-1])
                z[p]=part.z+np.interp(t*24,np.arange(25),heights)
                fill[p]=9*np.sin(t*math.pi)
            else:
                z[p]=part.start
        return main,z,fill

    def make_normals(self):
        h=self.heights
        nx=(h[1:-1,:-2]-h[1:-1,2:])/32.
        ny=(h[:-2,1:-1]-h[2:,1:-1])/32.
        k=127/np.sqrt(nx**2+ny**2+1)
        return np.rint(np.stack((k*nx,k*ny,k),axis=2)).astype('i1')

    def paint(self,x,y,a,through):
        from . import blasts,countries
        r=self.r
        patch,grain=landforms.mottling(r,self.heights.shape)
        self.hills=np.clip(ease(self.shoulder/2500)*.62+patch,0,1)
        yard=ease(-np.minimum(self.parcel,self.lots)/720)
        self.dirt=np.maximum(1-ease((self.dvalley-262+patch*115)/198),(.37+patch)*yard)
        self.asphalt=1-ease((self.drive-238+patch*76)/134)
        self.asphalt=np.maximum(self.asphalt,.73*(1-ease((np.hypot(x-r.end_x,y-r.town_y)-760)/330)))
        roof=0 if through else tunnels.overhead(r,y)
        shade=.77+.3*a+grain
        shade-=.16*np.maximum(ease(self.shoulder/2300),roof)+.05*np.maximum(ease((self.droad-175)/130),roof)
        rut=(1-ease(np.abs(self.dvalley-126)/132))*(1-ease((np.abs(y)-r.mouths-900)/500))
        # Narrow areas of worn gravel on the active frontages, burnt into
        # the actual soil. Keep the centre dark enough to guide at dusk.
        border=ease((self.street-277)/130)*(1-ease((self.street-830+142*patch)/391))
        walk=ease((self.street-355)/139)*(1-ease((self.street-475)/146))
        self.dirt=np.maximum(self.dirt,border*(.84+.25*patch))
        shade-=.12*rut+.09*self.asphalt*(1-roof)+.036*yard
        shade+=border*(.14+.12*patch)+walk*.11
        shade=blasts.scorch(self,x,y,shade)
        if through:
            self.color=np.rint(np.clip(shade[:,:,None]*countries.ROAD[r.number-1],46,255)).astype('u1')
            return
        # Behind a tunnel the road goes on inside the hill, and nothing of it shows on top.
        above=ease((np.abs(y)-r.mouths-900)/500)
        self.dirt*=1-above
        self.asphalt*=1-above
        self.country=countries.Country(self)
        paved=np.maximum(ease(self.dirt/.6),self.asphalt)
        self.color=np.rint(self.country.paint(shade,paved,blasts.burnt(self,x,y))).astype('u1')

    def route(self,y,branch=False,alt=False):
        axes=(self.detour if alt else self.branch,self.low) if branch else (self.alt if alt else self.main,self.level)
        return tuple(float(np.interp(y,self.axis,v)) for v in axes)

    def property(self,x,y,pad=0):
        # The integer sample can be almost 91 units from the true centre.
        i=round((x-self.x0)/128)+1
        j=round((y-self.y0)/128)+1
        if i<0 or j<0 or i>=self.onroad.shape[1] or j>=self.onroad.shape[0]:return True
        return min(self.parcel[j,i],self.lots[j,i])<pad+92

    def at(self,field,x,y):
        rows,cols=field.shape
        v,u=round((y-self.y0)/128)+1,round((x-self.x0)/128)+1
        return float(field[min(rows-1,max(0,v)),min(cols-1,max(0,u))])
    def clearance(self,x,y):
        i=round((x-self.x0)/128)+1
        j=round((y-self.y0)/128)+1
        if i<0 or j<0 or i>=self.onroad.shape[1] or j>=self.onroad.shape[0]:return 0
        return float(self.onroad[j,i])-91

    def ground(self,x,y):
        ix=(x-self.x0)/128+1
        iy=(y-self.y0)/128+1
        i,j=math.floor(ix),math.floor(iy)
        a,b=ix-i,iy-j
        hh=self.heights
        return 8*float((1-b)*((1-a)*hh[j,i]+a*hh[j,i+1])+b*((1-a)*hh[j+1,i]+a*hh[j+1,i+1]))

    def lowest(self,x,y):
        """The lowest ground in a square of the land."""
        u,v=(x*CELL-self.x0)//128+1,(y*CELL-self.y0)//128+1
        return 8*int(self.heights[v:v+33,u:u+33].min())

    def footing(self,x,y):
        """Lowest ground at a root as the engine changes terrain resolution.

        Sample both triangle diagonals. A peak of a fully loaded LAND cell
        can be hundreds of units above the matching distant triangle.
        """
        low=math.inf
        h=self.heights
        for step in (128,512,1024,2048):
            ix,iy=math.floor(x/step),math.floor(y/step)
            u,v=x/step-ix,y/step-iy
            i,j=(ix*step-self.x0)//128+1,(iy*step-self.y0)//128+1
            d=step//128
            if not (1<=i<h.shape[1]-d and 1<=j<h.shape[0]-d):
                continue
            a,b,c,e=[float(z)*8 for z in (h[j,i],h[j,i+d],h[j+d,i],h[j+d,i+d])]
            base=a+(b-a)*u+(c-a)*v
            twist=a-b-c+e
            low=min(low,base+min(u,v)*twist,base+max(u+v-1,0)*twist)
        if not math.isfinite(low):raise ValueError((x,y,'outside LAND'))
        return low

    def roads(self,window):
        """(texture, how far it covers the soil) for every kind of road in a quarter cell."""
        return [(form,v[window]) for form,v in ((self.r.trail,self.dirt),(0x1f95c,self.asphalt)) if v[window].max()>.019]

    def cell(self,x,y,*,brush=None):
        """The LAND record of a cell. ``brush`` is the one plant cover where there are no lands: along the road in one piece, its airfield and its coast."""
        r=self.r
        from .records import sub,P
        x0,y0=(x*CELL-self.x0)//128,(y*CELL-self.y0)//128
        z=np.s_[y0+1:y0+34,x0+1:x0+34]
        h=self.heights[z]
        diff=np.empty_like(h)
        diff[:,1:]=np.diff(h,axis=1)
        diff[0,0]=0
        diff[1:,0]=np.diff(h[:,0])
        if diff.min()<-128 or diff.max()>127:
            raise ValueError((r.name,x,y,diff.min(),diff.max()))
        raw=sub('DATA',P('<I',31))+sub('VNML',self.normals[y0:y0+33,x0:x0+33].tobytes())
        raw+=sub('VHGT',P('<f',float(h[0,0]))+diff.astype('i1').tobytes()+bytes(3))
        raw+=sub('VCLR',self.color[z].tobytes())
        skins=[]
        for q in range(4):
            a=y0+1+16*(q//2)
            b=x0+1+16*(q%2)
            window=np.s_[a:a+17,b:b+17]
            roads=self.roads(window)
            if hasattr(self,'country'):(base,_),*ground=self.country.quarter(window,len(roads))
            else:base,ground=r.soil,[(r.hill,self.hills[window]),(brush or landforms.BRUSH[r.number-1],self.grass[window])]
            raw+=sub('BTXT',P('<IBBH',base,q,0,0xffff))
            skins.append(ground+roads)
        for q,layers in enumerate(skins):
            for l,(form,v) in enumerate(layers):
                block=v.ravel()
                ids=np.nonzero(block>.019)[0]
                if not len(ids):continue
                pairs=np.empty(len(ids),dtype=[('i','<u4'),('v','<f4')])
                pairs['i']=ids|0xffff0000
                pairs['v']=block[ids]
                raw+=sub('ATXT',P('<IBBH',form,q,0,l))+sub('VTXT',pairs.tobytes())
        return raw
