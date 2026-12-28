"""Builds the side of the rig where ships are taken in, to be seen close: a wall of steel with searchlights, and the round clamp
with three teeth that comes out of it and takes hold.

    blender -b --python film_rig_dock.py -- [final] [renders [names]]

The waterline lies at height 0, the wall's face at the origin; it looks to +Z, where the ship lies.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sea_kit import *                                                         # noqa: E402,F403
import dock_gantry                                                            # noqa: E402

TITLE = 'film_rig_dock'
PAINTED['dock_wall'] = 'dock_wall'
COLOURS.update({'lamp_glow': (1., 1., 1.), 'lamp_glow.red': (.8, .03, .02), 'glass_dark': (.016, .022, .024)})
DARK, OLD, GREY, YELLOW = 'steel_dark', 'gun_rust', 'lorry_grey', 'yellow_faded'
HALF, LOW, TOP = 42., -6., 24.
BAY = 12.
CLAMP = np.array([0., 0., 4.2])                                               # where its axis meets the wall
WALL = On((0, 0, 0), (1, 0, 0), (0, 0, 1))                                    # x along the wall, y over the water, z out over the sea
WALKS = {12.4: 2.3, 18.6: 1.9}                                                # galleries: height and depth


class On(On):                                                                 # noqa: F811
    """In here a frame that says nothing else keeps the directions of the one it lies in."""

    def __init__(self, origin, along=(1, 0, 0), up=(0, 1, 0)):
        super().__init__(origin, along, up)


def plated(corner, across, upward, long, high, start=0., each=1.4):
    """A flat piece of the painted wall; upward its picture follows the height over the water."""
    corner, across, upward = (np.asarray(q, float) for q in (corner, across, upward))
    us, vs = np.linspace(0, long, max(2, int(long / each) + 1)), np.linspace(0, high, max(2, int(high / each) + 1))
    p = np.array([[corner + across * u + upward * v for u in us] for v in vs])
    uv = np.array([[((u + start) / 24., (corner[1] + v - LOW) / 30.) for u in us] for v in vs])
    net(p, uv, 'dock_wall', toward=corner + np.cross(across, upward) * 900)


def hazard(x0, x1, y0, y1, z, wide=.35, flat=True):
    """Black stripes over a yellow ground, cut off at the rim."""
    put([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [(0, 1, 2, 3)], YELLOW, toward=(x0, y0, z + 90))
    h, w = y1 - y0, x1 - x0
    lean = min(h, w)
    if w >= h:
        for s in np.arange(x0 - lean, x1, wide * 2):
            q = [(np.clip(a, x0, x1), b) for a, b in ((s, y0), (s + wide, y0), (s + wide + lean, y1), (s + lean, y1))]
            put([(*c, z + .003) for c in q], [(0, 1, 2, 3)], 'ad_black', toward=(x0, y0, z + 90))
    else:
        for s in np.arange(y0 - lean, y1, wide * 2):
            q = [(a, np.clip(b, y0, y1)) for a, b in ((x0, s), (x1, s + lean), (x1, s + lean + wide), (x0, s + wide))]
            put([(*c, z + .003) for c in q], [(0, 1, 2, 3)], 'ad_black', toward=(x0, y0, z + 90))


def wall():
    niche = 3.3
    with WALL:
        # the skin, left open where the clamp lives
        plated((-HALF, LOW, 0), (1, 0, 0), (0, 1, 0), HALF - niche, TOP - LOW, 0)
        plated((niche, LOW, 0), (1, 0, 0), (0, 1, 0), HALF - niche, TOP - LOW, HALF + niche)
        plated((-niche, LOW, 0), (1, 0, 0), (0, 1, 0), 2 * niche, CLAMP[2] - niche - LOW, HALF - niche)
        plated((-niche, CLAMP[2] + niche, 0), (1, 0, 0), (0, 1, 0), 2 * niche, TOP - CLAMP[2] - niche, HALF - niche)
        # buttresses: hollow boxes that grow toward the water
        for x in np.arange(-HALF + BAY / 2, HALF, BAY):
            w, low = .75, 8.4 if x == 0 else LOW                              # over the clamp's niche one ends in the air
            for s in (-1, 1):
                ys = np.linspace(low, TOP, 22)
                p = np.array([[(x + s * w, y, z * (1.55 if y < 9 else 1.05)) for z in np.linspace(0, 1, 3)] for y in ys])
                uv = np.array([[((x * 1.3 + z) / 24., (y - LOW) / 30.) for z in (0, .7, 1.5)] for y in ys])
                net(p, uv, 'dock_wall', toward=(x + s * 900, 10, 1))
            if x == 0:
                box((0, 8.36, .78), (.80, .06, .80), DARK, chamfer=.02)
            for y0, y1, z in ((LOW, 8.4, 1.55), (9.6, TOP, 1.05))[int(x == 0):]:
                plated((x - w, y0, z), (1, 0, 0), (0, 1, 0), 2 * w, y1 - y0, x * 1.7 + 5, .75)
            plated((x - w, 8.4, 1.55), (1, 0, 0), np.array([0, 1.2, -.5]) / 1.3, 2 * w, 1.3, x)
            for s in (-1, 1):
                for y in np.arange(.8, TOP, .62):
                    if y > low and not 8.3 < y < 9.7:
                        bolt((x + s * .62, y), .035, .022, 'steel_rusty', 6, 1.55 if y < 8.4 else 1.05)
        # stiffeners that run along the whole wall
        for y, deep, high in ((2.2, .34, .46), (9.6, .28, .40), (15.6, .28, .40), (21.6, .28, .40)):
            for x0 in np.arange(-HALF, HALF, BAY):
                for a, b in ((x0, x0 + BAY / 2 - .75), (x0 + BAY / 2 + .75, x0 + BAY)):
                    if y < 9 and abs((a + b) / 2) < niche + .1:
                        continue
                    if y < 9 and abs(a) < niche:
                        a = niche + .35
                    if y < 9 and abs(b) < niche:
                        b = -niche - .35
                    beam((a, y, deep / 2), (b, y, deep / 2), high, deep, 'rust_dark', up=(0, 0, 1), kind='I')
        # timbers and tyres that keep ships off
        for x in np.arange(-HALF + BAY / 2, HALF, BAY):
            for s in (-1, 1):
                for i, u in enumerate((2.1, 3.5)):
                    q = x + s * u
                    if abs(q) < niche + .5:
                        continue
                    tube([(q, -.8 + .2 * i, .62), (q, 2.4, .62), (q + .02, 6.9 + .3 * i, .62)], [.27, .29, .25], 'wood_dark', 12)
                    for y in (.9, 3.6, 6.1):
                        ring_on((q, y, .62), (0, 1, 0), .27, .315, .16, OLD, 14)
                        box((q, y, .20), (.16, .12, .22), OLD, chamfer=.02)
            for s in (-1, 1):
                if x:
                    c = np.array([x, 3.1 + s * 1.25, 2.02])
                    a = np.linspace(0, 2 * np.pi, 26, endpoint=False)
                    tube([c + (.62 * math.cos(q), .62 * math.sin(q), 0) for q in a], .235, 'rubber', 12, closed=True)
                    for u in (-.35, .35):
                        links((x + u, 3.1 + s * 1.25 + .72, 2.0), (x + u * .9, 6.9 + .8 * s, 1.58))
        # outfalls, pipes and ladders
        for x, y, r in ((-20.6, 6.6, .42), (9.4, 5.6, .30), (26.3, 7.2, .50), (33.6, 4.6, .26)):
            with On((x, y, 0)):
                turned_shaft((0, 0), [(r * 1.55, -.05), (r * 1.55, .06), (r * 1.1, .07), (r * 1.1, .55), (r, .57), (r * .92, .50), (r * .9, .0)], 24, 'rust', end=False)
                for k in range(8):
                    t = math.pi * k / 4
                    bolt((r * 1.35 * math.cos(t), r * 1.35 * math.sin(t)), .04, .03, 'steel_rusty', 6, .06)
        for i, (x, r, m) in enumerate(((-15.4, .19, 'rust'), (-14.8, .12, 'copper_worn'), (15.0, .24, 'paint_red'), (38.6, .16, 'rust'))):
            pipe([(x, 1.2, .1), (x, 1.2, .55), (x, 11.7, .55), (x + .9, 11.7, .55), (x + .9, 22.9, .55), (x + .9, 22.9, .1)], r, m, 14, .5)
            for y in (4.2, 7.4, 10.6, 14., 17.2, 20.4):
                u = x if y < 11.7 else x + .9
                ring_on((u, y, .55), (0, 1, 0), r, r + .05, .16, OLD, 14)
                box((u, y, .27), (.06, .09, .29), OLD, chamfer=.01)
        for x in (-9.2, 21.4):
            ladder((x, -.6, .38), (x, 13.6, .38), (0, 0, 1), OLD, .5, .31, .02)
            for y in np.arange(.5, 13, 2.2):
                for s in (-1, 1):
                    box((x + s * .25, y, .19), (.018, .03, .2), OLD, chamfer=.004)
        words()
        walks()
        booth()
        roof()
        housing()


def links(a, b, r=.026):
    """A chain between two places."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    way = b - a
    long = np.linalg.norm(way)
    way /= long
    u = np.cross(way, (0, 0, 1.))
    u /= np.linalg.norm(u)
    v = np.cross(way, u)
    each = r * 6.4
    n = int(long / each)
    for i in range(n):
        c, s = a + way * long * (i + .5) / n, (u if i % 2 else v)
        t = np.linspace(0, 2 * np.pi, 8, endpoint=False)
        tube([c + way * (math.cos(q) * r * 4.1) + s * (math.sin(q) * r * 2.5) for q in t], r, 'steel_rusty', 4, closed=True)


