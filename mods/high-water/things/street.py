"""The first flooded street of Miami: a hotel whose roof is just above the sea, a higher roof across the street, and a way between.

Metres. East is +X, north is +Y, the water stands at z = 0. The boat comes from the south. All pieces are given in the places where
they stand, so what is built here can be laid into the world as it is.

    hotel terrace   x -34..-8   y 20..44   z 1.5     pool, chairs, the sign at its south-east corner
    walkway         x -8..10    y 36.4..39.6   z 1.5     from the hotel over the street, broken in its middle and mended with boards
    far house       x 10..32    y 26..48   ledge z 1.5 on its west side, roof z 5.4
"""
import numpy as np

import plastic
from kit.building import Build, turn

DEEP = -14.                               # where walls end, far below anything that can be seen
HOTEL, TOP = (-34., 20., -8., 44.), 1.5
HOUSE, LEDGE, ROOF = (14., 26., 32., 48.), (10., 26., 14., 48.), 5.4
WALK, WALK_FROM, WALK_TO = (36.4, 39.6), -8., 10.
POOL = (-28., 27., -17., 33.5)
SIGN = np.array((-10.6, 21.2, TOP))       # the foot of the sign
SIGN_TURN = 38.                           # degrees that it looks away from south, towards the street
PLASTIC, PLASTIC_TURN = (-13.2, 35.7, TOP), -14.            # the one plastic flamingo, and where it looks: into the fog in the north
RAMPS = {'east': ((-8., 41.8), (-2.2, 41.8), TOP, -2.6), 'south': ((5.2, 36.4), (5.2, 30.2), TOP, -2.8)}     # fallen slabs that lead into the water
RAMP_HALF = 1.35
STEPS, STEP_RUN, STAIR_WIDE, STAIR_TOP = 13, .36, 1.45, 2.3                              # of the stairs on the far house


def wall(b, paint, a, c, low, high, openings=(), thick=.32):
    """A wall from a to c as seen from outside, its outside on the right hand of that way. Openings: (from, to, bottom, top) along it.

    Around every opening the wall has a deep frame, a sill that sticks out, and old window parts in it.
    """
    a, c = np.asarray(a, float), np.asarray(c, float)
    long = np.linalg.norm(c - a)
    way = (c - a) / long
    out = np.array((way[1], -way[0]))
    at = lambda s, z, deep=0.: np.array((*(a + way * s - out * deep), z))
    xs = sorted({0., long, *(v for o in openings for v in o[:2])})
    zs = sorted({low, high, 0., 1., *(v for o in openings for v in o[2:])} - {v for v in (0., 1.) if not low < v < high})
    for x0, x1 in zip(xs, xs[1:]):
        for z0, z1 in zip(zs, zs[1:]):
            if any(o[0] <= x0 and x1 <= o[1] and o[2] <= z0 and z1 <= o[3] for o in openings): continue
            material = 'slime' if z1 <= .0 else paint
            shade = np.array([[.62 if z0 < .5 else 1., .62 if z0 < .5 else 1., .92, .92]])
            b.faces(material, [at(x0, z0), at(x1, z0), at(x1, z1), at(x0, z1)], shade)
    for x0, x1, z0, z1 in openings:
        under = z1 <= .4
        for p in ([at(x0, z0), at(x0, z0, thick), at(x0, z1, thick), at(x0, z1)][::-1], [at(x1, z0, thick), at(x1, z0), at(x1, z1), at(x1, z1, thick)][::-1],
                  [at(x0, z0, thick), at(x1, z0, thick), at(x1, z0), at(x0, z0)][::-1], [at(x0, z1), at(x1, z1), at(x1, z1, thick), at(x0, z1, thick)][::-1]): b.faces('slime' if under else 'concrete', p, .6)
        b.faces('glass', [at(x0, z0, thick * .7), at(x1, z0, thick * .7), at(x1, z1, thick * .7), at(x0, z1, thick * .7)], .9)
        if under: continue
        m = np.array([[way[0], out[0], 0], [way[1], out[1], 0], [0, 0, 1.]])
        bar = lambda x, y, z, dx, dz: b.box('turquoise', (x, thick * -.72, z), (x + dx, thick * -.55, z + dz), .006, .85, turned=m, at=(*a, 0))
        for x in (x0, (x0 + x1) / 2 - .03, x1 - .06): bar(x, 0, z0, .06, z1 - z0)
        for z in (z0, z0 + (z1 - z0) * .62, z1 - .06): bar(x0, 0, z, x1 - x0, .06)
        b.box('concrete', (x0 - .12, -.02, z0 - .10), (x1 + .12, .13, z0), .015, 1., turned=m, at=(*a, 0))
        b.box(paint, (x0 - .30, 0, z1 + .12), (x1 + .30, .55, z1 + .22), .02, 1., turned=m, at=(*a, 0))         # the brow that shades it


def parapet(b, paint, a, c, z, high=.85, thick=.28, gaps=()):
    """A low wall round a roof with a cap. ``gaps``: (from, to) where it has fallen or was left out."""
    a, c = np.asarray(a, float), np.asarray(c, float)
    long = np.linalg.norm(c - a)
    way = (c - a) / long
    m = np.array([[way[0], -way[1], 0], [way[1], way[0], 0], [0, 0, 1.]])
    edges = [0., *(v for g in sorted(gaps) for v in g), long]
    for x0, x1 in zip(edges[::2], edges[1::2]):
        if x1 - x0 < .05: continue
        b.box(paint, (x0, 0, 0), (x1, thick, high), .015, .95, turned=m, at=(*a, z), solid=True, open_='-z')
        for s in np.arange(x0, x1, 1.6):                                   # the cap is made of short stones, some moved, some gone
            e = min(s + 1.585, x1)
            if e - s < .3 or b.chance.random() < .10: continue
            b.box('concrete', (s, -.06, high), (e, thick + .06, high + .09), .018, 1., turned=m @ turn('z', b.chance.uniform(-.7, .7)), at=(*a, z + b.chance.uniform(0, .008)))


