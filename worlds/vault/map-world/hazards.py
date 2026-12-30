"""Night traffic for the truck cab. All coordinates are in game units.

Call made(out) on a new mod root. Append the returned STAT and LIGH rows
to their groups and the REFR rows to the persistent group of FCRoad.
Hazard.txt takes variant, distance to the bumper, lane shift and seconds.
The cars face south. The bumper is y=0, the tail is to the north.
"""
from collections import defaultdict
from math import cos, pi, radians, sin
from pathlib import Path
import struct

import numpy as np

import build as b
from wastes.classic import nif
from wastes.crosscountry.records import rec, ref, sub

P = struct.pack
FIRST = b.OWN | 0x1800
REFERENCE = b.OWN | 0x1810
AXLES = 71., 288.
RADIUS = 24.
GRIP = (90.4, -19.6, 88)
LENSES = (-53., 53.)
LENGTH = 365.
PANELS = 8
ADVANCE, OUTWARD = 26., 17.
KNOT = (65., 181., 83.)
GARAGE = Path(b.FOLDER) / 'NightRoad'

# The bleached car has one narrow gold belt. The stranded one has seen sand
# and sun, but somebody still polishes the wheel covers.
PORCELAIN = (249, 247, 237)
PATINA = (61, 146, 138)
CREAM = (223, 203, 153)
CHROME = (210, 222, 227)
STEEL = (109, 125, 126)
GOLD = (244, 181, 94)
BRASS = (165, 109, 52)
TYRE = (30, 32, 37)
BLACK = (19, 26, 32)
OXBLOOD = (117, 45, 39)
IVORY = (249, 239, 223)
RUBBER = (37, 41, 44)


def picture(label):
    return 'textures\\' + str(GARAGE / (label + '.dds')).replace('/', '\\')


def textures():
    """Mipped enamel, brightwork, glass and a repeat of the wedding lace."""
    side = 256
    line = (np.arange(side) + .5) / side
    u, v = np.meshgrid(line, line)
    grain = b.noise(side, 341) - .5
    fleck = np.random.default_rng(17).normal(size=(side, side))
    full = np.full_like(grain, 255.)
    flat = full * .5

    def surface(rgb, alpha=full):
        return b.dds(np.dstack([*rgb, alpha]))

    def normal(roughness, shine):
        nx = np.roll(grain, 1, 1) - np.roll(grain, -1, 1)
        ny = np.roll(grain, 1, 0) - np.roll(grain, -1, 0)
        return surface((flat + nx * roughness, flat + ny * roughness, full), full * shine)

    enamel = 252 + grain * 12 + fleck * 1.7
    rust = np.clip(15 * (grain + .12 * fleck - .27), 0, 1)
    chipped = (223 + grain * 76 + fleck * 5) * (1 - rust * .71)
    yield 'Pearl', surface((enamel,) * 3)
    yield 'RoadSalt', surface((chipped + 54 * rust, chipped, chipped - 15 * rust))
    yield 'Pearl_n', normal(21., .69)
    yield 'RoadSalt_n', normal(220., .28)
    yield 'Chrome_n', normal(8., .98)
    yield 'Rubber_n', normal(310., .06)

    light = np.full((8, 8, 4), 255.)
    yield 'Ivory', b.dds(light)
    light[:, :, 3] = 84
    yield 'Crystal', b.dds(light)

    # Tulle in the middle. A chain of eyelets, small five-petal flowers
    # and scalloped satin along both hems. The alpha survives minification.
    edge = np.minimum(u, 1 - u)
    mesh = np.cos(2 * pi * 24 * (u + v)) * np.cos(2 * pi * 24 * (u - v))
    holes = np.hypot((edge - .065) * 2, (v * 8 % 1 - .5) * .17)
    hem = edge < .023 + .011 * np.cos(2 * pi * 8 * v)
    border = hem | (np.abs(holes - .051) < .009) | (np.abs(edge - .105) < .007)
    a, c = (u * 4) % 1 - .5, (v * 2) % 1 - .5
    lace = np.hypot(a, c) < .15 + .07 * np.cos(5 * np.arctan2(a, c))
    coverage = np.where(border | lace, 249., 142 + mesh * 82)
    yield 'Veil', surface((full, 245 + 4 * mesh, 225 + 12 * mesh), coverage)


def finish(kind):
    """Paint and metal use native lit materials. Glass and tulle transmit."""
    # diffuse, relief, specular level, gloss, emission, alpha blend
    values = {
        'pearl': ('Pearl', 'Pearl_n', .68, 49., (.055, .065, .082), False),
        'worn': ('RoadSalt', 'RoadSalt_n', .23, 21., (0., 0., 0.), False),
        'metal': ('Ivory', 'Chrome_n', .96, 77., (.045, .055, .076), False),
        'matte': ('Pearl', 'Rubber_n', .07, 12., (0., 0., 0.), False),
        'glass': ('Crystal', 'Chrome_n', .88, 68., (.028, .053, .087), True),
        'beam': ('Ivory', 'Chrome_n', .84, 45., (2.3, 2.14, 1.78), False),
        'coal': ('Ivory', 'Chrome_n', .5, 30., (2.2, .91, .19), False),
        'tail': ('Ivory', 'Chrome_n', .64, 38., (.93, .048, .018), False),
        'tulle': ('Veil', 'Pearl_n', .09, 9., (.23, .24, .27), True),
    }
    colour, normal, shine, gloss, glow, blend = values[kind]
    return nif.Skin(picture(colour), picture(normal), shine=shine, gloss=gloss, glow=glow, blend=blend)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1.e-12)


