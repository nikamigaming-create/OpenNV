"""The King Tide: the only supercar left in America, and the only supercharger.

Everything is cut from models of the player's own Tale of Two Wastelands. The
body is the Chryslus show car that still has its paint: its four doors
become two, its roof comes off and its fins grow. An engine block stands in
the front bay. The blower on it is the case of a household recycler, its belt
a tyre, its pulleys the Mechanist's gears, its trumpets lampshades. The
motorcycle gives the pipes, the old sign letters the name.
Coordinates as in salvage.py: +X right, +Y forward, +Z up, ground at zero, and
the driver sits over x = 0, left of the car's own middle.
"""
from dataclasses import dataclass, replace
import io

import numpy as np
from PIL import Image

from worlds import inspector_files, nif_shapes
from worlds.cinematic.crossing_assets import norm
from . import gyro, route_shop, salvage
from .drivable_pickup import CENTER
from .salvage import rotation

X = float(CENTER[0])                               # the middle of the car
SHOW_CAR = 'vehicles/car03_clean.nif'
HANDLE = (24, (-38.23, -95.88, 85.64))
RECYCLER = ('clutter/recycler/recycler.nif', 'Recycler:0')
ENGINE = ('clutter/engineblock/engine block01.nif', 'Engine Block01:1')
GEAR = ('clutter/mechanist/mechanistgearsmall.nif', 'MechanistGearSmall:9')
SHADE = ('clutter/junk/sslampshade.nif', 'SSLampshade:0')
TIRE, TIRE_PIECE = (SHOW_CAR, 'Object08:2'), (268, (-180.25, 77.95, 41.01))
RIM = ('clutter/junk/autowheel01.nif', 'AutoWheel01:7')
# The show car's own steering wheel: its rim and hub, then spokes and column.
RIM_AND_HUB = ((224, (-94.81, -44.91, 84.89)), (33, (-102.91, -44.91, 82.33)))
SPOKES = ((8, (-95.09, -44.91, 75.04)), (8, (-98.41, -54.21, 84.01)), (8, (-98.38, -35.88, 83.69)), (8, (-101.39, -44.91, 92.31)))
COLUMN = (10, (-128.99, -44.83, 72.68))
LETTER = 'nvdlc03/clutter/signs/letters/{}.nif'

# Where the show car's lengths and heights go, front at minus x in its own model.
# The rear doors shrink to nothing much, and what they lose goes to the hood.
LENGTHS = ((-300, 265.5), (-138, 115), (-115, 55.5), (-25, -28), (95, -73), (300, -263.6))
HEIGHTS = ((0, -9.5), (29, 16), (97, 76), (136, 103), (160, 120))
WIDE = 1.03
RAKE = .02                                         # nose down, tail up
BELT, GLASS = 77, 91                               # where the doors end, and the edge of the cut down windshield
FIN, FLARE = 62, 9                                 # how much the fins grow, and how far the hips over the rear wheels stand out
HIPS = ((-180, 10), (149, 25))                     # where the show car has its wheels, and how much the fenders rise over them


@dataclass(frozen=True)
class Axle:
    y: float
    track: float                                   # from the middle to the middle of a tire
    radius: float
    width: float
    arch: float                                    # air between the tread and the body
    inside: float                                  # and beside it, where a steered wheel swings


FRONT = Axle(154., 88., 34., 21., 8., 19.)
REAR = Axle(-123., 93., 40., 36., 7., 4.)
AXLES = {'Front': FRONT, 'Rear': REAR}

SEAT = np.array((0., -5.6, 32.))                   # the top of the driver's cushion
WHEEL = SEAT + (0, 34.6, 50)                       # the steering wheel, where the driver's hands are

# The supercharger is a part of its own. A mount is the middle of the pad it
# is bolted to, and its size there.
ENGINE_AT = 150.
MOUNTS = {
    'kingtide': ((X, ENGINE_AT, 80.), 1.),
    'runner': ((X, 126., 95.), .8),                # on the open block of the raiders' interceptor
    'driver': ((X, 138., 121.), .9),               # through the hood of the pickup
}


FOLDER = 'FCRoadCars\\KingTide'
DEEP_GREEN = (4, 84, 80)


def picture(path):
    return np.asarray(Image.open(io.BytesIO(inspector_files.read(path))).convert('RGB')).astype('f4')


