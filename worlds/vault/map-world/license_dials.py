"""A brass tally rail for the driver's original license machine.

Append the STAT and persistent REFR bytes from made(meshes / "OpenNV")
to the hall. These parts have no collision, activation scripts or menus.
Call DialPaint with 1 after a draft change and 0 to darken the windows.
All coordinates below are relative to license_machine.AT.
"""
from io import BytesIO
from pathlib import Path
import struct

import numpy as np

import build as b
import license_machine as m
from wastes.crosscountry.records import rec, sub

# A80..A87 are already room lights. These new parts start at A90.
RAIL, SCORE, POINTS = (b.OWN | n for n in (0xA90, 0xA91, 0xA92))
HERE = b.OWN | 0xA97
FIRST = HERE + 1
LABELS = 'SPECIAL'
DIGIT = 'FCLDial'
VALUES = range(11)
P = struct.pack

# The shallow wedge clears the top edge of a rocker and the bottom of the CRT.
# Positive lean moves the top away from the driver, canting the face upward.
TRACK = (0., -24.12, 66.90)
METER = (-9.8, -23.96, 45.74)
TRACK_LEAN = .13
METER_LEAN = .20
SCORE_Z = -.95
POINTS_X = (2.65, 7.04)

COPPER = (184, 103, 50)
INLAY = (245, 188, 107)
PETROL = (15, 64, 69)
BLACK = (10, 19, 23)
INK = (18, 30, 32)
CREAM = (255, 229, 171)
AMBER = (255, 165, 51)
HOT = (255, 226, 132)
EMBER = (157, 63, 13)


def mount(parts, at, lean):
    """Apply the same shear to bezel, lenses and strokes. Normals use its inverse."""
    for part in parts:
        for mesh in part.meshes:
            mesh.v[:, 1] += lean * mesh.v[:, 2]
            mesh.n[:, 2] -= lean * mesh.n[:, 1]
            mesh.n = m.unit(mesh.n)
            mesh.v += at
    return parts


def track():
    c = m.Cabinet()
    c.panel(0, 0, 46.72, 6.06, 1.42, -.14, 3.06, m.EDGE, bevel=.37)
    c.panel(0, 0, 46.38, 5.96, 1.37, .16, .91, m.SILVER, 'metal', .19)
    c.panel(0, 0, 45.86, 5.84, 1.19, .33, .53, COPPER, 'metal', .115)
    c.panel(0, 0, 45.44, 5.70, 1.04, .48, .48, PETROL, bevel=.082)
    for s in (-1, 1):
        c.rivet(s * 21.79, 0, .51, .52)
        for z in (-1.25, 1.25):
            c.panel(21.79 * s, z, .47, .24, .1, .57, .15, INLAY, 'metal', .04, 2)
    for label, x in zip(LABELS, m.ROCKERS):
        # Engrave one letter per key, with a narrow pair of registration ticks.
        c.label(label, x, 1.89, 1.62, 1.57, .547, CREAM, 'light', weight=.175)
        for s in (-1, 1):
            c.line([(x + 1.37 * s, 1.86), (x + 2.22 * s, 1.86)], .55, .126, INLAY, 'metal')
    return mount(c.pieces(), TRACK, TRACK_LEAN)


def meter():
    """A two-place points counter between the exposed ends of the louvers."""
    c = m.Cabinet()
    c.panel(0, 0, 22.43, 10.32, 1.97, -.27, 2.71, m.EDGE, bevel=.42)
    c.panel(0, 0, 22.12, 10.04, 1.85, .12, .89, m.SILVER, 'metal', .28)
    c.panel(0, 0, 21.58, 9.58, 1.58, .32, .83, COPPER, 'metal', .26)
    c.panel(0, 0, 21.08, 9.06, 1.42, .46, .58, m.EDGE, bevel=.17)
    c.panel(-4.86, 0, 9.61, 7.34, .91, .58, .45, m.DARK, 'matte', .1)
    c.label('POINTS', -4.86, 1.81, 8.3, 1.66, .66, CREAM, 'light', weight=.147)
    c.line([(-8.91, .19), (-.81, .19)], .68, .14, m.BRASS, 'metal')
    c.label('LEFT', -4.86, -1.63, 7.62, 2.4, .66, CREAM, 'light', weight=.158)
    for s in (-1, 1):
        for z in (-3.67, 3.67):
            c.rivet(s * 9.69, z, .49, .37)
    return mount(c.pieces(), METER, METER_LEAN)


def windows():
    """Seven score windows and two points windows, in the order used by DialPaint."""
    for x in m.ROCKERS:
        yield SCORE, (x, TRACK[1] + TRACK_LEAN * SCORE_Z, TRACK[2] + SCORE_Z)
    for x in POINTS_X:
        yield POINTS, (METER[0] + x, METER[1], METER[2])


def bezel(points):
    c = m.Cabinet()
    w, h = (4.26, 7.1) if points else (5.33, 3.87)
    c.panel(0, 0, w, h, .57, .585, .48, m.BRASS, 'metal', .11)
    c.panel(0, 0, w - .16, h - .19, .46, .682, .38, m.RUBBER, 'matte', .11)
    c.panel(0, 0, w - .4, h - .36, .39, .72, .31, BLACK, 'paint', .078)
    # Thin highlights along the inner lip, separated from the luminous face.
    for s in (-1, 1):
        x = (w / 2 - .26) * s
        c.line([(x, .22 * h), (x, -.22 * h)], .744, .046, INK)
    return c.pieces()


