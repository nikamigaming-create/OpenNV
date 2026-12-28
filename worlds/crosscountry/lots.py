"""The country on the other side of the pavement.

The service apron has a sweep for turning a car and a footpath. Beyond it
each site has its own survey. Do the clearance test against the finished
LAND, including the whole oriented footprint and the wheel paths.
"""
import math
import random
from .spurs import lots
from .records import SELF,marker
from .towns import KIT
from .survey_streets import overlap,rect

FITTINGS={
 'mast':(0x15795,1235,348,348),'watch':(0xad6c9,-3,405,392),
 'tent':(0xe8688,-3,354,362),'fly':(0x128f26,-2,304,180),
 'tug':(0x452df,146,343,778),'boat':(0x453bd,76,144,306),
 'skiff':(0x452f8,24,62,125),'pallet':(0x3ddbb,77,71,80),
 'bag':(0x213f2,-1,38,155),'post':(0x5f342,-2,22,67),
 'see':(0x154d3,14,46,139),'plug':(0x154cc,0,18,22),
 'log':(0x5cba9,33,379,182),'stump':(0x155ad,-7,124,126),
 'marker':(0x10585e,-1,14,6),'stone':(0x105855,-2,30,6),
 'vat':(0xcce39,21,206,206),'rotor':(0x11e6e3,-1,247,133),
 'waiting':(0xe8ec2,-1,22,94),'tire':(0xb834d,0,34,32),
}
# Coordinates in the local tangent frame. The +/-Y service road is left open.
# The narrow inside corner near the crossroads holds the public pump or box.
PLANS={
 'garage':[
   ('pump',1620,940,-90),('lorry',2380,1180,78),('tires',2290,540,5),
   ('tire',2214,222),('tire',2290,242),('water',2050,2290),('mill',1800,2700),
   ('shed',-1610,1650,-90),('blue',-1100,915,12),('tin',-1670,880,-8),
   ('truck',1070,-1440,102),('shell',1460,-1800,24),('pallet',1740,-1810),
   ('burned',1950,-2540,90),('firepit',1610,-740),('bench',1760,-762,90)],
 'mine':[
   ('hoist',1520,-290),('boiler',2110,-275),('plant',2010,380),
   ('hall',1720,1840,-90),('freight',-1680,1970,90),('motor',-1140,1600,90),
   ('lorry',-2220,1580,90),('tin',-2260,2300,74),('water',-1760,-1240,0),
   ('shed',-1370,-2300,90),('tires',-1000,-1040),('tent',1500,-2080),
   ('firepit',1460,-1540),('bed',1690,-1420),('bed',1350,-1320,12)],
 'diner':[
   ('cafe',1510,0,180),('plug',1000,770),('tin',1130,1240,-8),
   ('blue',1190,1540,3),('tin',1120,1830,10),('lamp',1760,1900,90),
   ('tires',2080,1220),('house',2070,2550,90),('coach',-1560,-1350,-33),
   ('fire',-2040,-1970,-21),('shell',-1240,-2040,20),('post',-832,-1700),
   ('gas',-1640,1730,90),('truck',-1520,2680,9),('mill',-2090,2630),
   ('burned',1460,-1760),('bed',2000,-1170,33),('fountain',1080,-951)],
 'watch':[
   ('watch',1560,1460),('mast',2240,2580),('shed',-1340,-1730,90),
   ('tent',1340,-1400),('boiler',2150,840),('firepit',1540,-830),('bed',1730,-950),
   ('bag',1270,0),('bag',1280,307),('bag',1540,-287,90),
   ('bag',1850,-287,90),('bag',1990,-96),('crates',1660,59),
   ('motor',-1440,1840,48),('tin',-1140,1060,40),('shell',-1680,1090,33),
   ('drum',-1830,1290),('firepit',-2140,1300)],
 'camp':[
   ('tent',1450,710,0),('tent',2380,180,90),('tent',1910,-820,160),
   ('tent',1460,-1880,-32),('water',-1420,-1580),('vat',-2020,-1480),
   ('truck',-1290,-2500,-21),('firepit',1470,-113),('bed',1230,-240,36),
   ('bed',1280,79),('crate',1780,21),('fly',-1200,1180),('fly',-1930,1260),
   ('hoist',-2170,2110),('lorry',-1380,2230,-8),('tin',-1930,2940,103)],
 'gas':[
   ('gas',1740,-1390,-90),('pump',1760,630,-90),('tire',1150,475),
   ('firepit',1210,-306),('plant',1910,1760),('water',1970,2350),('mill',2260,2800),
   ('blue',-1560,-1170,4),('lorry',-1840,-1600,-12),('tin',-1610,-2080,-38),
   ('burned',-1780,1680),('shell',-1430,2540),('tire',-1170,2250)],
 'radio':[
   ('mast',1510,1410),('mast',2310,1410),('mast',1510,2250),('mast',2310,2250),
   ('office',1980,-320,90),('boiler',1450,-1240),('plant',1580,-1720),
   ('lorry',-1240,-1560,92),('motor',-1680,-1590,79),('house2',-1650,1520,90),
   ('mill',-1650,2450),('water',-1430,2840),('drum',1100,1560)],
 'yard':[
   ('freight',-1610,1120),('freight',-1610,1560),('freight',-1610,2030),
   ('freight',-1460,-1380,86),('freight',-1970,-1610,90),
   ('lorry',-1920,-2510),('train',2370,-1810,180),('carriage',2370,-510),
   ('carriage',2370,672),('carriage',2370,1850),('signal',1320,-1250),
   ('truck',1260,1600,89),('tires',1680,1410),('hoist',1520,2410),
   ('boiler',1510,255),('drum',1620,-36),('pallet',1410,-162)],
 'rail':[
   ('engine',2310,2000),('carriage',2310,698),('carriage',2310,-468),
   ('carriage',2310,-1630),('signal',1170,1170),('waiting',810,1200),
   ('shed',1420,-1100),('water',1180,-2140),('vat',1840,-2410),
   ('coach',-1210,1670,6),('office',-1850,-1790),('tires',-1170,-1830),
   ('truck',-2030,1210,68),('tire',-1840,1810),('pallet',-1580,2060)],
 'grain':[
   *(( 'silo',u,v) for u in (1400,1970) for v in (-1690,-1120,-550,20,590,1160)),
   ('mill',1350,2040),('water',2150,2120),('barn',-1850,-1790),
   ('truck',-1110,-1310,93),('hoist',-1090,-2190),('freight',-1640,1430),
   ('lorry',-1980,2120,86),('mill',-1100,2030)],
 'farm':[
   ('house',1440,1140,90),('house2',1440,2100,90),('barn',1730,-1640),
   ('truck',1100,-1350,90),('silo',2360,-220),('mill',1800,50),
   ('water',-1300,1250),('vat',-1940,1310),('silo',-1710,2170),
   ('burned',-1720,-1490,90),('see',-1300,-2340),('plug',1030,439)],
 'mill':[
   *(('rotor',u,v,90) for u in (-1480,1770,2410) for v in (1330,2010,2690)),
   ('water',1740,40),('office',-1440,-1880),('shed',1810,-1650,90),
   ('plant',1780,-784),('tin',1220,-2440,-14),('tires',-2130,-1880)],
 'chapel':[
   ('church',1480,1250),('house2',-1560,-1600,90),('burned',-1630,1550),
   ('bench',1020,-32,90),('fountain',1000,109),('lamp',911,204),('plug',1050,2180),
   *(('stone' if i%3 else 'marker',1000+j*272,-700-i*257) for i in range(8) for j in range(5))],
 'timber':[
   ('shed',-1570,1400,90),('log',-1670,2300),('log',-1510,2730,-4),
   ('hoist',1280,1370),('boiler',1880,1350),('office',1640,-1640),
   ('plant',1550,-410),('log',1980,1910,-6),('log',1870,2370,8),
   ('motor',-1640,-1860,-11),('truck',-1680,-1400,11),('tin',-1580,-2390)],
 'wharf':[
   ('tug',2020,1340,12),('boat',1170,1780,18),('boat',1530,-390,-19),
   ('skiff',1180,61,-7),('skiff',1110,539),('skiff',1260,801,62),
   ('hoist',1240,-1410),('water',1960,-1680),('fly',1650,-2280),('tire',1890,-868),
   ('shed',-1640,-1510),('freight',-1210,1650,90),('hoist',-2050,1720)],
 'tanks':[
   ('tower',2020,1770),('water',1040,2320,90),('water',1040,1630,90),
   ('vat',1510,400),('vat',2040,400),('vat',1510,-96),('vat',2040,-96),
   ('hall',1650,-1830,90),('office',-1350,-1690),('blue',-1760,-2660),
   ('plant',-1400,1550),('boiler',-1360,2170),('hoist',-2100,1870)],
 'suburb':[
   *(('house2' if i==1 else 'house',1520,1050*i,90) for i in range(-2,3)),
   ('house2',-1490,1640,-90),('bombed',-1510,-1520,90),('tin',871,-1010,88),
   ('see',-1610,2670),('plug',770,1570),('lamp',802,-240),('fire',2190,1440,90),
   ('plug',-912,-917),('lamp',-825,-1650)],
 'army':[
   ('watch',1920,-1340),('watch',1920,1490),('bag',1190,140),('bag',1190,-164),
   ('fly',2100,414),('fly',2100,-298),('bed',1560,-333),('crates',1440,117),
   ('hall',-1670,1830,90),('motor',-2110,-1470,86),('motor',-1710,-1460,89),
   ('motor',-1300,-1430,84),('tire',-2210,-2170),('freight',1410,-2390)],
}

