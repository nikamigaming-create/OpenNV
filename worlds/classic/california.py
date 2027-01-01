"""The road between Sandy Valley and one of the old lands.

A desert valley with two ways through it: the interstate along the hills and a track across a dry lake.
The hand-made places always stand where they are. Eight roadside spots and the rockslide change on every crossing.
"""
import math
import numpy as np
from ..crosscountry.records import sub,rec,ref,marker,P
from .growth import forms,plant
from .ground import Ground,field,smooth,DIRT,SCRUB,BARE,STONY,ROCK,SAND,ASPHALT,CELL
from .source import M
HX,HY=22,9
GATE,FORK,JOIN=83000,62000,-52000
# Along the valley, which way (0 interstate, 1 lake track), side of the road.
SPOTS=((43000,0,1),(23500,0,-1),(-14500,0,1),(-45500,0,-1),(33000,1,1),(14500,1,-1),(-21500,1,1),(-37000,1,-1))
XMARK,HEAD=0x3b,0x34
# The game can leave the grass of one world hanging in the next one. So none grows on the squares that are loaded at a gate.
QUIET=GATE-4*CELL
PASS,END=GATE+1200,HX*CELL-1100           # behind a gate the road leaves through a pass, round a bend, so nobody sees where it stops

class Road:
    """What tells the two roads apart."""
    def __init__(self,campaign):
        first=campaign=='fallout-1';self.first=first;self.key='FCF1' if first else 'FCF2';self.world=self.key+'Road';self.seed=15 if first else 58
        self.title='Interstate 15' if first else 'The Republic Road';self.side=-1 if first else 1
        self.bend=((9000,2600,.4),(21000,1500,2.1)) if first else ((11500,2900,1.9),(26000,1300,.2))
    def high(self,x):
        x=np.asarray(x,'f8');calm=smooth(GATE+4000,GATE-15000,np.abs(x))*(1-smooth(9000,4500,np.abs(x-2500)))
        return calm*sum(a*np.sin(x/l+p) for l,a,p in self.bend)+self.side*np.sign(x)*np.maximum(np.abs(x)-PASS,0)**2/9000
    def low(self,x):
        x=np.asarray(x,'f8');t=smooth(FORK,FORK-19000,x)*smooth(JOIN,JOIN+17000,x)
        return self.high(x)*(1-t)+t*(self.side*14500+900*np.sin(x/6100+1))
    def way(self,x,low):return float(self.low(x) if low else self.high(x))
    def heading(self,x,low):
        """Yaw that lays a model's X axis along the road."""
        return -math.degrees(math.atan2(self.way(x+200,low)-self.way(x-200,low),400))