# Each luminous bar has amber shoulders, a hot core and clipped ends.
# Number ten has a dedicated pattern. No font glyph is scaled to twice its cell.
PATTERN = ('abcdef', 'bc', 'abdeg', 'abcdg', 'bcfg',
           'acdfg', 'acdefg', 'abc', 'abcdefg', 'abcdfg')


def bar(c, a, end, width):
    along = m.unit(np.subtract(end, a))
    across = np.array([-along[1], along[0]])
    length = np.linalg.norm(np.subtract(end, a))
    centre = .5 * np.add(a, end)
    v, n, colours = [], [], []
    for scale, depth, colour, bend in ((1., .73, EMBER, 1.), (.87, .803, AMBER, .55),
                                        (.44, .862, HOT, .0)):
        w = width * .5 * scale
        r = length * .5 - width * .37 * (1. - scale)
        profile = [(-r, 0), (-r + w, -w), (r - w, -w), (r, 0), (r - w, w), (-r + w, w)]
        for u, p in profile:
            x, z = centre + u * along + p * across
            nx, nz = bend * (np.sign(p) * across if p else np.sign(u) * along)
            v.append((x, -depth, z))
            n.append((nx, -1., nz))
            colours.append(colour)
    faces = np.vstack((m.bridge(6, 3), m.cap(6, 12)))
    c.add(v, m.unit(np.array(n)), faces, colours, 'light')


def numeral(value, points=False):
    """Seven bars on smoked glass. A one sits on the centre line."""
    c = m.Cabinet()
    x, z, width = (1.28, 2.71, .79) if points else (.92, 1.333, .446)
    offset = 0.
    if value == 10:
        offset = .72
        x = .849
        for low, high in [(-z - .34 * width, -.04), (.04, z + .34 * width)]:
            bar(c, (-1.38, low), (-1.38, high), width)
        value = 0
    if value == 1:
        offset -= x
        z += .44 * width
    left, right = offset - x, offset + x
    gap = .14 * width
    strokes = {
        'a': ((left + gap, z), (right - gap, z)),
        'b': ((right, gap), (right, z - gap)),
        'c': ((right, -z + gap), (right, -gap)),
        'd': ((left + gap, -z), (right - gap, -z)),
        'e': ((left, -z + gap), (left, -gap)),
        'f': ((left, gap), (left, z - gap)),
        'g': ((left + gap, 0), (right - gap, 0)),
    }
    for segment in PATTERN[value]:
        bar(c, *strokes[segment], width)
    piece, = c.pieces()
    return piece


def display(points):
    return mount(bezel(points) + [numeral(i, points) for i in VALUES],
                 (0, 0, 0), METER_LEAN if points else TRACK_LEAN)


def model(name, parts, changing):
    """Give each complete numeral one cull bit. Every window starts dark."""
    raw = b.model(name, parts)
    if not changing:
        return raw
    doc, _ = b.nif.check(raw)
    shapes = list(doc.roots[0].children)
    if len(shapes) != len(parts) or not all(piece.bright for piece in parts[-len(VALUES):]):
        raise ValueError('Expected one shape per numeral at the end of a window')
    for i, shape in enumerate(shapes[-len(VALUES):]):
        shape.name = (DIGIT + str(i)).encode('ascii')
        shape.flags |= 1
    stream = BytesIO()
    doc.write(stream)
    return stream.getvalue()


def references():
    fixed = b.ref(HERE, RAIL, m.AT, name='FCLDialBankRef', persist=True)
    for index, (base, at) in enumerate(windows()):
        fixed += b.ref(FIRST + index, base, m.world(at), name=f'FCLDialWindow{index}', persist=True)
    return fixed


def assets():
    """Own geometry only. Share the cabinet's existing white and flat materials."""
    files = {}
    stats = b''
    for number, label, parts in ((RAIL, 'Bank', track() + meter()),
                                 (SCORE, 'Score', display(False)),
                                 (POINTS, 'Points', display(True))):
        name = 'FCLDial' + label
        filename = f'LicenseDial{label}.nif'
        files[filename] = model(name, parts, number != RAIL)
        bounds = np.vstack([mesh.v for part in parts for mesh in part.meshes])
        low, high = np.floor(bounds.min(0)).astype(int), np.ceil(bounds.max(0)).astype(int)
        data = sub('EDID', name) + sub('OBND', P('<6h', *low, *high))
        data += sub('MODL', f'{b.FOLDER}\\{filename}')
        stats += rec('STAT', number, data)
    return files, stats, references()


def made(folder):
    folder = Path(folder)
    if folder.name.lower() != b.FOLDER.lower() or folder.parent.name.lower() != 'meshes':
        raise ValueError('Expected meshes/OpenNV as for the license cabinet')
    files, stats, fixed = assets()
    if any((folder / name).exists() for name in files):
        raise FileExistsError('Build license dials into an empty slot')
    folder.mkdir(parents=True, exist_ok=True)
    for name, raw in files.items():
        with (folder / name).open('xb') as out:
            out.write(raw)
    return stats, fixed
