"""Sandy Valley kit layout in game units. XY uses GECK's clockwise Z heading."""
import random
from bisect import bisect_left
from functools import lru_cache
from typing import NamedTuple

MODULE = 1024
STRAIGHT, PATCHED, CROSSING = 0x1DD45, 0x1EE8F, 0x1DD4B
JOG_WEST, JOG_EAST = 0xE58D8, 0xE58D9
JUNCTION_Y = (7168, 0, -7168)
WATER_STREETS = (49152, 53248)


class RoadSection(NamedTuple):
    length: int
    jogs: tuple[tuple[int, int], ...] = ()


# Length and jog starts are in road modules. Every section inherits the
# previous section's outgoing lane center. All sections share the same WRLD.
WEST_PASS = RoadSection(32, ((10, JOG_WEST), (24, JOG_EAST)))
WELLS_APPROACH = RoadSection(32, ((10, JOG_EAST), (28, JOG_WEST)))
FREIGHT_APPROACH = RoadSection(40)
SOUTH_BASIN = RoadSection(40, ((4, JOG_EAST), (18, JOG_WEST)))
JEAN_APPROACH = RoadSection(32, ((0, JOG_WEST), (16, JOG_EAST)))
SANDY_HIGHWAY = (WEST_PASS, WELLS_APPROACH, FREIGHT_APPROACH, SOUTH_BASIN, JEAN_APPROACH)
HALF_LENGTH = sum(section.length for section in SANDY_HIGHWAY) * MODULE // 2


def assemble_highway(sections, north, junctions=()):
    """Place a continuous north-to-south road and return its lane sockets."""
    parts = []
    remaining = set(junctions)
    x = step = 0
    for section in sections:
        if section.length <= 0:
            raise ValueError("A road section needs at least one module")
        end = -3
        for start, model in sorted(section.jogs):
            if start < max(0, end) or start+3 > section.length or model not in (JOG_WEST, JOG_EAST):
                raise ValueError(f"Invalid jog at module {start} in {section}")
            end = start+3
        jogs = dict(section.jogs)
        local = 0
        while local < section.length:
            model = jogs.get(local)
            if model:
                # The two stock meshes have different origins. Their sockets
                # span three modules and move the lane center by half a module.
                west = model == JOG_WEST
                shift = -512 if west else 512
                parts.append((model, x+(-528 if west else 560),
                              north-(1536 if west else 1600), 90,
                              north, north-3*MODULE, x, x+shift))
                x += shift
                length = 3
            else:
                mid = north-MODULE//2
                model = PATCHED if step%7 in (1,3,6) else STRAIGHT
                if mid in remaining:
                    model = CROSSING
                    remaining.remove(mid)
                parts.append((model,x,mid,90,north,north-MODULE,x,x))
                length = 1
            local += length
            step += length
            north -= length*MODULE
    if remaining:
        raise ValueError(f"Town streets missed highway sockets: {sorted(remaining)}")
    return tuple(parts)


