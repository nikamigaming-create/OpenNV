"""The largest things in Fallout Tactics. It painted most of them in dozens of pieces, all of which are always there together, so one
of the pieces stands for the whole and its foot is where that piece lies."""
import math

from mathutils import Vector, noise

from landmarks import around, on_ring
from machines import hose, ribs
from scenery import model
from sections import lined, loft, ragged, section
from shapes import turned
from works import flange

RUST, DARK = 'rust', 'rust_dark'


def tube(s, path, radii, stuff, sides=20, smooth=True, turn=0.0):
    """A round skin along a line that may lie or stand: each radius goes with a point. Faces outward."""
    path = [Vector(p) for p in path]
    way = (path[-1] - path[0]).normalized()
    side = way.cross(Vector((0, 0, 1)) if abs(way.z) < .9 else Vector((0, 1, 0))).normalized()
    up = side.cross(way)
    loft(s, [[p + (side * math.cos(math.tau * i / sides + turn) + up * math.sin(math.tau * i / sides + turn)) * r for i in range(sides)][::-1] for p, r in zip(path, radii)], stuff, smooth)


# ---- the cooling tower -----------------------------------------------------------------------------------------------

@model()
def cooling_tower(s):
    """A waisted tower of poured concrete with a brick core and a rusted grid in its mouth: 40 wide and 48 high."""
    middle = Vector((20, 20, 0))
    def reach(z):
        return 13.1 + 6.7 * max(0, (33 - z) / 31) ** 1.9 + max(0, z - 33) * .07
    around_, levels = 120, [2 + 42 * i / 48 for i in range(49)]
    rings = [[middle + Vector((math.cos(math.tau * a / around_) * reach(z), math.sin(math.tau * a / around_) * reach(z), z)) for a in range(around_)] for z in levels]
    # Where the concrete came off in ragged patches: an angle, a height and how far it reaches.
    patches = [(-1.95, 9, 3.4), (-.42, 6, 4.6), (-1.75, 40, 4), (-.5, 40.5, 3.6), (1.3, 14, 4), (2.7, 37, 4.4), (.6, 25, 3), (3.6, 8, 3.6)]

    rough = ragged(3, 0, 3)

    def gone(p):
        near = 0
        for a, z, far in patches:
            spot = middle + Vector((math.cos(a) * reach(z), math.sin(a) * reach(z), z))
            near = max(near, 1 - (Vector(p) - spot).length / far)
        return near + rough(p) * 1.1 - .28 if near else -1
    loft(s, rings, 'concrete_cream', True, False, gone, edge=(.5, 'concrete_cream'))
    # Behind it: mortar with courses of brick.
    loft(s, [[p - (p - Vector((20, 20, p.z))).normalized() * .5 for p in ring[::3]] for ring in rings[::3]], 'mortar', False, False)
    for a, z, far in patches:
        for course in range(int(-far * 1.3), int(far * 1.3) + 1):
            high = z + course * .72
            if not 2.2 < high < 43.6:
                continue
            for at in range(int(-far), int(far) + 1):
                angle = a + (at + course % 2 * .5) * 1.16 / reach(high)
                s.box(middle + Vector((math.cos(angle) * (reach(high) - .42), math.sin(angle) * (reach(high) - .42), high)), (.5, 1.08, .64), 'clay_red' if s.chance.random() < .8 else 'brick', turned(math.degrees(angle)))
    s.drum(middle, [(0, 20), (1.8, 20), (2.1, 19.7)], 'concrete_grey', 72)
    # The iron rim on top, with the grid sunk in it.
    s.drum(middle + Vector((0, 0, 44)), [(0, 14), (.5, 14.4), (.6, 13.6), (1.4, 13.6), (1.5, 14), (4, 14), (4, 11.4), (2, 11.2)], 'steel_rusty', 72)
    s.drum(middle + Vector((0, 0, 44.4)), [(0, 11.3), (.1, 11.3)], 'black', 48)
    for at in range(19):
        off = -10.4 + at * 1.155
        half = math.sqrt(max(0, 11.3 ** 2 - off ** 2))
        s.box(middle + Vector((off, 0, 46.7)), (.42, half * 2, .5), RUST if at % 3 else 'iron_pale')
        s.box(middle + Vector((0, off, 47.1)), (half * 2, .42, .4), 'iron_pale' if at % 4 else RUST)
    s.foot = (30, 20, 0)


# ---- chimneys --------------------------------------------------------------------------------------------------------

def chimney(s):
    """A chimney of large grey bricks that grows thinner, with an iron ring and a rail at its mouth: 20 wide, 128 high."""
    high, course = 116, 1.9
    def reach(z):
        return 9.9 - z * .0235
    s.drum((0, 0, 0), [(z, reach(z) - .3) for z in range(0, high + 1, 4)], 'mortar', 36)
    many = 26
    for row in range(int(high / course)):
        z = (row + .5) * course
        for at in range(many):
            a = math.tau * (at + row % 2 * .5) / many
            r = reach(z) + s.chance.uniform(-.05, .05)
            s.box(on_ring((0, 0), a, r - .45, z), (.9, math.tau * r / many - .16, course - .16), 'brick_grey' if s.chance.random() < .85 else 'stone_olive', turned(math.degrees(a)))


def chimney_part(s, start, end):
    section(s, chimney, (), (-99, -99, start), (99, 99, end))


for name_, start_, end_ in (('chimney_foot', 0, 19), ('chimney_low', 19, 38), ('chimney_middle', 38, 57), ('chimney_high', 57, 76), ('chimney_higher', 76, 95), ('chimney_neck', 95, 114)):
    model((name_, start_, end_))(chimney_part)


