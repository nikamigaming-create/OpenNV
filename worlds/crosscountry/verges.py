"""Vegetation, power and salvage along the full journey, from gate to gate.

Each population follows its own habitat (dry wash, woodland, cultivated row).
Sample every plant on the finished grade and place heavy objects only on a
surveyed shoulder. Leave the unseen route just as usable as the visible one.
"""
import random
import math
from . import blasts
from .atlas import M,CELL
from .spurs import lots,backcountry
from .roadside import tolls,STYLE
from .towns import KIT
from .distance import ROCKS,TREES
from .survey_streets import rect

# The three strata are a tall landmark plant, irregular middle growth and
# scattered ground cover. A patch straddles the wind direction.
DESERT=(0xec014,0xec014,0xec019,0xec015,0x11650c,0xe8b32)
PRAIRIE=(0xf9dc1,0xf9dc1,0x11650c,0xec8d3)
LOWLAND=(0xf9dc1,0xf9dc1,0xf9dc1,0x155ad,0x11650c)
PIONEERS=(
 (0xe8a9b,0xe8aa1,0xec8d2,0xec8d3,0xec017),
 (0xe8aa1,0xec8d2,0x11650c,0xec8d3,0x155ad),
 (0xe8a9b,0xec8d3,0x15445,0x11650c,0x155ad),
 (0x11650c,0x155ad,0x11650c,0x15445),
 (0x7df7b,0x155ab,0x7df77,0x15448,0x5dac9),
 (0x155a9,0x7df77,0x15448,0x155ad),
 (0x7df7a,0x7df7b,0x7df77,0x15448),
 (0x15445,0x15448,0x7df77,0x155ad))
BILL=(0xe93a1,0xe93a0,0xe939e,0x178512)