def curve(knots, samples):
    """A smooth line through the design stations, with one tangent at each join."""
    path = np.asarray(knots, float)
    tangent = np.gradient(path, axis=0)
    f = np.linspace(0., len(path) - 1., samples)
    i = np.minimum(np.floor(f).astype(int), len(path) - 2)
    t = (f - i)[:, None]
    return (path[i] * ((1 + 2 * t) * (1 - t) ** 2)
            + path[i + 1] * (t ** 2 * (3 - 2 * t))
            + tangent[i] * (t * (1 - t) ** 2)
            - tangent[i + 1] * (t ** 2 * (1 - t)))


def rings(count, rows, closed):
    i = np.arange(count if closed else count - 1)
    start = count * np.arange(rows - 1)[:, None]
    a, b = (start + i).ravel(), (start + (i + 1) % count).ravel()
    return np.vstack((np.c_[a, b, b + count], np.c_[a, b + count, a + count]))


def frame(direction):
    """Parallel-transport a circular cross section around a bent tube."""
    tangent = unit(np.asarray(direction, float))
    seed = np.eye(3)[np.argmin(abs(tangent[0]))]
    across = []
    for vector in tangent:
        seed = unit(seed - vector * (vector @ seed))
        across.append(seed)
    return np.array(across), np.cross(tangent, across)


class Coachwork:
    """Batch by finish. A rivet or a length of trim adds no draw call."""

    def __init__(self):
        self.parts = defaultdict(list)

    def add(self, vertices, normals, triangles, colour, kind, uv=None):
        v = np.asarray(vertices, float)
        n = unit(np.asarray(normals, float))
        rgb = np.broadcast_to(colour, v.shape).astype(float) / 255.
        if kind == 'metal':
            # Cold sky, a dark horizon and earth along the lower rolled lip.
            sky = np.clip(.51 + .51 * n[:, 2:3], 0, 1)
            rgb *= (.34 + .66 * sky + .24 * np.exp(-((sky - .32) / .1) ** 2))
            rgb *= (.8, .9, 1.) + (1 - sky) * np.array((.28, .11, -.12))
        if uv is None:
            uv = (v[:, (0, 2)] + v[:, 1:2] * (.217, .638)) / 45.
        self.parts[kind].append((v, n, np.asarray(uv), np.clip(rgb, 0, 1), triangles))

    def surface(self, grid, colour, kind='matte', *, flip=False, closed=False, both=False, uv=None, caps=False):
        grid = np.asarray(grid, float)
        rows, count, _ = grid.shape
        v = grid.reshape(-1, 3)
        t = rings(count, rows, closed)
        if flip:
            t = t[:, ::-1]
        a, b, c = v[t].transpose(1, 0, 2)
        face = unit(np.cross(b - a, c - a))
        normals = np.zeros_like(v)
        for col in t.T:
            np.add.at(normals, col, face)
        shades = np.broadcast_to(colour, grid.shape).reshape(-1, 3)
        coords = None if uv is None else np.asarray(uv).reshape(-1, 2)
        self.add(v, normals, t, shades, kind, coords)
        if both:
            self.add(v, -normals, t[:, ::-1], shades, kind, coords)
        if caps:
            steps = np.arange(count)
            fan = np.c_[steps, (steps + 1) % count, steps * 0 + count]
            for k in (0, -1):
                ring = grid[k]
                middle = np.mean(ring, axis=0)
                front = unit(np.cross(ring[0] - middle, ring[1] - middle))
                forward = (k == -1) != flip
                normal = np.tile(front if forward else -front, (count + 1, 1))
                self.add(np.vstack((ring, middle)), normal, fan if forward else fan[:, ::-1], colour, kind)

    def rod(self, points, radius, colour=CHROME, kind='metal', sides=8, *, caps=True):
        line = np.array(points, float)
        tangent = np.gradient(line, axis=0)
        u, v = frame(tangent)
        angle = np.arange(sides) * 2 * pi / sides
        spokes = np.cos(angle)[None, :, None] * u[:, None] + np.sin(angle)[None, :, None] * v[:, None]
        radius = np.broadcast_to(radius, (len(line),))[:, None, None]
        self.surface(line[:, None] + spokes * radius, colour, kind, closed=True, caps=caps)

    def lathe(self, origin, axis, profile, colour, kind='metal', sides=24, *, caps=True):
        """One row per shoulder of a turned part, specified as (axial offset, radius)."""
        distances, radii = np.asarray(profile).T
        points = np.array(origin) + distances[:, None] * np.array(axis, float)
        unit_axis = np.asarray(axis, float)
        u, v = frame([unit_axis])
        theta = np.arange(sides) * 2 * pi / sides
        ring = np.cos(theta)[:, None] * u + np.sin(theta)[:, None] * v
        self.surface(points[:, None] + radii[:, None, None] * ring, colour, kind, closed=True, caps=caps)

    def box(self, low, high, colour, kind='matte'):
        m = b.box(low, high, (1., 1., 1.))
        self.add(m.v, m.n, m.t, colour, kind)

    def meshes(self):
        result = []
        for kind, batch in self.parts.items():
            v, n, uv, rgb, t = zip(*batch)
            start = np.cumsum([0] + [len(row) for row in v[:-1]])
            faces = np.vstack([tri + offset for tri, offset in zip(t, start)])
            result.append(nif.Mesh(finish(kind), np.vstack(v), np.vstack(n), np.vstack(uv),
                                   np.c_[np.vstack(rgb), np.ones(sum(map(len, v)))], faces))
        return result