# Every lot offers a different salvage source. The fixed location persists
# in the save. The watch changes at the start of each journey.
STOPS=(
 (('Tire fitter','Dunn spares'),('Ore sampler','Assay case'),('Short-order cook','Pie safe')),
 (('Spotter','Lookout kit'),('Herd tender','Trail rations'),('Pump mechanic','Tool chest')),
 (('Line tester','Relay parts'),('Yard boss','Unclaimed parcel'),('Brakeman','Conductor case')),
 (('Scale clerk','Seed lockbox'),('Irrigator','Pantry'),('Wind reader','Weather kit')),
 (('Caretaker','Collection box'),('Sawyer','Mill tools'),('Turnpike guard','Toll float')),
 (('Boat builder','Marine locker'),('Filter hand','Filter supplies'),('Switchman','Spare links')),
 (('Cutter','Logging chest'),('Foreman','Blast locker'),('Rigger','Winch parts')),
 (('Block captain','Medicine chest'),('Burger cook','Food hamper'),('Veteran','Squad reserve')),
)
def meta(r,p):return STOPS[r.number-1][p.number]
def index(r,p):return (r.number-1)*3+p.number
def panel(r,p):return 80+index(r,p)
def board(r,p):return 0x1300+index(r,p)
def through(r,p):return p.through or r.number==4 or r.number==7 and p.number>0 or r.number==8 and p.number==1

