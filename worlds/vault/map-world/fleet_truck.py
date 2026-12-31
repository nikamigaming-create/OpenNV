"""Fleet 77 in the yard, built entirely from authored shapes and paint.

The cab looks north (+Y). The anchor is at ground level under the cab.
Dimensions are in New Vegas units, 70 per metre. Door, engine and rear
service panels keep their own activation identities across all repairs.
"""
from math import cos, pi, sin
from pathlib import Path
import struct

import numpy as np
from PIL import Image, ImageDraw

import build as b
from hazards import Coachwork, curve
from wastes.crosscountry.records import group, rec, sub


BASE = b.OWN | 0x1940
HERE = b.OWN | 0x1960
DOOR, ENGINE, REAR = HERE + 1, HERE + 2, HERE + 3
ORIGIN = (0, 0, 0)
CONTROLS = {
    1: ("Fleet 77 - Driver's door", (-77, 14, 108)),
    2: ('Fleet 77 - Engine', (0, 174, 90)),
    3: ('Fleet 77 - Rear service panel', (0, -278, 92)),
}
FOLDER = Path(b.FOLDER) / 'Fleet77'
TEAL = (56, 125, 118)
RED = (166, 53, 33)
TRIM = (225, 210, 166)
CHROME = (205, 216, 215)
GOLD = (233, 169, 77)
STEEL = (78, 93, 93)
MOTOR = (54, 70, 70)
GLASS = (104, 151, 161)
RUBBER = (32, 34, 33)
BLACK = (18, 23, 24)
BRICK = (115, 44, 30)
BROWN = (113, 78, 50)
RUST = (141, 75, 36)
FROST = (178, 213, 221)
SNOW = (234, 242, 234)
WHITE = (255, 255, 255)
UP = (0, 0, 1)


def badge():
    """A hand-lettered cream and red enamel shield, with a stencilled 77."""
    image = Image.new('RGB', (256, 256), TEAL)
    pen = ImageDraw.Draw(image)
    for inset, ink in ((4, TRIM), (11, BRICK), (16, RED)):
        pen.rounded_rectangle((inset, inset, 255 - inset, 255 - inset), 54 - inset, fill=ink)
    for x in (40, 131):
        pen.polygon([(x, 104), (x + 83, 104), (x + 79, 124), (x + 31, 212),
                     (x + 3, 212), (x + 51, 128), (x - 4, 128)], fill=TRIM)
    paths = {
        'F': [[(17, 0), (0, 0), (0, 28)], [(0, 13), (14, 13)]],
        'L': [[(0, 0), (0, 28), (17, 28)]],
        'E': [[(18, 0), (0, 0), (0, 28), (18, 28)], [(0, 13), (14, 13)]],
        'T': [[(-2, 0), (20, 0)], [(9, 0), (9, 28)]],
    }
    for index, glyph in enumerate('FLEET'):
        for path in paths[glyph]:
            pen.line([(56 + index * 31 + x - .12 * y, 49 + y) for x, y in path],
                     fill=TRIM, width=7, joint='curve')
    pen.line([(40, 91), (216, 91)], fill=GOLD, width=3)
    return np.asarray(image, float)


def textures():
    """Mipped finishes with chipped paint, burnished metal and fluted glass."""
    size = 128
    noise = b.noise(size, 77) - .5
    specks = np.random.default_rng(322).normal(size=(size, size))
    edge = np.clip(6 * (noise + .09 * specks - .23), 0, 1)
    base = 245 + 14 * noise + 2 * specks
    chips = (222 + 80 * noise + 7 * specks) * (1 - .63 * edge)
    dx = np.roll(noise, 1, 1) - np.roll(noise, -1, 1)
    dy = np.roll(noise, 1, 0) - np.roll(noise, -1, 0)
    white = np.full_like(noise, 255.)
    yield 'Steel', b.dds(np.dstack([base, base, base, white]))
    yield 'Steel_n', b.dds(np.dstack([128 + 10 * dx, 128 + 10 * dy, white, white * .82]))
    yield 'Enamel', b.dds(np.dstack([chips + edge * 103, chips, chips - edge * 29, white]))
    yield 'Enamel_n', b.dds(np.dstack([128 + 190 * dx, 128 + 190 * dy, white, white * .32]))
    yield 'Glass', b.dds(np.dstack([base, base, base, white * (.36 + .15 * noise)]))
    wear = b.noise(256, 311)
    paint = badge() * (1 - .22 * wear[:, :, None])
    paint[wear < .22] = RUST
    yield 'Fleet', b.dds(np.dstack([paint, np.full_like(wear, 255.)]))