class Strip(Ground):
    """The valley as terrain. The road bed itself is level from end to end."""
    def __init__(self,road):
        self.key=road.world;self.hx,self.hy=HX,HY;self.x0,self.y0=-HX*CELL,-HY*CELL
        self.x=self.x0+(np.arange(2*HX*32+3)-1)*128.;self.y=self.y0+(np.arange(2*HY*32+3)-1)*128.;X,Y=np.meshgrid(self.x,self.y);self.X,self.Y=X,Y
        xs=np.arange(-HX*CELL-600,HX*CELL+601,600.);inner=np.arange(JOIN,FORK+1,600.)
        class Whole:
            width=height=8;colours=np.full((8,8,3),(150,134,108),'u1')
            def world(self,p):return p
            def map(self,x,y):return np.zeros_like(x)+3,np.zeros_like(y)+3
        land=self.land=Whole();land.said={'roads':[list(zip(xs,road.high(xs)))]};self.road=self._road(X,Y)
        land.said={'roads':[list(zip(inner,road.low(inner)))]};self.track=self._road(X,Y);near=np.minimum(self.road,self.track)
        lake=np.hypot((X-5000)/43000,(Y-road.side*14500)/7600);self.lake=smooth(1.06,.93,lake)
        off=np.abs(Y)/M;edge=np.maximum(smooth(14500,24000,-Y*road.side),smooth(25500,32500,Y*road.side))
        ends=smooth(GATE-3000,GATE+5500,np.abs(X))*smooth(8,40,self.road);cut=np.exp(-((X+30000)/5200)**2)*smooth(9,34,self.road)*smooth(15000,8000,Y*road.side)
        big=field(X/9500,Y/9500,road.seed);fine=field(X/1900,Y/1900,road.seed+3);z=(field(X/1100,Y/1100,8)-.5)*1.6
        z=z+smooth(9,42,near)*(big*5-1.6+(fine-.5)*2.2);z=z+edge*(20+62*big+15*fine)+ends*(17+22*fine)+cut*(17+13*fine)
        z=z*(1-self.lake)-self.lake*1.1;z=z*smooth(7.5,17,self.road)*(smooth(3,11,self.track)*(1-self.lake)+self.lake)
        self.places=stops(road);self.town=np.full(X.shape,1e6,'f4')
        for name,x,y,rx,ry,_ in self.places:
            d=np.maximum(np.abs(X-x)/M-rx,np.abs(Y-y)/M-ry);self.town=np.minimum(self.town,d);z=z*smooth(0,14,d)
        self.heights=np.rint(z*M/8-smooth(8.2,7.2,self.road)*1.6).astype('i4');self.level={};self._climb();self._paint(z);self._valley();self.land=None;del self.X,self.Y
    def _valley(self):
        wear=smooth(3.4,1.4,self.track);self.sand=np.maximum(self.sand,self.lake*.92);self.scrub*=(1-self.lake)*(1-wear);self.stony*=1-self.lake;self.rock*=1-self.lake
        pale=self.color.astype('f4');pale+=(np.array([250,240,215])-pale)*(self.lake*.6)[...,None];pale*=(1-.2*wear)[...,None];self.color=np.clip(pale,40,255).astype('u1')
        bare=self.scrub*smooth(QUIET,QUIET+2400,np.abs(self.X));self.layers=((DIRT,None),(SCRUB,self.scrub-bare),(BARE,bare),(STONY,self.stony),(ROCK,self.rock),(SAND,self.sand),(ASPHALT,self.tar))
    def grows(self,x,y):
        """On the slopes and the plain, and neither on the dry lake nor on the lower track."""
        i=np.clip(np.rint((x-self.x0)/128).astype(int)+1,0,len(self.x)-1);j=np.clip(np.rint((y-self.y0)/128).astype(int)+1,0,len(self.y)-1)
        return (np.abs(x)<END)&(np.abs(y)<HY*CELL-300)&(self.lake[j,i]<.05)&(self.track[j,i]>5.5)

def stops(road):
    """Name, middle, half extents in metres, map icon."""
    s=road.side;y=lambda x:road.way(x,0)
    return (('State Line Inspection',60500,y(60500)-s*700,24,17,3),('Mercury Stop',2500,-s*1500,50,31,3),('The Dead Convoy',-7000,road.way(-7000,1),30,14,3),
            ('Water Caravan Camp' if road.first else 'Republic Ranch',-65000,y(-65000)-s*1650,34,26,1))

class Scene:
    """Collects the records of one valley."""
    def __init__(self,road,g,base):
        self.road,self.g=road,g;self.fixed=bytearray();self.loose=[];self.next=base;self.known=forms();self.groups={};self.actors=[];self.crates=[];self.missing=set()
    def id(self):self.next+=1;return self.next
    def base(self,name):
        if isinstance(name,int):return name
        got=self.known.get(name+'.nif')
        if not got:self.missing.add(name);return None
        return got[0]
    def put(self,name,x,y,yaw=0,dz=0,scale=1,group=None,z=None,**kw):
        base=self.base(name)
        if base is None:return
        z=float(self.g.z(x,y)) if z is None else z;extra=sub('XESP',P('<II',self.groups[group],0)) if group else b''
        self.loose.append((x,y,ref(self.id(),base,(x,y,z+dz),yaw%360,scale=scale,extra=extra,flags=0x800 if group else 0,**kw)))
    def group(self,name):
        i=self.groups[name]=self.id();self.fixed+=ref(i,XMARK,(0,0,-900),name=name,persist=True,flags=0x800);return name
    def actor(self,base,x,y,yaw,name,kind='ACHR',group=None):
        z=float(self.g.z(x,y))+12;self.fixed+=ref(self.id(),HEAD,(x,y,z),yaw,name=name+'Home',persist=True)
        self.fixed+=ref(self.id(),base,(x,y,z),yaw,name=name,persist=True,kind=kind,flags=0x800 if group else 0)
        if group:self.actors.append((group,name))
    def crate(self,base,x,y,yaw,name,group=None):
        z=float(self.g.z(x,y));extra=sub('XESP',P('<II',self.groups[group],0)) if group else b''
        self.fixed+=ref(self.id(),base,(x,y,z+2),yaw,name=name,persist=True,extra=extra,flags=0x800 if group else 0);self.crates.append(name)
    def around(self,x,low,side):
        """A frame beside the road: u along it, v away from it."""
        y=self.road.way(x,low);a=math.radians(self.road.heading(x,low));c,s=math.cos(a),-math.sin(a)
        return lambda u,v:(x+c*u-s*v*side,y+s*u+c*v*side)

