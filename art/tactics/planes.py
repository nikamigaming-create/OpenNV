"""The aircraft of Fallout Tactics that came down, and the robots' flyer. Each lies the way its original does."""
import math

from mathutils import Matrix, Vector, noise

from landmarks import around, on_ring
from machines import hose, ribs
from scenery import model, wheel
from sections import lined, loft, oval, ragged
from shapes import turned
from vehicles import drift
from wrecks import seat

RUST, DARK, FLAME = 'rust', 'rust_dark', 'rust_bright'


def aerofoil(s, root, tip, chords, way, stuff, thick=.9, stain=None, gone=None, crumple=0.0, round_tip=True, steps=8):
    """A wing or fin from its root to its tip. Way points from its front edge to its back edge, and the chords say how deep it is."""
    root, tip, way = Vector(root), Vector(tip), Vector(way).normalized()
    span = tip - root
    way = (way - span * way.dot(span) / span.length_squared).normalized()
    up = span.cross(way).normalized()
    rings = []
    for at in range(steps + 1):
        t = at / steps
        deep = chords[0] + (chords[1] - chords[0]) * t
        if round_tip and at >= steps - 1:
            deep *= .86 if at == steps - 1 else .45
        high = thick * (1 - t * .6) * (.4 if at == steps else 1)
        spot = root + span * t
        if crumple:
            spot += up * noise.noise(Vector((t * 3.1, root.x, root.y))) * crumple * (.3 + t)
        rings.append([spot + way * deep * (a - .4) + up * high * b * .5 for a, b in ((0, 0), (.06, .55), (.28, 1), (.6, .7), (1, .05), (1, -.05), (.6, -.5), (.28, -.7), (.06, -.45))])
    loft(s, rings, stuff, True, True, gone, stain)


def nacelle(s, start, end, radius, stuff, stain, shut=False):
    """The housing of an engine torn off its wing, open at the end it starts with."""
    start, end = Vector(start), Vector(end)
    turn = (end - start).to_track_quat('Z', 'Y').to_matrix()
    long, many = (end - start).length, 20
    profile = ((0, .9), (.05, 1), (.16, 1.02), (.3, 1), (.31, .96), (.7, .9), (1, .25 if shut else .78))
    rings = [[start + turn @ on_ring((0, 0), a, radius * r, long * t) for a in around(many)] for t, r in profile]
    lined(s, rings, stuff, DARK, .2, False, ragged(2.6, .46, start.x), stain)
    for t in (.16, .31, .7):
        s.rod([start + turn @ on_ring((0, 0), a, radius * 1.02 if t < .4 else radius * .92, long * t) for a in around(24) + [math.tau]], .1, RUST, 5, False)
    s.drum(start, [(long * .14, radius * .86), (long * .15, radius * .86)], DARK, 20, turn)
    for a in around(9):
        s.box(start + turn @ on_ring((0, 0), a, radius * .55, long * .1), (.7, .7, long * .14), DARK, turn @ turned(math.degrees(a)))
    s.drum(start, [(0, radius * .3), (long * .12, radius * .34)], 'steel_rusty', 12, turn)


def bank(s, x, y, wide, deep, high):
    """A drift of sand with its middle here."""
    first = len(s.points)
    drift(s, wide, deep, high)
    s.points[first:] = [p + Vector((x - wide / 2, y - deep / 2, 0)) for p in s.points[first:]]


def shard(s, spot, long, wide, turn, dip, stuff):
    s.box(spot, (long, wide, .12), stuff, turned(turn) @ turned(dip, 'Y') @ turned(12, 'X'), .8)


# ---- the white fighter, in two parts ---------------------------------------------------------------------------------

WHITE = 'hull_dusty'


