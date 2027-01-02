"""What stands beside the road.

Each district keeps four pieces of open ground. Two of them hold a landmark, which is high, stands there on every trip and
shows from afar. Four low sights share each of the others, tied by XESP to four switches, and the roll that lays out the roads
turns on one switch per site: never the one that was there last time. What a trip switches has no far copy, so nothing high may
be among it, or it would pop up once its square is loaded.
Every model is one that Tale of Two Wastelands already loads. A stash waits at each sight.
"""
import math,random
import numpy as np
from .records import sub,P
from .atlas import REGIONS

SITES,DEALS=4,4
ROOM=1650                      # how far a sight may reach from its middle
SMOKE,FIRE=0x71fed,0x17120e
CAR,CAR2,SMALL=0x225e8,0x225fe,0x25fdc
STACKS=(0x469d2,0x469d4,0x469d5,0x469d6);TRAILERS=(0xbafe6,0xbafe8,0xbafeb)
ARMY,HULK,FLAT,WALL,DRUM=0x17221b,0xf237d,0x400dc73,0xbe80b,0x3d5b0
RUBBLE=0x41384
STASH=(0x13a6e9,0x20111db,0x163406)

def switch(r,site,deal):return r.world+0x510+site*DEALS+deal

# Each is (model, along the road, toward the road, lift, turn, then optionally scale, pitch, roll).
def bomber(q):
    yield 0x1067f4,0,0,42,28
    for u,v,a in ((-1240,520,40),(1180,-760,150)):yield 0x10664a,u,v,26,a,1,68,0
    yield 0x10664b,1330,560,-8,205,1,0,14
    for u,v in ((-420,-150),(640,220)):yield SMOKE,u,v,110,0,1.5
    for n in range(6):yield RUBBLE,-300-190*n,-420-150*n,-46-8*n,60*n,.7
def fair(q):
    yield 0xa01115b,0,-420,-12,90
    yield 0xa0040a9,-40,1130,420,180
    for n in range(5):yield 0x10a713,-900+440*n,720+90*(n%2),0,30*n+12
    for u in (-1240,1240):yield DRUM,u,1000,0,0
    yield 0x2a44d,1250,300,1,64
def riverboat(q):
    yield 0xa00ac49,-120,-120,112,8,1.45,4,9
    for u,v,a in ((-1080,620,70),(980,640,-40),(1200,-420,14)):yield 0x453bc,u,v,-10,a,1,0,18
def chapel(q):
    yield 0x3e5de,-520,-240,-5,180
    for a in range(5):
        for b in range(4):
            if q.random()<.86:yield q.choice((0x60a5685,0x60a56ad,0x60c0d00)),260+230*a+q.randint(-22,22),-620+330*b,-6,180+q.randint(-13,13),1,q.randint(-9,9),q.randint(-7,7)
    yield CAR2,220,930,54,75
def monorail(q):
    yield 0xecdd9,-900,-260,800,90
    yield 0xecdd9,1180,-260,800,90
    yield 0x60764bb,120,300,205,74,1,0,24
    yield 0x60764bd,-820,760,216,112,1,0,-15
    yield SMOKE,300,200,180,0,1.4
def relay(q):
    yield 0x15795,-200,-520,1235,20
    yield 0xe6644,860,-260,0,200
    yield 0x2a44d,-820,420,1,102
    for u,v in ((420,520),(520,560),(460,640)):yield DRUM,u,v,0,0
def dish(q):
    yield 0x3002fd5,0,-420,470,q.randrange(360)
    yield ARMY,1080,560,24,250
    yield CAR,-1020,640,54,30
def farm(q):
    yield 0x8f249,-620,-260,-5,150
    yield 0x8f248,520,-520,-6,0
    yield 0x90a26,960,160,20,64,1,0,8
    yield 0x8f24a,1260,-620,-4,190
    yield 0xce9a6,60,560,0,112
def trailers(q):
    yield 0x154b5,60,-820,722,0
    for u,v,a in ((-1050,100,8),(-120,280,-6),(1000,140,94)):yield 0x928f3,u,v,0,a
    yield 0x2a44d,300,900,1,70
    yield CAR,-760,820,54,96
