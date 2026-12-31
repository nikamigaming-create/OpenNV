"""Two original FCRoad incidents. No assets are read from the game.

Call made(out) beside hazards.made(out). The three byte strings go in
STAT, LIGH, and the persistent children of FCRoad respectively.

Crossing.txt takes variant, northward distance, lane offset and seconds.
Hold the clock at zero while approaching. Stop near 640 for the bridge,
500 for the freight, then run the clock to 4. Call variant 0 on departure.
"""
from math import cos, pi, sin
from pathlib import Path
import struct

import numpy as np

import build as b
import hazards as h
from worlds.classic import nif
from wastes.crosscountry.records import rec, ref, sub

P = struct.pack
FIRST = b.OWN | 0x1840
REFERENCE = b.OWN | 0x1870
FOLDER = Path(b.FOLDER) / 'Crossing'
FRONT = (0, -1, 0)
UP = (0, 0, 1)

# Oxidised green structural steel over buff limestone. A cold blue cargo
# shell with ivory shutters, zinc trim and a signal orange release.
STEEL = (53, 113, 112)
VERDIGRIS = (93, 161, 145)
GIRDER = (33, 73, 79)
SAND = (198, 171, 128)
BUFF = (230, 212, 176)
CEMENT = (112, 104, 91)
BLACK = (21, 30, 34)
TAR = (60, 65, 71)
YELLOW = (255, 182, 58)
IRON = (81, 95, 102)
RUST = (172, 71, 32)
RED = (255, 47, 22)
AMBER = (255, 159, 49)
NAVY = (36, 66, 95)
FROST = (219, 240, 245)
WHITE = (232, 229, 199)
ICE = (77, 217, 255)
TRACE = (119, 255, 172)
ZINC = (169, 188, 189)
BRASS = (210, 142, 66)


def textures():
    """Salt pits, stone, water ripples, milled metal, and thin ice crystals."""
    n = 256
    axis = (np.arange(n) + .5) / n
    x, y = np.meshgrid(axis * 2 * pi, axis * 2 * pi)
    rust = b.noise(n, 39) - .5
    waves = b.noise(n, 122) - .5
    dust = np.random.default_rng(774).normal(size=(n, n))
    white = np.full_like(x, 255.)

    def paint(rgb, alpha=white):
        return b.dds(np.dstack((*rgb, alpha)))

    def relief(height, shine):
        dx = np.roll(height, 1, 1) - np.roll(height, -1, 1)
        dy = np.roll(height, 1, 0) - np.roll(height, -1, 0)
        normal = h.unit(np.dstack((dx, dy, np.ones_like(x))))
        return b.dds(np.dstack((127.5 + 127.5 * normal, white * shine)))

    pits = np.clip((rust + dust * .04 - .14) * 9., 0., 1.)
    steel = 240 + 79 * waves + dust * 4
    yield 'Pitted', paint((steel - 9 * pits, steel - 94 * pits, steel - 138 * pits))
    yield 'Pitted_n', relief(.9 * rust + .2 * pits, .53 - .42 * pits)
    yield 'Grain', paint((219 + 66 * rust + dust * 14,) * 3)
    yield 'Grain_n', relief(4 * rust + .071 * dust, .13)
    yield 'Brushed', paint((248 + 4 * np.sin(112 * x + waves * 8.) + dust * 2,) * 3)
    yield 'Brushed_n', relief(.13 * waves + .006 * dust, .91)

    ripple = np.sin(y * 8 + 5 * np.sin(x) + waves * 9) + .5 * np.sin(y * 19 - x * 3 + 12 * rust)
    yield 'River', paint((211 + 13 * ripple + 46 * waves,) * 3)
    yield 'River_n', relief(.33 * ripple + .61 * waves, .93)

    ice = np.clip((.44 + 1.7 * waves + .11 * np.cos(15 * x + 21 * y)) ** 2, 0., 1.)
    yield 'Ice', paint((205 + 50 * ice, 236 + 19 * ice, white), 27 + 109 * ice)
    yield 'Mist', paint((white,) * 3, np.clip((waves + .14) * 370, 0, 167))
    yield 'Lamp', b.dds(np.full((4, 4, 4), 255.))


