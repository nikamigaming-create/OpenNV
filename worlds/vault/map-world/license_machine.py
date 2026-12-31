"""The driver's license machine in FCVault. Front is south, positive depth is toward the driver.

Call made(out / 'meshes' / b.FOLDER, script) from hall.plugin. Append the
returned ACTIs to acts and persistent references to the hall's stand.
Append lights() to the raw LIGH records. All artwork is original geometry
including the changeable CRT messages.
"""
from io import BytesIO
from math import pi
from pathlib import Path
from PIL import Image, ImageDraw
import struct

import numpy as np

import build as b
from wastes.crosscountry.records import rec, sub

MACHINE, HERE, MARKER = (b.OWN | n for n in (0xA60, 0xA61, 0xA62))
AT, STAND = (-319, -1628, 0), (-319, -1748, 2)
FILE = 'LicenseMachine.nif'
LENS = (0, -30, 113)
SWITCH, FIRST_KEY, LEVER, HANDLE = (b.OWN | n for n in (0xA63, 0xA64, 0xA6B, 0xA6C))
LAMP, LEFT, RIGHT, FLASH, FLASH_HERE = (b.OWN | n for n in range(0xA6D, 0xA72))
CAMERA, PHOTO, PLATE, NAME = (b.OWN | n for n in range(0xA72, 0xA76))
RESET, RESET_HERE = (b.OWN | n for n in (0xA76, 0xA77))
CRT, SCREEN = 'FCCardCRT', 'LicenseCRT'
# The glass and typography stay on the device in flat and stereo views alike.
SLIDES = (
    ('NAME PLATE', 'ENTER NAME'),
    ('CAMERA', 'TAKE PHOTO'),
    ('SET SPECIAL', 'AT 10 OR EMPTY', 'NEXT PRESS', '1 + REFUND'),
    ('RED LEVER', 'PRINT CARD', 'SWITCH AT 0', '1 + REFUND'),
    ('PRINTING', 'HOLD ON'),
    ('SLOT', 'TAKE CARD'),
    ('ROAD OPEN', 'SAFE TRIP'),
    ('CHECK ID', 'TRY AGAIN'),
    ('RED LEVER', 'SIGN CHANGES', 'SWITCH AT 0', '1 + REFUND'),
    ('RED LEVER', 'REPRINT'),
)
KEY_PIVOT = (0, -23.58, 59.36)
RESET_PIVOT = (-26.72, -24.8, 62.16)
LEVER_PIVOT = (15.45, -22.51, 45)
PHOTO_PIVOT = (0, -22.35, 113)
PLATE_PIVOT = (0, -20, 96.4)
BULB_PIVOT = (21.8, -24.92, 113)
ROCKERS = tuple(range(-18, 19, 6))

TEAL, EDGE, LIGHT = (39, 155, 148), (13, 75, 78), (82, 196, 183)
DARK, RUBBER = (14, 35, 38), (18, 24, 26)
STEEL, SILVER, BRASS = (79, 103, 109), (207, 225, 222), (199, 163, 96)
IVORY, RED = (255, 235, 185), (211, 44, 31)
AMBER, HOT = (255, 149, 34), (255, 224, 129)


def unit(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1.e-9)


def bridge(n, rows, closed=True):
    """Connect successive profile rings. A counterclockwise face points south."""
    i = np.arange(n if closed else n - 1)
    left = (np.arange(rows - 1) * n)[:, None]
    a, c = (i + left).ravel(), ((i + 1) % n + left).ravel()
    return np.vstack((np.c_[a, c, c + n], np.c_[a, c + n, a + n]))


def cap(n, start=0):
    i = np.arange(1, n - 1)
    return start + np.c_[i * 0, i, i + 1]