def field_dish(q):
    yield 0xe6644,0,-200,-12,q.randrange(360)
    for n in range(7):
        a=n*.9;yield 0x137bd9,(800+60*n)*math.cos(a),-200+(700+50*n)*math.sin(a),55,n*51
    yield 0x47137,0,-200,240,0,1.6
    yield ARMY,-1080,860,24,60
    yield ARMY,1120,820,24,-58
    for n in range(5):yield WALL,-420+210*n,1120,-2,90
def burned(q):
    yield 0x15467,-1080,-160,171,176
    yield 0x1d401,0,-260,134,182
    yield 0x15467,1080,-180,171,2
    for u,v,a in ((-560,560,88),(420,640,100),(1120,680,70)):yield q.choice((CAR,CAR2)),u,v,54,a
    yield FIRE,1000,-120,40,0,1.4
    yield SMOKE,-1000,-160,150,0,1.5
def derailed(q):
    yield 0x11fc09,-980,240,-14,58,1,0,16
    for n,(u,v,a,lean) in enumerate(((-180,-240,104,0),(520,240,64,12),(1090,-330,118,-78),(140,820,86,82))):yield 0x7d323,u,v,(-8,-10,120,120)[n],a,1,0,lean
    yield SMOKE,-860,200,300,0,1.5
def pileup(q):
    for n in range(17):
        u=-1450+180*n;base=q.choice(STACKS+(CAR,CAR2,CAR,SMALL));yield base,u+q.randint(-50,50),q.randint(-520,620),56 if base!=SMALL else -2,q.randrange(360)
    yield 0x6014e79,-460,-60,8,64
    yield TRAILERS[0],520,-560,5,104
    yield HULK,-900,700,0,130
    for u in (-600,300,900):yield FIRE,u,60,40,0,1.2
    yield SMOKE,300,40,120,0,1.7
def convoy(q):
    for n in range(5):yield (ARMY,ARMY,FLAT,ARMY,HULK)[n],-1300+640*n,120+(-1)**n*90,24 if n<4 else 0,84+(-1)**n*9
    for u in (-900,800):yield 0x10780f,u,-620,2,q.randrange(360)
    for n in range(10):yield WALL,-900+200*n,760,-2,90
    yield FIRE,1250,60,60,0,1.3
def drivein(q):
    yield 0x60b9db9,0,-1150,-6,90,1.55
    for a in range(6):
        for b in range(4):
            if q.random()<.76:base=q.choice((CAR,CAR2,SMALL,CAR));yield base,-1080+430*a,-300+400*b,54 if base!=SMALL else -2,88+q.randint(-9,9)
    yield 0x10a713,1420,500,0,30
def rocket(q):
    yield 0xe8d0e,0,-460,-20,200
    yield 0x928f3,-880,560,0,20
    for u,v,a in ((640,620,82),(1100,420,102)):yield CAR2,u,v,54,a
def memorial(q):
    yield 0x9002d28,0,-300,-8,30,1.25
    for n in range(12):
        a=math.tau*n/12;yield WALL,860*math.cos(a),-300+860*math.sin(a),-2,90-math.degrees(a)+90
    yield 0xf2043,1150,680,0,110,1,0,6
def submarine(q):
    yield 0xa0088ed,0,-200,96,12,1.25,-5,13
    for u,v,a in ((-1080,560,80),(900,760,130)):yield 0x453bd,u,v,-8,a,1,0,-14
def crane(q):
    yield 0xa133d,-540,-460,-6,40
    yield 0xe73b7,640,520,0,120
    for n in range(4):yield RUBBLE,-120+420*n,-520+160*(n%2),-26,90*n,1.2
    yield FLAT,-900,680,24,82
def vertibird(q):
    yield 0x79fed,0,-150,30,q.randrange(360),1,-7,11
    for n in range(5):yield RUBBLE,-700+340*n,-640,-60,70*n,.7
    yield SMOKE,120,-150,190,0,1.7
    yield FIRE,-260,60,50,0,1.3
    for u in (-880,880):yield DRUM,u,520,0,0