def words():
    for text, x, y, high, m in (('DOCK 2', -19.2, 7.5, 1.45, 'ad_white'), ('KEEP CLEAR', 17.9, 9.95, .62, 'ad_yellow'), ('NO WAKE', -29.9, 10.0, .62, 'ad_yellow')):
        written(text, (x, y), high, .012, m, .035)
    for i in range(7):                                                        # how deep the water stands
        for x in (-5.2, 5.2):
            written(str(i + 1), (x, i + .82), .36, .012, 'ad_white', .03)
            put([(x - .34, i + .995, .012), (x + .34, i + .995, .012), (x + .34, i + 1.035, .012), (x - .34, i + 1.035, .012)], [(0, 1, 2, 3)], 'ad_white', toward=(x, i, 90))


def walks():
    for y, deep in WALKS.items():
        for x in np.arange(-HALF, HALF, 6.):
            for z in np.arange(.12, deep, .09):
                box((x + 3., y - .03, z), (2.98, .03, .012), DARK, chamfer=0) if LEVEL[0] > 1 else put([(x, y, z - .012), (x + 6, y, z - .012), (x + 6, y, z + .012), (x, y, z + .012), (x, y - .06, z + .012), (x + 6, y - .06, z + .012), (x, y - .06, z - .012), (x + 6, y - .06, z - .012)], [(0, 1, 2, 3), (3, 2, 5, 4), (0, 1, 7, 6)], DARK, away=(x + 3, y - .05, z), crease=20)
            for u in (x + .02, x + 3):
                beam((u, y - .14, 0), (u, y - .14, deep), .10, .20, OLD, up=(0, 1, 0), kind='I')
                beam((u, y - 1.7, .05), (u, y - .24, deep - .15), .10, .10, OLD, up=(1, 0, 0), kind='L')
        beam((-HALF, y - .09, deep), (HALF, y - .09, deep), .06, .30, OLD, up=(0, 1, 0), kind='C')
        with On((0, y, deep - .04), (1, 0, 0), (0, 0, -1)):                   # rails want their own upright
            railing([(-HALF, 0, 0), (HALF, 0, 0)], 1.1, 3, 1.5, 'gun_yellow' if y > 15 else OLD, .024, int(y), .05)
        for x in np.arange(-HALF + 3, HALF, 12.):                             # lamps along the way, each in its basket
            with On((x, y + 2.45, .0)):
                pressed((0, 0), .44, .22, ((0, 0), (0, .06), (.012, .075)), 'gunmetal', .09, 4)
                loft([np.c_[rounded(.32 - 2 * i, .13 - 2 * i, .06, 4), np.full(20, z)] for i, z in ((0, .07), (.004, .12), (.03, .16))], 'lamp_glow', False, True, crease=80)
                tube([(-.18, 0, .07), (-.16, 0, .16), (0, 0, .185), (.16, 0, .16), (.18, 0, .07)], .007, 'steel', 5)
                tube([(0, -.10, .07), (0, -.08, .15), (0, 0, .185), (0, .08, .15), (0, .10, .07)], .007, 'steel', 5)
    y0, y1 = WALKS
    a, b = np.array([24.5, y0, 1.2]), np.array([30.5, y1, 1.2])               # the way up from one to the other
    for s in (-.4, .4):
        beam(a + (0, 0, s), b + (0, 0, s), .05, .26, OLD, up=(0, 1, 0), kind='C')
        tube([a + (0, 0, s), a + (0, 1., s), b + (0, 1., s), b + (0, 0, s)], .024, OLD, 6)
    for t in np.linspace(0, 1, 27)[1:-1]:
        box(a + (b - a) * t, (.13, .018, .39), DARK, chamfer=.004)


