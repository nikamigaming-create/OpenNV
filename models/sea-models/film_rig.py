"""Builds the oil rig of the Enclave as it stands in the sea: four legs, three decks, the derrick, cranes, the flare, the
place where aircraft land, and the arm that swings out over a ship.

    blender -b --python film_rig.py -- [final] [renders [names]]

The waterline lies at height 0, the middle of the rig over the origin, the side where ships are taken in looks to +Z.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sea_kit import *                                                         # noqa: E402,F403

TITLE = 'film_rig'
COLOURS.update({'lamp_glow': (1., 1., 1.), 'lamp_glow.red': (.8, .03, .02), 'glass_dark': (.016, .022, .024)})
DARK, RUSTY, GREY, OLD = 'steel_dark', 'gun_rust', 'lorry_grey', 'rust_brown'
LEGS = [(x, y) for x in (-31., 31.) for y in (-22., 22.)]
CELLAR, MAIN, TOP = 23., 34., 45.                                             # the three decks
HALF = {CELLAR: (41., 31.), MAIN: (44., 33.), TOP: (40., 30.)}
LEVEL[0] = 2
LAMPS = []


def lump(centre, half, material, turn=0.):
    box(centre, half, material, turned(z=turn) if turn else None)


def shell(x0, x1, y0, y1, z0, z1, material, roof=None, each=4., ribs=0.):
    """A housing whose walls are nets, so that water and soot can streak them; ribs stand out of them so far apart."""
    c = ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
    cut = lambda a, b: np.linspace(a, b, max(2, int(round((b - a) / each)) + 1))
    xs, ys, zs = cut(x0, x1), cut(y0, y1), cut(z0, z1)
    for y, s in ((y0, -1), (y1, 1)):
        skin([[(x, y, z) for x in xs] for z in zs], material, toward=(c[0], y + s * 900, c[2]), around=False)
    for x, s in ((x0, -1), (x1, 1)):
        skin([[(x, y, z) for y in ys] for z in zs], material, toward=(x + s * 900, c[1], c[2]), around=False)
    skin([[(x, y, z1) for x in xs] for y in ys], roof or material, toward=(*c[:2], 900), around=False)
    skin([[(x, y, z0) for x in xs] for y in ys], DARK, toward=(*c[:2], -900), around=False)
    if ribs:
        for x in np.arange(x0 + ribs / 2, x1, ribs):
            for y in (y0, y1):
                lump((x, y, c[2]), (.10, .12, (z1 - z0) / 2), material)
        for y in np.arange(y0 + ribs / 2, y1, ribs):
            for x in (x0, x1):
                lump((x, y, c[2]), (.12, .10, (z1 - z0) / 2), material)
    for y in (y0, y1):
        lump((c[0], y, z1), ((x1 - x0) / 2 + .15, .16, .16), DARK)
    for x in (x0, x1):
        lump((x, c[1], z1), (.16, (y1 - y0) / 2 + .15, .16), DARK)


def legs():
    for x, y in LEGS:
        zs = [-22, -14, -7, -2.5, 0, 1.5, 4.5, 8, 13, 18, CELLAR - 2.2]
        r = 5.4
        turned_shaft((x, y), [(r, z) for z in zs[:6]], 40, 'rust_dark', crease=60, start=True, end=False)
        turned_shaft((x, y), [(r, z) for z in zs[5:8]], 40, 'yellow_faded', crease=60, end=False)
        turned_shaft((x, y), [(r, z) for z in zs[7:]], 40, GREY, crease=60, end=False)
        turned_shaft((x, y), [(r, CELLAR - 2.4), (r + 1.8, CELLAR - .6), (r + 1.8, CELLAR + .1)], 40, DARK, crease=30, end=False)
        for z in (-7, 1.5, 8, 13, 18):                                        # hoops, and a gallery round every leg
            turned_shaft((x, y), [(r - .02, z - .3), (r + .28, z - .28), (r + .28, z + .28), (r - .02, z + .3)], 40, DARK, crease=30, end=False)
        a = np.linspace(0, 2 * np.pi, 33)
        turned_shaft((x, y), [(r, 9.8), (r + 1.7, 9.85), (r + 1.7, 10.05), (r, 10.1)], 32, DARK, crease=30, end=False)
        railing([(x + (r + 1.6) * math.cos(q), y + (r + 1.6) * math.sin(q), 10.05) for q in a], 1.15, 2, 2.4, RUSTY, .045)
        s = -1 if y < 0 else 1
        for k in (-1.1, 0, 1.2):                                              # risers that climb the leg
            tube([(x + k, y + s * (r + .45), -20), (x + k, y + s * (r + .45), CELLAR)], .28 if k else .4, 'rust' if k > 0 else RUSTY, 10)
        ladder((x + math.copysign(r + .4, -x), y, .5), (x + math.copysign(r + .4, -x), y, CELLAR), (math.copysign(1., -x), 0, 0), RUSTY, .7, .5, .04)
        for q in np.linspace(0, 2 * np.pi, 10, endpoint=False):               # fenders of old tyres hang from chains
            c, t = math.cos(q), math.sin(q)
            if c * x + t * y > 12:
                tube([(x + (r + .3) * c, y + (r + .3) * t, 2.0), (x + (r + .3) * c, y + (r + .3) * t, 5.8)], .06, DARK, 4)
                ring_ = [(x + (r + .5) * c - t * 1.05 * math.cos(w), y + (r + .5) * t + c * 1.05 * math.cos(w), 1.3 + 1.05 * math.sin(w)) for w in np.linspace(0, 2 * np.pi, 14, endpoint=False)]
                tube(ring_, .34, 'rubber', 7, closed=True)


def braces():
    """Tubes between the legs, in crosses, with a level ring of them over the water and one under it."""
    for (a, b) in ((0, 1), (2, 3), (0, 2), (1, 3)):
        p, q = np.array(LEGS[a]), np.array(LEGS[b])
        d = (q - p) / np.linalg.norm(q - p)
        p, q = p + d * 5.1, q - d * 5.1
        for z, r in ((3.6, 1.15), (-15., 1.5)):
            tube([(*p, z), (*(p + (q - p) * .5), z), (*q, z)], r, 'rust_dark' if z < 4 else GREY, 18)
        for lo, hi in ((4.2, CELLAR - 2.6),):
            for s, e in (((*p, lo), (*q, hi)), ((*q, lo), (*p, hi))):
                s, e = np.array(s), np.array(e)
                tube([s + (e - s) * t for t in (0, .25, .5, .75, 1)], .95, GREY, 16)
                for t in (.02, .98):
                    way = (e - s) / np.linalg.norm(e - s)
                    tube([s + (e - s) * t - way * .8, s + (e - s) * t + way * .8], 1.3, DARK, 16)
        m = np.array([*(p + q) / 2, (4.2 + CELLAR - 2.6) / 2])
        turned_shaft((0, 0), [(1.7, -1.7), (1.9, 0), (1.7, 1.7)], 18, DARK, start=True)
        k = PARTS.pop()
        PARTS.append((k[0] + m, *k[1:]))
    for a, b in ((0, 3), (1, 2)):
        tube([(*np.array(LEGS[a]) * .86, 3.6), (0, 0, 3.6), (*np.array(LEGS[b]) * .86, 3.6)], .8, 'rust_dark', 14)
    # the well's pipes between the legs
    for i, (x, y) in enumerate((-9 + 4.5 * i, -3 + 6 * j) for i in range(4) for j in range(2)):
        tube([(x, y, -22), (x, y, CELLAR)], .55, 'rust' if i % 3 else RUSTY, 12)
        turned_shaft((x, y), [(.55, 12.), (.95, 12.02), (.95, 12.6), (.55, 12.62)], 12, DARK, end=False)
    lump((-2.2, 0, 12.3), (9.5, 5., .22), DARK)
    railing([(-11.7, -5, 12.5), (7.3, -5, 12.5), (7.3, 5, 12.5), (-11.7, 5, 12.5), (-11.7, -5, 12.5)], 1.1, 2, 2.5, RUSTY, .045)


def decks():
    for z, (w, d) in HALF.items():
        deep = 2.0 if z == CELLAR else 1.1
        xs, ys = np.linspace(-w, w, 21), np.linspace(-d, d, 15)
        skin([[(x, y, z) for x in xs] for y in ys], OLD if z != TOP else 'rust_dark', toward=(0, 0, 900), around=False)
        skin([[(x, y, z - .25) for x in xs] for y in ys], DARK, toward=(0, 0, -900), around=False)
        for y in (-d, d):
            beam((-w, y, z - deep / 2), (w, y, z - deep / 2), .7, deep, GREY, kind='C' if y > 0 else 'box')
        for x in (-w, w):
            beam((x, -d, z - deep / 2), (x, d, z - deep / 2), .7, deep, GREY, kind='box')
        for y in np.linspace(-d, d, 9)[1:-1]:                                 # what carries them, seen from below
            beam((-w, y, z - .25 - deep * .4), (w, y, z - .25 - deep * .4), .45, deep * .8, DARK)
        for x in np.linspace(-w, w, 9)[1:-1]:
            beam((x, -d, z - .25 - deep * .3), (x, d, z - .25 - deep * .3), .4, deep * .6, DARK)
        # her rail, broken where things are landed
        run_ = [(-w + .4, -d + .4, z), (w - .4, -d + .4, z), (w - .4, d - .4, z), (-w + .4, d - .4, z), (-w + .4, -d + .4, z)]
        railing(run_, 1.3, 3, 2.6, RUSTY, .05, int(z), .05)
    # posts and crosses between the decks, left open enough to see the sky through
    for low, high in ((CELLAR, MAIN), (MAIN, TOP)):
        w, d = min(HALF[low][0], HALF[high][0]) - .8, min(HALF[low][1], HALF[high][1]) - .8
        xs = np.linspace(-w, w, 8)
        for s in (-1, 1):
            for i, x in enumerate(xs):
                beam((x, s * d, low), (x, s * d, high - 1.), .75, .75, GREY, up=(0, 1, 0), kind='box')
                if i < 7:
                    a, b = ((x, s * d, low + .5), (xs[i + 1], s * d, high - 1.4))
                    if i % 2:
                        a, b = (xs[i + 1], s * d, low + .5), (x, s * d, high - 1.4)
                    beam(a, b, .5, .5, GREY, up=(0, 1, 0), kind='box')
            for i, y in enumerate(np.linspace(-d, d, 6)):
                if 0 < i < 5:
                    beam((s * w, y, low), (s * w, y, high - 1.), .75, .75, GREY, up=(1, 0, 0), kind='box')
                if i < 5:
                    y1 = y + 2 * d / 5
                    a, b = ((s * w, y, low + .5), (s * w, y1, high - 1.4)) if i % 2 else ((s * w, y1, low + .5), (s * w, y, high - 1.4))
                    beam(a, b, .5, .5, GREY, up=(1, 0, 0), kind='box')


def between():
    """What stands on the two lower decks: tanks, pumps, housings, pipes along the edge."""
    pick = np.random.default_rng(3)
    for z in (CELLAR, MAIN):
        shell(-16, 13, -17, 16, z, z + 9.6, GREY if z == MAIN else OLD, each=3.2, ribs=3.2)
        for x in (-34, -27.5):
            for y in (-19, -8, 3, 14):
                turned_shaft((x, y), [(2.6, z), (2.6, z + 1), (2.7, z + 1.05), (2.7, z + 1.3), (2.6, z + 1.35), (2.6, z + 4.2), (2.7, z + 4.25), (2.7, z + 4.5), (2.6, z + 4.55), (2.6, z + 6.8), (1.7, z + 7.7), (.3, z + 8.1)], 24, ('tin', 'rust', 'gun_plate')[pick.integers(3)], crease=40)
                pipe([(x + 2.4, y, z + 2), (x + 3.2, y, z + 2), (x + 3.2, y, z + 8.6), (-16, y, z + 8.6)], .22, 'rust', 8, .5, 3)
        for y in (-21, -10.5, 6, 17):
            m = ('container_blue', 'paint_red', OLD, 'olive', RUSTY, 'yellow_faded')[pick.integers(6)]
            for k in range(1 + int(pick.integers(3))):
                shell(18 + pick.uniform(0, 2), 30.5 + pick.uniform(0, 2), y - 1.4, y + 1.4, z + .15 + 2.85 * k, z + 2.9 + 2.85 * k, m if k % 2 == 0 else 'rust', each=3.1, ribs=1.0)
        for i, r in enumerate((.34, .26, .42, .2)):                           # long lines under the deck above, round the front
            q = z + 9.0 - i * .1
            y = -HALF[z][1] + 2.4 + i * 1.05
            pipe([(-39, 24, q), (-39 + i, y, q), (39 - i, y, q), (39 - i, 24, q)], r, ('rust', 'paint_red', 'tin', 'copper_worn')[i], 10, 1.4, 5)
    for i, x in enumerate((-20, -6, 8, 22)):                                  # drains and discharges that hang below
        tube([(x, -30 + i, CELLAR - 1), (x, -30 + i, 14 - 2 * i)], .45, 'rust', 12)


def derrick():
    x, y, z = -9., 2., TOP
    lump((x, y, z + 2.4), (10.5, 10.5, .5), DARK)
    for i in (-1, 1):
        for j in (-1, 1):
            beam((x + i * 9.4, y + j * 9.4, z), (x + i * 9.4, y + j * 9.4, z + 2), 1.5, 1.5, GREY, up=(0, 1, 0), kind='box')
    railing([(x + a * 10.3, y + b * 10.3, z + 2.9) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1))], 1.2, 2, 2.6, RUSTY, .05)
    foot, head = z + 2.9, z + 56.
    size = lambda t: (15.5 * (1 - t) ** 1.12 + 3.9, 15.5 * (1 - t) ** 1.12 + 3.9)
    bays = 11
    ts = 1 - (1 - np.linspace(0, 1, bays + 1)) ** .92
    corner = lambda t, i: np.array([x + size(t)[0] / 2 * (-1, 1, 1, -1)[i], y + size(t)[1] / 2 * (-1, -1, 1, 1)[i], foot + (head - foot) * t])
    for i in range(4):
        tube([corner(t, i) for t in ts], .52, GREY, 8)
    for k, (s, t) in enumerate(zip(ts[:-1], ts[1:])):
        for i in range(4):
            j = (i + 1) % 4
            tube([corner(t, i), corner(t, j)], .27, GREY, 6)
            if k == 0 and i == 0:
                continue                                                      # the way in, where pipes are drawn up
            tube([corner(s, i), corner(t, j)], .25, GREY, 6)
            tube([corner(s, j), corner(t, i)], .25, GREY, 6)
    for t, w in ((.46, 1.6), (.74, 1.4), (1., 1.7)):                          # galleries, the lowest with the pipe rack's fingers
        q = size(t)[0] / 2 + w
        h = foot + (head - foot) * t
        for i, (a, b) in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0))):
            lump((x + a * (q - w / 2), y + b * (q - w / 2), h), (q if a == 0 else w / 2, q if b == 0 else w / 2, .12), DARK)
        railing([(x + a * q, y + b * q, h) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1))], 1.2, 2, 2.2, RUSTY, .06)
    for a in np.linspace(-3.6, 3.6, 7):                                       # pipe that stands in the tower
        for b in (3.0, 3.7, 4.4):
            tube([(x + a, y + b, foot), (x + a * .9, y + b + .4, foot + 26.5)], .16, 'rust', 5)
    # crown, block and hook
    lump((x, y, head + .8), (2.6, 2.6, .8), DARK)
    for a in (-1.1, 0, 1.1):
        mark = len(PARTS)
        turned_shaft((0, 0), [(1.3, -.16), (1.5, -.1), (1.5, .1), (1.3, .16)], 16, 'steel_rusty', start=True)
        p, *rest = PARTS.pop()
        PARTS.append((p[:, [2, 0, 1]] + (x + a, y, head + 2.3), *rest))
    for a in (-1, 1):
        beam((x + a * 1.8, y, head + 1.4), (x + a * 1.8, y, head + 4.4), .4, .5, GREY, up=(0, 1, 0), kind='box')
    beam((x - 1.8, y, head + 4.4), (x + 1.8, y, head + 4.4), .4, .5, GREY, kind='box')
    lump((x, y, foot + 23), (1.1, .7, 1.9), 'yellow_faded')
    tube([(x, y, foot + 21), (x, y, foot + 18.6), (x + .7, y, foot + 17.6), (x, y, foot + 16.9), (x - .7, y, foot + 17.4)], .24, DARK, 7)
    for a in (-.8, -.3, .3, .8):
        tube([(x + a, y, foot + 24.8), (x + a, y, head + 1)], .07, DARK, 4)
    ladder((x + 9.0, y - 7.0, foot), (x + 5.3, y - 4.8, foot + 24), (1, 0, 0), RUSTY, .8, .7, .05)
    tube([(x, y, head + 4.4), (x, y, head + 9.6)], .16, GREY, 6)              # to 110 m
    LAMPS.append(('warn_1', (x, y, head + 9.9), .55))
    LAMPS.append(('warn_2', (x + size(.46)[0] / 2 + 1.7, y - 6, foot + (head - foot) * .46 + 1.5), .4))


def house():
    """Where the garrison lives: five storeys at the right end, their windows in bands, with the landing deck on its shoulder."""
    x0, x1, y0, y1 = 14., 37., -14., 24.
    for k in range(5):
        z = TOP + 3.5 * k
        a = .0 if k < 3 else 3.5
        shell(x0 + a, x1, y0 + a, y1, z + .3, z + 3.35, 'gun_white' if False else 'tin', DARK, 3.6)
        lump(((x0 + a + x1) / 2, (y0 + a + y1) / 2, z + .1), ((x1 - x0 - a) / 2 + .7, (y1 - y0 - a) / 2 + .7, .16), DARK)
        for y, s in ((y0 + a, -1), (y1, 1)):
            with On(((x0 + a + x1) / 2, y, z), (-s, 0, 0), (0, 0, 1)):
                strip((x1 - x0 - a) / 2, k)
        for x, s in ((x0 + a, -1), (x1, 1)):
            with On((x, (y0 + a + y1) / 2, z), (0, s, 0), (0, 0, 1)):
                strip((y1 - y0 - a) / 2, k + 5)
        if k:
            railing([(q[0], q[1], z + .26) for q in ((x0 + a - .6, y0 + a - .6), (x1 + .6, y0 + a - .6), (x1 + .6, y1 + .6), (x0 + a - .6, y1 + .6), (x0 + a - .6, y0 + a - .6))], 1.1, 2, 2.5, RUSTY, .045)
    z = TOP + 17.5
    lump((24, 20, z + 1.6), (3.4, 3., 1.6), GREY)                             # the masts and dishes of their watch
    turned_shaft((24, 20), [(1.6, z + 3.2), (1.6, z + 4.4), (2.9, z + 5.1), (3.5, z + 6.4), (3.6, z + 7.6), (3.2, z + 9.1), (2.2, z + 10.4), (.8, z + 11.1), (.1, z + 11.25)], 28, 'ad_white', crease=70)
    lattice((33.5, 20.5, z), (33.5, 20.5, z + 22), 2., 2., 10, .17, .09, GREY, end=(.7, .7))
    LAMPS.append(('warn_3', (33.5, 20.5, z + 22.6), .42))
    for i, h in enumerate((8, 12.5, 17)):
        tube([(33.5 - 1.8, 20.5, z + h), (33.5 + 1.8, 20.5, z + h)], .07, DARK, 5)
    with On((31.6, 17.2, z + 4.6), (1, .3, 0), (.15, -.5, .9)):
        turned_shaft((0, 0), [(.3, -.5), (1.2, -.25), (2.1, .25), (2.7, .85), (2.72, .92), (2.1, .38), (1.2, -.10), (.2, -.3)], 26, 'gun_white', crease=70)
        tube([(0, 0, -.3), (0, 0, 1.5)], .08, DARK, 6)
    tube([(31.6, 17.4, z), (31.6, 17.4, z + 4.4)], .3, GREY, 10)


GLOW = []


def strip(half, seed):
    """A band of windows; behind some of them light still burns."""
    pick = np.random.default_rng(seed + 40)
    n = int(half * 2 / 2.3)
    for i in range(n):
        u = -half + (i + .5) * 2 * half / n
        put([(u - .75, 1.35, .05), (u + .75, 1.35, .05), (u + .75, 2.5, .05), (u - .75, 2.5, .05)], [(0, 1, 2, 3)], 'glass_dark' if pick.random() < .68 else 'lamp_glow', toward=(u, 2, 90))
        for v, h in ((1.27, .08), (2.58, .08)):
            put([(u - .9, v - h, .09), (u + .9, v - h, .09), (u + .9, v + h, .09), (u - .9, v + h, .09)], [(0, 1, 2, 3)], DARK, toward=(u, v, 90))


def helipad():
    """An eight-sided deck that stands far out over the sea on raking struts."""
    x, y, z, r = 38., -21., TOP + 13.5, 15.
    a = np.radians(np.arange(8) * 45 + 22.5)
    rim = np.c_[np.cos(a), np.sin(a)] * r + (x, y)
    loft([np.c_[(rim - (x, y)) * .985 + (x, y), np.full(8, z - .9)], np.c_[rim, np.full(8, z - .8)], np.c_[rim, np.full(8, z)]], DARK, True, True, crease=20)
    net_ = np.c_[np.cos(a), np.sin(a)] * (r + 1.9) + (x, y)                   # the net round it
    for i in range(8):
        j = (i + 1) % 8
        tube([(*net_[i], z + .45), (*net_[j], z + .45)], .10, RUSTY, 5)
        for t in np.linspace(0, 1, 5)[:-1]:
            p, q = rim[i] + (rim[j] - rim[i]) * t, net_[i] + (net_[j] - net_[i]) * t
            tube([(*p, z - .4), (*q, z + .45)], .08, RUSTY, 4)
        for t in (.33, .66):
            tube([(*(rim[i] + (net_[i] - rim[i]) * t), z - .4 + .85 * t), (*(rim[j] + (net_[j] - rim[j]) * t), z - .4 + .85 * t)], .035, DARK, 3)
    q = np.linspace(0, 2 * np.pi, 48, endpoint=False)
    with On((x, y, z), **FLOOR):
        sheet([np.c_[np.cos(q), np.sin(q)] * 9.6, np.c_[np.cos(q), np.sin(q)] * 8.9], .0, .015, 'yellow_faded')
        for u, v, w, h in ((-2.6, 0, .55, 4.), (2.6, 0, .55, 4.), (0, 0, 2.1, .55)):
            put([(u - w, v - h, .016), (u + w, v - h, .016), (u + w, v + h, .016), (u - w, v + h, .016)], [(0, 1, 2, 3)], 'ad_white', toward=(u, v, 90))
    for i in range(6):                                                        # beams beneath
        v = -11 + i * 4.4
        w = min(r * .9, math.sqrt(max(r * r * .85 - v * v, 1)))
        beam((x - w, y + v, z - 1.4), (x + w, y + v, z - 1.4), .5, 1., GREY)
    for p, q in (((38, -29.5, MAIN), (45.5, -31, z - 1.8)), ((38, -29.5, MAIN), (33, -32, z - 1.8)), ((39.6, -14, TOP), (48.5, -16, z - 1.8)), ((39.6, -29, MAIN), (49.5, -24, z - 1.8)),
                 ((39.2, -12, TOP), (39.2, -11, z - 1.8)), ((30, -16, TOP), (30, -16, z - 1.8)), ((30, -28.5, TOP), (30, -28.5, z - 1.8))):
        tube([p, q], .48, GREY, 12)
    beam((30, -16, z - 7), (30, -28.5, z - 7), .4, .4, GREY, kind='box')
    beam((30, -16, TOP + .5), (30, -28.5, z - 2), .35, .35, GREY, kind='box')
    stairs((27.5, -13.4, TOP + 7.2), (27.5, -20.6, z), 1.2, RUSTY)
    for i in range(8):
        LAMPS.append((f'lamp_{i + 1}', (*(rim[i] * .985 + np.array([x, y]) * .015), z + .22), .20))


def flare():
    """The arm that holds the flame away from everyone: a long latticed boom out over the sea to the left."""
    a, b = np.array([-37., 12., TOP + 1.]), np.array([-88., 30., 84.])
    lattice(a, b, 5.2, 5.2, 13, .42, .21, GREY, end=(1.7, 1.7), sides=6)
    way = (b - a) / np.linalg.norm(b - a)
    for off, r in (((0, 0, .6), .38), ((.7, .7, 0), .2)):
        tube([a + off, b + np.array(off) * .4 + way * 1.5], r, 'rust', 10)
    turned_shaft((b[0] - 1.4, b[1] + .5), [(.5, b[2] + .6), (.55, b[2] + 3.4), (.95, b[2] + 4.6), (1.05, b[2] + 6.6), (.85, b[2] + 6.6), (.4, b[2] + 4.8)], 18, 'rust_dark')
    for h in (1.6, 3.):
        turned_shaft((b[0] - 1.4, b[1] + .5), [(.6, b[2] + h), (1.6, b[2] + h + .05), (1.6, b[2] + h + .2), (.6, b[2] + h + .25)], 14, DARK, end=False)
    # stays from a post, so that the long arm looks held
    post = np.array([-37., 12., TOP + 19.])
    lattice(np.array([-37., 12., TOP]), post, 2.6, 2.6, 6, .3, .16, GREY, end=(1.5, 1.5))
    for t in (.45, .82):
        for s in (-.8, .8):
            tube([post + (0, s, 0), a + (b - a) * t + (0, s, 2.0 - t)], .11, DARK, 5)
    tube([post, (-20, 16, TOP)], .11, DARK, 5)
    LAMPS.append(('warn_4', tuple(a + (b - a) * .97 + (0, 0, 1.7)), .42))


def crane(x, y, base, high, turn, lift, long, name=None):
    """A crane on a pedestal: slewing cab, engine house with ballast, a frame, and a latticed jib held by wires."""
    a = math.radians(turn)
    way, side_ = np.array([math.cos(a), math.sin(a), 0]), np.array([-math.sin(a), math.cos(a), 0])
    z = base + high
    turned_shaft((x, y), [(2.1, base), (2.1, base + .5), (1.75, base + .9), (1.65, z - 1.6), (2.3, z - .8), (2.3, z - .1)], 26, 'yellow_faded', crease=40)
    c = np.array([x, y, z])
    q = turned(z=turn)
    box(c + (0, 0, .45), (3.6, 2.3, .4), DARK, q)
    box(c - way * 2.6 + (0, 0, 2.3), (2.5, 2.0, 1.5), 'yellow_faded', q)
    box(c - way * 5.4 + (0, 0, 1.9), (.7, 2.2, 1.3), DARK, q)
    box(c + way * 1.9 + side_ * 1.75 + (0, 0, 2.2), (1.2, .9, 1.4), 'yellow_faded', q)
    box(c + way * 2.6 + side_ * 1.75 + (0, 0, 2.6), (.53, .8, .8), 'glass_dark', q)
    top = c - way * 1.4 + (0, 0, 9.4)
    for s in (-1, 1):
        tube([c + way * 1.2 + side_ * s * 1.5 + (0, 0, .8), top + side_ * s * .6], .22, GREY, 7)
        tube([c - way * 4.4 + side_ * s * 1.5 + (0, 0, 3.6), top + side_ * s * .6], .2, GREY, 7)
    tube([top - side_ * .9, top + side_ * .9], .4, DARK, 10)
    b = math.radians(lift)
    root = c + way * 2.4 + (0, 0, 1.2)
    out = way * math.cos(b) + np.array([0, 0, 1.]) * math.sin(b)
    tip = root + out * long
    lattice(root + out * 4, tip - out * 3, 2.1, 1.9, max(6, int(long / 3.2)), .20, .10, 'yellow_faded', end=(1.5, 1.3), sides=5)
    for s in (-1, 1):
        for h in (-1, 1):
            n = np.cross(side_, out)
            tube([root + side_ * s * .9, root + out * 4 + side_ * s * 1.05 + n * h * .95], .2, 'yellow_faded', 6)
            tube([tip - out * 3 + side_ * s * .75 + n * h * .65, tip + side_ * s * .3], .2, 'yellow_faded', 6)
        tube([top + side_ * s * .5, tip + side_ * s * .3], .09, DARK, 5)
        tube([top + side_ * s * .5, root + out * long * .6 + side_ * s * .5 + (0, 0, 1.)], .07, DARK, 5)
    drop = min(long * .42, 17)
    tube([tip, tip - (0, 0, drop)], .08, DARK, 5)
    lump(tip - (0, 0, drop + .8), (.5, .3, .8), 'yellow_faded')
    tube([tip - (0, 0, drop + 1.6), tip - (.0, 0, drop + 2.3), tip - (-.5, 0, drop + 2.8), tip - (0, 0, drop + 3.2), tip - (.45, 0, drop + 2.9)], .14, DARK, 6)
    return tip


def roof_things():
    pick = np.random.default_rng(12)
    for i, x in enumerate((-33., -29.4, -25.8)):                              # the stacks of the engines
        h = TOP + 15 - i * 1.2
        turned_shaft((x, -8), [(1.15, TOP), (1.15, h - .8), (1.35, h - .75), (1.35, h), (1.05, h), (1.0, h - 1.5)], 20, 'rust_dark', crease=40)
        turned_shaft((x, -8), [(1.18, TOP + 5), (1.4, TOP + 5.05), (1.4, TOP + 5.4), (1.18, TOP + 5.45)], 20, DARK, end=False)
    beam((-34, -8, TOP + 9), (-24.5, -8, TOP + 9), .4, .5, GREY, kind='box')
    shell(-37, -22, -20, -10.5, TOP, TOP + 6.2, GREY, DARK, 3., 3.)
    shell(-23, -13, 14, 27, TOP, TOP + 4.4, OLD, DARK, 3.2, 2.2)
    for i in range(3):
        turned_shaft((-34 + i * 5.2, 21), [(2.2, TOP), (2.2, TOP + 5.4), (1.5, TOP + 6.2), (.2, TOP + 6.5)], 22, 'tin' if i != 1 else 'rust', crease=40)
    for i in range(4):                                                        # drill pipe on its racks, before the tower
        z = TOP + .5 + i * .34
        for k in range(9 - i):
            tube([(-16 + (k + i * .5) * .42 * 2, -27.6, z), (-16 + (k + i * .5) * .42 * 2, -13.5, z)], .17, 'rust' if (i + k) % 3 else RUSTY, 6)
    beam((-9, -13, TOP + 1.2), (-9, -9.6, TOP + 3.), 2.2, .3, DARK, kind='box')
    for x, y, m in ((4.6, -25, 'container_blue'), (4.6, -21.6, RUSTY), (-28, -26, 'olive')):
        shell(x, x + 9.5, y - 1.35, y + 1.35, TOP + .1, TOP + 2.8, m, None, 3.1, 1.)
    for i in range(16):
        x, y = pick.uniform(3, 12), pick.uniform(10, 28)
        lump((x, y, TOP + .7), (pick.uniform(.5, 1.3), pick.uniform(.5, 1.3), .7), ('wood_dark', OLD, 'olive', DARK)[pick.integers(4)], pick.uniform(0, 90))
    # posts for guards and floodlights at the corners
    for i, (x, y) in enumerate(((-38.4, -28.4), (-38.4, 28.4), (12.6, -28.6), (38.4, 28.4))):
        beam((x, y, TOP), (x, y, TOP + 8.6), .35, .35, GREY, up=(0, 1, 0), kind='box')
        lump((x, y, TOP + 8.7), (1.1, .5, .5), DARK)
        LAMPS.append((f'flood_{i + 1}', (x, y - (.62 if y < 0 else -.62), TOP + 8.7), .36))


def arm():
    """The arm that swings out over a ship: a double jib on a turntable, with a claw's seat at its end. Its axis is the node's origin;
    at rest it points along the rig's front, to -X; a quarter turn about the upright takes it out to sea."""
    at = np.array([20., -34.5, MAIN - 1.2])
    # what it stands on belongs to the rig
    for x in (-3.4, 3.4):
        beam((at[0] + x, -33, CELLAR), (at[0] + x * .5, -35.2, at[2] - .8), .9, .9, GREY, up=(1, 0, 0), kind='box')
    lump((at[0], -34.2, at[2] - .5), (4.2, 3.0, .45), DARK)
    turned_shaft(at[:2], [(2.6, at[2] - .1), (2.6, at[2] + .5), (2.2, at[2] + .6)], 28, 'steel_rusty')
    keep('rig', extras={})
    z = at[2] + .6
    turned_shaft(at[:2], [(2.3, z), (2.3, z + 1.0), (1.4, z + 1.4), (1.1, z + 8.6), (1.4, z + 8.7), (1.4, z + 9.2)], 28, DARK, crease=40)
    root = at + (-1.2, 0, 3.4)
    tip = at + (-46., 0, 5.2)
    lattice(root, tip, 3.0, 3.2, 14, .30, .15, GREY, end=(1.8, 1.7), sides=6)
    beam(root + (0, 0, -1.7), tip + (0, 0, -.95), .8, .35, DARK, kind='box')
    for s in (-1, 1):
        for t in (.42, .78, 1.):
            tube([at + (0, s * .7, 9.6), root + (tip - root) * t + (0, s * .8, 1.)], .10, DARK, 5)
    box(at + (3.2, 0, 3.6), (2.0, 1.9, 1.5), DARK)
    box(at + (1.2, -2.2, 3.2), (1.3, .9, 1.4), OLD)
    turned_shaft((tip[0], tip[1]), [(1.2, tip[2] - 5.2), (1.5, tip[2] - 4.8), (1.5, tip[2] - 4.0), (.8, tip[2] - 3.6), (.7, tip[2] + 1.5), (1.0, tip[2] + 1.6), (1.0, tip[2] + 2.)], 24, 'steel_rusty', crease=40, start=True)
    for k in range(3):                                                        # three blunt fingers under the seat
        q = 2 * math.pi * k / 3 + .5
        c, s = math.cos(q), math.sin(q)
        tube([(tip[0] + 1.2 * c, tip[1] + 1.2 * s, tip[2] - 4.6), (tip[0] + 2.4 * c, tip[1] + 2.4 * s, tip[2] - 5.4), (tip[0] + 1.9 * c, tip[1] + 1.9 * s, tip[2] - 7.2)], [.42, .38, .16], DARK, 9)
    pipe([root + (0, .6, 1.9), tip + (2, .3, 1.2), tip + (.4, .3, 1.2), tip + (.4, .3, -3.)], .16, 'rubber', 8, .8, 4)
    keep('arm', at)