def chromed(rgb):
    """The same picture in clean chrome, and how much each dot of it mirrors."""
    grey = rgb.mean(2)
    low, high = np.percentile(grey, (4, 96))
    light = np.clip((grey - low) / max(high - low, 1), 0, 1)
    return (70 + 165 * light)[..., None] * (.97, 1., 1.02), .35 + .6 * light


def tinted(rgb):
    """The show car's windows are nearly black. A driver looks through these."""
    return np.dstack([rgb, np.full(rgb.shape[:2], 70.)]), np.full(rgb.shape[:2], .5)


def painted(rgb):
    """The show car's blue as deep sea green, and its grey trim as chrome. The brown carpet stays."""
    blue = rising(rgb[..., 2] - rgb[..., 0], 12, 40)[..., None]
    shade = rgb.mean(2) / np.median(rgb.mean(2)[blue[..., 0] > .5])
    shade = np.interp(shade, (0, .6, .75, 2), (0, .6, .93, 1.25))         # polished: scratches go, and the deep lines of the vents stay
    trim = (rising(rgb.mean(2), 40, 90) * rising(-np.ptp(rgb, axis=2), -40, -20))[..., None] * (1 - blue)
    chrome, mirror = chromed(rgb)
    out = rgb * (1 - blue - trim) + shade[..., None] * DEEP_GREEN * blue + chrome * trim
    nozzle = np.s_[int(.67 * len(rgb)):int(.84 * len(rgb)), int(.19 * len(rgb)):int(.37 * len(rgb))]       # the ring and cone of the jet
    out[nozzle] = chrome[nozzle]
    mask = .3 * blue[..., 0] + mirror * trim[..., 0]
    mask[nozzle] = mirror[nozzle]
    return out, mask


# Sheets of the game that this car wears in another coat: our name, and how it is made.
COATS = {
    'textures\\vehicles\\car03_clean.dds': ('paint', painted),
    'textures\\clutter\\recycler\\recycler.dds': ('blower', chromed),
    'textures\\clutter\\questitems\\mechanistgear01.dds': ('pulley', chromed),
    'textures\\clutter\\junk\\ssbottle_d.dds': ('trumpet', chromed),
    'textures\\vehicles\\motorcycle01.dds': ('pipe', chromed),
    'textures\\clutter\\junk\\flagpole.dds': ('rail', chromed),
    'textures\\vehicles\\carglass_clean.dds': ('glass', tinted),
    'textures\\nvdlc03\\clutter\\nvdlc03letters.dds': ('letter', chromed),
    'textures\\architecture\\urban\\autowheel01.dds': ('rim', lambda _: chromed(picture('textures\\vehicles\\autowheel01_clean.dds'))),
}


def coat(name, kind=''):
    return f'textures\\{FOLDER}\\{name}{kind}.dds'


class Donors(salvage.Parts):
    """All of the player's games, and also the models that shine."""
    def __init__(self):
        self.nif = route_shop.workshop().nif
        self.loaded = {}

    def shape(self, path, name):
        if path not in self.loaded:
            self.loaded[path] = nif_shapes.read_stream(io.BytesIO(inspector_files.read('meshes/' + path)))
        found = [part for part in self.loaded[path] if part['name'] == name and not part['hidden']]
        if len(found) != 1:
            raise ValueError(f'Expected one visible {name} in {path}, got {len(found)}')
        part, = found
        mat = part['mat']
        diffuse, normal = (norm(name).replace('/', '\\') for name in mat['tex'][:2])
        if diffuse in COATS:
            diffuse = coat(COATS[diffuse][0])
        skin = self.nif.Skin(diffuse, normal, alpha=-1 if mat['cutoff'] is None else round(mat['cutoff'] * 255),
                             blend=mat['blend'], shine=.12 if mat['spec'] else 0., colours=part['col'] is not None and mat['vcol'])
        return salvage.Piece(path, name, part['v'], part['n'], part['uv'], part['col'], part['t'], skin)


