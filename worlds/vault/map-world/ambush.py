"""The cable strike in FCRoad, measured from the left seat of Fleet 77.

Call made(out) once for the three streams of STAT, LIGH and persistent
REFR rows. Stage begin/Ambush.txt with the road scripts. No retail inputs.
"""
from math import pi
from pathlib import Path
from struct import pack

import numpy as np

import build as b
from hazards import Coachwork
from wastes.crosscountry.records import rec, ref, sub

BASE = b.OWN | 0x1A00
FIRST = b.OWN | 0x1A20
FOLDER = Path(b.FOLDER) / 'Snare'
IRON = (109, 119, 119)
ZINC = (212, 211, 181)
RED = (188, 49, 27)
PAINT = (236, 198, 114)
DARK = (53, 46, 46)
UP = (0, 0, 1)
FRONT = (0, -1, 0)


def textures():
    """Twisted steel with six lays, and zinc showing through pitted paint."""
    side = 128
    line = (np.arange(side) + .5) / side
    u, v = np.meshgrid(line, line)
    field = b.noise(side, 224) - .5
    nick = np.clip(9 * (field - .14), 0, 1)
    twist = 2 * pi * (6 * v - 2 * u)
    lay = np.cos(twist) * .7 + .22 * np.sin(twist * 3) + .08 * np.cos(twist * 7)
    white = np.full_like(u, 255.)
    for name, grain, colour, shine in (
            ('Galvanized', field + .18 * nick, 239 + 30 * field - 72 * nick, .52),
            ('Braid', .18 * lay, 201 + 49 * lay, .91)):
        dx = np.roll(grain, 1, 1) - np.roll(grain, -1, 1)
        dy = np.roll(grain, 1, 0) - np.roll(grain, -1, 0)
        yield name, b.dds(np.dstack((colour, colour, colour, white)))
        yield name + '_n', b.dds(np.dstack((128 + 274 * dx, 128 + 274 * dy, white, white * shine)))


def finish(kind):
    def path(name):
        return 'textures\\' + str(FOLDER / (name + '.dds')).replace('/', '\\')

    pattern = 'Braid' if kind == 'cable' else 'Galvanized'
    shine, glow = {
        'cable': (.98, (.31, .28, .22)),
        'iron': (.45, (.075, .067, .06)),
        'foil': (.88, (.38, .31, .18)),
        'red': (.41, (.35, .054, .018)),
        'coal': (.12, (2.9, .56, .06)),
        'tip': (.06, (4.1, 2.63, 1.21)),
    }[kind]
    return b.nif.Skin(path(pattern), path(pattern + '_n'), shine=shine, gloss=47., glow=glow)


class Metal(Coachwork):
    def meshes(self):
        """Keep separate pieces on the same finish in a single draw."""
        for kind, rows in self.parts.items():
            vertices, normals, uv, rgb, triangles = zip(*rows)
            starts = np.cumsum([0] + [len(v) for v in vertices[:-1]])
            faces = np.vstack([t + offset for t, offset in zip(triangles, starts)])
            points = np.vstack(vertices)
            colours = np.c_[np.vstack(rgb), np.ones(len(points))]
            yield b.nif.Mesh(finish(kind), points, np.vstack(normals), np.vstack(uv), colours, faces)


def post():
    """A sheave bolted through a salvaged, striped highway delineator."""
    p = Metal()
    p.lathe((0, 0, 0), UP, [(0, 5.9), (9, 5.9), (11, 3.2), (164, 3.2), (174, 4.1)], IRON, 'iron', 12)
    # Folded steel flanges. The worn face and bands are visible in the lamps.
    p.box((-5.3, -3.2, 73), (5.3, -2.4, 169), RED, 'red')
    for side in (-1, 1):
        x = 5.25 * side
        p.box((x - .38, -3.3, 73), (x + .38, .45, 169), IRON, 'iron')
    for z in range(78, 158, 20):
        p.surface([[(-5, -3.27, z), (5, -3.27, z + 6)],
                   [(-5, -3.27, z + 9), (5, -3.27, z + 15)]], PAINT, 'foil')
    for z in (76, 111, 164):
        p.lathe((0, -3.27, z), FRONT, [(0, 1.46), (.75, 1.46), (1.03, 1.23)], ZINC, 'iron', 6)
    # The steel rim is the first part to strike the enamel. Its centre is
    # 185 units above the breakaway socket, the outer radius is seven.
    p.lathe((0, 0, 0), UP, [(166, 4.4), (169, 4.4), (169.3, 3.6), (180.4, 3.6)], DARK, 'iron', 10)
    p.lathe((0, 0, 185), FRONT, [(-3, 6.1), (-2.4, 7), (-1.7, 7), (-.8, 5.75),
                                (.8, 5.75), (1.7, 7), (2.4, 7), (3, 6.1)], ZINC, 'foil', 20)
    p.lathe((0, 0, 185), FRONT, [(3, 4), (3.4, 4), (3.5, 2.4), (4.5, 2.4)], IRON, 'iron', 6)
    return p