@model()
def white_fighter_nose(s):
    """The front of a fighter with its cage of a cockpit, its belly in the sand: 20, 11 and 8. Its nose looks along +X."""
    many = 24
    body = ((0, 4.5, 2.1, 2.5), (2, 4.3, 2.2, 2.6), (5, 3.9, 2.35, 2.7), (7, 3.7, 2.45, 2.75), (9, 3.4, 2.5, 2.75), (11, 3.2, 2.55, 2.7), (13, 2.9, 2.5, 2.6), (15.6, 2.5, 2.35, 2.4), (15.7, 2.5, 2.5, 2.5), (17.4, 2.3, 2.35, 2.35), (18.2, 2.2, 1.9, 1.9))
    rings = [[(x, 5.5 - px, pz) for px, _, pz in oval(0, (0, z), w, h, many)] for x, z, w, h in body]

    def skin(ring, point):
        up = math.sin(math.tau * (point + .5) / many)
        return None if ring in (3, 4) and up > .72 else WHITE
    torn = ragged(1.5, .1, 3)
    lined(s, rings, skin, DARK, .18, False, lambda p: torn(p) if 5 < p.x < 11.5 and p.y < 5 and p.z < 2.6 else -1, (FLAME, ragged(.9, .26, 8)))
    for x in (7, 9, 11):
        z = 3.7 - (x - 7) * .12
        s.rod([(x, 5.5 + math.cos(a) * 1.7, z + 1.7 + math.sin(a) * 2.3) for a in [math.pi * i / 8 for i in range(9)]], .1, RUST, 5)
    for a in (.1, .3, .5, .7, .9):
        s.rod([(x, 5.5 + math.cos(math.pi * a) * 1.7, 5.4 - (x - 7) * .12 + math.sin(math.pi * a) * 2.3) for x in (7, 9, 11)] + [(12.6, 5.5 + math.cos(math.pi * a) * 1.4, 5.1)], .08, RUST, 5)
    seat(s, (8, 5.5, 2.4), 1.5, 'leather_dark', turned(90))
    s.box((10.6, 5.5, 4.4), (.4, 2.6, 1.2), 'gun_black')
    s.drum((17.4, 5.5, 2.3), [(0, 2.1), (.1, 2)], DARK, 20, turned(84, 'Y'))
    s.drum((17.5, 5.5, 2.3), [(0, 1.3), (1.1, 1.2), (1.9, .7), (2.2, .2)], WHITE, 18, turned(84, 'Y'))
    for x in (4.9, 13, 16.6):
        z, r = 3.9 - (x - 5) * .14, 2.66 - max(0, x - 11) * .05
        s.rod([(x, 5.5 + math.cos(a) * r * .93, z + math.sin(a) * r * 1.02) for a in around(24) + [math.tau]], .05, 'steel_rusty', 4, False)
    s.box((2.4, 5.6, 7.8), (.5, .2, 2.4), RUST, turned(24, 'Y'))
    bank(s, 9.5, 5, 19, 9, 1.2)
    for x, y, turn in ((5, 2.4, 20), (7.6, 1.6, 70), (9, 2.8, -30)):
        shard(s, (x, y, 1.3), 1.8, .9, turn, 24, FLAME)
    s.foot = (10, 5.5)


@model()
def white_fighter_tail(s):
    """Its tail, thrown up on end with fin and tailplane: 13, 15 and 15."""
    many, stain = 20, (FLAME, ragged(.9, .24, 4))
    start, end = Vector((11.8, 7.7, 5.8)), Vector((1.6, 8.3, 10.5))
    turn = (end - start).to_track_quat('Z', 'Y').to_matrix()
    long = (end - start).length
    lip = ragged(1.6, .14, 7)
    rings = [[start + turn @ on_ring((0, 0), a, r, long * t) for a in around(many)] for t, r in ((0, 2.8), (.1, 2.6), (.3, 2.25), (.55, 1.8), (.8, 1.25), (1, .7))]
    lined(s, rings, WHITE, DARK, .16, False, lambda p: lip(p) if (p - start).length < 3.4 else -1, stain)
    for t, r in ((.12, 2.5), (.3, 2.2), (.5, 1.85)):
        s.rod([start + turn @ on_ring((0, 0), a, r - .1, long * t) for a in around(20) + [math.tau]], .1, RUST, 5, False)
    aerofoil(s, (4.6, 8.3, 9.4), (2.2, 8.3, 15.9), (5.2, 2.8), (-1, 0, .3), WHITE, .5, stain, ragged(1.4, .55, 2))
    for tip in ((1, -1, 10.4), (2.4, 17.3, 8.4)):
        aerofoil(s, (3.8, 8.2, 9.6), tip, (4.4, 2.7), (-1, 0, .4), WHITE, .5, stain, ragged(1.2, .56, tip[1]))
        s.rod([Vector((3, 8.2, 9.9)).lerp(Vector(tip), t) + Vector((-.9, 0, .5)) for t in (.15, .9)], .06, DARK, 4)
    s.foot = (6.5, 7.5)


