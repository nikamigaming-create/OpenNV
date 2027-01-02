"""What stands beside the road along the full journey, from gate to gate: the growth of every land, power and wrecks.

What grows where is said in countries.py. Here every plant gets its place on the finished ground: off the roads, yards and
scenes, out of the way of a road sign, and not between the road and something that a driver should see.
"""
import random
import math
from collections import Counter
import numpy as np
from . import blasts,cliffs,countries
from .atlas import CELL
from .roadside import tolls
from .strewn import along_slope,fallen,lay_beside
from .towns import KIT
from .walkable import models

MOJAVE_BOARDS=0xe93a1,0xe93a0,0xe939e,0x178512
CAPITAL_BOARDS=0x60b9db9,0x60b9dc2,0x60b9dc4,0x60b9dd4,0x60b9dc8,0x60b9dcc,0x60b9dd0,0x60b9dd8,0x60b9dbd
OF_THE_CAPITAL=0,0,1,2,2,3,4,4                  # how many of four billboards come from there, stretch by stretch

AROUND=(0,1),(0,-1),(1,0),(-1,0)
TREE=240                                        # what is taller has a trunk
THIN=.8                                         # how much of the trees and rocks is left out far from the roads
MOST=1982,2026,1857,2116,2131,2170,1994,2116      # the most things in 5 x 5 squares of each stretch with which the game still drew 51 pictures a second
LATER=130                                       # and how many of them come after the plants
LANE=300                                        # from the middle of a road to the near end of a log