def finish(name):
    diffuse, normal, shine, gloss = {
        'paint': ('Enamel', 'Enamel_n', .31, 27.),
        'matte': ('Enamel', 'Enamel_n', .05, 11.),
        'metal': ('Steel', 'Steel_n', .87, 51.),
        'badge': ('Fleet', 'Enamel_n', .36, 25.),
        'glass': ('Glass', 'Steel_n', .69, 62.),
        'ice': ('Steel', 'Enamel_n', .54, 38.),
    }[name]
    root = str(Path('textures') / FOLDER).replace('/', '\\') + '\\'
    return b.nif.Skin(root + diffuse + '.dds', root + normal + '.dds',
                      shine=shine, gloss=gloss, blend=name == 'glass')


class Truck(Coachwork):
    """One physical part, including its contact surfaces and panel seams."""

    def __init__(self):
        super().__init__()
        self.stops = []

    def solid(self, low, high):
        self.stops.append(b.box(low, high, (1., 1., 1.)))

    def compiled(self, pivot):
        meshes = []
        for kind, batch in self.parts.items():
            vertices, normals, uv, rgb, triangles = zip(*batch)
            offsets = np.cumsum([0] + [len(row) for row in vertices[:-1]])
            faces = np.vstack([t + offset for t, offset in zip(triangles, offsets)])
            points = np.vstack(vertices) - pivot
            colours = np.c_[np.vstack(rgb), np.ones(len(points))]
            meshes.append(b.nif.Mesh(finish(kind), points, np.vstack(normals),
                                     np.vstack(uv), colours, faces))
        if not self.stops:
            return meshes, None
        vertices, faces = b.together(self.stops)
        return meshes, (vertices - pivot, faces)

    def pressed(self, centre, size, radius, colour, kind='paint', axis=2):
        """A curved stamping with an eased shoulder on both sides."""
        a, b_axis = (axis + 1) % 3, (axis + 2) % 3
        half = np.array(size, float) / 2
        r = min(radius, .96 * half[a], .96 * half[b_axis])
        depth = half[axis]
        lip = min(r * .68, depth * .72)
        theta = np.linspace(0, pi / 2, 5) + np.arange(4)[:, None] * pi / 2
        corner = np.repeat([(1, 1), (-1, 1), (-1, -1), (1, -1)], 5, axis=0)
        profile = [(-depth, lip), (-depth + .29 * lip, .29 * lip),
                   (-depth + lip, 0), (depth - lip, 0),
                   (depth - .29 * lip, .29 * lip), (depth, lip)]
        rows = []
        for position, shrink in profile:
            ring = np.zeros((len(corner), 3))
            ring[:, a] = (half[a] - r) * corner[:, 0] + (r - shrink) * np.cos(theta.ravel())
            ring[:, b_axis] = (half[b_axis] - r) * corner[:, 1] + (r - shrink) * np.sin(theta.ravel())
            ring[:, axis] = position
            rows.append(ring + centre)
        self.surface(rows, colour, kind, closed=True, caps=True)

    def sign(self, centre, right, width):
        """Lay out the plaque from its visible side so both doors read correctly."""
        half = width / 2
        along = half * np.array(right)
        high = np.array([0, 0, half])
        start = np.array(centre) - along - high
        corners = [[start, start + 2 * along],
                   [start + 2 * high, start + 2 * high + 2 * along]]
        self.surface(corners, WHITE, 'badge', uv=[[(0, 1), (1, 1)], [(0, 0), (1, 0)]])


def wheel(body, side, y):
    """Ten tyres. The tandem axles carry a second tyre on each side."""
    along = (side, 0, 0)
    at = (0, y, 36)
    for track in ((69,) if y > 0 else (49, 69)):
        profile = [(track + distance, radius) for distance, radius in
                   ((-9, 19), (-10, 27), (-9, 32), (-7, 36), (7, 36), (9, 32), (10, 27), (9, 19))]
        body.lathe(at, along, profile, RUBBER, 'matte', 32)
    for t in np.linspace(0, 2 * pi, 28, endpoint=False):
        tread = [(side * (69 + x), y + 35.45 * sin(t + x * .009), 36 + 35.45 * cos(t + x * .009))
                 for x in (-6.5, 6.5)]
        body.rod(tread, .53, BLACK, 'matte', 5, caps=False)
    body.lathe(at, along, [(79, 22), (80, 21), (80.3, 19)], STEEL, 'metal', 28)
    body.lathe(at, along, [(80, 18), (81, 16), (81.5, 11)], RED, 'paint', 24)
    body.lathe(at, along, [(81, 9), (83, 8.7), (85, 6)], CHROME, 'metal', 16)
    for theta in np.linspace(0, 2 * pi, 8, endpoint=False):
        bolt = (side * 81, y + 12.4 * cos(theta), 36 + 12.4 * sin(theta))
        body.lathe(bolt, along, [(0, 1.7), (1.9, 1.55)], CHROME, 'metal', 6)
    span = sorted((side * (59 if y > 0 else 39), side * 81))
    body.solid((span[0], y - 30, 0), (span[1], y + 30, 67))


