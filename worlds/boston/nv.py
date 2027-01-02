"""Models as New Vegas reads them. The bytes of shapes and bodies come from worlds/classic/nif.py. What is added here:
surfaces seen from both sides, decals, and one model that holds a near and a far version, both made beforehand."""
from collections import namedtuple
from itertools import product
from struct import pack, unpack_from

import numpy as np

from worlds.classic.nif import STAND, File, Mesh, body, collision, shape_data, split

Finish = namedtuple('Finish', 'diffuse normal alpha blend both decal opacity shiny', defaults=(-1, False, False, False, 1., True))
TEST, MIXED, BOTH_SIDES = 4844, 4845, 0x4D80
SPECULAR, FADES, DECAL, USUAL = 1, 8, 0x04000000, 0x82000000      # FADES: the corners' own alpha counts too
TRIANGLES = 20000                               # in one shape: the count is kept in 16 bits, three to a triangle


def pieces(meshes):
    return (p for mesh in meshes if len(mesh.t) for p in split(mesh, TRIANGLES * 3))


def counts():
    return dict(bytes=0, triangles=0, corners=0)


def drawn(file, name, meshes, numbers):
    children = []
    for i, m in enumerate(pieces(meshes)):
        first = len(file.blocks)
        f = m.skin
        pictures = file.add('BSShaderTextureSet', pack('<I', 6) + b''.join(pack('<I', len(x)) + x.encode('cp1252') for x in (f.diffuse, f.normal, '', '', '', '')))
        fades = (f.blend or f.alpha >= 0) and m.c is not None and bool((m.c[:, 3] < .996).any())
        flags = USUAL | SPECULAR * f.shiny | DECAL * f.decal | FADES * fades
        more = 1 | 0x20 * (m.c is not None) | 8 * (f.blend and m.c is not None)
        look = file.add('BSShaderPPLightingProperty', pack('<iIi', -1, 0, -1) + pack('<HIIIfIififf', 1, 1, flags, more, 1., 3, pictures, 0., 0, 4., 1.))
        stuff = file.add('NiMaterialProperty', pack('<iIi', -1, 0, -1) + pack('<9f', *[.5 * f.shiny] * 3, 0, 0, 0, 25., f.opacity, 1.))
        held = [stuff, look]
        if f.blend or f.alpha >= 0:
            held.append(file.add('NiAlphaProperty', pack('<iIiHB', -1, 0, -1, MIXED if f.blend else TEST, max(0, f.alpha))))
        if f.both:
            held.append(file.add('NiStencilProperty', pack('<iIiHII', -1, 0, -1, BOTH_SIDES, 0, 0xffffffff)))
        data = file.add('NiTriShapeData', shape_data(m))
        head = pack('<iIiHH', file.text(f'{name}:{i}'), 0, -1, 14, 8) + STAND + pack(f'<I{len(held)}i', len(held), *held) + pack('<i', -1)
        children.append(file.add('NiTriShape', head + pack('<iiIiB', data, -1, 0, -1, 0)))
        numbers['bytes'] += sum(len(raw) for _, raw in file.blocks[first:])
        numbers['triangles'] += len(m.t)
        numbers['corners'] += len(m.v)
    return children


def node(file, kind, name, children, extra=(), hit=-1, tail=b''):
    head = pack('<iI', file.text(name), len(extra)) + pack(f'<{len(extra)}i', *extra) + pack('<iHH', -1, 14, 8) + STAND + pack('<Ii', 0, hit)
    return kind, head + pack(f'<I{len(children)}i', len(children), *children) + pack('<I', 0) + tail