# ---- the red-marked fighter ------------------------------------------------------------------------------------------

@model()
def crashed_fighter(s):
    """A fighter that slid to a stop on its belly, one wing torn off, its propeller bent: 24, 32 and 7."""
    camo, bare, many = 'rust_brown', 'fighter_skin', 24
    body = ((2.9, 2.2, 1.3, 1.3), (3.4, 2.2, 1.7, 1.7), (5.4, 2.3, 1.95, 2), (6.6, 2.4, 2, 2.1), (8.4, 2.5, 2, 2.2), (10.4, 2.6, 2.05, 2.3), (12.4, 2.7, 2.05, 2.3), (14.4, 2.9, 2.05, 2.3), (16.4, 3, 2, 2.3), (19, 3.3, 1.85, 2.1), (22, 3.7, 1.65, 1.9), (25, 4.1, 1.4, 1.65), (27.4, 4.5, 1.2, 1.45), (30, 5.5, 1.05, 1.35), (33, 6.6, .85, 1.25))
    middle = lambda y: 12.3 - max(0, y - 27) * .16

    def skin(ring, point):
        up = math.sin(math.tau * (point + .5) / many)
        return None if 4 <= ring < 8 and up > .28 else bare
    rings = [oval(y, (middle(y), z), w, h, many) for y, z, w, h in body]
    burnt = ragged(3.4, .16, 2)
    lined(s, rings, skin, 'char', .16, False, None, ('burnt_metal', lambda p: burnt(p) + (.25 if p.y > 28 or p.y < 9 else 0)))
    # The cage of the cockpit, all its glass gone.
    for y in (8.2, 9.8, 11.4, 13, 14.6, 16.2):
        z = 2.5 + (y - 8) * .06
        s.rod([(12.3 + math.cos(a) * 2, y + (s.chance.uniform(-.2, .2)), z + .7 + math.sin(a) * 2.5) for a in [math.pi * i / 8 for i in range(9)]], .13, 'gun_black', 5)
    for a in (.02, .22, .4, .6, .78, .98):
        s.rod([(12.3 + math.cos(math.pi * a) * 2, y, 3.2 + (y - 8) * .06 + math.sin(math.pi * a) * 2.5) for y in (8.2, 10.8, 13.6, 16.2)], .1, 'gun_black', 5)
    s.rod([(10.6, 8.6, 5), (13.8, 11, 5.2)], .12, 'gun_black', 5)
    seat(s, (12.3, 13.4, 1.8), 1.6, 'burnt_metal')
    s.box((12.3, 9.4, 3.2), (3, .4, 1.4), 'gun_black')
    for y in (26, 26.8):
        s.rod([(12.3 + math.cos(a) * 1.36, y, 4.3 + math.sin(a) * 1.62) for a in around(24) + [math.tau]], .16, 'cloth_white', 5, False)
    for side in (-1, 1):
        s.drum((12.3 + side * 1.72, 19.6, 3.5), [(0, 1.45), (.12, 1.4)], 'paint_red', 22, turned(90 * side, 'Y'))
    s.rod([(12.3, 23, 5.4), (12.5, 22.6, 8)], .07, 'steel_dark', 4)
    # Nose and propeller.
    s.drum((12.3, 3, 2.2), [(0, 1.3), (.8, 1.1), (1.5, .5), (1.7, .1)], 'steel_dark', 16, turned(90, 'X'))
    for a, bend in ((.5, 1.6), (2.7, 3), (4.5, .6)):
        path = [Vector((12.3 + math.cos(a) * r, 1.9 + (r / 4.4) ** 2 * bend, max(.2, 2.3 + math.sin(a) * r))) for r in (.4, 1.6, 2.9, 4.2, 5)]
        side = Vector((-math.sin(a), .5, math.cos(a)))
        loft(s, [[p - side * w, p + Vector((0, -.13, 0)), p + side * w, p + Vector((0, .13, 0))] for p, w in zip(path, (.25, .5, .62, .55, .2))], 'gun_black', False)
    # Wings and tailplanes: one of each still hangs on.
    patches = lambda seed: (bare, ragged(3.2, .02, seed))
    aerofoil(s, (13.6, 11.6, 2), (31.4, 11.4, 4.9), (7.6, 3.8), (0, 1, .12), camo, .8, patches(4), ragged(2.4, .55, 3), 1.6)
    aerofoil(s, (3.6, 6.4, .9), (-1.4, 21.6, 1.1), (8, 5.6), (1, .2, .05), camo, .8, patches(9), ragged(2.6, .5, 6), 1)
    aerofoil(s, (11.4, 30.4, 5.2), (.8, 30.8, 4.3), (4.6, 2.6), (0, 1, 0), camo, .5, patches(2), ragged(1.8, .5, 8), 1)
    aerofoil(s, (18.4, 27.6, .5), (24, 28.6, 1.8), (4, 2.4), (0, 1, .2), camo, .5, patches(5), ragged(1.6, .42, 1), 1.4, False)
    for spot, way in (((28, 11.5, 5), Vector((0, 0, 1))), ((.2, 18.4, 1.75), Vector((0, 0, 1)))):
        s.drum(spot, [(-.32, 1.25), (.02, 1.2)], 'paint_red', 9, way.to_track_quat('Z', 'Y').to_matrix(), .7)
    bank(s, 13, 7.5, 17, 16, 1)
    bank(s, 9.5, 20, 22, 21, 1.3)
    for _ in range(46):
        x, y = s.chance.uniform(1, 21), s.chance.uniform(12, 30)
        size = s.chance.uniform(.5, 1.3)
        s.stone((x, y, .35 if y > 26 else .9), (size * 1.4, size, size * .6), 'rock_tan' if s.chance.random() < .4 else 'stone_tan', .3, 1)
    s.foot = (12, 16)