class Cabinet:
    """Batch by finish so a switch, a letter or a vent costs no extra draw."""
    def __init__(self):
        self.parts = {finish: [] for finish in ('paint', 'metal', 'matte', 'light')}

    def add(self, v, normal, faces, colour, finish):
        v = np.asarray(v, float)
        normal = np.broadcast_to(normal, v.shape)
        rgb = np.broadcast_to(colour, v.shape) / 255.
        self.parts[finish].append((v, normal, faces, rgb))

    def pieces(self):
        result = []
        for finish, group in self.parts.items():
            if not group:
                continue
            v, norm, f, rgb = zip(*group)
            start = np.cumsum([0] + [len(part) for part in v[:-1]])
            t = np.vstack([triangles + i for triangles, i in zip(f, start)])
            shine = {'paint': .32, 'metal': .84}.get(finish, .03)
            mesh = b.mesh(np.vstack(v), np.vstack(norm), np.vstack(rgb), t, shine=shine)
            # Project onto a tilted plane. This also gives the vertical labels UV area.
            mesh.uv = (mesh.v[:, (0, 2)] + mesh.v[:, 1:2] * (.37, .19)) / 20
            mesh.skin.gloss = 43. if finish == 'metal' else 27.
            result.append(b.Piece([mesh], bright=finish == 'light'))
        return result

    def panel(self, x, z, w, h, r, d, thickness, colour, finish='paint',
              bevel=.25, steps=3, slope=0):
        """Pressed sheet with rounded corners, a rolled front lip and optional switch tilt."""
        r = min(r, .48 * w, .48 * h)
        bevel = min(bevel, .8 * r, .8 * thickness)
        a = np.linspace(0, pi / 2, steps + 1)
        a = (a + np.arange(4)[:, None] * pi / 2).ravel()
        outer = np.c_[np.cos(a), np.sin(a)]
        centre = np.repeat([[1, 1], [-1, 1], [-1, -1], [1, -1]], steps + 1, axis=0)
        centre = centre * (w / 2 - r, h / 2 - r) + (x, z)
        v, n = [], []
        rings = [(r, d - thickness, 0), (r, d - bevel, 0),
                 (r - .293 * bevel, d - .293 * bevel, pi / 4), (r - bevel, d, pi / 2)]
        for radius, depth, theta in rings:
            points = centre + radius * outer
            u, q = (outer * np.cos(theta)).T
            v.append(np.c_[points[:, 0], -depth - slope * (points[:, 1] - z), points[:, 1]])
            n.append(unit(np.c_[u, np.full(len(u), -np.sin(theta)), q - slope * np.sin(theta)]))
        count = len(a)
        f = np.vstack((bridge(count, len(rings)), cap(count, 3 * count), cap(count)[:, ::-1]))
        # Give the back its own normal at the same seam.
        f[-(count - 2):] += 4 * count
        v.append(v[0])
        n.append(np.tile((0, 1, slope), (count, 1)))
        self.add(np.vstack(v), unit(np.vstack(n)), f, colour, finish)

    def dial(self, x, z, rings, finish='metal', steps=28):
        """A turned bezel, lens or button, proceeding from the outer edge to the centre."""
        a = np.arange(steps) * (2 * pi / steps)
        ca, sa = np.cos(a), np.sin(a)
        radii, depths, paint = zip(*rings)
        dr, dd = np.gradient(radii), np.gradient(depths)
        v, n = [], []
        for i, (r, d, _) in enumerate(rings):
            v.append(np.c_[x + r * ca, np.full(steps, -d), z + r * sa])
            n.append(np.c_[dd[i] * ca, np.full(steps, dr[i]), dd[i] * sa])
        f = np.vstack((bridge(steps, len(v)), cap(steps, steps * (len(v) - 1))))
        self.add(np.vstack(v), unit(np.vstack(n)), f, np.repeat(paint, steps, axis=0), finish)

    def rivet(self, x, z, d, r=.65):
        self.dial(x, z, [(r, d - .08, DARK), (.82*r, d + .16, SILVER),
                         (.57*r, d + .2, STEEL)], steps=10)
        self.line([(x - .55*r, z - .2*r), (x + .55*r, z + .2*r)], d + .22, .2*r, DARK)

    def line(self, path, depth, weight, colour, finish='matte'):
        """A continuous, mitred stripe, also used to letter the enamel by hand."""
        p = np.array(path, float)
        loop = np.array_equal(p[0], p[-1])
        edge = unit(np.diff(p, axis=0))
        left = np.c_[-edge[:, 1], edge[:, 0]]
        if loop:
            p = p[:-1]
            before, after = np.roll(left, 1, axis=0), left
        else:
            before, after = np.vstack((left[0], left)), np.vstack((left, left[-1]))
        width = unit(before + after)
        width *= weight * .5 / np.clip((width * before).sum(1, keepdims=True), .5, 1)
        x, z = np.vstack((p - width, p + width)).T
        d = depth(x, z) if callable(depth) else np.full(len(x), depth)
        self.add(np.c_[x, -d, z], (0, -1, 0), bridge(len(p), 2, loop), colour, finish)

    def label(self, words, x, z, width, height, d, colour, finish='matte', weight=.15):
        """Original signwriter's capitals on a six by eight grid."""
        scale = width / (len(words) * 9 - 3)
        for index, ch in enumerate(words):
            for run in LETTERS[ch].split():
                points = [(x - width / 2 + (9 * index + int(a)) * scale,
                           z - height / 2 + int(c) * height / 8)
                          for a, c in zip(run[::2], run[1::2])]
                self.line(points, d, height * weight, colour, finish)