def deck(b, material, x0, y0, x1, y1, z, holes=(), step=2.):
    """A level floor in squares, darker towards its edges."""
    xs = np.unique(np.r_[np.linspace(x0, x1, max(2, round((x1 - x0) / step) + 1)), [v for h in holes for v in (h[0], h[2])]])
    ys = np.unique(np.r_[np.linspace(y0, y1, max(2, round((y1 - y0) / step) + 1)), [v for h in holes for v in (h[1], h[3])]])
    # Dirt gathers along the walls. Broad stains, wider than one picture, keep the eye from finding where the picture repeats.
    stain = lambda x, y: .5 + .25 * (np.sin(x * .71 + 2.1 * np.sin(y * .37)) + np.sin(y * .83 + 1.7 * np.sin(x * .29 + 1)))
    shade = lambda x, y: (.72 + .28 * min(1., min(x - x0, x1 - x, y - y0, y1 - y) / 1.2)) * (.66 + .34 * stain(x, y))
    faces, shades = [], []
    for a, c in zip(xs, xs[1:]):
        for d, e in zip(ys, ys[1:]):
            if any(h[0] <= a and c <= h[2] and h[1] <= d and e <= h[3] for h in holes): continue
            corner = [(a, d), (c, d), (c, e), (a, e)]
            faces.append([(*p, z) for p in corner]), shades.append([shade(*p) for p in corner])
    b.faces(material, np.array(faces), np.array(shades))


def chair(b, at, way, broken=False):
    """A sun lounger of tubes and straps."""
    m, part = turn('z', way), Build(int(abs(at[0] * 100)))
    lift = 0. if broken else 38.
    for s in (-1, 1):
        part.rod('turquoise', [(s * .30, -.95, .34), (s * .30, .25, .34)], .016)
        part.rod('turquoise', [(s * .30, -.80, .34), (s * .31, -.82, .02), (s * .31, -.50, .02), (s * .30, -.48, .34)], .014)
        if not (broken and s > 0): part.rod('turquoise', [(s * .30, .05, .34), (s * .31, .03, .02), (s * .31, .35, .02), (s * .30, .25, .34)], .014)
        c, d = np.cos(np.radians(lift)), np.sin(np.radians(lift))
        part.rod('turquoise', [(s * .30, .25, .34), (s * .30, .25 + .75 * c, .34 + .75 * d)], .016)
    for n in range(17):
        if part.chance.random() < .28: continue
        y = -.93 + n * .118
        flat = y < .25
        far = y - .25
        p, q = (y, .345) if flat else (.25 + far * c, .345 + far * d)
        sag = .02 + .05 * part.chance.random()
        x = np.linspace(-.31, .31, 6)
        part.sheet('awning', np.stack([np.stack([x, np.full(6, p + k * .07 * (1 if flat else c)), q + k * .07 * (0 if flat else d) - sag * (1 - (x / .31) ** 2)], 1) for k in (0, 1)]), .9)
    b.add(part, at, m @ (turn('y', 9) if broken else np.eye(3)))


def pool(b):
    """The pool on the roof: tiled, a third full of green rain water, steps at one end and a ladder that hangs loose."""
    x0, y0, x1, y1 = POOL
    low, z = TOP - 1.9, TOP
    b.faces('tiles', [(x0, y0, low), (x1, y0, low), (x1, y1, low), (x0, y1, low)], .45)
    for p, c in (((x0, y1), (x1, y1)), ((x1, y0), (x0, y0)), ((x1, y1), (x1, y0)), ((x0, y0), (x0, y1))):
        faces = [(*p, low), (*c, low), (*c, z), (*p, z)]
        n = np.cross(np.subtract(faces[1], faces[0]), np.subtract(faces[2], faces[0]))
        middle = np.array(((x0 + x1) / 2, (y0 + y1) / 2, 0))
        b.faces('tiles', faces if n @ (middle - faces[0]) > 0 else faces[::-1], np.array([[.45, .45, .95, .95]] if n @ (middle - faces[0]) > 0 else [[.95, .95, .45, .45]]))
    for n in range(4): b.box('tiles', (x0, y0 + .02, low), (x0 + 1.7 - n * .4, y1 - .02, low + .45 * (n + 1)), .02, .8, solid=True)
    rim = .42
    for low_, high_ in (((x0 - rim, y0 - rim), (x1 + rim, y0)), ((x0 - rim, y1), (x1 + rim, y1 + rim)), ((x0 - rim, y0), (x0, y1)), ((x1, y0), (x1 + rim, y1))):
        long = max(high_[0] - low_[0], high_[1] - low_[1])
        for k in range(round(long / .9)):
            t0, t1 = k / round(long / .9), (k + 1) / round(long / .9)
            flat = high_[0] - low_[0] > high_[1] - low_[1]
            p = (low_[0] + (high_[0] - low_[0]) * t0 + .006, low_[1]) if flat else (low_[0], low_[1] + (high_[1] - low_[1]) * t0 + .006)
            q = (low_[0] + (high_[0] - low_[0]) * t1 - .006, high_[1]) if flat else (high_[0], low_[1] + (high_[1] - low_[1]) * t1 - .006)
            b.box('concrete', (*p, z - .02), (*q, z + .055), .018, 1.)
    for s in (0, 1):
        x, lean = x1 - .8, .16 * s
        b.rod('steel', [(x + s * .5, y0 - .32, z + .05), (x + s * .5, y0 - .30, z + .72), (x + s * .5 + lean, y0 + .10, z + .78), (x + s * .5 + lean, y0 + .16, z - 1.1)], .021)
    for n in range(3): b.box('steel', (x1 - .8, y0 + .13, z - .35 - n * .3), (x1 - .22 + .1 * n, y0 + .20, z - .32 - n * .3), .004)
    b.solid_box((x0, y0, low - .2), (x1, y1, low))
    # A diving board that points at nothing.
    b.box('concrete', (x1 - .1, 29.6, z), (x1 + 1.5, 30.9, z + .42), .03, solid=True)
    b.box('awning', (x1 - 2.1, 30.0, z + .50), (x1 + 1.3, 30.5, z + .555), .012, turned=None, solid=True)
    for y in (30.05, 30.42): b.box('steel', (x1 + .1, y, z + .42), (x1 + .2, y + .04, z + .50), .004)