def booth():
    """Where the man sits who works the clamp: a glazed box that hangs over the water."""
    x0, x1, y0, y1, z1 = -3.4, 3.4, 12.5, 15.5, 3.4
    c = ((x0 + x1) / 2, (y0 + y1) / 2, z1 / 2)
    lean = .55
    section = [(y0, .0), (y0, z1 - lean), (y0 + 1.05, z1), (y1 - .3, z1), (y1, z1 - .3), (y1, 0)]
    for (a, za), (b, zb) in zip(section[:-1], section[1:]):
        us, ts = np.linspace(x0, x1, 9), np.linspace(0, 1, 3)
        skin([[(u, a + (b - a) * t, za + (zb - za) * t) for u in us] for t in ts], GREY, away=c, around=False, crease=20)
    for x, s in ((x0, -1), (x1, 1)):
        put([(x, y, z) for y, z in section], [tuple(range(len(section)))], GREY, away=c)
    for i in range(5):                                                        # glass in front, warm light behind it
        u = x0 + (x1 - x0) * (i + .5) / 5
        with On((u, y0 + 1.85, z1)):
            sheet([rounded(1.22, 1.12, .10, 4), rounded(1.06, .96, .07, 4)], 0, .05, DARK)
            put([(*q, .008) for q in rounded(1.08, .98, .07, 4)], [tuple(range(20))], 'lamp_glow' if i in (1, 2, 3) else 'glass_dark', toward=(0, 0, 9))
            if i in (1, 2, 3):
                box((0, -.38, .014), (.5, .10, .006), 'gun_black', chamfer=.001)
            for q in rounded(1.14, 1.04, .08, 1):
                bolt(q, .018, .012, 'steel', 6, .05)
    for x, s in ((x0, -1), (x1, 1)):
        with On((x, y0 + 1.75, 1.75), (0, 0, -s), (0, 1, 0)):
            sheet([rounded(1.9, 1.12, .10, 4), rounded(1.74, .96, .07, 4)], 0, .05, DARK)
            put([(*q, .008) for q in rounded(1.76, .98, .07, 4)], [tuple(range(20))], 'glass_dark', toward=(0, 0, 9))
    for x in (-3.1, 0, 3.1):
        beam((x, 9.2, .05), (x, y0 - .1, z1 - .75), .26, .30, OLD, up=(1, 0, 0), kind='box')
    box((0, y1 + .05, z1 / 2), (3.7, .06, z1 / 2 + .25), DARK, chamfer=.02)
    with On((0, y0 + .42, z1 - lean + .20), (1, 0, 0), (0, 1.05, lean)):
        hazard(-3.3, 3.3, -.26, .26, .012, .28)
    railing_top = [(-3.6, y1 + .11, .1), (-3.6, y1 + .11, z1 + .15), (3.6, y1 + .11, z1 + .15), (3.6, y1 + .11, .1)]
    for (a, b) in zip(railing_top[:-1], railing_top[1:]):
        for h in (.5, 1.0):
            tube([np.array(a) + (0, h, 0), np.array(b) + (0, h, 0)], .024, OLD, 6)
    for x in np.linspace(-3.6, 3.6, 6):
        tube([(x, y1 + .1, z1 + .15), (x, y1 + 1.12, z1 + .15)], .022, OLD, 6)
    for x, h in ((-2.4, 3.2), (2.7, 2.2)):
        tube([(x, y1, 1.4), (x, y1 + h, 1.4)], .035, 'steel', 8)
        tube([(x - .4, y1 + h * .8, 1.4), (x + .4, y1 + h * .8, 1.4)], .016, 'steel', 6)