def finish(kind):
    def path(stem):
        return 'textures\\' + str(FOLDER / (stem + '.dds')).replace('/', '\\')

    # The bright spots remain legible between pools of native point light.
    diffuse, normal, shine, gloss, glow = {
        'paint': ('Pitted', 'Pitted_n', .51, 33., (.026, .04, .06)),
        'metal': ('Brushed', 'Brushed_n', .9, 66., (.03, .046, .066)),
        'matte': ('Grain', 'Grain_n', .14, 12., (.018, .023, .035)),
        'river': ('River', 'River_n', .95, 83., (.031, .063, .092)),
        'glass': ('Ice', 'Brushed_n', .9, 66., (.036, .092, .11)),
        'mist': ('Mist', 'Grain_n', .09, 10., (.16, .26, .34)),
        'gold': ('Lamp', 'Brushed_n', .52, 45., (1.83, .73, .13)),
        'alarm': ('Lamp', 'Brushed_n', .59, 26., (1.86, .042, .01)),
        'blue': ('Lamp', 'Brushed_n', .8, 54., (.12, 1.12, 1.69)),
        'trace': ('Lamp', 'Brushed_n', .36, 33., (.42, 2.08, 1.15)),
        'sign': ('Brushed', 'Brushed_n', .37, 40., (.47, .48, .42)),
    }[kind]
    return nif.Skin(path(diffuse), path(normal), shine=shine, gloss=gloss, glow=glow,
                    blend=kind in ('glass', 'mist'))


class Works(h.Coachwork):
    def meshes(self):
        result = []
        for kind, batch in self.parts.items():
            v, n, uv, rgb, t = zip(*batch)
            offsets = np.cumsum([0] + [len(p) for p in v[:-1]])
            faces = np.vstack([tri + start for tri, start in zip(t, offsets)])
            result.append(nif.Mesh(finish(kind), np.vstack(v), np.vstack(n), np.vstack(uv),
                                   np.c_[np.vstack(rgb), np.ones(sum(map(len, v)))], faces))
        return result

    def beam(self, a, c, width, depth, colour, kind='paint', axis=(1, 0, 0)):
        """A square-edged rolled section from a to c. Width lies along axis."""
        along = h.unit(np.subtract(c, a))
        u = h.unit(np.cross(axis, along)) * depth / 2
        v = h.unit(np.cross(along, u)) * width / 2
        profile = np.array([v + u, v - u, -v - u, -v + u])
        ends = np.array([[a], [c]]) + profile
        for face in ([0, 1], [1, 2], [2, 3], [3, 0]):
            self.surface(ends[:, face], colour, kind)
        for i in (0, 1):
            self.surface(ends[i, [[0, 1], [3, 2]]], colour, kind, flip=(i == 0))

    def plate(self, centre, width, height, clip, depth, colour, kind='paint'):
        """A chamfered rectangle. The given centre lies on the south face."""
        x, y, z = centre
        w, t = width / 2, height / 2
        outside = [(-w + clip, -t), (w - clip, -t), (w, -t + clip), (w, t - clip),
                   (w - clip, t), (-w + clip, t), (-w, t - clip), (-w, -t + clip)]
        band = np.array([[(x + a, y + dy, z + b) for a, b in outside] for dy in (depth, 0.)])
        self.surface(band, colour, kind, closed=True, caps=True)

    def lens(self, at, radius, colour, kind):
        self.lathe(at, FRONT, [(-3, radius * 1.28), (0, radius * 1.33), (1.4, radius * 1.14)],
                   ZINC, sides=20)
        self.lathe(at, FRONT, [(1.4, radius), (2.2, radius * .88), (3., radius * .43)],
                   colour, kind, 20)


# Raised strokes in a six-unit grid. No font files or sign textures.
STROKES = {
    'P': ('0006', '063646433303'),
    'O': ('010516364541301001',),
    'T': ('0646', '2620'),
    'M': ('0006234640',),
    'A': ('0016263640', '0343'),
    'C': ('4536160501103041',),
    '0': ('010516364541301001',),
    '9': ('1030414536160504133344',),
}


def lettering(body, word, at, size, radius, colour, kind):
    x, y, z = at
    for index, char in enumerate(word):
        offset = (index - .5 * (len(word) - 1)) * 6.1 - 2
        for stroke in STROKES[char]:
            points = [(x + (int(a) + offset) * size, y, z + (int(c) - 3) * size)
                      for a, c in zip(stroke[::2], stroke[1::2])]
            for first, last in zip(points, points[1:]):
                vector = h.unit(np.subtract(last, first)) * radius * .42
                body.rod([first - vector, last + vector], radius, colour, kind, 8)