LETTERS = {
    '+': '0464 3731',
    '0': '100107185867615010 0167',
    '1': '163830 1050',
    '2': '0718586765540060',
    '3': '07185867655434 546361501001',
    '4': '50580363',
    '5': '680804546361501001',
    '6': '5748180701105061635404',
    '7': '086820',
    ' ': '',
    'A': '00284860 1353',
    'C': '6758180701105061',
    'D': '00083867613000',
    'E': '68080060 0454',
    'G': '67581807011050616434',
    'H': '0008 6860 0464',
    'I': '0868 3830 0060',
    'K': '0800 0468 0460',
    'L': '080060',
    'M': '0008346860',
    'N': '00086068',
    'O': '100107185867615010',
    'P': '00085867655404',
    'R': '00085867655404 3460',
    'S': '675818070514546361501001',
    'T': '0868 3830',
    'U': '080110506168',
    'V': '083068',
    'W': '0810335068',
    'X': '0860 0068',
    'B': '00085867655404 5463615000',
    'F': '000868 0454',
    'Y': '083468 3430',
}


def badge(c):
    # A slanted enamel badge and a separate red lightning inlay.
    o = [(1, 0), (.1, .7), (.2, 2.7), (1.7, 4.8), (3.3, 5.2), (4.4, 4.3),
         (4.6, 2.5), (3.4, .6), (1, 0)]
    curves = [
        (0, [(0, -.4), (1.1, 7.7)]),
        (0, [(-.6, 7.1), (2.1, 8.2), (5.2, 8.1), (6.1, 7), (5.6, 5.3),
             (4.4, 4.4), (1.4, 4)]),
        (0, [(1.4, 4), (3.8, 3.5), (5.3, .4), (6.9, 0)]),
        (7, o), (13, [(0, 0), (.8, 8.4)]), (13, o),
        (19, [(6.4, 6.3), (6, 7.8), (4.2, 8.1), (2.2, 7.2), (.7, 5.1),
              (0, 2.8), (.7, .7), (2.5, -.1), (4.7, .2), (6, 1.7)]), (26, o)]
    for origin, curve in curves:
        points = [((origin + x + .174 * z - 16) * 1.01, 124.8 + z * .87) for x, z in curve]
        c.line(points, 20.4, 1.03, IVORY)
    c.line([(-18, 123), (-1, 123.5), (-3.3, 122.2), (18, 123.7)], 20.46, .9, RED)
    for side in (-1, 1):
        for i in range(3):
            c.panel(side * (23.6 - .65 * i), 130 - 2*i, 9 - 1.3*i,
                    .92, .4, 20.42, .8, SILVER, 'metal', .14, 2)


def camera(c):
    _, _, z = LENS
    # Concentric shroud, brushed steel focusing ring and dark coated optics.
    c.dial(0, z, [(10, 19.8, DARK), (10, 21, EDGE), (9.6, 22.2, SILVER),
                  (9.1, 22.6, IVORY), (8.4, 22.6, STEEL), (8, 22.35, DARK)], steps=52)
    for side in (-1, 1):
        x = side * 21.8
        c.dial(x, z, [(4.95, 19.6, EDGE), (4.8, 21.3, STEEL), (4.5, 21.9, SILVER),
                      (3.8, 22, BRASS), (3.4, 21.95, DARK)])
        c.dial(x, z, [(3.38, 21.74, DARK), (2.9, 22.4, (112, 61, 26))], 'paint')
        for i in (-1, 1):
            c.rivet(x + 6.1*i, z, 20.3)


