"""Where people and animals can walk: the land as it lies, less what is too steep, too deep or in the way.

The streets of the towns keep their own flat patches (``scene.path``). This adds the country round them: both shoulders of
every road, and every place that ``scene.haunts`` names, with a way from there to the nearest road. Even ground gets large
tiles and rough ground small ones. Two tiles that touch share their corners, so a walker passes from any one to the next.
"""
import hashlib
import math
import struct
from functools import lru_cache
from typing import NamedTuple

import numpy as np

from ..home import ROOT
from .blasts import ponds
from .records import sources
from .strewn import PARKED

STEP = 128
STEEP = 84                                      # how much a tile of 128 may rise and still be walked: a third of a right angle
WADE = 44                                       # how deep the water may stand
KNEE, HEAD = 36, 136                            # what reaches into this height above the ground is in the way
SHOULDER = 1150                                 # how far to the side of every road one can walk
LANE = 420                                      # half the width of the way between a place and its road
EVEN = 18                                       # how far the land may lie off a large tile
SIZES = 4, 2, 1                                 # in tiles of 128, largest first
ISLAND = 24                                     # a piece of ground with fewer small tiles than this leads nowhere
MODELS = ROOT / 'local/inspector/models'        # where the inspector keeps the shapes that it has read
COUNTRY = 700                                   # and with this many there is room to live, as on the floor of a wide crater
SPACING = 40.                                   # between the points that stand for a solid shape


class Model(NamedTuple):
    file: str
    low: int                                    # from its own middle down to its foot
    tall: float
    wide: float                                 # from its middle to its furthest corner


@lru_cache(None)
def models():
    """The model of everything that can stand somewhere."""
    found = {}
    for source in sources():
        for kind in (b'STAT', b'MSTT', b'SCOL', b'ACTI', b'CONT', b'TREE', b'FURN', b'DOOR', b'TERM'):
            for form, fields in source.named(kind):
                fields = dict(fields)
                if model := fields.get(b'MODL'):
                    west, south, low, east, north, high = struct.unpack('<6h', fields.get(b'OBND', bytes(12)))
                    found[form] = Model(model.split(b'\0')[0].decode('cp1252'), low, high - low or math.inf,
                                        math.hypot(max(-west, east), max(-south, north)))
    found.update((form, found[twin]) for form, twin in PARKED.items())
    return found


SHAPES = {}                                     # the shape of every thing that was looked at so far


def look(bases):
    """Reads the models of all these things in one go, which takes long only for those that nobody has ever looked at."""
    from ..inspector_files import read
    import scene as scanner
    files = {base: 'meshes\\' + models()[base].file for base in bases if base in models() and base not in SHAPES}
    raws = {}
    for file in set(files.values()):
        try:
            raws[file] = read(file)
        except FileNotFoundError:               # a mark that only the editor shows
            continue
    marks = {file: hashlib.sha256(raw).hexdigest()[:16] for file, raw in raws.items()}
    shapes = scanner._models(raws, marks, MODELS)
    SHAPES.update((base, shapes.get(file)) for base, file in files.items())


@lru_cache(None)
def solid(base, size):
    """Points all over the parts of a thing that one bumps into, close enough together for a thing that is ``size`` times as large."""
    from rays import SOLID
    model, shape = models().get(base), SHAPES.get(base)
    if shape is None or model.tall * size < KNEE:                      # one steps over it, and plants in the grass are this low too
        return np.empty((0, 3))
    corners = shape.corners[np.asarray(shape.kinds) & SOLID != 0].astype(float)
    steps = np.maximum(1, np.ceil(np.ptp(corners, axis=1).max(1, initial=0) * size / SPACING)).astype(int)
    points = [np.empty((0, 3))]
    for n in np.unique(steps):
        u, v = (part.ravel() / n for part in np.meshgrid(np.arange(n + 1), np.arange(n + 1)))
        inside = u + v <= 1 + 1e-9
        a, b, c = (corners[steps == n][:, k, None] for k in range(3))
        points.append((a + u[inside, None] * (b - a) + v[inside, None] * (c - a)).reshape(-1, 3))
    return np.unique(np.rint(np.concatenate(points)), axis=0)