def pier(body, x, y, top):
    """A stepped stone river pier with brass flutes and a guarded red light."""
    for low, high, width, colour in ((-42, 54, 91, CEMENT), (54, 65, 87, BUFF),
                                      (65, top - 22, 75, SAND), (top - 22, top - 12, 81, BUFF),
                                      (top - 12, top - 9, 94, STEEL), (top - 9, top, 88, SAND)):
        body.box((x - width / 2, y - width / 2, low), (x + width / 2, y + width / 2, high), colour)
    for dx in range(-24, 25, 12):
        body.box((x + dx - 3, y - 41, 72), (x + dx + 3, y - 37, top - 28), BUFF)
    body.lathe((x, y, top), UP, [(0, 28), (5, 27), (7, 18), (15, 16)], GIRDER, 'paint')
    body.lathe((x, y, top), UP, [(15, 15), (18, 17), (37, 17), (40, 14)], RED, 'alarm')
    body.lathe((x, y, top), UP, [(40, 20), (43, 21), (49, 10), (51, 2)], BRASS)
    for k in range(8):
        a = k * pi / 4
        body.rod([(x + 17 * cos(a), y + 17 * sin(a), top + dz) for dz in (14, 41)], 1.2, BRASS)


def approach():
    """Near ramp and the riverbank beyond the break. The end bearings stay put."""
    body = Works()
    body.beam((0, -318, -13), (0, 0, 50), 622, 25, CEMENT, 'matte')
    body.surface([[(-310, y, z), (310, y, z)] for y, z in ((-320, .45), (0, 64))], TAR)
    body.box((-311, 840, 15), (311, 1400, 64), TAR)
    body.box((-317, -13, -29), (317, 1, 63), CEMENT)
    body.box((-316, 840, -29), (316, 865, 59), CEMENT)
    for dx in (-306, -207, -80, 80, 207, 306):
        body.box((dx - 7, -8, 35), (dx + 7, 31, 45), GIRDER, 'paint')
    for s in (-1, 1):
        for x, colour, width in ((4 * s, YELLOW, 4), (265 * s, WHITE, 6)):
            body.beam((x, -320, .49), (x, 0, 64.1), width, .28, colour, 'paint')
            body.box((x - width / 2, 840, 64), (x + width / 2, 1400, 64.4), colour, 'paint')
        x = 294 * s
        body.beam((x, -315, 30), (x, -48, 83.4), 8, 14, ZINC, 'metal')
        for y in (-312, -226, -140, -54):
            z = 64 + .2 * y
            body.box((x - 5, y - 5, z - 8), (x + 5, y + 5, z + 37), IRON, 'paint')
            body.lens((x, y - 6, z + 32), 3.3, AMBER, 'gold')
        pier(body, s * 340, -23, 153)
        pier(body, s * 344, 882, 217)
        body.box((x - 5, 872, 64), (x + 5, 1400, 102), IRON, 'paint')
    return body


def span(side):
    """Each lane turns about a bearing on the far bank at (0,840,64)."""
    body = Works()
    x = side * 155
    body.box((x - 154.5, -837, -23), (x + 154.5, 0, 0), TAR)
    for dx, width, colour in ((4, 4, YELLOW), (265, 6, WHITE)):
        body.box((side * dx - width / 2, -837, 0), (side * dx + width / 2, 0, .45), colour, 'paint')
    for y in range(-816, 0, 102):
        body.box((x - 154, y, .02), (x + 154, y + 2, .15), BLACK)
        body.box((x - 154, y, -36), (x + 154, y + 9, -23), RUST, 'paint')
        body.lens((13 * side, y, 1.4), 1.44, AMBER, 'gold')
    # The battered curb and flanged longitudinal chords.
    x = 305 * side
    body.box((x - 24, -834, -30), (x + 24, 0, 13), CEMENT)
    body.box((x - 12, -834, 13), (x + 12, 0, 33), GIRDER, 'paint')
    for z in (16, 32, 58):
        body.box((x - 18, -835, z), (x + 18, 0, z + 5), STEEL, 'paint')
    stations = [(x, -792 + 126 * i, z) for i, z in enumerate((268, 321, 352, 362, 352, 321, 268))]
    for i, point in enumerate(stations):
        _, y, z = point
        body.beam((x, y, 31), point, 26, 22, STEEL)
        body.box((x - 16, y - 16, 16), (x + 16, y + 16, 81), VERDIGRIS, 'paint')
        body.box((x - 19, y - 21, z - 25), (x + 19, y + 21, z + 14), VERDIGRIS, 'paint')
        body.lens((x, y - 18, 62), 6, AMBER, 'gold')
        for dx in (-9, 9):
            for dz in (-16, 5):
                body.lathe((x + dx, y - 21, z + dz), FRONT, [(0, 3), (2., 2.4)], BRASS, sides=8)
        if i:
            prev = stations[i - 1]
            brace = (prev, (x, y, 31)) if i < 4 else ((x, prev[1], 31), point)
            body.beam(*brace, 16, 15, STEEL)
            body.beam(prev, point, 26, 23, STEEL)
            body.beam(np.add(prev, (0, 0, 11)), np.add(point, (0, 0, 11)), 41, 5, VERDIGRIS)
            body.rod([(x - 10 * side, y - 126, 61), (x - 10 * side, y, 61)], 3.2, BRASS)
    # Tie-downs droop to the first panel, ending in a bolted shoe.
    for dx in (-15, 15):
        path = h.curve([(x + dx, -832, 41), (x + dx, -856, 124),
                        (x + dx, -834, 235), (x + dx, -792, 268)], 21)
        body.rod(path, 2.6, ZINC)
    return body


