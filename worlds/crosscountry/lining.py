"""Backs for what the games built with one side only.

In their own places a road sign faces the traffic, a silo lies with its hole in the dirt and rubble leans on a wall. Out here one
drives past in both directions, and the game draws nothing where a wall is seen from behind. So the player's PC takes the game's
own model and gives each of its open surfaces a second side. The record of the lined one stands beside the game's.
"""
import io
from pathlib import Path

import numpy as np

from ..nif_shapes import sound
from .records import P, SELF, rec, sub

FOLDER = 'FCTheLongHaul\\lined\\'
THICK = 3.                                      # a plate whose two sides lie closer together than this is one plate
FIRST, LAST = SELF + 0x1170, SELF + 0x11af       # the tunnels have the numbers after these
NEEDS = (
    0x4003739, 0xb2316, 0x800b7a2,                      # rubble
    0x90a27, 0x90a26, 0x8f248,                          # silos
    0x47b33, 0x47b34, 0x137afd, 0x3ddba,                # heaps of barrels and tires
    0x161991, 0x161994, 0x161997,                       # boxcars that were a wall
    0x5997e, 0x59978, 0x8003766, 0x700b9ec,             # the works
    0x12b4bb, 0x45073, 0x2c9b3, 0x19fa2, 0x137fb6, 0x13492e, 0x604baeb, 0x400363d,
    0x200a53d, 0x200a549, 0x70019b7, 0x12fc55, 0x12fc64, 0x11988a, 0x11987b,    # rocks that no slope hides
    0x161992, 0x144c24, 0xbf5e4, 0xe6750, 0x665a8)      # walls and houses whose far side the road goes past
LINED = {base: FIRST + n for n, base in enumerate(NEEDS)}
assert FIRST + len(NEEDS) <= LAST


def path(model):
    """Where the lined copy of a model lies, below the folder of all models."""
    return FOLDER + model.replace('/', '\\').rsplit('\\', 1)[1].lower()


def definitions():
    from .strewn import models
    return b''.join(rec('STAT', form, sub('EDID', f'FCWLined{base:08X}') + sub('OBND', P('<6h', *bounds(base))) + sub('MODL', path(models()[base])))
                    for base, form in LINED.items())


def bounds(base):
    from .strewn import models, solid_corners
    corners = solid_corners(models()[base])
    return (*np.floor(corners.min(0)).astype(int).tolist(), *np.ceil(corners.max(0)).astype(int).tolist())


def write(data):
    """Every lined model into the folder of the land."""
    from ..inspector_files import read
    from .boards import MODELS, PLATE
    from .strewn import models
    signs = {board[0] for kind, board in MODELS.items() if kind != PLATE}
    for model in {models()[base] for base in NEEDS} | signs:
        file = Path(data) / 'meshes' / path(model).replace('\\', '/')
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(lined(read('meshes\\' + model), plain=model in signs))


def loose_ends(points, triangles):
    """Which triangles belong to a surface with an edge. Somebody can look behind those; a closed body needs no lining."""
    _, place = np.unique(np.round(points * 20).astype(int), axis=0, return_inverse=True)
    corners = place.reshape(-1)[triangles]
    sides = np.sort(corners[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2), axis=1)
    _, side, often = np.unique(sides, axis=0, return_inverse=True, return_counts=True)
    side = side.reshape(-1, 3)
    group = np.arange(len(place.reshape(-1)))
    while True:                                         # what hangs together gets the lowest number in it
        lowest = group[corners].min(1)
        new = group.copy()
        np.minimum.at(new, corners.reshape(-1), np.repeat(lowest, 3))
        if (new == group).all():
            break
        group = new
    body = group[corners[:, 0]]
    return np.isin(body, body[(often[side] == 1).any(1)])