@model()
def chimney_mouth(s):
    """The open end: 16 wide and 14 high with its rail."""
    for row in range(4):
        for at in range(24):
            a = math.tau * (at + row % 2 * .5) / 24
            s.box(on_ring((0, 0), a, 7.35, .95 + row * 1.9), (.9, 1.88, 1.74), 'brick_grey', turned(math.degrees(a)))
    s.drum((0, 0, 0), [(0, 7.4), (7.6, 7.4), (7.6, 7.9), (8.3, 8), (8.4, 7.6), (9, 7.6), (9.1, 7.9), (9.5, 7.9), (9.5, 3.2), (6, 3)], 'rust_brown', 36)
    s.drum((0, 0, 6.2), [(0, 3), (.1, 3)], 'black', 24)
    ring = [on_ring((0, 0), a, 7.6) for a in around(24)]
    for z in (10.6, 12, 13.6):
        s.rod([p + Vector((0, 0, z)) for p in ring + ring[:1]], .16, 'rust_bright', 6, False)
    for p in ring[::3]:
        s.rod([p + Vector((0, 0, 9.4)), p + Vector((0, 0, 13.7))], .18, RUST, 6)


# ---- the blast furnace -----------------------------------------------------------------------------------------------

@model()
def blast_furnace(s):
    """The furnace on its four legs and the stove beside it, joined by a duct: 85, 54 and 66."""
    iron, crust = 'furnace_iron', 'furnace_crust'
    stove, bowl = Vector((18, 24, 0)), Vector((63, 30, 0))
    # The stove: a tower with a belt, a rounded shoulder that turns into the duct, and a platform with a rail.
    s.drum(stove, [(0, 17.6), (28, 17.6), (28.2, 18.3), (29.4, 18.3), (29.6, 17.9), (31, 17.9), (31.2, 18.3), (32.4, 18.3), (32.6, 17.6), (47.4, 17.6), (48, 17)], iron, 56)
    s.drum(stove + Vector((0, 0, 47.9)), [(0, 17), (.3, 17), (.3, 14.8), (.1, 14.6), (.1, 11.4), (.35, 11.2), (.4, 9.6), (.2, 9.4), (.2, 0.4)], crust, 56)
    ends = [(18, 7.4, 40.6), (26, 7.4, 40.6), (34, 11.8, 39), (40, 16, 37), (46, 17.4, 36)]
    loft(s, [[(x, y0, 33), (x, y1, 33), (x, y1, 47.8 - (x - 18) * .05), (x, y0, 47.8 - (x - 18) * .05)][::-1] for x, y0, y1 in ends], iron, False)
    # The rail stands round most of it. Its posts lean a little by now.
    posts = [stove + on_ring((0, 0), a, 16.2, 48) for a in around(12, .35)][:10]
    posts = [stove + on_ring((0, 0), math.radians(-100 - d), 16.2, 48) for d in range(0, 331, 30)]
    tops = [p + Vector((s.chance.uniform(-.4, .4), s.chance.uniform(-.4, .4), 10)) for p in posts]
    for foot, top in zip(posts, tops):
        s.rod([foot, top], .38, 'iron_pale', 8)
    s.rod(tops, .38, 'iron_pale', 8)
    s.rod([p.lerp(q, .5) for p, q in zip(posts, tops)], .3, 'iron_pale', 8)
    # What hangs on its wall: a framed door, bent pipes, a valve.
    def wall(angle, z, out=0.0):
        return stove + on_ring((0, 0), math.radians(angle), 17.6 + out, z)
    for start, end in ((-82, -52), (-52, -22)):
        for z in (3.6, 17.4):
            s.rod([wall(start + (end - start) * i / 6, z, .4) for i in range(7)], .55, iron, 8)
        for a in (start, end):
            s.rod([wall(a, 3.6, .4), wall(a, 17.4, .4)], .55, iron, 8)
        grid = [[wall(start + (end - start) * c / 8, 4 + r * 4.4, .25) for c in range(9)] for r in range(4)]
        s.sheet(grid, .3, 'burnt_metal')
        for z in (7.6, 13.4):
            s.rod([wall(start + 4 + (end - start - 8) * i / 5, z, .4) for i in range(6)], .3, iron, 6)
    hose(s, [wall(-84, 1, .8), wall(-84, 12, .8), wall(-82, 18.6, .8), wall(-70, 19.8, .8), wall(-50, 20.6, .8), wall(-44, 24, .8), wall(-43, 29, .6)], .75, iron, 5)
    hose(s, [wall(-150, 29, .6), wall(-150, 22, 1), wall(-146, 18.6, 1.4), wall(-138, 18.4, 1.4), wall(-134, 21, 1.2), wall(-134, 27, .4)], .8, iron, 4)
    hose(s, [wall(-134, 0, .7), wall(-134, 8, .7), wall(-131, 10.4, .9), wall(-120, 10.4, .9), wall(-117, 8.6, .9), wall(-116, 5, .5)], .7, iron, 4)
    turn = turned(-115 + 90) @ turned(90, 'X')
    spot = wall(-115, 5, -.6)
    s.drum(spot, [(0, 2.6), (1.6, 2.6), (1.8, 2.2), (3, 2.2), (3.2, 1.4), (3.7, 1.2)], iron, 20, turn)
    for a in around(8):
        s.drum(spot + turn @ on_ring((0, 0), a, 1.8, 3), [(0, .22), (.25, .16)], 'iron_pale', 6, turn)
    for a in (-172, -165, 178, 60, 95, 130):
        s.rod([wall(a, 0, .5), wall(a, 27.8, .5)], .5, iron, 8)
    # The furnace stands over a round plate on four footed legs.
    s.drum(bowl, [(0, 18.4), (1.6, 18.4), (2, 18)], crust, 48)
    for a in (45, 135, 225, 315):
        foot = bowl + on_ring((0, 0), math.radians(a), 21)
        turn = turned(a)
        s.box(foot + Vector((0, 0, 13)), (4, 4.6, 24), iron, turn)
        for side in (-1, 1):
            s.box(foot + turn @ Vector((0, side * 2.4, 13)), (5, .6, 24), 'burnt_metal', turn)
        s.box(foot + Vector((0, 0, 1)), (8.4, 6.4, 2), iron, turn, .8)
        s.box(foot + turn @ Vector((2.6, 0, 3)), (2.6, 4.4, 3), iron, turn, .5)
        s.box(foot + Vector((0, 0, 22)), (5.6, 6.6, 1.2), iron, turn)
    s.drum(bowl + Vector((0, 0, 20)), [(0, 8), (2, 12), (5, 15.6), (7, 17), (14, 17.4), (14.6, 18.6), (16, 18.6), (16.2, 21.8), (17.4, 21.8), (17.6, 19.4), (29, 19.4), (29.2, 21.9), (30.4, 21.9), (30.6, 19.6), (39, 19.6)], iron, 60)
    for a in around(30):
        for z in (37.5, 50.5):
            s.drum(bowl + on_ring((0, 0), a, 20.8, z), [(0, .5), (.35, .4)], 'burnt_metal', 6)
    # Its mouth is a lumpy crust of old slag round a deep bowl.
    many, profile = 96, [(58.6, 19.7), (60.6, 20.7), (63, 21), (65, 19.8), (65.8, 17.6), (64.6, 15.8), (61, 14.8), (56, 13.6), (51.6, 10), (49.8, 5), (49.4, .4)]
    rings = []
    for z, r in profile:
        ring = []
        for a in around(many):
            p = on_ring((0, 0), a, r, z)
            rough = noise.noise(p * .3) * 1.5 + noise.noise(p * .8) * .9 + noise.noise(p * 1.9) * .4
            ring.append(bowl + p + (Vector((math.cos(a), math.sin(a), 0)) * -.6 + Vector((0, 0, .7))) * rough * min(1, r / 8))
        rings.append(ring)
    loft(s, rings, crust, True, False)
    # The round port on its flank.
    turn = turned(-84)
    s.box(bowl + turn @ Vector((18.6, 0, 43)), (5, 13, 13), iron, turn)
    s.box(bowl + turn @ Vector((21, 0, 43)), (.6, 11, 11), 'burnt_metal', turn)
    s.drum(bowl + turn @ Vector((21, 0, 43.4)), [(0, 4.2), (1.6, 4), (1.8, 3.2), (2.6, 2.8), (2.7, .2)], iron, 24, turn @ turned(90, 'Y'))
    ribs(s, bowl + turn @ Vector((19.4, -5, 34.4)), bowl + turn @ Vector((19.4, 5, 34.4)), 5, (1, 1.2, 4), iron, turn)
    # The long duct that crosses before it.
    s.box((53, 6, 29), (35, 10.6, 8), iron)
    s.box((53, 6, 33.2), (35.6, 11.4, .8), crust)
    for x in (37, 46, 55, 64, 70):
        s.box((x, 6, 29), (1, 11.2, 8.6), 'burnt_metal')
    s.box((44, 13, 31), (14, 8, 12), iron)
    hose(s, [(40, 12, 36), (43, 10, 40), (46, 12, 42), (49, 18, 42)], .9, iron, 4)
    s.foot = (63, 30, 0)