def tube(c):
    """The type and focus brackets follow the convex glass, clear of the bezel."""
    c.panel(0, 78.5, 44.6, 23, 6.7, 21.3, 2.1, EDGE, bevel=.7, steps=6)
    c.panel(0, 78.5, 43.3, 21.9, 6.3, 22.4, 1.7, SILVER, 'metal', .58, 6)
    c.panel(0, 78.5, 42.2, 20.8, 5.9, 22.73, 1.3, STEEL, 'metal', .45, 6)
    c.panel(0, 78.5, 40.9, 19.7, 5.55, 23, 1.35, RUBBER, 'matte', .55, 6)

    for sx in (-1, 1):
        c.panel(26 * sx, 78.5, 4.95, 18, 2.3, 20.6, 1.2, EDGE)
        for i in range(-4, 5):
            z = 78.5 + i * 1.7
            c.panel(sx * 26, z, 4, .94, .4, 20.85, .7, DARK, 'matte', .1, 2)
            c.panel(sx * 26, z + .39, 4.1, .38, .16, 21.1, .62, SILVER, 'metal', .1, 2)


def screen(texture=SCREEN):
    """Dedicated unlit mesh with a top-left UV origin. Project a 2.27:1 tile."""
    def glass(x, z):
        return 24.25 - .66 * (x / 19)**2 - .5 * ((z - 78.5) / 9)**2

    u, v = np.meshgrid(np.linspace(-1, 1, 23), np.linspace(-1, 1, 73))
    x = (u * (19.25 - 3.7 * np.abs(v)**8)).ravel()
    z = (78.5 + 8.48 * v * (1 - .035 * u**4)).ravel()
    depth = glass(x, z)
    verts = np.c_[x, -depth, z]
    normals = unit(np.c_[1.32 * x / 19**2, -np.ones_like(x), (z - 78.5) / 81])
    mesh = b.mesh(verts, normals, np.ones_like(verts), bridge(23, len(v), False), diffuse=texture)
    mesh.uv = np.c_[.5 + x / 38.5, .5 - (z - 78.5) / 16.96]
    return b.Piece([mesh], bright=True)


def idle(message=None):
    """Amber phosphor under a curved pane, with a help strip for the switches."""
    side = 512 if message is None else 256
    v, u = np.mgrid[0:side, 0:side] / (side - 1)
    shade = .94 - .64 * (u - .5)**2 - .61 * (v - .5)**2
    scan = .9 + .1 * np.cos(v * pi * 48)
    pixels = np.outer((shade * scan).ravel(), (190, 79, 10)).reshape(side, side, 3)
    pixels += np.exp(-((v - .14)/.045)**2)[:, :, None] * (25, 18, 8)
    image = Image.fromarray(pixels.astype('u1'))
    draw = ImageDraw.Draw(image)
    c, ink = Cabinet(), 0
    if message and len(message) == 4:
        title, action, hint, refund = message
        for words, z, h, colour in ((title, 83.65, 2.3, HOT), (action, 80.27, 2.36, HOT),
                                    (hint, 76.53, 2.04, AMBER), (refund, 73.41, 2.04, AMBER)):
            c.label(words, 0, z, min(22.4, 2.16 * len(words)), h, ink, colour, 'light', .125)
        c.line([(-11., 78.36), (11., 78.36)], ink, .08, AMBER, 'light')
    elif message:
        small, action = message
        c.label(small, 0, 81.5, min(len(small) * 2, 24), 2.28, ink, AMBER, 'light', .14)
        c.label(action, 0, 76.65, min(len(action) * 3, 27), 3.26, ink, HOT, 'light', .13)
    else:
        c.label('LOOK HERE', 0, 78.5, 27.2, 4.85, ink, HOT, 'light', .133)
    for sx in (-1, 1):
        for sz in (-1, 1):
            c.line([(sx * x, 78.5 + sz * h) for x, h in ((12.2, 5.1), (15.8, 5.1), (15.8, 3.1))],
                   ink, .31, AMBER, 'light')
        c.line([(sx * 16, 77.3), (sx * 14.8, 78.5), (sx * 16, 79.7)], ink, .47, HOT, 'light')
    for vertices, _, faces, colour in c.parts['light']:
        uv = np.c_[.5 + vertices[:, 0] / 38.5, .5 - (vertices[:, 2] - 78.5) / 16.96]
        for face in (uv * side).astype(int)[faces]:
            draw.polygon(face.ravel().tolist(), fill=tuple((colour[0] * 255).astype(int)))
    return b.dds(np.asarray(image.convert('RGBA')))