def coats(folder):
    """Paint our copies of the sheets, each with a picture of what mirrors."""
    from .signs import dds
    target = folder / 'textures' / FOLDER.replace('\\', '/')
    target.mkdir(parents=True, exist_ok=True)
    sheets = {}
    for source, (name, made) in COATS.items():
        sheets[name], mirror = made(picture(source))
        sheets[name + '_m'] = np.repeat(mirror[..., None] * 255, 3, 2)
    for name, dots in sheets.items():
        dds(Image.fromarray(np.clip(dots, 0, 255).astype('u1')), name, target, cutout=dots.shape[2] == 4)


def bent(piece, bend):
    """The piece with every corner moved by ``bend``, and its normals turned with the surface."""
    step = .01
    slopes = np.stack([(bend(piece.v + axis * step) - bend(piece.v - axis * step)) / (2 * step) for axis in np.eye(3)], 1)
    n = np.linalg.solve(slopes, piece.n[..., None])[..., 0]
    return replace(piece, v=bend(piece.v), n=n / np.linalg.norm(n, axis=1, keepdims=True))


def sized(piece, *size):
    return bent(piece, lambda v: (v - piece.middle) * size)


def rows(piece):
    """Place, normal, place on the sheet and colour of each corner, side by side."""
    return np.hstack([piece.v, piece.n, piece.uv] + ([] if piece.col is None else [piece.col]))


def joined(piece, v, t):
    """The piece again from such rows and the triangles between them."""
    used, index = np.unique(t, return_inverse=True)
    place, normal, sheet, colour = np.split(v[used], (3, 6, 8), axis=1)
    return replace(piece, v=place, n=normal, uv=sheet, col=None if piece.col is None else colour, t=index.reshape(-1, 3))


def finer(piece, size, away=None):
    """Halve every edge longer than ``size``, or only those that come where ``away``, a distance, is below zero.
    Neighbours share their edges and so split them alike: no crack opens when the sheet is bent afterwards."""
    v, t = rows(piece), piece.t
    while True:
        corners = v[t][..., :3]
        after = np.roll(corners, -1, axis=1)
        length = np.linalg.norm(corners - after, axis=2)
        long = length > size
        if away:
            long &= away((corners + after) / 2) < length / 2
        if not long.any():
            return joined(piece, v, t)
        # Turn each triangle until its first edge is a long one, and its last edge a short one if it has any.
        start = [next((i for i in range(3) if row[i] and not row[i - 1]), 0) for row in long]
        order = (np.array(start)[:, None] + np.arange(3)) % 3
        t, long = np.take_along_axis(t, order, 1), np.take_along_axis(long, order, 1)
        middles = [len(v) + len(t) * i + np.arange(len(t)) for i in range(3)]
        v = np.vstack([v, *((v[t[:, i]] + v[t[:, (i + 1) % 3]]) / 2 for i in range(3))])
        (a, b, c), (ab, bc, ca), count = t.T, middles, long.sum(1)
        new = [t[count == 0]]
        for splits, faces in ((1, ((a, ab, c), (ab, b, c))), (2, ((a, ab, c), (ab, bc, c), (ab, b, bc))), (3, ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca)))):
            new += [np.stack(face, 1)[count == splits] for face in faces]
        t = np.vstack(new)


def cut(piece, side):
    """The part of a piece where ``side`` is not below zero, cut clean through the triangles on the line."""
    v = rows(piece)
    reach = side(piece.v)
    kept = [piece.t[(reach[piece.t] >= 0).all(1)]]
    extra = []
    for face in piece.t[(reach[piece.t] >= 0).any(1) & (reach[piece.t] < 0).any(1)]:
        ring = []
        for a, b in zip(face, np.roll(face, -1)):
            if reach[a] >= 0:
                ring.append(a)
            if (reach[a] >= 0) != (reach[b] >= 0):
                ring.append(len(v) + len(extra))
                extra.append(v[a] + (v[b] - v[a]) * reach[a] / (reach[a] - reach[b]))
        kept.append(np.array([(ring[0], ring[i], ring[i + 1]) for i in range(1, len(ring) - 1)]))
    v, t = np.vstack([v, *extra]), np.vstack(kept)
    return joined(piece, v, t) if len(t) else None


def rising(value, start, end):
    """0 before ``start``, 1 after ``end``, and a soft way between them."""
    part = np.clip((value - start) / (end - start), 0, 1)
    return part * part * (3 - 2 * part)