def stairhouse(b, x0, y0, x1, y1, z, high, paint, door):
    """The little house over the stairs, with a rounded brow and a rusty door. ``door``: the side it is on."""
    b.box(paint, (x0, y0, z), (x1, y1, z + high), .04, solid=True, open_='-z')
    b.box('concrete', (x0 - .35, y0 - .35, z + high), (x1 + .35, y1 + .35, z + high + .16), .04)
    for n in range(3): b.box(paint, (x0 - .05, y0 - .05, z + high - .34 - n * .16), (x1 + .05, y1 + .05, z + high - .26 - n * .16), .015)      # speed lines
    x, y = (x0 + x1) / 2, (y0 + y1) / 2
    m, at = {'s': (np.eye(3), (x, y0, z)), 'e': (turn('z', 90), (x1, y, z)), 'w': (turn('z', -90), (x0, y, z)), 'n': (turn('z', 180), (x, y1, z))}[door]
    b.box('concrete', (-.62, -.07, 0), (.62, .02, 2.25), .015, .8, turned=m, at=at)
    b.box('rust', (-.50, -.10, .04), (.50, -.05, 2.10), .01, 1., turned=m, at=at)
    b.box('steel', (.32, -.16, .98), (.42, -.10, 1.10), .01, turned=m, at=at)
    b.box('steel', (-.06, -.30, 2.42), (.06, -.05, 2.50), .01, turned=m, at=at)
    b.turned('glass', [(0, -.16), (.09, -.13), (.11, -.02), (.05, .02)], np.asarray(at) + m @ np.array((0, -.28, 2.42)), sides=14)


def machine(b, at, way=0., big=1.):
    """An air conditioner with a grille and a dead fan."""
    part = Build(3)
    part.box('steel', (-.55 * big, -.45 * big, .12), (.55 * big, .45 * big, .95 * big), .02, .95)
    for n in range(9): part.box('steel', (-.50 * big, -.47 * big, (.20 + n * .078) * big), (.50 * big, -.45 * big, (.24 + n * .078) * big), .004, .6)
    ring = np.linspace(0, 2 * np.pi, 25)[:-1]
    for r in (.36, .26, .16, .07): part.rod('rust', np.stack([r * big * np.cos(ring), r * big * np.sin(ring), np.full(24, .98 * big)], 1), .007, 6, closed=True)
    for k in (0, 60, 120): part.rod('rust', [turn('z', k) @ np.array((-.38 * big, 0, .985 * big)), turn('z', k) @ np.array((.38 * big, 0, .985 * big))], .008, 6)
    for x in (-.45, .45): part.box('concrete', (x * big - .06, -.45 * big, 0), (x * big + .06, .45 * big, .12), .01, .7)
    part.solid_box((-.55 * big, -.45 * big, 0), (.55 * big, .45 * big, .95 * big))
    b.add(part, at, turn('z', way))


def ramp(b, name):
    """A slab of the building that has broken off and lies half in the water. Things climb out of the sea on it."""
    (x0, y0), (x1, y1), high, low = RAMPS[name]
    a, c = np.array((x0, y0, high)), np.array((x1, y1, low))
    way = (c - a) / np.linalg.norm(c - a)
    aside = np.cross((0, 0, 1.), way)
    aside /= np.linalg.norm(aside)
    up = np.cross(way, aside)
    m, long, half = np.stack([way, aside, up], 1), np.linalg.norm(c - a), RAMP_HALF
    wet = -high / way[2]                                                   # where it goes under
    for s0, s1, material, shade in ((0, wet - .5, 'concrete', .95), (wet - .5, long, 'slime', .8)):
        b.box(material, (s0, -half, -.26), (s1, half, 0), .03, shade, turned=m, at=a, open_='+x' if s0 == 0 else '-x')
    b.solid_box((-.3, -half, -.3), (long, half, 0), m, a)
    for y in np.linspace(-half + .2, half - .2, 6):                         # bent iron out of its broken end
        z = b.chance.uniform(-.2, -.08)
        b.rod('rust', [a + m @ np.array(p) for p in ((.05, y, z), (-.25, y + .02, z + .05), (-.50, y + b.chance.uniform(-.12, .12), z + b.chance.uniform(-.1, .3)))], .010, 6)


def walkway(b):
    """A bridge for guests between the two houses. Its middle has fallen out, and somebody has laid boards over the hole."""
    y0, y1 = WALK
    hole = (-1.6, 3.4)
    for x0, x1 in ((WALK_FROM, hole[0]), (hole[1], WALK_TO)):
        b.box('concrete', (x0, y0, TOP - .30), (x1, y1, TOP), .03, .95, solid=True)
        b.box('slime', (x0, y0 + .3, TOP - .62), (x1, y0 + .6, TOP - .30), .02, .6), b.box('slime', (x0, y1 - .6, TOP - .62), (x1, y1 - .3, TOP - .30), .02, .6)
    for x in (-4.6, 6.6):
        for y in (y0 + .45, y1 - .45): b.turned('slime', [(.24, DEEP), (.24, TOP - .3)], (x, y, 0), sides=14, shade=.75)
    for n, y in enumerate(np.linspace(y0 + .35, y1 - .60, 8)):              # the boards, each a little bent, one missing
        if n == 5: continue
        a, off = b.chance.uniform(-1.6, 1.6), b.chance.uniform(-.25, .25)
        x = np.linspace(hole[0] - .7 + off, hole[1] + .7 + off, 9)
        sag = -.10 * (1 - ((x - x.mean()) / (x[-1] - x[0]) * 2) ** 2)
        grid = np.stack([np.stack([x, np.full(9, y) + k * .27 + np.tan(np.radians(a)) * (x - x.mean()), TOP + .05 + sag], 1) for k in (1, 0)]).swapaxes(0, 1)
        b.sheet('planks', grid, 1., thick=.045)
    b.solid_box((hole[0], y0 + .3, TOP - .10), (hole[1], y1 - .3, TOP + .02))
    for y in (y0 + .06, y1 - .06):                                         # rails: here and there still up
        for x0, x1, bent in ((WALK_FROM + .1, -4.2, 0), (-4.2, -2.1, .5 if y > 38 else -.4), (3.8, 7., 0) if y > 38 else (6.8, 7.2, 0), (7.2, WALK_TO - .1, 0)):
            for x in (x0, x1): b.rod('turquoise', [(x, y, TOP - .05), (x, y + bent * .3 * (x == x1), TOP + 1.0 - abs(bent) * .5 * (x == x1))], .024)
            for h in (1., .66, .33): b.rod('turquoise', [(x0, y, TOP + h), (x1, y + bent * .3, TOP + h - abs(bent) * .5 * h)], .016, 8)
    for name in RAMPS: ramp(b, name)


