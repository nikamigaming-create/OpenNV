"""What the ruined buildings are made with: broken plates and shafts, bars, rubble, and the way into a painted mesh and a file.

Metres, Z up, the front looks along -Y, the origin lies on the ground in the middle of the front edge. Damage is a field: a
function that tells for any points how many metres of sound building still lie between them and the nearest wound; where it
is negative the building is gone. Walls, floors and shafts are cut along the line where it is nought.
"""
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
MODELS = os.path.join(ROOT, 'runtime', 'assets', 'classic', 'props')
SOURCES = os.path.join(ROOT, 'art', 'classic', 'architecture')
PICTURES = os.path.join(HERE, 'renders')

# The names choose the surface in the game; these colours serve the pictures, and the glass, which has no surface of its own.
MATERIALS = {
    'stone': (.24, .215, .17), 'stone_pale': (.48, .43, .33), 'stone_dark': (.042, .039, .036), 'rust': (.18, .065, .027),
    'rust_dark': (.088, .048, .034), 'bronze_worn': (.16, .084, .027), 'steel': (.246, .258, .254), 'steel_dark': (.048, .051, .056),
    'paint_green': (.025, .107, .048), 'ad_green': (.060, .159, .100), 'olive': (.098, .112, .058), 'soil': (.162, .098, .069), 'paint_tan': (.30, .22, .135), 'brick': (.089, .051, .037), 'wood': (.122, .072, .037), 'tin': (.216, .188, .150), 'dirt': (.18, .12, .07), 'glass_dark': (.035, .05, .055)}


class Works:
    """The parts of one building, the chance that breaks it, and how clean the part being built is."""

    def __init__(self, seed):
        self.mounds, self.burnt = [], []
        self.chance = np.random.default_rng(seed)
        self.points, self.faces, self.kinds, self.crease, self.clean = [], [], [], [], []
        self.count, self.grime = 0, 1.
        self.names = []

    def put(self, points, faces, material, crease=30, tone=1.):
        """Keeps a part whose faces already look outward."""
        if material not in self.names:
            self.names.append(material)
        self.points.append(np.asarray(points, float).reshape(-1, 3))
        self.faces += [tuple(i + self.count for i in f) for f in faces]
        self.count += len(self.points[-1])
        self.kinds += [self.names.index(material)] * len(faces)
        self.crease += [crease] * len(faces)
        self.clean += [self.grime * tone] * len(faces)

    def burn(self, left, right, out, up):
        """Fire came out of this opening: the ends of its upper edge, and which ways are out and up."""
        left, right = np.asarray(left, float), np.asarray(right, float)
        self.burnt.append(np.array([left, right, left + out, left + up]))

    def mark(self):
        return len(self.points), len(self.burnt)

    def bend(self, mark, move):
        """Moves everything that was put since the mark, for walls that lean and floors that hang."""
        for i in range(mark[0], len(self.points)):
            self.points[i] = move(self.points[i])
        for i in range(mark[1], len(self.burnt)):
            self.burnt[i] = move(self.burnt[i])

    def lies(self, x, y):
        """The height of the ground or of the highest mound here."""
        hits = [m.ray_cast((x, y, 99.), (0, 0, -1.))[0] for m in self.mounds]
        return max([0., *(h.z for h in hits if h)])

    def triangles(self):
        return sum(len(f) - 2 for f in self.faces)


# ---------------------------------------------------------------------------------------------------------------------
# Damage.
# ---------------------------------------------------------------------------------------------------------------------

_TABLE = np.random.default_rng(11).random((32, 32, 32))


def noise3(p, size):
    """Smooth random numbers from -1 to 1 through space, with lumps of about the given size."""
    q = np.asarray(p, float) / size + 100.
    i = np.floor(q).astype(int)
    f = q - i
    f = f * f * (3 - 2 * f)
    total = 0
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1):
                weight = (f[..., 0] if a else 1 - f[..., 0]) * (f[..., 1] if b else 1 - f[..., 1]) * (f[..., 2] if c else 1 - f[..., 2])
                total = total + weight * _TABLE[(i[..., 0] + a) & 31, (i[..., 1] + b) & 31, (i[..., 2] + c) & 31]
    return total * 2 - 1


def wounds(bites, ragged=1.3, lump=4.):
    """A damage field out of holes, each a centre and three radii."""
    bites = [(np.array(c, float), np.array(r, float)) for c, r in bites]

    def field(p):
        p = np.asarray(p, float)
        d = np.full(p.shape[:-1], 60.)
        for c, r in bites:
            q = (p - c) / r
            k = np.sqrt((q * q).sum(-1))
            d = np.minimum(d, (k - 1) * r.min())
        return d + ragged * noise3(p, lump) + ragged * .5 * noise3(p, lump * .37)
    return field


def shifted(field, metres):
    """The same damage, for something that gave way sooner (negative) or later."""
    return lambda p: field(p) + metres


WHOLE = lambda p: np.full(np.asarray(p).shape[:-1], 60.)


# ---------------------------------------------------------------------------------------------------------------------
# Parts.
# ---------------------------------------------------------------------------------------------------------------------

