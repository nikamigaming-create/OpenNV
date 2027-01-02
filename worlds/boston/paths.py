"""Where people can walk: Fallout 4's own walking paths (NAVM), written down the way New Vegas reads them.

Both games keep corners, triangles and, for each side of a triangle, its neighbour: another triangle, or a triangle of another mesh.
Fallout 4 also knows ledges to jump over. New Vegas does not, so those sides become edges.
"""
import struct
from collections import namedtuple

import numpy as np

from worlds.crosscountry.records import rec, sub

from .block import COMMONWEALTH, LIFT, form

P = struct.pack
Mesh = namedtuple('Mesh', 'cell form points corners sides marks links')
BESIDE, KEPT = 0, 0x840                         # a link that one simply walks over, and the marks that mean the same in both games
TRIANGLE = np.dtype([('corners', '<3H'), ('sides', '<3h'), ('height', '<f4'), ('known', 'u1'), ('marks', '<H'), ('cover', '<H')])
LINK = np.dtype([('kind', '<u4'), ('mesh', '<u4'), ('triangle', '<u2'), ('side', 'u1')])
EVERYWHERE = 0x14b92                            # New Vegas's one list of all meshes. Each plugin adds its own


def read(raw, cell=None, number=0):
    at = 16
    count, = struct.unpack_from('<I', raw, at)
    points = np.frombuffer(raw, '<f4', count * 3, at + 4).reshape(-1, 3)
    at += 4 + count * 12
    count, = struct.unpack_from('<I', raw, at)
    t = np.frombuffer(raw, TRIANGLE, count, at + 4)
    at += 4 + count * TRIANGLE.itemsize
    count, = struct.unpack_from('<I', raw, at)
    return Mesh(cell, number, points, t['corners'].astype(int), t['sides'].astype(int), t['marks'].astype(int), np.frombuffer(raw, LINK, count, at + 4))


def of_cells(master, cells, world=COMMONWEALTH):
    """All meshes in some cells, as high as the baked ground: {number in Fallout 4: Mesh}."""
    found, cell = {}, None
    for r in master.rows((b'WRLD',), (b'CELL', b'NAVM')):
        if not any(kind == 1 and form(label) == world for kind, label in r.parents):
            continue
        said = dict(r.fields())
        if r.tag == b'CELL':
            cell = struct.unpack_from('<2i', said[b'XCLC']) if b'XCLC' in said and not r.flags & 0x400 else None
        elif cell in cells and not r.flags & 0x20 and b'NVNM' in said:
            mesh = read(said[b'NVNM'], cell, r.form)
            found[r.form] = mesh._replace(points=mesh.points + np.float32((0, 0, LIFT)))
    return found


def neighbours(mesh, n, meshes):
    """What lies at the three sides of a triangle: (mesh, triangle), or nothing."""
    out = []
    for side, value in enumerate(mesh.sides[n]):
        if mesh.marks[n] >> side & 1:
            link = mesh.links[value]
            there = meshes.get(int(link['mesh']))
            out.append((there.form, int(link['triangle'])) if link['kind'] == BESIDE and there and link['triangle'] < len(there.corners) else None)
        else:
            out.append((mesh.form, int(value)) if value >= 0 else None)
    return out


def parts(meshes):
    """Which triangles one can walk between: {(mesh, triangle): number of its part}."""
    part = {}
    for start in ((m.form, n) for m in meshes.values() for n in range(len(m.corners))):
        if start in part:
            continue
        name, ahead = len(part), [start]
        part[start] = name
        while ahead:
            own, n = ahead.pop()
            for near in neighbours(meshes[own], n, meshes):
                if near and near not in part:
                    part[near] = name
                    ahead.append(near)
    return part


def records(meshes, world, cell_form, mesh_form):
    """{cell: its NAVM records}, and the NAVI record that lists them all."""
    made, listed, linked = {}, b'', b''
    for mesh in meshes.values():
        rows, outside = b'', []
        for n, corners in enumerate(mesh.corners):
            marks, sides = mesh.marks[n] & KEPT, []
            for side, near in enumerate(neighbours(mesh, n, meshes)):
                if near and near[0] != mesh.form:
                    marks |= 1 << side
                    sides.append(len(outside))
                    outside.append((mesh_form[near[0]], near[1]))
                else:
                    sides.append(near[1] if near else -1)
            rows += P('<6hI', *corners, *sides, marks)
        low, high, count = mesh.points.min(0), mesh.points.max(0), len(mesh.corners)
        number = mesh_form[mesh.form]
        said = sub('NVER', 11) + sub('DATA', P('<6I', cell_form[mesh.cell], len(mesh.points), count, len(outside), 0, 0))
        said += sub('NVVX', mesh.points.astype('<f4').tobytes()) + sub('NVTR', rows)
        said += sub('NVGD', P('<I8fH', 1, *(high - low)[:2], *low, *high, count) + np.arange(count, dtype='<u2').tobytes())
        if outside:
            said += sub('NVEX', b''.join(P('<IIH', 0, *there) for there in outside))
        made[mesh.cell] = made.get(mesh.cell, b'') + rec('NAVM', number, said)
        beside = sorted({there for there, _ in outside})
        x, y = mesh.cell
        listed += sub('NVMI', P('<IIIhh3fI', 0, number, world, y, x, *mesh.points.mean(0), 0))
        linked += sub('NVCI', P('<II', number, len(beside)) + P(f'<{len(beside)}I', *beside) + P('<II', 0, 0))
    return made, rec('NAVI', EVERYWHERE, sub('NVER', 11) + listed + linked)