def door(body, side):
    """A driver-side activation panel, repeated without a script on the right."""
    out = (side, 0, 0)
    body.pressed((76 * side, 14, 103), (5, 86, 59), 5, TEAL, axis=0)
    body.pressed((79 * side, 14, 103), (1.5, 75, 48), 4, TEAL, axis=0)
    body.pressed((80 * side, 14, 102), (1, 40, 40), 6, BRICK, axis=0)
    body.sign((80.6 * side, 14, 102), (0, side, 0), 39.8)
    for z in (79, 126):
        body.rod([(79 * side, -26, z), (79 * side, 54, z)], 1, TRIM)
    body.rod([(80 * side, -24, 119), (83 * side, -23, 119),
              (83 * side, -11, 119), (80 * side, -10, 119)], 1.2)
    body.lathe((79 * side, -22, 114), out, [(0, 2), (2, 1.7)], CHROME, 'metal', 8)
    for z in (89, 118):
        body.rod([(78 * side, 55, z), (78 * side, 55, z + 6)], 1.7, STEEL)
    rail = [(75 * side, y, z) for y, z in ((-27, 132), (-27, 176), (-24, 180),
                                           (41, 180), (46, 175), (56, 133), (-27, 132))]
    body.rod(rail, 2.5, TEAL, 'paint')
    body.rod([(75 * side, 37, 178), (75 * side, 41, 133)], 1.05)
    body.surface([[(75 * side, -27, 131), (75 * side, 56, 131)],
                  [(75 * side, -27, 179), (75 * side, 45, 179)]], GLASS, 'glass', both=True)
    span = sorted((side * 74, side * 81))
    body.solid((span[0], -28, 75), (span[1], 56, 178))


def front_glass(z):
    return 69 - .42 * (z - 133)


def cab(body):
    """Keep the established cab proportions, driver's eye and steering hub."""
    body.pressed((0, 15, 72), (153, 111, 8), 5, TEAL)
    body.pressed((0, -36, 128), (151, 8, 111), 9, TEAL, axis=1)
    body.pressed((0, 64, 103), (151, 14, 61), 5, TEAL, axis=1)
    body.pressed((0, 6, 185), (155, 99, 13), 15, TRIM)
    body.pressed((0, 6, 181), (157, 101, 3), 15, TEAL)
    body.pressed((0, 9, 191), (142, 83, 5), 14, TRIM)
    body.pressed((0, 55, 181), (148, 25, 4), 6, TEAL)
    body.solid((-73, -39, 69), (73, 68, 184))
    for x in (-53, -24, 0, 24, 53):
        body.lathe((x, 37, 194), (0, 1, 0), [(-5, 4), (5, 4.3)], STEEL, sides=12)
        body.lathe((x, 42, 194), (0, 1, 0), [(0, 3.7), (2, 3.1)], GOLD, 'paint', 12)
    for x in (-72, 0, 72):
        body.rod([(x, front_glass(z), z) for z in (132, 181)],
                 3.6 if x else 1.7, TEAL if x else CHROME, 'paint' if x else 'metal')
    for z in (133, 179):
        body.rod([(-73, front_glass(z), z), (73, front_glass(z), z)], 2.5, TEAL, 'paint')
    for side in (-1, 1):
        x = side * 72
        body.rod([(x, -32, 74), (x, -32, 181)], 4.6, TEAL, 'paint')
        body.surface([[(x, front_glass(z), z), (0, front_glass(z), z)] for z in (133, 180)],
                     GLASS, 'glass', both=True)
        body.rod([(side * 55, 71, 134), (side * 36, 64, 149)], .86, STEEL)
        body.rod([(side * 51, 68, 142), (side * 20, 61, 157)], 1.24, BLACK, 'matte')
        for z in (130, 165):
            body.rod([(76 * side, 53, z), (88 * side, 53, z + 2),
                      (99 * side, 48, z + 2)], 1.16)
        body.pressed((99 * side, 48, 150), (15, 5, 32), 4, STEEL, 'metal', 1)
        body.pressed((99 * side, 45, 150), (12, 1.2, 28), 3, GLASS, 'metal', 1)
    door(body, 1)
    body.pressed((0, -17, 111), (138, 12, 51), 9, BROWN, 'matte', 1)
    body.pressed((0, -1, 96), (136, 41, 10), 9, BROWN, 'matte')
    for x in range(-60, 61, 8):
        body.rod([(x, -10.7, 100), (x, -10.7, 133)], .55, BRICK, 'matte', 5)
    body.pressed((0, 54, 124), (145, 21, 20), 5, TEAL)
    body.rod([(-38.5, 52, 109), (-38.5, 35, 126.4)], 2.8, MOTOR, 'matte')
    hub = np.array([-38.5, 35., 126.4])
    ring = [hub + (17 * cos(t), 8 * sin(t), 15 * sin(t)) for t in np.linspace(0, 2 * pi, 33)]
    body.rod(ring, 1.65, RUBBER, 'matte', 8, caps=False)
    for i in (0, 16, 24):
        body.rod([hub, ring[i]], 1.1)