# ---- the brewing vat -------------------------------------------------------------------------------------------------

@model()
def brewing_vat(s):
    """A great riveted vat with a domed lid whose four seams meet at a hatch: 28 wide and 22 high."""
    middle, steel = Vector((14, 14, 0)), 'iron'
    dome = [(14.6 + 6.6 * (1 - (r / 13) ** 2) ** .8, r) for r in (12.9, 12, 11.2, 10.2, 9, 7.8, 6.4, 5, 4)]
    s.drum(middle, [(1.6, 13.2), (14.6, 13.2)], steel, 64)
    many = 64
    rings = [[middle + on_ring((0, 0), a, r, z) for a in around(many)] for z, r in dome]
    loft(s, rings, 'steel_plate', True, False, stain=(RUST, ragged(5, .12, 7)))
    for z in (0, 13.6):
        s.drum(middle + Vector((0, 0, z)), [(0, 13.5), (.2, 14), (2, 14), (2.3, 13.6), (2.3, 13)], 'rust_brown', 64)
        for a in around(72):
            for h in (.6, 1.6):
                s.stone(middle + on_ring((0, 0), a, 14, z + h), (.3, .3, .3), 'iron_pale', 0, 0)
    # The upright plates: every joint has a double row of rivets.
    for a in around(10, .2):
        turn = turned(math.degrees(a))
        s.box(middle + on_ring((0, 0), a, 13.3, 7.8), (.3, 1.7, 11.4), steel, turn)
        s.box(middle + on_ring((0, 0), a, 13.42, 7.8), (.12, .2, 11.4), 'black', turn)
        for z in range(10):
            for side in (-.55, .55):
                s.stone(middle + turn @ Vector((13.5, side, 2.9 + z * 1.12)), (.26, .26, .26), 'iron_pale', 0, 0)
    stains = ragged(4.4, .1, 3)
    loft(s, [[middle + on_ring((0, 0), a, 13.26, z) for a in around(many)] for z in [1.8 + i * .85 for i in range(15)]], RUST, True, False, lambda p: -stains(p))
    for quarter in range(4):
        a = math.pi / 4 + quarter * math.pi / 2
        out, side = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
        for off in (-.95, .95):
            loft(s, [[middle + out * r + side * (off + w) + Vector((0, 0, z + h)) for w, h in ((-.5, 0), (.5, 0), (.4, .45), (-.4, .45))] for z, r in dome], steel, False)
            for t in range(16):
                r = 4.6 + t * .52
                z = 14.6 + 6.6 * (1 - (r / 13) ** 2) ** .8
                s.stone(middle + out * r + side * off + Vector((0, 0, z + .5)), (.28, .28, .24), 'iron_pale', 0, 0)
    top = dome[-1][0]
    s.drum(middle + Vector((0, 0, top - .3)), [(0, 4.4), (.5, 4), (.8, 3), (1.1, 2.9), (1.1, 1.6), (.9, 1.5), (1, .9), (1.2, .8)], 'steel_plate', 32)
    for a in around(26):
        s.stone(middle + on_ring((0, 0), a, 2.4, top + .85), (.26, .26, .24), 'iron_pale', 0, 0)
    s.foot = (18, 21, 0)