@lru_cache(maxsize=1)
def pavement():
    return assemble_highway(SANDY_HIGHWAY, HALF_LENGTH+MODULE//2, JUNCTION_Y+WATER_STREETS)


@lru_cache(maxsize=1)
def _south_edges():
    return tuple(-part[5] for part in pavement())

@lru_cache(maxsize=8192)
def centerline(y):
    parts = pavement()
    index = bisect_left(_south_edges(), -y)
    if index == len(parts) or y > parts[index][4]:
        return 0
    _,_,_,_,north,south,a,b = parts[index]
    t = (north-y)/(north-south)
    return a+(b-a)*t*t*(3-2*t)


def frontage(highway, streets, side, width=3):
    """Join highway exits on one straight with a parallel frontage road."""
    exits = set(streets)
    if len(exits) != len(streets) or len(exits) < 2 or side not in (-1, 1) or width < 1:
        raise ValueError("A frontage road needs distinct exits, a side, and a positive width")
    sockets = {y: x for model,x,y,*_ in highway if model == CROSSING}
    if not exits <= sockets.keys() or len({sockets[y] for y in exits}) != 1:
        raise ValueError("Town exits must meet aligned highway sockets")
    first, last = min(exits), max(exits)
    if any((y-first) % MODULE for y in exits):
        raise ValueError("Town exits must share the same road grid")
    center = sockets[first]
    outer = center+side*width*MODULE
    for y in streets:
        for lane in range(1, width+1):
            yield (CROSSING if lane == width else PATCHED,
                   (center+side*lane*MODULE,y,24), 0)
    for y in range(first+MODULE, last, MODULE):
        if y not in exits:
            yield (STRAIGHT, (outer,y,24), 90)

def layout():
    items = []
    def put(base,x,y,z=0,angle=0):
        items.append((base,(x,y,z),angle))
    for base,x,y,angle,*_ in pavement():
        put(base,x,y,24,angle)
    # Lower commercial street rejoins the highway at both ends. A third junction
    # at the underpass gives access to the water yard on the west.
    items.extend(frontage(pavement(), JUNCTION_Y, 1))
    for x in (-1024,-2048,-3072):
        put(PATCHED,x,0,24)
    # Two traversable elevations at the town crossing. Both ramp low ends
    # match the apron at +24. The upper travels east/west over the lower road.
    for x in (-1536,-512,512,1536):
        put(0x337CD,x,0,536)
    put(0x337E8,-4096,0,536,180)
    put(0x337E8,4096,0,536,0)
    for x in (-1536,1536):
        for y in (-740,740):
            put(0x395B,x,y,-850)
    # Low-end access lanes leading off the town road around the two ramp feet.
    for x in (-6144,-5120,-4096,-3072,-2048,-1024,4096,5120,6144):
        put(0x1DD4B if abs(x)==6144 else PATCHED,x,7168,24)
    for x in (-6144,6144):
        for y in range(1024,7168,1024):
            put(STRAIGHT,x,y,24,90)
    # Freight office, loading apron, fuel court, homes and places to stop.
    for row in (
        (0xBAF4E,1650,5300,0,90),(0xA28F9,1300,5950,0,95),
        (0xCB163,5500,3700,0,180),(0x101CA3,1850,2800,0,90),
        (0x367DA,4380,-2200,0,0),(0x7DF94,4010,-1630,0,90),
        (0x911A9,4900,-4600,0,180),(0x9DF9B,5000,-6200,0,180),
        (0x911A9,1100,-5300,0,0),(0x9DF9B,1400,-3200,0,0),
        (0x17F2E,3660,-4430,0,180),(0x17F2E,3600,-5980,0,180),
        (0x154B5,-3500,1850,0,15),(0x105CBB,-2450,1350,0,90),
        (0x7D323,-3300,-1550,0,75),(0x7D323,-3250,-2400,0,75),
        (0x75005,-2270,-1250,0,90),(0x15361F,-2270,-1550,0,90),
        (0x26607,-2600,-1750,0,90),(0x15849,-2910,-1430,0,90),
        (0x15848,-2920,-1530,0,90),
    ): put(*row)
    for y in (-6000,-3000,2200,4800,6500):
        put(0x1F970,3500,y,0,90)
    # Cistern Wells is built around the intake, with two signed connections
    # so a delivery vehicle can pull through town and rejoin the highway.
    items.extend(frontage(pavement(), WATER_STREETS, -1))
    for row in ((0x105CBB,-1850,50100,0,0),(0x105CBB,-1850,50600,0,0),
                (0x10515E,-4750,52300,0,15),(0xABF66,-3610,51300,0,90),
                (0x911A9,-4760,50200,0,90),(0x9DF9B,-4670,54000,0,90),
                (0xBAF4E,-4450,48200,0,180),(0x15849,-3920,52000,0,90),
                (0x9874E,-3880,51800,0,0),(0x1F970,-2500,51600,0,90)):
        put(*row)
    # Roadside landmarks break up the long basin and announce the approaches.
    for y,side,model in ((72704,1,0x10515E),(48128,-1,0x154B5),
                         (24576,1,0x7D323),(-24576,-1,0x105CBB),
                         (-49152,1,0x8F24B),(-73728,-1,0xBAF4E)):
        put(model,centerline(y)+side*1600,y,0,35)
    # Freight traffic and native services are concentrated at the stops. Keep
    # turnout aprons open, and distribute native sage/rock along the shoulders.
    for y in (72704,48128,-49152):
        for x,dy,model in ((2040,-700,0x7D323),(2390,550,0x105CBB),(900,40,0x106566)):
            put(model,centerline(y)+x,y+dy,0,90)
    scrub=random.Random(101)
    for y in range(-HALF_LENGTH,HALF_LENGTH,384):
        if abs(y)<10000 or abs(y-51200)<5000:
            continue
        for side in (-1,1):
            offset=scrub.uniform(850,6700)
            yy=y+scrub.uniform(-125,125)
            model=0x11650C if scrub.random()<.72 else scrub.choice((0x119888,0x119889,0x11988A))
            put(model,centerline(yy)+side*offset,yy,0,scrub.randrange(360))
    return items
