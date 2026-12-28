"""The great machines of Fallout Tactics that fill a hall or a field. The front of each looks along -Y."""
import math

from mathutils import Vector, noise

from landmarks import around, on_ring
from machines import hose, ribs
from ruins import broken_wall
from scenery import model
from sections import loft, ragged
from shapes import turned
from works import vat_crane
from wrecks import put

DARK = 'rust_dark'


# ---- the oil field ---------------------------------------------------------------------------------------------------

def bar(s, start, end, wide, deep, stuff):
    """A square bar between two places."""
    start, end = Vector(start), Vector(end)
    s.box((start + end) / 2, (wide, deep, (end - start).length), stuff, (end - start).to_track_quat('Z', 'Y').to_matrix())


def valve_wheel(s, spot, radius, turn, stuff=DARK):
    spot = Vector(spot)
    s.rod([spot + turn @ on_ring((0, 0), a, radius) for a in around(14) + [math.tau]], radius * .14, stuff, 5, False)
    for a in around(4):
        s.rod([spot, spot + turn @ on_ring((0, 0), a, radius)], radius * .1, stuff, 4)


@model()
def oil_pump(s):
    """A nodding donkey stopped halfway: its horse head hangs over the well in front. 17, 50 and 30."""
    iron = 'burnt_metal'
    # The skid it stands on.
    for x in (2, 14):
        for z in (.5, 2.1):
            s.box((x, 31, z), (1.1, 36, .4), iron)
        s.box((x, 31, 1.3), (.4, 36, 1.5), iron)
    for y in (13.4, 18, 23, 28, 33, 38, 43, 48.6):
        s.box((8, y, 1.4), (13, .5, 1.6), iron)
        for x in (1.6, 14.4):
            s.box((x, y, 1.4), (.6, .3, 2), DARK)
    s.box((8, 31, 2.2), (11.4, 35, .2), DARK)
    # Its post on four legs, with rungs.
    top = Vector((8, 18, 23))
    for x, y in ((2.4, 14.4), (13.6, 14.4), (5, 24), (11, 24)):
        bar(s, (x, y, 2), top + Vector(((x - 8) * .2, (y - 18) * .1, 0)), .9, .9, iron)
    for at in range(1, 4):
        t = at / 4
        s.rod([Vector((2.4, 14.4, 2)).lerp(top, t), Vector((13.6, 14.4, 2)).lerp(top, t)], .24, iron, 6)
    s.box(top + Vector((0, 0, .3)), (4.4, 3, .7), iron)
    for x in (6.2, 9.8):
        s.box((x, 18, 24.4), (.7, 1.6, 1.8), iron)
    s.rod([(5.6, 18, 24.6), (10.4, 18, 24.6)], .5, 'steel_rusty', 12)
    # The beam that nods: an I of plates, tipped forward.
    front, back = Vector((8, 5, 19.6)), Vector((8, 25, 29))
    way = (back - front).normalized()
    turn = turned(math.degrees(math.atan2(way.z, way.y)), 'X')
    middle, long = (front + back) / 2, (back - front).length
    for up in (-1, 1):
        s.box(middle + turn @ Vector((0, 0, up * 1.1)), (1.9, long, .4), iron, turn)
    s.box(middle, (.5, long, 2.2), iron, turn)
    ribs(s, front + way * 2, back - way * 2, 7, (1.6, .24, 2), DARK, turn)
    # The horse head: two curved plates with the strap round them.
    curve = [(math.cos(a) * 5.4, math.sin(a) * 5.4) for a in [math.radians(148 + i * 9) for i in range(9)]]
    outline = [Vector((0, 7.6 + y, 20.6 + z)) for y, z in curve] + [Vector((0, 6.4, 15.4)), Vector((0, 6.6, 22.4))]
    for x in (7.2, 8.8):
        loft(s, [[p + Vector((x + shift, 0, 0)) for p in outline] for shift in (-.14, .14)], iron, False)
    s.sheet([[Vector((x, 7.6 + y, 20.6 + z)) for x in (6.9, 9.1)] for y, z in curve], .22, DARK)
    hang = Vector((8, 7.6 - 5.5, 12.6))
    for x in (7.3, 8.7):
        for y in (2.1, 2.9):
            s.rod([(x, y, 19), (x * .6 + 3.2, 2.3, 12.8)], .09, 'steel_dark', 4)
    s.box(hang + Vector((0, .2, 0)), (2.2, 1.2, .7), iron)
    s.rod([hang, (8, 2.3, 8.6)], .16, 'steel', 8)
    # The well: its stack of valves and the pipes away from it.
    s.drum((8, 2.3, 0), [(0, 1.5), (.4, 1.5), (.5, 1), (1.6, 1), (1.7, 1.4), (2.2, 1.4), (2.3, .8), (3.8, .8), (3.9, 1.2), (4.3, 1.2), (4.4, .6), (6.4, .6), (6.5, 1), (6.9, 1), (7, .5), (8.6, .4)], DARK, 16)
    for z in (3.1, 5.4):
        s.rod([(8, 2.3, z), (6, 2.3, z)], .22, DARK, 6)
        valve_wheel(s, (5.9, 2.3, z), .8, turned(90, 'Y'))
    hose(s, [(8, 2.3, 5.2), (10.4, 2.3, 5.2), (11, 2.3, 4.6), (14.4, 2.3, 4.6), (15, 2.3, 4), (15, 2.3, .8)], .28, DARK)
    s.drum((10.4, 2.3, 5.2), [(0, .5), (.8, .5), (.9, .9), (1.2, .9)], DARK, 12)
    s.rod([(8, 2.3, 1), (15, 2.3, 1)], .42, DARK, 10)
    for x in (10, 12, 13.6):
        s.drum((x, 2.3, 1), [(0, .75), (.4, .75)], DARK, 12, turned(90, 'Y'))
    s.drum((15.2, 2.3, 0), [(0, .9), (.4, .9), (.5, .6), (1.6, .6), (1.7, .9), (2.1, .9), (2.2, .4), (2.8, .4)], DARK, 12)
    # The gearbox, with a crank and its counterweight on each side.
    s.box((8, 30, 6.6), (6, 6.4, 8.6), iron)
    s.drum((5, 30, 10.8), [(0, 3.4), (6, 3.4)], iron, 24, turned(90, 'Y'))
    for z in (4, 8, 10.4):
        s.box((8, 30, z), (6.4, 6.8, .3), DARK)
    axle = Vector((8, 29.4, 11))
    for x, out in ((3.6, -1), (12.4, 1)):
        s.drum(axle + Vector((x - 8, 0, 0)), [(-.5, 1.1), (.5, 1.1)], 'steel_rusty', 16, turned(90, 'Y'))
        bar(s, (x, 30.4, 10), (x, 23.4, 15.2), 1.6, .7, iron)
        heavy = [Vector((x + out * .5, 24.4 + math.cos(a) * r, 13 + math.sin(a) * r)) for r, angles in ((5.8, range(40, 141, 10)), (3.6, range(140, 39, -10))) for a in map(math.radians, angles)]
        loft(s, [[p + Vector((out * shift, 0, 0)) for p in heavy] for shift in (0, 1.2)], iron, False)
        # The arm that pulls the beam.
        bar(s, (x + out * .3, 26.8, 12.8), (8 + (x - 8) * .94, 25, 27.6), .7, .7, iron)
        s.drum((x + out * .3, 26.8, 12.8), [(-.5, .8), (.5, .8)], 'steel_rusty', 12, turned(90, 'Y'))
    s.rod([(3.2, 25, 27.8), (12.8, 25, 27.8)], .75, iron, 12)
    # The guard over its belts slopes down to the motor.
    guard = [Vector((0, y, z)) for y, z in ((31, 9), (33, 14), (35.4, 14.6), (44.6, 7.4), (45.4, 5), (44, 3.4), (41, 3.2))]
    loft(s, [[p + Vector((x, 0, 0)) for p in guard] for x in (11.4, 13.4)], iron, False)
    s.rod([p + Vector((13.45, 0, 0)) for p in guard], .2, DARK, 5)
    s.box((7.6, 44.6, 4.8), (7, 6.4, 5), iron)
    s.box((7.6, 44.6, 7.4), (7.6, 7, .4), DARK)
    s.drum((3, 44.6, 4.8), [(0, 1.8), (1.4, 1.8)], DARK, 18, turned(90, 'Y'))
    ribs(s, (4.6, 41.3, 4.8), (10.6, 41.3, 4.8), 8, (.24, .2, 3.6), DARK)
    s.foot = (8.5, 25)