SAND_BAG,JERSEY,ROADBLOCK='clutter/sandbag/sandbag_straight01','architecture/paradisefalls/parkinglot/jerseybarricade01','clutter/junk/roadblock01'
CAR,TRUCK,TRAILER,CAMPER='vehicles/carhulk0%d','dlcanch/vehicles/dlcanchtruckhulk05static','vehicles/trucktrailer0%d','vehicles/camper01'
FIRE,TENT='clutter/camps/campfire01','architecture/bittersprings/nv_bs-refugee-tent'
MILITARY,HOUSEHOLD,TOOLS,SUITCASE=0xe7667,0xccf97,0x4525d,0xa9e65
RAIDERS=(0xf1c7b,0xf1c7c,0xf1c7d);BEASTS=((0x3a6fc,'scorpions'),(0x101440,'geckos'),(0x3a6fa,'ghouls'),(0x104162,'coyotes'))

def build(road,g,base):
    s=Scene(road,g,base);key=road.key;rng=np.random.default_rng(road.seed);side=road.side
    # The old tarmac, one tile after another along the bend.
    x=-float(GATE)-1500;n=0
    while x<GATE+1500:
        yaw=road.heading(x,0);s.put(0x1dd45 if rng.random()<.6 else 0x1ee8f,x,road.way(x,0),yaw,z=float(n%2)-1);x+=1015*math.cos(math.radians(yaw));n+=1
    for i,x in enumerate(np.arange(-GATE+1200,GATE,2350)):
        if abs(x-2500)<4200:continue
        at=s.around(float(x),0,-side)
        s.put(0x22608 if i%3 else 0x22609,*at(0,760),road.heading(float(x),0)+90,-6,roll=float(rng.uniform(-6,6)))
    state_line(s);mercury(s);convoy(s);(camp if road.first else ranch)(s);the_cut(s);[spot(s,n,*row,rng) for n,row in enumerate(SPOTS)];signs(s,rng)
    # Last, so that whatever a script knows by its number keeps it.
    passes(s);(leaving_town if road.first else mended)(s);(overpass if road.first else customs)(s)
    growth(s)
    for name,x,y,_,_,icon in g.places:s.fixed+=marker(s.id(),name,(x,y,float(g.z(x,y))+60),icon=icon)
    return s

def growth(s):
    """The same plants and rocks as in the open country of the old lands, clear of everything that was put here by hand."""
    spots=np.array([(x,y) for x,y,_ in s.loose])
    used=lambda x,y,metres:(np.abs(spots-(x,y)).max(1)<(metres+2)*M).any()
    for form,x,y,z,yaw,size in plant(s.g,used):s.put(form,x,y,yaw,z=z,scale=size)

def signs(s,rng):
    road,side=s.road,s.road.side
    for x,name in ((71000,'clutter/signnv/nvhighwaysigns/nvsignhighwayi15_01'),(14500,'clutter/signnv/nvhighwaysigns/nvsignhighwayi15_02'),(-48500,'clutter/signnv/nvhighwaysigns/nvsignhighwayi15_01')):
        s.put(name,*s.around(x,0,side)(0,560),road.heading(x,0)+90)
    for x,name in ((52000,'clutter/billboards/billboard01a'),(12500,'clutter/billboards/billboard02a'),(-19000,'clutter/billboards/billboard03a'),(-56000,'clutter/billboards/billboard01b')):
        s.put(name,*s.around(x,0,-side)(0,1500),road.heading(x,0)+float(rng.uniform(-14,14)))

