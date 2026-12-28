"""Builds the inner door of the Cathedral for the film: two tall leaves of carved bronze, a rising sun of rays over
chained figures that look up to it, a border of thorns, between dark clustered pillars under a pointed arch.

    blender -b --python film_cathedral_door.py -- [final] [renders [front,carving,sun,side,open]]

The origin lies on the ground in the middle of the door's plane; the three steps come from there toward the viewer.
Each leaf turns about its own origin, which lies in its hinge line at the height of the threshold.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nave_kit import *                                                        # noqa: E402,F403

TITLE = 'film_cathedral_door'
CHANCE = np.random.default_rng(31)
bpy.ops.wm.read_factory_settings(use_empty=True)
WIDE, TALL, SILL = 2.2, 6.5, .54                                              # one leaf, and the threshold above the ground
SUN = 4.72                                                                    # the sun's middle on the meeting line, above the threshold


# ---------------------------------------------------------------------------------------------------------------------
# A leaf, sculpted as the left one: x runs from the hinge (0) to the meeting edge, y toward the back, z up.
# ---------------------------------------------------------------------------------------------------------------------

def near(p, low, high):
    """Which places lie in a box: carving is only worked out where it is."""
    return ((p >= np.array(low, np.float32)) & (p <= np.array(high, np.float32))).all(1)


def add(d, p, low, high, shape, soft):
    m = near(p, low, high)
    if m.any():
        d[m] = blend(d[m], shape(p[m]), soft)


def link(p, centre, way, flat, long=.074, thick=.017):
    """One link of a chain."""
    way = np.asarray(way, float) / np.linalg.norm(way)
    side = np.cross(way, flat)
    side /= np.linalg.norm(side)
    out = np.cross(way, side)
    q = (p - vec(*centre)) @ np.stack([side, out, way], 1).astype(np.float32)
    x, z = np.abs(q[:, 0]), np.maximum(np.abs(q[:, 2]) - long * .42, 0)
    return np.sqrt((np.sqrt(x * x + z * z) - long * .55) ** 2 + q[:, 1] ** 2) - thick


def chain(d, p, points, soft=.004):
    line = curve3(points, .092)
    for i, (a, b) in enumerate(zip(line[:-1], line[1:])):
        c = (a + b) / 2
        flat = (0, 1, 0) if i % 2 else (.7, .7, .1)
        add(d, p, c - .12, c + .12, lambda q: link(q, c, b - a, flat), soft)


def curve3(points, each):
    p = np.asarray(points, float)
    t = np.linspace(0, 1, len(p))
    fine = np.linspace(0, 1, 200)
    k = np.polyfit(t, p, len(p) - 1)
    q = sum(np.outer(fine ** (len(p) - 1 - i), k[i]) for i in range(len(p)))
    run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
    s = np.linspace(0, run[-1], max(2, int(round(run[-1] / each)) + 1))
    return np.stack([np.interp(s, run, q[:, i]) for i in range(3)], 1)


def figure(d, p, x, foot, high, turn, raised, seed):
    """A robed prisoner in high relief, the head thrown back toward the sun. Raised: how far each wrist is lifted, left and right."""
    s = high / 1.75
    at = lambda u, v, w: (x + u * s, -.075 + v * s, foot + w * s)
    low, up = (x - .62 * s, -.42, foot - .06), (x + .62 * s, .02, foot + 2.45 * s)
    lean = turn * .06

    def man(q):
        g = blend(limb(q, at(0, .03, .10), at(lean, .0, 1.05), .215 * s, .150 * s), ellipsoid(q, at(lean * 1.3, .0, 1.25), (.21 * s, .125 * s, .24 * s)), .10)
        u, w = (q[:, 0] - x) / s, (q[:, 2] - foot) / s
        fold = np.clip((1.02 - w) / .3, 0, 1)
        g = g - .016 * s * fold * np.sin(u * 46 + np.sin(w * 4 + seed) * 1.6) - .006 * s * np.sin(u * 17 + w * 13 + seed)
        g = blend(g, limb(q, at(lean * 1.4, -.02, 1.40), at(lean * 1.8, -.06, 1.55), .064 * s, .060 * s), .04)
        rope = np.abs(w - 1.02 - .03 * np.cos(u * 9)) - .022
        g = g - .014 * s * np.clip(-rope / .012, 0, 1)
        for k, lift in zip((-1, 1), raised):
            shoulder, elbow, wrist, tip = joints(k, lift)
            g = blend(g, limb(q, at(*shoulder), at(*elbow), .062 * s, .048 * s), .05)
            g = blend(g, limb(q, at(*elbow), at(*wrist), .048 * s, .032 * s), .02)
            way = (np.array(tip) - wrist) / np.linalg.norm(np.array(tip) - wrist)
            across = np.array([way[2], 0, -way[0]])                           # an open hand, its palm toward the sun
            g = blend(g, limb(q, at(*(np.array(wrist) + way * .02)), at(*(np.array(tip) + way * .015)), .034 * s, .040 * s), .015)
            for spread, long in ((-1.05, .095), (-.36, .118), (.34, .112), (1.0, .09)):
                root = np.array(tip) + across * spread * .030 + way * .02
                end = root + (way + across * spread * .30 + (0, -.25, 0)) * long
                g = blend(g, limb(q, at(*root), at(*end), .0150 * s, .0115 * s), .006)
            thumb = np.array(wrist) + way * .045 - across * k * .030
            g = blend(g, limb(q, at(*thumb), at(*(thumb + (way * .5 - across * k * .9) * .085)), .0165 * s, .012 * s), .010)
            cuff = limb(q, at(*(np.array(wrist) * .9 + np.array(elbow) * .1)), at(*(np.array(wrist) * .98 + np.array(tip) * .02)), .052 * s, .052 * s)
            g = np.minimum(g, cuff)
        skull = turned(x=-25, z=turn * 40)
        size = .0098 * s
        hq = (q - vec(*at(lean * 1.9, -.10, 1.665))) @ skull / np.float32(size)
        scalp = ellipsoid(hq, (0, 1.6, 3.2), (8.0, 9.6, 9.0))
        return blend(g, np.minimum(face(hq), scalp) * size, .012)
    add(d, p, low, up, man, .035)
    return [at(*joints(k, lift)[2]) for k, lift in zip((-1, 1), raised)]


def joints(k, lift):
    """Shoulder, elbow, wrist and knuckles of one arm; lift goes from hanging (0) to stretched up (1)."""
    a, b = math.radians(-62 + 112 * lift), math.radians(-78 + 160 * lift)
    s = np.array([k * .19, -.02, 1.36])
    e = s + .27 * np.array([k * math.cos(a), -.22, math.sin(a)])
    w = e + .25 * np.array([k * math.cos(b), -.30, math.sin(b)])
    return tuple(s), tuple(e), tuple(w), tuple(w + .07 * np.array([k * math.cos(b), -.15, math.sin(b)]))


def carved(p, seed=0, figures=()):
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    d = block(p, (WIDE / 2, .03, TALL / 2), (WIDE / 2 - .006, .10, TALL / 2 - .006), .015)
    # Panels sunk between raised frames; a long upper field for the sun, a tall lower one for the prisoners.
    frame = lambda a, b, c, e: np.maximum(np.maximum(a - x, x - b), np.maximum(c - z, z - e))
    lower, upper = frame(.30, 1.99, .34, 3.34), frame(.30, 2.4, 3.62, 6.20)
    sunk = np.minimum(lower, upper)
    d = carve(d, np.maximum(sunk, -.03 - y), .012)
    d = np.minimum(d, np.maximum(np.abs(np.abs(sunk - .028) - .0) - .016, np.abs(y + .07) - .028))
    # The sun over the meeting line: a boss, a ring of beads, and rays of two lengths that widen outward.
    r, a = np.sqrt((x - WIDE) ** 2 + (z - SUN) ** 2), np.arctan2(z - SUN, WIDE - x)
    inside = overlap(upper + .03, np.abs(y + .03) - .2, .0)
    step = math.radians(10.)
    part = np.abs(np.mod(a + step / 2, step) - step / 2)
    k = np.round(a / step).astype(int)
    long = np.where(k % 2 == 0, 2.6, 1.28)
    wide = np.where(k % 2 == 0, .20 + .15 * r, .24 + .18 * r) * step * np.clip((long - r) / .35, 0, 1) ** .6
    ray = r * part - wide * np.minimum(r, 1.4)
    height = .09 * np.clip(1 - r * part / np.maximum(wide * np.minimum(r, 1.4), 1e-3), 0, 1) + .008
    rays = np.maximum(np.maximum(ray, .50 - r), np.maximum(-.03 - height - y, y)) * .62
    d = blend(d, np.maximum(rays, inside), .008)
    for ring, thick in ((.50, .034), (.40, .018)):
        d = blend(d, np.maximum(np.sqrt((r - ring) ** 2 + (y + .045) ** 2) - thick, x - WIDE + .006), .008)
    d = blend(d, np.maximum(np.maximum(np.sqrt(r * r + (y - .16) ** 2) - .36, x - WIDE + .006), y), .01)       # the boss
    petal = np.abs(np.sin(a * 6)) * np.clip(1 - np.abs(r - .2) / .16, 0, 1)
    d = d - .030 * petal * (y < 0) * (r < .37)
    beads = np.sqrt((r - .45) ** 2 + (r * (np.mod(a, math.radians(6)) - math.radians(3))) ** 2 + (y + .05) ** 2) - .017
    d = blend(d, np.maximum(beads, x - WIDE + .006), .004)
    # A border of thorns: two stems that cross each other all the way up both sides and over the ends.
    for sign in (-1, 1):
        def stem(q, sign=sign):
            return np.sqrt((q[:, 0] - .155 - sign * .062 * np.sin(q[:, 2] * 9.5)) ** 2 + (q[:, 1] + .088 + sign * .022 * np.cos(q[:, 2] * 9.5)) ** 2) * .85 - .021
        add(d, p, (.02, -.2, .10), (.29, .0, 6.42), lambda q: np.maximum(stem(q), np.maximum(.16 - q[:, 2], q[:, 2] - 6.36)), .010)
        for low, high, middle in ((.02, .32, .17), (3.36, 3.60, 3.48), (6.22, 6.48, 6.35)):
            def level(q, sign=sign, middle=middle):
                return np.sqrt((q[:, 2] - middle - sign * .052 * np.sin(q[:, 0] * 9.5)) ** 2 + (q[:, 1] + .088 + sign * .02 * np.cos(q[:, 0] * 9.5)) ** 2) * .85 - .019
            add(d, p, (.10, -.2, low), (WIDE - .02, .0, high), lambda q: np.maximum(level(q), np.maximum(.14 - q[:, 0], q[:, 0] - WIDE + .05)), .010)
    pick = np.random.default_rng(seed + 5)
    for z0 in np.arange(.25, 6.3, .165):
        s = pick.choice((-1, 1))
        root = np.array([.155 + s * .062 * math.sin(z0 * 9.5), -.10, z0])
        tip = root + (s * pick.uniform(.045, .075), -.055, pick.uniform(.05, .10))
        add(d, p, root - .14, root + .14, lambda q: limb(q, root, tip, .017, .003), .010)
    for middle in (.17, 3.48, 6.35):
        for x0 in np.arange(.36, 2.1, .17):
            s = pick.choice((-1, 1))
            root = np.array([x0, -.10, middle + s * .052 * math.sin(x0 * 9.5)])
            tip = root + (pick.uniform(.05, .09), -.055, s * pick.uniform(.04, .065))
            add(d, p, root - .14, root + .14, lambda q: limb(q, root, tip, .016, .003), .010)
    # The meeting edge: a strip with studs, and a ring to pull.
    edge = block(p, (2.095, -.075, 1.84), (.075, .045, 1.52), .015)
    d = blend(d, edge, .01)
    for z0 in np.arange(.5, 3.3, .215):
        add(d, p, (2.0, -.2, z0 - .06), (2.2, 0, z0 + .06), lambda q: ellipsoid(q, (2.095, -.12, z0), (.034, .028, .034)), .008)
    # The prisoners, in two rows, chained from wrist to wrist.
    for row in figures:
        wrists = []
        for x0, foot, high, turn, raised in row:
            wrists.append(figure(d, p, x0, foot, high, turn, raised, seed + x0 * 7))
            floor = lambda q: ellipsoid(q, (x0, -.05, foot - .03), (.26 * high / 1.75 + .04, .13, .06))
            add(d, p, (x0 - .4, -.3, foot - .15), (x0 + .4, .05, foot + .1), floor, .02)
        for wrist in (w for pair in wrists for w in pair):                    # every wrist is chained to the ground, the inner ones to each other
            outer = wrist in (wrists[0][0], wrists[-1][1])
            if outer:
                x1 = .375 if wrist is wrists[0][0] else 1.93
                a_, b_ = np.array(wrist), np.array((x1, -.07, .46))
                chain(d, p, [a_, a_ * (.25, .5, .62) + b_ * (.75, .5, .38), b_])
        a_, b_ = np.array(wrists[0][1]), np.array(wrists[-1][0])
        chain(d, p, [a_, (a_ + b_) / 2 + (0, -.03, -.42), b_])
    return d


ROWS = {
    'leaf_left': [[(.80, .43, 2.16, .7, (1.03, 1.18)), (1.49, .43, 1.98, .9, (1.10, 1.06))]],
    'leaf_right': [[(.78, .43, 1.96, .9, (1.05, 1.16)), (1.49, .43, 2.18, .6, (1.12, 1.04))]]}


def leaf(name, side, seed):
    """The right leaf is the left one mirrored, with other people on it."""
    def shape(p):
        return carved(p, seed, ROWS[name])
    shape.__name__ = name
    v, f, n, bulge = sculpt(shape, (-.03, -.46, -.03), (WIDE + .03, .16, TALL + .03), .0098, 23000)
    if side > 0:
        v, n, f = v * (-1, 1, 1), n * (-1, 1, 1), f[:, ::-1]
    hinge = np.array([side * WIDE, .0, SILL])
    grime(1.)
    for z in (.62, 2.6, 4.4, 5.9):                                            # iron knuckles in the hinge line, straps on the back
        for k in (-.13, 0, .13):
            turned_shaft((side * (WIDE - .005), .10), [(.045, SILL + z + k - .055), (.045, SILL + z + k + .055)], 8, 'rust', start=True)
        box((side * (WIDE - .82), .14, SILL + z), (.80, .02, .075), 'rust', chamfer=.012)
        for x in np.arange(.2, 1.5, .3):
            box((side * (WIDE - x), .165, SILL + z), (.025, .014, .025), 'rust', chamfer=.01)
    if side < 0:                                                              # a strip behind the meeting edge keeps the light out
        box((-.0, .155, SILL + TALL / 2), (.055, .02, TALL / 2 - .02), 'rust', chamfer=.01)
    # A ring to pull hangs from a bronze stud.
    c = np.array([side * .105, -.155, SILL + 1.55])
    turned_ring = [c + np.array([.10 * math.sin(a), -.012, -.10 + .10 * math.cos(a)]) for a in np.linspace(0, 2 * math.pi, 16, endpoint=False)]
    tube(turned_ring, .015, 'rust', 6, closed=True)
    tube([c + (0, .05, 0), c + (0, -.03, 0)], .024, 'rust', 6)
    keep(name, hinge, [(v + hinge, f, n, bulge, 'bronze_worn')], extras={'width': WIDE, 'height': TALL})


# ---------------------------------------------------------------------------------------------------------------------
# What stands round it.
# ---------------------------------------------------------------------------------------------------------------------

def frame():
    top, half = SILL + TALL, WIDE + .02
    dark = 'stone_dark'
    grime(.95)
    for i in range(3):                                                        # three steps, their edges trodden down
        z, out = SILL - .18 * i, .62 + .38 * i
        for a, b in zip(np.linspace(-3.55 - .22 * i, 3.55 + .22 * i, 6)[:-1], np.linspace(-3.55 - .22 * i, 3.55 + .22 * i, 6)[1:]):
            box(((a + b) / 2, (.45 - out) / 2, z - .10 + CHANCE.uniform(-.008, 0)), ((b - a) / 2 - .006, (.45 + out) / 2, .10), 'stone', turned(*CHANCE.normal(0, .15, 2), 0), .03)
    box((0, .30, SILL + top / 2 * 0 - .27), (3.5, .28, .262), 'stone', chamfer=.01)
    # The wall, open where the leaves turn; over them a carved field inside the pointed arch.
    grime(.75)
    spring, apex = top + .30, top + 3.55
    outer = [(-4.15, 0), (4.15, 0), (4.15, top + 1.1), (0, top + 5.0), (-4.15, top + 1.1)]
    plate([outer, [(-half, SILL - .02), (half, SILL - .02), (half, top + .02), (-half, top + .02)]], .22, .62, 'stone')
    grime(.95)
    box((0, .16, top + .17), (half + .5, .22, .15), dark, chamfer=.05)
    for x in np.linspace(-2.35, 2.35, 25):                                    # teeth along the lintel
        spike((x, -.03, top + .05), (x, -.11, top - .10), .055, 'rust', 4)
    inner = ogive(half + .16, spring, spring, apex, 14)
    field = np.concatenate([inner, [(half + .16, top + .2), (-half - .16, top + .2)]])
    plate([field], .12, .30, 'stone')
    # In the field: an open eye of iron among rays, the counterpart of the sun below.
    heart = np.array([0, spring + 1.12])
    for i, a in enumerate(np.radians(np.arange(-4, 185, 11.75))):
        way = np.array([math.cos(a), math.sin(a)])
        reach = 1.
        while reach < 3 and even_odd((heart + way * (reach + .24))[None], [field])[0]:
            reach += .04
        reach = reach if i % 2 == 0 else min(reach, 1.28)
        side = np.array([-way[1], way[0]])
        a0, a1 = heart + way * .74, heart + way * reach
        ring = [(a0 - side * .035), (a1 - side * .085), (a1 + way * .10), (a1 + side * .085), (a0 + side * .035)]
        p = [(q[0], .13, q[1]) for q in ring] + [(*(a0 + way * .02)[:1], .03, (a0 + way * .02)[1]), (a1[0], .035, a1[1])]
        put(p, [(0, 1, 6, 5), (1, 2, 6), (2, 3, 6), (3, 4, 5, 6), (4, 0, 5)], 'bronze_worn', toward=(heart[0], -30, heart[1]), crease=15)
    for s in (1, -1):
        lid = curve([(-.78, 0), (-.4, .30 * s), (0, .42 * s), (.4, .30 * s), (.78, 0)], .09) + heart
        along(lid, .055, -.02, .14, 'rust')
    circle = lambda r, n=20: np.array([(r * math.cos(a), r * math.sin(a)) for a in np.linspace(0, 2 * math.pi, n, endpoint=False)]) + heart
    along(circle(.27), .04, -.03, .14, 'rust', closed=True)
    ball = [[(*(heart + polygon(14, .23 * math.cos(t)))[k][:1], .10 - .15 * math.sin(t), (heart + polygon(14, .23 * math.cos(t)))[k][1]) for k in range(14)] for t in (0, .5, 1., 1.45)]
    loft(ball, 'bronze_worn', start=False)
    # Three orders of the arch step out toward the viewer; the outermost carries thorns.
    for grow, front, wide, material in ((.18, .02, .10, dark), (.42, -.16, .13, dark), (.74, -.34, .17, dark)):
        along(ogive(half + grow, spring, spring, apex + grow * 1.35, 16), wide, front, .40, material)
    crown = ogive(half + .92, spring, spring, apex + 1.24, 10)
    for a, b in zip(crown[:-1], crown[1:]):
        way = (b - a) / np.linalg.norm(b - a)
        for t in np.arange(.12, .99, .30 / np.linalg.norm(b - a)):
            q = a + (b - a) * t
            tip = q + np.array([-way[1], way[0]]) * .26 + way * .13 * (1 if q[0] < 0 else -1)
            spike((q[0], -.12, q[1]), (tip[0], -.20, tip[1]), .055, 'rust', 4)
    finial = apex + 1.2
    turned_shaft((0, -.02), [(.10, finial - .2), (.17, finial), (.09, finial + .16), (.13, finial + .24), (.05, finial + .40), (.004, finial + 1.0)], 8, dark, end=False)
    # Clustered pillars, one shaft under each order.
    for s in (-1, 1):
        box((s * (half + .15), .13, SILL + TALL / 2), (.12, .115, TALL / 2), dark, chamfer=.02)       # the jamb the leaf hangs on
        for grow, y, r in ((.20, .12, .11), (.44, -.02, .145), (.78, -.16, .20), (1.16, .02, .15), (1.44, .16, .11)):
            x = s * (half + grow)
            low = SILL if grow < .3 else .0
            turned_shaft((x, y), [(r + .11, low - .01), (r + .11, SILL + .20), (r + .07, SILL + .26), (r + .08, SILL + .40), (r + .02, SILL + .50), (r, SILL + .56),
                                  (r * .95, spring - .85), (r + .045, spring - .80), (r + .045, spring - .72), (r, spring - .68), (r + .03, spring - .45), (r + .12, spring - .12), (r + .12, spring + .04)], 10, dark)
            for z in (SILL + 2.35, SILL + 4.35):
                turned_shaft((x, y), [(r * .96, z - .09), (r + .045, z - .05), (r + .045, z + .05), (r * .96, z + .09)], 10, dark, start=False, end=False)
        x = s * (half + 1.02)
        box((x, .10, .27), (.86, .52, .275), dark, chamfer=.05)
        for z in (SILL + 1.35, SILL + 3.35, SILL + 5.35):                    # iron thorns wound about the thick shaft
            c, turn = np.array([s * (half + .78), -.16]), np.linspace(0, 2 * math.pi * 1.5, 26)
            path = np.c_[c[0] + .222 * np.cos(turn), c[1] + .222 * np.sin(turn), z + turn * .075 - .35]
            tube(path, .020, 'rust', 4)
            for q in path[1::3]:
                out = np.array([*(q[:2] - c), .05])
                spike(q, q + out * .52, .019, 'rust', 3)
        for x, y, foot, high in ((s * (half + 1.16), .02, spring + .02, 2.4), (s * (half + 1.44), .16, spring + .02, 1.7)):
            turned_shaft((x, y), [(.17, foot), (.17, foot + .3), (.11, foot + .4), (.09, foot + high * .55), (.14, foot + high * .6), (.004, foot + high)], 8, dark, end=False)
    # Grit has gathered in the corners of the steps.
    w = ruinkit.Works(8)
    for _ in range(46):
        x = CHANCE.choice((-1, 1)) * CHANCE.uniform(1.6, 3.4)
        i = CHANCE.integers(3)
        z = SILL - .18 * i
        y = -(.62 + .38 * i) + CHANCE.uniform(.05, .30)
        size = CHANCE.uniform(.015, .05)
        ruinkit.block(w, (x, y, z + size * .3), size * CHANCE.uniform(.6, 1.4, 3), 'stone', turned(*CHANCE.uniform(-40, 40, 2), CHANCE.uniform(0, 360)), 1., .45)
    borrow(w)
    keep('frame')


def main():
    frame()
    leaf('leaf_left', -1, 1)
    leaf('leaf_right', 1, 2)
    finish(TITLE, 2., [(0, -9, 1.7), (-5, -8, 3), (5, -8, 6), (0, -5, .9)], ((-3.9, 3.9), (-.2, .3), (0, 11)))
    lamps = [((-4.5, -7, 8.5), 5200, (1, .86, .68), .6), ((4.5, -6, 3.0), 1500, (.72, .80, 1.), .8), ((0, -4, 1.2), 260, (1, .6, .3), .4)]
    if 'renders' in ARGUMENTS and ARGUMENTS[-1] == 'open':
        for name, turn in (('leaf_left', -62), ('leaf_right', 40)):
            bpy.data.objects[name].rotation_euler[2] = math.radians(turn * -1 if name == 'leaf_left' else -turn)
    pictures(TITLE, {'front': ((0, 0, 5.6), (0, -15.5, 3.4), 34, (950, 1250)), 'carving': ((-.95, 0, 2.35), (-.3, -4.6, 2.1), 40, (1100, 1250)),
                     'sun': ((0, 0, SILL + 4.7), (.9, -5.2, 4.2), 36, (1200, 900)), 'side': ((-2.6, 0, 3.5), (-6.8, -5.6, 2.2), 32, (950, 1200)),
                     'arch': ((0, 0, 9.2), (1.2, -7.5, 5.5), 36, (1100, 1000)), 'open': ((0, 0, 4.4), (3.5, -11, 3.), 32, (1000, 1200))}, lamps, .22)


main()