def axle(body, y=0., z=0., old=False):
    """A rotating pair. Keep the whitewalls and three-wing hub covers with the tyres."""
    for side in (-1, 1):
        at = (side * 60., y, z)
        face = (side, 0, 0)
        body.lathe(at, face, [(-7, 14), (-7, 19), (-5.7, 23.5), (-4, RADIUS), (4, RADIUS),
                              (5.7, 23.5), (7.3, 19), (7.2, 13)], TYRE, 'matte', 40)
        for dx in (-3, 0, 3):
            body.lathe(at, face, [(dx - .3, 24.03), (dx + .3, 24.03)], BLACK, 'matte', 40, caps=False)
        body.lathe(at, face, [(7, 19.55), (7.64, 18.4), (7.68, 14.8)],
                   CREAM if old else IVORY, 'worn' if old else 'pearl', 40, caps=False)
        body.lathe(at, face, [(6.9, 14), (7.8, 13.9), (8, 13.3), (8, 11.9), (8.8, 11.6)],
                   OXBLOOD if old else CHROME, 'metal', 36)
        body.lathe(at, face, [(8.3, 11.4), (9, 10.2), (9.7, 7), (9.85, 3.6)], CHROME, sides=36)
        body.lathe(at, face, [(9.84, 3.84), (10.1, 3.5), (10.28, 2.2)], GOLD, sides=18)
        for phase in range(3):
            angle = 2 * pi * phase / 3
            path = [(side * (70 - i * .52), y + r * sin(angle + i * .18),
                     z + r * cos(angle + i * .18)) for i, r in enumerate((3., 6.7, 10.1))]
            body.rod(path, (1., .84, .23), CHROME, sides=6)


def shells(body, paint, finish):
    """Rolled fenders. The sill ends at the wheel openings instead of hiding the tyres."""
    lip = 28.8 * np.sin(np.linspace(-pi / 2, pi / 2, 27))
    y = np.unique(np.r_[np.linspace(16, 356, 83), AXLES[0] + lip, AXLES[1] + lip])
    width = np.interp(y, [16, 21, 32, 64, 106, 183, 245, 286, 335, 351, 356],
                      [60, 64, 68, 69.7, 67, 66, 67.2, 70.5, 69, 65, 57])
    height = np.interp(y, [16, 48, 90, 136, 256, 306, 356], [60, 65, 66.5, 70, 70, 68, 64])
    nearest = np.minimum(abs(y - AXLES[0]), abs(y - AXLES[1]))
    bottom = np.where(nearest <= 28.8, 24 + np.sqrt(np.maximum(0, 28.8 ** 2 - nearest ** 2)), 13.)
    body.box((-49, 22, 11), (49, 349, 32), BLACK)
    for side in (-1, 1):
        rows = []
        for w, p, z, sill in zip(width, y, height, bottom):
            rows.append([(side * (w - inset), p, sill + h * (z - sill)) for inset, h in
                         ((6., 0.), (2., .02), (.2, .10), (-.3, .55), (.1, .78),
                          (1., .91), (2.8, .98), (6., 1.))])
        body.surface(rows, paint, finish, flip=side > 0)
        top = np.stack([np.c_[side * (width - 6), y, height], np.c_[side * (width - 10), y, height + .9],
                        np.c_[side * np.full_like(y, 42), y, height + .4]], axis=1)
        body.surface(top, paint, finish, flip=side > 0)
        # The thin line catching the light over each wheel is separate from the rubber.
        for centre in AXLES:
            a = np.linspace(-pi / 2, pi / 2, 31)
            sy = centre + 28.8 * np.sin(a)
            arch = np.c_[side * (np.interp(sy, y, width) - .3), sy, 24 + 28.8 * np.cos(a)]
            body.rod(arch, 1.05, CHROME)
            inner = arch.copy()
            inner[:, 0] = side * 48
            body.surface(np.stack((arch, inner), axis=1), BLACK, 'matte', both=True)
        body.rod([(side * 65, 103, 16), (side * 65, 173, 15), (side * 67, 256, 16)], 1.45)
        strip = np.c_[side * (width + .15), y, 60.5 - 3 * np.sin((y - 26) / 71)]
        body.rod(strip, 1.55)
        body.rod(strip + (0, 0, -2), .63, GOLD)
        for p in (134., 210., 273.):
            w = side * np.interp(p, y, width)
            body.rod([(w * .98, p, 65), (w + side * .28, p - 1, 49),
                      (w, p - 1, 32), (w * .98, p - 4, 19)], .39, BLACK, 'matte', 5)
        for p in (193., 254.):
            w = side * np.interp(p, y, width)
            body.rod([(w, p - 6, 55), (w + 2 * side, p - 4, 55),
                      (w + 2 * side, p + 5, 55), (w, p + 6, 55)], .88)
            body.lathe((w, p + 4, 52.5), (side, 0, 0), [(0, 1.25), (1, .95)], CHROME, sides=10)
        # A little upsweep at the tail with an inset red bullet lens.
        tab = curve([(side * 65, 231, 58), (side * 68, 286, 66), (side * 66, 340, 75),
                     (side * 64, 356, 76)], 26)
        fin = np.stack((tab - (0, 0, 17), tab, tab - (side * 10, 0, 9)), axis=1)
        body.surface(fin, paint, finish, both=True)
        body.rod(tab, 1.12)
        body.lathe((side * 61, 352, 61), (0, 1, 0), [(0, 7), (6, 7.8), (8, 6.2)], CHROME)
        body.lathe((side * 61, 352, 61), (0, 1, 0), [(8, 6.3), (11, 5.1), (14, .8)], (235, 40, 24), 'tail')
    body.box((-57, 348, 16), (57, 356, 63), paint, finish)
    body.rod([(-66, 347, 23), (-61, 361, 24), (0, 362, 24),
              (61, 361, 24), (66, 347, 23)], 4.3)