# ---- the space station -----------------------------------------------------------------------------------------------

HULL, GRIME = 'hull_cream', 'steel_rusty'


def truss(s, start, end, wide, stuff=GRIME, bays=6, thick=.14):
    """An open girder of four tubes."""
    start, end = Vector(start), Vector(end)
    way = (end - start).normalized()
    side = way.cross(Vector((0, 0, 1)) if abs(way.z) < .9 else Vector((0, 1, 0))).normalized() * wide / 2
    up = side.cross(way).normalized() * wide / 2
    corners = [side + up, side - up, -side - up, -side + up]
    for c in corners:
        s.rod([start + c, end + c], thick, stuff, 5)
    for at in range(bays + 1):
        p = start.lerp(end, at / bays)
        q = start.lerp(end, min(1, (at + 1) / bays))
        for i in range(4):
            s.rod([p + corners[i], p + corners[(i + 1) % 4]], thick * .8, stuff, 4)
            if at < bays:
                s.rod([p + corners[i], q + corners[(i + 1) % 4]], thick * .6, stuff, 4)


def solar_sail(s, foot, tip, wide, rows, look, lost=0.0):
    """Two rows of blue cells on a mast. Some of them are broken off at an angle."""
    foot, tip = Vector(foot), Vector(tip)
    truss(s, foot, tip, .9, 'gun_grey', rows * 2, .1)
    way, look = (tip - foot).normalized(), Vector(look)
    step = (tip - foot).length / (rows + .4)
    for row in range(rows):
        for out in (-1, 1):
            if s.chance.random() < lost:
                continue
            tall = step * .95
            spot = foot + way * step * (row + .75) + look * out * (.6 + wide / 2)
            face = way.cross(look).normalized()
            turn_axes = (look, face, way)
            def place(a, b, c):
                return spot + turn_axes[0] * a + turn_axes[1] * b + turn_axes[2] * c
            w, h = wide / 2, tall / 2
            cut = s.chance.random() < lost * .8
            shape = [(-w, -h), (w, -h), (w, h * (.1 if cut and out > 0 else 1)), (-w, h * (.1 if cut and out < 0 else 1))]
            first = s.add([place(a, .06, c) for a, c in shape] + [place(a, -.06, c) for a, c in shape])
            s.face([first + i for i in range(4)], 'solar_blue', [(a, c) for a, c in shape])
            s.face([first + i for i in (7, 6, 5, 4)], 'solar_blue', [(a, c) for a, c in shape][::-1])
            for (a, c), (b, d) in zip(shape, shape[1:] + shape[:1]):
                s.rod([place(a, 0, c), place(b, 0, d)], .11, 'gun_grey', 4)


def cage(s, middle, way, radius, long, stuff=HULL, bars=14):
    """A ladder of rails that runs round a module."""
    middle, way = Vector(middle), Vector(way).normalized()
    side = way.cross(Vector((0, 0, 1)) if abs(way.z) < .9 else Vector((0, 1, 0))).normalized()
    up = side.cross(way)
    spot = lambda a, off: middle + way * off + (side * math.cos(a) + up * math.sin(a)) * radius
    for off in (-long / 2, long / 2):
        ring = [spot(a, off) for a in around(28)]
        s.rod(ring + ring[:1], .15, stuff, 5, False)
    for a in around(bars):
        s.rod([spot(a, -long / 2), spot(a, long / 2)], .13, stuff, 5)


def clutter(s, middle, way, radius, long, count):
    """Boxes, hatches and pipes stuck on a round hull."""
    middle, way = Vector(middle), Vector(way).normalized()
    side = way.cross(Vector((0, 0, 1)) if abs(way.z) < .9 else Vector((0, 1, 0))).normalized()
    up = side.cross(way)
    for _ in range(count):
        a, off = s.chance.uniform(-.4, math.pi + .4), s.chance.uniform(-.5, .5) * long
        out = side * math.cos(a) + up * math.sin(a)
        turn = out.to_track_quat('Z', 'Y').to_matrix()
        size = (s.chance.uniform(.5, 1.6), s.chance.uniform(.5, 2), s.chance.uniform(.25, .6))
        s.box(middle + way * off + out * radius, size, s.chance.choice((HULL, GRIME, 'gun_grey', 'copper_worn')), turn)