def roof():
    """The edge of the deck above, thrust out over the ship, and what stands on it against the sky."""
    deep, back = 4.4, -14.
    for x in np.arange(-HALF, HALF + 1, BAY / 2):
        beam((x, TOP - .2, back), (x, TOP + .3, deep - .3), .5, 1.0, GREY, up=(0, 1, 0), kind='I')
        beam((x, TOP - 4.2, .3), (x, TOP - .3, deep - .8), .36, .36, GREY, up=(1, 0, 0), kind='box')
    us, zs = np.linspace(-HALF, HALF, 43), np.linspace(back, deep, 9)
    skin([[(u, TOP + .75, z) for u in us] for z in zs], DARK, toward=(0, -900, 0), around=False)
    skin([[(u, TOP + 1.0, z) for u in us] for z in zs], 'rust_brown', toward=(0, 900, 0), around=False)
    for y0, y1, m in ((TOP - .1, TOP + 1.15, GREY),):
        p = [[(u, y, deep) for u in us] for y in np.linspace(y0, y1, 3)]
        skin(p, m, toward=(0, y0, 900), around=False)
        skin([[(u, y, deep - .12) for u in us] for y in np.linspace(y0, y1, 2)], m, toward=(0, y0, -900), around=False)
        put([(-HALF, y1, deep), (HALF, y1, deep), (HALF, y1, deep - .12), (-HALF, y1, deep - .12), (-HALF, y0, deep), (HALF, y0, deep), (HALF, y0, deep - .12), (-HALF, y0, deep - .12)], [(0, 1, 2, 3), (4, 5, 6, 7)], m, away=(0, (y0 + y1) / 2, deep - .06))
    with On((0, 0, deep)):
        for x in np.arange(-HALF, HALF, BAY):
            hazard(x + .3, x + 3.8, TOP + .55, TOP + 1.05, .012, .35)
            for u in np.arange(x + .5, x + BAY, 1.):
                bolt((u, TOP + .15), .04, .025, 'steel_rusty', 6)
    with On((0, TOP + 1.0, deep - .25), (1, 0, 0), (0, 0, -1)):
        railing([(-HALF, 0, 0), (HALF, 0, 0)], 1.2, 3, 1.8, OLD, .032, 7, .05)
    pick = np.random.default_rng(8)
    y = TOP + 1.
    for x, w, h, m in ((-34, 6., 5.6, GREY), (-22, 3., 2.6, 'container_blue'), (-18.6, 3., 2.6, 'paint_red'), (14, 5., 7.2, 'tin'), (24, 3., 5.2, 'olive'), (33.5, 3.4, 9., 'rust')):
        if m == 'rust':
            with On((x, y, -5.), (1, 0, 0), (0, 0, -1)):
                turned_shaft((0, 0), [(w, 0), (w, 3.), (w + .1, 3.05), (w + .1, 3.3), (w, 3.35), (w, h - 1), (w * .6, h), (.4, h + .3)], 32, m, crease=40)
            continue
        box((x, y + h / 2, -5.), (w, h / 2, 2.4), m, chamfer=.05)
        for u in np.arange(x - w + .3, x + w, .55):
            box((u, y + h / 2, -2.58), (.10, h / 2 - .2, .05), m, chamfer=.015)
    for x, h in ((-10.5, 15.), (39., 12.)):
        with On((x, y, -3.), (1, 0, 0), (0, 0, -1)):
            lattice((0, 0, 0), (0, 0, h), 1.8, 1.8, 8, .11, .055, GREY, end=(.9, .9))
            box((0, .4, h + .2), (1.6, .5, .12), DARK, chamfer=.02)
    for x in (-32., -7.2, 6., 28.):                                            # booms with hanging hooks
        tube([(x, y, -.5), (x, y + 4.2, -.5)], .16, OLD, 10)
        beam((x, y + 4.1, -1.2), (x, y + 4.6, 6.2), .18, .26, OLD, up=(0, 1, 0), kind='I')
        tube([(x, y + 4.4, 5.9), (x, y - pick.uniform(5, 12), 5.9)], .022, 'steel', 5)