# ---- the steel mill --------------------------------------------------------------------------------------------------

IRON, BAND = 'furnace_iron', 'steel_dark'


def riveted_edge(s, start, end, wide=.8, step=.9, stuff=BAND):
    """An iron strap with a row of round rivets on it."""
    start, end = Vector(start), Vector(end)
    way = end - start
    turn = way.to_track_quat('Y', 'Z').to_matrix()
    s.box((start + end) / 2, (wide, way.length + wide * .5, .3), stuff, turn)
    many = max(2, round(way.length / step))
    for at in range(many):
        s.stone(start + way * (at + .5) / many + turn @ Vector((0, 0, .18)), (.46, .46, .36), stuff, 0, 1)


def press_house(s, x0, x1, y0, y1, striped):
    """The iron housing of a press over its rollers. It is open on the side that looks along -X, and on the far side."""
    middle, sill, eaves, top = Vector(((x0 + x1) / 2, (y0 + y1) / 2, 0)), 6.4, 10.2, 15.4
    for x in (x0 + .7, x1 - .7):
        for y in (y0 + .8, y1 - .8):
            s.box((x, y, sill / 2), (1.4, 1.6, sill), IRON)
    for y in (y0 + .4, y1 - .4):
        s.box((middle.x, y, sill / 2), (x1 - x0 - .2, .5, sill), IRON)
    s.box((middle.x, middle.y, (sill + eaves) / 2), (x1 - x0, y1 - y0, eaves - sill), IRON)
    s.box((middle.x, middle.y, .8), (x1 - x0 - 2, y1 - y0 - 1, .3), 'burnt_metal')
    for z, out in ((eaves - .5, .25), (eaves + .35, .55)):
        s.box((middle.x, middle.y, z), (x1 - x0 + out * 2, y1 - y0 + out * 2, .6), BAND)
    # The hood, all its edges riveted.
    low = [Vector((x, y, eaves + .6)) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    high = [Vector((middle.x + (p.x - middle.x) * .58, middle.y + (p.y - middle.y) * .68, top)) for p in low]
    loft(s, [low, high], IRON, False)
    for at in range(4):
        riveted_edge(s, high[at] + Vector((0, 0, .1)), high[(at + 1) % 4] + Vector((0, 0, .1)))
        riveted_edge(s, low[at] + (high[at] - low[at]) * .04, high[at])
        a, b = low[at] + Vector((0, 0, .2)), low[(at + 1) % 4] + Vector((0, 0, .2))
        for i in range(round((b - a).length / .9)):
            s.stone(a.lerp(b, (i + .5) / round((b - a).length / .9)), (.5, .5, .5), BAND, 0, 1)
    if striped:
        for x in (x0 - .12, x1 + .12):
            s.box((x, middle.y, sill + .3), (.2, y1 - y0 - 2.6, 1.3), 'gun_black')
            for at in range(12):
                s.box((x + (.08 if x > middle.x else -.08), y0 + 2.4 + at * (y1 - y0 - 4.8) / 11, sill + .3), (.12, .5, 1.5), 'paint_yellow', turned(40, 'X'))
        rollers = [(x0 + 2 + at * (x1 - x0 - 4) / 5, 2.8, .75) for at in range(6)]
    else:
        # A torn curtain of scale hangs over the great rollers.
        for x in (x0 + .3, x1 - .3):
            broken_wall(s, (x, y0 + 1.6 if x > middle.x else y1 - 1.6, sill + .1), (0, 1 if x > middle.x else -1, 0), (0, 0, -1), y1 - y0 - 3.2, lambda t: 1.2 + noise.noise(Vector((t * 1.6, x0, 0))) * .9, .15, BAND, step=.5)
        rollers = [(x0 + 2.2, 2.6, 1.5), (x1 - 2.2, 2.6, 1.5), (middle.x, 3, 1.5)]
    for x, z, radius in rollers:
        s.rod([(x, y0 + .7, z), (x, y1 - .7, z)], radius, 'steel_plate', 16)


@model()
def casting_press(s):
    """A press for hot slabs between two bent guides: 14, 32 and 16."""
    press_house(s, 1, 13, 6, 26, False)
    side = [(1.4, 15.6), (1.2, 11), (1.3, 8), (2, 5.8), (3.4, 4), (5.8, 3)]
    for way in (1, -1):
        place = (lambda y: y) if way > 0 else (lambda y: 32 - y)
        # The middle of its upper edge is cut away where the slab comes in.
        grid = [[(x, place(y), z - (2.6 if at == 0 and 4 < x < 8 else 0)) for x in spread_x()] for at, (y, z) in enumerate(side)]
        s.sheet(grid if way < 0 else [row[::-1] for row in grid], .3, 'burnt_metal')
        for x in (.8, 13.2):
            s.rod([(x, place(y), z) for y, z in side], .2, BAND, 5)
        s.box((7, place(5.7), 4.2), (12, .5, 3), IRON)
    s.foot = (7, 16)


def spread_x():
    return [.8, 2.6, 4.2, 6, 7.8, 9.4, 11.2, 13.2]


@model()
def casting_funnel(s):
    """The folded plates that lead the melt from its tub into the press below: 10, 32 and 12."""
    for way in (-1, 1):
        for a, b in (((16, 12.4), (24.6, .3)), ((24.6, .3), (31.6, 2.6)), ((16, 12.4), (11, 6))):
            y0, y1 = (16 + (v[0] - 16) * way for v in (a, b))
            grid = [[(x, y0 + (y1 - y0) * t, a[1] + (b[1] - a[1]) * t) for x in (.4, 5, 9.6)] for t in (0, .5, 1)]
            s.sheet(grid, .34, 'furnace_iron', ())
        for x in (.4, 9.6):
            s.rod([(x, 16 + (y - 16) * way, z) for y, z in ((16, 12.4), (24.6, .3), (31.6, 2.6))], .22, BAND, 5)
    for x in (1.6, 8.4):
        for y in (11, 21):
            s.box((x, y, 6), (1, 1, 12), IRON)
    s.foot = (5, 16)


def tub(s, wide, deep, high, foot, wall, fill, stuff):
    """A thick-walled vessel whose sides round in towards its foot, with cooled slag in it."""
    middle = Vector((wide / 2, deep / 2, 0))

    def ring(z, share, cut):
        x, y = wide / 2 * share, deep / 2 * share
        return [middle + Vector((a * x - math.copysign(c, a) * cut, b * y - math.copysign(d, b) * cut, z)) for a, b, c, d in ((-1, -1, 1, 0), (1, -1, 1, 0), (1, -1, 0, 1), (1, 1, 0, 1), (1, 1, 1, 0), (-1, 1, 1, 0), (-1, 1, 0, 1), (-1, -1, 0, 1))]
    inner = lambda z, less: [middle + Vector((math.copysign(max(0, abs(p.x - middle.x) - less), p.x - middle.x), math.copysign(max(0, abs(p.y - middle.y) - less), p.y - middle.y), z)) for p in ring(z, 1, .5)]
    out = [ring(0, foot, .3), ring(high * .08, foot, .3), ring(high * .1, foot * 1.03, .4), ring(high * .3, foot + (1 - foot) * .62, .7), ring(high * .52, foot + (1 - foot) * .9, .8), ring(high * .72, 1, .8), ring(high, 1, .6)]
    loft(s, out + [inner(high, wall), inner(fill - .6, wall + .2)], stuff, True, stain=(DARK, ragged(3, .34, wide)))
    grid = []
    for r in range(15):
        y = wall + (deep - wall * 2) * r / 14
        grid.append([(x, y, fill + noise.noise(Vector((x * .4, y * .4, high))) * 1.1 + noise.noise(Vector((x * 1.1, y * 1.1, 3))) * .45) for x in [wall + (wide - wall * 2) * c / 11 for c in range(12)]])
    s.sheet(grid, .1, 'furnace_crust')


@model()
def casting_tub(s):
    """The tub over a casting press, with slag gone hard in it: 14, 20 and 10."""
    tub(s, 14, 20, 10, .74, 2.4, 9, IRON)


@model()
def casting_shield(s):
    """An iron shield with a round shoulder behind it: 8, 20 and 8. It looks along -X."""
    s.box((.5, 10, 4), (.7, 19.6, 7.8), IRON)
    riveted_edge(s, (.3, .4, 7.8), (.3, 19.6, 7.8))
    for y in (.4, 19.6):
        riveted_edge(s, (.2, y, .3), (.2, y, 7.6), .7)
    shoulder = [(.9, 7.4), (2.4, 7.3), (4, 6.6), (5.2, 5.2), (5.8, 3.4), (6, .8), (7.8, .5), (7.8, 0), (.9, 0)]
    loft(s, [[(x, y, z) for x, z in shoulder] for y in (.6, 7, 13, 19.4)], IRON, False)
    for at in range(12):
        s.stone((7, 1.6 + at * 1.55, .6), (.6, .6, .5), BAND, 0, 1)
    for y in (.8, 19.2):
        for x in (2, 3.6, 5.2):
            s.stone((x, y, .8), (.4, .5, .4), BAND, 0, 1)


@model()
def slicing_machine(s):
    """The cutter for slabs of steel, with a striped guard over its rollers: 12, 20 and 16."""
    press_house(s, .4, 11.6, .4, 19.6, True)


@model()
def slicing_bracket(s):
    """A cast foot that slopes down to its front, with a bolted lug on top: 2, 6 and 6."""
    first = s.add([(x, y, z) for x in (.3, 1.7) for y, z in ((-.6, 0), (6, 0), (6, 5), (4.6, 5))])
    for corners in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 4, 7, 3), (3, 7, 6, 2), (2, 6, 5, 1), (1, 5, 4, 0)):
        s.face([first + c for c in corners], IRON)
    s.box((1, 5.4, 5.6), (1.5, 1.2, 1.2), BAND)
    for x in (.6, 1.4):
        s.rod([(x, 4.7, 5.7), (x, 4.9, 5.7)], .22, 'steel', 8)
    s.foot = (1, 3)