def chassis(body):
    for y in (121, -153, -231):
        body.rod([(-67, y, 36), (67, y, 36)], 7.8, MOTOR, 'matte')
        for side in (-1, 1):
            wheel(body, side, y)
    for side in (-1, 1):
        x = side * 69
        body.pressed((side * 38, -47, 54), (9, 452, 25), 2, MOTOR, 'matte')
        body.pressed((side * 75, 15, 37), (22, 114, 6), 4, STEEL, 'metal')
        body.pressed((side * 75, 15, 54), (17, 101, 5), 3, STEEL, 'metal')
        for step in range(-33, 64, 6):
            body.rod([(x, step, 40), (side * 84, step, 40)], .54, RUBBER, 'matte', 5)
        tank = (side * 59, -84, 39)
        body.lathe(tank, (0, 1, 0), [(-33, 16), (-30, 21), (30, 21), (33, 16)], CHROME)
        for at in (-22, 22):
            body.lathe(tank, (0, 1, 0), [(at - 2, 21.7), (at + 2, 21.7)], STEEL, caps=False)
        pipe = (x, -52, 0)
        body.lathe(pipe, UP, [(46, 4), (92, 4), (93, 7), (164, 7), (169, 4.3),
                             (218, 4.3), (220, 4.9)], CHROME, sides=16)
        body.lathe(pipe, UP, [(219, 4.2), (220.4, 4.2)], BLACK, 'matte', 12)
        for z in (99, 156):
            body.lathe(pipe, UP, [(z, 7.5), (z + 3, 7.5)], STEEL, sides=12)
            body.rod([(x, -52, z), (x, -36, z)], 1.8, MOTOR)
        for z in range(107, 151, 7):
            body.rod([(x + 6.1 * side, -55, z), (x + 6.1 * side, -49, z)], 1, RUBBER, 'matte', 5)
        high = sorted((side * 64, side * 85))
        body.solid((high[0], -42, 32), (high[1], 72, 56))
        edge = sorted((side * 38, side * 79))
        body.solid((edge[0], -115, 19), (edge[1], -54, 60))
        # Short rubber curtains trail each rear bogie.
        body.pressed((62 * side, -268, 38), (44, 4, 58), 3, RUBBER, 'matte', 1)
    body.solid((-46, -275, 35), (46, 171, 66))
    body.pressed((0, -173, 72), (167, 207, 6), 5, MOTOR, 'matte')
    body.solid((-83, -276, 69), (83, -70, 75))
    body.pressed((0, -275, 49), (169, 13, 14), 3, STEEL, 'metal')
    body.solid((-83, -281, 42), (83, -269, 56))
    for side in (-1, 1):
        for x in (58, 72):
            body.lathe((side * x, -281, 49), (0, -1, 0), [(0, 5.3), (3, 5)],
                       RED if x == 58 else GOLD, 'paint', 12)
    cab(body)


def engine(body):
    """Chrome split grille, centre latch and service badge, reachable from the front."""
    body.pressed((0, 172, 83), (78, 11, 73), 11, CHROME, 'metal', 1)
    body.pressed((0, 178, 83), (69, 2, 65), 7, BLACK, 'matte', 1)
    for z in range(56, 113, 7):
        edge = 31 if z <= 108 else 27
        body.rod([(-edge, 179.4, z), (0, 181, z), (edge, 179.4, z)], 1.29)
    body.rod([(0, 183, 52), (0, 183, 115)], 1.9)
    body.pressed((0, 183, 99), (23, 4, 23), 4, BRICK, 'paint', 1)
    body.sign((0, 185.2, 99), (-1, 0, 0), 22.5)
    body.rod([(-5, 182, 80), (-5, 186, 79), (5, 186, 79), (5, 182, 80)], 1.1)
    body.solid((-38, 167, 48), (38, 184, 117))