def survey(scene,p):
    r=scene.r
    faces=[]
    # Turn second examples of a plan end for end. Give the town a unique
    # second feature as well as a different doorway and line of approach.
    reflected=(r.number,p.plan) in ((5,'watch'),(6,'rail'),(7,'timber'),(7,'mine'),(7,'mill'),(8,'diner'))
    layouts={(5,'watch'):[('log',-1900,-2810),('log',-1600,-2400)],
             (6,'rail'):[('boat',1070,2290,5),('boat',1510,2460,12)],
             (7,'timber'):[('mast',-2230,-2680)],
             (7,'mine'):[('mast',2310,-2000),('silo',2320,-2670)],
             (7,'mill'):[('watch',-2100,1930)],
             (8,'diner'):[('mast',2370,-2550)]}
    def place(name,u,v,rot=0):
        base,dz,w,h=FITTINGS[name] if name in FITTINGS else KIT[name]
        angle=rot*p.side*p.slope
        if reflected:
            v=-v
            angle=180-angle
        x,y,z=p.location(u,v,dz)
        shape=rect(x,y,angle,w,h)
        label=(name,u,v)
        found=[]
        grade=[scene.terrain.ground(a,b)-p.elevation for a,b in shape+[(x,y)]]
        if max(map(abs,grade))>6:found.append(('ground',tuple(map(round,grade))))
        for key,other in faces:
            depth=overlap(shape,other)
            if depth>7:found.append(('overlap',key,round(depth)))
        xs,ys=zip(*shape)
        box=min(xs),max(xs),min(ys),max(ys)
        min_u=min((a-p.x)*p.side for a in xs)
        dx=max(min(xs)-p.x,p.x-max(xs),0)
        dy=max(min(ys)-p.y,p.y-max(ys),0)
        if dx<394 or min_u<0 and dy<420 or math.hypot(dx,dy)<784:found.append(('clearance',round(dx),round(dy)))
        if found:scene.site_issues.append((r.number,p.title,label,found))
        scene.sites.append(box)
        faces.append((label,shape))
        scene.suburbs.append((name,x,y,z,angle,w,h))
        scene.stat(base,x,y,z,angle)
        if name=='firepit':
            scene.stat(0x71fed,x,y,z+92,0,scale=.64)
            scene.stat(0x3c73,x,y,z+145)
        if name=='lamp':scene.stat(0x3bf5,x-92*p.side,y,z+411)
        if name in ('carriage','train','engine'):
            scene.stat(SELF+0x1150,x,y,z-2)
            for d in (-1,1):
                scene.stat(SELF+0x1151,x,y+d*(544 if name=='carriage' else 612),z-2,scale=.94 if name=='carriage' else 1)
    for item in PLANS[p.plan]+layouts.get((r.number,p.plan),[]):place(*item)
    # Public lockers face the gravel, tucked in the lee of the painted sign.
    # Protect the turning circle. Protect the bed of the through lane as well.
    n=p.number
    scene.fixed+=marker(r.world+0x690+n,p.title,p.location(-730,0,8),icon=3,visible=False)
    scene.path(*p.location(),5000,5430)
    scene.path(*p.location(-2670),810,870)
    angle=90*p.side
    def service(x,y,radius):
        if any(a-radius<=x<=b+radius and c-radius<=y<=d+radius for a,b,c,d in scene.sites):
            scene.site_issues.append((p.title,'service',x,y))
        scene.sites.append((x-radius,x+radius,y-radius,y+radius))
    xy=p.location(-745,612)
    service(*xy[:2],73)
    scene.pick(0x6a0+n,SELF+0xa00+panel(r,p),'Outfit'+str(n),*xy,angle)
    xy=p.location(-1140,576)
    service(*xy[:2],146)
    scene.sign(board(r,p),*xy[:2],angle,1.03)
    scene.stat(0x3c73,*p.location(-952,646,166))
    scene.pick(0x6b0+n,0x34,'StaffHome'+str(n),*p.location(-562,871,14),angle)
    scene.pick(0x6c0+n,r.world+0x54+n,'Staff'+str(n),*p.location(-562,871,14),angle,
               kind='ACHR',flags=0x800)
    for j,(u,v) in enumerate(((563,1180),(-536,-1140))):
        h=n*2+j
        scene.pick(0x6d0+h,0x34,'RobberHome'+str(h),*p.location(u,v,14),-angle)
        scene.pick(0x6e0+h,0xcea9b+j,'Robber'+str(h),*p.location(u,v,14),-angle,
                   kind='ACHR',flags=0x800)
    return faces