def bar(w, points, radius, material='rust', sides=3, lids=False):
    """A thin rod through points."""
    points = np.asarray(points, float)
    n = len(points)
    along = np.gradient(points, axis=0)
    along /= np.linalg.norm(along, axis=1, keepdims=True) + 1e-12
    up = min(np.eye(3), key=lambda e: np.abs(along @ e).max())
    side = np.cross(along, up)
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    top = np.cross(side, along)
    radius = np.broadcast_to(radius, (n,))
    a = 2 * np.pi * np.arange(sides) / sides
    rings = points[:, None] + radius[:, None, None] * (np.cos(a)[None, :, None] * side[:, None] + np.sin(a)[None, :, None] * top[:, None])
    faces = [(i * sides + k, (i + 1) * sides + k, (i + 1) * sides + (k + 1) % sides, i * sides + (k + 1) % sides) for i in range(n - 1) for k in range(sides)]
    if lids:
        faces += [tuple(range(sides)), tuple((n - 1) * sides + k for k in range(sides))[::-1]]
    w.put(rings, faces, material, 60)


def rebar(w, at, out, size=1., count=1, reach=1.6):
    """Bars that stand out of a break and bend down."""
    for _ in range(count):
        side = w.chance.normal(0, .35, 3)
        long = reach * size * w.chance.uniform(.45, 1.25)
        way = np.asarray(out, float) + side * .5
        first = at + way * long * .45
        bar(w, [at - np.asarray(out) * .1, first + (0, 0, w.chance.uniform(-.12, .1) * long), first + way * long * .4 + (0, 0, -long * w.chance.uniform(.1, .7))], .032, 'rust_dark')


def plate(w, origin, along, across, us, vs, thick, material, field=WHOLE, rims=(1, 1, 1, 1), jag=.35, bars=0., sag=0., tone=1., under=None):
    """A slab or wall laid out as a grid, cut where the field says it has broken. Its face looks along x across; the back lies
    thick behind it. The rims say which outer edges show: start and end across, start and end along."""
    origin, along, across = (np.asarray(p, float) for p in (origin, along, across))
    normal = np.cross(along, across)
    us, vs = np.asarray(us, float), np.asarray(vs, float)
    grid = origin + us[:, None, None] * along + vs[None, :, None] * across
    sound = field(grid)
    if (sound <= 0).all():
        return
    nu, nv = len(us) - 1, len(vs) - 1
    points, faces, lower, edges, torn = [], [], [], [], []

    def sunk(p, s):
        return p - (0, 0, sag * math.exp(-max(s, 0) / 1.6)) if sag else p
    for i in range(nu):
        for j in range(nv):
            keys = ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))
            s = [sound[k] for k in keys]
            if max(s) <= 0:
                continue
            corners = [grid[k] for k in keys]
            border = (j == 0 and rims[0], i == nu - 1 and rims[3], j == nv - 1 and rims[1], i == 0 and rims[2])
            loop, tags = [], []                                               # each tag tells what the edge after its point is
            for k in range(4):
                m = (k + 1) % 4
                if s[k] > 0:
                    loop.append(sunk(corners[k], s[k]))
                    tags.append(1 if border[k] else 0)
                if (s[k] > 0) != (s[m] > 0):
                    t = s[k] / (s[k] - s[m])
                    p = sunk(corners[k] + (corners[m] - corners[k]) * t, 0)
                    if s[k] > 0:                                              # the break starts here: a ragged line to where it ends
                        loop.append(p)
                        tags.append(2)
                    else:
                        start = loop[-1] if loop and tags[-1] == 2 else None
                        if start is None:
                            loop.append(p)
                            tags.append(1 if border[k] else 0)
                            continue
                        _tear(w, loop, tags, start, p, normal, jag)
                        loop.append(p)
                        tags.append(1 if border[k] else 0)
            if tags[-1] == 2:                                                 # the break ran past the first corner of the cell
                _tear(w, loop, tags, loop[-1], loop[0], normal, jag)
            n, base = len(loop), len(points)
            points += loop + [p - normal * thick for p in loop]
            faces.append(tuple(range(base, base + n)))
            lower.append(tuple(range(base + 2 * n - 1, base + n - 1, -1)))
            for k, tag in enumerate(tags):
                if tag:
                    m = (k + 1) % n
                    (torn if tag == 2 else edges).append((base + k, base + n + k, base + n + m, base + m))
                if tag == 2 and bars and w.chance.random() < bars:
                    m = (k + 1) % n
                    out = np.cross(loop[m] - loop[k], normal)
                    size = np.linalg.norm(out)
                    if size > .15:
                        rebar(w, (loop[k] + loop[m]) / 2 - normal * thick * .5, out / size, 1, 1 + int(w.chance.random() < .4))
    if faces:
        w.put(points, faces + edges, material, 20, tone)
        w.put(points, lower, under or material, 20, tone * .9)
    if torn:
        w.put(points, torn, material, 20, min(1., tone * 1.15))


def _tear(w, loop, tags, start, end, normal, jag):
    """Puts ragged points between the two ends of a break."""
    size = np.linalg.norm(end - start)
    if size < .7 or jag <= 0:
        return
    out = np.cross(end - start, normal) / size
    for t in ((.5,) if size < 1.8 else (.3, .68)):
        loop.append(start + (end - start) * (t + w.chance.uniform(-.1, .1)) + out * w.chance.uniform(-jag, jag) * min(1, size / 2))
        tags.append(2)


