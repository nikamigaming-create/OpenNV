"""Animals as one smooth body: limbs that flow into each other, with the surface drawn on them as height.

A limb is a line with a section that changes along it. For any place in space it says how far its skin is, how far along the limb and
how far round it that is. The skin's drawing (scales, folds, feathers) is a function of these, in metres. The same drawing raises the
mesh where it is coarse and becomes the relief picture where it is fine, so both always agree.

Metres. The animal looks along +Y, its right is +X, up is +Z. Needs only numpy: it runs in Blender and outside it.
"""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

import numpy as np

SAMPLES = 96                              # places on the line of a limb
CHUNK, HANDS = 200_000, 6                 # points in a handful, and handfuls worked on at once


def smooth_line(points, count):
    """A line through all rows, bent smoothly. Any number of columns."""
    p = np.asarray(points, float)
    q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    t = np.linspace(0, len(p) - 1 - 1e-9, count)
    i, f = t.astype(int), (t % 1)[:, None]
    a, b, c, d = (q[i + k] for k in range(4))
    return .5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f ** 2 + (3 * b - a - 3 * c + d) * f ** 3)


def ease(x, low, high):
    """0 below low, 1 above high, soft between."""
    t = np.clip((x - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


class Limb:
    """rows: (x, y, z, half width, height above the line, depth below it[, squareness: 2 round, 4 boxy])."""
    def __init__(self, name, rows, up=(0, 0, 1), blend=.03):
        rows = np.array([tuple(r) + (2.,) * (7 - len(r)) for r in rows], float)
        line = smooth_line(rows, SAMPLES * 4)
        way = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line[:, :3], axis=0), axis=1))]
        self.length = way[-1]
        self.s = np.linspace(0, self.length, SAMPLES)
        self.step = self.s[1]
        line = np.stack([np.interp(self.s, way, line[:, k]) for k in range(7)], 1)
        self.name, self.blend, self.at = name, blend, line[:, :3].astype('f4')
        self.half = np.maximum(line[:, 3:6], 1e-4).astype('f4')
        self.square = np.clip(line[:, 6], 2, 8).astype('f4')
        along = np.gradient(line[:, :3], axis=0)
        self.along = (along / np.linalg.norm(along, axis=1, keepdims=True)).astype('f4')
        above = np.asarray(up, float) - self.along * (self.along @ np.asarray(up, float))[:, None]
        self.above = (above / np.linalg.norm(above, axis=1, keepdims=True)).astype('f4')
        self.right = np.cross(self.along, self.above).astype('f4')
        margin = self.half.max() + .08
        self.low, self.high = self.at.min(0) - margin, self.at.max(0) + margin

    def locate(self, p):
        """Distance to the skin, metres along the limb, and the way round: 0 on top, a quarter turn is the right side."""
        near = np.argmin((self.at ** 2).sum(1) - 2 * p @ self.at.T, axis=1)
        q = p - self.at[near]
        ahead = np.einsum('ij,ij->i', q, self.along[near])
        s = np.clip(self.s[near] + ahead, 0, self.length)
        beyond = self.s[near] + ahead - s
        x, z = np.einsum('ij,ij->i', q, self.right[near]), np.einsum('ij,ij->i', q, self.above[near])
        wide, high, low = (np.interp(s, self.s, self.half[:, k]) for k in range(3))
        tall = np.where(z > 0, high, low)
        e = np.interp(s, self.s, self.square)
        a, b = np.abs(x) / wide + 1e-6, np.abs(z) / tall + 1e-6
        rho = (a ** e + b ** e) ** (1 / e)
        slope = rho ** (1 - e) * np.hypot(a ** (e - 1) / wide, b ** (e - 1) / tall)
        d = (rho - 1) / slope
        d = np.where(np.abs(beyond) > 1e-6, np.hypot(np.maximum(d, 0), beyond) + np.minimum(d, 0) * 0, d)
        return d.astype('f4'), s.astype('f4'), np.arctan2(x / wide, z / tall).astype('f4')

    def girth(self, s):
        """Metres from the top of the limb down to its underside, on one side."""
        wide, high, low = (np.interp(s, self.s, self.half[:, k]) for k in range(3))
        return np.pi / 2 * np.sqrt((wide ** 2 + ((high + low) / 2) ** 2) / 2) * 1.02

    def point(self, s, angle, out=0.):
        """The place on the skin at this way along and round."""
        s, angle = np.broadcast_arrays(np.asarray(s, float), np.asarray(angle, float))
        pick = lambda table: np.stack([np.interp(s, self.s, table[:, k]) for k in range(table.shape[1])], -1)
        wide, high, low = np.moveaxis(pick(self.half), -1, 0)
        e = np.interp(s, self.s, self.square)
        x, z = np.sin(angle), np.cos(angle)
        far = (np.abs(x) ** e + np.abs(z) ** e) ** (-1 / e)
        tall = np.where(z > 0, high, low)
        return pick(self.at) + ((wide + out) * far * x)[..., None] * pick(self.right) + ((tall + out) * far * z)[..., None] * pick(self.above)