def heap(s, start, end, wide, high, stuff='sand_heaped'):
    """A ridge of broken ground pushed up along a fallen module."""
    start, end = Vector(start), Vector(end)
    way = (end - start).normalized()
    side = Vector((-way.y, way.x, 0))
    long = (end - start).length + wide * .7
    middle = (start + end) / 2
    rows, columns = max(14, int(long)), 26
    grid = []
    for r in range(rows + 1):
        row = []
        v = r / rows * 2 - 1
        for c in range(columns + 1):
            u = c / columns * 2 - 1
            narrow = math.sqrt(max(0, 1 - abs(v) ** 4))
            p = middle + way * v * long / 2 + side * u * wide / 2 * (.25 + .75 * narrow) * (1 + noise.noise(Vector((v * 3, start.x * .1, u * .4))) * .35)
            up = (1 - abs(u) ** 2.6) * narrow * high * (.86 + noise.noise(p * .16) * .5) + noise.noise(p * .55) * .5 * narrow
            row.append(Vector((p.x, p.y, max(0, up) - (.3 if abs(u) == 1 or abs(v) == 1 else 0))))
        grid.append(row)
    s.sheet(grid, .05, stuff)
    for _ in range(int(long / 2)):
        v, u = s.chance.uniform(-.8, .8), s.chance.uniform(-.8, .8)
        p = middle + way * v * long / 2 + side * u * wide / 2
        s.stone((p.x, p.y, high * (1 - abs(u) ** 2.6) * .8), (s.chance.uniform(.8, 2.4), s.chance.uniform(.8, 2), s.chance.uniform(.6, 1.4)), stuff, .3, 1)