def bonnet(body, raised, paint, finish):
    """A crowned single pressing, opening on hinges at the base of the windshield."""
    def point(x, y, depth=0.):
        z = np.interp(y, [16, 48, 90, 136, 256, 306, 356], [60, 65, 66.5, 70, 70, 68, 64])
        z += .6 + (1 - (x / 43.) ** 2) * max(1.3, 4.75 - .025 * abs(y - 61)) + depth
        if raised and y <= 137:
            # Rotate about a horizontal cowl hinge.
            angle = radians(-59)
            dy, dz = y - 137, z - 71
            y = 137 + dy * cos(angle) - dz * sin(angle)
            z = 71 + dy * sin(angle) + dz * cos(angle)
        return x, y, z

    xs = np.linspace(-42.6, 42.6, 25)
    ys = np.linspace(16, 137, 22)
    body.surface([[point(x, y) for x in xs] for y in ys], paint, finish)
    body.surface([[point(x, y) for x in xs] for y in np.linspace(137.2, 356, 24)], paint, finish)
    body.rod([point(0, y, .43) for y in ys], 1.12)
    for x in (-42.7, 42.7):
        body.rod([point(x, y, -.12) for y in ys], .92, CHROME)
    # Swept chrome ornament and amber centre, with no marque.
    body.rod([point(0, y, h) for y, h in ((31, 1), (29, 5), (20, 6), (16, 6.5))],
             (1.68, 1.4, 1., .3), GOLD)
    for side in (-1, 1):
        body.rod([point(x * side, y, h) for x, y, h in ((0, 21, 6), (5, 27, 6), (11, 36, 9))],
                 (1., 1.4, .24))
    if not raised:
        body.surface([[(x, 15.78, 59.8) for x in xs],
                      [point(x, 16, -.42) for x in xs]], paint, finish)
        body.rod([point(x, 16, -.29) for x in xs], .43, STEEL)
        return

    body.surface([[point(x, y, -2) for x in xs] for y in ys], (65, 88, 81), 'worn', flip=True)
    for x in (-42., 42.):
        body.surface([[point(x, y), point(x, y, -2)] for y in ys], paint, finish, both=True)
    for y in (16, 137):
        body.surface([[point(x, y) for x in xs], [point(x, y, -2) for x in xs]], paint, finish, both=True)
    for side in (-1, 1):
        path = [(side * x, y) for x, y in ((1, 23), (32, 23), (36, 29), (36, 117), (33, 128), (0, 128))]
        body.rod([point(x, y, -3) for x, y in path], 2.16, (81, 104, 93), 'worn')
        body.rod([point(side * x, y, -3) for x, y in ((31, 116), (18, 90), (5, 67), (0, 32))],
                 2.22, (94, 115, 99), 'worn')
        for y in range(34, 122, 17):
            body.rod([point(36 * side, y, -4), point(36 * side, y, -5.8)], 1.03, STEEL, sides=6)
    body.rod([point(-26, 37, -4), (-40, 48, 62), (-42, 52, 57)], .77, GOLD)
    body.rod([point(x, 17, d) for x, d in ((-4, -1), (-4, -6), (4, -6), (4, -1))], .8)

def engine(body):
    """The pulled lead ends above the left bank, well inside the lantern's light."""
    body.box((-44, 20, 25), (44, 135, 32), BLACK)
    body.box((-43, 128, 29), (43, 137, 69), (68, 76, 69), 'worn')
    for side in (-1, 1):
        # Stamped inner fenders, with a turned lip and radial ribs over the tyres.
        ys = np.linspace(23, 134, 26)
        wells = []
        for y in ys:
            top = np.interp(y, [16, 48, 90, 136], [60, 65, 66.5, 70])
            well = 12 * np.exp(-((y - 71) / 32) ** 2)
            wells.append([(42 * side, y, top), (40 * side, y, top - 2),
                          (38 * side, y, 40 + well), (34 * side, y, 32)])
        body.surface(wells, (50, 92, 86), 'worn', both=True)
        body.rod([row[0] for row in wells], .84, STEEL)
        for row in wells[3:-1:4]:
            body.rod(row, .84, (65, 103, 93), 'worn', 6)
    body.box((-33, 29, 25), (33, 36, 56), STEEL)
    for x in range(-31, 33, 3):
        body.box((x, 35, 33), (x + 1, 37, 57), BLACK)
    body.rod([(-34, 33, 57), (34, 33, 57)], 2.2, STEEL)
    body.lathe((-16, 33, 58), (0, 0, 1), [(0, 3), (2, 3.4), (3, 2.6)], GOLD, sides=14)
    body.box((-18, 54, 30), (18, 112, 54), (132, 67, 48), 'worn')
    for side in (-1, 1):
        body.rod([(side * 18, 52, 54), (side * 18, 56, 54), (side * 18, 110, 54),
                  (side * 18, 115, 54)], (5, 8, 8, 5), (139, 151, 142), 'metal', 10)
        for n in range(6):
            y = 61 + 8 * n
            body.rod([(side * 12, y, 58), (side * 17, y, 62.2), (side * 23, y, 60.8)],
                     .92, STEEL, 'metal', 6)
            body.rod([(side * 24, y, 53), (side * 29, y, 46), (side * 28, y + 4, 36)],
                     2., (123, 84, 61), 'worn', 8)
    drum = (0, 85, 55)
    body.lathe(drum, (0, 0, 1), [(0, 10), (6, 13), (8, 17), (12, 17), (14, 15), (16, 7)], BLACK, 'matte', 30)
    body.lathe(drum, (0, 0, 1), [(13, 17.2), (14, 16.9), (16.2, 8)], STEEL, sides=30)
    body.lathe(drum, (0, 0, 1), [(16, 3), (17.1, 2.2)], GOLD, sides=14)
    body.rod(curve([(-6, 36, 53), (-5, 46, 63), (1, 58, 65), (4, 73, 55)], 19), 2.75, RUBBER, 'matte')
    body.box((-41, 65, 41), (-27, 91, 61), (42, 44, 41))
    for y in (70, 85):
        body.lathe((-34, y, 61), (0, 0, 1), [(0, 2.5), (3.5, 2.1)], BRASS, sides=12)
    # A deliberate gap at the copper terminal.
    body.rod(curve([(-32, 86, 64), (-34, 105, 70), (-15, 115, 64), (-4, 106, 59)], 25),
             1.36, RUBBER, 'matte')
    body.rod(curve([(-20, 109, 61), (-28, 103, 75), (-26, 81, 77), (-36, 61, 72),
                    (-32, 51, 68)], 31), 1.32, (231, 52, 29), 'pearl')
    body.lathe((-32, 51, 68), (0, -1, 0), [(-1, 1.5), (3, 1.64), (4, 1.1)], GOLD, sides=12)
    body.lathe((33, 96, 42), (0, 0, 1), [(0, 4), (12, 4), (13, 6), (19, 6), (20, 4.4)],
               (138, 66, 43), 'worn', 16)
    for n in range(4):
        y = 64 + n * 11
        line = [(33, 93 + n * 2, 62), (34, 92 + n * 2, 68), (30, y, 66),
                (25.7, y, 60), (25.7, y, 57)]
        body.rod(curve(line, 16), .72, RUBBER, 'matte', 6)
        body.rod([(25.7, y, 59), (24.2, y, 54)], 1.3, CREAM, 'worn', 6)
    body.rod(curve([(15, 35, 52), (20, 47, 62), (33, 50, 62), (34, 68, 50)], 21),
             2., (77, 83, 73), 'matte')
    for x in (-38, 38):
        body.rod([(x, 133, 46), (x, 123, 65), (x, 123, 70)], 1.59, BRASS)