# ---- the lost airliner -----------------------------------------------------------------------------------------------

SILVER = 'steel'


@model()
def airliner_wing(s):
    """A wing of a small airliner flat in the sand with its engine beside it: 40, 38 and 5."""
    worn = (RUST, ragged(3.4, .12, 3))
    aerofoil(s, (16.6, 15.4, 1.2), (39, 37.6, 2), (14.6, 9), (-1, 1, 0), SILVER, 1.5, worn, ragged(4, .66, 5), .5, steps=12)
    aerofoil(s, (27.6, 17.2, 1), (40.4, 34.6, 1.8), (2.6, 1.5), (-1, .7, 0), SILVER, .7, (FLAME, ragged(2.6, -.1, 2)), None, .4)
    # Seams of its plates.
    for t in (.12, .3, .5, .7):
        spot = Vector((16.6, 15.4, 1.98)).lerp(Vector((39, 37.6, 2.45)), t)
        s.box(spot + Vector((-.6, .6, 0)), (11.6 - t * 5, .1, .06), DARK, turned(-45))
    nacelle(s, (.8, 18.2, 2), (14.6, 9.8, 2.1), 2.6, SILVER, (FLAME, ragged(2, .08, 1)), True)
    for a, b in (((9, 15.6, 2.4), (21, 9.6, 2.2)), ((11, 16.8, 2.2), (20, 12.4, 2.4))):
        s.rod([a, b], .14, FLAME, 5)
    # A blade of the propeller comes up out of the sand twice.
    path = [Vector(p) for p in ((2.4, 10.2, .1), (4.6, 7.6, 1.6), (8.4, 4.9, 2.2), (12.4, 2.8, 1.9), (17.2, .8, .6))]
    loft(s, [[p + Vector((-.25, -.5, 0)) * w, p + Vector((0, 0, .8)) * w, p + Vector((.25, .5, 0)) * w, p - Vector((0, 0, .8)) * w] for p, w in zip(path, (.6, 1, 1.1, 1.1, .7))], SILVER, True, stain=(DARK, ragged(1.6, .1, 6)))
    bank(s, 10.4, 9, 22, 18, 2)
    bank(s, 23.6, 17.4, 15, 12, 1.7)
    for spot, long, turn, dip in (((1.4, 27.6, .6), 3.6, 30, 20), ((4.4, 28.6, 1), 4.6, 80, 60), ((.6, 24, .5), 2.6, -30, 10), ((6, 25.4, .5), 2, 50, 15)):
        shard(s, spot, long, .9, turn, dip, RUST)
    s.foot = (20, 19)