class Ground:
    """One bool for every tile of 128 of a stretch. Rows go north, columns east."""

    def __init__(self, scene):
        self.scene, self.terrain = scene, scene.terrain
        (self.left, right), (self.bottom, top) = scene.r.bounds
        self.shape = (top - self.bottom) * 32, (right - self.left) * 32
        self.corners = self.terrain.heights[1:self.shape[0] + 2, 1:self.shape[1] + 2] * 8.
        four = np.stack([self.corners[:-1, :-1], self.corners[:-1, 1:], self.corners[1:, :-1], self.corners[1:, 1:]])
        self.rise = np.ptp(four, axis=0)
        self.dry = four.min(0) > self.water() - WADE
        self.blocked = np.zeros(self.shape, bool)
        self.seen = 0                           # how many of the things that stand here are marked by now
        self.mark()
        self.survey()

    def water(self):
        """How high the water stands in every tile, far below everything where there is none."""
        level = np.full(self.shape, float(self.scene.r.water))
        for (x, y), height in ponds(self.terrain).items():
            j, i = (y - self.bottom) * 32, (x - self.left) * 32
            level[j:j + 32, i:i + 32] = height
        return level

    def tile(self, x, y):
        return math.floor(y / STEP) - self.bottom * 32, math.floor(x / STEP) - self.left * 32

    def middle(self, j, i):
        return (i + self.left * 32 + .5) * STEP, (j + self.bottom * 32 + .5) * STEP

    def mark(self):
        """Marks the tiles of everything that was put down since the last time."""
        from .strewn import turned
        fresh = self.scene.standing[self.seen:]
        look({thing[0] for thing in fresh})
        for base, x, y, z, turn, scale in fresh:
            points = solid(base, max(1, math.ceil(scale)))
            if not len(points):
                continue
            points = points @ turned(*turn) * scale + (x, y, z)
            above = points[:, 2] - self.heights(points[:, 0], points[:, 1])
            self.cover(points[(above > KNEE) & (above < HEAD), :2], 22)
        self.seen = len(self.scene.standing)
        for a, b, c, d in self.scene.sites:
            j, i = self.tile(a - 24, c - 24)
            v, u = self.tile(b + 24, d + 24)
            self.blocked[max(0, j):max(0, v + 1), max(0, i):max(0, u + 1)] = True

    def heights(self, x, y):
        """The land under many points at once."""
        u, v = x / STEP - self.left * 32, y / STEP - self.bottom * 32
        i, j = (np.clip(np.floor(w).astype(int), 0, n - 1) for w, n in ((u, self.shape[1]), (v, self.shape[0])))
        a, b = u - i, v - j
        h = self.corners
        return (1 - b) * ((1 - a) * h[j, i] + a * h[j, i + 1]) + b * ((1 - a) * h[j + 1, i] + a * h[j + 1, i + 1])

    def cover(self, points, margin):
        for dx in (-margin, margin):
            for dy in (-margin, margin):
                j = np.floor((points[:, 1] + dy) / STEP).astype(int) - self.bottom * 32
                i = np.floor((points[:, 0] + dx) / STEP).astype(int) - self.left * 32
                inside = (j >= 0) & (j < self.shape[0]) & (i >= 0) & (i < self.shape[1])
                self.blocked[j[inside], i[inside]] = True

    def free(self, steep=STEEP):
        """The tiles that one can walk, or with a smaller ``steep`` those that one would camp on."""
        return (self.rise <= steep) & self.dry & ~self.blocked

    def shoulders(self):
        """The tiles along every road."""
        rows, columns = self.shape
        return np.minimum(self.terrain.onroad, self.terrain.saddle)[1:rows + 1, 1:columns + 1] < SHOULDER

    def round(self, x, y, radius):
        """The tiles around a spot."""
        rows, columns = np.ogrid[:self.shape[0], :self.shape[1]]
        return np.hypot((columns + self.left * 32 + .5) * STEP - x, (rows + self.bottom * 32 + .5) * STEP - y) < radius

    def survey(self):
        """Finds the country that hangs together, in ``open``. A gap between two wrecks is free and still leads nowhere."""
        self.mark()
        label = connected(self.free())
        self.open = (label > 0) & (np.bincount(label.ravel())[label] >= COUNTRY)


def shrunk(mask, tiles):
    """Only what has so many tiles of the same all round it."""
    for _ in range(tiles):
        smaller = np.zeros_like(mask)
        smaller[1:-1, 1:-1] = mask[1:-1, 1:-1] & mask[:-2, 1:-1] & mask[2:, 1:-1] & mask[1:-1, :-2] & mask[1:-1, 2:]
        mask = smaller
    return mask


def wanted(ground):
    """The tiles near a road or a haunt, whether one can walk them or not."""
    rows, columns = ground.shape
    near = ground.shoulders()
    x = (np.arange(columns) + ground.left * 32 + .5) * STEP
    y = (np.arange(rows) + ground.bottom * 32 + .5) * STEP
    for a, b, radius in ground.scene.haunts:
        near |= ground.round(a, b, radius)
        c, d = nearest(near_road(ground.terrain, a, b), a, b)
        part = np.clip(((x[None] - a) * (c - a) + (y[:, None] - b) * (d - b)) / max(1., (c - a) ** 2 + (d - b) ** 2), 0, 1)
        near |= np.hypot(x[None] - a - part * (c - a), y[:, None] - b - part * (d - b)) < LANE
    return near