def nose(body, old, paint, finish):
    """Inset grille, two sealed beams and a single pressed bumper curling to each wheel."""
    body.box((-61, 16, 15), (61, 26, 60), paint, finish)
    body.box((-40, 13, 31), (40, 16, 54), BLACK)
    surround = [(-39, 11, 50), (-36, 10, 54), (-27, 9.25, 55), (0, 8.6, 56),
                (27, 9.25, 55), (36, 10, 54), (39, 11, 50), (37, 11, 34),
                (31, 10, 32), (0, 8, 32), (-31, 10, 32), (-37, 11, 34), (-39, 11, 50)]
    body.rod(surround, 1.77)
    for x in range(-33, 34, 6):
        top = 53.2 - .0017 * x * x
        body.rod([(x, 12, 33), (x, 10.2, 36), (x, 10.2, top - 2), (x, 12, top)],
                 (.68, 1.21, 1.21, .68), STEEL if old else CHROME, sides=6)
    for z in (36, 40, 44, 48, 52):
        body.rod([(-38, 11, z), (-24, 9, z), (0, 8, z), (24, 9, z), (38, 11, z)], .61)
    body.rod([(-43, 11, 45), (-28, 8, 45), (0, 5.5, 41), (28, 8, 45), (43, 11, 45)],
             (.6, 1.52, 2.2, 1.52, .6))
    body.lathe((0, 8, 42), (0, -1, 0), [(0, 6.8), (4, 6), (5, 5)], GOLD)
    body.lathe((0, 8, 42), (0, -1, 0), [(5, 4.9), (5.5, 4)], PATINA if old else OXBLOOD)
    body.rod([(-3, 2.3, 42), (0, 2.3, 39), (3, 2.3, 42)], .62, GOLD, sides=6)

    bar = curve([(-65, 37, 25), (-64, 17, 25), (-57, 9, 25), (-39, 6, 25),
                 (0, 5, 25), (39, 6, 25), (57, 9, 25), (64, 17, 25), (65, 37, 25)], 49)
    body.rod(bar, 5., sides=12)
    body.rod(bar + (0, .4, -4.5), 2.72, STEEL, sides=10)
    for x in LENSES:
        side = np.sign(x)
        body.rod([(side * 32, 6, 15), (side * 32, 3.5, 20), (side * 32, 3, 31),
                  (side * 32, 6, 33)], (2., 2.4, 2.45, 1.4), CHROME, sides=10)
        at, front = (x, 24, 50), (0, -1, 0)
        body.lathe(at, front, [(-17, 14), (0, 15.8), (7, 15.1), (11, 13.1)], paint, finish, 36)
        body.lathe(at, front, [(10, 13.3), (13, 13.8), (15.5, 12), (15, 10)], CHROME, sides=40)
        body.lathe(at, front, [(14.85, 10.4), (15.25, 10.1), (15.65, 9.6)], RUBBER, 'matte', 36)
        body.lathe(at, front, [(15.45, 9.76), (16, 8.9), (17, 6.6), (17.7, 3), (17.8, .8)],
                   (151, 168, 161) if old else (255, 249, 221), 'metal' if old else 'beam', 36)
        for dx in range(-8, 9, 2):
            length = np.sqrt(9.2 ** 2 - dx ** 2)
            strip = [(x + dx, 6.05 + .025 * (dx * dx + dz * dz), 50 + dz)
                     for dz in np.linspace(-length, length, 9)]
            body.rod(strip, .19, STEEL if old else (253, 225, 167), 'metal', 5)
        body.lathe((x, 17, 33), front, [(0, 4.35), (5, 4.6), (6, 4)], CHROME)
        body.lathe((x, 17, 33), front, [(6, 3.8), (7.8, 2.9), (8, 1.9)],
                   (210, 91, 31), 'worn' if old else 'coal')
    # Enamel number plate with stamped screw heads.
    body.box((-13, -.32, 14), (13, 2., 25.8), CHROME, 'metal')
    body.box((-12.3, -.53, 14.7), (12.3, -.33, 25.2), (24, 57, 68), 'pearl')
    for x in (-10, 10):
        body.rod([(x, -.6, 24), (x, -1.2, 24)], .56, CHROME, sides=6)
    for offset, digit in zip((-9, -4, 1, 6), '2077' if not old else '7319'):
        strokes = ((0, 0, 3, 0), (3, 0, 3, 2.8), (3, 2.8, 3, 5.6), (0, 5.6, 3, 5.6),
                   (0, 2.8, 0, 5.6), (0, 0, 0, 2.8), (0, 2.8, 3, 2.8))
        for code in {'0': '012345', '1': '12', '2': '02356', '3': '01236', '7': '123', '9': '012346'}[digit]:
            x0, z0, x1, z1 = strokes[int(code)]
            body.rod([(offset + x0, -.8, 16 + z0), (offset + x1, -.8, 16 + z1)],
                     .32, CREAM, 'pearl', 5)