def portal():
    """West trunnion is the origin. The east shear pins let go first."""
    body = Works()
    for z in (-28, 28):
        body.box((-12, -13, z - 7), (621, 10, z + 7), STEEL, 'paint')
        body.box((-15, -16, z + 3), (624, 12, z + 7), VERDIGRIS, 'paint')
    for i in range(10):
        z = 23 if i % 2 else -23
        body.beam((61 * i, 0, z), (61 * (i + 1), 0, -z), 15, 10, STEEL, axis=FRONT)
    for x in (0, 610):
        body.lathe((x, -16, 0), FRONT, [(-18, 21), (2, 21), (6, 16)], BRASS)
        body.lens((x, -24, 0), 10, RED, 'alarm')
    body.plate((305, -21, 0), 344, 73, 8, 13, BUFF, 'metal')
    body.plate((305, -23, 0), 337, 66, 7, 3, (19, 69, 61), 'paint')
    lettering(body, 'POTOMAC', (305, -26.5, 0), 6.15, 3.15, FROST, 'sign')
    for x in (154, 456):
        body.rod([(x, -26, z) for z in (-17, 17)], 2.4, AMBER, 'gold')
        body.rod([(x, -10, 12), (x, -34, 39), (x, -59, 38)], 3.6, IRON)
        body.lathe((x, -59, 39), UP, [(-6, 11), (-4, 13), (3, 5)], BRASS)
        body.lathe((x, -59, 39), UP, [(-10, 6), (-6, 9)], AMBER, 'gold')
    return body


def river():
    """Low swells with a separate, finer train of ripples in the normal map."""
    body = Works()
    x, y = np.meshgrid(np.linspace(-1920, 1920, 91), np.linspace(-122, 1174, 74))
    swell = np.sin(y / 25 + 1.6 * np.cos(x / 95)) + .74 * np.cos((y + x * .38) / 15.)
    shore = np.clip(np.minimum(y + 119, 1160 - y) / 90, 0., 1.)
    z = 2.6 * swell - (1 - shore) ** 2 * 110
    rgb = np.array((54, 99, 123)) * (1. + .17 * swell[:, :, None])
    body.surface(np.dstack((x, y, z)), rgb, 'river', uv=np.dstack((x / 242, y / 168)))
    rng = np.random.default_rng(305)
    for _ in range(43):
        cx, cy = rng.uniform(-740, 740), rng.uniform(53, 918)
        tx = np.linspace(cx - rng.uniform(26, 83), cx + 26, 12)
        ty = cy + np.sin(tx / 34) * 9
        tz = np.sin(ty / 25 + 1.6 * np.cos(tx / 95)) + .74 * np.cos((ty + tx * .38) / 15.)
        body.rod(np.c_[tx, ty, 3 + tz * 2.6], np.sin(np.linspace(.1, pi - .1, 12)) * 1.45,
                 (148, 183, 186), 'river', 5)
    return body


def shards(body, centres, scale, colour, kind):
    axes = np.vstack((np.eye(3), -np.eye(3)))
    points = centres[:, None] + axes * scale[:, None]
    n = h.unit(axes / scale[:, None])
    faces = np.array([(0, 1, 2), (1, 3, 2), (3, 4, 2), (4, 0, 2),
                      (1, 0, 5), (3, 1, 5), (4, 3, 5), (0, 4, 5)])
    t = faces[None] + 6 * np.arange(len(centres))[:, None, None]
    body.add(points.reshape(-1, 3), n.reshape(-1, 3), t.reshape(-1, 3), colour, kind)


