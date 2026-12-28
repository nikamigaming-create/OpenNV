"""Puts things together out of boxes, rods, sheets and turned pieces, each of one of our materials. Metres; the game gets units.

Corners are cut a little, because an edge that catches no light looks like cardboard. Every point keeps a shade: dark in corners,
near the ground and under things. The game multiplies the picture with it.
"""
import numpy as np

from .nif import Mesh, Skin
from .surfaces import MATERIALS

UNIT = 70.
FOLDER = 'textures\\highwater\\'
SHINE = {'glass': (.9, 60.), 'hull': (.8, 40.), 'steel': (.6, 30.), 'turquoise': (.5, 25.), 'red': (.6, 30.), 'tiles': (.8, 50.), 'slime': (.7, 30.), 'leather': (.4, 20.), 'tar': (.5, 25.), 'plastic': (.5, 30.), 'yolk': (.5, 30.), 'mud': (.8, 40.), 'bark': (.15, 10.)}


LEAVES = 'fern', 'broad', 'reeds', 'needles', 'beard', 'blades', 'pads', 'weed', 'litter'      # cards with holes, from leaves.py


def skin(material):
    if material in LEAVES: return Skin(f'{FOLDER}{material}.dds', f'{FOLDER}plain_n.dds', alpha=100)
    shine, gloss = SHINE.get(material, (.2, 12.))
    return Skin(f'{FOLDER}{material}.dds', f'{FOLDER}{material}_n.dds', shine=shine, gloss=gloss)


def turn(axis, degrees):
    """The matrix of a turn about x, y or z."""
    a = 'xyz'.index(axis)
    c, s = np.cos(np.radians(degrees)), np.sin(np.radians(degrees))
    m, b, d = np.eye(3), (a + 1) % 3, (a + 2) % 3
    m[b, b], m[b, d], m[d, b], m[d, d] = c, -s, s, c
    return m