def service(body):
    body.pressed((0, -274, 91), (65, 13, 66), 5, TEAL, axis=1)
    body.pressed((0, -281, 91), (60, 3, 61), 5, STEEL, 'metal', 1)
    body.pressed((0, -283, 91), (55, 2, 56), 4, RED, axis=1)
    for z in range(68, 87, 5):
        body.rod([(-20, -284, z), (20, -284, z)], 1.3, BLACK, 'matte')
    body.rod([(-11, -284, 96), (-11, -288, 96), (11, -288, 96), (11, -284, 96)], 1.4)
    for x in (-16, 0, 16):
        body.lathe((x, -284, 109), (0, -1, 0), [(0, 4), (2, 3)], GOLD if x else TRIM, sides=12)
    body.solid((-32, -285, 59), (32, -268, 123))


def mascot(body):
    """The little chrome dog on the ridge of the existing driving view."""
    body.pressed((0, 163, 120.7), (4, 8, 1.2), 1, CHROME, 'metal')
    body.rod([(0, 160, 121), (0, 161, 124), (0, 166, 125), (0, 168, 128),
              (0, 171, 127)], (.7, 1.3, 1.5, 1.2, .62))
    for side in (-1, 1):
        for y in (161, 166):
            body.rod([(side * .6, y, 124.5), (side, y + .7, 121)], .56)
        body.rod([(side * .79, 168, 128), (side, 167.5, 129.7)], .45)


def bonnet(body, damage):
    """The red nose and wings, interchangeable without replacing the engine latch."""
    stolen = damage == 1
    wrecked = damage == 2

    def lid(x, y):
        t = x / 43.4
        depth = y / 70 - 1.1
        z = 161.4 - 70 * (.47 + .10 * depth + .16 * abs(t) ** 2.6
                           + .05 * max(0., y / 70 - 2.1) ** 2)
        if wrecked:
            # The left corner folds towards the block. Three transverse
            # ridges carry the compression back to the hinge.
            strength = ((y - 72) / 100) ** 2 * (.52 - .48 * t)
            z += strength * (19 * sin(.26 * y) - 9)
            y -= strength * 17
            x += strength * 6
        return np.array([x, y, z])

    if stolen:
        # Both hood leaves and the right headlight are gone. The empty
        # battery tray and cut leads sit in front of a ribbed six-cylinder.
        body.pressed((0, 114, 76), (62, 86, 46), 7, MOTOR, 'matte')
        body.pressed((0, 113, 101), (24, 68, 12), 4, STEEL, 'metal')
        for y in range(86, 147, 11):
            body.rod([(-8, y, 107), (11, y, 107)], 1.6)
            body.rod([(-6, y, 99), (-24, y, 101), (-30, y - 5, 90)], 2.8, RUST, 'matte')
        body.pressed((28, 96, 98), (24, 36, 4), 2, BLACK, 'matte')
        for x, colour in ((22, BLACK), (36, RED)):
            body.rod([(x, 78, 99), (x - 3, 84, 111), (x, 92, 115), (x + 1, 94, 114)],
                     1.3, colour, 'matte')
            body.rod([(x + 1, 94, 114), (x + 2, 96, 113)], .7, GOLD)
        body.solid((-32, 73, 58), (38, 160, 105))
    else:
        xs = np.linspace(-43.4, 43.4, 23)
        ys = np.linspace(72, 172, 39)
        body.surface([[lid(x, y) for x in xs] for y in ys], RED, 'paint', both=wrecked)
        body.rod([lid(0, y) + (0, 0, .5) for y in ys], .85)
        for side in (-1, 1):
            edge = [lid(43.4 * side, y) for y in ys]
            bottom = [p * (1, 1, 0) + (0, 0, 58) for p in edge]
            body.surface([bottom, edge], RED, 'paint', flip=side < 0)
            body.rod(edge, 1.21, TRIM)
            for y in range(90, 136, 6):
                start = lid(25 * side, y)
                end = lid(30 * side, y + 1)
                body.rod([start + (0, 0, .36), end + (0, 0, .36)], .98, BLACK, 'matte')
                body.rod([start + (0, 1, .74), end + (0, 1, .74)], .81, RED, 'paint')
        body.solid((-42, 72, 60), (42, 166, 119))
        if not wrecked:
            mascot(body)

    for side in (-1, 1):
        def wing(u, t):
            crush = float(wrecked and side == -1) * t ** 2
            y = 73 + t * 102 - 18 * crush
            z = 97 + 19 * sin(t * pi) ** .7 - 18 * u ** 2.4
            z += (13 * sin(t * 21) - 12) * crush
            return side * (42 + 40 * u - 9 * crush), y, z

        times = np.linspace(0, 1, 33)
        body.surface([[wing(u, t) for u in np.linspace(0, 1, 12)] for t in times],
                     RED, 'paint', flip=side < 0, both=True)
        lip = [wing(1, t) for t in times]
        body.rod(lip, 1.69, CHROME)
        apron = [(x, y, z - 10 - 20 * abs(t - .5)) for (x, y, z), t in zip(lip, times)]
        body.surface([apron, lip], BRICK, 'paint', flip=side < 0, both=True)
        edge = sorted([side * 43, side * 81])
        body.solid((edge[0], 79, 63), (edge[1], 162 if wrecked and side < 0 else 170, 98))
        hit = wrecked and side < 0
        x = 60 * side
        at = (x, 147 if not hit else 161, 127 if not hit else 76)
        body.rod([(x, 147, 102), at], 2, MOTOR)
        if stolen and side > 0:
            body.rod([at, (64, 149, 130), (76, 150, 126), (82, 151, 113)], .9, BLACK, 'matte')
            continue
        axis = (-.6, .8, 0) if hit else (0, 1, 0)
        body.lathe(at, axis, [(-9, 2), (-7, 7), (-2, 9.6), (6, 9.8), (8, 9)], CHROME)
        body.lathe(at, axis, [(8, 8.3), (9.4, 7.4), (10, 3)], BLACK if hit else TRIM, 'paint')
        if not hit:
            for dx in range(-6, 7, 3):
                dz = (54 - dx ** 2) ** .5
                body.rod([(x + dx, 156.4, 127 - dz), (x + dx, 157, 127 + dz)],
                         .34, GOLD, 'metal', 5)
    if wrecked:
        bumper = [(-83, 150, 18), (-65, 165, 31), (-48, 180, 43),
                  (-27, 185, 42), (22, 185, 40), (81, 185, 40)]
        body.rod(curve(bumper, 23), 7.2, STEEL, 'metal', 10)
        body.rod([(-70, 158, 22), (-72, 167, 12), (-60, 188, 5),
                  (-54, 186, 14), (-48, 176, 34)], 1.35, BLACK, 'matte')
        body.solid((-82, 151, 15), (-50, 174, 40))
        body.solid((-50, 179, 32), (81, 192, 47))
        # The impact star follows the slope of the left pane.
        for t in (0.3, 1.2, 2.7, 3.2, 4.5, 5.4):
            crack = []
            for x, z in ((-37, 153), (-37 + 8 * cos(t + .35), 153 + 7 * sin(t + .35)),
                         (-37 + 22 * cos(t), 153 + 17 * sin(t))):
                crack.append((x, front_glass(z) + .35, z))
            body.rod(crack, .39, TRIM, 'matte', 5)
    else:
        body.pressed((0, 184, 39), (170, 15, 15), 4, CHROME, 'metal', 1)
        body.rod([(-77, 192, 39), (77, 192, 39)], 1.66, RUBBER, 'matte')
        body.solid((-84, 177, 31), (84, 192, 47))