def spray():
    """A rolling, broken crown with aerated water at its foot and airborne drops."""
    body = Works()
    rng = np.random.default_rng(816)
    for k, (radius, peak, kind) in enumerate(((1., 114, 'mist'), (.72, 91, 'mist'), (.76, 44, 'river'))):
        a, t = np.meshgrid(np.linspace(0., 2 * pi, 95, endpoint=False), np.linspace(0., 1., 15))
        r = (.76 + .38 * t ** 3) * radius + .064 * np.sin(7 * a + 2 * k + 5 * t)
        r += .035 * np.cos(13 * a - 4 * t) + .02 * np.sin(23 * a - 4 * k + 6 * t)
        crest = peak * (.77 + .19 * np.sin(7 * a + k) + .14 * np.sin(11 * a - k) + .13 * np.cos(25 * a))
        x, y = 133 * r * np.cos(a), 80 * r * np.sin(a)
        z = -66 + (crest + 66) * t
        body.surface(np.dstack((x, y, z)), FROST if k < 2 else (131, 179, 191),
                     kind, closed=True, both=True)
    a, b = np.meshgrid(np.linspace(0, 2 * pi, 11, endpoint=False), np.linspace(-1.47, 1.47, 8))
    grid = np.dstack([np.cos(a) * np.cos(b), np.sin(a) * np.cos(b), np.sin(b)])
    for i in range(21):
        x, y, z = rng.uniform((-112, -64, 11), (112, 66, 58))
        scale = rng.uniform((21, 23, 18), (50, 41, 42))
        r = 1 + np.cos(b) * (.14 * np.sin(3 * a + 4 * b + i) + .11 * np.cos(4 * a - 3 * b))
        body.surface((x, y, z) + grid * r[:, :, None] * scale, FROST, 'mist', closed=True)
    droplets = rng.uniform((-163, -93, 42), (163, 93, 164), (402, 3))
    droplets[:, 2] -= .0015 * droplets[:, 0] ** 2
    shards(body, droplets, rng.uniform((.36, .43, .67), (2.3, 2.3, 3.4), (402, 3)), FROST, 'glass')
    return body


def ash():
    body = Works()
    rng = np.random.default_rng(867)
    for colour, kind, count in ((BUFF, 'matte', 165), (AMBER, 'gold', 23)):
        shards(body, rng.uniform((-465, -242, 43), (681, 620, 577), (count, 3)),
               rng.uniform((.56, .18, .7), (1.83, .55, 2.8), (count, 3)), colour, kind)
    return body


# The trace is inside the pressure glass. A luminous stylus follows the ink.
TRACE_PATH = [(-56, 0), (-40, 0), (-32, 4), (-24, 0), (-16, 0), (-8, -9), (0, 31),
              (8, -18), (16, 0), (24, 0), (34, 6), (44, 0), (56, 0)]


def monitor(body):
    at = (0, 34, 127)
    body.lathe(at, FRONT, [(0, 86), (10, 89), (15, 87), (16, 71)], ZINC, sides=64)
    body.lathe(at, FRONT, [(15, 72), (17, 71), (18, 67)], BLACK, 'paint', 64)
    for radius, colour, kind in ((67, ICE, 'blue'), (80, BRASS, 'metal')):
        body.lathe(at, FRONT, [(17, radius + 2), (18, radius + 1), (18, radius)], colour, kind, 64, caps=False)
    for i in range(40):
        angle = 2 * pi * i / 40
        x, z = cos(angle), sin(angle)
        if i % 5 == 0:
            body.lathe((84 * x, 18, 127 + 84 * z), FRONT, [(0, 3), (1.6, 2.6)], IRON, sides=6)
        body.rod([(r * x, 15.4, 127 + r * z) for r in (73, 78 if i % 5 == 0 else 76)],
                 .84, ICE if i % 5 == 0 else NAVY, 'blue' if i % 5 == 0 else 'paint', 5)
    for delta in range(-48, 49, 12):
        span = (63 ** 2 - delta ** 2) ** .5
        body.rod([(x, 15.6, 127 + delta) for x in (-span, span)], .33, STEEL, 'paint', 4)
        body.rod([(delta, 15.6, 127 + z) for z in (-span, span)], .33, STEEL, 'paint', 4)
    for a, c in zip(TRACE_PATH, TRACE_PATH[1:]):
        body.rod([(x, 13.4, 127 + z) for x, z in (a, c)], 1.58, TRACE, 'trace', 7)
    for x, z in TRACE_PATH[1:-1]:
        body.lathe((x, 13.4, 127 + z), FRONT, [(-1.4, .61), (0, 1.6), (1.4, .62)], TRACE, 'trace', 7)
    for x in range(-24, 25, 8):
        body.box((x - 2, 13.6, 87), (x + 2, 15.8, 93), TRACE if x < 9 else AMBER,
                 'trace' if x < 9 else 'gold')
    # Convex frost-glass dome. The tangent depth keeps the moving nib under glass.
    body.lathe(at, FRONT, [(19, 68), (22, 65), (25, 59), (27, 49), (28, 35),
                            (28.7, 17), (29, 1.2)], FROST, 'glass', 64, caps=False)


