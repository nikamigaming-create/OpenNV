"""Assemble private vehicles directly from rigid parts in the owner's BSA.

All coordinates are New Vegas units. The road uses +Y forward, +X right and
+Z up. Keep UVs and refer to the native texture paths. Never bake a source
archive, texture or game record into a distributable package.
"""
from collections import defaultdict
from dataclasses import dataclass
import io
import math
from pathlib import Path

import numpy as np

from worlds import nif_shapes
from worlds.cinematic.crossing_assets import BSA, norm
from . import route_shop


def rotation(axis, degrees):
    """Right-handed rotation for row vectors in the NIF coordinate system."""
    if axis not in ('x', 'y', 'z') or not math.isfinite(degrees):
        raise ValueError('Expected one rotation axis and a finite angle')
    x, y, z = np.roll(np.array([1., 0., 0.]), 'xyz'.index(axis))
    k = np.array([[0., z, -y], [-z, 0., x], [y, -x, 0.]])
    a = math.radians(degrees)
    return np.eye(3) + math.sin(a) * k + (1 - math.cos(a)) * (k @ k)


def islands(vertices, triangles):
    """Find connected pieces even at UV seams with split vertices."""
    links = {}
    parents = list(range(len(triangles)))

    def root(i):
        while i != parents[i]:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    for i, points in enumerate(np.round(vertices[triangles], 2)):
        for p in points:
            other = links.setdefault(tuple(p), i)
            parents[root(i)] = root(other)
    result = defaultdict(list)
    for i in range(len(triangles)):
        result[root(i)].append(i)
    return list(result.values())


@dataclass(frozen=True)
class Piece:
    path: str
    shape: str
    v: np.ndarray
    n: np.ndarray
    uv: np.ndarray
    col: np.ndarray | None
    t: np.ndarray
    skin: object

    def component(self, count, centre, tolerance=.25):
        """Select by measured bounds and topology, not triangle order."""
        found = []
        for group in islands(self.v, self.t):
            if len(group) != count:
                continue
            faces = self.t[group]
            verts, index = np.unique(faces, return_inverse=True)
            v = self.v[verts]
            middle = (v.min(0) + v.max(0)) / 2
            if np.max(np.abs(middle - centre)) <= tolerance:
                colors = None if self.col is None else self.col[verts]
                found.append(Piece(self.path, self.shape, v, self.n[verts], self.uv[verts],
                                   colors, index.reshape(-1, 3), self.skin))
        if len(found) != 1:
            raise ValueError(f'{self.path} {self.shape} needs one {count} triangle component near {centre}, got {len(found)}')
        return found[0]

    @property
    def middle(self):
        return (self.v.min(0) + self.v.max(0)) / 2


class Parts:
    """Read only the requested rigid shapes, directly from the base installation."""
    def __init__(self, data):
        self.meshes = BSA(Path(data) / 'Fallout - Meshes.bsa')
        self.textures = set()
        for name in ('Fallout - Textures.bsa', 'Fallout - Textures2.bsa'):
            file = Path(data) / name
            if file.is_file():
                self.textures.update(BSA(file).index)
        self.nif = route_shop.workshop().nif
        self.loaded = {}

    def shape(self, path, name):
        if path not in self.loaded:
            self.loaded[path] = nif_shapes.read_stream(io.BytesIO(self.meshes.read('meshes/' + path)))
        found = [part for part in self.loaded[path] if part['name'] == name and not part['hidden']]
        if len(found) != 1:
            raise ValueError(f'Expected one visible {name} in {path}, got {len(found)}')
        part = found[0]
        mat = part['mat']
        if (part['n'] is None or part['uv'] is None or not mat['shader'] or len(mat['tex']) < 2
                or mat.get('env') or mat.get('additive') or mat['unlit'] or mat['double']
                or mat['alpha'] != 1 or any(mat['emissive']) or any(mat['tex'][2:])):
            raise ValueError(f'{path} {name} needs a different material or geometry decoder')
        diffuse, normal = mat['tex'][:2]
        for key in (diffuse, normal):
            if not key or norm(key) not in self.textures:
                raise ValueError(f'Missing original texture in {path} {key}')
        skin = self.nif.Skin(diffuse, normal, alpha=-1 if mat['cutoff'] is None else round(mat['cutoff'] * 255),
                             blend=mat['blend'], shine=.12 if mat['spec'] else 0.,
                             colours=part['col'] is not None and mat['vcol'])
        return Piece(path, name, part['v'], part['n'], part['uv'], part['col'], part['t'], skin)