def reefer(body):
    """Insulated fluted box, two locking rods and the condenser on its brow."""
    body.pressed((0, -171, 142), (164, 201, 134), 9, TRIM)
    body.pressed((0, -171, 210), (168, 204, 6), 8, STEEL, 'metal')
    body.solid((-82, -271, 75), (82, -70, 212))
    for side in (-1, 1):
        x = 82 * side
        body.rod([(x, -262, 82), (x, -78, 82)], 3.9, RED, 'paint')
        for z in range(90, 201, 10):
            body.rod([(x, -262, z), (x, -80, z)], 1.63, TRIM, 'paint', 6)
        for y in (-263, -226, -171, -117, -79):
            body.rod([(x, y, 79), (x, y, 207)], 1.97, STEEL, 'metal', 6)
            body.pressed((side * 84, y, 82), (2, 10, 4), 1.5, GOLD, 'paint', 0)
        for z in (194, 186):
            body.rod([(side * 84, -257, z), (side * 84, -85, z)], 1.7, TEAL, 'paint')
        body.pressed((side * 40, -271, 144), (77, 6, 122), 5, TEAL, 'paint', 1)
        body.pressed((side * 40, -275, 148), (68, 2, 109), 4, TRIM, 'paint', 1)
        body.rod([(side * 44, -277, 86), (side * 44, -277, 203)], 1.73)
        for z in (95, 137, 192):
            body.rod([(side * 62, -278, z), (side * 79, -278, z)], 2.31, STEEL)
        body.rod([(side * 44, -278, 123), (side * 59, -281, 115)], 1.72)
        body.lathe((side * 72, -275, 201), (0, -1, 0), [(0, 4), (3, 3.3)], RED, 'paint', 12)
    body.pressed((0, -60, 149), (93, 22, 86), 9, TEAL, axis=1)
    for x in (-21, 21):
        hub = (x, -48, 162)
        body.lathe(hub, (0, 1, 0), [(0, 18), (1, 17)], BLACK, 'matte')
        for radius in (6, 11, 16):
            arcs = [(x + radius * cos(t), -45, 162 + radius * sin(t)) for t in np.linspace(0, 2 * pi, 25)]
            body.rod(arcs, .68, STEEL, 'metal', 5, caps=False)
    for z in range(116, 143, 4):
        body.rod([(-36, -48, z), (36, -48, z)], 1.06, BLACK, 'matte', 6)


