"""The store fronts and stranded vehicles of each block.

Dimensions here are local dwellings, independent of compass orientation.
No actor should have to walk through a countertop, cab or traffic island.
"""
from __future__ import annotations
import math
import random


# Deliberately avoid a uniform pattern of small cars, mailboxes and lamps.
# Locations are surveyed with the host buildings and doors in place.
SIDE=(
    # Freight yard. A truck with a blown engine and an improvised parts market.
    [('cargo',653,-2980,87),('rack',652,-2510,6),('bin',610,-3392,-90),
     ('trolley',627,1574,9),('dolly',579,1307),('coupe',-624,2675,73),
     ('awning',-653,-3410),('crates',-757,2492),('bike',-635,3050,61)],
    # The empty bus stop on the far side of Kingman from Room 6.
    [('shelter',653,-1570,90),('bin',637,-1890),('pushcart',549,-1257,37),
     ('blue',666,3240,84),('tin',616,3850,89),('stop',504,2840,90),
     ('coupe',-647,3190,85),('bike',-630,2908,121),('crate',-773,3020,-25)],
    # No train for days. Luggage and trolleys stack up on the platform.
    [('bus',-630,-1490,90),('crate',-584,-1101,-19),('crates',-615,-1880,5),
     ('trolley',-609,2590,18),('dolly',-602,2920,-7),('blue',670,3670,92),
     ('bench',627,1400,90),('bench',627,1550,90),('bin',617,1690,90),
     ('truck',660,-2790,89),('tires',704,-3310)],
    # Elevator. A cart of sacks, a weigh-in queue, storm damage.
    [('trolley',642,1592,17),('crates',593,1871),('tin',-655,2740,98),
     ('truck',-643,3470,88),('pushcart',-612,3890,16),('blue',657,-2890,80),
     ('cargo',694,-3620,93),('bench',-660,-1505,-90),('rack',-680,-2010)],
    # Post road. Mail sacks behind a covered table and the ruined hearse.
    [('awning',-669,-1440),('trolley',-682,-2018,-9),('bin',-543,-1947),
     ('blue',649,1660,91),('stop',514,1260,90),('bike',584,2136,106),
     ('cargo',662,-3240,94),('crates',616,-2794,7),('bin',562,-3701)],
    # Wharf. Sealed and ruptured drums form two separate lots.
    [('cargo',-636,3503,88),('rack',-670,3994),('drum',-639,3030),
     ('drum',-597,3114),('drum',-683,3127),('motor',671,-1615,88),
     ('tin',629,3365,82),('blue',651,3944,89),('dolly',630,2770)],
    # Mine. A last mine shuttle, followed by abandoned motorcycles.
    [('coach',-635,-1500),('bench',-585,-2080,-90),('stop',-519,-2276,-90),
     ('bike',656,-2740,63),('bike',712,-2900,69),('bike',632,-2887,84),
     ('truck',689,-3660,86),('bin',683,3864,90),('coupe',680,3430,94)],
    # Motor pool. The tow crew have cleared two stacks to the north.
    [('stack',665,3370,92),('stack',654,3970,88),('stop',516,2743,90),
     ('rack',-677,1593,2),('bin',-610,1880,90),('coupe',-606,1150,78),
     ('tin',-668,-3000,83),('blue',-624,-3610,91),('rack',634,-3800)],
)
BACK=(
    [('blue',612,-1294,88),('bin',-555,1328),('crates',-635,1574),('bike',579,1880,82)],
    [('shelter',558,-1290,90),('dolly',645,-1687,15),('bike',-610,1420,84)],
    [('tin',-635,-1425,86),('rack',-634,-1994),('trolley',598,1491,-9)],
    [('trolley',542,-1266,14),('crates',569,-1555),('bin',-605,1540)],
    [('blue',-613,1715,84),('shelter',606,1370,-90),('pushcart',618,1658,41)],
    [('motor',612,1612,90),('drum',-589,1576),('drum',-605,1662),('drum',-516,1648)],
    [('bin',-614,-1556,90),('pushcart',-552,-1691,-16),('bench',593,1544,90),('bike',610,1775,90)],
    [('stack',-613,-1566,90),('rack',583,1500,9),('coupe',-576,2070,100)],
)

def frontage(scene,district):
    for end,plan in enumerate((SIDE,BACK)):
        d=district(scene,bool(end))
        for item in plan[scene.r.number-1]:d.kit(*item)