def hotel():
    """The hotel up to its roof garden. Its name stood here in letters; the sign is a thing of its own."""
    b = Build(11)
    x0, y0, x1, y1 = HOTEL
    windows = lambda long, step=3.4, wide=1.8: [(s, s + wide, z, z + 1.7) for s in np.arange(1.6, long - wide - 1., step) for z in (-2.6, -6., -9.4)]
    wall(b, 'pink', (x0, y0), (x1, y0), DEEP, TOP, windows(x1 - x0))
    wall(b, 'pink', (x1, y0), (x1, y1), DEEP, TOP, windows(y1 - y0))
    wall(b, 'pink', (x1, y1), (x0, y1), DEEP, TOP)
    wall(b, 'pink', (x0, y1), (x0, y0), DEEP, TOP)
    for z in (.55, .85, 1.15):                                             # the three stripes that every hotel had
        for low, high in (((x0 - .07, y0 - .07), (x1 + .07, y0)), ((x1, y0), (x1 + .07, y1))): b.box('mint', (*low, z), (*high, z + .13), .02)
    deck(b, 'concrete', x0, y0, x1, y1, TOP, [POOL])
    px0, py0, px1, py1 = POOL
    for low, high in (((x0, y0), (px0, y1)), ((px1, y0), (x1, y1)), ((px0, y0), (px1, py0)), ((px0, py1), (px1, y1))): b.solid_box((*low, TOP - .4), (*high, TOP))
    parapet(b, 'pink', (x0, y0), (x1, y0), TOP, gaps=[(21.4, 24.2)])
    parapet(b, 'pink', (x1, y0 + .3), (x1, y1 - .3), TOP, gaps=[(1.2, 5.2), (16.1, 19.3), (20.1, 22.9)])
    parapet(b, 'pink', (x1, y1), (x0, y1), TOP)
    parapet(b, 'pink', (x0, y1 - .3), (x0, y0 + .3), TOP)
    pool(b)
    stairhouse(b, -33.2, 36.5, -28.4, 42.6, TOP, 2.7, 'pink', 'e')
    # A bar with a roof of slats, long since drunk dry.
    bx, by = -21.5, 40.2
    b.box('mint', (bx - 2.6, by - .35, TOP), (bx + 2.6, by + .35, TOP + 1.08), .03, solid=True)
    b.box('planks', (bx - 2.75, by - .52, TOP + 1.08), (bx + 2.75, by + .45, TOP + 1.14), .012)
    for x in (bx - 2.6, bx + 2.6):
        for y in (by - 1.1, by + 2.2): b.rod('turquoise', [(x, y, TOP), (x, y, TOP + 2.7)], .045, 10)
    for x in np.linspace(bx - 2.8, bx + 2.8, 15):
        if b.chance.random() < .2: continue
        b.box('planks', (x - .05, -1.9, -.015), (x + .05, 1.9, .015), .004, .9, turned=turn('x', b.chance.uniform(-2, 2)), at=(0, by + .5, TOP + 2.74))
    for x in (bx - 1.7, bx - .6, bx + .7, bx + 1.6):                        # stools, one fallen over
        fallen = x > bx + 1
        m, at = (turn('x', 88), (x, by - 1.5, TOP + .18)) if fallen else (np.eye(3), (x, by - 1.0, TOP))
        b.turned('steel', [(.20, 0), (.20, .02), (.03, .05), (.03, .70), (.16, .73)], at, m, 14), b.turned('leather', [(.18, .73), (.19, .77), (.16, .82), (0, .83)], at, m, 14)
    for x, y, a, bad in ((-15.2, 26.2, 84, 0), (-15.0, 28.0, 97, 0), (-14.6, 32.9, 63, 1), (-24.6, 24.7, 176, 0), (-22.6, 24.5, 188, 0), (-20.3, 24.9, 158, 1), (-31.0, 28.4, -92, 0)): chair(b, (x, y, TOP), a, bool(bad))
    for x, y, lean in ((-15.9, 27.1, 7), (-23.6, 24.0, 0)):                  # parasols: bones and rags
        m, z = turn('y', lean), TOP
        b.turned('concrete', [(.0, 0), (.27, .0), (.27, .07), (.05, .12), (.05, .20)], (x, y, z), sides=16)
        b.rod('steel', [(x, y, z), np.add((x, y, z), m @ np.array((0, 0, 2.35)))], .022)
        for k in range(8):
            a0, a1 = np.radians(k * 45), np.radians(k * 45 + 45)
            tip = lambda a, r, h: np.add((x, y, z), m @ np.array((np.cos(a) * r, np.sin(a) * r, h)))
            b.rod('steel', [tip(a0, 0, 2.32), tip(a0, .75, 2.18), tip(a0, 1.45, 1.86)], .008, 6)
            if b.chance.random() < .55: b.sheet('awning', np.array([[tip(a0 + (a1 - a0) * u, r, 2.33 - .10 * r - .115 * r * r - .07 * np.sin(np.pi * u) * r) for u in (0, .5, 1)] for r in (.05, .7, 1.45 * b.chance.uniform(.7, 1))]), .9)
    for x, y in ((-12.0, 42.6), (-26.0, 42.9)): machine(b, (x, y, TOP), 180)
    # Planters with what is left of the palms.
    for x, y in ((-9.6, 34.2), (-32.6, 21.6), (-18.0, 21.4)):
        b.box('mint', (x - .55, y - .55, TOP), (x + .55, y + .55, TOP + .62), .03, solid=True), b.box('concrete', (x - .62, y - .62, TOP + .62), (x + .62, y + .62, TOP + .70), .02)
        b.faces('tar', [(x - .5, y - .5, TOP + .71), (x + .5, y - .5, TOP + .71), (x + .5, y + .5, TOP + .71), (x - .5, y + .5, TOP + .71)], .5)
    # The landing: a raft of drums and boards that goes up and down with the sea, and three steps up to the gap in the wall.
    for x in (-7.4, -5.9):
        for y in (21.9, 23.1, 24.3): b.turned('rust', [(0, -.44), (.28, -.44), (.29, 0), (.28, .44), (0, .44)], (x, y, -.12), turn('y', 90), 14, .8)
    for n in range(10): b.box('planks', (-7.95, 21.3 + n * .34, .20), (-5.2, 21.3 + n * .34 + .31, .25), .008, turned=None)
    b.solid_box((-7.95, 21.3, .05), (-5.2, 24.7, .25))
    for n in range(4): b.box('planks', (-8.0, 22.3, .25 + n * .31), (-7.72 + .0 * n + (3 - n) * .27, 23.6, .56 + n * .31), .01, solid=True)
    return b