@model()
def space_station(s):
    """The station Mir where it came down: a hub with four modules in the ground and one that still stands on top. 110, 100 and 48."""
    hub = Vector((60, 48, 13))
    # The ground it ploughed up.
    heap(s, (8, 50, 0), (54, 48, 0), 23, 7.6)
    heap(s, (60, 10, 0), (60, 46, 0), 22, 7.4)
    heap(s, (58, 50, 0), (58, 92, 0), 23, 8)
    heap(s, (62, 48, 0), (94, 50, 0), 21, 7.8)
    # The hub with a ring at each of its doors.
    s.stone(hub, (12, 12, 12), GRIME, 0, 3)
    for way in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1)):
        w = Vector(way)
        tube(s, [hub + w * d for d in (4, 5.4, 5.6, 7, 7.2, 8.6)], (4.8, 4.8, 5.2, 5.2, 3.8, 3.8), GRIME, 24)
        turn = w.to_track_quat('Z', 'Y').to_matrix()
        for a in around(12):
            s.box(hub + w * 6.3 + turn @ on_ring((0, 0), a, 5.2), (.8, .8, 1.4), HULL, turn @ turned(math.degrees(a)))
    # The long module to the lower left with its dark engine end.
    line = lambda x: Vector((x, 48 + (60 - x) * .02, 13.4 - (52 - x) * .05))
    tube(s, [line(x) for x in (52, 50.6, 49, 38, 36.4, 24, 21, 19.4)], (4, 5.6, 6, 6, 6.5, 6.5, 5, 4.4), HULL, 32)
    tube(s, [line(x) for x in (19.6, 18, 17.6, 15)], (3.6, 3.6, 5, 5), GRIME, 24)
    tube(s, [line(x) for x in (15.2, 14.8, 7.4, 7)], (4.8, 5.6, 5.6, 5), 'gun_grey', 28)
    tube(s, [line(x) for x in (7.2, 6.8, 2.6, 2)], (4.8, 5, 4.2, 3.6), 'steel_rusty', 6, False, .5)
    tube(s, [line(x) for x in (2.2, .2, .2, 1.4)], (3, 3, 2.4, 2.2), HULL, 20)
    s.rod([line(.3) + on_ring((0, 0), a, 2.4).yzx for a in around(9)], .16, DARK, 5)
    for a in around(6):
        s.rod([line(.2), line(.2) + Vector((0, math.cos(a) * 2.6, math.sin(a) * 2.6))], .14, 'gun_grey', 5)
        s.rod([line(6.9) + Vector((0, math.cos(a) * 5, math.sin(a) * 5)), line(1) + Vector((0, math.cos(a) * 4, math.sin(a) * 4))], .22, HULL, 6)
    cage(s, line(11), (1, 0, 0), 5.8, 6, HULL, 12)
    cage(s, line(44), (1, 0, 0), 6.5, 4.4)
    cage(s, line(36), (1, 0, 0), 6.9, 1.2, HULL, 20)
    for x in (22.4, 30):
        s.stone(line(x) + Vector((0, -5.4, 2.4)), (3, 3, 3), 'copper_worn', 0, 2)
    clutter(s, line(28), (1, 0, 0), 6.4, 12, 16)
    clutter(s, line(11), (1, 0, 0), 5.6, 6, 22)
    # The module to the lower right runs its nose into the ground.
    line = lambda y: Vector((60, y, 13 - (40 - y) * .13))
    tube(s, [line(y) for y in (39.6, 38, 36, 33, 20, 17, 11, 8.4, 6.8)], (3.6, 3.6, 4.2, 5.4, 5.4, 4.6, 2.6, 2.4, 1.2), HULL, 28)
    cage(s, line(31.4), (0, 1, .13), 5.8, 4)
    s.stone(line(30) + Vector((2, 0, 5)), (3, 3, 3), 'copper_worn', 0, 2)
    clutter(s, line(25), (0, 1, .13), 5.3, 10, 16)
    for x in (55, 65):
        s.rod([(x, 33, 9), (x + (x - 60) * .2, 28, 10), (x + (x - 60) * .2, 20, 8), (x, 15, 6)], .18, HULL, 6)
    s.drum(line(9) + Vector((0, 0, 1.6)), [(0, 1.5), (1, 1.5), (1.1, 1), (2, 1)], HULL, 16)
    truss(s, line(9) + Vector((0, 0, 3)), (64, 4, 19), .9, 'gun_grey', 7)
    # The module to the upper left ends in a cluster of tanks.
    line = lambda y: Vector((59, y, 13 + (y - 56) * .06))
    tube(s, [line(y) for y in (56, 58, 60, 74, 77, 80)], (3.8, 5, 5.7, 5.7, 5, 3), HULL, 28)
    cage(s, line(63), (0, 1, 0), 6, 4)
    s.box(line(82.4), (5, 5, 5), GRIME)
    for a in around(6):
        s.drum(line(83) + Vector((math.cos(a) * 2.6, 0, math.sin(a) * 2.6 - 1.2)), [(0, 1), (.3, 1.3), (2.6, 1.3), (3, .8)], s.chance.choice((HULL, GRIME)), 12)
    clutter(s, line(82), (0, 1, 0), 3.2, 4, 18)
    tube(s, [(52, 82, 11), (51.6, 78, 10.4), (50.6, 66, 7)], (.7, .7, .7), HULL, 12)
    truss(s, (51.6, 84, 10), (50, 62, 5), 2.4, GRIME, 9)
    # The module to the upper right is wide and lies deep.
    line = lambda x: Vector((x, 48.4, 13 - (x - 68) * .08))
    tube(s, [line(x) for x in (68, 70, 73, 76, 90, 95, 97)], (3.8, 5, 5.6, 6.7, 6.9, 5.6, 3)[::1], HULL, 30)
    cage(s, line(79), (1, 0, 0), 7, 4)
    clutter(s, line(86), (1, 0, 0), 6.7, 12, 18)
    # The standing module: a neck, a tank with belts, and the box of its engine.
    line = lambda z: Vector((60, 48, z))
    tube(s, [line(z) for z in (20, 22.4, 23.4, 25.6, 36.8, 37, 38, 38.2, 42.6, 43)], (2.6, 2.6, 4, 6, 6.1, 6.6, 6.6, 5.9, 5.9, 5.2), HULL, 36)
    cage(s, line(29), (0, 0, 1), 6.4, 3, GRIME, 18)
    cage(s, line(26.6), (0, 0, 1), 6.3, 1.4, GRIME, 24)
    for a in around(8, .2):
        s.box(line(40.8) + on_ring((0, 0), a, 6), (.7, 3, 3), GRIME, turned(math.degrees(a)))
        s.box(line(43.4) + on_ring((0, 0), a, 5.2), (1.2, 1.6, .8), HULL, turned(math.degrees(a)))
    s.stone(line(34) + on_ring((0, 0), math.radians(-150), 6.6), (5.6, 5.6, 5.4), 'copper_worn', 0, 3)
    turn = turned(-60) @ turned(90, 'Y')
    s.drum(line(34) + on_ring((0, 0), math.radians(-60), 5.4), [(0, 1.9), (1.6, 1.9), (1.8, 1.4), (3.4, 1.4), (3.5, 1.7), (3.9, 1.6)], HULL, 18, turn)
    s.box(line(45), (6.6, 6.6, 5.4), GRIME)
    for a in range(4):
        for at in range(9):
            s.box(line(43.4 + s.chance.uniform(0, 3.4)) + turned(a * 90) @ Vector((3.4, s.chance.uniform(-2.8, 2.8), 0)), (.5, s.chance.uniform(.5, 1.4), s.chance.uniform(.5, 1.5)), s.chance.choice((DARK, 'gun_grey', HULL)), turned(a * 90))
    for at in range(14):
        s.box(line(47.8) + Vector((s.chance.uniform(-2.8, 2.8), s.chance.uniform(-2.8, 2.8), 0)), (s.chance.uniform(.6, 2), s.chance.uniform(.6, 2), .5), s.chance.choice(('copper_worn', HULL, RUST)))
    truss(s, line(24) + Vector((4.6, 5, 0)), line(42.6) + Vector((4.6, 5, 0)), 1.4, 'gun_grey', 9)
    # Sails of blue cells: one still whole, three torn.
    for foot, tip, look, wide, rows, lost in (((58.8, 68, 18.4), (59.6, 67, 47), (1, 0, 0), 4.6, 6, 0), ((44, 48.6, 19), (45, 50, 40), (.8, -.6, 0), 4.4, 6, .22), ((60, 17, 14.6), (59, 17, 36), (1, 0, 0), 4.2, 6, .25)):
        s.drum(Vector(foot) - Vector((0, 0, .8)), [(0, 1.9), (.6, 1.9), (.7, 1.3), (1.6, 1.2)], HULL, 16)
        solar_sail(s, foot, tip, wide, rows, look, lost)
    solar_sail(s, (39, 46, 20.4), (24, 46, 22), 4, 5, (0, 1, 0), .15)
    s.rod([(37, 47, 18), (39, 46, 20.4)], .7, HULL, 10)
    # Girders that came down round it.
    truss(s, (54, 41, 9), (52, 27, 1), 2, GRIME, 7)
    truss(s, (63, 40, 13), (56, 25, 1.4), 1.6, 'gun_grey', 8)
    truss(s, (48, 56, 14), (42, 63, .8), 2.2, GRIME, 6)
    truss(s, (47, 72, 14), (44, 58, 1), 1.8, 'gun_grey', 8)
    s.foot = (60, 48, 8)