def freight():
    """Fork pockets, coolant bottles, protected lines and an inspection port."""
    body = Works()
    for x in (-114, 114):
        body.plate((x, -12, 15), 86, 30, 6, 194, IRON, 'metal')
        body.plate((x, -13, 15), 69, 17, 4, 2, BLACK, 'matte')
        body.plate((x, -14, 15), 49, 11, 2, 2, (9, 13, 17), 'matte')
    body.plate((0, 43, 127), 296, 207, 24, 138, NAVY)
    body.plate((0, 34, 127), 242, 194, 23, 18, IRON, 'metal')
    body.plate((0, 30, 127), 227, 186, 19, 12, BLACK, 'matte')
    body.plate((0, 24, 127), 219, 181, 13, 12, NAVY)
    for s in (-1, 1):
        x = 144 * s
        # Bottle guards are a continuous length of bent tube at either end.
        for y in (19, 162):
            path = h.curve([(s * cx, y, z) for cx, z in
                            ((93, 31), (154, 36), (182, 64), (182, 185), (155, 216), (93, 223))], 38)
            body.rod(path, 6.4, ZINC, sides=10)
        body.lathe((x, 65, 38), UP, [(5, 15), (11, 26), (21, 31), (138, 31),
                                     (150, 28), (157, 16), (158, 11)], (76, 128, 160), 'paint', 32)
        for z in (72, 121, 170):
            body.lathe((x, 65, z), UP, [(-5, 32.4), (-4, 33), (4, 33), (5, 32.4)], ZINC, sides=32)
        body.lathe((x, 65, 195), UP, [(0, 12), (8, 10), (11, 6)], BRASS)
        for dx in (0, 9):
            path = h.curve([(s * (cx + dx), y, z) for cx, y, z in
                            ((146, 65, 205), (141, 42, 222), (118, 26, 215),
                             (121, 18, 141), (141, 26, 121), (141, 37, 120))], 38)
            body.rod(path, 3.7, BRASS if dx else BLACK, 'metal' if dx else 'matte', 8)
        for z in (65, 99, 135, 169, 195):
            body.box((x - 7, 15, z - 8), (x + 7, 25, z + 8), IRON, 'paint')
            body.lens((x, 14, z), 5, ICE, 'blue')
        # A cast manifold carries a row of lights above the door.
        body.plate((s * 97, 14, 232), 80, 24, 6, 128, IRON, 'metal')
        for dx in range(-24, 25, 12):
            body.lens((s * 97 + dx, 13, 232), 3.7, ICE, 'blue')
    for z in (30, 224):
        body.plate((0, -8, z), 397, 22, 5, 31, IRON, 'metal')
        body.plate((0, -9.4, z), 383, 8, 2, 3, BLACK, 'matte')
        for x in range(-176, 177, 16):
            body.beam((x - 5, -10, z - 5), (x + 5, -10, z + 5), 2.2, 4.3, YELLOW, axis=FRONT)
        for s in (-1, 1):
            body.plate((s * 199, -12, z), 14, 30, 4, 30, BRASS, 'metal')
    body.plate((0, -14, 235), 96, 38, 8, 57, NAVY)
    lettering(body, '09', (0, -17, 235), 3.94, 1.92, FROST, 'sign')
    for s in (-1, 1):
        body.lens((s * 35, -16, 235), 4, RED, 'alarm')
    at = (-112, 33, 243)
    body.lathe(at, UP, [(0, 18), (6, 20), (10, 17)], BLACK, 'paint')
    body.lathe(at, UP, [(10, 14), (25, 14), (31, 11), (33, 6)], RED, 'alarm')
    for z in (12, 21):
        body.lathe(at, UP, [(z, 14.3), (z + 1.5, 14.3)], BRASS, caps=False)
    monitor(body)
    return body