def cabin(body, old, paint, finish):
    """Continuous glazing with individual posts, reveals, wipers and bench seats."""
    roof = CREAM if old else PORCELAIN
    spans = np.linspace(-1, 1, 33)

    def pane(t, s, rear):
        # Bullnose windshield bows into the wind, tucked under the roof cap.
        w = 58.2 - 8.8 * t
        y = (293 - 31 * t if rear else 134 + 31 * t) + (-1 if rear else 1) * (12 - 4 * t) * s ** 2
        z = (71.5 + 33.8 * t) - (2.1 + 1.5 * t) * s ** 2
        return w * s, y, z

    for rear in (False, True):
        grid = [[pane(t, s, rear) for s in spans] for t in np.linspace(0, 1, 12)]
        body.surface(grid, (108, 160, 179), 'glass', flip=rear, both=True)
        for edge in (grid[0], grid[-1]):
            body.rod(edge, 1.43)
        if not rear:
            if old:
                body.rod([pane(t, 0, False) for t in (0, .5, 1)], .98)
            for side in (-1, 1):
                hinge = np.array(pane(.05, .55 * side, False))
                joint = np.array(pane(.32, .33 * side, False)) + (0, -1.7, 0)
                body.rod([hinge, joint], .63, STEEL, sides=6)
                blade = [np.array(pane(t, (1.04 - 2.1 * t) * side, False)) + (0, -1.6, 0)
                         for t in (.13, .23, .32, .43)]
                body.rod(blade, .61, BLACK, 'matte', 5)

    def side_window(side, t, along):
        first = np.array(pane(t, side, False))
        last = np.array(pane(t, side, True))
        point = first * (1 - along) + last * along
        point += np.sin(pi * along) * np.array([side * (3. - t), 0, 1.8 * t])
        return point

    for side in (-1, 1):
        for rear in (False, True):
            lip = [pane(t, side, rear) for t in np.linspace(0., 1., 9)]
            body.rod(lip, 2.53 if rear else 1.91, roof, finish, 9)
            body.rod(np.array(lip) + (side * 1.56, 0, 0), .88)
        for edge in (0, 1):
            lip = [side_window(side, edge, s) for s in np.linspace(0, 1, 17)]
            body.rod(lip, 1.52)
        for start, end in ((0., .46), (.46, 1.)):
            if not old and side == 1 and start == 0:
                continue
            pane_grid = [[side_window(side, t, s) for s in np.linspace(start, end, 10)]
                         for t in np.linspace(.02, 1, 8)]
            body.surface(pane_grid, (112, 139, 150), 'glass', both=True)
        body.rod([side_window(side, t, .46) for t in np.linspace(0, 1, 7)], 1.83, STEEL)
        # A triangular rear sail and the little front quarterlights.
        for a, c in ((.96, .84), (.09, .04)):
            post = [side_window(side, t, a + t * (c - a)) for t in np.linspace(0, 1, 6)]
            body.rod(post, 1.17)
            if a > .5:
                body.surface([[side_window(side, t, a + t * (c - a)), side_window(side, t, 1.)]
                              for t in np.linspace(0, 1, 6)], roof, finish, both=True)
        mount = [(side * 60, 151, 69), (side * 66, 155, 78), (side * 73, 158, 81)]
        body.rod(mount, (1.74, 1.16, 1.44))
        body.lathe(mount[-1], (0, 1, 0), [(-2, 1.), (-1.3, 4.2), (0, 5.1), (1.3, 4.8)], CHROME)
        body.lathe(mount[-1], (0, 1, 0), [(1.3, 4.15), (1.6, 4.1)], (98, 134, 146))
    body.rod([(56, 128, 70), (56, 129, 77), (56, 137, 123)], (1.02, .54, .17), sides=6)

    # Shallow compound-curved roof and a narrow rain channel.
    def crown(t, s):
        front, back = np.array(pane(1., s, False)), np.array(pane(1., s, True))
        peak = sin(t * pi) ** .6
        return front * (1 - t) + back * t + np.array((s * peak * 2., 0., (7.4 - 1.8 * s * s) * peak))

    grid = [[crown(t, s) for s in spans] for t in np.linspace(0, 1, 19)]
    body.surface(grid, roof, finish, both=True)
    for side in (-1, 1):
        channel = [crown(t, side) for t in np.linspace(0, 1, 19)]
        body.rod(channel, 1.45, roof, finish)
        drip = [side_window(side, 1., t) for t in np.linspace(0, 1, 19)]
        body.surface(np.stack([drip, channel + np.array((0, 0, .5))], axis=1), roof, finish, both=True)

    for y in (198., 261.):
        colour = (93, 85, 61) if old else OXBLOOD
        body.rod([(-52, y, 76), (-48, y, 76), (48, y, 76), (52, y, 76)],
                 (4.5, 9, 9, 4.5), colour, 'matte', 14)
        body.rod([(-49, y - 3, 83), (0, y - 3, 83), (49, y - 3, 83)], .69, CREAM, 'matte')
        for x in range(-42, 43, 7):
            body.rod([(x, y - 7.9, 72), (x, y - 9, 76), (x, y - 8.3, 79)], .4, BLACK, 'matte', 5)
    body.rod([(-50, 153, 71), (50, 153, 71)], 3.8, BLACK, 'matte')
    wheel = [(27 + 11 * cos(a), 169 + 2 * sin(a), 81 + 10 * sin(a)) for a in np.linspace(0, 2 * pi, 26)]
    body.rod(wheel, .97, IVORY if not old else BLACK, 'matte', caps=False)
    body.rod([(27, 146, 76), (27, 169, 81)], 1.44, BLACK, 'matte')
    body.rod([wheel[0], (27, 169, 81), wheel[12]], .64)
    body.rod([(0, 165, 104), (0, 170, 97)], .51)
    body.box((-6.3, 168, 94.6), (6.3, 170, 98.6), STEEL, 'metal')


