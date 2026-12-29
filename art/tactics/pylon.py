"""The steel pylon that came down in Fallout Tactics, piece by piece, and the pole whose torn wires still spark."""
import math

from mathutils import Vector

from mills import bar
from scenery import model
from shapes import turned

STEEL, OLD = 'pylon_rust', 'rust_dark'


def lattice(s, start, end, corners0, corners1, bays, thick=.36, broken=0.0, stuff=STEEL):
    """A girder of angle irons that may narrow. Its corners are given round both ends; broken says how far they may differ in length."""
    start, end = Vector(start), Vector(end)
    feet, tips = [start + c for c in corners0], [end + c for c in corners1]
    for foot, tip in zip(feet, tips):
        bar(s, foot, foot.lerp(tip, 1 + s.chance.uniform(-broken, broken)), thick, thick, stuff)
    rows = [[foot.lerp(tip, at / bays) for foot, tip in zip(feet, tips)] for at in range(bays + 1)]
    for at, (low, high) in enumerate(zip(rows, rows[1:])):
        for i in range(len(feet)):
            beside = (i + 1) % len(feet)
            if at:
                bar(s, low[i], low[beside], thick * .5, thick * .3, OLD if at % 3 == 0 else stuff)
            if at < bays - 1 or not broken:
                bar(s, low[i], high[beside], thick * .5, thick * .3, stuff)