def airliner(q):
    yield 0x2010c06,0,-200,-4,24
    yield 0x2010c07,1160,520,30,80
    yield 0x2010e1d,-1150,620,20,130
    yield SMOKE,-300,-300,40,0,1.5
def crater(q):
    yield 0x300a1a0,0,-300,40,q.randrange(360),1.15
    for n in range(8):
        a=math.tau*n/8;yield 0xb2316,1050*math.cos(a),-300+850*math.sin(a),20,45*n,.6
    for u,v,a in ((-1020,740,40),(960,820,140)):yield CAR,u,v,54,a,1,0,9
def boats(q):
    for u,v,a,m in ((-960,-360,40,0x452e6),(260,-520,100,0x452df),(1080,200,160,0x452f7)):yield m,u,v,238,a,1,0,q.choice((-9,8))
    for u,v,a in ((-420,640,80),(620,880,30)):yield 0x45365,u,v,-10,a,1,0,-20
def trestle(q):
    yield 0x3011999,-1000,-260,868,90
    yield 0x7d323,520,-120,120,62,1,0,80
    yield 0x7d323,980,420,-8,100,1,0,6
    for n in range(4):yield RUBBLE,200+260*n,-480,-40,80*n

LANDMARKS=dict(fair=fair,dish=dish,relay=relay,trailers=trailers,crane=crane,monorail=monorail,memorial=memorial,field_dish=field_dish,drivein=drivein,chapel=chapel,farm=farm,trestle=trestle,riverboat=riverboat)
LOW=dict(convoy=convoy,pileup=pileup,crater=crater,derailed=derailed,vertibird=vertibird,airliner=airliner,bomber=bomber,rocket=rocket,burned=burned)
WET=dict(submarine=submarine,boats=boats)
KINDS={**LANDMARKS,**LOW,**WET}

def landmarks(r):
    """Two for each district. The same one comes back six districts on at the earliest, and the riverboat lies where there is water."""
    names=[name for name in LANDMARKS if name!='riverboat'];random.Random(911).shuffle(names);n=2*(r.number-1)
    return ['riverboat' if r.number==2 else names[n%len(names)],names[(n+1)%len(names)]]

def hand(r):
    """The sights of each site: a landmark alone, or four low ones to deal. Landmarks and low ones take turns along the road."""
    q=random.Random(r.seed*911+r.number);low=list(LOW);q.shuffle(low)
    if r.number in (2,6):low=list(WET)+low
    low=low[:2*DEALS];q.shuffle(low);dealt=[low[:DEALS],low[DEALS:]];alone=[[name] for name in landmarks(r)]
    first,second=(alone,dealt) if q.random()<.5 else (dealt,alone)
    return [first[0],second[0],first[1],second[1]]

def ground(scene):
    """The flattest free ground within sight of a road, one piece in each quarter of the district."""
    t,r=scene.terrain,scene.r;h=t.heights.astype('f8')*8;ny,nx=h.shape;x=t.x0+128*(np.arange(nx)-1);y=t.y0+128*(np.arange(ny)-1);k=13
    free=np.minimum(np.minimum(t.parcel,t.lots),1e5);road=t.onroad;taken=np.array(scene.put or [(1e9,1e9)]);out=[];limit=r.mouths-5200
    quarters=[(a,b) for a,b in ((-1.,-.52),(-.46,-.08),(.08,.46),(.52,1.))]
    for lo,hi in quarters:
        best=None
        for j in range(k,ny-k,3):
            if not lo*limit<y[j]<hi*limit:continue
            for i in range(k,nx-k,3):
                d=road[j,i]
                if not ROOM+190<d<ROOM+1350 or free[j,i]<ROOM+120:continue
                p=h[j-k:j+k+1:2,i-k:i+k+1:2];rough=float(p.std())
                score=rough*3+abs(d-ROOM-420)*.12
                if best is None or score<best[0]:
                    n=int((np.hypot(taken[:,0]-x[i],taken[:,1]-y[j])<ROOM).sum());score+=n*9
                    if best is None or score<best[0]:best=(score,rough,n,i,j)
        if best is None:raise ValueError((r.name,'no open ground',lo,hi))
        _,rough,n,i,j=best;gx,gy=road[j,i+3]-road[j,i-3],road[j+3,i]-road[j-3,i];face=math.degrees(math.atan2(-gx,-gy));out.append((float(x[i]),float(y[j]),face))
        print('Sight ground',r.key,round(x[i]),round(y[j]),'uneven',round(rough),'from road',round(float(road[j,i])),'things already there',n,flush=True)
    return out