def body_line(v):
    """From the show car's own model to where this car has the same point."""
    (x_from, y_to), (z_from, z_to) = (np.array(rows, float).T for rows in (LENGTHS, HEIGHTS))
    x, y, z = v.T
    side = np.abs(y)
    bumps = [height * rising(-np.abs(x - at), -70, -25) for at, height in HIPS]
    hip = sum(bumps) * rising(side, 46, 70) * rising(z, 58, 82)
    # A fin takes over from the hip behind the rear wheel, and only climbs from there.
    at, height = HIPS[1]
    crest = height + (FIN - height) * rising(x, at - 10, 300)
    # It grows out of the few inches above the chrome strip, evenly, so that its side stays flat.
    fin = np.where(x > at, crest - bumps[1], 0) * rising(side, 62, 84) * np.clip((z - 82) / 7, 0, 1)
    flare = FLARE * bumps[1] / height * rising(side, 46, 70)
    forward = np.interp(x, x_from, y_to)
    up = np.interp(z, z_from, z_to) + fin + hip - RAKE * forward
    return np.stack([X + y * WIDE + np.sign(y) * flare, forward, up], 1)


def fins(v):
    """How far a point of the show car is from where the fins grow."""
    return np.max([HIPS[1][0] - v[..., 0], 66 - np.abs(v[..., 1]), 74 - v[..., 2]], 0)


def repainted(piece, grown):
    """Fresh paint and a smooth shine where the sheet grew into a fin, or both would be drawn out into streaks.
    The upper half of the show car's picture is nothing but paint."""
    plain = (piece.uv[piece.t][..., 1] % 1 < .5).all(1) & grown[piece.t].all(1)
    v, t = rows(piece), piece.t.copy()
    fresh = v.copy()
    fresh[:, 6:8] = np.stack([piece.v[:, 1] / 400, .05 + (piece.v[:, 2] - 60) / 400], 1)
    a, b, c = piece.v[piece.t[plain]].transpose(1, 0, 2)
    faces = np.repeat(np.cross(b - a, c - a), 3, axis=0)
    # Corners at one place share their shine, but not with the lining on the other side of the sheet.
    _, place = np.unique(np.column_stack([piece.v.round(2), piece.n[:, 0] > 0]), axis=0, return_inverse=True)
    shine = np.zeros((place.max() + 1, 3))
    np.add.at(shine, place.ravel()[piece.t[plain].ravel()], faces)
    shine = shine[place.ravel()]
    fresh[:, 3:6] = shine / np.maximum(np.linalg.norm(shine, axis=1, keepdims=True), 1e-9)
    t[plain] += len(v)
    return joined(piece, np.vstack([v, fresh]), t)


def arches(v):
    """How far outside all four wheel arches a point is."""
    return np.min([np.maximum(np.hypot(v[..., 1] - axle.y, v[..., 2] - axle.radius) - axle.radius - axle.arch,
                              axle.track - axle.width / 2 - axle.inside - np.abs(v[..., 0] - X)) for axle in AXLES.values()], 0)


def roofless(piece):
    """The roof comes off at the belt. In front the foot of the windshield stays, behind the seats the back of the cabin as a fairing."""
    dash, back = (lambda v: v[:, 1] - 18), (lambda v: v[:, 1] + 48)
    edge, belt = (lambda v: GLASS - v[:, 2]), (lambda v: BELT - v[:, 2])
    behind, middle = (lambda v: -back(v)), (lambda v: -dash(v))
    for sides in ((dash, edge), (middle, back, belt), (behind,)):
        part = piece
        for side in sides:
            part = part and cut(part, side)
        if part:
            yield part


def bay(v):
    """Outside the hole in the hood that the engine stands in."""
    outside = np.maximum(np.abs(v[:, 0] - X) - 25, np.abs(v[:, 1] - ENGINE_AT) - 47)
    return np.maximum(outside, 60 - v[:, 2])