def state_line(s):
    """Nobody has checked a trunk for fruit here in two hundred years."""
    _,x,y,*_=s.g.places[0];side=-s.road.side;at=s.around(x,0,side)
    s.put('architecture/hooverdam/nvhooverdamsecuritycheckpoint',*at(0,1150),s.road.heading(x,0));s.put('architecture/wasteland/repconcheckpointgate',*at(900,760),s.road.heading(x,0)+90)
    for u,v in ((-700,330),(-560,330),(-420,330),(500,-330),(640,-330),(780,-330)):s.put(JERSEY,*at(u,v),s.road.heading(x,0)+90)
    for u,v,a in ((-900,520,0),(-1200,560,20),(1000,-520,5)):s.put(SAND_BAG,*at(u,v),s.road.heading(x,0)+90+a)
    s.put('architecture/ncr/ncr_guardtower01',*at(-1150,1200),30);s.put(TRAILER%1,*at(1500,-820),s.road.heading(x,0)+7);s.put(CAMPER,*at(1450,1000),64);s.put(CAR%2,*at(2150,-250),s.road.heading(x,0)+12,54);s.put(CAR%1,*at(2650,-240),s.road.heading(x,0)-6,54);s.put(CAR%3,*at(3200,-260),s.road.heading(x,0)+3,54)
    s.put('clutter/junk/tirestack01',*at(-300,760),0,76);s.crate(SUITCASE,*at(2330,-90),20,s.road.key+'BoxLine');s.crate(TOOLS,*at(1180,1180),140,s.road.key+'BoxCamper')

def mercury(s):
    """A gas station, a motel and a sign you can see from the lake."""
    _,x,y,*_=s.g.places[1];d=-s.road.side;f=0 if d>0 else 180
    def at(u,v):return x+u*d,y+v*d
    s.put('architecture/novac/novac_gasstationanv',*at(-1500,-150),f);s.put('architecture/generic/poseidongasstationsign',*at(-700,-820),f+90);s.put('architecture/novac/novac_motel02',*at(1500,-300),f+90)
    # The freestanding soda sign has a footing. The casino diner plaque
    # needs a wall and the old diner sign has no STAT in New Vegas.
    s.put('architecture/sunsets/sssign', *at(300, -760), f + 90)
    s.put('architecture/wasteland/watertower01', *at(-2700, 1400), f, 960)
    s.put('clutter/farm/windmill01_nv', *at(2700, 1500), f + 35)
    for u,v,a in ((300,900,12),(950,1150,-30),(-400,1250,80)):s.put(CAMPER,*at(u,v),f+a)
    for n,(u,v,a) in enumerate(((-300,-300,20),(350,-150,95),(-2350,-500,-8),(2300,-900,40))):s.put(CAR%(n%3+1),*at(u,v),f+a,54)
    s.put(TRUCK,*at(-2500,-950),f+4);s.put(FIRE,*at(330,520),0,6);s.put('clutter/junk/tirepile01',*at(-2200,250),20,58)
    s.crate(HOUSEHOLD,*at(620,820),f+40,s.road.key+'BoxMotel');s.crate(TOOLS,*at(-2050,-420),f,s.road.key+'BoxPumps')