def mast(w, section, levels, material, field=WHOLE, bars=0, closed=True, top=False, tone=1., taper=None, held=None):
    """An upright shaft over a ground plan, given counter-clockwise, that breaks off where the field turns bad. Of what is cut
    off from its foot only that stays which still hangs on a floor; held is the damage field of the floors."""
    section = np.asarray(section, float)
    m = len(section)
    middle = section.mean(0)
    levels = np.asarray(levels, float)
    ways = range(m if closed else m - 1)

    def ring(z):
        p = section if taper is None else middle + (section - middle) * taper(z)
        return np.c_[p, np.full(m, z)]
    sound = field(np.c_[np.tile(middle, (len(levels), 1)), levels])
    i = 0
    while i < len(levels):
        run = i
        while run < len(levels) and sound[run] > 0:
            run += 1
        if held and 0 < i < run and (run - i < 2 or held(np.c_[np.tile(middle, (run - i, 1)), levels[i:run]]).max() < 1.2):
            sound[i:run] = -1.
        i = run + 1
    points, faces = [], []

    def ragged(z):
        p = ring(z)
        p[:, 2] += w.chance.uniform(-.55, .55, m)
        return p
    for i in range(len(levels) - 1):
        a, b, low, high = sound[i], sound[i + 1], levels[i], levels[i + 1]
        if a <= 0 and b <= 0:
            continue
        cut = low + (high - low) * a / (a - b) if (a > 0) != (b > 0) else None
        r0 = ring(low) if a > 0 else ragged(min(cut, high - .6))
        r1 = ring(high) if b > 0 else ragged(max(cut, low + .6))
        base = len(points)
        points += list(r0) + list(r1)
        faces += [(base + k, base + (k + 1) % m, base + m + (k + 1) % m, base + m + k) for k in ways]
        if b <= 0 or top and i == len(levels) - 2:
            faces.append(tuple(base + m + k for k in range(m)))
        if a <= 0:
            faces.append(tuple(base + k for k in range(m))[::-1])
        if cut is not None and bars:
            for _ in range(bars):
                rebar(w, np.r_[section[w.chance.integers(m)] * .7 + middle * .3, cut], (0, 0, 1. if b <= 0 else -1.), .8)
    if faces:
        w.put(points, faces, material, 25, tone)