class Speedshop(gyro.Shed):
    """Bolts parts down as the gyro's shed does, and reshapes sheet metal first."""
    def panel(self, name, *cuts, off=()):
        flat = gyro.without(self.stock.shape(SHOW_CAR, name), *off)
        # The lining lies right under the paint. Bent, it would come through here and there.
        lining = (flat.n[:, 2] < -.3) & (flat.v[:, 2] > 65) & (np.abs(flat.v[:, 1]) < 78)
        flat = replace(flat, v=flat.v + 1.5 * flat.n * lining[:, None])
        flat = finer(finer(flat, 24), 6, fins)
        piece = repainted(bent(flat, body_line), fins(flat.v) < 0)
        piece = finer(piece, 7, lambda v: arches(v) - 10)
        for side in (arches, *cuts):
            piece = piece and cut(piece, side)
        for part in roofless(piece) if piece else ():
            self.rig.add(part, (0, 0, 0))
            if name == 'window:4':
                self.edged(part)

    def edged(self, glass):
        """A chrome rail along the cut edge of the windshield."""
        edge = np.unique(glass.v[(np.abs(glass.v[:, 2] - GLASS) < .01) & (glass.v[:, 1] > 0)].round(2), axis=0)
        edge = edge[np.argsort(np.arctan2(edge[:, 1], edge[:, 0] - X))]
        for start, end in zip(edge, edge[1:]):
            if np.linalg.norm(end - start) > 1:
                self.tube(start, end, 1.8)

    def body(self):
        self.panel('Car03_Clean:0', off=(*SPOKES, COLUMN))
        self.panel('Car03_Clean:1', off=RIM_AND_HUB)
        for name in ('Object02:0', 'Object03:0', 'Object05:0', 'Object06:0', 'Object07:0', 'window:4'):
            self.panel(name)
        self.panel('Object04:0', off=((24, (37.74, -94.72, 85.64)),))       # the rear door gives up its handle
        handle = self.cut((SHOW_CAR, 'Object03:0'), *HANDLE)                # the show car has none on the right
        half = rotation('z', 180)
        self.rig.add(bent(replace(handle, v=(handle.v - HANDLE[1] * np.array((1, 0, 0))) @ half + HANDLE[1] * np.array((1, 0, 0)), n=handle.n @ half), body_line), (0, 0, 0))
        self.panel('Object01:0', bay)

    def cockpit(self):
        for side in (-1, 1):
            booth = self.stock.shape(SHOW_CAR, 'DinerBooth05')
            self.bolt(booth, (X + side * 30, SEAT[1] - 8, 14), yaw=-90, scale=.86)
        rake = rotation('z', -90) @ rotation('x', -16)
        middle = RIM_AND_HUB[0][1]
        turning = [self.cut((SHOW_CAR, 'Car03_Clean:1'), *piece) for piece in RIM_AND_HUB] + [self.cut((SHOW_CAR, 'Car03_Clean:0'), *piece) for piece in SPOKES]
        for part in turning:
            self.rig.add(part, WHEEL, origin=middle, turn=rake, scale=.82, joint=('Steering', WHEEL))
        self.rig.add(self.cut((SHOW_CAR, 'Car03_Clean:0'), *COLUMN), WHEEL, origin=middle, turn=rake, scale=.82)
        self.tube(WHEEL + (0, 39, -28.5), WHEEL + (0, 81.5, -59.5), 2)

    def band(self):
        """Only the tread of a tire, seen from outside and from inside."""
        tire = sized(self.cut(TIRE, *TIRE_PIECE), 1, 1, 1)
        tread = cut(tire, lambda v: np.hypot(v[:, 0], v[:, 2]) - .9 * np.ptp(tire.v[:, 2]) / 2)
        return tread, replace(tread, n=-tread.n, t=tread.t[:, ::-1])

    def tubs(self):
        """Rubber inside the wheel arches, so that nobody looks through them into the car."""
        _, inside = self.band()
        upper = cut(inside, lambda v: v[:, 2])
        out = upper.v * (1, 0, 1) / np.linalg.norm(upper.v[:, ::2], axis=1, keepdims=True)
        across = upper.v[:, 1:2] / np.ptp(upper.v[:, 1])
        axis = np.array((0., 1., 0.))
        for axle in AXLES.values():
            radius, wide = axle.radius + axle.arch + .3, axle.width + axle.inside
            tub = replace(upper, v=out * radius + across * axis * wide, n=-out)
            for side in (-1, 1):
                wall = replace(upper, v=out * radius * (.5 + side * across) - axis * side * wide / 2, n=np.tile(axis * side, (len(out), 1)))
                for part in (tub, wall):
                    self.rig.add(part, (X + side * (axle.track - axle.inside / 2 - 2), axle.y, axle.radius), origin=(0, 0, 0), turn=rotation('z', -90))

    def wheels(self):
        tire, rim = self.cut(TIRE, *TIRE_PIECE), self.stock.shape(*RIM)
        tread = np.linalg.norm((tire.v - tire.middle)[:, ::2], axis=1).max()
        for end, axle in AXLES.items():
            hub = axle.track + 4
            self.tube((X - hub, axle.y, axle.radius), (X + hub, axle.y, axle.radius), 5)
            round_, wide = axle.radius / tread, axle.width / np.ptp(tire.v[:, 1])
            for letter, side in (('L', -1), ('R', 1)):
                at = np.array((X + side * axle.track, axle.y, axle.radius))
                joint = (end + letter, at)
                self.rig.add(sized(tire, round_, wide, round_), at, turn=rotation('z', -90 * side), joint=joint)
                large = axle.radius * 1.4 / np.ptp(rim.v[:, 1])
                self.rig.add(sized(rim, axle.width * .96 / np.ptp(rim.v[:, 0]), large, large), at, turn=rotation('z', 180 if side < 0 else 0), joint=joint)

    def engine(self):
        block = self.stock.shape(*ENGINE)
        self.bolt(block, (X, ENGINE_AT, 18), scale=1.15, yaw=180)

    def pipes(self):
        for side, pipe in zip((1, -1), gyro.PIPES):                     # the fishtails look back
            fitted = sized(self.cut(gyro.BIKE, *pipe), .858, 1, 1)
            self.bolt(fitted, (X + side * 99, 14.5, 24), origin=(0, 0, 0), yaw=-90, scale=1.6)

    def name(self):
        """KING TIDE down both front fenders, the K and the T twice as tall."""
        small = 7.
        for side, yaw in ((-1, 0), (1, 180)):
            at = 0.
            letters = []
            for c in 'KING TIDE':
                if c == ' ':
                    at += small * .5
                    continue
                letter = self.stock.shape(LETTER.format(c.lower()), f'{c}:0')
                scale = small * (2 if c in 'KT' else 1) / np.ptp(letter.v[:, 2])
                wide = np.ptp(letter.v[:, 1]) * scale
                letters.append((letter, at + wide / 2, scale))
                at += wide + small * .16
            for letter, along, scale in letters:
                y = 84 + side * (along - at / 2)
                thick = np.ptp(letter.v[:, 0]) * scale
                self.bolt(letter, (X + side * (96 + thick / 2), y, 46), yaw=yaw, scale=scale)


