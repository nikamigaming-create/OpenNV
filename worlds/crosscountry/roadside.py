"""Highway set pieces and region-specific verges. Nothing sits on a prop floor."""
import math
import random
from .atlas import CELL,M,WHOLE,PATCHED
from .gates import STASH
from .records import *
from .towns import KIT
from .distance import ROCKS

TRACK,RAILHEAD=0x6253c,38                # the game's railway track, sunk until its rail heads meet the wheels

STYLE=(
 ((0xe8a9b,0xec8d3,0x11650c,0x11650c,0xe8b32),(0x11987c,0x11987b,0x11988a),.29),
 ((0xe8aa1,0xec8d2,0x11650c,0xe8b32),(0x11987c,0x119883,0x11987b),.32),
 ((0x11650c,0xe8b32,0x15448,0xec8d3),(0x11987b,0x11987c,0x119883),.38),
 ((0x11650c,0x11650c,0x155ad,0x15445),(0x11988a,0x11987b),.06),
 ((0x155ab,0x7df7b,0x7df7a,0x7df7a,0x5dac9,0x15448),(0x119883,0x11988a),.22),
 ((0x155a9,0x7df7a,0x15448,0x5dac9,0x155ad),(0x11987b,0x119883),.18),
 ((0x7df7a,0x7df7b,0x7df7a,0x155a9,0x15448),(0x11987c,0x119883,0x11988a),.43),
 ((0x155ab,0x155a9,0x15445,0x15448,0x155ad),(0x11988a,0x11987c),.18),
)
NAMES=(('West Fork','Mill Crest'),('Toll Booth','East Abutment'),
       ('Rock Cut','Signal Gantry'),('Water Tower','Blind Bend'),('Toll Interchange','Scrap Barricade'),
       ('Bridge Toll','Louisville Viaduct'),('Tipple Ramp','Tunnel Mouth'),('Checkpoint','Burned Interchange'))
# Pick level shelves at build time. Keep the hazard scripts and the road
# register on the same landmarks when a designer edits a curve.
def tolls(t):
    r=t.r
    for side,target in ((1,.4),(-1,.71)):
        choices=[]
        for p in t.parts:
            if p.base not in (WHOLE,PATCHED) or p.y*side<=0:continue
            if abs(p.y)>r.fork-5400 or abs(p.y)<20800:continue
            if any(t.route(p.y+delta,False,v)!=(p.x,p.z)
                   for delta in range(-2176,2177,128) for v in (0,1)):continue
            if abs(abs(p.y)-(r.half-16)*M)<2450:continue
            choices.append(p)
        yield min(choices,key=lambda p:abs(p.y*side-target*r.bound))

def rubble(scene,model,x,y,yaw,*,lift=0,scale=1,**kw):
    base,dz,*_=KIT[model]
    scene.stat(base,x,y,yaw=yaw,dz=dz*scale+lift,scale=scale,**kw)