class Shoulder:
    def __init__(self,s):
        self.s=s
        self.t=t=s.terrain
        self.r=r=s.r
        self.rng=random.Random(104729*r.number+r.seed)
        self.shut=countries.views(t)
        # Where the back road comes out of a tunnel, strewn.py lays something large.
        across=t.x0+128*(np.arange(t.heights.shape[1])-1)
        self.kept=(np.abs(t.axis[:,None])>r.mouths-5600)&(np.abs(across-t.branch[:,None])<3000)
        self.hazards=list(tolls(t))
        self.extra=[]
        self.stationary=[]
    def safe(self,x,y,radius,clear=280):
        t,r=self.t,self.r
        if t.clearance(x,y)<clear+radius or t.property(x,y,radius) or blasts.dead(t,x,y):return False
        if r.bridge and abs(y-r.bridge)<3180+radius and x*r.side<6970+radius:return False
        if abs(y)>r.mouths-2110-radius:return False
        if any(abs(y-p.y)<2120+radius and abs(x-p.x)<1220+radius for p in self.hazards):return False
        if any(math.hypot(x-a,y-b)<room+radius for a,b,room in self.s.quarters):return False
        return not any(abs(x-u)<w+radius and abs(y-v)<h+radius for u,v,w,h in self.extra)
    def plant(self,n,x,y,size=1,wet=False):
        t=self.t
        z=t.ground(x,y)
        if z<=self.r.water+(-countries.SHALLOW-20 if wet else 9) or not self.s.legible(x,y):return
        tall,wide=models()[n].tall*size,models()[n].wide*size
        sunk=6*size
        if tall>TREE:
            # The collider follows the LAND triangles, not a bilinear patch.
            # Bury the root ring, not the canopy, and reject vertical bluffs.
            foot=25*size
            bank=[t.ground(x+i*foot,y+j*foot) for i,j in AROUND]
            if max(bank)-min(bank)>foot*1.83:return
            z=min(z,*bank)
        elif tall<2*wide and max(abs(t.ground(x+i*wide/2,y+j*wide/2)-z) for i,j in AROUND)>.22*wide:
            return                              # low and broad: on a steep slope one side of it would stand out into the air
        self.s.stat(n,x,y,z-sunk,yaw=self.rng.randrange(360),scale=size)

    def fell(self,n,x,y,size,bearing):
        """Lays a tree down with its top towards the bearing."""
        bearing+=self.rng.uniform(-13,13)
        down=along_slope(self.t,x,y,bearing)
        if down is not None:lay_beside(self.s,n,x,y,self.rng.randrange(360),*fallen(bearing,down),scale=size,sunk=.16)

    def boulder(self,n,x,y,size):
        """Sets a rock down to the lowest ground round it, or a large one would hang out over air on a slope."""
        t,rock=self.t,models()[n]
        span=rock.wide*size
        (west,east),_=self.r.bounds
        if not west*CELL+span<x<east*CELL-span or not self.safe(x,y,span*.8,330):return
        round_it=[t.ground(x+.7*span*math.cos(j*math.pi/4),y+.7*span*math.sin(j*math.pi/4)) for j in range(8)]
        if max(round_it)-min(round_it)>1.1*span:return
        self.s.stat(n,x,y,min(t.ground(x,y),*round_it)-.12*rock.tall*size,yaw=self.rng.randrange(360),scale=size)

    def grounded(self,base,x,y,yaw,w,h,dz,margin=351,drop=10):
        a=math.radians(yaw)
        hw=abs(w*math.cos(a))+abs(h*math.sin(a))
        hh=abs(h*math.cos(a))+abs(w*math.sin(a))
        if any(abs(x-u)<b+hw+57 and abs(y-v)<d+hh+57 for u,v,b,d in self.extra):return False
        z=[]
        for i in (-1,-.5,0,.5,1):
            for j in (-1,0,1):
                xx=x+i*w*math.cos(a)+j*h*math.sin(a)
                yy=y-i*w*math.sin(a)+j*h*math.cos(a)
                if not self.safe(xx,yy,0,margin):return False
                z.append(self.t.ground(xx,yy))
        if max(z)-min(z)>drop:return False
        self.s.stat(base,x,y,min(z)+dz,yaw)
        self.extra.append((x,y,hw,hh))
        self.stationary.append((base,round(x),round(y),round(max(z)-min(z),1)))
        return True
    def shoulder_crashes(self):
        # Leave the approach wide. The broken axles on either shoulder are
        # an invitation to pull off, distinct from a deliberate toll.
        rng,r,t=self.rng,self.r,self.t
        for approach in (1,-1):
            for low in (False,True):
                for j,delta in enumerate((2200,4100,7200,10440,15390,21000,26500,33000,39500,47500,54000)):
                    if low and j in (1,3,7):continue
                    if j in (4,8,10) and rng.random()<.3:continue
                    yy=approach*(r.mouths-delta)
                    side=(1 if (j+int(low))%2 else -1)*approach
                    for attempt in range(11):
                        y=yy+rng.randint(-374,384)
                        x=t.route(y,low)[0]+side*rng.randint(480,760)
                        if not low and abs(t.route(y,False,True)[0]-t.route(y)[0])>160:break
                        name=rng.choice(('tin','shell','lorry','blue','coach','truck','tin'))
                        base,dz,w,h=KIT[name]
                        angle=rng.randrange(-22,23)+(90 if w>h else 0)
                        if not self.grounded(base,x,y,angle,w,h,dz,330):continue
                        for k in range(rng.randrange(2,7)):
                            u=x+side*rng.randint(74,331)
                            v=y+rng.randint(170,620)
                            if not self.safe(u,v,40,372):continue
                            self.s.stat(rng.choice((0x47b31,0xb834d,0x1e009)),u,v,dz=-2,yaw=rng.randrange(360))
                        break
                for n,d in enumerate((4070,16920,43000,60850)):
                    if low and d not in (4070,43000):continue
                    if d==4070 and low and r.number>=4:continue
                    # The signs are two feet out of the ground on level
                    # shoulders. Native posts penetrate uneven embankments.
                    for attempt in range(16):
                        y=approach*(r.mouths-d)+rng.randrange(-780,780)
                        x=t.route(y,low)[0]+r.side*(1 if low else -1)*rng.randrange(1290,2570)
                        yaw=(180 if approach>0 else 0)+rng.randrange(-22,22)
                        k=n+4*int(low)+2*(approach>0)
                        if k%4<OF_THE_CAPITAL[r.number-1]:board=CAPITAL_BOARDS[(k+2*r.number)%9],x,y,yaw+270,111,513,-12     # its front looks another way
                        else:board=MOJAVE_BOARDS[(r.number+k)%4],x,y,yaw,470,152,82
                        if self.grounded(*board,413,115):break

    def feeder(self):
        """The strings of lights that people hung up again: whole near a tunnel, a piece here and there further out."""
        r,t,rng=self.r,self.t,self.rng
        for low in (False,True):
            x=(r.lane if low else 0)+r.side*(840 if low else -815)
            for sign in (1,-1):
                for run in self.level_runs(x,sign):
                    if run[0][0]>12 and rng.random()<.62:continue
                    for n,(_,y,z) in enumerate(run):
                        self.s.stat(0x14da1,x,y,z,-90*sign)
                        self.extra.append((x,y,25,25))
                        if n:self.s.stat(0x1cbee,x,y,run[0][2]+406,-90*sign,scale=1008/1024)

    def level_runs(self,x,sign):
        """Rows of poles that a string can hang between: equally high, 1008 apart, three at least and nine at most."""
        run=[]
        for k in range(75):
            y=sign*(self.r.mouths-2350-1008*k)
            fits=abs(y)>=5400 and self.safe(x,y,142,410)
            z=round(self.t.ground(x,y)/8)*8-4 if fits else 0
            if not fits or len(run)==9 or run and abs(z-run[0][2])>=6:
                if len(run)>=3:yield run
                run=[]
            if fits:run.append((k,y,z))
        if len(run)>=3:yield run

    def lands(self):
        """Every land with everything that stands in it. The brush comes last and only where the game can still draw more."""
        brush=[]
        for n,(land,weight) in enumerate(zip(self.t.country.lands,self.t.country.weights)):
            for k,growth in enumerate((*land.plants,land.fringe)):
                places=self.places(growth,weight,1000*n+100+10*k)
                if growth.low:brush+=[(growth,x,y,land.flood>0) for x,y in places]
                else:
                    for x,y in places:self.sow(growth,x,y,land.flood>0)
        crowd=Crowd(self.s,MOST[self.r.number-1]-LATER)
        by_the_road=[self.t.at(self.t.onroad,x,y)/3000+self.rng.random() for _,x,y,_ in brush]
        for k in sorted(range(len(brush)),key=by_the_road.__getitem__):
            growth,x,y,wet=brush[k]
            if crowd.has_room(x,y):
                before=len(self.s.put)
                self.sow(growth,x,y,wet)
                if len(self.s.put)>before:crowd.add(x,y)

    def places(self,growth,weight,seed):
        """Where a growth stands: on a loose grid, and in rows if somebody planted it."""
        t,r=self.t,self.r
        rng=np.random.default_rng(r.seed*7919+seed)
        chance=weight*t.country.where(growth.where,growth.share,seed)*~self.kept
        if not growth.low:
            # What is far from both roads is seen from far away, where a few of them are as good as many.
            chance=chance*(1-THIN*np.clip((t.onroad-1800)/3000,0,1))*~self.shut
        else:
            chance=chance*(1-np.clip((t.onroad-growth.far)/growth.thins,0,1))
        (west,east),_=r.bounds
        xs,ys=np.meshgrid(np.arange(west*CELL+400,east*CELL-400,growth.row or growth.apart),np.arange(-r.mouths+2200,r.mouths-2200,growth.apart))
        loose=(.05*growth.apart,.12*growth.apart) if growth.row else (.45*growth.apart,.45*growth.apart)
        xs,ys=(a+rng.uniform(-by,by,a.shape) for a,by in zip((xs,ys),loose))
        inside=(xs>west*CELL+300)&(xs<east*CELL-300)
        xs,ys=xs[inside],ys[inside]
        rows=np.rint((ys-t.y0)/128).astype(int)+1
        columns=np.rint((xs-t.x0)/128).astype(int)+1
        taken=rng.random(xs.shape)<chance[rows,columns]
        return zip(xs[taken].tolist(),ys[taken].tolist())

    def sow(self,growth,x,y,wet):
        n=self.rng.choice(growth.models)
        size=self.rng.uniform(*growth.size)
        looks=models()[n]
        # A stump or a heap takes up its whole width, and a tree only the room of its trunk.
        broad=.8*looks.wide*size if looks.tall<2*looks.wide and not growth.low else 0
        if not self.safe(x,y,broad,max(growth.near-91-broad,LANE)):return
        if growth.rock:self.boulder(n,x,y,size)
        elif growth.fallen is not None:self.fell(n,x,y,size,growth.fallen)
        else:self.plant(n,x,y,size,wet)

class Crowd:
    """How many things stand in every 5 x 5 squares, which is what the game has loaded at one time."""
    def __init__(self,scene,most):
        self.most,self.around=most,Counter()
        for x,y in scene.put:self.add(x,y)

    def _windows(self,x,y):
        column,row=math.floor(x/CELL),math.floor(y/CELL)
        return [(column+i,row+j) for i in range(-2,3) for j in range(-2,3)]

    def add(self,x,y):self.around.update(self._windows(x,y))

    def has_room(self,x,y):return all(self.around[window]<self.most for window in self._windows(x,y))

def build(scene):
    cliffs.build(scene)
    v=Shoulder(scene)
    v.extra+=[(x,y,.7*half,.7*half) for x,y,half in scene.cliffs]
    v.shoulder_crashes()
    v.feeder()
    v.lands()
    scene.verge=v.stationary