class Shoulder:
    def __init__(self,s):
        self.s=s
        self.t=t=s.terrain
        self.r=r=s.r
        self.rng=random.Random(104729*r.number+r.seed)
        self.pioneers=PIONEERS[r.number-1]
        self.brush=DESERT if r.number<=3 else PRAIRIE if r.number==4 else LOWLAND
        self.trees=STYLE[r.number-1][0]
        self.hazards=list(tolls(t))
        self.extra=[]
        self.stationary=[]
        self.roots={}
        self.source=s.serial
    def safe(self,x,y,radius,clear=280):
        t,r=self.t,self.r
        if t.clearance(x,y)<clear+radius or t.property(x,y,radius) or blasts.dead(t,x,y):return False
        if r.bridge and abs(y-r.bridge)<3180+radius and x*r.side<6970+radius:return False
        if abs(y)>r.mouths-2110-radius:return False
        if any(abs(y-p.y)<2120+radius and abs(x-p.x)<1220+radius for p in self.hazards):return False
        return not any(abs(x-u)<w+radius and abs(y-v)<h+radius for u,v,w,h in self.extra)
    def plant(self,n,x,y,size=1):
        t=self.t
        if t.clearance(x,y)<320 or blasts.dead(t,x,y) or not self.s.legible(x,y):return
        jitter=self.rng.uniform(.8,1.21)*size
        z=t.ground(x,y)
        if z<=self.r.water+9:return
        sunk=3 if n>0x80000 else 11
        if n in TREES:
            # The collider follows the LAND triangles, not a bilinear patch.
            # Bury the root ring, not the canopy, and reject vertical bluffs.
            foot=25*jitter
            bank=[t.ground(x+i*foot,y+j*foot) for i,j in ((0,1),(0,-1),(1,0),(-1,0))]
            if max(bank)-min(bank)>foot*1.83:return
            wide,tall=TREES[n]
            # A stump is mostly roots. On a steep slope they would stand out into the air.
            if tall<2*wide and max(abs(t.ground(x+i*wide*jitter/2,y+j*wide*jitter/2)-z) for i,j in ((0,1),(0,-1),(1,0),(-1,0)))>.22*wide*jitter:return
            z=min(z,*bank)
            bx,by=math.floor(x/352),math.floor(y/352)
            spread=min(159,max(42,TREES[n][0]*jitter*.49))
            if any((x-u)**2+(y-v)**2<(spread+w)**2
                   for i in (bx-1,bx,bx+1) for j in (by-1,by,by+1)
                   for u,v,w in self.roots.get((i,j),())):return
            self.roots.setdefault((bx,by),[]).append((x,y,spread))
        self.s.stat(n,x,y,z-sunk*jitter,yaw=self.rng.randrange(360),scale=jitter)
    def thicket(self,x,y,large=False):
        rng=self.rng
        if not self.safe(x,y,185 if large else 82,328):return
        n=rng.choice(self.trees if large else self.pioneers)
        self.plant(n,x,y,rng.uniform(.74,1.39 if large else 1.08))
        for j in range(rng.randint(2,4)):
            a=rng.uniform(-.67,.67)+self.r.number+.4
            dist=rng.uniform(54,360)*(1 if j%2==0 else -1)
            u,v=x+dist*math.cos(a),y+dist*math.sin(a)
            if not self.safe(u,v,48,304):continue
            k=rng.choice(self.pioneers if large and j==2 else self.brush)
            self.plant(k,u,v,rng.uniform(.49,.97))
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
                for d in (4070,16920,43000,60850):
                    if low and d not in (4070,43000):continue
                    if d==4070 and low and r.number>=4:continue
                    # The signs are two feet out of the ground on level
                    # shoulders. Native posts penetrate uneven embankments.
                    for attempt in range(16):
                        y=approach*(r.mouths-d)+rng.randrange(-780,780)
                        x=t.route(y,low)[0]+r.side*(1 if low else -1)*rng.randrange(1290,2570)
                        yaw=(180 if approach>0 else 0)+rng.randrange(-22,22)
                        if self.grounded(BILL[(r.number+int(low)+approach+d//1000)%4],x,y,yaw,470,152,82,413,115):break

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

    def crop(self):
        r,t,rng=self.r,self.t,self.rng
        if r.number!=4:return
        # Thin surviving irrigated rows along the farm road. Leave little
        # islands of withered stalks between the field and the dust.
        for n,(dx,cy) in enumerate(((1360,69900),(-1630,51100),(-1230,-25800),(1530,-71800))):
            for row in range(6):
                for j in range(29):
                    if rng.random()<.14:continue
                    x=lots(r)[1].x+dx+row*124
                    y=cy+j*144+rng.uniform(-30,30)
                    if not self.safe(x,y,73):continue
                    green=math.sin(j/4+row*.29+n)>.36
                    self.plant(0xea07f if green else 0xea07e,x,y)

    def shoulders(self):
        r,t,rng=self.r,self.t,self.rng
        # Low scrubs press up to the shoulder. Cluster at the first and
        # last mile of each region as well as from junction to junction.
        for low in (True,False):
            for yy in range(-r.mouths+2540,r.mouths-2110,298 if low else 253):
                if rng.random()<.095:continue
                y=yy+rng.uniform(-135,135)
                for side in (1,-1):
                    if rng.random()<.24:continue
                    x=t.route(y,low)[0]+side*rng.uniform(515,1470)
                    self.thicket(x,y)
                if low and abs(t.route(y,True,True)[0]-t.route(y,True)[0])>949:
                    x=t.route(y,True,True)[0]+rng.choice((-1,1))*rng.uniform(580,1390)
                    self.thicket(x,y)
                if not low and abs(t.route(y,False,True)[0]-t.route(y)[0])>323:
                    x=t.route(y,False,True)[0]
                    self.thicket(x+math.copysign(rng.uniform(573,1260),x),y)
                if rng.random()<.71:
                    x=t.route(y,low)[0]+rng.choice((1,-1))*rng.uniform(1560,4750)
                    self.thicket(x,y,True)
        for _,path in backcountry(r):
            for x,y in path[::3]:
                self.thicket(x+rng.choice((-1,1))*rng.uniform(589,2040),y)

    def wooded(self):
        r,t,rng=self.r,self.t,self.rng
        # Higher evergreen ridges for the Ozarks and Coal Country. Leave
        # gaps for the skyline at the river. Canyons frame the dry districts.
        count=(338,380,439,80,1030,605,1156,417)[r.number-1]
        xmin,xmax=r.bounds[0]
        for i in range(count):
            x=rng.uniform(xmin*CELL+720,xmax*CELL-720)
            y=rng.uniform(-r.bound+4220,r.bound-4220)
            if not self.safe(x,y,541,1073):continue
            if rng.random()>.03+1.1*t.thicket(x,y):continue
            n=rng.choice(self.trees)
            if r.number>4 and (r.number<8 or rng.random()<.44):
                # Grove edges follow the drainage. Leave the stony intervening
                # slopes bare. Mix a few smaller windfalls among mature stems.
                moisture=math.sin(y/4671+x/3196+r.seed)+.67*math.cos(y/3021-x/2543)
                if moisture<-.5 and rng.random()<.91:continue
                if r.number==7 and t.ground(x,y)>4480:continue
                self.plant(n,x,y,rng.uniform(.97,1.74))
                size=1 if moisture<-.14 else rng.randrange(2,7)
                if r.number in (6,8):size=max(1,size-2)
                theta=rng.uniform(.24,1.48)
                for k in range(size):
                    u,v=rng.uniform(-668,668),rng.uniform(-310,310)
                    a=x+u*math.cos(theta)-v*math.sin(theta)
                    b=y+v*math.cos(theta)+u*math.sin(theta)
                    if not xmin*CELL+150<a<xmax*CELL-150:continue
                    if not self.safe(a,b,305,816):continue
                    young=rng.choice(self.pioneers if k%3==0 else self.trees)
                    self.plant(young,a,b,rng.uniform(.51,1.16))
                continue
            if r.number==4 or rng.random()>1.15*t.stony(x,y):continue
            model=rng.choice(STYLE[r.number-1][1])
            scale=rng.uniform(1.6,4.6)
            radius=max(ROCKS[model][:2])*scale
            if not self.safe(x,y,radius,615):continue
            if not (xmin*CELL+radius<x<xmax*CELL-radius):continue
            foot=min(t.ground(x,y),*(t.ground(x+radius*math.cos(j*math.pi/8),
                                      y+radius*math.sin(j*math.pi/8)) for j in range(16)))
            self.s.stat(model,x,y,foot-30*scale,yaw=rng.randrange(360),scale=scale)

    def understory(self):
        """Seed the wet strips with clumps, sampled at the final ground point.

        Use an independent stream so a new road does not reroll every marker.
        The sparse shapes near the verge can break sight lines without blocking
        the grade, even in a different worldspace at the same coordinates.
        """
        import numpy as np
        t=self.t
        rng=random.Random(self.r.seed*3001+417)
        target=(1350,1510,1440,2150,1980,2160,1510,1840)[self.r.number-1]
        ys,xs=np.nonzero(t.grass>.13)
        if not len(xs):raise ValueError(self.r.name)
        planted=0
        for attempt in range(6100):
            if planted>=target:break
            index=rng.randrange(len(xs))
            u,v=int(xs[index]),int(ys[index])
            if rng.random()>.31+.76*t.grass[v,u]:continue
            x,y=t.x0+(u-1)*128,t.y0+(v-1)*128
            if not self.r.bounds[0][0]*CELL+384<x<self.r.bounds[0][1]*CELL-384:continue
            if abs(y)>self.r.mouths-1760 or not self.safe(x,y,80,416):continue
            a=rng.uniform(-1.2,1.2)
            k=rng.choice(self.brush)
            for j in range(rng.randint(3,7)):
                d=rng.uniform(-212,212)
                q=x+math.cos(a)*d+rng.uniform(-57,57)
                s=y+math.sin(a)*d+rng.uniform(-57,57)
                if not self.safe(q,s,38,388):continue
                z=t.ground(q,s)
                if z<self.r.water+17:continue
                if max(abs(t.ground(q+i,s+h)-z) for i,h in ((33,0),(-33,0),(0,33),(0,-33)))>17:continue
                sc=rng.uniform(.61,1.39)
                model=k if j!=1 else rng.choice(self.brush)
                self.s.stat(model,q,s,z-4*sc,rng.randrange(360),scale=sc)
                planted+=1
        if planted<target*.9:raise ValueError((self.r.name,'cover',planted,target))

def build(scene):
    v=Shoulder(scene)
    v.shoulder_crashes()
    v.feeder()
    v.crop()
    v.shoulders()
    v.wooded()
    v.understory()
    scene.verge=v.stationary