@dataclass
class Swell:
    """A soft lump on the skin, or a hollow when ``rise`` is below 0."""
    at: tuple
    wide: float | tuple                   # how far it reaches, one number or one for x, y and z
    rise: float


class Shape:
    """All limbs of an animal. ``drawing(where)`` gives the height, colour and gloss of the skin; see Where."""
    def __init__(self, limbs, swells=(), drawing=None):
        self.limbs, self.swells, self.drawing = limbs, swells, drawing
        self.index = {l.name: n for n, l in enumerate(limbs)}

    def smooth(self, p):
        """Distance to the smooth body, and how much of each limb is in every place, with its way along and round."""
        p = np.asarray(p, 'f4')
        far = np.full(len(p), .3, 'f4')
        share, s, angle = (np.zeros((len(self.limbs), len(p)), 'f4') for _ in range(3))
        for n, limb in enumerate(self.limbs):
            near = np.nonzero(((p > limb.low) & (p < limb.high)).all(1))[0]
            if not len(near): continue
            d, along, round_ = limb.locate(p[near])
            s[n, near], angle[n, near] = along, round_
            before, k = far[near], limb.blend
            new = np.clip(.5 + .5 * (before - d) / k, 0, 1)
            far[near] = before * (1 - new) + d * new - k * new * (1 - new)
            share[:, near] *= 1 - new
            share[n, near] = new
        for swell in self.swells:
            r = (((p - np.asarray(swell.at, 'f4')) / np.asarray(swell.wide, 'f4')) ** 2).sum(1)
            far -= (swell.rise * np.exp(-r * 2)).astype('f4')
        return far, Where(self, p, share, s, angle)

    def skin(self, p):
        """Distance to the drawn skin, where that is, and the drawing there."""
        d, where = self.smooth(p)
        look = self.drawing(where)
        return d - look[0], where, look

    def in_parts(self, p, work):
        """Runs ``work`` on handfuls of places and joins what it gives."""
        with ThreadPoolExecutor(HANDS) as hands: done = list(hands.map(lambda i: work(p[i:i + CHUNK]), range(0, len(p), CHUNK)))
        return tuple(np.concatenate(part, axis=0) for part in zip(*done)) if isinstance(done[0], tuple) else np.concatenate(done, axis=0)


@dataclass
class Where:
    """Places in space, as the limbs see them. ``share``, ``s`` and ``angle`` have one row for each limb."""
    shape: Shape
    p: np.ndarray
    share: np.ndarray
    s: np.ndarray
    angle: np.ndarray

    def only(self, which):
        """The same for some of the places."""
        return Where(self.shape, self.p[which], self.share[:, which], self.s[:, which], self.angle[:, which])

    def among(self, start):
        """How much of all limbs whose names begin like this is here."""
        rows = [n for name, n in self.shape.index.items() if name.startswith(start)]
        return self.share[rows].sum(0)

    def of(self, name):
        """How much of this limb is here, metres along it, metres round it from its top (right is above 0), and to its underside."""
        n = self.shape.index[name]
        limb, s = self.shape.limbs[n], self.s[n]
        girth = limb.girth(s).astype('f4')
        return self.share[n], s, self.angle[n] / np.pi * girth, girth