def shutter(side):
    body = Works()
    x = 49.6 * side
    body.plate((x, 0, 127), 98.4, 174, 5, 4, ZINC, 'metal')
    if side < 0:
        body.box((-4, 4, 41), (2, 4.9, 213), BLACK)
    body.plate((x, -3, 127), 93, 168, 8, 5, WHITE)
    body.plate((x + 2 * side, -5, 127), 78, 152, 12, 5, FROST)
    # Each leaf carries one half of the cooling mark across the seam.
    for angle in (-pi / 3, 0, pi / 3):
        dx, dz = cos(angle) * side, sin(angle)
        arm = np.array([dx, 0., dz])
        root = np.array([2.6 * side, -7.3, 160])
        body.rod([root, root + 37 * arm], 2.2, NAVY, 'paint')
        for k in (-1, 1):
            tip = root + 32 * arm + 9 * k * np.array([-dz, 0., dx])
            body.rod([root + 21 * arm, tip], 1.88, NAVY, 'paint')
    body.plate((30 * side, -7.5, 96), 51, 30, 6, 5, NAVY)
    body.plate((31 * side, -8.1, 96), 42, 11, 3, 2, BLACK, 'matte')
    for cx in (13, 47):
        body.lathe((cx * side, -8.1, 96), FRONT, [(0, 3.3), (1.2, 2.8)], BRASS, sides=6)
    for cx in (40, 59, 78):
        for z in (71, 190):
            body.lathe((cx * side, -5, z), FRONT, [(0, 2.7), (2, 2.7)], IRON, sides=6)
    for z in (83, 110, 144, 185):
        body.plate((x * 1.88, -9, z), 12, 20, 3, 14, BRASS, 'metal')
        body.lathe((x * 1.88, -9, z), FRONT, [(0, 3.5), (2, 3.2)], ZINC, sides=6)
    # The little frozen drips travel with the leaf when the seal splits.
    rng = np.random.default_rng(49 + side)
    for cx in np.linspace(8, 87, 14):
        r = rng.uniform(1.4, 3.4)
        length = rng.uniform(4, 17)
        body.lathe((side * cx, -6, 55), UP, [(-length, .36), (-3, r), (0, r * .83)],
                   FROST, 'glass', 6)
    return body


def lock():
    """The emergency dog slides out of the left keeper before turning upright."""
    body = Works()
    body.plate((0, -9, 0), 111, 16, 4, 8, (233, 83, 31))
    for s in (-1, 1):
        body.plate((s * 48, -10, 0), 19, 19, 4, 8, BRASS, 'metal')
        body.rod([(s * x, -11, 0) for x in (21, 43)], 1.76, AMBER, 'gold')
    body.lathe((0, 0, 0), FRONT, [(-4, 23), (12, 23), (15, 20), (16, 17)], BRASS, sides=36)
    body.lathe((0, 0, 0), FRONT, [(16, 16), (18, 16), (20, 14)], RUST, 'paint', 36)
    for i in range(6):
        a = pi * i / 3
        body.lathe((12 * cos(a), -20, 12 * sin(a)), FRONT, [(0, 2.1), (1.1, 2.)], ZINC, sides=6)
    body.lens((0, -21, 0), 6.3, RED, 'alarm')
    return body


def vapour():
    """A pressurised plume and ice pellets, modelled in the round."""
    body = Works()
    rng = np.random.default_rng(392)
    for i in range(7):
        a, b = np.meshgrid(np.linspace(0, 2 * pi, 18, endpoint=False), np.linspace(-1.51, 1.51, 11))
        scale = 1 + .13 * np.sin(3 * a + 4 * b + i) + .09 * np.cos(5 * a - 3 * b)
        r = (14 + 2 * i) * scale
        grid = np.dstack([np.cos(a) * np.cos(b), np.sin(a) * np.cos(b), np.sin(b)])
        at = np.array([i * 15, rng.uniform(-17, 14), rng.uniform(-15, 9) - i * 2])
        body.surface(at + r[:, :, None] * grid * (1.24, .9, .82), FROST, 'mist', closed=True)
    shards(body, rng.uniform((-4, -41, -28), (117, 21, 39), (65, 3)),
           rng.uniform((.37, .4, 1.), (1.6, 1.6, 3.), (65, 3)), FROST, 'glass')
    return body