def housing():
    """The cast collar the clamp comes out of, sunk in a frame of plates painted for danger."""
    y = CLAMP[2]
    with On((0, y, 0)):
        n = 3.3
        for a, b, along_ in ((-n, n, 'h'), (-n, n, 'v')):
            for s in (-1, 1):
                if along_ == 'h':
                    box((0, s * (n + .22), .22), (n + .5, .28, .30), DARK, chamfer=.03)
                    with On((0, 0, .523)):
                        hazard(-n - .42, n + .42, s * (n + .22) - .22, s * (n + .22) + .22, 0, .30)
                else:
                    box((s * (n + .22), 0, .22), (.28, n + .0, .30), DARK, chamfer=.03)
                    with On((0, 0, .523)):
                        hazard(s * (n + .22) - .22, s * (n + .22) + .22, -n + .08, n - .08, 0, .30)
        # the niche behind
        wall_ = -1.6
        for s in (-1, 1):
            skin([[(s * n, v, w) for v in np.linspace(-n, n, 7)] for w in (0, wall_)], 'rust_dark', toward=(0, 0, wall_ / 2), around=False)
            skin([[(v, s * n, w) for v in np.linspace(-n, n, 7)] for w in (0, wall_)], 'rust_dark', toward=(0, 0, wall_ / 2), around=False)
        skin([[(u, v, wall_) for u in np.linspace(-n, n, 9)] for v in np.linspace(-n, n, 9)], 'rust_dark', toward=(0, 0, 9), around=False)
        for s in (-1, 1):
            for t in (-2.1, 2.1):
                beam((t, -n, wall_ + .15), (t, n, wall_ + .15), .22, .30, GREY, up=(0, 0, 1), kind='I') if s > 0 else beam((-n, t, wall_ + .15), (n, t, wall_ + .15), .22, .30, GREY, up=(0, 0, 1), kind='I')
        with On((0, 0, wall_)):
            turned_shaft((0, 0), [(1.95, 0), (1.95, .30), (1.80, .42), (1.32, .55), (1.22, .70), (1.22, 1.50), (1.30, 1.58), (1.30, 1.92), (1.24, 2.0), (.86, 2.02), (.80, 1.95), (.80, 1.2)], 56, GREY, end=False, crease=35)
            for k in range(20):
                t = 2 * math.pi * k / 20
                bolt((1.87 * math.cos(t), 1.87 * math.sin(t)), .06, .05, 'steel', 6, .30)
            for k in range(16):
                t = 2 * math.pi * (k + .5) / 16
                bolt((1.08 * math.cos(t), 1.08 * math.sin(t)), .040, .035, 'steel', 6, 2.0)
            for k in range(6):                                                # webs of the casting
                t = 2 * math.pi * k / 6 + .26
                d = np.array([math.cos(t), math.sin(t)])
                e = np.array([-d[1], d[0]]) * .06
                p = [(*(d * r + e * s), z) for s in (-1, 1) for r, z in ((1.2, .45), (1.86, .33), (1.72, .52), (1.24, 1.42))]
                put(p, [(0, 1, 2, 3), (4, 5, 6, 7), (1, 2, 6, 5), (2, 3, 7, 6)], GREY, away=(*(d * 1.45), .6), crease=20)
        for i, (a, b) in enumerate((((-2.6, 2.6), (-.95, .95)), ((2.6, 2.6), (.95, .95)), ((-2.6, -2.6), (-.95, -.95)), ((2.6, -2.6), (.95, -.95)))):       # pressure lines
            for k in (0, 1):
                off = np.array([.16 * k, 0])
                pipe([(*(np.array(a) + off), wall_), (*(np.array(a) + off), -.55), (*(np.array(b) * 1.18 + off * .6), -.55), (*(np.array(b) * 1.0 + off * .6), -.30)], .045, 'rubber' if k else 'copper_worn', 10, .3)
            ring_on((*a, -1.0), (0, 0, 1), .05, .09, .14, 'steel', 12)


HEAD = On((0, CLAMP[2], 1.30))                                                # the clamp's own middle, a little before the collar
R_HINGE, Z_HINGE = 1.50, .30