def stripped_deck(body):
    """Only the base, fractured corner posts and a cut cargo chain remain."""
    body.pressed((0, -266, 92), (72, 17, 63), 6, MOTOR, 'matte', 1)
    body.solid((-35, -272, 63), (35, -258, 123))
    for y in (-258, -222, -180, -138, -93):
        body.rod([(-81, y, 76), (81, y, 76)], 2.42, RUST, 'matte', 7)
    for side in (-1, 1):
        for y in (-259, -82):
            corner = (78 * side, y, 76)
            tip = (84 * side, y + 9, 90 + 12 * side + (12 if y == -82 else 0))
            body.rod([corner, tip], 3, STEEL, 'matte', 6)
        body.rod([(77 * side, -245, 78), (78 * side, -205, 85),
                  (66 * side, -137, 78), (80 * side, -81, 89)], 2, BRICK, 'matte')
    lead = curve([(-78, -81, 87), (-61, -111, 81), (0, -134, 82), (35, -183, 80)], 22)
    for i, centre in enumerate(lead):
        angles = np.linspace(0., 2 * pi, 11)
        axis = np.array([0., 0., 1.]) if i % 2 else np.array([.7, .7, 0.])
        loop = [centre + axis * 3 * cos(t) + np.array([4, -4, 0]) * sin(t) for t in angles]
        body.rod(loop, .92, STEEL, 'metal', 5, caps=False)

def flood(body):
    """A crooked silt line, reed bundles and a tow line caught in the bumper."""
    random = np.random.default_rng(884)
    for side in (-1, 1):
        for x, start, stop in ((84.3, -260, -77), (81.1, -25, 55)):
            y = np.linspace(start, stop, 51)
            z = 121 + .042 * y + 1.3 * np.sin(y * .24)
            top = z + random.uniform(-1., 1., len(z))
            bottom = z - random.uniform(5., 14., len(z))
            across = np.full_like(y, side * x)
            rows = [np.c_[across, y, height] for height in (bottom, top)]
            body.surface(rows, (126, 100, 64), 'matte', flip=side < 0)
            body.rod(rows[-1], .89, (195, 161, 103), 'matte', 6)
            for i in range(3, len(y) - 2, 4):
                dx = x * side
                body.rod([(dx, y[i], top[i]), (dx, y[i], bottom[i] - 2),
                          (dx, y[i] - 1, bottom[i] - random.uniform(6, 23))],
                         (1.4, 1.2, .38), BROWN, 'matte', 5)
        # A fan of dead rushes is wedged between the wing and the lamp.
        for i in range(12):
            x = side * random.uniform(50, 68)
            y = random.uniform(140, 150)
            stalk = [(x, y, 87), (x - 4, y + 4, 112),
                     (x - random.uniform(1, 16), y + 12, random.uniform(119, 135))]
            body.rod(stalk, (.92, .68, .29), (154 + i * 3, 123, 63), 'matte', 5)
        # A dried tide mark on the sill and the last arc cleared by the wiper.
        arc = [(side * (50 - 20 * cos(t)), 134 + 15 * sin(t)) for t in np.linspace(0, pi, 16)]
        body.rod([(x, front_glass(z) + .3, z) for x, z in arc], .8, BROWN, 'matte', 6)
    for n in range(3):
        line = [(x, 193 + 1.2 * cos(t), 41 + 6 * sin(t) + n * 3)
                for x, t in zip(np.linspace(-71, 66, 34), np.linspace(n, 13 + n, 34))]
        body.rod(line, 1.35, (106, 85, 51), 'matte', 6)
    for n in range(7):
        x = -31 + 10 * n
        body.rod([(x, 181, 72), (x + 3, 185, 62), (x - 2, 187, 45)],
                 (2.3, 1.7, .36), (95, 99, 53), 'matte', 6)