def checkpoint(scene,idx,p):
    r=scene.r
    x,y,z=p.x,p.y,p.z
    direction=(-1)**(r.number+idx)
    key=0x100+idx*0x30
    label='North' if not idx else 'South'
    # Local X mirror keeps the bypass lane on the opposite side of each
    # wreck. The hard route leaves a real lane for a careful driver.
    def point(dx,dy,dz=0):return x+direction*dx,y+dy,z+dz
    def block(name,dx,dy,yaw,tilt=0):
        i,dz,w,h=KIT[name]
        a=yaw*direction
        sx,sy,_=point(dx,dy)
        level=scene.terrain.ground(sx,sy) if abs(dx)>348 else z+8
        scene.stat(i,sx,sy,level+dz,a,roll=tilt)
        c,s=abs(math.cos(math.radians(a))),abs(math.sin(math.radians(a)))
        hw,hh=c*w+s*h,s*w+c*h
        scene.sites.append((sx-hw,sx+hw,sy-hh,sy+hh))
    scene.pick(key,0x34,label,*point(0,0,22))
    # The locker mesh opens toward local -Y. Point its doors at traffic.
    scene.pick(key+1,SELF+0xa00+STASH,label+'Freight',*point(-480,32),-90*direction)
    scene.pick(key+2,0x34,label+'Shoulder',*point(-590,349,19))
    scene.path(*point(0,0,10),1536,3712)
    style=(r.number+3*idx)%5
    if style==0:
        block('shell',361,-465,16)
        block('coach',375,375,-12)
        block('tin',-465,972,117)
    elif style==1:
        block('lorry',475,-805,106)
        block('freight',435,244,78)
        block('blue',-526,815,102)
    elif style==2:
        block('blue',300,-60,73)
        block('motor',-502,-1330,-103)
        block('tires',491,-790,11)
    elif style==3:
        block('fire',456,612,75)
        block('coach',364,-360,-8)
        block('tin',-407,960,91)
    else:
        block('tin',398,-456,41)
        block('blue',350,672,66)
        block('truck',-513,-973,89)
    block('crate',-494,-202,6)
    block('drum',-573,-294,9)
    for d in (1,-1):
        scene.sign(0x1104,x+490*d,y-2410*d,0 if d==1 else 180)
        scene.stat(0xbe80b,*point(285,1440*d,4),90)
        scene.stat(0x1dd62,*point(436,1420*d))
        scene.stat(0x213f2,*point(-425,480*d,-1),90)
    scene.stat(0x3d5b0,*point(590,0))
    scene.stat(0x13acb4,*point(590,0,100),45+22*style,scale=.77+.08*style)
    scene.stat(0x71fed,*point(580,0,100),12,scale=1.2)
    # The sheriff and their relief stay clear of the lethal groups. All
    # encounter refs have stable homes, so a new trip need not spawn copies.
    spawns=((-566,278),(-417,-670),(428,1090),(563,-1248),(-524,1455))
    for i,(dx,dy) in enumerate(spawns):
        scene.pick(key+5+i,0x34,label+'Home'+str(i),*point(dx,dy,16))
        base=((0xcea9a,0xcea9d,0xcea9e,0xcea9f,0xceaa0)[(r.number+i)%5] if i<2 else
              (0xceaa3,0xceaa5,0xceaa6,0xceaa7,0xceaa8,0xceaa9)[(i+r.number)%6])
        scene.pick(key+12+i,base,label+'Gun'+str(i),*point(dx,dy,16),
                   90*direction if dx<0 else -90*direction,kind='ACHR',flags=0x800)
    scene.pick(key+19,0x225e8,label+'Block',*point(-267,1650,53),88*direction,flags=0x800)
    scene.pick(key+20,0x171b60,label+'Flame',*point(-295,1600,98),12,flags=0x800)
    scene.pick(key+21,0x71fed,label+'Smoke',*point(-295,1600,193),90,flags=0x800)