def house():
    """The house across the street: a ledge at the height of the walkway, stairs along its side, and a tar roof on top."""
    b = Build(23)
    x0, y0, x1, y1 = HOUSE
    lx = LEDGE[0]
    windows = lambda long, top: [(s, s + 1.6, z, z + 1.5) for s in np.arange(1.4, long - 2.4, 3.1) for z in ((2.6,) if top else ()) + (-2.4, -5.8)]
    wall(b, 'cream', (x0, y0), (x1, y0), DEEP, ROOF, windows(x1 - x0, 1))
    wall(b, 'cream', (x1, y0), (x1, y1), DEEP, ROOF)
    wall(b, 'cream', (x1, y1), (x0, y1), DEEP, ROOF, windows(x1 - x0, 1))
    wall(b, 'cream', (x0, y1), (x0, y0), TOP, ROOF, [(1.6, 3.2, 2.6, 4.1), (18.2, 19.8, 2.6, 4.1)])
    wall(b, 'mint', (lx, y1), (lx, y0), DEEP, TOP), wall(b, 'mint', (lx, y0), (x0, y0), DEEP, TOP), wall(b, 'mint', (x0, y1), (lx, y1), DEEP, TOP)
    deck(b, 'concrete', lx, y0, x0, y1, TOP), b.solid_box((lx, y0, TOP - .5), (x0, y1, TOP))
    parapet(b, 'mint', (lx, y1), (lx, y0), TOP, gaps=[(8.2, 11.8)]), parapet(b, 'mint', (lx + .3, y0), (x0, y0), TOP), parapet(b, 'mint', (x0, y1), (lx + .3, y1), TOP)
    deck(b, 'tar', x0, y0, x1, y1, ROOF), b.solid_box((x0, y0, TOP), (x1, y1, ROOF))
    parapet(b, 'cream', (x0, y0), (x1, y0), ROOF, .6), parapet(b, 'cream', (x1, y0 + .3), (x1, y1 - .3), ROOF, .6), parapet(b, 'cream', (x1, y1), (x0, y1), ROOF, .6, gaps=[(7, 10.5)])
    parapet(b, 'cream', (x0, y1 - .3), (x0, y0 + .3), ROOF, .6, gaps=[(18.4, 20.4)])
    # Stairs go up along the wall from north to south: 13 steps of 30 centimetres.
    steps, rise, run = STEPS, (ROOF - TOP) / STEPS, STEP_RUN
    first = y0 + STAIR_TOP + steps * run
    for n in range(steps):
        y = first - (n + 1) * run
        b.box('steel', (x0 - 1.45, y, TOP + (n + 1) * rise - .05), (x0 - .06, y + run + .03, TOP + (n + 1) * rise), .008, .9)
    way = np.array((0, -run * steps, ROOF - TOP))
    for x in (x0 - 1.48, x0 - .05):
        a = np.array((x, first, TOP - .02))
        m = turn('x', -np.degrees(np.arctan2(ROOF - TOP, run * steps)))
        b.box('red', (-.025, -np.linalg.norm(way) - .1, -.12), (.025, .15, .10), .008, .9, turned=m, at=a)
    b.box('steel', (x0 - 1.48, y0 + .95, ROOF - .06), (x0 + .02, y0 + 2.32, ROOF), .01, solid=True)
    for n in range(0, steps + 1, 4): b.rod('red', [(x0 - 1.47, first - n * run, TOP + n * rise), (x0 - 1.47, first - n * run, TOP + n * rise + .95)], .02)
    b.rod('red', [(x0 - 1.47, first, TOP + .95), (x0 - 1.47, first - steps * run, ROOF + .95), (x0 - 1.47, y0 + .98, ROOF + .95), (x0 - .1, y0 + .98, ROOF + .95)], .022)
    for y in (y0 + 1., y0 + 2.2): b.rod('red', [(x0 - 1.42, y, TOP), (x0 - 1.42, y, ROOF - .05)], .035)
    slope = np.array([(x0 - 1.5, first + .1, TOP), (x0, first + .1, TOP), (x0, first - steps * run, ROOF), (x0 - 1.5, first - steps * run, ROOF)])
    b.solids.append((np.r_[slope, slope - (0, 0, .15)], np.array([(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7)])))
    # On the roof: a water tank on legs, machines, pipes, a nest of a bed that somebody once made, aerials.
    tx, ty = 27.6, 43.2
    for x in (-1, 1):
        for y in (-1, 1): b.rod('red', [(tx + x * 1.15, ty + y * 1.15, ROOF), (tx + x * .95, ty + y * .95, ROOF + 2.4)], .05), b.box('concrete', (tx + x * 1.15 - .2, ty + y * 1.15 - .2, ROOF), (tx + x * 1.15 + .2, ty + y * 1.15 + .2, ROOF + .14), .02)
        b.rod('red', [(tx + x * 1.1, ty - 1.1, ROOF + .5), (tx + x * .97, ty + .97, ROOF + 2.2)], .022), b.rod('red', [(tx - 1.1, ty + x * 1.1, ROOF + .5), (tx + .97, ty + x * .97, ROOF + 2.2)], .022)
    b.turned('planks', [(1.42, 2.45), (1.46, 3.4), (1.42, 4.5)], (tx, ty, ROOF), sides=26)
    b.turned('rust', [(1.42, 4.5), (1.55, 4.5), (.9, 5.05), (0, 5.3)], (tx, ty, ROOF), sides=26), b.turned('planks', [(0, 2.4), (1.55, 2.4), (1.55, 2.45), (1.4, 2.45)], (tx, ty, ROOF), sides=26)
    for z in (2.7, 3.2, 3.8, 4.3): b.rod('rust', [(tx + 1.455 * np.cos(a), ty + 1.455 * np.sin(a), ROOF + z) for a in np.linspace(0, 2 * np.pi, 37)[:-1]], .014, 6, closed=True)
    b.solid_box((tx - 1.2, ty - 1.2, ROOF), (tx + 1.2, ty + 1.2, ROOF + 4.5))
    for x, y, a in ((18.2, 45.4, 0), (20.0, 45.5, 4), (29.8, 30.2, 90)): machine(b, (x, y, ROOF), a, 1.15)
    stairhouse(b, 24.2, 27.2, 28.4, 31.0, ROOF, 2.5, 'cream', 'w')
    b.rod('rust', [(18.2, 45.1, ROOF + .3), (18.2, 41.0, ROOF + .3), (23.0, 41.0, ROOF + .3), (23.0, 43.2, ROOF + .3), (26.4, 43.2, ROOF + .3), (26.4, 43.2, ROOF + 2.4)], .06, 12)
    for y in (42.2, 44.0): b.box('planks', (18.0, y, ROOF), (18.4, y + .2, ROOF + .24), .01)
    mast = [(15.4, 46.8, ROOF), (15.42, 46.8, ROOF + 4.6)]
    b.rod('steel', mast, .024)
    for z, long in ((4.5, .8), (4.2, 1.0), (3.9, 1.2), (3.3, .5)): b.rod('steel', [(15.41 - long / 2, 46.8, ROOF + z), (15.41 + long / 2, 46.86, ROOF + z)], .008, 6)
    for x, y in ((14.4, 45.), (17.2, 47.5)): b.rod('rubber', [(15.41, 46.8, ROOF + 3.6), (x, y, ROOF + .05)], .005, 5)
    return b