@model()
def airliner_wing_far(s):
    """Its other wing, with a wheel and an engine in the sand: 40, 38 and 5."""
    worn = ('gun_black', ragged(3, .1, 8))
    aerofoil(s, (13.6, 22, 1.4), (41.4, 5, 1.8), (11.4, 5.4), (-.5, -.86, 0), SILVER, 1.5, worn, ragged(4, .66, 9), .4, steps=12)
    for t in (.16, .36, .56, .76):
        spot = Vector((13.6, 22, 2.2)).lerp(Vector((41.4, 5, 2.3)), t)
        s.box(spot + Vector((-.6, -1, 0)), (.1, 9 - t * 5, .06), DARK, turned(-31))
    nacelle(s, (-.4, 17.6, 1.9), (4.6, 22, 2.6), 2.7, SILVER, worn)
    s.sheet([[(.8, 27.2, .1), (3.4, 26.8, .1)], [(3.4, 27.8, 3), (5, 27.4, 3.4)], [(7, 28.4, 6.4), (7.8, 28.2, 6.6)]], .14, 'silver_worn')
    bank(s, 8.4, 23.4, 18, 14, 2.8)
    bank(s, 17, 7.4, 14, 10, 1.4)
    bank(s, 25, 20.6, 12, 5, 1.6)
    # A wheel of its undercarriage with the struts still on.
    wheel(s, (18.6, 6.4, 2.2), 1.9, 1.2, turn=60)
    for a, b in (((11.6, 10.6, 1.4), (17.6, 7, 2.4)), ((12.6, 8.4, 1), (18, 6, 1.4)), ((11.6, 10.6, 1.4), (13.4, 7.6, 2.8)), ((13.4, 7.6, 2.8), (18, 6.6, 3.2)), ((14, 9.4, 1.8), (13.4, 7.6, 2.8))):
        s.rod([a, b], .13, 'gun_black', 5)
    s.foot = (20, 19)


@model()
def airliner_tail(s):
    """The scorched tail of the airliner on its side, one half of its tailplane in the air: 21, 18 and 20."""
    scorched, pale, many = 'char', (SILVER, ragged(1.1, .2, 5)), 22
    start, end = Vector((-.4, 11.8, 1.1)), Vector((13, 8.8, 7.4))
    turn = (end - start).to_track_quat('Z', 'Y').to_matrix()
    long = (end - start).length
    rings = [[start + turn @ on_ring((0, 0), a, r, long * t) for a in around(many)] for t, r in ((0, 3), (.2, 2.8), (.45, 2.4), (.7, 1.9), (.9, 1.3), (1, .6))]
    lined(s, rings, scorched, DARK, .18, False, ragged(2.2, .5, 2), pale)
    for t, r in ((.04, 2.98), (.25, 2.74), (.5, 2.3), (.75, 1.8)):
        s.rod([start + turn @ on_ring((0, 0), a, r, long * t) for a in around(24) + [math.tau]], .06, DARK, 4, False)
    back = end - start
    middle = Vector((11, 8.9, 6.8))
    down, up = Vector((18.6, 2, .9)), Vector((5.6, 14, 16.6))
    aerofoil(s, middle, down, (8.6, 6), back, scorched, .8, pale, ragged(2.6, .6, 4))
    aerofoil(s, middle, up, (8.4, 5), back, scorched, .8, (SILVER, ragged(1.4, .34, 7)), ragged(2.6, .6, 6))
    # An oval fin stands across each end. One broke in half.
    out = back.cross(up - middle).normalized()
    aerofoil(s, up + out * .2, up + out * 4.4, (6, 4), back, scorched, .5, pale)
    aerofoil(s, up - out * .2, up - out * 3.4, (6, 3.6), back, scorched, .5, pale)
    aerofoil(s, down + Vector((.4, -.6, 0)), down + Vector((.6, -1.2, 3)), (4.6, 2.8), back, scorched, .5, pale)
    bank(s, -.4, 12, 9, 8, 3)
    bank(s, 15.6, 7.4, 13, 9, 1.6)
    s.foot = (10.5, 9)