def backed(triangles, others, thick=THICK):
    """Which triangles (three places each) have one of ``others`` right behind them that looks the other way.

    Such a plate has its back already. A second one in the same place would fight with it and cover the picture on its front.
    """
    def normals(corners):
        way = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
        return way / np.maximum(np.linalg.norm(way, axis=1, keepdims=True), 1e-9)
    found = np.zeros(len(triangles), bool)
    ways, other_ways = normals(triangles), normals(others)
    first, along, across = others[:, 0], others[:, 1] - others[:, 0], others[:, 2] - others[:, 0]
    aa, ac, cc = (along * along).sum(1), (along * across).sum(1), (across * across).sum(1)
    size = np.maximum(aa * cc - ac * ac, 1e-9)
    middle = triangles.mean(1)
    # The middle and the three places half way to the corners.
    spots = np.concatenate((middle[:, None], (triangles + middle[:, None]) / 2), 1)
    low, high = triangles.min(1) - thick, triangles.max(1) + thick
    other_low, other_high = others.min(1).T, others.max(1).T
    for n, way in enumerate(ways):
        near = np.flatnonzero((other_low[0] < high[n, 0]) & (other_high[0] > low[n, 0]))
        for axis in (1, 2):
            near = near[(other_low[axis][near] < high[n, axis]) & (other_high[axis][near] > low[n, axis])]
        turned = near[other_ways[near] @ way < -.95]
        if not len(turned):
            continue
        off = spots[n][:, None] - first[turned]
        u, v = (off * along[turned]).sum(2), (off * across[turned]).sum(2)
        a = (cc[turned] * u - ac[turned] * v) / size[turned]
        b = (aa[turned] * v - ac[turned] * u) / size[turned]
        over = (a > -.02) & (b > -.02) & (a + b < 1.02) & (np.abs((off * other_ways[turned]).sum(2)) < thick)
        found[n] = over.any(1).sum() > 2
    return found


def lined(raw, plain=False):
    """A model whose open surfaces have a second side. With ``plain`` that side wears the bare metal of the post and no letters.

    What needs no light is a glow. Glows shine through each other, and a second side would make them twice as bright.
    """
    from pyffi.formats.nif import NifFormat as N
    model = N.Data()
    model.read(io.BytesIO(sound(raw)))
    shapes = [(shape, _corners(shape, root)) for root in model.roots for shape in root.tree()
              if isinstance(shape, (N.NiTriShape, N.NiTriStrips)) and not shape.skin_instance and shape.data.num_vertices and
              not any(isinstance(look, (N.NiStencilProperty, N.BSShaderNoLightingProperty)) for look in shape.properties)]
    every = np.concatenate([corners for _, corners in shapes]) if shapes else ()
    for shape, corners in shapes:
        _line(shape.data, isinstance(shape, N.NiTriStrips), plain, backed(corners, every))
    out = io.BytesIO()
    model.write(out)
    return out.getvalue()


def darkened(raw, light):
    """A model whose corners keep only so much of their colour: ``light`` says it for its points, in the order they come."""
    from pyffi.formats.nif import NifFormat as N
    model = N.Data()
    model.read(io.BytesIO(sound(raw)))
    for root in model.roots:
        for shape in root.tree():
            if not isinstance(shape, (N.NiTriShape, N.NiTriStrips)) or not shape.data.num_vertices:
                continue
            data, place = shape.data, shape.get_transform(root)
            corners = [vertex * place for vertex in data.vertices]
            if not data.has_vertex_colors:
                data.has_vertex_colors = True
                data.vertex_colors.update_size()
                for colour in data.vertex_colors:
                    colour.r = colour.g = colour.b = colour.a = 1
                for look in shape.properties:
                    if isinstance(look, N.BSShaderPPLightingProperty):
                        look.shader_flags_2.vertex_colors = 1
            for colour, share in zip(data.vertex_colors, light(np.array([(p.x, p.y, p.z) for p in corners]))):
                colour.r, colour.g, colour.b = colour.r * share, colour.g * share, colour.b * share
    out = io.BytesIO()
    model.write(out)
    return out.getvalue()


def _pieces(data, strips):
    """The strips or triangles of a shape, every triangle in them, and which of them it belongs to."""
    pieces = [list(strip) for strip in data.points] if strips else [[t.v_1, t.v_2, t.v_3] for t in data.triangles]
    cut = [[(strip[i], strip[i + 1], strip[i + 2])[::1 if i % 2 == 0 else -1] for i in range(len(strip) - 2)] for strip in pieces]
    whose = np.repeat(np.arange(len(pieces)), [len(piece) for piece in cut])
    return pieces, np.array([t for piece in cut for t in piece], int).reshape(-1, 3), whose