def bridge():
    b = Build(31)
    walkway(b)
    return b


STROKES = {                               # letters of one bent glass tube each, in a box 4 wide and 6 high
    'P': [[(0, 0), (0, 6), (2.4, 6), (3.7, 5.4), (4, 4.4), (3.7, 3.3), (2.4, 2.7), (.3, 2.7)]],
    'O': [[(2 + 2 * np.sin(a), 3 - 3 * np.cos(a)) for a in np.linspace(.03, 2 * np.pi - .03, 30)]],
    'L': [[(0, 6), (0, 0), (3.7, 0)]], 'E': [[(3.8, 6), (0, 6), (0, 0), (3.8, 0)], [(.3, 3.1), (3.1, 3.1)]], 'N': [[(0, 0), (0, 6), (4, 0), (4, 6)]],
    'H': [[(0, 0), (0, 6)], [(4, 0), (4, 6)], [(.3, 3.1), (3.7, 3.1)]], 'I': [[(2, 0), (2, 6)]], 'T': [[(0, 6), (4, 6)], [(2, 5.7), (2, 0)]], 'W': [[(-.3, 6), (.9, 0), (2, 4.2), (3.1, 0), (4.3, 6)]],
    'A': [[(-.1, 0), (2, 6), (4.1, 0)], [(.9, 2.1), (3.1, 2.1)]], 'R': [[(0, 0), (0, 6), (2.4, 6), (3.7, 5.4), (4, 4.4), (3.7, 3.3), (2.4, 2.7), (.3, 2.7)], [(2., 2.5), (4, 0)]],
    'B': [[(0, 0), (0, 6), (2.3, 6), (3.4, 5.5), (3.6, 4.6), (3.3, 3.7), (2.3, 3.2), (3.5, 2.7), (4, 1.7), (3.6, .6), (2.4, 0), (.1, 0)]],
    'S': [[(3.8, 5.), (3., 5.8), (2, 6), (.9, 5.7), (.3, 4.8), (.5, 3.8), (2, 3.1), (3.5, 2.4), (3.9, 1.4), (3.3, .4), (2, 0), (.8, .3), (0, 1.1)]],
    'G': [[(3.8, 4.9), (3., 5.8), (2, 6), (.7, 5.4), (0, 3.9), (0, 2.1), (.7, .6), (2, 0), (3.3, .4), (4, 1.4), (4, 2.7), (2.3, 2.7)]]}


def rounded(line, r=.45, n=5):
    """A line whose corners are bent, as glass has to be."""
    line, out = np.asarray(line, float), []
    for k, p in enumerate(line):
        if k in (0, len(line) - 1): out.append(p); continue
        a, c = line[k - 1] - p, line[k + 1] - p
        la, lc = np.linalg.norm(a), np.linalg.norm(c)
        q = min(r, la * .45, lc * .45)
        for t in np.linspace(0, 1, n): out.append((1 - t) ** 2 * (p + a / la * q) + 2 * t * (1 - t) * p + t * t * (p + c / lc * q))
    return np.array(out)


