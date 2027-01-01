"""The shapes in a model file: what the game draws, and what a person bumps into."""
import io
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nif_shapes import local, norm, sound
from rays import BOTH, GLASS, LEAF, SOLID

time.clock = time.perf_counter                  # PyFFI still asks for it
HAVOK = 6.999125                                # game units to one of the physics
HIDDEN, BLENDS, TESTS = 1, 1, 512
ROUND = 12                                      # corners round a capsule or a ball


@dataclass
class Model:
    corners: np.ndarray                         # (n, 3, 3)
    kinds: np.ndarray
    pictures: frozenset                         # the picture files it names


def read(raw):
    """A model as triangles in its own space."""
    from pyffi.formats.nif import NifFormat as N
    data = N.Data()
    data.read(io.BytesIO(sound(raw)))
    corners, kinds, pictures = [], [], set()

    def add(triangles, kind):
        if len(triangles):
            corners.append(np.asarray(triangles, np.float32))
            kinds.append(np.full(len(triangles), kind, np.uint8))

    def walk(node, parent):
        if not isinstance(node, N.NiAVObject):
            return
        here = local(node) @ parent
        if body := getattr(node.collision_object, 'body', None):
            add(solid(N, body, here), SOLID)
        if node.flags & HIDDEN or node.name.lower().startswith(b'editormarker'):
            return
        if isinstance(node, (N.NiTriShape, N.NiTriStrips)) and node.data and node.data.num_vertices:
            kind, names = looks(N, node)
            pictures.update(names)
            add(_drawn(node.data, here), kind)
        children = getattr(node, 'children', [])
        if isinstance(node, N.NiSwitchNode) and len(children):
            children = [children[min(node.unknown_int_1 if hasattr(node, 'unknown_int_1') else 0, len(children) - 1)]]
        for child in children:
            walk(child, here)

    for root in data.roots:
        walk(root, np.eye(4))
    if not corners:
        return Model(np.empty((0, 3, 3), np.float32), np.empty(0, np.uint8), frozenset(pictures))
    return Model(np.concatenate(corners), np.concatenate(kinds), frozenset(pictures))


def _moved(points, matrix):
    return np.asarray(points, float) @ matrix[:3, :3] + matrix[3, :3]


def _drawn(data, here):
    points = _moved([(p.x, p.y, p.z) for p in data.vertices], here)
    faces = np.array(data.get_triangles(), int).reshape(-1, 3)
    return points[faces]


def looks(N, shape):
    """The marks of a shape, and the pictures it wears."""
    kind, names = 0, []
    for worn in shape.properties:
        if isinstance(worn, N.NiAlphaProperty):
            if worn.flags & TESTS:
                kind |= LEAF
            elif worn.flags & BLENDS:
                kind |= GLASS
        elif isinstance(worn, N.NiStencilProperty):
            kind |= BOTH
        elif getattr(worn, 'texture_set', None):
            names += [name.decode('latin1') for name in worn.texture_set.textures]
        elif isinstance(getattr(worn, 'file_name', None), bytes):
            names.append(worn.file_name.decode('latin1'))
        marks = getattr(worn, 'shader_flags', None)
        if marks and (getattr(marks, 'sf_decal_single_pass', 0) or getattr(marks, 'sf_dynamic_decal_single_pass', 0)):
            kind |= GLASS                       # painted on to what lies under it
    return kind, [norm(name) for name in names if name.strip()]


def solid(N, body, here):
    """The triangles one bumps into."""
    matrix = np.eye(4)
    if isinstance(body, N.bhkRigidBodyT):
        q, t = body.rotation, body.translation
        matrix[:3, :3] = _turn(q.x, q.y, q.z, q.w)
        matrix[3, :3] = np.array((t.x, t.y, t.z)) * HAVOK
    parts = [_moved(part.reshape(-1, 3), matrix @ here).reshape(-1, 3, 3) for part in _parts(N, body.shape) if len(part)]
    return np.concatenate(parts) if parts else []


def _turn(x, y, z, w):
    """A quaternion as a matrix for points in rows."""
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y + z * w), 2 * (x * z - y * w)],
                     [2 * (x * y - z * w), 1 - 2 * (x * x + z * z), 2 * (y * z + x * w)],
                     [2 * (x * z + y * w), 2 * (y * z - x * w), 1 - 2 * (x * x + y * y)]])