def convoy(s):
    """It left the road to go round something. The lake was wet that year."""
    _,x,y,*_=s.g.places[2]
    for n in range(6):
        u=-3100+n*1250;v=130*math.sin(n*2.2)
        s.put(TRAILER%(n+1),x+u,y+420+v,(-9,4,17,-3,8,-22)[n],(-46,-70,-30,-92,-58,-36)[n],roll=(5,-3,11,-6,4,-14)[n])
        if n%2==0:s.put(TRUCK,x+u-820,y+400+v,(-14,9,2)[n//2],-52,roll=(6,-8,4)[n//2])
    for u,v,a in ((-1500,-700,30),(600,-900,200),(2300,-620,115)):s.put('clutter/skeleton/brahminribcage',x+u,y+v,a,14)
    s.crate(MILITARY,x-1900,y+60,30,s.road.key+'BoxConvoyA');s.crate(MILITARY,x+700,y+20,-50,s.road.key+'BoxConvoyB')
    for n in range(2):s.actor(0x3a6fc,x-600+n*1700,y+1500,90,f'{s.road.key}Nest{n}','ACRE')

def camp(s):
    """The Hub's water merchants stop here before the climb."""
    _,x,y,*_=s.g.places[3];d=-s.road.side
    for u,v,a in ((-1100,600,20),(-150,1050,-10),(900,650,160)):s.put(TENT,x+u,y+v*d,a,14)
    s.put('architecture/generic/nvgreatkhantent02',x+1850,y+200*d,-35);s.put(FIRE,x-60,y+240*d,0,6);s.put('clutter/farm/windmill01_nv',x-2100,y+1200*d,70);s.put('architecture/wasteland/watertower01',x+2350,y+1500*d,0,960)
    for u,v,a in ((-1800,-420,8),(1700,-560,172)):s.put(TRAILER%4 if u<0 else CAMPER,x+u,y+v*d,a)
    for n,(b,u,v) in enumerate(((0xa4e5d,-700,-250),(0xa4e5e,-420,-420),(0xff5e5,560,-300))):s.actor(b,x+u,y+v*d,40*n,f'{s.road.key}Brahmin{n}','ACRE')
    for n,(u,v) in enumerate(((160,420),(-260,430),(1000,-150))):s.actor((0x302ca,0x3a586,0x302ca)[n],x+u,y+v*d,200-90*n,f'{s.road.key}Merchant{n}')
    s.crate(HOUSEHOLD,x-420,y+880*d,15,s.road.key+'BoxCamp')

def ranch(s):
    """Brahmin, a tower and a flag: the Republic starts with a fence."""
    _,x,y,*_=s.g.places[3];d=-s.road.side
    s.put('architecture/noso/nv_noso_ranchhouse01',x-1300,y+700*d,90);s.put('architecture/ncr/spinningwindmill',x+300,y+1500*d,25);s.put('architecture/wasteland/watertower01',x-2300,y+1500*d,0,960);s.put('architecture/ncr/ncr_guardtower01',x+2250,y-500*d,200)
    s.put(TENT,x+1900,y+700*d,95,14);s.put(FIRE,x+1500,y+150*d,0,6);s.put('clutter/flags/nv_ncr_flag_static',x+2250,y-880*d,0,520)
    for n in range(6):
        for e in (0,1):s.put('clutter/junk/roadblock01',x-350+n*230,y+(150+e*950)*d,90)
    for n in range(4):
        for e in (0,1):s.put('clutter/junk/roadblock01',x-480+e*1420,y+(270+n*230)*d,0)
    for n in range(4):s.actor(0xcaff8,x-150+n*270,y+(420+(n%2)*330)*d,70*n,f'{s.road.key}Brahmin{n}','ACRE')
    for n,(u,v) in enumerate(((1650,380),(1300,-300),(2000,-150))):s.actor(0x1543e0,x+u,y+v*d,150*n,f'{s.road.key}Patrol{n}')
    s.crate(HOUSEHOLD,x-700,y+260*d,75,s.road.key+'BoxRanch')

def the_cut(s):
    """The interstate squeezes through a hill here. Some trips the hill has come down."""
    rocks=['landscape/nv_rocks/nvn_rockcanyon%02d'%n for n in (1,3,7,8,14)];rng=np.random.default_rng(s.road.seed+9)
    for n in range(22):
        at=s.around(float(-35500+n*520),0,1 if n%2 else -1);s.put(rocks[n%5],*at(0,float(rng.uniform(1150,1750))),float(rng.uniform(0,360)),-70,scale=float(rng.uniform(.9,1.6)))
    for k in (0,1):
        slide=s.group(f'{s.road.key}Slide{k}M');low=k==1;x=-30500 if not low else -30000
        if not low:
            for n in range(9):s.put(rocks[n%5],*s.around(float(x+rng.uniform(-420,420)),0,1)(0,float(-1050+n*262)),float(rng.uniform(0,360)),-60,scale=float(rng.uniform(.75,1.15)),group=slide)
        else:
            for n in range(7):s.put(TRAILER%(n%6+1) if n%2 else TRUCK,*s.around(x,1,1)(float(rng.uniform(-300,300)),-1500+n*500),float(80+rng.uniform(-14,14)),-25,group=slide)
        for u in (-9000,9000):
            at=s.around(float(x+u),low,1)
            for v in (-190,0,190):s.put(ROADBLOCK,*at(0,v+(420 if v==0 else 420)),s.road.heading(float(x+u),low),group=slide)

def spot(s,n,x,low,side,rng):
    """One roadside spot, four different things that may be there."""
    k=f'{s.road.key}Spot{n}';at=s.around(float(x),low,side);yaw=s.road.heading(float(x),low)
    a=s.group(k+'V0')     # somebody camped here and left something
    s.put(TENT,*at(-260,980),yaw+15,14,group=a);s.put(FIRE,*at(230,760),0,6,group=a);s.put(CAR%(n%3+1),*at(620,1050),yaw+60,54,group=a);s.crate(HOUSEHOLD,*at(330,1010),yaw+200,k+'Box0',a)
    b=s.group(k+'V1')     # a toll nobody voted for
    for u,v in ((-420,520),(-420,840),(380,560)):s.put(SAND_BAG,*at(u,v),yaw+(0 if u<0 else 12),group=b)
    s.put(CAR%((n+1)%3+1),*at(0,-430),yaw+38,54,group=b);s.put(CAMPER,*at(-1000,1080),yaw+70,group=b);s.put(0x1dd62,*at(-120,700),0,group=b);s.crate(MILITARY,*at(-820,820),yaw+80,k+'Box1',b)
    for m in range(3):s.actor(RAIDERS[(n+m)%3],*at((-560,-150,360)[m],(700,930,820)[m]),yaw+90,f'{k}Raider{m}',group=b)
    c=s.group(k+'V2')     # something else lives here now
    base,_=BEASTS[(n+s.road.seed)%4];s.put('clutter/skeleton/brahminribcage',*at(120,640),yaw+40,16,group=c);s.put('clutter/skeleton/brahminskull',*at(200,570),yaw,10,group=c);s.put(CAR%(n%3+1),*at(-150,1000),yaw-25,54,group=c);s.crate(SUITCASE,*at(60,900),yaw,k+'Box2',c)
    for m in range(3):s.actor(base,*at(-500+m*470,1250+(m%2)*260),yaw+180,f'{k}Beast{m}','ACRE',group=c)
    d=s.group(k+'V3')     # the crash that closed a lane
    s.put(TRAILER%(n%6+1),*at(-150,250),yaw+27,-4,group=d,roll=0.);s.put(TRUCK,*at(730,120),yaw-16,group=d);s.put(CAR%3,*at(1250,380),yaw+70,54,group=d)
    for u in (-1500,1900):s.put(ROADBLOCK,*at(u,130),yaw,group=d)
    s.crate(TOOLS,*at(520,560),yaw+15,k+'Box3',d)

CLIFFS=['landscape/nv_rocks/nvn_cliffcanyonl0%d'%n for n in (1,2,3)]
def passes(s):
    """Both ways out of the valley: rock on either hand, and the old tarmac going on round the bend."""
    rng=np.random.default_rng(s.road.seed+31)
    for way in (1,-1):
        x=float(GATE)+1500-(1500%1015)+1015;n=0
        while x<END:
            yaw=s.road.heading(way*x,0);s.put(0x1dd45,way*x,s.road.way(way*x,0),yaw,z=float(n%2)-1);x+=1015*math.cos(math.radians(yaw));n+=1
        for k,x in enumerate(np.arange(GATE-3600,END-2200,950)):
            for side in (1,-1):
                at=s.around(way*float(x),0,side);v=float(rng.uniform(1900,2350)) if x>GATE else float(rng.uniform(2500,3300))
                s.put(CLIFFS[(k+(side>0))%3],*at(float(rng.uniform(-200,200)),v),s.road.heading(way*float(x),0)+(0 if side>0 else 180)+float(rng.uniform(-16,16)),60,scale=float(rng.uniform(1.,1.45)))
                if rng.random()<.75:s.put('landscape/nv_rocks/nvn_rockcanyon%02d'%(1,3,7,8,14)[int(rng.integers(5))],*at(float(rng.uniform(-400,400)),v-900),float(rng.uniform(0,360)),-90,scale=float(rng.uniform(.6,1.1)))

def leaving_town(s):
    """Interstate 15, the way out of Los Angeles on the last afternoon. Everybody had the same idea, and nobody got as far as the sign."""
    rng=np.random.default_rng(77)
    for n in range(34):
        x=GATE-2600-330*n-float(rng.uniform(0,90));side=1 if n%2 else -1;at=s.around(x,0,side);lane=470+(210 if n%3==0 else 0)
        if n%11==6:s.put(TRUCK,*at(0,lane+60),s.road.heading(x,0)+float(rng.uniform(-7,7)),-52);continue
        s.put(CAR%(n%3+1),*at(0,lane),s.road.heading(x,0)+180*(n%7==3)+float(rng.uniform(-11,11)),54)
    for n in range(7):s.put('clutter/skeleton/skeleton'+('male' if n%2 else 'female')+'50scasual',*s.around(GATE-2900-1450*n,0,1)(0,820+90*(n%3)),float(rng.uniform(0,360)),3)
    s.put('architecture/wasteland/watertower01',*s.around(GATE-7400,0,1)(0,1700),0,960,roll=6.)

def overpass(s):
    """The end of the freeway: what is left of it crosses overhead, and under it somebody from Vault 13 stopped to rest."""
    x=-GATE+3300;y=s.road.way(x,0)
    for n,(v,size,lean) in enumerate(((0,1.,0.),(4900,1.,0.),(-4800,.97,-3.))):s.put('architecture/wasteland/highway/overpasssectionlo01',x-300*abs(n%3),y+v-830,93+2*n,-40,scale=size,roll=lean)
    at=s.around(x-900,0,1);s.put('clutter/skeleton/skeletonmale50scasual',*at(0,640),30,3);s.put('clutter/camps/campfire01',*at(120,700),0,6);s.put(TENT,*at(-260,1000),40,14)
    for u,v,a in ((900,-620,12),(1500,-700,-22),(2300,650,8)):s.put(TRAILER%2 if u<2000 else CAMPER,*s.around(x+u,0,1)(0,v),a)
    for n in range(4):s.put('clutter/skeleton/brahminribcage',*s.around(x+1200+500*n,0,1)(0,-1000 if n%2 else 900),70*n,14)
    s.put('architecture/wasteland/nv_signstatecal',*s.around(x+2400,0,1)(0,620),270,8)

def mended(s):
    """The Republic Road starts as a promise: straight poles, furrows, flags. The crossed-out number is the days without a raid."""
    for n in range(9):
        x=GATE-2200-1150*n
        for side in (1,-1):
            if n%2==0:s.put('clutter/flags/nv_ncr_flag_static',*s.around(x,0,side)(0,540),s.road.heading(x,0)+90,0)
        for row in range(7):s.put('landscape/cropfurrowlongnv',*s.around(x,0,1)(0,1150+150*row),s.road.heading(x,0)+90,4)
    s.put('architecture/ncr/spinningwindmill',*s.around(GATE-3500,0,1)(0,2500),30);s.put('architecture/ncr/spinningwindmill',*s.around(GATE-6900,0,-1)(0,1500),200)
    s.put('architecture/noso/nv_noso_ranchhouse01',*s.around(GATE-5600,0,-1)(0,1700),20);s.put('architecture/ncr/ncr_guardtower01',*s.around(GATE-4200,0,-1)(0,980),40)
    s.put('vehicles/truckarmy02static',*s.around(GATE-8200,0,1)(0,560),s.road.heading(GATE-8200,0),24)

def customs(s):
    """The Republic's border post. The form needs three stamps, and the clerk with the third went to lunch some years ago."""
    x=-GATE+3000;h=s.road.heading(x,0)
    for side in (1,-1):
        at=s.around(x,0,side);s.put('architecture/ncr/ncr_guardtower01',*at(0,1050),h+90*side);s.put('clutter/flags/nv_ncr_flag_static',*at(420,560),h+90)
        for u,v in ((0,520),(0,690),(-620,520),(-620,690)):s.put(SAND_BAG,*at(u,v),h+90)
    s.put('architecture/mojaveoutpost/nv_mojoutpost_statue01',*s.around(x-1500,0,1)(0,1150),h+180);s.put('architecture/wasteland/repconcheckpointgate',*s.around(x+500,0,1)(0,700),h+90)
    at=s.around(x+900,0,-1);s.put(TENT,*at(0,1050),h,14)
    for n in range(6):s.put('clutter/skeleton/skeleton'+('male' if n%2 else 'female')+'50scasual',*at(150+190*n,700),h+90,3)
    s.put('vehicles/truckarmy02static',*s.around(x+2500,0,1)(0,640),h+8,24);s.put('architecture/wasteland/nv_signstatecal',*s.around(x+3600,0,1)(0,620),270,8)