def carriage(old):
    body = Coachwork()
    paint, surface = (PATINA, 'worn') if old else (PORCELAIN, 'pearl')
    shells(body, paint, surface)
    cabin(body, old, paint, surface)
    nose(body, old, paint, surface)
    bonnet(body, old, paint, surface)
    if old:
        engine(body)
        for centre in AXLES:
            axle(body, centre, RADIUS, old=True)
        shoulder(body)
    else:
        bouquet(body)
    return body


def shoulder(body):
    """A compacted gravel pull-off. Its skirts sink into the roadside ditch."""
    across = np.linspace(-112, 112, 25)
    along = np.linspace(-110, 518, 39)
    pad = []
    g = np.random.default_rng(44)
    for y in along:
        section = []
        for x in across:
            shoulder = 80 + 6 * sin(y / 50) + 4 * cos(y / 22 + x / 51)
            rough = np.hypot(x / shoulder, (y - 185) / 270)
            fall = np.clip(max((rough - 1) * 2, (abs(x) - shoulder) / 29,
                               (-y - 22) / 78, (y - 374) / 127), 0, 1)
            section.append((x, y, g.uniform(-.41, .09) - 57 * fall))
        pad.append(section)
    body.surface(pad, (115, 94, 71), 'worn')
    for _ in range(102):
        x = g.uniform(-76, 76)
        y = g.uniform(-31, 372)
        if abs(x) < 61 and y > 17 or np.hypot(x / 71, (y - 185) / 270) > .995:
            continue
        size = g.uniform(.4, 1.9)
        body.lathe((x, y, -.65), (0, 0, 1), [(-1, size), (.2, size * 1.2), (size * .8, .3)],
                   (132, 109, 78), 'worn', 5)


def bouquet(body):
    """Fabric roses and two satin loops caught in the open passenger window."""
    anchor = np.array(KNOT)
    for n in range(5):
        a = 2 * pi * n / 5
        flower = anchor + (1, 5.6 * sin(a), 6.2 * cos(a))
        for petals, size in ((6, 4.7), (4, 2.7)):
            for k in range(petals):
                r = 2 * pi * k / petals + a
                direction = np.array([.45, cos(r), sin(r)])
                body.rod([flower, flower + .72 * size * direction, flower + size * direction + (1.8, 0, 0)],
                         (.8, 1.86, .52), IVORY if petals == 6 else (233, 183, 142), 'pearl', 6)
    for side in (-1, 1):
        ribbon = curve([anchor, anchor + (3, 10 * side, 7), anchor + (4, 12 * side, 12),
                        anchor + (1, 4 * side, 11), anchor], 21)
        body.rod(ribbon, .63, GOLD, 'pearl', 6)


def lantern():
    """Oil, brass and a wire guard, hanging below the origin at the top of the bail."""
    part = Coachwork()
    up = (0, 0, 1)
    centre = (0, 0, 0)
    part.lathe(centre, up, [(-32, 7.1), (-31, 8.2), (-30, 8.5), (-28, 7.8),
                            (-27, 6.3), (-26, 6.3), (-25, 3.1)], (145, 48, 24), 'worn')
    part.lathe(centre, up, [(-29, 8.36), (-28.6, 8.32)], BRASS, caps=False)
    part.lathe(centre, up, [(-26, 4.2), (-23.7, 3.3), (-22.9, 1.6)], GOLD)
    part.lathe(centre, up, [(-23, 3.4), (-22, 5.9), (-20, 6.5),
                            (-17, 6.4), (-13, 5.1), (-11, 4.8)], (255, 193, 79), 'glass')
    part.lathe(centre, up, [(-23, 1.7), (-20.4, 3.6), (-18, 3.3), (-16, 1.9), (-12.4, .36)],
               (255, 214, 114), 'coal')
    part.lathe(centre, up, [(-12, 6.9), (-11.4, 7.6), (-10.1, 6.2), (-9.9, 4.4),
                            (-8, 4.3), (-7.1, 5.6), (-6.5, 2.6)], (168, 77, 38), 'metal')
    for side in (-1, 1):
        rail = [(0, 0, 0), (6 * side, 0, -1), (9 * side, 0, -4),
                (9.5 * side, 0, -11), (8.65 * side, 0, -15)]
        part.rod(curve(rail, 17), .52, BRASS)
        grip = [(side * x, 0, z) for x, z in ((4, -8), (8, -10), (9, -17), (8, -25), (6, -29))]
        part.rod(curve(grip, 20), 1.06, (142, 69, 31), 'metal')
        for turn in (-1., 1.):
            wire = [(6.8 * cos(a), side * 6.8 * sin(a), -17 + turn * 10 * (a / pi - .5))
                    for a in np.linspace(0, pi, 15)]
            part.rod(wire, .32, GOLD, sides=6)
    part.rod([(-3, 0, -.22), (3, 0, -.22)], .92, RUBBER, 'matte')
    part.rod([(5.8, -4.1, -27.4), (8, -6., -25.9)], 1.73, GOLD)
    return part