def weather(corners, n, kind, shade, worn, light):
    """Rain has washed rust and soot down every wall; the feet stand in a dark belt of weed."""
    x, y, z = corners[..., 0], corners[..., 1], corners[..., 2]
    upright = np.clip(1 - np.abs(n[..., 2]) * 1.4, 0, 1)
    streak = noise3(np.stack([x * 1., y * 1., z * .10], -1), 1.1) * .6 + noise3(np.stack([x, y, z * .16], -1) + 50, .45) * .5
    shade = shade * (1 - .5 * upright * np.clip(streak * 1.6, 0, 1))
    belt = np.exp(-((z - .6) / 1.6) ** 2)
    shade = shade * (1 - .5 * belt) * np.where(z < 0, .7, 1.)
    return shade, worn


def main_():
    legs()
    braces()
    decks()
    between()
    derrick()
    house()
    helipad()
    flare()
    t1 = crane(-33.5, -26.5, MAIN, 21., 205., 47., 40.)
    t2 = crane(1.5, 25.5, TOP, 9., 62., 62., 38.)
    LAMPS.append(('warn_5', tuple(t1 + (0, 0, .6)), .42))
    LAMPS.append(('warn_6', tuple(t2 + (0, 0, .6)), .42))
    roof_things()
    arm()
    for name, (x, y, z), r in LAMPS:
        turned_shaft((x, y), [(r * math.sin(a), z - r * math.cos(a)) for a in np.linspace(.25, np.pi - .1, 7)], 12, 'lamp_glow.red' if name.startswith('warn') else 'lamp_glow', crease=80, start=True)
        tint = (1., .10, .05) if name.startswith('warn') else (1., .92, .78)
        keep(name, (x, y, z), tint=lambda p, t=tint: np.broadcast_to(np.array(t), p.shape))
    NODES[0]['tint'] = lambda p: np.broadcast_to(np.array([1., .74, .40]), p.shape)
    finish(TITLE, 9., .30, weather, 20)
    GLOWS.update({'lamp_glow': ((1., .8, .5), 3.), 'lamp_glow.red': ((1., .06, .03), 14.)})
    turn = lambda p, a=-.5: (p[0] * math.cos(a) + p[2] * math.sin(a), p[1], -p[0] * math.sin(a) + p[2] * math.cos(a))
    photograph(TITLE, {
        'horizon': (turn((28, 13, 2100)), turn((28, 178, 0)), 30, (1920, 1080), 'behind'),
        'black': (turn((0, 13, 700)), turn((0, 52, 0)), 12, HD, 'behind'),
        'three': ((95, 40, 170), (-6, 45, 0), 42, HD, 'day'), 'front': ((0, 20, 210), (-10, 48, 0), 34, HD, 'day'), 'left': ((-190, 30, 70), (0, 48, 0), 34, HD, 'day'),
        'low': ((30, 4, 92), (2, 40, 20), 62, HD, 'night'), 'under': ((10, 3, 60), (-6, 20, 0), 60, HD, 'day'), 'pad': ((75, 84, 62), (10, 58, 0), 45, HD, 'day'),
    })


main_()