def stylus():
    body = Works()
    body.lathe((0, 0, 0), FRONT, [(-1, 2.1), (0, 3.7), (.96, 3.6), (1.6, 1.8)], TRACE, 'trace', 16)
    return body


def models():
    yield 'Landing', approach()
    yield 'Flood', river()
    yield 'East', span(1)
    yield 'West', span(-1)
    yield 'Portal', portal()
    yield 'Spray', spray()
    yield 'Ash', ash()
    yield 'Freight', freight()
    yield 'LeftDoor', shutter(-1)
    yield 'RightDoor', shutter(1)
    yield 'Dog', lock()
    yield 'Plume', vapour()
    yield 'Nib', stylus()


# Key, RGB, reach, intensity. Distinct pools follow the gate and the monitor.
LAMPS = (
    ('Sodium', (255, 183, 88), 453, 1.48),
    ('Warning', (255, 59, 21), 247, 1.34),
    ('Coolant', (91, 217, 255), 297, 1.28),
    ('Pulse', (117, 255, 174), 88, .98),
)

# Order matches Crossing.txt. Coordinates are relative to the given distance
# in lane zero. No art depends on the initial positions before enabling.
PIECES = (
    ('Landing', 'Approach', (-150, 0, 0), 0),
    ('Flood', 'Water', (-150, 0, 32), 0),
    ('East', 'NearLane', (-150, 840, 64), 0),
    ('West', 'FarLane', (-150, 840, 64), 0),
    ('Portal', 'Gate', (-455, 48, 332), 0),
    ('Spray', 'EastSpray', (-20, 104, 0), 0),
    ('Spray', 'WestSpray', (-280, 104, 0), 180),
    ('Ash', 'Cinders', (-150, 0, 0), 0),
    ('Sodium', 'GateLight', (-150, -18, 358), 0),
    ('Warning', 'EastLamp', (190, -70, 182), 0),
    ('Warning', 'WestLamp', (-490, -70, 182), 0),
    ('Freight', 'ColdBox', (0, 0, 0), 0),
    ('LeftDoor', 'LeftSeal', (0, 0, 0), 0),
    ('RightDoor', 'RightSeal', (0, 0, 0), 0),
    ('Dog', 'Release', (0, -11, 96), 0),
    ('Plume', 'LeftJet', (0, -15, 96), 180),
    ('Plume', 'RightJet', (0, -15, 96), 0),
    ('Nib', 'Cursor', (-56, 11, 127), 0),
    ('Warning', 'Siren', (-112, 4, 270), 0),
    ('Coolant', 'Spill', (0, 51, 141), 0),
    ('Pulse', 'Beat', (-56, 9, 127), 0),
)


def made(out):
    """Build a complete set in a fresh mod. Never replace an existing file."""
    out = Path(out)
    files = {out / 'textures' / FOLDER / (name + '.dds'): raw for name, raw in textures()}
    forms = {}
    stats, lights, refs = [], [], []
    for title, body in models():
        name = 'FCCrossing' + title
        path = FOLDER / (title + '.nif')
        meshes = body.meshes()
        points = np.vstack([mesh.v for mesh in meshes])
        low = np.floor(points.min(0)).astype(int)
        high = np.ceil(points.max(0)).astype(int)
        fields = sub('EDID', name) + sub('OBND', P('<6h', *low, *high))
        fields += sub('MODL', str(path).replace('/', '\\'))
        forms[title] = FIRST + len(forms)
        stats.append(rec('STAT', forms[title], fields))
        files[out / 'meshes' / path] = nif.static(name, meshes)
    for title, rgb, reach, strength in LAMPS:
        fields = sub('EDID', 'FCCrossing' + title)
        fields += sub('OBND', P('<6h', -4, -4, -4, 4, 4, 4))
        fields += sub('DATA', P('<iI4BIffIf', -1, reach, *rgb, 0, 0, 1., 90., 0, 0.))
        fields += sub('FNAM', P('<f', strength))
        forms[title] = FIRST + len(forms)
        lights.append(rec('LIGH', forms[title], fields))
    for index, (key, label, (x, y, z), yaw) in enumerate(PIECES):
        refs.append(ref(REFERENCE + index, forms[key], (x, 1900 + y, z), yaw,
                        name='FCCrossing' + label, persist=True, flags=0x800))
    if any(path.exists() for path in files):
        raise FileExistsError('Crossing art already exists')
    for path, data in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as stream:
            stream.write(data)
    return b''.join(stats), b''.join(lights), b''.join(refs)