def square(wide, high, across=Vector((1, 0, 0)), up=Vector((0, 0, 1))):
    return [across * x * wide / 2 + up * z * high / 2 for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def curl(s, start, seed, long=5.0):
    """A thin wire that sprang back on itself."""
    path, way = [Vector(start)], turned(seed * 77) @ Vector((1, 0, .8))
    for at in range(11):
        way = turned(34 + 9 * math.sin(at + seed)) @ way
        path.append(path[-1] + Vector((way.x, way.y, way.z * math.cos(at * .55))) * long / 11)
        path[-1].z = max(.06, path[-1].z)
    s.rod(path, .05, 'rust_brown', 4)


@model(('pylon_feet_back', 5.7, 1), ('pylon_feet_front', 2, -1))
def pylon_feet(s, y, way):
    """Two of a pylon's four legs on their concrete blocks, torn off where they met: 12, 8 and 21."""
    for x, lean in ((1.6, 1), (10.6, -1)):
        s.box((x, y, .9), (3, 3, 2.6), 'concrete_cream')
        s.box((x, y, 2.3), (1.7, 1.7, .3), OLD)
        for a in (-1, 1):
            for b in (-1, 1):
                s.drum((x + a * 1.1, y + b * 1.1, 2.2), [(0, .2), (.4, .2)], 'steel_rusty', 6)
        lattice(s, (x, y, 2.3), (x + lean * 2.6, y - way * 2.1, 19), square(.7, .7, up=Vector((0, 1, 0))), square(3.6, 3.6, up=Vector((0, 1, 0))), 8, .42, .12)
        # The braces that tied it to its neighbours end in the air.
        bar(s, (x + lean * 1.4, y - way * 1.2, 9), (x + lean * 4, y - way * .6, 17.4), .3, .2, STEEL)
    for at in range(9):
        spot = Vector((s.chance.uniform(3, 9), y - way * s.chance.uniform(1, 4), .15))
        bar(s, spot, spot + Vector((s.chance.uniform(-2.6, 2.6), s.chance.uniform(-1.6, 1.6), s.chance.uniform(.1, 1.3))), .24, .16, OLD if at % 2 else STEEL)
    s.foot = (6, 4)


@model()
def pylon_middle(s):
    """The pylon's waist, lying on its side as an open cage: 16, 16 and 6."""
    low, high = .3, 5
    ring = [Vector((x, y, 0)) for x, y in ((1, 1), (15, 1), (15, 15), (1, 15))]
    for i in range(4):
        a, b = ring[i], ring[(i + 1) % 4]
        for z in (low, high):
            if (i, z) != (2, high):
                bar(s, a + Vector((0, 0, z)), b + Vector((0, 0, z)), .5, .4, STEEL)
        for at in range(4):
            p, q = a.lerp(b, at / 4), a.lerp(b, (at + 1) / 4)
            bar(s, p + Vector((0, 0, low)), p + Vector((0, 0, high)), .4 if at == 0 else .3, .3, STEEL)
            bar(s, p + Vector((0, 0, low if at % 2 else high)), q + Vector((0, 0, high if at % 2 else low)), .3, .22, STEEL if at else OLD)
    # Its cross braces, some knocked loose.
    for a, b in (((1, 1, high), (15, 15, high)), ((15, 1, high), (1, 15, high)), ((1, 8, high), (15, 8, high)), ((8, 1, high), (8, 15, high - 1.6)), ((1, 1, low), (15, 15, low)), ((15, 1, low), (1, 15, low)),
                 ((4, 1, high), (11, 15, low)), ((13, 3, low), (4, 14, high))):
        bar(s, a, b, .42, .3, STEEL)
    for a, b in (((.6, 14, 4.6), (15.6, 12.6, 6.6)), ((2.6, .8, 4.4), (14.4, 4.6, 6.4)), ((9, .4, .6), (15.8, .6, 6.2))):
        bar(s, a, b, .7, .5, STEEL)
    s.foot = (8, 8)


@model()
def pylon_heap(s):
    """The head of the pylon, crushed into a heap of bent girders: 22, 15 and 7."""
    lattice(s, (3, 4, 1.6), (17, 11, 2.6), square(4, 3, Vector((-.45, .9, 0))), square(3, 2.4, Vector((-.45, .9, 0))), 6, .4, .1)
    lattice(s, (15.6, 2.6, 1.4), (4, 12.4, 3), square(3.6, 2.6, Vector((.65, .76, 0))), square(4, 3, Vector((.65, .76, 0))), 6, .4, .1)
    # One of its arms points at the sky.
    lattice(s, (8, 8, 2), (13.6, 13, 7), square(3, 2.4, Vector((-.66, .75, 0))), square(.3, .3, Vector((-.66, .75, 0))), 6, .3)
    for a, b in (((1.4, 13.6, .4), (.6, 14.4, 7)), ((5.6, 14.6, 2), (4.4, 13, 7)), ((11, 13.4, 1.4), (10, 15, 7.2)), ((12, 8, 1.6), (20.6, 13, 6)), ((13.6, 4.4, .6), (21.4, 1.4, .8)), ((1, 3.4, .5), (10, .8, 1.2)), ((6, 1.6, 3), (17, 6.4, 3.4))):
        bar(s, a, b, .72, .56, STEEL)
    for at in range(16):
        spot = Vector((s.chance.uniform(3, 17), s.chance.uniform(2, 12.4), s.chance.uniform(.3, 3.6)))
        bar(s, spot, spot + turned(s.chance.uniform(0, 360)) @ Vector((s.chance.uniform(2.6, 5), 0, s.chance.uniform(-1, 1.4))), .34, .24, STEEL if at % 4 else OLD)
    # A torn-off ladder on either side.
    for x, y, turn in ((18, 7, 24), (3, 12.4, 100)):
        way = turned(turn)
        for side in (-.5, .5):
            s.rod([Vector((x, y, .3)) + way @ Vector((t * 5, side, math.sin(t * 5) * .3)) for t in (-.5, -.2, .1, .5)], .07, OLD, 4)
        for at in range(8):
            s.rod([Vector((x, y, .35)) + way @ Vector((-2.4 + at * .68, side, 0)) for side in (-.5, .5)], .06, OLD, 4)
    s.foot = (11, 7.5)


@model()
def pylon_arm_long(s):
    """One of its long arms, that tapers to the insulator at its tip: 22, 6 and 4."""
    lattice(s, (20.6, 3, 2), (1, 1.2, .5), square(4.4, 3.4, Vector((0, 1, 0))), square(.3, .3, Vector((0, 1, 0))), 9, .34)
    for y in (.8, 5.2):
        bar(s, (20.6, y, 3.7), (22, y + .1, 3.9), .4, .3, STEEL)
    s.drum((.7, 1.2, .5), [(0, .3), (.2, .55), (.4, .3), (.6, .55), (.8, .3), (1, .5), (1.2, .2)], 'clay_red', 10)
    for at in range(3):
        curl(s, (1, 1.4, .8), at + 2, 6 + at * 2)
    s.foot = (11, 3)


@model()
def pylon_arm_short(s):
    """One of its short arms: 4, 14 and 4."""
    lattice(s, (2, .8, 1.8), (2, 13, 1.4), square(3.2, 3.2), square(.3, .3), 7, .3)
    s.drum((2, 13.3, 1.2), [(0, .3), (.2, .5), (.4, .3), (.6, .5), (.8, .3), (1, .45), (1.2, .2)], 'clay_red', 10)
    for at in range(2):
        curl(s, (2, 13.2, 2), at + 5, 5)
    s.foot = (2, 7)


@model()
def pylon_arm_broken(s):
    """An arm that broke into three when it fell: 22, 16 and 5."""
    lattice(s, (20.4, 3, 3), (3.4, 1.6, .5), square(3.4, 2.6, Vector((0, 1, 0))), square(.6, .6, Vector((0, 1, 0))), 8, .32, .06)
    lattice(s, (17, 10.4, 1), (4, 13, 1.6), square(4.4, 2, Vector((.2, .98, 0))), square(4, 2.4, Vector((.2, .98, 0))), 5, .36, .14)
    for a, b in (((21.4, 8, .4), (18, 13.6, 4.4)), ((1.4, 7, .4), (4.4, 11, 4)), ((9, 6, .4), (16, 7.4, 1)), ((6, 8.6, .3), (12, 5.4, .5))):
        bar(s, a, b, .66, .5, STEEL)
    for at in range(3):
        curl(s, (19 + at, 13 - at, .4), at, 6)
    s.foot = (11, 8)


# ---- the sparking pole -----------------------------------------------------------------------------------------------

WIRES = (1, 6.6, 12.6)


@model()
def spark_pole(s):
    """A square post under a bent arm. Its three wires are torn and hang down: 3, 14 and 27."""
    post = Vector((1.9, 6.6, 0))
    for z0, z1, wide in ((0, 12, 1.4), (11.6, 23, 1.15)):
        s.box(post + Vector((0, 0, (z0 + z1) / 2)), (wide, wide, z1 - z0), 'wood_dark')
    s.box(post + Vector((-.76, 0, 9)), (.1, .5, .4), 'sign_yellow')
    arm = [Vector((1.9, y, z)) for y, z in ((0, 25), (3, 26.4), (6.6, 27), (10.4, 26.4), (13.6, 25))]
    s.rod(arm, .17, 'steel', 7)
    for y in (3, 10.4):
        s.rod([post + Vector((0, 0, 21)), (1.9, y, 26.4)], .13, 'steel', 5)
        s.rod([post + Vector((0, 0, 20)), (1.9, 6.6 + (y - 6.6) * .7, 21), (1.9, 6.6 + (y - 6.6) * .7, 20)], .08, 'steel', 5)
    s.rod([post + Vector((0, 0, 22)), arm[2]], .13, 'steel', 5)
    for at, y in enumerate(WIRES):
        top = Vector((1.9, y, 25.4 if at == 1 else 24.4))
        s.drum(top - Vector((0, 0, .6)), [(0, .1), (.15, .28), (.3, .14), (.45, .28), (.6, .14), (.75, .28), (.9, .1), (1.4, .06)], 'porcelain_grey', 9)
        side = -1 if at != 1 else 1
        s.rod([top, top + Vector((side * .8, .3, -.4)), top + Vector((side * 1.5, .5, -5)), (1.9 + side * 1.2, y + .4, 12), (.6, y, 5.6), (0, y, 5)], .08, 'black', 5)
    s.foot = (1.5, 7)


@model()
def spark_wires_near(s):
    """The three wires where they come down to the ground: 7, 14 and 6."""
    for at, y in enumerate(WIRES):
        s.rod([(7, y, 5), (6.4, y - .2, 3), (5.2, y + .1, 1.2), (3.6, y, .3), (1.8, y + .3, .08), (0, y, .08)], .08, 'black', 5)
    s.foot = (3.5, 7)


@model()
def spark_wires_far(s):
    """The three wires along the ground, bare and glowing where they broke: 36, 14 and 1."""
    for at, y in enumerate(WIRES):
        path = [Vector((36 - t * 3, y + math.sin(t * .9 + at * 2) * .7 * (t > 0), .08 + (.5 if t % 5 == 3 else 0))) for t in range(12)]
        s.rod(path, .08, 'black', 5)
        for shift in range(5):
            s.rod([path[-1], path[-1] + Vector((-1.2, (shift - 2) * .34, .2 + shift % 2 * .4))], .035, 'copper_bright', 4)
    s.foot = (18, 7)