def loft(w, rings, material, start=True, end=True, crease=30, tone=1.):
    """Joins rings of points, each counter-clockwise seen against the way they are stacked."""
    rings = np.asarray(rings, float)
    n, m = rings.shape[:2]
    faces = [(i * m + k, i * m + (k + 1) % m, (i + 1) * m + (k + 1) % m, (i + 1) * m + k) for i in range(n - 1) for k in range(m)]
    if start:
        faces.append(tuple(range(m))[::-1])
    if end:
        faces.append(tuple((n - 1) * m + k for k in range(m)))
    p = rings.reshape(-1, 3)
    middle = rings.mean(1)
    outward = sum(np.cross(p[f[2]] - p[f[0]], p[f[3]] - p[f[1]]) @ (p[list(f)].mean(0) - (middle[j // m] + middle[j // m + 1]) / 2) for j, f in enumerate(faces[:(n - 1) * m]))
    w.put(p, faces if outward >= 0 else [f[::-1] for f in faces], material, crease, tone)


def block(w, centre, half, material, turn=None, tone=1., rough=0.):
    """A plain block; a rough one has had its corners knocked about."""
    corners = np.array([(x, y, z) for z in (-1, 1) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))], float)
    if rough:
        corners *= 1 - w.chance.uniform(0, rough, (8, 3))
    p = corners * half
    if turn is not None:
        p = p @ np.asarray(turn, float).T
    w.put(p + np.asarray(centre, float), [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], material, 20, tone)


def beam(w, a, b, wide, deep, material='rust', up=(0, 0, 1), tone=1.):
    """A rolled steel section from a to b: an I seen from its ends, open to neither side."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    way = (b - a) / np.linalg.norm(b - a)
    side = np.cross(way, up)
    side /= np.linalg.norm(side)
    top = np.cross(side, way)
    h, d, web, lip = wide / 2, deep / 2, wide * .10, deep * .12
    section = ((-h, -d), (h, -d), (h, -d + lip), (web, -d + lip), (web, d - lip), (h, d - lip), (h, d), (-h, d), (-h, d - lip), (-web, d - lip), (-web, -d + lip), (-h, -d + lip))
    loft(w, [[p + side * u + top * v for u, v in section] for p in (a, b)], material, tone=tone)


def turned(x=0, y=0, z=0):
    return np.array(Matrix.Rotation(math.radians(z), 3, 'Z') @ Matrix.Rotation(math.radians(y), 3, 'Y') @ Matrix.Rotation(math.radians(x), 3, 'X'))


def polygon(sides, radius, turn=0.):
    a = turn + 2 * np.pi * np.arange(sides) / sides
    return np.stack([np.cos(a), np.sin(a)], 1) * radius


def heap(w, centre, size, high, material='stone', turn=0., tone=.66):
    """A mound of what came down. Its rim lies a little under the ground, so that it sits on any slope."""
    across, around = (6, 15) if high < 2.6 else (9, 21)
    a = 2 * np.pi * np.arange(around) / around
    points = [(*centre, high * w.chance.uniform(.8, 1.05))]
    for i in range(1, across + 1):
        r = i / across
        uneven = 1 + .22 * np.sin(a * 3 + centre[0]) + w.chance.uniform(-.16, .16, around)
        z = high * (1 - r) ** 1.25 * w.chance.uniform(.45, 1.45, around) - (.45 if i == across else .06 * i)
        ring = np.stack([np.cos(a) * size[0] * r * uneven, np.sin(a) * size[1] * r * uneven], 1)
        c, s = math.cos(turn), math.sin(turn)
        ring = ring @ np.array([[c, s], [-s, c]])
        points += list(np.c_[ring + centre, z])
    faces = [(0, 1 + k, 1 + (k + 1) % around) for k in range(around)]
    for i in range(across - 1):
        p, q = 1 + i * around, 1 + (i + 1) * around
        for k in range(around):
            m = (k + 1) % around
            faces += [(p + k, q + k, q + m), (p + k, q + m, p + m)]
    w.put(points, faces, material, 8, tone)
    w.mounds.append(BVHTree.FromPolygons([tuple(map(float, p)) for p in points], faces))
    for _ in range(int(3 * size[0] * size[1] ** .5)):
        a, r = w.chance.uniform(0, 2 * math.pi), w.chance.uniform(0, 1) ** .7
        half = w.chance.uniform(.14, .5) * np.array([1.3, 1, .6]) * w.chance.uniform(.6, 1.2, 3)
        x, y = centre[0] + math.cos(a) * size[0] * r, centre[1] + math.sin(a) * size[1] * r
        p = np.array([x, y, w.lies(x, y) + half[2] * .3])
        block(w, p, half, material, turned(*w.chance.uniform(-40, 40, 2), w.chance.uniform(0, 360)), tone * w.chance.uniform(.9, 1.25), .4)


def fallen_floor(w, foot, long, wide, slope, turn, material='stone', thick=.32):
    """A great piece of floor that leans where it came down: its foot in the rubble, its broken head in the air."""
    t, a = math.radians(turn), math.radians(slope)
    along = np.array([math.cos(t), math.sin(t), 0])
    across = np.array([-math.sin(t) * math.cos(a), math.cos(t) * math.cos(a), math.sin(a)])
    seed = w.chance.uniform(0, 90, 3)

    def left(p):
        q = p - np.asarray(foot, float)
        u, v = np.abs(q @ along) / long * 2, np.abs(q @ across - wide / 2) / wide * 2
        return (1 - np.maximum(u, v)) * min(long, wide) * .5 + 1.1 * noise3(p + seed, 2.6) + .25
    plate(w, foot, along, across, np.linspace(-long / 2, long / 2, 5), np.linspace(0, wide, 4), thick, material, left, (1, 1, 1, 1), .5, .8)


def leaning(slope, turn):
    """Along and across a piece that leans by its slope and has gone round by its turn, as two directions."""
    t, a = math.radians(turn), math.radians(slope)
    return np.array([math.cos(t), math.sin(t), 0]), np.array([-math.sin(t) * math.cos(a), math.cos(t) * math.cos(a), math.sin(a)])


def fallen_wall(w, foot, bays, slope, turn, material='stone', bay=3.0, storey=3.7, thick=.38):
    """A piece of front that came down whole, with its windows: a storey and a half high."""
    foot = np.asarray(foot, float)
    along, across = leaning(slope, turn)
    out = np.cross(along, across)
    long, high, seed = bays * bay, storey * 1.6, w.chance.uniform(0, 90, 3)

    def left(p):
        q = p - foot
        u, v = q @ along, q @ across
        return np.minimum(np.minimum(u, long - u), np.minimum(v + 1.2, high - v)) + .9 * noise3(p + seed, 2.2) + .15
    for low, top in ((0., 1.1), (3.0, 4.7)):
        plate(w, foot, along, across, np.linspace(0, long, 2 * bays + 1), [low, top], thick, material, left, (1, 1, 1, 1), .4, .8)
    for i in range(bays + 1):
        u0, u1 = max(0, i * bay - .55), min(long, i * bay + .55)
        for low, top in ((1.1, 3.0), (4.7, high)):
            plate(w, foot + out * .12, along, across, [u0, u1], [low, top], thick + .12, material, left, (0, 1, 1, 1), .3, .8)
    for i in range(bays):
        u, v = (i + .5) * bay, 1.1
        if w.chance.random() < .7:
            p = foot + along * u - out * thick * .5
            bar(w, [p + across * v, p + across * (v + .9) + out * w.chance.uniform(-.3, .4), p + across * (v + 1.95)], .05, 'rust_dark')
            bar(w, [p - along * bay * .3 + across * (v + 1.1), p + along * bay * .3 + across * (v + 1.1)], .05, 'rust_dark')


def fallen_parapet(w, at, long, slope, turn, material='stone'):
    """A length of parapet with its coping and the heads of the piers that stood in it."""
    along, across = leaning(slope, turn)
    m = np.stack([along, np.cross(across, along), across], 1)
    at = np.asarray(at, float)

    def piece(x0, x1, deep, low, high, tone=1., bite=0.):
        p = np.array([(x, y, z) for z in (low, high) for x, y in ((x0, -deep), (x1, -deep), (x1, deep), (x0, deep))], float)
        p[[1, 2, 5, 6], 0] += w.chance.uniform(-bite, bite, 4)
        w.put(p @ m.T + at, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], material, 20, tone)
    cut = long * w.chance.uniform(.45, .65)
    piece(0, long, .22, 0, 1.25, bite=.5)
    piece(-.1, cut, .36, 1.25, 1.5, 1.15, .1)
    piece(cut + .12, long - .5, .36, 1.27, 1.52, 1.15, .3)
    for x in np.arange(.5, long - .4, 2.6):
        piece(x - .42, x + .42, .42, -.35, 1.75, 1.05)
    for _ in range(5):
        rebar(w, at + along * w.chance.uniform(.3, long - .3), -across, 1., 1)


def bent_beam(w, points, wide=.32, deep=.5, material='rust', twist=35.):
    """A rolled girder that gave way: the same I along a crooked line."""
    points = np.asarray(points, float)
    way = np.gradient(points, axis=0)
    way /= np.linalg.norm(way, axis=1, keepdims=True)
    side = np.cross(way, (0, 0, 1.))
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    top = np.cross(side, way)
    h, d, web, lip = wide / 2, deep / 2, wide * .10, deep * .10
    section = ((-h, -d), (h, -d), (h, -d + lip), (web, -d + lip), (web, d - lip), (h, d - lip), (h, d), (-h, d), (-h, d - lip), (-web, d - lip), (-web, -d + lip), (-h, -d + lip))
    lean = np.radians(np.linspace(0, w.chance.uniform(-twist, twist), len(points)))
    side, top = side * np.cos(lean)[:, None] + top * np.sin(lean)[:, None], top * np.cos(lean)[:, None] - side * np.sin(lean)[:, None]
    loft(w, [[p + s * u + t * v for u, v in section] for p, s, t in zip(points, side, top)], material)


def big_pieces(w, spots, keep=lambda x, y: True, material='stone'):
    """What can still be told apart in the rubble. A spot is a kind, a place on the ground, a turn and a size."""
    for kind, (x, y), turn, size in spots:
        along, _ = leaning(0, turn)
        z = w.lies(x, y)
        if kind == 'wall':
            back = np.array([-along[1], along[0]])                            # it lies on what it broke itself
            heap(w, np.array([x, y]) + along[:2] * size * 1.5 + back * 3.6, (size * 1.5, 2.6), 1.7, material, math.radians(turn), .62)
            fallen_wall(w, (x, y, z * .6 - .05), size, w.chance.uniform(15, 21), turn, material)
        elif kind == 'parapet':
            fallen_parapet(w, (x, y, z + .25), size, w.chance.uniform(50, 72), turn, material)
        else:
            a = np.array([x, y, z + .1])
            t = np.array([0, .3, .55, .75, 1.])
            rise = np.array([-.05, .03, .06, .17, .31]) * size
            side = np.array([-along[1], along[0], 0]) * size * .16
            bent_beam(w, [a + along * size * k + (0, 0, h) + side * math.sin(k * 2.6) for k, h in zip(t, rise)])


def debris(w, spots, count, material='stone', keep=lambda x, y: True, largest=1.1):
    """Broken pieces of floor and wall, beams and bars strewn over heaps. A spot is a centre, how far it spreads, and its height."""
    placed = 0
    while placed < count:
        (x, y), spread, _ = spots[w.chance.integers(len(spots))]
        dx, dy = w.chance.normal(0, .5, 2) * spread
        if not keep(x + dx, y + dy):
            continue
        placed += 1
        z = w.lies(x + dx, y + dy)
        size = largest * w.chance.uniform(.25, 1) ** 1.6
        turn = turned(*w.chance.uniform(-32, 32, 2), w.chance.uniform(0, 360))
        kind = w.chance.random()
        if kind < .62:
            half = size * np.array([w.chance.uniform(.6, 1.4), w.chance.uniform(.5, 1.), w.chance.uniform(.14, .4)])
            block(w, (x + dx, y + dy, z + half[2] * .5), half, material, turn, w.chance.uniform(.58, .95), .35)
            if size > .7:
                for s in (-1, 1):
                    rebar(w, np.array([x + dx, y + dy, z + half[2] * .5]) + turn[:, 0] * half[0] * .75 * s, turn[:, 0] * s, .9, 1)
        elif kind < .82:
            way = turn @ np.array([1., 0, .25]) * size * 2.4
            c = np.array([x + dx, y + dy, z + .2])
            beam(w, c - way, c + way, .26, .34, 'rust')
        else:
            c = np.array([x + dx, y + dy, z - .1])
            bar(w, [c, c + turn @ np.array([.7, .1, .5]) * size * 1.4, c + turn @ np.array([1.6, .5, .5]) * size * 1.4], .035)


# ---------------------------------------------------------------------------------------------------------------------
# Into one painted mesh.
# ---------------------------------------------------------------------------------------------------------------------

def daylight(v, f, at, normals, rays=26, reach=8.):
    """How much of the open air each corner sees, from 0 to 1."""
    ground = len(v)
    v = np.concatenate([v, [(-150, -150, 0), (150, -150, 0), (150, 150, 0), (-150, 150, 0)]])
    tree = BVHTree.FromPolygons(v.tolist(), f.tolist() + [(ground, ground + 1, ground + 2), (ground, ground + 2, ground + 3)])
    k = np.arange(rays) + .5
    z, a = np.sqrt(1 - k / rays), np.pi * (1 + 5 ** .5) * k
    r = np.sqrt(1 - z * z)
    cone = np.stack([r * np.cos(a), r * np.sin(a), z], 1)
    out = np.empty(len(at))
    for i, (p, n) in enumerate(zip(at, normals)):
        s = np.cross(n, (0, 0, 1.) if abs(n[2]) < .9 else (1., 0, 0))
        s /= np.linalg.norm(s) + 1e-12
        dark = 0.
        for way in cone @ np.stack([s, np.cross(n, s), n]):
            hit = tree.ray_cast(p, way, reach)[3]
            if hit is not None:
                dark += (1 - hit / reach) ** .6
        out[i] = 1 - dark / rays
    return out


STONES = {'stone_pale': .48, 'stone': .24, 'stone_dark': .042}


def soot(w, corners, flow):
    """How black each corner is from the fires that came out of the windows, from 0 to 1."""
    black = np.zeros(corners.shape[:2])
    for left, right, out, up in w.burnt:
        wide = np.linalg.norm(right - left)
        along, out, up = (right - left) / wide, out - left, up - left
        up /= np.linalg.norm(up)
        reach = 5.5 + 2 * noise3(left, 3.)
        near = (np.abs(corners - (left + right) / 2 - up * reach / 2) < reach).all(2)
        q = corners[near] - (left + right) / 2
        u, v, d = np.abs(q @ along) / wide, q @ up, q @ out / max(np.linalg.norm(out), 1e-6)
        s = np.clip(1.7 - 1.6 * u / (1 + .1 * np.maximum(v, 0)), 0, 1) * np.clip(1.15 - v / reach, 0, 1) * (v > -.4) * (d > -1.6) * (d < 1.8)
        black[near] = np.maximum(black[near], s * (1 + .4 * noise3(flow[near] + 9, .9)))
    return np.clip(black, 0, 1)


def weathered(w, corners, normals, light, shade, black, kind, face, clean):
    """Stone changes by area: chalky where dust blew against it and on ledges, black above a fire. The kind of stone goes
    by whole faces; the shade takes up the difference, so that no seam shows between two kinds."""
    for name in STONES:
        if name not in w.names:
            w.names.append(name)
    base = np.array([STONES.get(n, 0.) for n in w.names])
    mine = base[kind] > 0
    z = corners[..., 2]
    drift = 15 + 7 * noise3(corners * (1, 1, .3) + 31, 12.)
    dust = np.clip(1.1 * (1 - z / drift), 0, 1) ** .8
    dust = np.maximum(dust, np.clip(noise3(corners * (1, 1, .55) + 170, 15.) * 1.7 - .12, 0, .75))
    dust = np.maximum(dust, .75 * (normals[..., 2] > .7))
    gain = (1 + 1.25 * dust * np.clip(light * 1.6 - .2, 0, 1)) * (1 - .42 * np.clip(noise3(corners * (1, 1, .4) + 240, 8.) * 2.2, 0, 1))
    wide = (base[kind][:, None] * gain * (1 - .93 * black)).mean(1) * np.minimum(clean, 1)
    count = np.bincount(face)
    wide = (np.bincount(face, wide) / np.maximum(count, 1))[face]
    choice = np.where(wide > .31, 'stone_pale', np.where(wide > .075, 'stone', 'stone_dark'))
    new = np.array([w.names.index(c) for c in choice])
    target = base[kind][:, None] * (.42 + .58 * shade) * gain * (1 - .93 * black)
    fitted = np.clip((target / base[new][:, None] - .42) / .58, 0, 1)
    return np.where(mine, new, kind), np.where(mine[:, None], fitted, shade * (1 - .8 * black))


def drop_loose(w, reach=.15):
    """Leaves out every piece that hangs in the air: it touches nothing that is held up from the ground."""
    points = np.concatenate(w.points)
    _, same = np.unique(np.round(points, 3), axis=0, return_inverse=True)
    root = list(range(len(points)))

    def find(a):
        while root[a] != a:
            root[a] = root[root[a]]
            a = root[a]
        return a
    same = same.ravel().tolist()
    for f in w.faces:
        for i in f[1:]:
            root[find(same[i])] = find(same[f[0]])
    pieces = {}
    for n, f in enumerate(w.faces):
        pieces.setdefault(find(same[f[0]]), []).append(n)
    pieces = list(pieces.values())
    shapes = []
    for faces in pieces:
        used, at = np.unique(np.concatenate([w.faces[n] for n in faces]), return_inverse=True)
        cuts = np.cumsum([len(w.faces[n]) for n in faces])[:-1]
        own = points[used]
        shapes.append((own, BVHTree.FromPolygons(own.tolist(), [q.tolist() for q in np.split(at.ravel(), cuts)])))
    low, top = np.array([p.min(0) for p, _ in shapes]), np.array([p.max(0) for p, _ in shapes])

    def touch(a, b):
        if shapes[a][1].overlap(shapes[b][1]):
            return True
        for one, other in ((a, b), (b, a)):
            p = shapes[one][0]
            p = p[((p > low[other] - reach) & (p < top[other] + reach)).all(1)]
            if any(shapes[other][1].find_nearest(q, reach)[0] is not None for q in p.tolist()):
                return True
        return False
    held = low[:, 2] < .1
    ask = np.flatnonzero(held).tolist()
    while ask:
        a = ask.pop()
        for b in np.flatnonzero(~held & (low <= top[a] + reach).all(1) & (top >= low[a] - reach).all(1)):
            if touch(a, b):
                held[b] = True
                ask.append(int(b))
    gone = {n for i, faces in enumerate(pieces) if not held[i] for n in faces}
    print('LOOSE', int((~held).sum()), 'of', len(pieces), 'pieces left out,', len(gone), 'faces')
    for i in sorted(np.flatnonzero(~held), key=lambda i: -np.prod(top[i] - low[i] + .05))[:8]:
        print('  LOOSE', w.names[w.kinds[pieces[i][0]]], low[i].round(1), top[i].round(1))
    for tag in ('faces', 'kinds', 'crease', 'clean'):
        setattr(w, tag, [q for n, q in enumerate(getattr(w, tag)) if n not in gone])


def assemble(w, name, fires=()):
    """One mesh out of all parts. A fire is a centre and a radius; soot stands over it."""
    drop_loose(w)
    mesh = bpy.data.meshes.new('built')
    mesh.from_pydata(np.concatenate(w.points).tolist(), [], w.faces)
    mesh.polygons.foreach_set('material_index', w.kinds)
    mesh.attributes.new('face', 'INT', 'FACE').data.foreach_set('value', np.arange(len(w.faces), dtype=np.int32))
    for tag, values in (('bend', np.radians(w.crease)), ('clean', w.clean)):
        mesh.attributes.new(tag, 'FLOAT', 'FACE').data.foreach_set('value', np.float32(values))
    shaped = bmesh.new()
    shaped.from_mesh(mesh)
    bend = shaped.faces.layers.float['bend']
    bmesh.ops.dissolve_degenerate(shaped, dist=.002, edges=shaped.edges)
    for edge in shaped.edges:
        edge.smooth = len(edge.link_faces) == 2 and edge.calc_face_angle(0) < min(q[bend] for q in edge.link_faces)
    for q in shaped.faces:
        q.smooth = True
    bmesh.ops.triangulate(shaped, faces=shaped.faces)
    shaped.to_mesh(mesh)
    shaped.free()
    count = len(mesh.polygons)
    v, f, n = np.empty(len(mesh.vertices) * 3, np.float32), np.empty(count * 3, np.int32), np.empty(count * 9, np.float32)
    kind, clean, face = np.empty(count, np.int32), np.empty(count, np.float32), np.empty(count, np.int32)
    mesh.vertices.foreach_get('co', v)
    mesh.polygons.foreach_get('vertices', f)
    mesh.corner_normals.foreach_get('vector', n)
    mesh.polygons.foreach_get('material_index', kind)
    mesh.attributes['clean'].data.foreach_get('value', clean)
    mesh.attributes['face'].data.foreach_get('value', face)
    v, f, n = v.reshape(-1, 3).astype(float), f.reshape(-1, 3), n.reshape(-1, 3, 3).astype(float)
    corners = v[f]
    inward = corners.mean(1, keepdims=True) - corners
    size = np.linalg.norm(inward, axis=2, keepdims=True)
    at = corners + inward * np.minimum(.15, .22 / np.maximum(size, 1e-6)) + n * .03
    keys = np.concatenate([np.round(corners * 100), np.round(n * 6)], 2).reshape(-1, 6).astype(np.int64)
    _, first, back = np.unique(keys, axis=0, return_index=True, return_inverse=True)
    light = daylight(v, f, at.reshape(-1, 3)[first], n.reshape(-1, 3)[first])[back.ravel()].reshape(-1, 3)
    z = corners[..., 2]
    upright = np.clip(1 - np.abs(n[..., 2]) * 1.4, 0, 1)
    flow = corners * (1, 1, .07)                                              # rain draws every stain out downward
    streak = noise3(flow, 1.1) * .6 + noise3(flow + 40, .45) * .4
    patch = noise3(corners + 70, 9.) * .6 + noise3(corners + 20, 3.) * .4
    shade = np.clip((light - .08) / .74, 0, 1) ** .9 * clean[:, None]
    shade *= 1 - upright * .45 * np.clip(streak * 1.5 + .25, 0, 1)
    shade *= 1 - .32 * np.clip(patch * 1.6 + .15, 0, 1)
    shade *= 1 - .25 * np.clip(1 - z / 1.5, 0, 1)
    for centre, radius in fires:
        q = corners - np.array(centre, float)
        rise = np.clip(q[..., 2] / radius, -1, 3)
        wide = np.sqrt(q[..., 0] ** 2 + q[..., 1] ** 2 + np.where(rise < 0, q[..., 2], 0) ** 2) / radius
        smoke = np.clip(1.25 - wide, 0, 1) * np.clip(1.15 - np.maximum(rise, 0) / 2.6, 0, 1) * (1 + .5 * noise3(flow + 9, 2.))
        shade *= 1 - .72 * np.clip(smoke * 1.5, 0, 1)
    kind, shade = weathered(w, corners, n, light, shade, soot(w, corners, flow) * np.clip(light * 2, 0, 1), kind, face, clean)
    span = np.stack([np.linalg.norm(corners[:, (i + 1) % 3] - corners[:, i], axis=1) for i in range(3)], 1).max(1)
    area = np.linalg.norm(np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0]), axis=1)
    worn = np.clip(.75 - area / np.maximum(span, 1e-6) / .5, .12, .75)[:, None]
    worn = np.clip(worn * (.3 + .7 * light) + .25 * np.clip(n[..., 2], 0, 1) * light, 0, 1)
    colour = np.stack([shade, worn, light, np.ones_like(shade)], -1)

    final = bpy.data.meshes.new(name)
    final.from_pydata(v.tolist(), [], f.tolist())
    for material in w.names:
        final.materials.append(plain(material))
    final.polygons.foreach_set('material_index', kind)
    final.polygons.foreach_set('use_smooth', [True] * len(f))
    main = np.abs(np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])).argmax(1)[:, None]
    chart = np.stack([np.where(main == 0, corners[..., 1], corners[..., 0]), np.where(main == 2, corners[..., 1], z)], -1)
    final.uv_layers.new(name='UVMap').data.foreach_set('uv', chart.astype(np.float32).ravel())
    final.color_attributes.new('Color', 'BYTE_COLOR', 'CORNER').data.foreach_set('color', colour.astype(np.float32).ravel())
    final.normals_split_custom_set(n.reshape(-1, 3).tolist())
    thing = bpy.data.objects.new(name, final)
    bpy.context.collection.objects.link(thing)
    bpy.data.meshes.remove(mesh)
    print('TRIANGLES', name, len(f), {str(m): int((kind == i).sum()) for i, m in enumerate(w.names)})
    print('BOUNDS', v.min(0).round(2), v.max(0).round(2), flush=True)
    return thing


def plain(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    surface = m.node_tree.nodes['Principled BSDF']
    surface.inputs['Base Color'].default_value = (*MATERIALS[name], 1)
    surface.inputs['Roughness'].default_value = .22 if name.startswith('glass') else .85
    m.use_backface_culling = True
    return m


def export(name):
    thing = bpy.data.objects[name]
    bpy.ops.object.select_all(action='DESELECT')
    thing.select_set(True)
    bpy.context.view_layer.objects.active = thing
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SOURCES, name + '.blend'), compress=True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(MODELS, name + '.glb'), use_selection=True, export_yup=True, export_vertex_color='ACTIVE', export_all_vertex_colors=True)


# ---------------------------------------------------------------------------------------------------------------------
# Pictures to judge by. The game's own surfaces are only hinted at: the same colours, dirt and rubbed edges.
# ---------------------------------------------------------------------------------------------------------------------

def preview(name):
    for m in bpy.data.objects[name].data.materials:
        tree = m.node_tree
        surface = tree.nodes['Principled BSDF']
        new, link = tree.nodes.new, tree.links.new
        m.use_backface_culling = False                                        # the game draws open shells from both sides too
        if m.name.startswith('glass'):
            continue
        paint, split = new('ShaderNodeVertexColor'), new('ShaderNodeSeparateColor')
        paint.layer_name = 'Color'
        link(paint.outputs[0], split.inputs[0])
        place, grain, coarse = new('ShaderNodeNewGeometry'), new('ShaderNodeTexNoise'), new('ShaderNodeTexNoise')
        grain.inputs['Scale'].default_value, grain.inputs['Detail'].default_value = 4., 8
        coarse.inputs['Scale'].default_value, coarse.inputs['Detail'].default_value = .9, 6
        link(place.outputs['Position'], grain.inputs['Vector'])
        link(place.outputs['Position'], coarse.inputs['Vector'])

        def sums(kind, a, b):
            node = new('ShaderNodeMath')
            node.operation = kind
            for i, value in enumerate((a, b)):
                if isinstance(value, (int, float)):
                    node.inputs[i].default_value = value
                else:
                    link(value, node.inputs[i])
            return node.outputs[0]
        open_ = sums('ADD', .42, sums('MULTIPLY', split.outputs[0], .58))
        # What the sky cannot reach is lit less in the game as well as painted darker.
        open_ = sums('MULTIPLY', open_, sums('ADD', .55, sums('MULTIPLY', split.outputs[0], .45)))
        broad = sums('ADD', .45, sums('ADD', sums('MULTIPLY', coarse.outputs[0], .6), sums('MULTIPLY', grain.outputs[0], .5)))
        rubbed = sums('ADD', 1, sums('MULTIPLY', split.outputs[1], sums('MULTIPLY', grain.outputs[0], .55)))
        tone, scale = sums('MULTIPLY', sums('MULTIPLY', open_, broad), rubbed), new('ShaderNodeVectorMath')
        scale.operation = 'SCALE'
        scale.inputs[0].default_value = MATERIALS[m.name]
        link(tone, scale.inputs['Scale'])
        link(scale.outputs[0], surface.inputs['Base Color'])
        bump = new('ShaderNodeBump')
        bump.inputs['Strength'].default_value, bump.inputs['Distance'].default_value = .35, .05
        link(grain.outputs[0], bump.inputs['Height'])
        link(bump.outputs[0], surface.inputs['Normal'])


def pictures(name, views, which=None):
    """A view: where to look, from where, lens, size, and which way the sun has gone round."""
    os.makedirs(PICTURES, exist_ok=True)
    preview(name)
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE'
    scene.eevee.taa_render_samples = 24
    scene.eevee.use_raytracing = True
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.render.image_settings.file_format = 'JPEG'
    scene.render.image_settings.quality = 88
    world = bpy.data.worlds.new('sky')
    scene.world = world
    world.use_nodes = True
    sky = world.node_tree.nodes['Background']
    sky.inputs[0].default_value, sky.inputs[1].default_value = (.36, .46, .62, 1), .75
    lamp = bpy.data.lights.new('sun', 'SUN')
    lamp.energy, lamp.color, lamp.angle = 4.2, (1, .92, .80), .015
    sun = bpy.data.objects.new('sun', lamp)
    bpy.context.collection.objects.link(sun)
    ground = bpy.data.meshes.new('ground')
    ground.from_pydata([(-900, -900, 0), (900, -900, 0), (900, 900, 0), (-900, 900, 0)], [], [(0, 1, 2, 3)])
    earth = bpy.data.materials.new('ground')
    earth.use_nodes = True
    earth.node_tree.nodes['Principled BSDF'].inputs[0].default_value = (.17, .135, .10, 1)
    earth.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 1
    ground.materials.append(earth)
    bpy.context.collection.objects.link(bpy.data.objects.new('ground', ground))
    for view, (look, eye, lens, size, turn) in views.items():
        if which and view not in which:
            continue
        sun.rotation_euler = [math.radians(a) for a in (50, 0, turn)]
        camera = bpy.data.objects.new('camera', bpy.data.cameras.new('camera'))
        camera.data.lens, camera.data.clip_end = lens, 3000
        camera.location = eye
        camera.rotation_euler = (Vector(look) - Vector(eye)).to_track_quat('-Z', 'Y').to_euler()
        bpy.context.collection.objects.link(camera)
        scene.camera = camera
        scene.render.resolution_x, scene.render.resolution_y = size
        scene.render.filepath = os.path.join(PICTURES, f'{name}_{view}.jpg')
        bpy.ops.render.render(write_still=True)