def scenery(scene):
    r=scene.r
    t=scene.terrain
    rng=random.Random(r.seed*447)
    veg,cliffs,density=STYLE[r.number-1]
    protected=[(p.x,p.y) for p in tolls(t)]
    for i,p in enumerate(tolls(t)):checkpoint(scene,i,p)
    # Wilderness groups sit close enough to frame the highway without blocking lanes.
    for low in (False,True):
        step=245 if r.number in (5,7) else 275
        for y in range(-r.fork+2250,r.fork-2250,step):
            if abs(y)<1640 or low and abs(y-r.town_y)<6800:continue
            if r.bridge and abs(y-r.bridge)<2940 and not low:continue
            for s in (1,-1):
                if rng.random()<.06:continue
                yy=y+rng.uniform(-125,125)
                offset=rng.uniform(430,2950)
                x=t.route(yy,low)[0]+offset*s
                if abs(yy-r.town_y)<6800 and abs(x-r.lane)<3800:continue
                if any(abs(x-a)<925 and abs(yy-b)<1950 for a,b in protected):continue
                if t.clearance(x,yy)<395 or t.property(x,yy,260):continue
                if rng.random()>.05+1.1*t.thicket(x,yy):continue
                n=rng.choice(veg)
                scale=rng.uniform(.72,1.45)
                if rng.random()<.62*t.stony(x,yy):n=rng.choice((0x119888,0x119889,0x11988a,0x11987b))
                if n in (0x11988a,0x119888,0x119889,0x11987b) and offset<950:scale*=.58
                k=-6 if n in veg else -13
                scene.stat(n,x,yy,yaw=rng.randrange(360),scale=scale,dz=k)
                if rng.random()<.55 and t.clearance(x+s*190,yy+85)>395:
                    scene.stat(rng.choice(veg),x+s*190,yy+85,yaw=rng.randrange(360),scale=.72,dz=-10)
                f=rng.choice(cliffs)
                rx=t.route(yy,low)[0]+s*rng.uniform(1180,3450)
                if rng.random()<min(.9,density*2.2)*t.stony(rx,yy):
                    if abs(yy-r.town_y)<7200 and abs(rx-r.lane)<4100:continue
                    sc=rng.uniform(1.3,3.1)
                    span=max(ROCKS[f][:2])*sc
                    if t.clearance(rx,yy)<span+420 or t.property(rx,yy,span):continue
                    local=[t.ground(rx+span*math.cos(a),yy+span*math.sin(a))
                           for a in (math.pi*j/8 for j in range(16))]
                    # Down to the lowest ground round it, or a large piece on a grade hangs out over air.
                    base=min([t.ground(rx,yy),*local])
                    scene.stat(f,rx,yy,base,yaw=rng.randrange(360),scale=sc,
                               dz=-30*sc)
                    # What broke off lies at its foot.
                    for _ in range(rng.randrange(1,4)):
                        a,d=rng.uniform(0,math.tau),span*rng.uniform(.95,1.5)
                        u,v=rx+d*math.cos(a),yy+d*math.sin(a)
                        if t.clearance(u,v)>520 and not t.property(u,v,200):
                            scene.stat(rng.choice(cliffs),u,v,yaw=rng.randrange(360),scale=sc*rng.uniform(.2,.42),dz=-24)
    for low in (False,True):
        for y in range(-r.fork+3400,r.fork-3400,1580):
            if abs(y)<3400 or r.bridge and abs(y-r.bridge)<3650:continue
            if any(abs(y-b)<2540 for a,b in protected):continue
            x,z=t.route(y,low)
            if any(t.clearance(x+d*520,y)<320 for d in (-1,1)):continue
            if not low and abs(t.route(y,False,True)[0]-x)>100:continue
            side=r.side if low else -r.side
            if t.property(x,y,880):continue
            n=rng.choice((0x22608,0x22609,0x2260a,0x2260b))      # further out than the road signs, which nobody could read behind a pole
            scene.stat(n,x+side*730,y,yaw=0,roll=rng.uniform(-7,7),dz=-8)
            # Wrecks come in bunches, where people tried to get past each other, and hardly any between.
            jam=math.sin(y/6100+r.seed+1.7*low)+.5*math.sin(y/2300-r.seed)
            if rng.random() < (.9 if jam>.55 else .16):
                y+=rng.uniform(-560,560)
                x=t.route(y,low)[0]+(-side if rng.random()<.72 else side)*rng.uniform(440,820)
                model=rng.choice(('tin','blue','tin','tires','shell'))
                yaw=84+rng.uniform(-52,52) if model not in ('tires','shell') else rng.uniform(-50,50)
                if any(t.clearance(x,yy)<284 for yy in (y-255,y,y+255)):continue
                if abs(t.route(y+264,low)[1]-t.route(y-264,low)[1])>42:continue
                rubble(scene,model,x,y,yaw)
                if rng.random()<.32:
                    scene.stat(0x1dd62,x-side*154,y+300,dz=-2)
            elif not low and abs(t.route(y+750)[1]-t.route(y-750)[1])<28 and abs(t.route(y+560)[0]-t.route(y-560)[0])<20:
                for j in range(-2,3):
                    yy=y+j*248
                    scene.stat(0x23829,t.route(yy)[0]-side*364,yy,yaw=180 if side==1 else 0,dz=42)
    # A changing skyline where the desert opens into settled ground.
    for s in (1,-1):
        y=s*(r.fork-1980)
        for j in range(3):
            x=r.lane+620*r.side
            yy=y-s*j*670
            scene.stat(0x10515e,x,yy,yaw=26+4*j,dz=-5)
    for n,(dx,dy) in enumerate(((482,695),(-554,-606))):
        x,y=r.end_x+dx,r.town_y+dy
        scene.pick(0x182+n,0x34,'SpurHome'+str(n),x,y,r.town_z+12)
        scene.pick(0x186+n,0xcea9b if n==0 else 0xcea9c,'SpurGun'+str(n),x,y,r.town_z+12,
                   yaw=150+165*n,kind='ACHR',flags=0x800)
    # Live roadside raider ambush camps with burning barrels along the long open stretches.
    ambush_idx=0
    for mult in (-0.62, -0.22, 0.28, 0.64):
        ay=int(r.fork*mult)
        if abs(ay-r.town_y)<6200 or (r.bridge and abs(ay-r.bridge)<3800):continue
        if any(abs(ay-b)<3200 for _,b in protected):continue
        ax,az=t.route(ay,False)
        side=1 if (ambush_idx+r.number)%2==0 else -1
        cx=ax+side*540
        if t.clearance(cx,ay)<310 or t.property(cx,ay,420):continue
        cz=t.ground(cx,ay)
        scene.stat(0x3d5b0,cx,ay,cz)
        scene.stat(0x13acb4,cx,ay,cz+96,yaw=35*ambush_idx,scale=.85)
        scene.stat(0x71fed,cx,ay,cz+104,yaw=12,scale=1.15)
        scene.stat(0x1dd62,cx+side*135,ay-140,t.ground(cx+side*135,ay-140),yaw=90)
        for k in range(2):
            gx=cx+side*(85+k*110)
            gy=ay+(-110 if k==0 else 125)
            gz=t.ground(gx,gy)+14
            base=(0xcea9a,0xcea9d,0xcea9e,0xceaa3,0xceaa5)[(r.number+ambush_idx+k)%5]
            scene.pick(0x190+ambush_idx*2+k,base,f'HighwayGun{ambush_idx}_{k}',gx,gy,gz,
                       yaw=270 if side==1 else 90,kind='ACHR')
        ambush_idx+=1
        if ambush_idx>=3:break