def build(scene):
    scene.suburbs=[]
    scene.site_issues=[]
    for p in lots(scene.r):survey(scene,p)
    if scene.site_issues:raise ValueError(scene.site_issues)

def courtyards(scene):
    from .roadside import STYLE
    r=scene.r
    rng=random.Random(232323+r.seed)
    t=scene.terrain
    plants=((0x11650c,0xec8d3,0xec015,0xe8b32,0xec019,0xe8a9b) if r.number<4
            else (0xf9dc1,0xf9dc1,0xec8d3,0x155ad,0x11650c))
    for p in lots(r):
        # Keep the sight line to the cashier and entrances into every bay.
        occupied=[s for s in scene.sites if s[0]<p.x+4500 and s[1]>p.x-4500 and
                  s[2]<p.y+4500 and s[3]>p.y-4500]
        def block(u,v,w,h):
            x,y,_=p.location(u,v)
            occupied.append((x-w,x+w,y-h,y+h))
        block(-560,892,105,171)
        block(-673,595,147,153)
        block(564,1190,132,116)
        block(-532,-1135,105,109)
        def vacant(x,y,w,h):
            return not any(a-w<=x<=b+w and c-h<=y<=d+h for a,b,c,d in occupied)
        def place(model,u,v,dx,dy,dz=0,yaw=0,scale=1):
            x,y,z=p.location(u,v)
            c,s=abs(math.cos(math.radians(yaw))),abs(math.sin(math.radians(yaw)))
            w,h=(c*dx+s*dy)*scale,(c*dy+s*dx)*scale
            if abs(u)+w>2880 or abs(v)+h>3300:return False
            if abs(u)-w<418 or u<0 and abs(v)-h<437:return False
            if math.hypot(abs(u)-w,max(0,abs(v)-h))<838:return False
            if not vacant(x,y,w+18,h+18):return False
            if max(abs(t.ground(x+a*w,y+b*h)-z) for a in (-1,1) for b in (-1,1))>4:return False
            scene.stat(model,x,y,z+dz*scale,yaw,scale=scale)
            box=x-w,x+w,y-h,y+h
            occupied.append(box)
            scene.sites.append(box)
            return True
        # A functional loading bay instead of a bare case on the verge.
        for u,v,model in ((-909,676,'drum'),(-959,513,'tire'),(-744,796,'tire'),
                          (-899,888,'crate'),(-985,946,'crates'),(-620,1052,'pole')):
            b,d,w,h=FITTINGS[model] if model in FITTINGS else KIT[model]
            place(b,u,v,w,h,d,90*p.side)
        for s in (-1,1):
            if p.plan in ('garage','gas','diner'):
                if place(0xa28f9,-2080,-841,154,80,-2,90*p.side):break
            if place(0x14f32,982*s,-2210,266,144,-2,90*p.side*s):break
        # Fences terminate at a gate or a graveyard. No rails across the
        # two service roads, even in districts where the junction looks dry.
        for side in (-1,1):
            for j in range(-10,11):
                if abs(j)<3 or rng.random()<.19:continue
                if place(0x15761,side*2700,256*j,128,4,-2,90):
                    x,y,z=p.location(side*2700,256*j+120,14)
                    scene.stat(0x15774,x,y,z,90)
        for _ in range(36):
            u=rng.choice((-1,1))*rng.uniform(740,2600)
            v=rng.uniform(-2800,2870)
            if rng.random()<.37:
                k=rng.choice((0x41387,0x2795d,0xa33))
                span=362 if k==0xa33 else 246
                place(k,u,v,span,span,-18,rng.randrange(360),rng.uniform(.56,.85))
            else:
                name=rng.choice(('crate','drum','pallet','post','tin','tire','scrap','shell','tires'))
                b,d,w,h=FITTINGS[name] if name in FITTINGS else KIT[name]
                place(b,u,v,w,h,d,rng.randrange(360))
        for _ in range(316):
            u=rng.choice((-1,1))*rng.uniform(422,3550)
            v=rng.uniform(-3830,3830)
            x,y,_=p.location(u,v)
            if t.clearance(x,y)<337 or math.hypot(u,v)<850 or not vacant(x,y,81,81):continue
            n=rng.choice(plants)
            size=rng.uniform(.38,1.1)
            if (abs(u)>2700 or abs(v)>2910) and rng.random()<.43:
                n=rng.choice(STYLE[r.number-1][0])
                size*=rng.uniform(1.17,1.88)
            scene.stat(n,x,y,yaw=rng.randrange(360),dz=-5*size,scale=size)
            if rng.random()<.45:
                scene.stat(rng.choice(plants),x+44,y-26,yaw=rng.randrange(360),dz=-3,scale=.49)
            block(u,v,43,43)
        for _ in range(170):
            u=rng.uniform(-2640,2440)
            v=rng.uniform(-2520,2620)
            x,y,z=p.location(u,v)
            if not vacant(x,y,40,40):continue
            if rng.random()<.14:
                scene.stat(rng.choice((0x1f4e2,0x401d2)),x,y,z+1.8,rng.randrange(360),scale=rng.uniform(.40,.88))
            else:scene.stat(rng.choice((0x1f966,0x1f969,0x288f1,0x288fc)),x,y,z+3,rng.randrange(360),scale=rng.uniform(.5,.9))