class Assembly:
    def __init__(self, nif):
        self.nif = nif
        self.fixed = []
        self.joints = {}
        self.unfitted = set()
        self.receipt = []

    def add(self, part, position, *, origin=(0, 0, 0), turn=None, scale=1., joint=None, fitted=True):
        """Place a part by a measured local anchor. Joint coordinates are in body space."""
        turn = np.eye(3) if turn is None else np.asarray(turn)
        if (np.shape(origin) != (3,) or np.shape(position) != (3,)
                or turn.shape != (3, 3) or not np.allclose(turn.T @ turn, np.eye(3))
                or not np.isclose(np.linalg.det(turn), 1) or not np.isfinite(scale) or scale <= 0):
            raise ValueError('Invalid rigid transform')
        if (part.v.ndim != 2 or part.v.shape[1] != 3 or part.v.shape != part.n.shape
                or part.uv.shape != (len(part.v), 2) or not np.isfinite(part.uv).all()
                or part.t.ndim != 2 or part.t.shape[1] != 3 or part.t.dtype.kind not in 'iu'
                or not len(part.t) or part.t.min() < 0 or part.t.max() >= len(part.v)):
            raise ValueError('Inconsistent mesh attributes')
        v = ((part.v - origin) @ turn) * scale + position
        n = part.n @ turn
        if not np.isfinite(v).all() or not np.isfinite(n).all():
            raise ValueError('Invalid geometry')
        if joint:
            key, axis = joint
            if not key or np.shape(axis) != (3,) or not np.isfinite(axis).all():
                raise ValueError('Invalid joint')
            pivot, dest = self.joints.setdefault(key, (np.array(axis, dtype=float), []))
            if not np.allclose(axis, pivot, atol=1e-6, rtol=0):
                raise ValueError(f'Conflicting pivots for {key}')
            if not fitted:
                self.unfitted.add(f'{key}:{len(dest)}')
            v = v - pivot
        else:
            if not fitted:
                raise ValueError('A removable part needs a named joint')
            dest = self.fixed
        dest.append(self.nif.Mesh(part.skin, v, n, part.uv, part.col, part.t))
        self.receipt.append(dict(mesh=part.path, shape=part.shape, triangles=len(part.t),
                                 diffuse=part.skin.diffuse, normal=part.skin.normal, scale=scale,
                                 anchor=np.asarray(origin).tolist(), at=np.asarray(position).tolist(),
                                 rotation=turn.tolist(), joint=joint[0] if joint else None, fitted=fitted))

    def vertices(self):
        return np.concatenate([m.v for m in self.fixed] +
                              [pivot + m.v for pivot, parts in self.joints.values() for m in parts])

    def encode(self, name):
        nodes = [(key, pivot, ms) for key, (pivot, ms) in self.joints.items()]
        # Keep the compact writer's deterministic block and string ordering.
        # PyFFI uses a set for the string table and can order it differently
        # in another process. Check its round trip without shipping its order.
        raw = self.nif.static(name, self.fixed, nodes=nodes, hidden=self.unfitted)
        _, canonical = self.nif.check(raw)
        if self.nif.check(canonical)[1] != canonical:
            raise ValueError(f'Unstable NIF serialization for {name}')
        return raw