def model(name, meshes, solid=None, far=None, change=0.):
    """One still model and what was written. Draw ``far`` from ``change`` units away."""
    file = File()
    file.blocks.append(None)
    near, away, solids = counts(), counts(), counts()
    children = drawn(file, name, meshes, near)
    about = dict(triangles=near['triangles'], shapes=len(children), solid=0, far_triangles=0, far_shapes=0,
                 geometry=dict(near_shapes=near, far_shapes=away, solid_bodies=solids))
    if far is not None:
        far_children = drawn(file, name + ' far', far, away)
        about.update(far_triangles=away['triangles'], far_shapes=len(far_children))
        near_node, far_node = (file.add(*node(file, 'NiNode', f'{name} {word}', kids)) for word, kids in (('near', children), ('far', far_children)))
        ranges = file.add('NiRangeLODData', pack('<3fI4f', 0, 0, 0, 2, 0, change, change, 1e9))
        children = [file.add(*node(file, 'NiLODNode', f'{name} by distance', [near_node, far_node], tail=pack('<HIi', 3, 0, ranges)))]
    hit, extra = -1, []
    made = collision(*solid) if solid is not None and len(solid[1]) else None
    if made is False:
        raise ValueError(f'{name} has too many solid triangles for one body')
    if made:
        start = len(file.blocks)
        data, (origin, scale, code, material, _) = made
        one = file.add('hkPackedNiTriStripsData', data)
        two = file.add('bhkPackedNiTriStripsShape', pack('<IIfI3fff3ffi', 0, 0, .1, 0, 1, 1, 1, 0, .1, 1, 1, 1, 0, one))
        three = file.add('bhkMoppBvTreeShape', pack('<iI', two, material) + bytes(8) + pack('<f', 1.) + pack('<I3ff', len(code), *origin, scale) + code)
        fixed = bytearray(body()['bhkRigidBody'])
        fixed[:4] = pack('<i', three)
        hit = file.add('bhkCollisionObject', pack('<iHi', 0, 1, file.add('bhkRigidBody', fixed)))
        extra = [file.add('BSXFlags', pack('<iI', file.text('BSX'), 2))]
        triangles, = unpack_from('<I', data)
        corners, = unpack_from('<I', data, 4 + 8 * triangles)
        solids.update(bytes=sum(len(raw) for _, raw in file.blocks[start:]), triangles=triangles, corners=corners)
        about['solid'] = triangles
    file.blocks[0] = node(file, 'BSFadeNode', name, children, extra, hit)
    return file.bytes(), about


def joined(shapes, middle=(0, 0, 0)):
    """Shapes of one finish as one mesh. Each row is (points, normals, picture, colours, triangles)."""
    base = np.cumsum([0] + [len(s[0]) for s in shapes])
    v, n, uv, c = (np.concatenate([s[i] for s in shapes]).astype('f4') for i in range(4))
    return v - np.asarray(middle, 'f4'), n, uv, c, np.concatenate([s[4] + b for s, b in zip(shapes, base)]).astype('i4')


def mesh(finish, row):
    v, n, uv, c, t = row
    return Mesh(finish, v, n, uv, None if (c > .996).all() else c, t)


def nearby(v, step):
    """Candidate pairs from the same or neighbouring cubes, in bounded batches."""
    cubes = np.floor(v.astype('f8') / step).astype('i8')
    cubes -= cubes.min(0)
    if np.prod(cubes.max(0) + 3, dtype=float) >= 2**62:
        cubes = np.column_stack([np.unique(axis, return_inverse=True)[1].ravel() for axis in cubes.T])
    _, y, z = cubes.max(0) + 3
    stride = np.array([y * z, z, 1], 'i8')
    keys = cubes @ stride
    order = keys.argsort(kind='stable')
    keys, start, size = np.unique(keys[order], return_index=True, return_counts=True)
    cells = np.arange(len(keys))
    for offset in product(range(-1, 2), repeat=3):
        if offset < (0, 0, 0):
            continue
        other = keys + np.dot(offset, stride)
        hits = np.searchsorted(keys, other).clip(0, len(keys) - 1)
        matches = np.flatnonzero((keys[hits] == other) & ((hits != cells) | (size > 1)))
        hits = hits[matches]
        ends = np.cumsum(size[matches] * size[hits])
        if not len(ends):
            continue
        begins = np.r_[0, ends[:-1]]
        for first in range(0, ends[-1], 250_000):
            pair = np.arange(first, min(first + 250_000, ends[-1]))
            group = np.searchsorted(ends, pair, side='right')
            a, b = matches[group], hits[group]
            left, right = np.divmod(pair - begins[group], size[b])
            keep = (a != b) | (left < right)
            yield order[start[a[keep]] + left[keep]], order[start[b[keep]] + right[keep]]