# ---- the robots' flyer -----------------------------------------------------------------------------------------------

@model()
def robot_flyer(s):
    """The robots' flyer in its bay, fed through hoses by a tall console: 57, 61 and 27. Its nose looks along +X."""
    bronze, trim, steel, many = 'flyer_bronze', 'hull_cream', 'gun_steel', 32
    rub = ('bronze_worn', ragged(5, .42, 3))
    body = ((0, 9.6, .8, .7), (.8, 9.8, 2.6, 2), (2.6, 10.2, 4.7, 3.6), (6, 11, 6.6, 5.2), (11, 11.6, 7.8, 6.1), (17, 11.7, 8.2, 6.1), (23, 11.4, 8, 5.6), (29, 10.8, 7.4, 4.9), (35, 10, 6.4, 4.2), (41, 9.2, 5.2, 3.4), (46, 8.6, 4, 2.7), (48, 8.4, 3.2, 2.2))
    nose, along = Vector((57, 34, 0)), Vector((-47, 9, 0)).normalized()
    side = Vector((0, 0, 1)).cross(along)
    lay = Matrix((side, along, Vector((0, 0, 1)))).transposed()

    def on(x, y, z):
        return nose + lay @ Vector((x, y, z))

    def skin(y, angle, out=0.0):
        """A place on the hull: how far behind the nose and at which angle, with the way it looks."""
        for (y0, z0, w0, h0), (y1, z1, w1, h1) in zip(body, body[1:]):
            if y0 <= y <= y1:
                t = (y - y0) / (y1 - y0)
                z, w, h = z0 + (z1 - z0) * t, w0 + (w1 - w0) * t, h0 + (h1 - h0) * t
        look = Vector((math.cos(angle) / w, 0, math.sin(angle) / h)).normalized()
        return on(*(Vector((math.cos(angle) * w, y, z + math.sin(angle) * h)) + look * out)), lay @ look

    loft(s, [[on(*p) for p in oval(y, (0, z), w, h, many, .9)] for y, z, w, h in body], bronze, stain=rub)
    # Bright strips along its back, and a raised spine.
    for angle in (.62, 1.1, math.pi - 1.1, math.pi - .62):
        s.rod([skin(y, angle, .02)[0] for y in (2.6, 6, 11, 17, 23, 29, 35, 41, 46)], .22, trim, 6)
    loft(s, [[on(x * w, y, z + up) for x, up in ((-1, -.8), (-.7, .5), (.7, .5), (1, -.8))] for y, z, w in ((5, 15.6, 1), (11, 17.5, 2.2), (20, 17.5, 2.6), (30, 15.6, 2.4), (38, 13.8, 1.6))], bronze, stain=rub)
    # Its wings are swept back. The far one lost the skin of its tip.
    back = along
    near_tip, far_tip = Vector((10.8, 16.4, 4.6)), Vector((6.4, 64, 8.8))
    for root, tip in ((on(5.4 if side.y < 0 else -5.4, 30, 9.4), near_tip), (on(-5.4 if side.y < 0 else 5.4, 30, 9.4), far_tip)):
        bare = tip is far_tip
        last = root.lerp(tip, .8) if bare else tip
        aerofoil(s, root, last, (17, 7.6 if bare else 6), back, bronze, 2.4, rub, steps=6, round_tip=not bare)
        for shift in (-.36, .5):
            s.rod([root + back * 17 * shift + Vector((0, 0, .5)), last + back * (6.6 if bare else 5) * shift + Vector((0, 0, .3))], .24, trim, 6)
        if bare:
            for at in range(6):
                shift = -.35 + at * .18
                s.rod([last + back * 7 * shift, tip + back * 4 * shift], .12, steel, 5)
            for at in range(5):
                spot = last.lerp(tip, at / 4)
                s.rod([spot + back * -2.4, spot + back * 3.8], .1, steel, 5)
        else:
            # Barrels under the tip.
            for shift in (-1, .4, 1.8):
                s.rod([tip + back * (shift + 1) + Vector((0, .6, -.8)), tip + back * (shift - 5) + Vector((0, .6, -.8))], .34, steel, 10)
                s.rod([tip + back * (shift - 5) + Vector((0, .6, -.8)), tip + back * (shift - 6.4) + Vector((0, .6, -.8))], .2, 'bronze_old', 8)
        panel = root.lerp(tip, .42) + back * 4.6
        s.box(panel + Vector((0, 0, .7)), (2.4, 9, .24), trim, Matrix(((tip - root).normalized().cross(Vector((0, 0, 1))), (tip - root).normalized(), Vector((0, 0, 1)))).transposed())
    # The engine on its back, with two fins.
    pipe = lambda x, r: [Vector((x, 42 - (x - 7) * .06 + math.cos(a) * r, 13.6 + (x - 7) * .08 + math.sin(a) * r)) for a in around(26)]
    loft(s, [pipe(x, r) for x, r in ((26.4, 1.2), (25.8, 2.6), (24, 3.3), (15.4, 3.4), (15.2, 3.1))], steel)
    loft(s, [pipe(x, r) for x, r in ((15.3, 3), (9, 1.7), (7, 1.5))], 'bronze_old', stain=(DARK, ragged(2, .2, 5)))
    s.drum((7.1, 42, 13.6), [(0, 1.2), (.3, .9), (.2, .5)], 'black', 16, turned(-90, 'Y'))
    for x in (17.4, 20.4, 23.4):
        s.rod([p for p in pipe(x, 3.4)] + [pipe(x, 3.4)[0]], .12, 'steel_dark', 5, False)
    for a in around(10):
        s.rod([(15, 41.5 + math.cos(a) * 3, 14.2 + math.sin(a) * 3), (9, 41.9 + math.cos(a) * 1.75, 13.8 + math.sin(a) * 1.75)], .1, 'copper', 5)
    aerofoil(s, (18.6, 43.4, 16), (13.6, 46.4, 24), (7, 5), (-1, 0, .2), bronze, 1, rub, round_tip=False)
    aerofoil(s, (19.6, 39.6, 15.6), (16.6, 34.6, 20), (6.4, 4), (-1, 0, .2), 'steel_dark', .5, round_tip=False)
    s.drum((9.6, 40, 8.2), [(-1, 2.6), (.8, 2.7), (1.2, 2.3), (.4, 2), (.3, .2)], steel, 24, turned(-90, 'Y'))
    for at in range(5):
        s.box((8.6, 40, 6.6 + at * .8), (.2, 3.6, .2), 'steel_dark')
    # Open hatches with a grating in them, on the flank that is being worked on.
    near = -.35 if side.y < 0 else math.pi + .35
    lean = -1 if side.y < 0 else 1
    sockets = []
    for y, rise, wide, high in ((5, .1, 2.4, 2.6), (12, .75, 4.6, 2), (15, .42, 3.6, 2), (20.6, .1, 3, 2.4), (26, .5, 3.4, 2), (28.4, .06, 3, 2.2), (36, .3, 3, 2)):
        spot, look = skin(y, near - lean * rise, .06)
        turn = Matrix((along, look.cross(along).normalized(), look)).transposed()
        s.box(spot, (wide, high, .16), DARK, turn)
        for at in range(5):
            s.box(spot + turn @ Vector((wide * (at / 4 - .5), 0, .14)), (.12, high, .1), 'copper', turn)
        for at in range(4):
            s.box(spot + turn @ Vector((0, high * (at / 3 - .5), .16)), (wide, .12, .1), 'copper', turn)
        sockets.append((spot, look))
    s.box((21.6, 28.6, 9.6), (5.2, 1.6, 1.7), steel, turned(-10))
    ribs(s, (20, 27.7, 9), (23.4, 27.1, 9), 4, (.5, .3, .8), 'steel_dark')
    # Legs that hold it off the ground.
    for x, y in ((46, 31), (46, 40), (18, 36), (18, 45)):
        s.rod([(x, y, 7), (x + .4, y, .5)], .5, 'steel_dark', 10)
        s.drum((x + .4, y, 0), [(0, 1.5), (.4, 1.3), (.6, .5)], 'steel_dark', 14)
    console(s)
    for (number, drop, rings_, thick, stuff) in ((0, (36, 9, 9), 16, .42, 'gun_black'), (1, (32, 10, 4), 20, .4, steel), (2, (27, 11, 5), 18, .36, steel), (3, (24, 9.4, 8), 14, .7, 'gun_black'), (4, (14, 13, 3), 16, .42, 'steel_dark'), (6, (12, 14, 2.4), 22, .4, 'gun_black')):
        spot, look = sockets[number]
        drop = Vector(drop)
        hang = spot.lerp(drop, .5) + look * 2.4
        hang.z = min(spot.z, hang.z) - 1.6
        end = Vector((min(35, max(11.6, drop.x)), 7, max(2.4, drop.z - 2)))
        hose(s, [spot, spot + look * 1.6, hang, drop, end], thick, stuff, rings_)
    for at in range(3):
        for x in (15, 27.6):
            s.rod([(x + at * 1.6, 4 + math.cos(a) * 1.8, 13 + math.sin(a) * 1.9) for a in [math.pi * i / 10 for i in range(11)]], .32, steel, 8)
            ribs(s, (x + at * 1.6, 2.2, 13.2), (x + at * 1.6, 5.8, 13.2), 2, (.9, .9, .5), 'steel_dark')
    s.foot = (28.5, 30.5)