def switches(c):
    c.panel(0, 60.4, 48.4, 12.2, 3, 22.82, 3.6, SILVER, 'metal', .65, slope=-.15)
    c.panel(0, 60.45, 47.1, 11.1, 2.5, 23.14, .81, DARK, 'matte', slope=-.15)
    for i, x in enumerate(ROCKERS):
        c.panel(x, 59.35, 5.44, 7.9, 1.14, 23.58, 1.45, RUBBER)
        c.label(str(i + 1), x, 64.4, 1.45, 1.91, 22.79, IVORY, weight=.116)
    c.rivet(22.29, 60.55, 23.33)
    # Separate the reset key from the ivory +1 rockers with a raised chromed rim.
    x = RESET_PIVOT[0]
    c.panel(x, 59.36, 10.9, 8.26, 1.58, 23.93, 4.56, SILVER, 'metal', .4, slope=-.15)
    c.panel(x, 59.36, 10.36, 7.71, 1.28, 24.23, .94, RUBBER, 'matte', slope=-.15)


def printer(c):
    c.panel(0, 43.4, 55, 20.9, 3.45, 21.05, 1.68, EDGE, bevel=.56)
    c.panel(0, 43.4, 53.4, 19.6, 3, 21.42, 1.27, LIGHT, bevel=.53)
    c.panel(-9.8, 45.5, 26.8, 11.5, 2, 21.78, 1.03, RUBBER, 'matte')
    for i in range(-2, 3):
        c.panel(-9.8, 45.8 + 2.05*i, 25.9, .91, .4, 22.8, 1.35, SILVER, 'metal')
    # The handle stands proud of the right-hand escutcheon on a chrome spindle.
    c.panel(15.45, 43.5, 8.6, 15.4, 3.97, 22.24, 1.34, SILVER, 'metal')
    c.panel(15.45, 43.5, 5.1, 13.4, 2.42, 22.51, .94, DARK, 'matte')
    c.label('PRINT', 7.35, 42.45, 6.53, 2.17, 21.52, DARK, weight=.108)
    # Receipt mouth, rubber rollers and a beveled catch tray.
    c.panel(-3.5, 34.3, 30, 7.3, 1.4, 22, 2.5, SILVER, 'metal')
    c.panel(-3.5, 34.3, 28.1, 5.5, 1, 22.35, 1.02, STEEL)
    c.panel(-3.5, 34.5, 26.7, 3, .7, 22.53, .74, RUBBER, 'matte')
    c.panel(-3.5, 32.85, 28.5, 1.16, .51, 26.2, 4.7, SILVER, 'metal')
    for x in (-24.5, 24.5):
        for z in (36.6, 50.2):
            c.rivet(x, z, 21.55)


def lens(c):
    z = LENS[2]
    c.dial(0, z, [(7.9, 22.2, RUBBER), (7.7, 25.4, STEEL), (7.38, 25.7, SILVER),
                  (7.36, 27.8, DARK), (7.3, 28.3, SILVER), (6.6, 28.6, IVORY),
                  (6.3, 28.6, DARK), (5.8, 28.5, BRASS), (5.56, 28.3, RUBBER)], steps=52)
    c.dial(0, z, [(5.5, 28.1, DARK), (5, 28.9, (26, 75, 85)), (4, 29.5, (30, 56, 76)),
                  (3, 29.8, (13, 25, 47)), (2.7, 30, (4, 15, 24))], 'paint', 52)
    c.dial(-2.35, z + 2.1, [(1.07, 29.97, LIGHT), (.72, 30.08, SILVER)], 'light', 13)
    c.dial(-.5, z + 3.25, [(.35, 29.9, LIGHT), (.2, 30, IVORY)], 'light', 9)
    for a in np.arange(36) * pi / 18:
        direction = np.array((np.cos(a), np.sin(a)))
        marks = [(0, z) + f * direction for f in (6.78, 7.18)]
        c.line(marks, 28.68, .16, STEEL)