def near_road(t, x, y):
    """Points on every road within a walk of a place."""
    for along in range(-6000, 6001, 250):
        if abs(y + along) < t.r.mouths:
            for low in (False, True):
                for alternate in (False, True):
                    yield t.route(y + along, low, alternate)[0], y + along


def nearest(points, x, y):
    return min(points, key=lambda p: math.hypot(p[0] - x, p[1] - y))


def connected(mask):
    """Numbers every piece of ground that hangs together, side by side. 0 where there is none."""
    label = np.where(mask, np.arange(mask.size).reshape(mask.shape) + 1, 0)
    while True:
        # Each run of ground takes its greatest number, along rows and then along columns, until nothing changes.
        before = label
        for turned in (False, True):
            for backward in (False, True):
                line = label.T if turned else label
                line = _swept(line[:, ::-1])[:, ::-1] if backward else _swept(line)
                label = line.T if turned else line
        if np.array_equal(before, label):
            return label


def pieces(scene):
    """The numbered ground of a baked stretch, streets and country together, and where its first tile lies."""
    mask, shift = scene.land_tiles
    return connected(mask | scene.street_tiles), shift


def _swept(label):
    """Carries the greatest number so far along each run of ground, from left to right."""
    out = label.copy()
    for i in range(1, label.shape[1]):
        out[:, i] = np.where(label[:, i] > 0, np.maximum(out[:, i], np.where(label[:, i - 1] > 0, out[:, i - 1], 0)), 0)
    return out


def polygons(scene, streets):
    """The country as polygons of corners (x, y, z), counter-clockwise, all but what ``streets`` (tile -> height) already covers.

    A corner that a street shares takes the height of the street, so that the two join.
    """
    ground = getattr(scene, 'ground', None) or Ground(scene)
    ground.mark()
    mask = ground.free() & wanted(ground)
    shift = ground.bottom * 32, ground.left * 32
    curb = {}
    paved = np.zeros(ground.shape, bool)
    for (i, j), z in streets.items():
        if 0 <= j - shift[0] < ground.shape[0] and 0 <= i - shift[1] < ground.shape[1]:
            paved[j - shift[0], i - shift[1]] = True
        for corner in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
            curb.setdefault(corner, z)
    label = connected(mask & ~paved)
    mask = (label > 0) & (np.bincount(label.ravel())[label] >= ISLAND)
    scene.land_tiles, scene.street_tiles = (mask, shift), paved
    heights = np.array(ground.corners)
    for (i, j), z in curb.items():
        v, u = j - shift[0], i - shift[1]
        if 0 <= v < heights.shape[0] and 0 <= u < heights.shape[1] and abs(heights[v, u] - z) <= 24:
            heights[v, u] = z
    tiles = _tiled(mask, heights)
    corners = {(j + dj * n, i + di * n) for j, i, n in tiles for dj in (0, 1) for di in (0, 1)} | {(j - shift[0], i - shift[1]) for i, j in curb}
    for j, i, n in tiles:
        ring = []
        for (a, b), (da, db) in (((j, i), (0, 1)), ((j, i + n), (1, 0)), ((j + n, i + n), (0, -1)), ((j + n, i), (-1, 0))):
            ring += [(a + da * k, b + db * k) for k in range(n) if k == 0 or (a + da * k, b + db * k) in corners]
        yield [((i + shift[1]) * STEP, (j + shift[0]) * STEP, float(heights[j, i])) for j, i in ring]


def _tiled(mask, heights):
    """Covers the ground with squares, large ones where the land is even: (row, column, size)."""
    left = mask.copy()
    out = []
    for n in SIZES:
        rows, columns = (length // n * n for length in left.shape)
        whole = left[:rows, :columns].reshape(rows // n, n, columns // n, n).all((1, 3))
        for j, i in zip(*(v * n for v in np.nonzero(whole))):
            if n > 1:
                part = heights[j:j + n + 1, i:i + n + 1]
                s = np.arange(n + 1)[:, None] / n
                t = s.T
                flat = (1 - s) * ((1 - t) * part[0, 0] + t * part[0, n]) + s * ((1 - t) * part[n, 0] + t * part[n, n])
                if np.abs(part - flat).max() > EVEN:
                    continue
            out.append((int(j), int(i), n))
            left[j:j + n, i:i + n] = False
    return out