def clamp():
    """Ram and head: a cast drum with a rubber seat, lugs for three teeth and the cylinders that drive them."""
    with WALL, HEAD:
        turned_shaft((0, 0), [(.78, -6.0), (.78, -.95)], 48, 'gun_chrome', start=True, end=False)
        turned_shaft((0, 0), [(.78, -.95), (.92, -.92), (.96, -.80), (.96, -.66), (1.12, -.62), (1.30, -.50), (1.62, -.36), (1.70, -.28), (1.70, .02), (1.64, .10), (1.42, .12), (1.36, .08), (1.30, .02), (1.02, -.02), (1.00, -.14)], 72, DARK, end=False, crease=30)
        turned_shaft((0, 0), [(1.28, .00), (1.28, .10), (1.22, .15), (1.08, .15), (1.02, .10), (1.02, -.02)], 64, 'rubber', end=False, crease=50)
        turned_shaft((0, 0), [(1.00, -.14), (.62, -.16), (.58, -.10), (.40, -.10), (.36, -.06), (.02, -.05)], 48, 'steel_rusty', crease=30)
        for k in range(24):
            t = 2 * math.pi * (k + .5) / 24
            if min(abs((t - q + math.pi) % (2 * math.pi) - math.pi) for q in TEETH) > .22:
                bolt((1.53 * math.cos(t), 1.53 * math.sin(t)), .050, .045, 'steel', 6, .115)
        for k in range(12):
            t = 2 * math.pi * k / 12
            bolt((.80 * math.cos(t), .80 * math.sin(t)), .040, .035, 'steel', 6, -.15)
        for k in range(30):                                                   # stripes round the rim
            a = np.linspace(2 * math.pi * k / 30, 2 * math.pi * (k + 1) / 30, 5)
            skin([np.c_[1.704 * np.cos(a + q), 1.704 * np.sin(a + q), np.full(5, z)] for q, z in ((0, -.26), (.10, .01))], YELLOW if k % 2 else 'ad_black', away=(0, 0, -.12), around=False)
        for q in TEETH:
            with On((0, 0, 0), (math.sin(q), -math.cos(q), 0), (math.cos(q), math.sin(q), 0)):          # up: away from the axis; along: the hinge
                for s in (-1, 1):                                             # lugs
                    r = .27
                    arc = [(R_HINGE + r * math.cos(t), Z_HINGE + r * math.sin(t)) for t in np.linspace(-.5, math.pi + .5, 14)]
                    loop = [(1.18, -.02), (1.66, -.10)] + arc
                    solid(loop, s * .37, .085, DARK)
                    with On((s * .457, R_HINGE, Z_HINGE), (0, 1, 0), (0, 0, 1) if s > 0 else (0, 0, -1)):
                        turned_shaft((0, 0), [(.155, 0), (.155, .035), (.13, .05), (.05, .05)], 20, 'steel')
                tube([(-.46, R_HINGE, Z_HINGE), (.46, R_HINGE, Z_HINGE)], .115, 'gun_chrome', 18)
                # the cylinder behind it
                a, b = np.array([0, 1.13, -.86]), np.array([0, 1.86, -.26])
                way = (b - a) / np.linalg.norm(b - a)
                tube([a - way * .55, a - way * .5, b], [.15, .19, .19], YELLOW, 20)
                tube([b - way * .02, b + way * .07], .215, DARK, 20)
                tube([b, b + way * .20], .10, 'gun_chrome', 16)
                box(b + way * .22, (.17, .11, .11), DARK, chamfer=.02)
                box((0, 1.55, -.58), (.30, .10, .22), DARK, chamfer=.02)
                pipe([a + way * .1 + (.18, .04, 0), a + way * .1 + (.32, .10, 0), (.32, 1.02, -1.0), (.12, .80, -1.05)], .032, 'rubber', 9, .10)


TEETH = [math.pi / 2 + 2 * math.pi * k / 3 for k in range(3)]


def solid(loop, middle, half, material, edge=.022, wide=lambda p: 1.):
    """A thick plate cut along a loop that lies across the frame's x; wide lets it grow thinner to one end."""
    p = np.asarray(loop, float)
    x, y = p[:, 0], p[:, 1]
    turn = float((x * np.roll(y, -1) - np.roll(x, -1) * y).sum())
    inner = inset(p if turn > 0 else p[::-1], edge)
    inner = inner if turn > 0 else inner[::-1]
    w = np.array([wide(q) for q in p])
    rings = [np.c_[middle + s * half * w, q] for s, q in ((-1, inner), (-(1 - edge / half), p), (1 - edge / half, p), (1, inner))]
    loft(rings, material, True, True, crease=32)