def wayfinding(scene):
    """Set the two turn boards on clear shoulders before baking foot paths."""
    r=scene.r
    t=scene.terrain
    run=1 if r.town_y>=0 else -1
    a=r.lane-r.side*530
    b=r.town_y+run*875
    # Protect the entire approach to the mechanic, radio, cashier and
    # entrance. A clear centre point alone lets a sign clip a player's eyes.
    zones=[*scene.sites,*scene.landings,(a-317,a+317,b-472,b+472)]
    for item in scene.entry[1:]:
        x,y=item[:2]
        zones.append((x-164,x+164,y-164,y+164))
    for u,v in ((470,-1270),(-462,-1920),(478,1900)):
        x,y=r.lane+u*r.side,r.town_y+run*v
        zones.append((x-82,x+82,y-82,y+82))
    for n,d in enumerate((1,-1)):
        yaw=180*n
        def options():
            for side in (d,-d):
                for distance in range(928,2833,32):
                    y=r.town_y-d*distance
                    if side==-r.side and abs(y)<546:continue
                    for shift in (540,598,496,663):
                        x=r.lane+side*shift
                        if any(left-181<=x<=right+181 and low-93<=y<=high+93 for left,right,low,high in zones):continue
                        if any(abs(t.ground(x+i,y)-r.town_z)>6 for i in (-136,0,136)):continue
                        yield distance+abs(shift-540)+(0 if side==d else 655),x,y
        _,x,y=min(options())
        scene.sign(2+n,x,y,yaw,1.05)
        scene.landmarks.append(('turnboard',x,y,t.ground(x,y)-2,yaw,136,12,False))
        scene.sites.append((x-136,x+136,y-12,y+12))
        # Measure the approach from the town's crossroads. These can be
        # four road segments away from the main connector.
        x,y=r.lane+d*556,r.town_y-5540*d
        scene.sign(7,x,y,yaw,1.25)
        scene.sites.append((x-162,x+162,y-14,y+14))

def detail(scene):
    """Taper the worn parking surfaces back into the real street."""
    r=scene.r
    t=scene.terrain
    rng=random.Random(2051+r.number*907)
    spots=list(scene.sites)+scene.landings
    district=[]
    for name,x,y,z,yaw,w,h,end in scene.landmarks:
        if name not in ('shelter','bus','awning','stack','tin','blue','truck','coach','motor',
                        'trolley','dolly','bin','bike','cargo','rack','canopy','booth','polelight'):continue
        ox=r.end_x if end else r.lane
        u,v=(x-ox)*r.side,y-r.town_y
        if abs(u)>800:continue
        # Chipped concrete and old, faded markings nearest the broken curb.
        # One decal per space, with intact buildings taking priority.
        center=ox+math.copysign(623,x-ox)
        if abs(v)>510 and not any(math.hypot(center-a,y-b)<705 for a,b in district):
            district.append((center,y))
            scene.stat(rng.choice((0x5f346,0x5f348)),center,y,r.town_z+1,90 if rng.random()<.5 else 270,
                       scale=.94)
        if name not in ('shelter','bus','awning','truck','cargo','tin','blue','stack'):continue
        # A few weathered blocks have survived. Avoid putting them in front
        # of occupied stalls, in the driving lane or across a doorway.
        for dy in (347,-347):
            px=ox+math.copysign(585,x-ox)
            py=y+dy
            if not end and (abs(py-r.town_y)<500 or abs(py)<422 and u<0):continue
            if end and abs(py-r.town_y)<971:continue
            if any(a-115<=px<=b+115 and c-34<=py<=d+34 for a,b,c,d in spots):continue
            if any(abs(t.ground(px+j,py)-r.town_z)>6 for j in (-92,0,92)):continue
            scene.stat(rng.choice((0x5f347,0x5f341,0x5f33f)),px,py,r.town_z-1,rng.choice((86,90,92,267)))
            cell=(px-94,px+94,py-17,py+17)
            spots.append(cell)
            scene.sites.append(cell)
            if rng.random()<.63:break
    # The passage at the junction is open. The approach sides have a stop,
    # piles of old tarmac and ground-level flowers growing through the cracks.
    for d in (-1,1):
        x,y=r.lane+d*413,r.town_y-d*425
        scene.stat(0x15479 if d==1 else 0x1d47c,x,y,t.ground(x,y)-3,0 if d==1 else 180)
    green=(0xec019,0x11650c,0xec014) if r.number<=3 else (0xec8d3,0x155ad,0xf9dc1)
    for end in (False,True):
        ox=r.end_x if end else r.lane
        height=2650 if end else 4270
        for i in range(129 if end else 231):
            side=rng.choice((-1,1))
            u,v=side*rng.uniform(365,1040),rng.uniform(-height,height)
            x,y=ox+r.side*u,r.town_y+v
            if abs(v)<398 or (u<0 and not end and abs(y)<420):continue
            if end and (abs(v)<893 or math.hypot(u,v)<977):continue
            if not end and u<0 and abs(v)<1140:continue
            if any(a-19<x<b+19 and c-19<y<d+19 for a,b,c,d in spots):continue
            if rng.random()<.25:
                scene.stat(rng.choice((0x762a7,0x298e2)),x,y,t.ground(x,y)+5,rng.randrange(360),scale=.75)
            else:
                scene.stat(rng.choice(green),x,y,t.ground(x,y)-2,rng.randrange(360),
                           scale=rng.uniform(.29,.72)*(.72 if abs(u)<495 else 1))
            spots.append((x-13,x+13,y-13,y+13))