def _runs(pieces, whose, bare, real):
    """The other side of the ``bare`` triangles, as strips that are as long as they can be."""
    rows = []
    for n, strip in enumerate(pieces):
        here = whose == n
        wanted, solid = bare[here] | ~real[here], real[here]
        edges = np.flatnonzero(np.diff(np.concatenate(([0], wanted.astype(int), [0]))))
        for start, stop in zip(edges[::2], edges[1::2]):
            if solid[start:stop].any():
                run = strip[start:stop + 2]
                # Every second triangle of a strip turns the other way. So a strip turns over when its first corner comes twice.
                rows.append([*run[:1 - int(start) % 2], *run])
    return rows


def _corners(shape, root):
    """The three places of every triangle of a shape in its model."""
    from pyffi.formats.nif import NifFormat as N
    place = shape.get_transform(root)
    points = np.array([(p.x, p.y, p.z) for p in (vertex * place for vertex in shape.data.vertices)])
    return points[_pieces(shape.data, isinstance(shape, N.NiTriStrips))[1]]


def _line(data, strips, plain, backed):
    points = np.array([(p.x, p.y, p.z) for p in data.vertices])
    pieces, triangles, whose = _pieces(data, strips)
    real = (triangles[:, 0] != triangles[:, 1]) & (triangles[:, 1] != triangles[:, 2]) & (triangles[:, 0] != triangles[:, 2])
    bare = np.zeros(len(triangles), bool)
    bare[real] = loose_ends(points, triangles[real])
    bare &= ~backed
    if not bare.any():
        return
    turned = _runs(pieces, whose, bare, real) if strips else triangles[bare][:, ::-1].tolist()
    used = sorted({v for row in turned for v in row})
    first = data.num_vertices
    if first + len(used) > 0xffff:
        return
    twin = {v: first + n for n, v in enumerate(used)}
    post = data.uv_sets[0][int(points[:, 2].argmin())] if len(data.uv_sets) else None
    post = (post.u, post.v) if post else None
    tangents = bool(data.extra_vectors_flags & 16 or data.bs_num_uv_sets & 0xf000) and len(data.tangents) == first
    data.num_vertices = first + len(used)
    grown = (data.vertices, *[data.normals] * data.has_normals, *[data.tangents, data.bitangents] * tangents, *[data.vertex_colors] * data.has_vertex_colors)
    for rows in (*grown, data.uv_sets):
        rows.update_size()
    for v, new in twin.items():
        for name, rows in (('vertices', data.vertices), ('normals', data.normals if data.has_normals else ()),
                           ('tangents', data.tangents if tangents else ()), ('bitangents', data.bitangents if tangents else ())):
            if len(rows):
                sign = -1 if name == 'normals' else 1
                rows[new].x, rows[new].y, rows[new].z = sign * rows[v].x, sign * rows[v].y, sign * rows[v].z
        if data.has_vertex_colors:
            for c in 'rgba':
                setattr(data.vertex_colors[new], c, getattr(data.vertex_colors[v], c))
        for row in data.uv_sets:
            row[new].u, row[new].v = post if plain else (row[v].u, row[v].v)
    if strips:
        rows = pieces + [[twin[v] for v in row] for row in turned]
        data.num_strips = len(rows)
        data.strip_lengths.update_size()
        for n, row in enumerate(rows):
            data.strip_lengths[n] = len(row)
        data.points.update_size()
        for n, row in enumerate(rows):
            for k, v in enumerate(row):
                data.points[n][k] = v
        data.num_triangles = sum(len(row) - 2 for row in rows)
    else:
        before = data.num_triangles
        data.num_triangles = before + len(turned)
        data.num_triangle_points = 3 * data.num_triangles
        data.triangles.update_size()
        for n, row in enumerate(turned):
            new = data.triangles[before + n]
            new.v_1, new.v_2, new.v_3 = (twin[v] for v in row)