# ---- the airship -----------------------------------------------------------------------------------------------------

@model()
def airship(s):
    """A great airship that lies burst in the sand with its ribs and wires bare: 40, 114 and 27. Its nose looks along -Y."""
    many, middle = 60, 20
    line = [(0, 14.6), (4, 16), (10, 17.2), (18, 18.4), (28, 19), (40, 19.4), (52, 19.4), (64, 18.8), (76, 17.2), (86, 14.8), (95, 11.6), (103, 8), (109, 4.6), (113, 1.8)]
    def reach(y):
        for (a, r), (b, q) in zip(line, line[1:]):
            if a <= y <= b:
                return r + (q - r) * (y - a) / (b - a)
        return line[-1][1]
    def spot(y, a, grow=0.0):
        r = reach(y) + grow
        return Vector((middle + math.cos(a) * r, y, 7.6 + (113 - y) * .004 + math.sin(a) * r))
    steps = 76
    places = [113 * i / steps for i in range(steps + 1)]
    rings = [[spot(y, a) + Vector((0, 0, noise.noise(Vector((y * .2, a * 3, 1))) * .35)) for a in around(many)] for y in places]
    # Where its skin burst: along the length, the angle in degrees, and how far each way.
    bursts = [(2, 90, 10, 200), (31, 128, 7, 42), (43, 150, 7, 30), (38, 205, 11, 40), (84, 150, 9, 62), (70, 78, 5, 18), (97, 80, 4, 24), (57, 60, 4, 16), (24, 40, 6, 20), (62, 20, 7, 26), (90, 10, 6, 30), (14, 160, 5, 30)]

    rough, moth = ragged(9, 0, 4), ragged(4, .43, 8)

    def gone(p):
        angle = math.degrees(math.atan2(p.z - 7.6, p.x - middle)) % 360
        if angle > 300:
            angle -= 360
        if -170 < angle < -25 or angle > 215:
            return 1
        burst = max(1 - math.hypot((p.y - at) / far, (angle - a) / wide) for at, a, far, wide in bursts)
        return max(burst + rough(p) * .9, moth(p))
    lined(s, rings, 'airship_skin', 'rust_brown', .3, False, gone, (RUST, ragged(6, .2, 12)))
    # Wooden ribs and the wires between them.
    for at in range(15):
        y = 1 + at * 7.6
        if y > 108:
            break
        broken = at in (5, 6)
        s.rod([spot(y, math.radians(d), -.7) for d in range(-14, 122 if broken else 196, 8)], .55 if at else .8, 'wood_brown', 6)
    for d in range(-8, 190, 9):
        s.rod([spot(y, math.radians(d), -.35) for y in range(0, 109, 9)], .11 if d % 27 else .26, 'wood_dark' if d % 27 == 0 else DARK, 4)
    for y in range(3, 106, 3):
        s.rod([spot(y, math.radians(d), -.35) for d in range(-8, 190, 14)], .08, DARK, 4)
    # A deck of boards, fallen beams and what is left of its rooms.
    for at in range(13):
        s.box((middle - 9 + at * 1.5, 50, 1.6 + s.chance.uniform(-.2, .2)), (1.4, 84, .3), 'wood_brown', turned(s.chance.uniform(-.5, .5)))
    for y in (12, 27, 42, 57, 72, 84):
        for out in (-1, 1):
            s.box((middle + out * 7, y, 6), (.8, .8, 10), 'wood_orange', turned(s.chance.uniform(-8, 8), 'Y'))
        s.box((middle, y, 11), (15, .8, .9), 'wood_orange', turned(s.chance.uniform(-7, 7), 'Y'))
        s.box((middle + 7.2, y + 6, 6), (.3, 9, 7.5), 'wood_brown')
    for _ in range(24):
        a = Vector((middle + s.chance.uniform(-11, 11), s.chance.uniform(-1, 96), s.chance.uniform(1, 3)))
        b = a + Vector((s.chance.uniform(-8, 8), s.chance.uniform(-7, 7), s.chance.uniform(1, 9)))
        s.box((a + b) / 2, (.7, .5, (b - a).length), s.chance.choice(('wood_orange', 'wood_brown', 'wood_dark')), (b - a).to_track_quat('Z', 'Y').to_matrix())
    for _ in range(16):
        s.stone((middle + s.chance.uniform(-9, 9), s.chance.uniform(4, 90), 2), (s.chance.uniform(1.4, 3), s.chance.uniform(1.4, 3), s.chance.uniform(1, 2.6)), 'wood_brown', .4, 1)
    # Its keel pushed the sand up along both flanks.
    for out in (-1, 1):
        rows, columns = 60, 7
        grid = []
        for r in range(rows + 1):
            y = -2 + r / rows * 112
            row = []
            for c in range(columns + 1):
                t = c / columns
                far = reach(max(0, min(113, y))) * .93 - 2 + t * 6 * (1 + noise.noise(Vector((y * .25, out * 5, 0))) * .8)
                up = (1 - t) ** 1.3 * (3 + noise.noise(Vector((y * .2, out * 3, t))) * 2.4) + noise.noise(Vector((y * .8, t * 4, out))) * .4 * (1 - t)
                row.append((middle + out * far, y, max(-.2, up) - (.3 if c == columns else 0)))
            grid.append(row if out > 0 else row[::-1])
        s.sheet(grid, .05, 'sand_heaped')
    s.sheet([[(middle - 15 + c * 3, y, .7 + noise.noise(Vector((c * .7, y * .15, 0))) * .7) for c in range(11)] for y in range(-2, 100, 4)], .05, 'sand_heaped')
    # The fins at its tail: one still up, one flat, one torn off.
    def fin(root, along, out, thick=.5):
        root, along, out = Vector(root), Vector(along), Vector(out)
        side = along.cross(out).normalized() * thick / 2
        shape = [root, root + along * .55 + out * .9, root + along * .95 + out, root + along]
        for way in (-1, 1):
            first = s.add(p + side * way for p in shape)
            s.face([first + i for i in ((0, 1, 2, 3) if way < 0 else (3, 2, 1, 0))], 'airship_skin', [(0, 0), (2, 2), (4, 2), (4, 0)])
        for i in range(4):
            s.rod([shape[i], shape[(i + 1) % 4]], .35, 'wood_dark', 6)
        for t in (.3, .5, .7, .9):
            s.rod([root + along * t, (root + along * t).lerp(root + along * (.35 + t * .6) + out * min(1, t * 1.5), .96)], .22, DARK, 5)
    fin((20, 92, 17), (0, 20, -7), (1, 5, 11))
    fin((29, 92, 8), (-7, 20, 0), (10, 5, 3))
    fin((11, 92, 6), (7, 20, 0), (-13, 4, -4.6))
    for a, b in (((2, 108, .6), (7, 112, 8)), ((-3, 103, .6), (3, 109, .9)), ((6, 114, .5), (6, 113, 7)), ((-5, 111, .6), (4, 104, 1.4))):
        a, b = Vector(a), Vector(b)
        s.box((a + b) / 2, (.7, .6, (b - a).length), 'wood_orange', (b - a).to_track_quat('Z', 'Y').to_matrix())
    s.foot = (30, 19, 0)