def lettering(text, size):
    """The tubes of a word, written along +X from its middle: lines of (x, z)."""
    step, scale = 5.3, size / 6
    start = -((len(text) - 1) * step + 4) / 2
    return [(n, rounded(stroke) * scale + ((start + n * step) * scale, 0)) for n, letter in enumerate(text) for stroke in STROKES.get(letter, [])]


WORDS = (('POOL', 5.9, 1.55), ('OPEN', 3.75, 1.55))                        # word, height of its foot, height of its letters


def sign():
    """POOL OPEN: tubes on tin letters on a rusty frame. Gives the frame, the tubes of each word, and the light around them.

    It is built round its own foot and looks to -Y.
    """
    b, tubes = Build(41), {}
    for x in (-2.75, 0, 2.75):
        b.rod('rust', [(x, .25, 0), (x, .25, 7.75)], .055, 8), b.rod('rust', [(x, 2.1, 0), (x, .30, 5.6)], .045, 8)
        b.box('concrete', (x - .22, .03, 0), (x + .22, .47, .16), .02, solid=True), b.box('concrete', (x - .22, 1.9, 0), (x + .22, 2.3, .16), .02, solid=True)
        for z in (1.8, 3.6): b.rod('rust', [(x, .25, z), (x, 2.1 - 1.8 * z / 5.6, z)], .028, 6)
    for z in (3.45, 5.55, 7.7, 1.2): b.rod('rust', [(-3.1, .22, z), (3.1, .22, z)], .040, 8)
    for x0, x1 in ((-2.75, 0), (0, 2.75)):
        for z0, z1 in ((1.2, 3.45), (3.45, 5.55), (5.55, 7.7)): b.rod('rust', [(x0, .25, z0), (x1, .25, z1)], .018, 6)
    for word, foot, size in WORDS:
        tube = Build()
        for n, line in lettering(word, size):
            p = np.c_[line[:, 0], np.zeros(len(line)), line[:, 1] + foot]
            channel(b, p)
            tube.rod('glass', p - (0, .115, 0), .028, 10)
            for q in p[:: max(1, len(p) // 3)]: b.rod('steel', [q, q - (0, .10, 0)], .010, 6)
        tubes[word] = tube
    b.rod('rubber', [(-2.75, .32, 7.5), (-2.9, .35, 5.), (-2.7, .40, 2.), (-2.4, .8, .1), (-1.2, 1.6, .03)], .014, 6)
    b.box('rust', (-3.05, .30, 1.35), (-2.55, .52, 2.05), .015), b.box('steel', (-2.95, .52, 1.6), (-2.85, .55, 1.8), .004)
    b.solid_box((-3., 0, 0), (3., .5, 8.))
    return b, tubes


def channel(b, line, wide=.13, deep=.10):
    """The tin letter behind a tube: a flat trough that follows its line."""
    way = np.gradient(line, axis=0)
    way /= np.maximum(np.linalg.norm(way, axis=1, keepdims=True), 1e-9)
    aside = np.stack([-way[:, 2], np.zeros(len(way)), way[:, 0]], 1) * wide
    front, back = np.array((0, -.03, 0)), np.array((0, deep, 0))
    left, right = line + aside, line - aside
    b.sheet('cream', np.stack([left + back * .3, right + back * .3]), .85, both=False)
    b.sheet('red', np.stack([left + front, left + back]), .9), b.sheet('red', np.stack([right + back, right + front]), .9)
    b.sheet('red', np.stack([right + back, left + back]), .7, both=False)


def skyline():
    """What stands further off: towers with dark windows, roofs that just reach out of the sea, masts, and lamps with wet feet."""
    b = Build(51)
    far = [(-58, 6, 16, 18, 9, 'cream'), (-62, 52, 20, 22, 26, 'mint'), (-24, 74, 22, 18, 17, 'pink'), (46, 12, 18, 20, 13, 'pink'), (52, 60, 20, 24, 34, 'cream'), (-44, 112, 24, 24, 44, 'cream'),
           (30, 122, 26, 22, 30, 'mint'), (-86, 98, 26, 26, 38, 'pink'), (84, 34, 24, 22, 22, 'mint'), (92, 96, 28, 26, 52, 'cream'), (-30, -34, 18, 16, 6, 'mint'), (34, -30, 20, 18, 11, 'cream'), (-72, -40, 22, 20, 19, 'pink'), (78, -44, 24, 22, 27, 'pink')]
    for x, y, w, d, h, paint in far:
        x0, x1, y0, y1 = x - w / 2, x + w / 2, y - d / 2, y + d / 2
        opening = lambda long: [(s, s + 2.2, z, z + 1.9) for s in np.arange(1.6, long - 3, 4.) for z in np.arange(1.6, h - 2.5, 3.6)]
        for a, c in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))): plain_wall(b, paint, a, c, h, opening(np.hypot(c[0] - a[0], c[1] - a[1])))
        b.faces('tar', [(x0, y0, h), (x1, y0, h), (x1, y1, h), (x0, y1, h)], .6)
        b.box(paint, (x0 - .4, y0 - .4, h - .5), (x1 + .4, y1 + .4, h + .5), .05, 1.)
        b.box('concrete', (x - 2.4, y - 2.4, h + .5), (x + 2.4, y + 2.4, h + 3.4), .05, .9)
        if h > 20: b.rod('steel', [(x, y, h + 3), (x, y, h + 11)], np.array((.09, .03)), 6)
    for x, y in ((-6.2, -22), (6.4, -14), (-6.4, -2), (6.2, 8), (-5.6, 54), (6.6, 58), (-6.2, 72), (6.3, 84)):      # the heads of the street lamps
        s, lean = -np.sign(x), b.chance.uniform(-.25, .25)
        top = np.array((x + lean, y, 1.7))
        b.rod('turquoise', [(x, y, -6), top - (0, 0, .5), top, top + (s * .5, 0, .35), top + (s * 1.5, 0, .38)], .06, 10, .9)
        b.turned('turquoise', [(0, .12), (.16, .10), (.30, -.02), (.28, -.05)], top + (s * 1.6, 0, .36), sides=14), b.turned('glass', [(.26, -.05), (.18, -.15), (0, -.18)][::-1], top + (s * 1.6, 0, .36), sides=14)
        b.rod('slime', [(x, y, -1), (x + lean * .4, y, .35)], .072, 10, .8)
    return b