def freeze(body):
    """Glazed reefer door, frozen fan on the side and snow under the visor."""
    body.pressed((0, -171, 214), (169, 207, 8), 11, SNOW, 'ice')
    body.pressed((0, 3, 194), (152, 86, 9), 13, SNOW, 'ice')
    body.pressed((0, 58, 184), (146, 19, 5), 6, SNOW, 'ice')
    body.solid((-82, -270, 213), (82, -72, 218))
    random = np.random.default_rng(420)
    for side in (-1, 1):
        for low, end, z, x in ((-258, -78, 211, 85), (-26, 41, 184, 78)):
            for y in np.arange(low, end, 7.):
                length = random.uniform(7., 29.)
                body.lathe((x * side, y, z), UP, [(-length, .22), (-4, 1.8), (1, 3.3)], FROST, 'ice', 6)
        for y in (121, -153, -231):
            tyre = [(side * 79, y + 34 * sin(t), 36 + 34 * cos(t))
                    for t in np.linspace(-1.14, 1.31, 15)]
            body.rod(tyre, 3.4, FROST, 'ice', 6)
        body.pressed((85 * side, -161, 148), (6, 82, 68), 8, TEAL, 'paint', 0)
        out = (side, 0, 0)
        body.lathe((88 * side, -161, 148), out, [(0, 29), (2, 28)], BLACK, 'matte')
        for theta in np.linspace(0, pi * 2, 6, endpoint=False):
            blade = [(side * 91, -161 + r * cos(theta + .013 * r), 148 + r * sin(theta + .013 * r))
                     for r in (5, 13, 24)]
            body.rod(blade, (2., 4., 5.), FROST, 'ice', 6)
        for radius in (7., 15., 23., 29.):
            circle = [(side * 96, -161 + radius * cos(t), 148 + radius * sin(t))
                      for t in np.linspace(0, pi * 2, 25)]
            body.rod(circle, 1.26, STEEL, 'metal', 6, caps=False)
        body.lathe((side * 96, -161, 148), out, [(0, 7), (2, 5)], RED, 'paint', 12)
        span = sorted((side * 84, side * 97))
        body.solid((span[0], -201, 115), (span[1], -121, 181))
        for z in (111, 184):
            body.rod([(side * 85, -213, z), (side * 91, -192, z),
                      (side * 91, -123, z), (side * 85, -116, z)], 2.72, FROST, 'ice')
    for x in range(-65, 66, 7):
        body.lathe((x, 65, 181), UP, [(-random.uniform(7, 18), .25), (0, 2.61), (2, 2.94)],
                   FROST, 'ice', 7)
    body.pressed((0, 185, 47), (166, 15, 5), 4, SNOW, 'ice')


PARTS = (
    ('Chassis', chassis),
    ('Door', lambda body: door(body, -1)),
    ('Bonnet', engine),
    ('Service', service),
    ('Nose', lambda body: bonnet(body, 0)),
    ('Looted', lambda body: bonnet(body, 1)),
    ('Impact', lambda body: bonnet(body, 2)),
    ('Silt', flood),
    ('Ice', freeze),
    ('Reefer', reefer),
    ('Deck', stripped_deck),
)


def model(index):
    part = Truck()
    PARTS[index][1](part)
    _, pivot = CONTROLS.get(index, (None, ORIGIN))
    return part.compiled(pivot)


def assets(script):
    """Each physical piece is a movable persistent ACTI. Only three accept use."""
    if not script:
        raise ValueError('The three service points require the vault activation script')
    files = {Path('textures') / FOLDER / (label + '.dds'): raw for label, raw in textures()}
    bases = []
    refs = []
    for index, (label, _) in enumerate(PARTS):
        name = 'FCFleet' + label
        title, _ = CONTROLS.get(index, (None, ORIGIN))
        meshes, solid = model(index)
        raw = b.nif.static(name, meshes, solid)
        path = FOLDER / (label + '.nif')
        files[Path('meshes') / path] = raw
        points = [mesh.v for mesh in meshes]
        if solid:
            points.append(solid[0])
        low = np.floor(np.vstack(points).min(0)).astype(int)
        high = np.ceil(np.vstack(points).max(0)).astype(int)
        fields = sub('EDID', name) + sub('OBND', struct.pack('<6h', *low, *high))
        if title:
            fields += sub('FULL', title)
        fields += sub('MODL', str(path).replace('/', '\\'))
        if title:
            fields += sub('SCRI', script)
        bases.append(rec('ACTI', BASE + index, fields))
        refs.append(b.ref(HERE + index, BASE + index, (0, 0, -900),
                          name=name + 'Ref', persist=True, flags=0x800))
    return files, group('ACTI', 0, b''.join(bases)), b''.join(refs)


def made(out, script):
    """Build once into a fresh mod root and return the group and vault placements."""
    out = Path(out)
    files, bases, refs = assets(script)
    for path in files:
        if (out / path).exists():
            raise FileExistsError(f'Fleet 77 art already exists at {path}')
    for path, raw in files.items():
        target = out / path
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as stream:
            stream.write(raw)
    return bases, refs