def anchors(size, left, right):
    """Only join to a corner that stays put. Remove each round's anchors and their matches."""
    ids = np.arange(size)
    # Mix the priority so a long strip can settle in parallel instead of advancing from one end.
    rank = np.random.default_rng(0).permutation(size)
    left, right = np.minimum(rank[left], rank[right]), np.maximum(rank[left], rank[right])
    back = ids.copy()
    while len(left):
        first = ids.copy()
        np.minimum.at(first, right, left)
        fixed = first == ids
        offer = fixed[left]
        first = ids.copy()
        np.minimum.at(first, right[offer], left[offer])
        joined = first != ids
        back[joined] = first[joined]
        done = fixed | joined
        keep = ~done[left] & ~done[right]
        left, right = left[keep], right[keep]
    original = ids.copy()
    original[rank] = ids
    return original[back[rank]]


def welded(row, place=.05, normal=6., picture=1 / (8 * 4096), colour=2 / 255):
    """Share corners of one finish, without moving them farther than the given limits."""
    v, n, uv, c, t = row
    if not len(t):
        return v[:0], n[:0], uv[:0], c[:0], t
    length = np.linalg.norm(n, axis=1, keepdims=True)
    n = n / np.where(length > 0, length, 1)

    # Mirrored pictures need separate tangent frames even where their corner UVs agree.
    a, b, d = (uv[t[:, i]] for i in range(3))
    b, d = b - a, d - a
    turn = b[:, 0] * d[:, 1] - b[:, 1] * d[:, 0]
    side = np.zeros(len(v), 'u1')
    np.bitwise_or.at(side, t, ((turn >= 1e-9) + 2 * (turn <= -1e-9)).astype('u1')[:, None])

    # Start with exact copies so a pile of identical corners does not create a pile of pairs.
    keys = (*c.T, *uv.T, *n.T, *v.T, side)
    order = np.lexsort(keys)
    fresh = np.ones(len(v), bool)
    fresh[1:] = False
    for k in keys:
        fresh[1:] |= k[order[1:]] != k[order[:-1]]
    exact = np.empty(len(v), 'i4')
    exact[order] = np.cumsum(fresh) - 1
    used = order[fresh]
    v, n, uv, c, side = (x[used] for x in (v, n, uv, c, side))
    angle = 2 * np.sin(np.radians(normal) / 2)
    pairs = []
    for a, b in nearby(v, place or .05):
        gap = v[a].astype('f8') - v[b]
        ok = (side[a] == side[b]) & (np.einsum('ij,ij->i', gap, gap) <= place**2)
        a, b = a[ok], b[ok]
        ok = ((np.linalg.norm(n[a] - n[b], axis=1) <= angle)
              & (np.linalg.norm(uv[a] - uv[b], axis=1) <= picture)
              & (np.abs(c[a] - c[b]) <= colour).all(1))
        if ok.any():
            pairs.append((a[ok], b[ok]))
    if pairs:
        t = anchors(len(v), *np.concatenate(pairs, axis=1))[exact[t]]
    else:
        t = exact[t]
    a, b, d = (v[t[:, i]] for i in range(3))
    t = t[np.any(np.cross(b - a, d - a) != 0, axis=1)]
    keep, back = np.unique(t, return_inverse=True)
    return v[keep], n[keep], uv[keep], c[keep], back.reshape(-1, 3).astype('i4')


def draw_cost(meshes):
    shapes, size = 0, 0
    for m in pieces(meshes):
        shapes += 1
        size += len(m.v) * (56 if m.c is None else 72)
    return shapes, size


def sheet_meshes(finish, row):
    """A white face needs no colour stream. A face with any tint keeps all three colours."""
    whole = mesh(finish, row)
    if whole.c is None or finish.blend:
        return [whole]
    v, n, uv, c, t = row
    white = (c == 1).all(1)[t].all(1)
    if not white.any() or white.all():
        return [whole]
    parts = []
    for faces, plain in ((t[white], True), (t[~white], False)):
        used, back = np.unique(faces, return_inverse=True)
        parts.append(Mesh(finish, v[used], n[used], uv[used], None if plain else c[used], back.reshape(-1, 3)))
    draws, size = draw_cost([whole])
    after, smaller = draw_cost(parts)
    return parts if after <= draws + 1 and size - smaller > 4096 else [whole]  # An extra draw costs more than a few kilobytes.