# ---- the power tower -------------------------------------------------------------------------------------------------

@model()
def power_tower(s):
    """A switch hut on a platform over crossed legs, with great insulators at its corners: 10, 11 and 24."""
    steel, dull = 'steel_dark', 'iron_pale'
    middle = Vector((5, 5.5, 0))
    for a in (45, 135, 225, 315):
        s.rod([middle + on_ring((0, 0), math.radians(a), 5.8, .2), middle + Vector((0, 0, 4.4)), middle + on_ring((0, 0), math.radians(a + 180), 3.8, 7.6)], .36, dull, 10)
        s.box(middle + on_ring((0, 0), math.radians(a), 5.8, .15), (1.3, 1.3, .3), steel, turned(a))
    for z in (7.4, 11.4):
        for x, y, w, d in ((5, .6, 8, .5), (5, 10.4, 8, .5), (.9, 5.5, .5, 10), (9.1, 5.5, .5, 10)):
            s.box((x, y, z), (w, d, .6), steel)
    for x in (1.1, 8.9):
        for y in (.8, 10.2):
            s.box((x, y, 9.4), (.5, .5, 4), dull)
    for at in range(7):
        s.box((5, 1.6 + at * 1.3, 8.8), (6.6, .3, .8), steel)
    s.box((5, 5.5, 9.8), (4.4, 5, 2.4), 'gun_dark')
    s.box((5, 5.5, 12), (10, 11, .5), dull)
    # The hut with its shutters.
    s.box((5, 5.5, 14.4), (6.4, 7.2, 4.4), 'boards_violet')
    for z in (12.6, 16.4):
        s.box((5, 5.5, z), (6.8, 7.6, .4), steel)
    for x in (3.4, 6.4):
        s.box((x, 1.8, 14.6), (1.9, .2, 1.7), 'iron_pale')
        s.box((x, 1.72, 14.6), (1.5, .2, 1.3), 'gun_dark')
    for y in (3.8, 7):
        for x in (1.75, 8.25):
            s.box((x, y, 14.6), (.2, 2, 1.7), 'iron_pale')
            s.box((x + (.06 if x > 5 else -.06), y, 14.6), (.2, 1.6, 1.3), 'gun_dark')
    # A roof of bars on four posts.
    for x in (2.4, 7.6):
        for y in (2.6, 8.4):
            s.box((x, y, 17.4), (.4, .4, 1.8), dull)
    for y in (1.6, 9.4):
        s.box((5, y, 18.4), (7.8, .5, .6), 'wood_olive')
    for x in (1.3, 8.7):
        s.box((x, 5.5, 18.4), (.5, 8.2, .6), 'wood_olive')
    for at in range(12):
        s.box((1.9 + at * .56, 5.5, 18.5), (.2, 7.6, .3), steel)
    for y in (3.4, 5.5, 7.6):
        s.rod([(-.2, y, 17.9), (10.2, y, 17.9)], .12, dull, 6)
        for x in (-.2, 10.2):
            s.stone((x, y, 17.9), (.5, .5, .5), dull, 0, 1)
    for x in (.9, 9.1):
        for y in (1.1, 9.9):
            s.drum((x, y, 12.2), [(h * .36, .85 if h % 2 else .55) for h in range(11)] + [(4, .3), (4.5, .25)], 'porcelain_grey', 16)
    # The red lamp on its mast.
    s.rod([(5, 8.6, 18.6), (5, 8.6, 21)], .3, dull, 8)
    s.drum((5, 8.6, 20.8), [(0, .6), (.3, .9), (.5, .9)], dull, 14)
    s.drum((5, 8.6, 21.3), [(0, .8), (.6, 1), (1.4, .9), (1.9, .4)], 'lamp_red', 14)
    s.drum((5, 8.6, 23.1), [(0, .5), (.2, .6), (.6, .3), (.9, .1)], dull, 12)