def bulb(c):
    x, _, z = BULB_PIVOT
    c.dial(x, z, [(3.36, 21.8, (145, 57, 11)), (3.17, 22.85, AMBER),
                      (2.72, 23.6, (255, 176, 45)), (1.7, 24.1, HOT),
                      (.76, 24.36, IVORY)], 'light')


def rocker(c):
    x = 0
    c.panel(x, 59.36, 4.43, 6.9, .94, 25.35, 3.26, IVORY, bevel=.63, slope=-.31)
    for k in (0, 1):
        c.panel(x, 57.3 + k * .68, 3.09, .235, .11, 26.15 - k * .21,
                .31, BRASS, 'metal', .056, 1)


def reset_button(c):
    """A spring-loaded amber tab hinged along its top edge."""
    x, _, top = RESET_PIVOT
    z = top - 2.8
    c.panel(x, z, 9.5, 6.68, 1.07, 26.13, 2.97, AMBER, bevel=.63, slope=-.15)
    c.panel(x, z, 8.69, 4.68, .65, 26.25, .47, DARK, 'matte', bevel=.18, slope=-.15)
    c.label('RESET', x, z, 7.57, 2.33, lambda _, h: 26.32 - .15 * (h - z),
            HOT, 'light', weight=.134)


def lever(c):
    c.dial(15.45, 45, [(2.3, 22.46, RUBBER), (1.6, 23, STEEL), (1.4, 23.5, SILVER)])
    c.panel(15.45, 46.7, 2.15, 5.4, .67, 27.1, 4, SILVER, 'metal', slope=1.48)
    c.dial(15.45, 49, [(1.4, 27.6, STEEL), (3.26, 28.75, (109, 19, 17)),
                       (4.09, 30.8, (163, 23, 18)), (4.2, 31.85, RED),
                       (3.6, 34.1, (240, 49, 25)), (2.15, 35.4, RED),
                       (.54, 36, (239, 64, 34))], 'paint', 32)
    c.dial(14, 50.8, [(.72, 35.51, (253, 127, 91)), (.47, 35.65, IVORY)], 'paint', 12)


def plate(c):
    c.panel(0, 96.4, 56.7, 13.1, 2.44, 20.89, 1.24, SILVER, 'metal')
    c.panel(0, 96.4, 55.65, 12.18, 2, 21.08, .84, IVORY)
    c.panel(0, 98.93, 54.99, 6.6, 1.72, 21.26, .87, EDGE)
    c.label('ACROSS AMERICA', 0, 98.93, 48.3, 4.03, 21.39, IVORY, weight=.133)
    c.label('DRIVER LICENSING', 0, 93.15, 43.7, 2.87, 21.21, DARK, weight=.131)
    for side in (-1, 1):
        c.rivet(side * 24.4, 93.18, 21.2, .72)