def plain_wall(b, paint, a, c, high, openings):
    """A wall far away: dark windows are set into it without frames."""
    a, c = np.asarray(a, float), np.asarray(c, float)
    way = (c - a) / np.linalg.norm(c - a)
    out = np.array((way[1], -way[0]))
    at = lambda s, z, before=0.: np.array((*(a + way * s + out * before), z))
    long = np.linalg.norm(c - a)
    b.faces('slime', [at(0, -8), at(long, -8), at(long, .5), at(0, .5)], .7)
    b.faces(paint, [at(0, .5), at(long, .5), at(long, high), at(0, high)], np.array([[.6, .6, 1, 1]]))
    if openings: b.faces('glass', np.array([[at(x0, z0, .02), at(x1, z0, .02), at(x1, z1, .02), at(x0, z1, .02)] for x0, x1, z0, z1 in openings]), .8)
    for z in np.arange(4.6, high - 1, 3.6): b.faces('concrete', [at(0, z, .05), at(long, z, .05), at(long, z + .22, .05), at(0, z + .22, .05)], .9)


def shoal():
    """A drowned roof garden north of the street where the water is only ankle deep. The flamingos stand here."""
    b = Build(61)
    x0, y0, x1, y1, z = -16., 66., 22., 96., -.22
    deck(b, 'slime', x0, y0, x1, y1, z, step=4.)
    b.solid_box((x0, y0, z - .5), (x1, y1, z))
    for a, c in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))): b.faces('slime', [(*a, -8), (*c, -8), (*c, z), (*a, z)], .6)
    parapet(b, 'mint', (x0, y0), (x1, y0), z, .5, gaps=[(4, 9), (14, 27), (31, 36)]), parapet(b, 'mint', (x1, y1), (x0, y1), z, .5, gaps=[(8, 20)])
    for x, y in ((-9, 80), (15, 74), (12, 90)): machine(b, (x, y, z), 20 * x % 90)
    return b


def ways():
    """Where people and animals can walk: (west, south, east, north, height at each corner in that turn), and what is cut out of it.

    Neighbours meet at edges of the same height. The game goes from one to the next only there.
    """
    level = lambda x0, y0, x1, y1, z: (x0, y0, x1, y1, z, z, z, z)
    x0, y0, x1, y1 = HOTEL
    hx, hy, hx1, hy1 = HOUSE
    foot = hy + STAIR_TOP + STEPS * STEP_RUN
    (ex, ey), (ex1, _), top, low = RAMPS['east']
    (sx, sy), (_, sy1), _, deep = RAMPS['south']
    px0, py0, px1, py1 = POOL
    floors = [
        level(x0 + .6, y0 + .6, x1 - .6, y1 - .6, TOP), level(x1 - .6, WALK[0] + .4, WALK_FROM, WALK[1] - .4, TOP), level(x1 - .6, ey - .9, ex, ey + .9, TOP),
        level(WALK_FROM, WALK[0] + .4, WALK_TO, WALK[1] - .4, TOP), level(WALK_TO, WALK[0] + .4, WALK_TO + .6, WALK[1] - .4, TOP), level(WALK_TO + .6, hy + .6, hx - .4, hy1 - .6, TOP),
        (ex, ey - .9, ex1, ey + .9, top, low, low, top), level(sx - .9, sy, sx + .9, WALK[0] + .4, TOP), (sx - .9, sy1, sx + .9, sy, deep, deep, TOP, TOP),
        (hx - STAIR_WIDE + .2, hy + STAIR_TOP, hx - .2, foot, ROOF, ROOF, TOP, TOP), level(hx - STAIR_WIDE + .2, hy + 1.3, hx - .2, hy + STAIR_TOP, ROOF),
        level(hx - .2, hy + 1.3, hx + .6, hy + STAIR_TOP, ROOF), level(hx + .6, hy + .6, hx1 - .6, hy1 - .6, ROOF)]
    holes = [(TOP, px0 - .8, py0 - .8, px1 + .8, py1 + .8), (TOP, px1 + .3, 29.2, px1 + 2., 31.3), (TOP, x0, 36.1, -28., 43.4), (TOP, -24.6, 39.4, -18.4, 41.), (TOP, -13.6, 20., -8.6, 23.8), (TOP, -10.6, 33.2, -8.6, 35.2),
             (TOP, hx - STAIR_WIDE - .1, hy, hx, foot), (ROOF, 23.8, 26.8, 28.8, 31.4), (ROOF, 26., 41.6, 29.2, 44.8), (ROOF, 17.2, 40.6, 26., 46.4)]
    return floors, holes


def everything():
    """All of it in its place, to look at."""
    b, (frame, tubes) = Build(), sign()
    for part in (hotel(), house(), bridge(), skyline(), shoal()): b.add(part)
    b.add(plastic.flamingo(), PLASTIC, turn('z', PLASTIC_TURN))
    for part in (frame, *tubes.values()): b.add(part, SIGN, turn('z', SIGN_TURN))
    return b


def night():
    """The street as the squad first sees it: the sign has come on, and the airboat is out on the black water."""
    import airboat
    b = everything()
    for word, *_ in WORDS:
        _, foot, size = next(w for w in WORDS if w[0] == word)
        tube = Build()
        for _, line in lettering(word, size): tube.rod('neon', np.c_[line[:, 0], np.full(len(line), -.115), line[:, 1] + foot], .034, 10)
        b.add(tube, SIGN, turn('z', SIGN_TURN))
    boat, loose = airboat.airboat()
    for at, part in loose.values(): boat.add(part, at)
    b.add(boat, (6.4, -12., 0), turn('z', 22))
    return b