def supercharger(rig, stock, at, size=1.):
    """The blower with its belt and trumpets, as one joint that can be taken off and put on any engine."""
    shop = Speedshop(stock)
    shop.rig = rig
    at = np.array(at, float)
    joint = ('Supercharger', at)

    def bolt(part, place, **how):
        shop.bolt(part, at + np.array(place) * size, scale=size, joint=joint, **how)

    middle = np.array((.08, -.06, 63.25))
    ribs = [(96, (x, 9.36, 102.02)) for x in (21.99, -.61, -21.85)] + [(36, (x, 15.75, z)) for x in (-44.63, 44.74) for z in (85.54, 66.25, 46.68)]
    for piece in ((314, middle), *ribs):
        case = shop.cut(RECYCLER, *piece)
        shape = bent(case, lambda v: (v - middle) * (.38, .40, .36))
        bolt(shape, (0, 0, 15), origin=(0, 0, 0))
    gear = sized(shop.stock.shape(*GEAR), .8, .8, .8)
    for z in (-22, 14):
        bolt(gear, (0, 37, z), origin=(0, 0, 0), pitch=90)
    for face in shop.band():
        bolt(sized(face, .36, .36, .84), (0, 37.5, -4), origin=(0, 0, 0))
    shade = sized(shop.stock.shape(*SHADE), .5, .5, .8)
    for side in (-1, 1):
        for y in (-26, -9, 8, 25):
            bolt(shade, (side * 7.5, y, 28.5), pitch=180)


def assemble(stock):
    shop = Speedshop(stock)
    shop.body()
    shop.cockpit()
    shop.engine()
    shop.tubs()
    shop.wheels()
    shop.pipes()
    shop.name()
    supercharger(shop.rig, stock, *MOUNTS['kingtide'])
    return shop.rig