def cabinet():
    c = Cabinet()
    # Recessed black plinth, stainless lip, rounded seam and sea-green front casting.
    c.panel(0, 1.5, 65.4, 3, 1.4, 20, 39, RUBBER, 'matte')
    c.panel(0, 4.55, 70, 4.3, 1.9, 22.5, 44, SILVER, 'metal', .9, 5)
    c.panel(0, 7.2, 68.4, 2, .81, 21.8, 42, STEEL, 'metal')
    c.panel(0, 70.15, 66.8, 130.3, 10.8, 16.2, 35.7, TEAL, bevel=2.47, steps=8)
    c.panel(0, 70, 66.9, 130.2, 10.7, 17.4, 2.9, SILVER, 'metal', .7, 8)
    c.panel(0, 70, 65.7, 129.4, 10.6, 20, 3.3, TEAL, bevel=2.38, steps=8)
    for x in (-30.55, 30.55):
        c.panel(x, 67.1, 1.45, 111, .69, 20.37, 1.37, SILVER, 'metal', .45)
        for z in (14.8, 119.7):
            c.rivet(x, z, 20.49, .53)
    for x in (-23, 23):
        for z in range(14, 115, 29):
            # Vertical service strips on the back.
            c.panel(x, z, 1.6, 22.3, .72, -19, 1.3, EDGE)
    badge(c)
    camera(c)
    tube(c)
    switches(c)
    printer(c)
    # Kick plate with rolled edges and warm mounting hardware.
    c.panel(0, 18.9, 56.3, 20.4, 2.7, 20.45, 1.36, EDGE)
    c.panel(0, 18.9, 55, 19.5, 2.4, 20.88, 1., STEEL, 'metal')
    c.panel(0, 18.9, 54.2, 18.8, 2.11, 21.23, .72, SILVER, 'metal')
    for z in (14.3, 17.4, 20.5, 23.6):
        c.panel(0, z, 43.5, 1.5, .7, 21.43, .54, STEEL, 'metal')
        c.panel(0, z - .23, 43.35, .79, .33, 21.71, .56, SILVER, 'metal')
    for x in (-24.3, 24.3):
        for z in (12.1, 25.7):
            c.rivet(x, z, 21.39, .81)
    return c.pieces() + [screen()] + [screen(SCREEN + str(i)) for i in range(1, len(SLIDES) + 1)]


def hull():
    """Continuous closed surface around the cabinet, switch shelf and camera hood."""
    profile = [(0, 32.7, 20), (6, 34.5, 22), (12, 33, 21), (32, 33, 21),
               (50, 33, 21), (59, 33, 23), (65, 33, 23), (77, 33, 23),
               (87, 33, 23), (91, 33, 19.9), (126, 32, 19.9), (131, 29, 20),
               (135, 23, 17)]
    v = np.array([[(x, y, z) for x, y in ((w, -d), (w, 19), (-w, 19), (-w, -d))]
                  for z, w, d in profile], float).reshape(-1, 3)
    t = np.vstack((cap(4)[:, ::-1], bridge(4, len(profile)), cap(4, len(v) - 4)))
    return v, t


def separate(draw, pivot):
    c = Cabinet()
    draw(c)
    pieces = c.pieces()
    for part in pieces:
        for mesh in part.meshes:
            mesh.v -= pivot
    return pieces


def control_box(low, high):
    part = b.box(low, high, DARK)
    return part.v, part.t


def angle_box():
    v, t = control_box((-2.22, -1.84, -3.46), (2.22, -.18, 3.46))
    v[:, 1] += .31 * v[:, 2]
    return v, t


def controls():
    yield ('Switch', 'Rocker switch', SWITCH, separate(rocker, KEY_PIVOT), angle_box())
    yield ('Reset', 'RESET - all scores to 5', RESET, separate(reset_button, RESET_PIVOT),
           control_box((-4.75, -1.48, -6.14), (4.75, -.05, .54)))
    yield ('Lever', 'Sign license', LEVER, separate(lever, LEVER_PIVOT),
           control_box((-4.17, -13.47, -.33), (4.17, -3.95, 8.15)))
    yield ('Camera', 'Take photograph', CAMERA, separate(lens, PHOTO_PIVOT),
           control_box((-7.35, -7.67, -7.35), (7.35, -.24, 7.35)))
    yield ('Plate', 'Driver name', PLATE, separate(plate, PLATE_PIVOT),
           control_box((-28.3, -1.45, -6.48), (28.3, -.17, 6.48)))


def world(point):
    return tuple(a + p for a, p in zip(AT, point))


def references():
    """Movable references pivot in place. The switch numbers run left to right."""
    fixed = b.ref(HERE, MACHINE, AT, name='FCLicenseMachineRef', persist=True)
    fixed += b.ref(MARKER, 0x34, STAND, name='FCLicenseStand', persist=True)
    for i, x in enumerate(ROCKERS):
        at = world((x, *KEY_PIVOT[1:]))
        fixed += b.ref(FIRST_KEY + i, SWITCH, at, name=f'FCLicenseKey{i+1}', persist=True)
    for ref, base, pivot, name in (
            (RESET_HERE, RESET, RESET_PIVOT, 'ResetRef'),
            (HANDLE, LEVER, LEVER_PIVOT, 'Handle'), (PHOTO, CAMERA, PHOTO_PIVOT, 'Lens'),
            (NAME, PLATE, PLATE_PIVOT, 'Name'), (LEFT, LAMP, (-21.8, *BULB_PIVOT[1:]), 'Left'),
            (RIGHT, LAMP, BULB_PIVOT, 'Right'), (FLASH_HERE, FLASH, (0, -39, 113), 'Shutter')):
        fixed += b.ref(ref, base, world(pivot), name='FCLicense' + name,
                       persist=True, flags=0x800 if ref == FLASH_HERE else 0)
    return fixed