def build(scene):
    r,t=scene.r,scene.terrain;spots=ground(scene);cards=hand(r);scene.sights=[]
    for site,((x,y,face),names) in enumerate(zip(spots,cards)):
        a=math.radians(face);at=lambda u,v:(x+u*math.cos(a)+v*math.sin(a),y-u*math.sin(a)+v*math.cos(a))
        for deal,name in enumerate(names):
            when=b'';q=random.Random(r.seed*31+site*7+deal)
            if len(names)>1:
                scene.pick(switch(r,site,deal)-r.world,0x34,f'Sight{site}{deal}',0,300+site*40+deal*8,-112,flags=0x800)
                when=sub('XESP',P('<II',switch(r,site,deal),0))
            for base,u,v,lift,turn,*more in KINDS[name](q):
                scale,pitch,roll=(*more,*(1,0,0)[len(more):])
                scene.stat(base,*at(u,v),yaw=(face+turn)%360,dz=lift*(scale if lift>0 else 1),scale=scale,pitch=pitch,roll=roll,extra=when)
            u,v=(q.choice((-1,1))*q.randint(330,620),q.randint(960,1120));scene.stat(q.choice(STASH),*at(u,v),yaw=face+180,dz=0,extra=when)
            scene.sights.append(dict(site=site,deal=deal,name=name,point=[round(x),round(y)],face=round(face)))
        # Nothing that is planted later may grow through any of the four.
        gx=t.x0+128*(np.arange(t.lots.shape[1])-1)[None,:];gy=t.y0+128*(np.arange(t.lots.shape[0])-1)[:,None];np.minimum(t.lots,np.hypot(gx-x,gy-y)-ROOM,out=t.lots)

def deal(r):
    """Script: one new card on every site that is dealt, and a different sky from the last crossing's."""
    k=r.key;code='let fcSum := 0\n'
    for s,names in enumerate(hand(r)):
        if len(names)==1:continue
        unit=DEALS**s
        code+=f'''let fcLast := 9
if eval {k}Sights > 0
    let fcLast := (floor (({k}Sights - 1) / {unit})) % {DEALS}
endif
let fcRoll := GetRandomPercent
let fcRoll := (fcRoll + FCWSeed + {s*7+r.seed}) % {DEALS}
if eval fcRoll == fcLast
    let fcRoll := (fcRoll + 1 + ((GetRandomPercent) % {DEALS-1})) % {DEALS}
endif
let fcSum := fcSum + fcRoll * {unit}
'''
        for d in range(DEALS):code+=f'''if eval fcRoll == {d}
    {k}Sight{s}{d}.Enable
else
    {k}Sight{s}{d}.Disable
endif
'''
    from .skies import weather
    code+=f'''let {k}Sights := fcSum + 1
let fcRoll := GetRandomPercent
let fcRoll := (fcRoll + FCWSeed + {r.seed}) % 4
if eval fcRoll == {k}Skies - 1
    let fcRoll := (fcRoll + 1 + ((GetRandomPercent) % 3)) % 4
endif
let {k}Skies := fcRoll + 1
'''
    for d in range(4):code+=f'''{'if' if d==0 else 'elseif'} eval fcRoll == {d}
    let fcSky := GetFormFromMod "FCTheLongHaul.esp" "{weather(r,d)&0xffffff:06X}"
'''
    return code+'''endif
if eval IsFormValid fcSky
    SetWeather fcSky
endif'''
LOCALS='\nint fcLast\nint fcSum\nref fcSky'