def console(s):
    """The tall cabinet that feeds the flyer: from 10 to 37 and 13 high. Its open side looks along -Y."""
    steel, dark = 'gun_steel', 'steel_dark'
    x0, x1, y0, y1 = 10, 37, .8, 7
    loft(s, [[(x0 + cut, y, z0 + cut), (x1 - cut, y, z0 + cut), (x1 - cut, y, 12.9 - cut), (x0 + cut, y, 12.9 - cut)] for y, z0, cut in ((y0 + .6, .2, 0), (y1 - 1, .2, 0), (y1, .2, .8))], steel, False, stain=('burnt_metal', ragged(4, .2, 3)))
    for x in (x0 + .5, 18.4, x1 - .5):
        s.box((x, y0 + .4, 6.6), (1.1, 1, 12.6), steel)
    for z in (.7, 12.5):
        s.box(((x0 + x1) / 2, y0 + .4, z), (x1 - x0, 1, 1.1), steel)
    for left, right in ((11, 17.8), (19, 36)):
        s.box(((left + right) / 2, y0 + .7, 6.6), (right - left, .3, 11), dark)
        for at in range(int((right - left) * 1.6)):
            x, z = s.chance.uniform(left + .8, right - .8), s.chance.uniform(2, 11)
            s.box((x, y0 + .45, z), (s.chance.uniform(.6, 2), .3, s.chance.uniform(.4, 1.4)), s.chance.choice((steel, 'burnt_metal', 'gunmetal', 'steel_plate')))
        for x in (left + .4, right - .4):
            s.rod([(x, y0 + .1, 1.4), (x, y0 + .1, 11.8)], .24, steel, 8)
            for z in (2.4, 6, 9.6):
                s.box((x, y0 + .05, z), (.8, .7, 1.4), 'copper')
    for x, z in ((26.6, 9), (30.6, 10)):
        s.box((x, y0 + .3, z), (2.2, .3, 2.2), 'bronze_old')
        s.box((x, y0 + .12, z), (1.5, .1, 1.5), 'screen_green')
    for path in ([(21, .9, 2.4), (24, .3, 2.6), (25.6, .3, 5.4), (29, .9, 6)], [(13, .9, 2), (14.6, .2, 3.4), (15, .2, 6), (16.8, .9, 6.8)], [(31, .9, 7), (32.6, .2, 5), (33, .2, 2.4), (35, .9, 2)]):
        hose(s, path, .3, steel, 6)
    for x in (14, 21.4, 25, 33.4):
        s.box((x, 3.6, 12.95), (3, 1.8, .16), dark)
        ribs(s, (x - 1.2, 3.6, 13.06), (x + 1.2, 3.6, 13.06), 7, (.12, 1.6, .1), steel)
    for x in (12.4, 21, 34.6):
        s.box((x, .3, .2), (.8, 1.8, .4), 'gun_bright')