def lights():
    """Two warm bulbs by the lens and an initially disabled camera flash."""
    def lamp(number, name, colour, reach, strength, model=''):
        data = sub('EDID', 'FCLicense' + name) + sub('OBND', struct.pack('<6h', -4, -4, -4, 4, 4, 4))
        if model:
            data += sub('MODL', f'{b.FOLDER}\\{model}.nif')
        data += sub('DATA', struct.pack('<iI4BIffIf', -1, reach, *colour, 0, 0, 1., 90., 0, 0.))
        return rec('LIGH', number, data + sub('FNAM', struct.pack('<f', strength)))
    return (lamp(LAMP, 'Bulb', (255, 166, 72), 67, .58, 'LicenseBulb') +
            lamp(FLASH, 'Flash', (255, 242, 211), 305, 2.75))


def machine_model(name, pieces, solid):
    """Name just the screen shape so ProjectUITile never replaces the panel finish."""
    raw = b.model(name, pieces, solid)
    if name != 'FCLicenseMachine':
        return raw
    doc, _ = b.nif.check(raw)
    for index in range(len(SLIDES) + 1):
        suffix = str(index) if index else ''
        screens = [shape for shape in doc.roots[0].children
                   if any(getattr(p, 'file_name', None) == b.art(SCREEN + suffix).encode()
                          for p in shape.properties)]
        if len(screens) != 1:
            raise ValueError('Missing unique license CRT shape')
        screens[0].name = (CRT + suffix).encode()
        if index:
            screens[0].flags |= 1   # App-cull all but the idle message until the machine wakes.
    stream = BytesIO()
    doc.write(stream)
    return stream.getvalue()


def assets(script=None):
    """Emit only original kiosk files, the raw ACTIs and persistent references."""
    acts = b''
    files = {f'textures/{b.FOLDER}/{SCREEN}.dds': idle()}
    for i, label in enumerate(SLIDES, 1):
        files[f'textures/{b.FOLDER}/{SCREEN}{i}.dds'] = idle(label)
    meshes = f'meshes/{b.FOLDER}/'
    files[meshes + 'LicenseBulb.nif'] = b.model('FCLicenseBulb', separate(bulb, BULB_PIVOT))
    body = ('Machine', 'ACROSS AMERICA', MACHINE, cabinet(), hull())
    for tag, title, number, parts, solid in (body, *controls()):
        name = 'FCLicense' + tag
        filename = 'License' + tag + '.nif'
        files[meshes + filename] = machine_model(name, parts, solid)
        bounds = np.vstack([solid[0], *(mesh.v for p in parts for mesh in p.meshes)])
        low, high = np.floor(bounds.min(0)).astype(int), np.ceil(bounds.max(0)).astype(int)
        data = sub('EDID', name) + sub('OBND', struct.pack('<6h', *low, *high))
        data += sub('FULL', title) + sub('MODL', f'{b.FOLDER}\\{filename}')
        if script is not None:
            data += sub('SCRI', script)
        acts += rec('ACTI', number, data)
    return files, acts, references()


def made(folder, script=None):
    """Build into a fresh hall output. Never overwrite existing art."""
    folder = Path(folder)
    if folder.name.lower() != b.FOLDER.lower() or folder.parent.name.lower() != 'meshes':
        raise ValueError('Expected the output meshes/OpenNV folder')
    output = folder.parent.parent
    files, acts, fixed = assets(script)
    if any((output / path).exists() for path in files):
        raise FileExistsError('Build license machine into an empty slot')
    for path, data in files.items():
        target = output / path
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as out:
            out.write(data)
    return acts, fixed
