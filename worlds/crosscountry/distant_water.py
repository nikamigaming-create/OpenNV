"""Native terrain water for the far side of the exterior-cell transition.

The owned WastelandNV terrain blocks have a textured land shape first, then
untextured water in tile-local coordinates with a second world translation.
Level four switches one rectangular segment per exterior cell. Larger
levels switch the whole shape. Use the same height source as the wet CELL.
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass

from .atlas import CELL
from .records import P
from .signs import N

MARK = 412793
ORIGIN = (-353331., -353332., 0.)
# Native level-four water segments extend a quarter of a LAND interval
# past the switch. The detailed water and the terrain shader do not
# rasterize identical edges, even with identical nominal coordinates.
APRON = CELL // 128


def table(surface, level, x, y):
    """Column-major cells. Absence of a water source is dry, not height zero."""
    level_at = getattr(surface, 'water_at', None)
    if level_at is None:
        return ()
    if level not in (4, 8, 16) or x % level or y % level:
        raise ValueError(f'Unaligned terrain tile {level} {x} {y}')
    columns = tuple(tuple(level_at(x + i, y + j) for j in range(level)) for i in range(level))
    return columns if any(z is not None for column in columns for z in column) else ()


@dataclass(frozen=True)
class Sheet:
    vertices: tuple
    faces: tuple
    ranges: tuple

    def attach(self, root):
        child = N.BSSegmentedTriShape() if self.ranges else N.NiTriShape()
        root.add_child(child)
        child.flags = 14
        child.unknown_short_1 = 8
        child.rotation.set_identity()
        child.scale = 1
        child.translation.x, child.translation.y, child.translation.z = ORIGIN
        if self.ranges:
            child.num_segments = 16
            child.segment.update_size()
            child.segment[0].internal_index = MARK
        geom = child.data = N.NiTriShapeData()
        geom.num_vertices = len(self.vertices)
        geom.has_vertices = True
        geom.vertices.update_size()
        for p, (x, y, z) in zip(geom.vertices, self.vertices, strict=True):
            p.x, p.y, p.z = x, y, z
        geom.consistency_flags = 0
        geom.set_triangles(self.faces)
        geom.update_center_radius()

    def segments(self, raw):
        if not self.ranges:
            return raw
        marker = P('<II', 16, MARK)
        if raw.count(marker) != 1:
            raise ValueError('Water segment table missing or ambiguous')
        # PyFFI models these nine bytes as a later engine's bit field.
        # Here the second field counts *indices* and the third *triangles*.
        at = raw.index(marker) + 4
        data = b''.join(P('<BII', 0, start, count) for start, count in self.ranges)
        if len(data) != 16 * 9:
            raise ValueError('Expected 16 streaming ranges')
        return raw[:at] + data + raw[at + len(data):]


def sheets(columns):
    if not columns:
        return ()
    level = len(columns)
    if level not in (4, 8, 16) or any(len(c) != level for c in columns):
        raise ValueError('Invalid water grid')
    groups = defaultdict(list)
    for i, column in enumerate(columns):
        for j, height in enumerate(column):
            if height is not None:
                if not math.isfinite(height):
                    raise ValueError('Invalid water level')
                groups[None if level == 4 else height].append((i, j, height))
    out = []
    for cells in groups.values():
        vertices, faces = {}, []
        ranges = [(0, 0)] * 16 if level == 4 else []
        for i, j, height in cells:
            if level == 4:
                ranges[4 * i + j] = (len(faces) * 3, 2)
            corners = []
            rim = APRON if level == 4 else 0
            for dx, dy in ((0, 0), (1, 0), (1, 1), (0, 1)):
                point = ((i + dx) * CELL + (2 * dx - 1) * rim,
                         (j + dy) * CELL + (2 * dy - 1) * rim, height)
                corners.append(vertices.setdefault(point, len(vertices)))
            a, b, c, d = corners
            faces.extend(((a, b, c), (a, c, d)))
        out.append(Sheet(tuple(vertices), tuple(faces), tuple(ranges)))
    return tuple(out)