def cable():
    """One segment. The second end is the exact pivot of the next section."""
    p = Metal()
    ang = np.linspace(0, 2 * pi, 11)
    verts = []
    uv = []
    for x in (-.32, 42.32):
        verts.append(np.c_[np.full_like(ang, x), 1.17 * np.cos(ang), 1.17 * np.sin(ang)])
        uv.append(np.c_[np.full_like(ang, x / 10.5), ang / (2 * pi)])
    p.surface(verts, ZINC, 'cable', uv=uv)
    return p


def sparks():
    """Three uneven flecks in flight. Local +X points along their velocity."""
    p = Metal()
    for y, z, length, radius in ((0, 0, 9.6, .53), (2.5, -1.5, 5.7, .34), (-1.6, 2.2, 3.8, .27)):
        p.rod([(-length, y * .71, z * 1.3), (-1.1, y, z)], [.044, radius], (255, 150, 50), 'coal', 5)
        p.rod([(-1.1, y, z), (.2, y, z)], [radius, .54 * radius], (255, 239, 180), 'tip', 5)
    return p


def chip():
    """A curl torn out of the red lip, with a bare steel underside."""
    p = Metal()
    fold = np.array([
        [(-4.1, -1, -3), (-.5, -1.2, -3.7), (2.3, -.8, -2.3)],
        [(-3.6, -.2, -.8), (.25, -.7, -.4), (3.8, .24, 1.1)],
        [(-2.1, 1, 2.7), (.18, -.8, 3.7), (2.4, 1.7, 4.1)],
    ])
    p.surface(fold, RED, 'red')
    p.surface(fold, ZINC, 'iron', flip=True)
    p.rod(fold[:, 2], .24, ZINC, 'foil', 5)
    return p


def fastener():
    p = Metal()
    p.lathe((0, 0, 0), UP, [(-3.2, .85), (1.1, .85), (1.2, 2.5), (1.6, 2.5)], ZINC, 'foil', 12)
    p.lathe((0, 0, 0), UP, [(1.65, 1.8), (3, 1.8), (3.2, 1.55)], IRON, 'iron', 6)
    return p


MODELS = (('Delineator', post), ('Hawser', cable), ('Filings', sparks),
          ('Enamel', chip), ('Bolt', fastener))
SLOTS = ('Delineator', *(['Hawser'] * 10), 'Flash', *(['Filings'] * 11), 'Enamel', 'Enamel', 'Bolt')


def made(out):
    """A fresh, small collection of rigid bodies. The cable reuses its mesh."""
    out = Path(out)
    files = {out / 'textures' / FOLDER / (name + '.dds'): data for name, data in textures()}
    forms = {}
    stats = []
    for n, (name, make) in enumerate(MODELS):
        forms[name] = BASE + n
        meshes = list(make().meshes())
        points = np.vstack([mesh.v for mesh in meshes])
        low = np.floor(points.min(0)).astype(int)
        high = np.ceil(points.max(0)).astype(int)
        path = FOLDER / (name + '.nif')
        fields = sub('EDID', 'FCSnare' + name) + sub('OBND', pack('<6h', *low, *high))
        fields += sub('MODL', str(path).replace('/', '\\'))
        stats.append(rec('STAT', forms[name], fields))
        files[out / 'meshes' / path] = b.nif.static('FCSnare' + name, meshes)
    forms['Flash'] = BASE + len(forms)
    fields = sub('EDID', 'FCSnareFlash') + sub('OBND', pack('<6h', -3, -3, -3, 3, 3, 3))
    fields += sub('DATA', pack('<iI4BIffIf', -1, 99, 255, 156, 57, 0, 0, 1., 90., 0, 0.))
    fields += sub('FNAM', pack('<f', 1.62))
    light = rec('LIGH', forms['Flash'], fields)
    refs = [ref(FIRST + n, forms[name], (0, 1900, 10), 0,
                name=f'FCSnare{name}{n}', persist=True, flags=0x800)
            for n, name in enumerate(SLOTS)]
    if any(path.exists() for path in files):
        raise FileExistsError('Cable strike art already exists')
    for path, data in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as stream:
            stream.write(data)
    return b''.join(stats), light, b''.join(refs)
