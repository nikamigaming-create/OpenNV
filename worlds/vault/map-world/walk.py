"""Where people can walk: the ground of a place as New Vegas wants it (NAVM), worked out from the shapes of all that stands there.

A person needs a floor, HEAD of air over it and SIDE to each side, and can step up STEP. What cannot be reached from the start is left out,
so nobody is ever sent into a sealed room or on to a counter.
"""
import struct
import numpy as np
from wastes.crosscountry.records import rec, sub

P = struct.pack
FINE, TILE = 16, 48                                                      # how finely the shapes are looked at, and the side of a walking tile
HEAD, SIDE, STEP, HIGH = 120, 1, 26, 8                                  # in units; SIDE in fine cells; HIGH: one layer

class Ground:
    def __init__(self, low, high, height, shapes):
        """``low`` and ``high``: the corners of the place, x and y. ``height(x, y)``: its bare ground. ``shapes``: blocks of triangles."""
        self.low = np.array(low, float); self.n = ((np.array(high) - low) // FINE).astype(int); self.base = -40.
        self.full = np.zeros((*self.n, 40), bool); self.flat = np.zeros_like(self.full)
        x, y = np.meshgrid(*(l + (np.arange(k) + .5) * FINE for l, k in zip(self.low, self.n)), indexing='ij'); self._mark(np.stack((x, y, height(x, y)), -1).reshape(-1, 3), True)
        for block in shapes: self._draw(block)

    def _mark(self, p, flat):
        k = np.floor((p - (*self.low, self.base)) / (FINE, FINE, HIGH)).astype(int); ok = ((k >= 0) & (k < self.full.shape)).all(1); k = k[ok]
        self.full[tuple(k.T)] = True; self.flat[tuple(k[flat if np.isscalar(flat) else flat[ok]].T)] = True

    def _draw(self, block):
        """Each triangle as points no further apart than a fine cell."""
        near = (block[..., :2].max(1) > self.low).all(1) & (block[..., :2].min(1) < self.low + self.n * FINE).all(1) & (block[..., 2].min(1) < self.base + 40 * HIGH); block = block[near]
        if not len(block): return
        a, b, c = block[:, 0], block[:, 1], block[:, 2]; normal = np.cross(b - a, c - a); up = np.abs(normal[:, 2]) > .7 * np.linalg.norm(normal, axis=1)
        parts = np.ceil(np.maximum.reduce([np.linalg.norm(k, axis=1) for k in (b - a, c - a, c - b)]) / (HIGH * .9)).astype(int).clip(1, 400)
        for many in np.unique(parts):
            i, j = np.meshgrid(np.arange(many + 1), np.arange(many + 1)); keep = i + j <= many; u, v = i[keep] / many, j[keep] / many; here = parts == many
            p = a[here, None] + (b - a)[here, None] * u[None, :, None] + (c - a)[here, None] * v[None, :, None]; self._mark(p.reshape(-1, 3), np.repeat(up[here], len(u)))

    def floors(self, start):
        """The layer a person stands on in each fine cell, reached on foot from ``start``; -1 where nobody can stand."""
        full, need = self.full, HEAD // HIGH; above = np.zeros_like(full); steps = STEP // HIGH
        for k in range(steps, need): above[..., :full.shape[2] - k] |= full[..., k:]
        stand = self.flat & ~above
        found = np.full(self.n, -1); at = tuple(((np.array(start) - self.low) // FINE).astype(int)); found[at] = np.flatnonzero(stand[at])[0]; edge = [at]
        while edge:
            new = []
            for x, y in edge:
                for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                    if not (0 <= q[0] < self.n[0] and 0 <= q[1] < self.n[1]) or found[q] >= 0: continue
                    layers = np.flatnonzero(stand[q]); layers = layers[np.abs(layers - found[x, y]) <= steps]
                    if len(layers): found[q] = layers[-1]; new.append(q)
            edge = new
        return found

    def tiles(self, start):
        """Height of every walking tile, nan where there is none. A tile needs room for a body all over it and round it."""
        found = self.floors(start); wide = TILE // FINE; ok = found >= 0
        for _ in range(SIDE):
            k = np.pad(ok, 1); ok = k[1:-1, 1:-1] & k[2:, 1:-1] & k[:-2, 1:-1] & k[1:-1, 2:] & k[1:-1, :-2]
        n = self.n // wide; cut = lambda a: a[:n[0] * wide, :n[1] * wide].reshape(n[0], wide, n[1], wide).swapaxes(1, 2)
        return np.where(cut(ok).all((2, 3)), self.base + (cut(found).mean((2, 3)) + 1) * HIGH, np.nan)

def fields(tiles):
    """Joins equal tiles to large rectangles (x0, y0, x1, y1), so that a yard is a few dozen of them."""
    left = ~np.isnan(tiles); out = []; near = lambda block, z: (~np.isnan(block) & (np.abs(block - z) < 7)).all()
    for x, y in zip(*np.nonzero(left)):
        if not left[x, y]: continue
        z = tiles[x, y]; x1, y1 = x + 1, y + 1; grew = True
        while grew:
            grew = False
            if x1 < len(tiles) and x1 - x < 8 and left[x1, y:y1].all() and near(tiles[x1, y:y1], z): x1 += 1; grew = True
            if y1 < tiles.shape[1] and y1 - y < 8 and left[x:x1, y1].all() and near(tiles[x:x1, y1], z): y1 += 1; grew = True
        left[x:x1, y:y1] = False; out.append((x, y, x1, y1))
    return out

def net(tiles, low):
    """Points and triangles. Every corner on the edge of a rectangle is used by it, so that neighbours share whole edges."""
    boxes = fields(tiles); corners = {(x, y) for x0, y0, x1, y1 in boxes for x in (x0, x1) for y in (y0, y1)}; number, points, faces = {}, [], []
    level = np.pad(tiles, 1, constant_values=np.nan)
    def corner(x, y):
        if (x, y) not in number: number[x, y] = len(points); points.append((low[0] + x * TILE, low[1] + y * TILE, float(np.nanmean(level[x:x + 2, y:y + 2]))))
        return number[x, y]
    for x0, y0, x1, y1 in boxes:
        ring = [(x, y0) for x in range(x0, x1)] + [(x1, y) for y in range(y0, y1)] + [(x, y1) for x in range(x1, x0, -1)] + [(x0, y) for y in range(y1, y0, -1)]
        ring = [corner(*q) for q in ring if q in corners]
        if len(ring) == 4: faces += [(ring[0], ring[1], ring[2]), (ring[2], ring[3], ring[0])]; continue
        middle = len(points); points.append((low[0] + (x0 + x1) / 2 * TILE, low[1] + (y0 + y1) / 2 * TILE, float(np.mean(tiles[x0:x1, y0:y1])))); faces += [(ring[k], ring[(k + 1) % len(ring)], middle) for k in range(len(ring))]
    return np.array(points), np.array(faces)

def made(number, cell, points, faces, doors=()):
    """The record of the walking ground, and the list that tells the game of it. ``doors``: number of a door here, and where one stands before it."""
    edges = {(t[k], t[(k + 1) % 3]): i for i, t in enumerate(faces) for k in range(3)}; assert len(edges) == 3 * len(faces), 'an edge is used twice'
    middle = points[faces].mean(1); gates = [(door, int(np.linalg.norm(middle - at, axis=1).argmin())) for door, at in doors]; before = {k for _, k in gates}
    rows = b''.join(P('<6hI', *t, *(edges.get((t[(k + 1) % 3], t[k]), -1) for k in range(3)), 0xC00 if i in before else 0x800) for i, t in enumerate(faces))
    lo, hi = points.min(0), points.max(0); grid = P('<I8fH', 1, *(hi - lo)[:2], *lo, *hi, len(faces)) + P(f'<{len(faces)}H', *range(len(faces)))
    said = sub('NVER', P('<I', 11)) + sub('DATA', P('<6I', cell, len(points), len(faces), 0, 0, len(gates))) + sub('NVVX', points.astype('<f4').tobytes()) + sub('NVTR', rows)
    if gates: said += sub('NVDP', b''.join(P('<IHH', door, k, 0) for door, k in gates))
    known = sub('NVMI', P('<IIIhh3fI', 0, number, cell, 0, 0, *points.mean(0), 0)) + sub('NVCI', P('<4I', number, 0, 0, len(gates)) + b''.join(P('<I', door) for door, _ in gates))
    return rec('NAVM', number, said + sub('NVGD', grid)), known


def index(entries):
    """One navigation index for every interior, with all mesh descriptions before connections."""
    descriptions = []
    connections = []
    for entry in entries:
        split = 6 + struct.unpack_from('<H', entry, 4)[0]
        if entry[:4] != b'NVMI' or entry[split:split + 4] != b'NVCI':
            raise ValueError('Incomplete navigation entry')
        descriptions.append(entry[:split])
        connections.append(entry[split:])
    body = sub('NVER', P('<I', 11)) + b''.join(descriptions) + b''.join(connections)
    return rec('NAVI', 0x14B92, body)