@model()
def holding_tub(s):
    """The tub in which a mill keeps its melt, on four trusses: 16, 20 and 16."""
    first = len(s.points)
    tub(s, 15.6, 19.6, 11.4, .8, 2.4, 10, IRON)
    s.points[first:] = [p + Vector((.2, .2, 4.6)) for p in s.points[first:]]
    for x in (.2, 11.4):
        for y in (0, 16):
            put(s, vat_crane, (4, 4), (x, y, 0), None, .82)
    for x in (4, 12):
        for y in (4.6, 15.4):
            s.box((x, y, 2.5), (2.6, 2.4, 5), 'burnt_metal')


# ---- the water works -------------------------------------------------------------------------------------------------

@model()
def water_works(s):
    """A rusted purifier like a small tower, with four arms that hold its wires: 10, 10 and 19."""
    middle, pale = Vector((5, 5, 0)), 'silver_worn'
    s.drum(middle, [(0, 2.8), (.3, 2.8), (.4, 2.3), (3.6, 2.3)], 'stone_tan', 24)
    for a in around(4, math.pi / 4):
        foot = middle + on_ring((0, 0), a, 3.6)
        s.box(foot + Vector((0, 0, 2.6)), (.5, .5, 3.4), 'steel_rusty', turned(math.degrees(a)))
        loft(s, [[middle + on_ring((0, 0), a + shift, r, z) for shift, r in ((-.34, 3.4), (.34, 3.4), (.34, 4.1), (-.34, 4.1))] for z in (0, .3, 1.4, 1.9)], pale, False)
    skin = ('copper_bright', ragged(1, .16, 2))
    rings = [[middle + on_ring((0, 0), a, r, z) for a in around(32)] for z, r in ((3.4, 4), (3.6, 4.3), (4, 4.3), (4.1, 4), (7.4, 4), (7.5, 4.4), (7.9, 4.4), (8, 4.1), (9.8, 2.5), (9.9, 2.2), (11.6, 2.1), (11.8, 2.6), (12.2, 2.5), (13.6, 1.4), (13.8, 1), (15, 1), (15.2, .8), (17.4, .7), (17.6, .5), (18.6, .4), (19, .1))]
    loft(s, rings, lambda ring, _: 'bronze_worn' if ring < 6 else pale, stain=skin)
    # Its bays: dark panes between ribs, on the roof and on the cap.
    for low, high, r0, r1, many in ((8.2, 9.7, 3.98, 2.64, 16), (12.4, 13.4, 2.4, 1.6, 12)):
        for a in around(many):
            start, end = middle + on_ring((0, 0), a, r0, low), middle + on_ring((0, 0), a, r1, high)
            s.rod([start, end], .11, 'copper_bright', 5)
            half = math.pi / many
            if round(a * many / math.tau) % 3:
                spot = [middle + on_ring((0, 0), a + turn * half * 2, r + .05, z) for turn, r, z in ((.2, r0, low), (.8, r0, low), (.8, r1, high), (.2, r1, high))]
                s.face([s.add([p]) for p in spot], DARK)
    for z, r in ((3.8, 4.34), (7.7, 4.44)):
        for a in around(20):
            s.stone(middle + on_ring((0, 0), a, r, z), (.3, .3, .3), 'steel_rusty', 0, 1)
    ends = []
    for at, a in enumerate(around(4, math.pi / 4)):
        for z0, z1, reach in ((10.6, 10.8, 5), (12.6, 16.4, 4.8)):
            start, end = middle + on_ring((0, 0), a, 1.8, z0), middle + on_ring((0, 0), a, reach, z1)
            s.rod([start, end], .2, 'copper_worn', 8)
            s.stone(end, (.6, .6, .6), 'copper_worn', 0, 1)
            ends.append(end)
    for at in range(0, 8, 2):
        s.rod([ends[at], ends[at].lerp(ends[at + 1], .5) - Vector((0, 0, .3)), ends[at + 1]], .05, 'rust_brown', 3)
        for one, two in ((ends[at], ends[(at + 2) % 8]), (ends[at + 1], ends[(at + 3) % 8])):
            s.rod([one.lerp(two, t / 6) - Vector((0, 0, 1.6 * 4 * t / 6 * (1 - t / 6))) for t in range(7)], .05, 'rust_brown', 3)
    s.foot = (5, 5)