class Build:
    def __init__(self, seed=1):
        self.pieces, self.solids, self.chance = {}, [], np.random.default_rng(seed)

    def faces(self, material, corners, shade=1., uv=None, two_sided=False):
        """Flat faces, each a row of corners that is seen against the clock. The picture lies on them in its true size."""
        corners = np.asarray(corners, float)
        if corners.ndim == 2: corners = corners[None]
        many, sides = corners.shape[:2]
        n = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
        long = np.linalg.norm(n, axis=1, keepdims=True)
        n = n / np.maximum(long, 1e-12)
        if uv is None: uv = self.lay(corners, n, MATERIALS[material][1])
        fan = np.array([(0, k, k + 1) for k in range(1, sides - 1)])
        faces = (np.arange(many)[:, None, None] * sides + fan).reshape(-1, 3)
        shade = np.broadcast_to(np.asarray(shade, float).reshape(-1, 1) if np.ndim(shade) == 1 and len(np.atleast_1d(shade)) == many else shade, (many, sides))
        self.points(material, corners.reshape(-1, 3), np.repeat(n, sides, 0), np.asarray(uv).reshape(-1, 2), faces, shade.reshape(-1))
        if two_sided: self.faces(material, corners[:, ::-1], shade[:, ::-1], np.asarray(uv).reshape(many, sides, 2)[:, ::-1])

    @staticmethod
    def lay(corners, n, metres):
        """Places on the picture: from the side that a face looks to. Down on a wall is down on the picture."""
        main = np.abs(n).argmax(1)
        across = np.where(main[:, None] == 0, corners[..., 1], corners[..., 0])
        down = np.where(main[:, None] == 2, corners[..., 1], corners[..., 2])
        return np.stack([across, -down], -1) / metres

    def points(self, material, points, normals, uv, faces, shade):
        self.pieces.setdefault(material, []).append((np.asarray(points, float), np.asarray(normals, float), np.asarray(uv, float), np.asarray(faces), np.broadcast_to(np.asarray(shade, float), (len(points),))))

    def box(self, material, low, high, cut=.012, shade=1., turned=None, at=(0, 0, 0), solid=False, open_=''):
        """A block with cut edges. ``open_``: sides that nobody sees, such as '-z'."""
        low, high = np.minimum(low, high).astype(float), np.maximum(low, high).astype(float)
        cut = min(cut, (high - low).min() * .3)
        faces = []
        for axis in range(3):
            b, c = (axis + 1) % 3, (axis + 2) % 3
            for side in (0, 1):
                if ('-+'[side] + 'xyz'[axis]) in open_: continue
                p = np.zeros((4, 3))
                p[:, axis] = (low, high)[side][axis]
                inner = (low + cut, high - cut)
                for k, (s, t) in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))): p[k, b], p[k, c] = inner[s][b], inner[t][c]
                faces.append(p if side else p[::-1])
        for axis in range(3):                                              # the cut edges along this axis
            b, c = (axis + 1) % 3, (axis + 2) % 3
            for s in (0, 1):
                for t in (0, 1):
                    if ('-+'[s] + 'xyz'[b]) in open_ or ('-+'[t] + 'xyz'[c]) in open_: continue
                    p = np.zeros((4, 3))
                    ends = low[axis] + cut, high[axis] - cut
                    outer, inner = (low, high)[s], (low + cut, high - cut)
                    p[:2, b], p[2:, b] = outer[b], inner[s][b]
                    p[:2, c], p[2:, c] = inner[t][c], (low, high)[t][c]
                    p[:, axis] = ends[0], ends[1], ends[1], ends[0]
                    way = np.cross(p[1] - p[0], p[2] - p[0])
                    if way[b] * (s - .5) + way[c] * (t - .5) < 0: p = p[::-1]
                    faces.append(p)
        corners = []                                                       # and the eight cut corners
        for k in range(8):
            side = np.array([k >> a & 1 for a in range(3)])
            if any(('-+'[s] + 'xyz'[a]) in open_ for a, s in enumerate(side)): continue
            outer, inner = np.where(side, high, low), np.where(side, high - cut, low + cut)
            p = np.array([np.where(np.arange(3) == a, outer, inner) for a in range(3)])
            corners.append(p if side.sum() % 2 else p[::-1])
        for group in (faces, corners):
            if not group: continue
            group = np.array(group)
            uv = None
            if material == 'planks':                                       # wood is sawn along its grain, which runs down the picture
                n = np.cross(group[:, 1] - group[:, 0], group[:, 2] - group[:, 0])
                uv = self.lay(group, n, MATERIALS[material][1])
                across = np.where(np.abs(n).argmax(1) == 0, 1, 0)
                uv = np.where((across == (high - low).argmax())[:, None, None], uv[..., ::-1], uv) + self.chance.random(2)
            self.faces(material, (group if turned is None else group @ turned.T) + np.asarray(at), shade, uv)
        if solid: self.solid_box(low, high, turned, at)

    def solid_box(self, low, high, turned=None, at=(0, 0, 0)):
        """What stops people, without being seen."""
        low, high = np.asarray(low, float), np.asarray(high, float)
        p = np.array([[(low, high)[k >> a & 1][a] for a in range(3)] for k in range(8)])
        if turned is not None: p = p @ turned.T
        t = np.array([(0, 2, 1), (1, 2, 3), (4, 5, 6), (5, 7, 6), (0, 1, 4), (1, 5, 4), (2, 6, 3), (3, 6, 7), (0, 4, 2), (2, 4, 6), (1, 3, 5), (3, 7, 5)])
        self.solids.append((p + np.asarray(at), t))

    def rod(self, material, line, radius, sides=10, shade=1., closed=False, caps=True):
        """A pipe, a wire or a cable along a line. ``radius``: one number or one for each point of the line."""
        line = np.asarray(line, float)
        radius = np.broadcast_to(np.asarray(radius, float), (len(line),))
        way = np.roll(line, -1, 0) - np.roll(line, 1, 0) if closed else np.gradient(line, axis=0)
        way /= np.maximum(np.linalg.norm(way, axis=1, keepdims=True), 1e-9)
        aside = np.cross(way[0], (0, 0, 1.) if abs(way[0][2]) < .9 else (1., 0, 0))
        rings, normals = [], []
        angle = np.linspace(0, 2 * np.pi, sides + 1)
        for p, w, r in zip(line, way, radius):
            aside = aside - w * (aside @ w)
            aside /= np.linalg.norm(aside)
            other = np.cross(w, aside)
            out = np.cos(angle)[:, None] * aside + np.sin(angle)[:, None] * other
            rings.append(p + r * out), normals.append(out)
        if closed: rings.append(rings[0]), normals.append(normals[0])
        far = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.vstack([line, line[:1]]) if closed else line, axis=0), axis=1))]
        metres = MATERIALS[material][1]
        round_ = max(1, round(2 * np.pi * radius.max() / metres * 4)) / 4
        uv = np.stack(np.broadcast_arrays(angle[None] / (2 * np.pi) * round_, far[:, None] / metres), -1)
        self.points(material, np.concatenate(rings), np.concatenate(normals), uv.reshape(-1, 2), lattice(len(rings), sides + 1), shade)
        if caps and not closed:
            for ring, back in ((rings[0], True), (rings[-1], False)): self.faces(material, ring[:-1][::-1] if back else ring[:-1], shade)

    def cushion(self, material, low, high, puffs=3, turned=None, at=(0, 0, 0), square=.32):
        """A stuffed cushion: round edges with piping, and seams across it between which it bulges. Its thinnest side is its front."""
        low, high = np.asarray(low, float), np.asarray(high, float)
        middle, half = (low + high) / 2, (high - low) / 2
        thin = int(half.argmin())
        wide, tall = (k for k in range(3) if k != thin)
        u, v = np.meshgrid(np.linspace(0, 2 * np.pi, 49), np.linspace(-np.pi / 2, np.pi / 2, 21))
        bent = lambda x, e: np.sign(x) * np.abs(x) ** e
        flat, up = bent(np.cos(v), .5), bent(np.sin(v), .8)
        grid = np.zeros((*u.shape, 3))
        grid[..., wide], grid[..., tall] = bent(np.cos(u), square) * flat * half[wide], bent(np.sin(u), square) * flat * half[tall]
        seam = np.abs(np.sin((grid[..., wide] / half[wide] * .5 + .5) * np.pi * puffs)) ** .45
        inner = np.clip((1 - flat) * 5, 0, 1)
        grid[..., thin] = up * half[thin] * (1 - .34 * inner * (1 - seam))
        n = np.cross(np.gradient(grid, axis=1), np.gradient(grid, axis=0))
        n[:, 0] = n[:, -1] = n[:, 0] + n[:, -1]
        for row, way in ((0, -1.), (-1, 1.)): n[row] = np.eye(3)[thin] * way
        n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)
        faces = lattice(*u.shape)
        if (n[5:16] * grid[5:16]).sum() < 0: n[1:-1] = -n[1:-1]
        p = grid.reshape(-1, 3)
        if (np.cross(p[faces[:, 1]] - p[faces[:, 0]], p[faces[:, 2]] - p[faces[:, 0]]) * p[faces[:, 0]]).sum() < 0: faces = faces[:, ::-1]
        uv = np.stack([grid[..., wide] + grid[..., thin], grid[..., tall]], -1).reshape(-1, 2) / MATERIALS[material][1]
        shade = (1 - .45 * inner * (1 - seam)).reshape(-1)
        m = np.eye(3) if turned is None else turned
        self.points(material, (p + middle) @ m.T + np.asarray(at), n.reshape(-1, 3) @ m.T, uv, faces, shade)
        ring = np.linspace(0, 2 * np.pi, 41)[:-1]
        for side in (-1, 1):                                               # the piping round both faces
            line = np.zeros((40, 3))
            line[:, wide], line[:, tall], line[:, thin] = bent(np.cos(ring), square) * half[wide] * .985, bent(np.sin(ring), square) * half[tall] * .985, side * half[thin] * .55
            self.rod('rubber', (line + middle) @ m.T + np.asarray(at), .005, 6, closed=True)

    def turned(self, material, profile, at=(0, 0, 0), way=None, sides=24, shade=1.):
        """A piece from a lathe: (radius, height) from below to above."""
        profile = np.asarray(profile, float)
        angle = np.linspace(0, 2 * np.pi, sides + 1)
        m = np.eye(3) if way is None else way
        for a, b in zip(profile, profile[1:]):                             # every step has its own faces, so that edges stay sharp
            slope = np.array((b[1] - a[1], a[0] - b[0]))
            if not slope.any(): continue
            slope /= np.linalg.norm(slope)
            ring = lambda q: np.stack([q[0] * np.cos(angle), q[0] * np.sin(angle), np.full_like(angle, q[1])], 1)
            n = np.stack([slope[0] * np.cos(angle), slope[0] * np.sin(angle), np.full_like(angle, slope[1])], 1)
            metres = MATERIALS[material][1]
            around = max(1, round(2 * np.pi * max(a[0], b[0]) / metres))
            uv = np.stack([np.tile(angle / (2 * np.pi) * around, 2), np.repeat((0, np.hypot(*(b - a)) / metres), sides + 1)], 1)
            self.points(material, np.r_[ring(a), ring(b)] @ m.T + np.asarray(at), np.r_[n, n] @ m.T, uv, lattice(2, sides + 1), shade)

    def sheet(self, material, grid, shade=1., both=True, thick=0., at=(0, 0)):
        """A bent sheet given as rows of places, seen from the side from which its rows run against the clock.
        ``at``: where on the picture it begins."""
        grid = np.asarray(grid, float)
        rows, columns = grid.shape[:2]
        n = np.cross(np.gradient(grid, axis=1), np.gradient(grid, axis=0))
        n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-9)
        metres = MATERIALS[material][1]
        along = np.cumsum(np.r_[0, np.linalg.norm(np.diff(grid[rows // 2], axis=0), axis=1)]) / metres
        down = np.cumsum(np.r_[0, np.linalg.norm(np.diff(grid[:, columns // 2], axis=0), axis=1)]) / metres
        uv = np.stack(np.broadcast_arrays(along[None], down[:, None]), -1).reshape(-1, 2) + at
        faces = lattice(rows, columns)
        shade = np.broadcast_to(shade, (rows, columns)).reshape(-1)
        self.points(material, grid.reshape(-1, 3), n.reshape(-1, 3), uv, faces, shade)
        if both: self.points(material, (grid - n * thick).reshape(-1, 3), -n.reshape(-1, 3), uv, faces[:, ::-1], shade * .85)
        if both and thick:
            back = grid - n * thick
            rim = [grid[0], grid[:, -1], grid[-1, ::-1], grid[::-1, 0]], [back[0], back[:, -1], back[-1, ::-1], back[::-1, 0]]
            for a, b in zip(*rim): self.faces(material, np.stack([b[:-1], b[1:], a[1:], a[:-1]], 1), .8)

    def add(self, other, at=(0, 0, 0), turned=None, size=1., solid=True):
        """Takes over everything of another build."""
        m = np.eye(3) if turned is None else turned
        for material, parts in other.pieces.items():
            for p, n, uv, f, s in parts: self.points(material, p * size @ m.T + np.asarray(at), n @ m.T, uv, f, s)
        if solid: self.solids += [(p * size @ m.T + np.asarray(at), t) for p, t in other.solids]

    def meshes(self, skins=None):
        """For the game: one mesh for each material."""
        made = []
        for material, parts in self.pieces.items():
            starts = np.cumsum([0] + [len(p[0]) for p in parts[:-1]])
            points, normals, uv, _, shade = (np.concatenate([p[k] for p in parts]) if k != 3 else None for k in range(5))
            faces = np.concatenate([p[3] + s for p, s in zip(parts, starts)])
            colours = np.c_[np.repeat(shade[:, None], 3, 1), np.ones(len(shade))]
            made.append(Mesh((skins or {}).get(material) or skin(material), points * UNIT, normals, uv, colours, faces))
        return made

    def solid(self):
        if not self.solids: return None
        starts = np.cumsum([0] + [len(p) for p, _ in self.solids[:-1]])
        return np.concatenate([p for p, _ in self.solids]) * UNIT, np.concatenate([t + s for (_, t), s in zip(self.solids, starts)])

    def count(self): return sum(len(p[3]) for parts in self.pieces.values() for p in parts)


def lattice(rows, columns):
    first = (np.arange(rows - 1)[:, None] * columns + np.arange(columns - 1)).ravel()
    return np.r_[np.c_[first, first + 1, first + columns], np.c_[first + 1, first + columns + 1, first + columns]]