def tooth(q):
    """One claw, open: it stands out from the hinge along the clamp's axis and hooks inward at its end."""
    with WALL, HEAD, On((0, 0, 0), (math.sin(q), -math.cos(q), 0), (math.cos(q), math.sin(q), 0)):
        r, z = R_HINGE, Z_HINGE
        back = curve([(r + .30, z - .02), (r + .36, z + .32), (r + .36, z + .78), (r + .22, z + 1.24), (r - .10, z + 1.56), (r - .52, z + 1.74)], .10)
        front = curve([(r - .60, z + 1.62), (r - .36, z + 1.36), (r - .16, z + 1.04), (r - .10, z + .62), (r - .20, z + .28), (r - .26, z + .04)], .10)
        heel = [(r - .22, z - .14), (r - .06, z - .25), (r + .14, z - .23), (r + .27, z - .14)]
        thin = lambda p: 1. if p[1] < z + .7 else 1 - .50 * min(1, (p[1] - z - .7) / 1.0)
        solid(np.r_[back, front, heel], 0, .27, YELLOW, .035, thin)
        # a worn steel shoe over the hook, ribs, a pin's boss
        tip_back, tip_front = back[len(back) * 2 // 3:], front[:len(front) // 3]
        out_ = np.r_[tip_back + (np.array([.012, .026])), [tip_front[0] + (-.05, .05)], tip_front + (-.012, -.012)]
        solid(out_, 0, .295, 'gun_steel', .03, thin)
        for k in range(4):                                                    # the shoe's own teeth
            c = tip_front[min(k * max(1, len(tip_front) // 4), len(tip_front) - 1)]
            w = .25 * thin(c)
            tube([(-w, c[0] - .018, c[1] - .012), (w, c[0] - .018, c[1] - .012)], .030, 'gun_steel', 8)
        for s in (-1, 1):
            tube([(s * .24, r, z), (s * .30, r, z)], .20, DARK, 24)
            rib = np.array([(r + .22, z + .20), (r + .25, z + .74), (r + .12, z + 1.10), (r + .02, z + 1.06), (r + .02, z + .66), (r + .05, z + .22)])
            solid(rib, s * .262, .022, DARK, .008)
            for a, b in ((.13, .36), (.14, .66), (.09, .94)):
                with On((s * .283, r + a, z + b), (0, 1, 0), (0, 0, 1) if s > 0 else (0, 0, -1)):
                    bolt((0, 0), .035, .03, 'steel')


def catch():
    """What the teeth close behind: a mushroom of cast steel that sits on a ship's side. Drawn at rest where a closed clamp holds it."""
    with WALL, HEAD, On((0, 0, .17)):
        turned_shaft((0, 0), [(.02, .0), (.86, .0), (.96, .05), (.99, .12), (.99, .30), (.93, .38), (.62, .46), (.52, .58), (.50, 1.72), (.62, 1.86), (1.15, 1.94), (1.18, 1.98), (1.18, 2.08)], 56, 'steel_rusty', crease=35)
        for k in range(12):
            t = 2 * math.pi * k / 12
            with On((1.02 * math.cos(t), 1.02 * math.sin(t), 1.92), (1, 0, 0), (0, -1, 0)):
                bolt((0, 0), .045, .05, 'steel')
        skin([np.c_[q * np.cos(np.linspace(0, 2 * np.pi, 40, endpoint=False)), q * np.sin(np.linspace(0, 2 * np.pi, 40, endpoint=False)), np.full(40, -.002)] for q in (.55, .75)], YELLOW, toward=(0, 0, -9))


LIGHTS = [(-33., 12.4, 2.05), (-15., 12.4, 2.05), (12., 12.4, 2.05), (30., 12.4, 2.05), (-24., 25., 4.2), (0., 25., 4.2), (21., 25., 4.2)]


def light_frame(x, y, z):
    """Each stands on its fork; its own +Z is the way it shines, at rest out to the ship and down."""
    aim = np.array([-.10 * x / 10, -.60 if y < 20 else -1.0, 1.])
    aim /= np.linalg.norm(aim)
    along_ = np.cross((0, 1., 0), aim)
    return On((x, y + 1.95, z + .1), along_, np.cross(aim, along_))


# The portals: which kind, and how far out from the wall each has its back. The first stays behind the ship's side.
GANTRIES = [('drum', -.95), ('broken', .90), ('drum', .90), ('hoist', 1.75), ('broken', 2.40), ('hoist', 2.40), ('broken', 2.40)]
LAMP_UP = 9.75                                                                # how high the lamp hangs over the portal's feet


def light_stand(i, x, y, z):
    """The brackets under a portal and the fork that hangs the lamp from its beam."""
    f = light_frame(x, y, z)
    side_ = f.turn[:, 0] * (1, 0, 1)
    side_ /= np.linalg.norm(side_)
    back = GANTRIES[i][1]
    dock_gantry.hanger(f.origin, side_, (back, back + dock_gantry.DEEP))
    with On((x, f.origin[1] - LAMP_UP, 0)):
        dock_gantry.corbels(back + dock_gantry.DEEP)


def gantries():
    """One of each kind is built where it first stands; the others are the same mesh at another place."""
    built = {}
    for i, (q, (kind, back)) in enumerate(zip(LIGHTS, GANTRIES)):
        at = np.array([q[0], light_frame(*q).origin[1] - LAMP_UP, back])
        name = f'gantry_{i + 1}'
        if kind in built:
            AGAIN.append((name, built[kind], at @ WALL.turn.T))
            continue
        built[kind] = name
        with WALL, On(at):
            dock_gantry.portal(kind, i)
        keep(name, at @ WALL.turn.T)


AGAIN = []


def again():
    for name, like, at in AGAIN:
        thing = bpy.data.objects.new(name, bpy.data.objects[like].data)
        thing.location = at
        bpy.context.collection.objects.link(thing)


def light_drum(x, y, z):
    with WALL, light_frame(x, y, z):
        turned_shaft((0, 0), [(.10, -.60), (.26, -.56), (.42, -.42), (.50, -.24), (.52, .0), (.52, .34), (.56, .36), (.56, .46), (.52, .48), (.485, .47), (.485, .40)], 40, 'gun_grey', start=True, end=False, crease=35)
        for zz in (-.30, -.20, -.10):
            r = float(np.interp(zz, [-.42, -.24, 0], [.42, .50, .52]))
            turned_shaft((0, 0), [(r, zz - .02), (r + .05, zz - .015), (r + .05, zz + .015), (r, zz + .02)], 32, 'gun_grey', end=False)
        for k in range(-2, 3):
            h = math.sqrt(.49 ** 2 - (k * .16) ** 2)
            box((k * .16, 0, .455), (.006, h, .022), DARK, chamfer=.002)
        turned_shaft((0, 0), [(.487, .400), (.36, .425), (.20, .437), (.004, .442)], 40, 'lamp_glow', crease=80)
        pipe([(-.12, .0, -.58), (-.12, .0, -.70), (.12, .0, -.70), (.12, 0, -.58)], .018, 'steel', 8, .04)


def ends():
    """Round legs close the wall on both sides."""
    for x in (-HALF, HALF):
        c = (x, 5.2)
        a = np.linspace(0, 2 * np.pi, 49)
        zs = np.r_[np.linspace(LOW, TOP - .2, 24)]
        p = np.array([[(c[0] + 5.4 * math.cos(q), c[1] + 5.4 * math.sin(q), z) for q in a] for z in zs])
        uv = np.array([[(q * 5.4 / 24. * (24 / 33.93) * 1.414, (z - LOW) / 30.) for q in a] for z in zs])
        net(p, uv, 'dock_wall', away=(*c, 9))
        for z in (1.6, 8., 15.):
            turned_shaft(c, [(5.38, z - .3), (5.62, z - .28), (5.62, z + .28), (5.38, z + .3)], 48, DARK, end=False, crease=30)


def weather(corners, n, kind, shade, worn, light):
    """Rain washes dirt down all that is not painted by hand; the sea keeps the foot dark."""
    x, y, z = corners[..., 0], corners[..., 1], corners[..., 2]
    upright = np.clip(1 - np.abs(n[..., 2]) * 1.4, 0, 1)
    streak = noise3(np.stack([x * 1., y * 1., z * .14], -1), .5) * .6 + noise3(np.stack([x, y, z * .2], -1) + 50, .2) * .5
    drawn = ~np.isin(kind, ['dock_wall', 'gantry_ochre'])[:, None]
    shade = np.where(drawn, shade * (1 - .42 * upright * np.clip(streak * 1.6, 0, 1)) * (1 - .45 * np.exp(-((z - .3) / 1.3) ** 2)), shade)
    return shade, np.minimum(worn, .22 + .5 * np.clip(noise3(corners, .35) + .1, 0, 1))


def main_():
    wall()
    ends()
    with WALL:
        for i, q in enumerate(LIGHTS):
            light_stand(i, *q)
    keep('dock')
    centre = np.array([0., -1.30, CLAMP[2]])
    clamp()
    keep('clamp', centre)
    for k, q in enumerate(TEETH):
        tooth(q)
        d = np.array([math.cos(q), 0, math.sin(q)])
        at = centre + d * R_HINGE + (0, -Z_HINGE, 0)
        name = f'tooth_{k + 1}'
        frame = On(at)                                                        # its own X is the hinge, its own +Y points from the clamp's axis, its own +Z out to the ship
        frame.turn = np.stack([np.cross((0, 1., 0), d), (0, 1., 0), d], 1)
        FRAMES[name], PARENTS[name] = frame, 'clamp'
        keep(name, at)
    catch()
    keep('catch', centre + (0, -.17, 0))
    for i, q in enumerate(LIGHTS):
        light_drum(*q)
        f = light_frame(*q)
        at = f.origin @ WALL.turn.T
        frame = On(at)
        aim, side_ = WALL.turn @ f.turn[:, 2], WALL.turn @ f.turn[:, 0]
        frame.turn = np.stack([side_, -aim, np.cross(side_, -aim)], 1)
        FRAMES[f'lamp_{i + 1}'] = frame
        keep(f'lamp_{i + 1}', at, tint=lambda p: np.broadcast_to(np.array([1., .95, .84]), p.shape))
    gantries()
    NODES[0]['tint'] = lambda p: np.broadcast_to(np.array([1., .74, .40]), p.shape)
    finish(TITLE, 3., .06, weather, 20, after=again)
    if 'posed' in ARGUMENTS:
        for k in range(3):
            thing = bpy.data.objects[f'tooth_{k + 1}']
            thing.rotation_mode = 'XYZ'
            thing.matrix_basis = thing.matrix_basis @ Matrix.Rotation(math.radians(-28 if 'open' in ARGUMENTS else CLOSED), 4, 'X')
    GLOWS.update({'lamp_glow': ((1., .85, .6), 5.), 'lamp_glow.red': ((1., .06, .03), 9.)})
    spots = []
    for q in LIGHTS:
        f = light_frame(*q)
        spots.append((f.origin + f.turn[:, 2] * .6, f.origin + f.turn[:, 2] * 20, 9000, (1., .94, .82), 34))
    spots += [((-14, 1.6, 17), (-9, 9, 0), 26000, (1., .94, .84), 30), ((20, 2, 19), (8, 8, 0), 22000, (1., .94, .84), 28)]
    near = [((3.2, 7.4, 5.4), (0, 4.2, 1.6), 1500, (1., .93, .82), 70), ((-4.5, 3.6, 5.8), (0, 4.2, 1.4), 700, (.7, .8, 1.), 70)]
    photograph(TITLE, {
        'film': ((30, 6.5, 78), (-3, 14, 4), 46, HD, 'night'), 'g4': ((21, 9, 14), (30.5, 12, 1.5), 60, HD, 'day'), 'g7': ((12, 21, 22), (21, 25, 3), 50, HD, 'day'), 'g2': ((-3, 9, 15), (-15, 11, 1.5), 55, HD, 'day'), 'gnight': ((10, 20, 20), (20, 25.5, 3), 56, HD, 'night'),
        'low': ((6, 1.8, 40), (-1, 12.5, 0), 48, HD, 'night'), 'lowleft': ((-26, 2.4, 24), (-6, 9, 0), 52, HD, 'night'), 'day': ((14, 6, 46), (0, 11, 0), 46, HD, 'day'),
        'clamp': ((3.4, 5.1, 6.3), (.0, 4.2, 1.8), 42, HD, 'night'), 'clampfront': ((-1.2, 4.0, 8.4), (0, 4.2, 1.2), 40, HD, 'night'), 'side': ((6.4, 5.2, 3.6), (0, 4.2, 1.9), 40, HD, 'day'),
        'booth': ((5, 9, 13), (0, 14, 2), 46, HD, 'night'), 'up': ((3, 1.2, 9), (-2, 15, 1), 62, HD, 'night'), 'end': ((-58, 10, 34), (-34, 10, 0), 46, HD, 'day'),
    }, spots=spots + near)


CLOSED = 13.                                                                  # where the teeth lie against the catch; at -28 they let it pass
main_()