# ---- drawing: everything in metres --------------------------------------------------------------------------------

SHUFFLED = np.random.default_rng(1984).permutation(1024).astype('i4')
DRAWN = np.random.default_rng(76).random(1024).astype('f4')


def chance(cell, seed=0):
    """A number from 0 to 1 for each cell, always the same one. cell: whole numbers, one row for a place."""
    found = np.full(len(cell), seed * 37 & 1023, 'i4')
    for k in range(cell.shape[1]): found = SHUFFLED[(found + cell[:, k].astype('i4')) & 1023]
    return DRAWN[found]


def noise(p, size, seed=0):
    """Soft noise between -1 and 1 with lumps of this size."""
    q = p / size
    cell = np.floor(q).astype('i4')
    f = (q - cell).astype('f4')
    f = f * f * (3 - 2 * f)
    total = np.zeros(len(p), 'f4')
    for corner in np.ndindex(*(2,) * p.shape[1]):
        weight = np.prod([f[:, k] if c else 1 - f[:, k] for k, c in enumerate(corner)], axis=0)
        total += weight * chance(cell + corner, seed)
    return total * 2 - 1


def rough(p, size, octaves=4, seed=0):
    return sum(noise(p, size / 2 ** k, seed + k) / 2 ** k for k in range(octaves)) / 1.8


def pebbles(p, size, seed=0):
    """Close-packed scales. Gives the way to the scale's border in its own radius (0 there, 1 in its middle) and its number."""
    q = p / size
    cell = np.floor(q).astype('i4')
    first, second, number = np.full(len(p), 9., 'f4'), np.full(len(p), 9., 'f4'), np.zeros(len(p), 'f4')
    for step in np.ndindex(*(3,) * p.shape[1]):
        other = cell + np.array(step) - 1
        spot = other + .5 + .36 * np.stack([chance(other, seed + 11 * (k + 1)) * 2 - 1 for k in range(p.shape[1])], 1)
        d = np.sqrt(((q - spot) ** 2).sum(1))
        closer = d < first
        second = np.where(closer, first, np.minimum(second, d))
        number = np.where(closer, chance(other, seed), number)
        first = np.where(closer, d, first)
    return np.clip((second - first) / np.maximum(second + first, 1e-6) * 1.6, 0, 1), number


def tiles(along, across, shift=.5):
    """Plates in rows. Both ways in plates. Gives the way to the nearest side in plates, the place in the plate (-.5 to .5) and its number."""
    row = np.floor(along)
    across = across + shift * (row % 2)
    column = np.floor(across)
    x, y = across - column - .5, along - row - .5
    return .5 - np.maximum(np.abs(x), np.abs(y)), x, y, np.stack([row, column], 1)


def mix(a, b, t):
    """Heights, or colours when ``a`` has one for each place: a where t is 0, b where it is 1."""
    a, b = np.asarray(a, 'f4'), np.asarray(b, 'f4')
    t = np.asarray(t, 'f4')
    return a * (1 - t[:, None]) + b * t[:, None] if a.ndim == 2 else a * (1 - t) + b * t


def patchwork(w, parts):
    """Joins drawings that each belong to a part of the animal. parts: (share of the part at every place, its drawing).

    A drawing gives height, colour and gloss, and is asked only about places where its part is.
    """
    total = np.maximum(sum(share for share, _ in parts), 1e-6)
    height, colour, gloss = np.zeros(len(w.p), 'f4'), np.zeros((len(w.p), 3), 'f4'), np.zeros(len(w.p), 'f4')
    for share, drawing in parts:
        here = np.nonzero(share / total > .004)[0]
        if not len(here): continue
        t = (share[here] / total[here]).astype('f4')
        h, c, g = drawing(w.only(here))
        height[here] += h * t
        colour[here] += c * t[:, None]
        gloss[here] += g * t
    return height, np.clip(colour, 0, 1), np.clip(gloss, .03, 1)