def _parts(N, shape):
    """Blocks of triangles, in game units."""
    if shape is None:
        return
    if isinstance(shape, N.bhkMoppBvTreeShape):
        yield from _parts(N, shape.shape)
    elif isinstance(shape, N.bhkListShape):
        for one in shape.sub_shapes:
            yield from _parts(N, one)
    elif isinstance(shape, (N.bhkTransformShape, N.bhkConvexTransformShape)):
        matrix = np.array([[getattr(shape.transform, f'm_{row}{column}') for column in range(1, 5)] for row in range(1, 5)]).T
        matrix[3, :3] *= HAVOK
        matrix[:, 3] = 0, 0, 0, 1
        for part in _parts(N, shape.shape):
            yield _moved(part.reshape(-1, 3), matrix).reshape(-1, 3, 3)
    elif isinstance(shape, N.bhkPackedNiTriStripsShape):
        points = np.array([(p.x, p.y, p.z) for p in shape.data.vertices]) * HAVOK
        faces = np.array([(t.triangle.v_1, t.triangle.v_2, t.triangle.v_3) for t in shape.data.triangles], int).reshape(-1, 3)
        yield points[faces]
    elif isinstance(shape, N.bhkNiTriStripsShape):
        for strips in shape.strips_data:
            if strips:
                yield _drawn(strips, np.eye(4))
    elif isinstance(shape, N.bhkConvexVerticesShape):
        yield _hull(np.array([(p.x, p.y, p.z) for p in shape.vertices]) * HAVOK, np.array([(n.x, n.y, n.z, n.w * HAVOK) for n in shape.normals]))
    elif isinstance(shape, N.bhkBoxShape):
        yield _box(np.array((shape.dimensions.x, shape.dimensions.y, shape.dimensions.z)) * HAVOK)
    elif isinstance(shape, (N.bhkCapsuleShape, N.bhkSphereShape)):
        ends = [(0, 0, 0)] * 2 if isinstance(shape, N.bhkSphereShape) else [(p.x, p.y, p.z) for p in (shape.first_point, shape.second_point)]
        yield _capsule(np.array(ends) * HAVOK, shape.radius * HAVOK)
    else:
        raise ValueError(f'A solid shape that nobody here knows: {type(shape).__name__}')


def _fan(ring):
    return np.stack([np.repeat(ring[:1], len(ring) - 2, 0), ring[1:-1], ring[2:]], 1)


def _hull(points, planes):
    """A body with flat sides from its corners and the planes of its sides."""
    sides = []
    for *way, off in planes:
        way = np.array(way)
        on = points[np.abs(points @ way + off) < .15]
        if len(on) < 3:
            continue
        middle = on.mean(0)
        across = np.cross(way, (1, 0, 0) if abs(way[0]) < .8 else (0, 1, 0))
        across /= np.linalg.norm(across)
        up = np.cross(way, across)
        sides.append(_fan(on[np.argsort(np.arctan2((on - middle) @ up, (on - middle) @ across))]))
    return np.concatenate(sides) if sides else np.empty((0, 3, 3))


def _box(half):
    signs = np.array([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]) * half
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return np.concatenate([_fan(signs[list(face)]) for face in faces])


def _capsule(ends, radius):
    """A many-sided stand-in for a round body."""
    along = ends[1] - ends[0]
    long = np.linalg.norm(along)
    along = along / long if long > 1e-6 else np.array((0, 0, 1.))
    side = np.cross(along, (1, 0, 0) if abs(along[0]) < .8 else (0, 1, 0))
    side /= np.linalg.norm(side)
    turns = np.arange(ROUND) * 2 * np.pi / ROUND
    ring = (np.cos(turns)[:, None] * side + np.sin(turns)[:, None] * np.cross(along, side)) * radius
    low, high = ring + ends[0], ring + ends[1]
    tips = ends[0] - along * radius, ends[1] + along * radius
    after = np.roll(np.arange(ROUND), -1)
    return np.concatenate([np.stack([low, low[after], high[after]], 1), np.stack([low, high[after], high], 1),
                           np.stack([low[after], low, np.repeat(tips[:1], ROUND, 0)], 1), np.stack([high, high[after], np.repeat(tips[1:], ROUND, 0)], 1)])