def veil(index):
    """A widening run of cut lace. Each joint lies across X at an edge.

    The hems continue between panels in the same texture phase. A small
    overlap keeps the cloth closed while the adjoining folds turn.
    """
    body = Coachwork()
    strip = np.linspace(-1., 1., 29)
    rows, uv, colour = [], [], []
    for t in np.linspace(0., 1., 9):
        along = index + t
        u = along / PANELS
        width = 2.4 + 32 * u ** .63
        flutter = 2.7 * np.sin(strip * 3.1 * pi + along * 1.31)
        gather = (1.1 + u * 2.6) * np.cos(strip * 4.8 * pi - 1.7 * along)
        z = (flutter + gather) * (.18 + .82 * sin(pi * t))
        # Scallops and a slightly ragged end keep the free edge out of a straight line.
        scallops = (np.cos(strip * 4 * pi) - 2.1 * strip ** 2) * 3.65 * u ** 22
        x = OUTWARD * t + strip * width
        y = np.full_like(strip, ADVANCE * t) + scallops
        if index and t == 0:
            y -= 1.45
            x -= 1.45 * OUTWARD / ADVANCE
        rows.append(np.c_[x, y, z])
        uv.append(np.c_[(1 + strip) * .5, np.full_like(strip, along * .5)])
        colour.append(np.array(IVORY) * (.9 + .1 * np.sin(strip * 4.8 * pi - 1.7 * along))[:, None])
    body.surface(rows, colour, 'tulle', both=True, uv=uv)
    for side in (0, -1):
        edge = np.asarray(rows)[:, side]
        body.rod(edge, .58, IVORY, 'pearl', 6, caps=False)
        edging = np.asarray(rows)[:, 1 if side == 0 else -2]
        body.rod(edging, .21, GOLD, 'metal', 5, caps=False)
    if index == PANELS - 1:
        body.rod(rows[-1], .52, IVORY, 'pearl', 6)
    return body

def models():
    yield 'PullOff', carriage(True)
    yield 'Lantern', lantern()
    yield 'WhiteCar', carriage(False)
    wheels = Coachwork()
    axle(wheels)
    yield 'Axle', wheels
    for index in range(PANELS):
        yield f'Veil{index}', veil(index)


def lights():
    rows = []
    for offset, name, rgb, reach, strength, flags in (
            (12, 'Oil', (255, 148, 58), 388, 1.38, 0x40),
            (13, 'Headlight', (255, 238, 201), 264, 1.22, 0)):
        body = sub('EDID', 'FCRoad' + name)
        body += sub('OBND', P('<6h', -4, -4, -4, 4, 4, 4))
        body += sub('DATA', P('<iI4BIffIf', -1, reach, *rgb, 0, flags, 1., 90., 0, 0.))
        body += sub('FNAM', P('<f', strength))
        rows.append(rec('LIGH', FIRST + offset, body))
    return b''.join(rows)


def references():
    """Start on the same stretch of highway, disabled, before the first command."""
    d = 1900.
    rows = [(0, 'Stopped', (178, d, 0), 8),
            (1, 'Lamp', (GRIP[0], d + GRIP[1], GRIP[2]), 0),
            (12, 'Flame', (GRIP[0], d + GRIP[1], GRIP[2] - 18), 0),
            (2, 'Car', (-300, d, 0), 0),
            (3, 'Steer', (-300, d + AXLES[0], RADIUS), 0),
            (3, 'Drive', (-300, d + AXLES[1], RADIUS), 0)]
    for n, x in enumerate(LENSES):
        rows.append((13, f'Beam{n}', (-300 + x, d + 4, 50), 0))
    for n in range(PANELS):
        at = (-300 + KNOT[0] + n * OUTWARD, d + KNOT[1] + n * ADVANCE, KNOT[2])
        rows.append((4 + n, f'Lace{n}', at, 0))
    return b''.join(ref(REFERENCE + n, FIRST + base, at, yaw, name='FCHazard' + title,
                        persist=True, flags=0x800)
                    for n, (base, title, at, yaw) in enumerate(rows))


def made(out):
    """Write only our new artwork under a mod root. No legacy meshes or art inputs."""
    out = Path(out)
    files = {out / 'textures' / GARAGE / (name + '.dds'): raw for name, raw in textures()}
    stats = []
    for n, (title, body) in enumerate(models()):
        name = 'FCRoad' + title
        path = GARAGE / (title + '.nif')
        meshes = body.meshes()
        points = np.vstack([mesh.v for mesh in meshes])
        low = np.floor(points.min(0)).astype(int)
        high = np.ceil(points.max(0)).astype(int)
        fields = sub('EDID', name) + sub('OBND', P('<6h', *low, *high))
        fields += sub('MODL', str(path).replace('/', '\\'))
        stats.append(rec('STAT', FIRST + n, fields))
        files[out / 'meshes' / path] = nif.static(name, meshes)
    if any(path.exists() for path in files):
        raise FileExistsError('Road encounter art already exists')
    for path, raw in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as stream:
            stream.write(raw)
    return b''.join(stats), lights(), references()
