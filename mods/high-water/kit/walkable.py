"""Tells people and animals where they can walk: level, rectangular floors, cut along the cells they lie in."""
from collections import defaultdict
from dataclasses import dataclass

from .records import CELL, P, field, record

STEP = 128                    # units along one side of a walkable square
ALL_WALKABLE = 0x14b92        # the game's one NAVI record. Each plugin adds its own meshes to it


@dataclass(frozen=True)
class Floor:
    """A level floor from (west, south) to (east, north), in whole steps."""
    west: int
    south: int
    east: int
    north: int
    height: int


def triangles(floors):
    """Two triangles for every square, by cell."""
    cells = defaultdict(list)
    for f in floors:
        for x in range(f.west, f.east, STEP):
            for y in range(f.south, f.north, STEP):
                a, b, c, d = ((x + i, y + j, f.height) for i, j in ((0, 0), (STEP, 0), (STEP, STEP), (0, STEP)))
                cells[x // CELL, y // CELL] += [(a, b, c), (c, d, a)]
    return cells


def meshes(floors, world, cell_form, mesh_form):
    """The NAVM record of every cell with a floor, and the NAVI record that lists them."""
    cells = triangles(floors)
    owner = {(t[e], t[(e + 1) % 3]): (cell, i) for cell, ts in cells.items() for i, t in enumerate(ts) for e in range(3)}
    made, listed, linked = {}, b'', b''
    for cell, ts in sorted(cells.items()):
        points, outside, rows = {}, [], b''
        for t in ts:
            corners, edges, marks = [], [], 0x800
            for e in range(3):
                corners.append(points.setdefault(t[e], len(points)))
                there, number = owner.get((t[(e + 1) % 3], t[e]), (cell, -1))
                if there == cell:
                    edges.append(number)
                else:
                    marks |= 1 << e
                    edges.append(len(outside))
                    outside.append((mesh_form(there), number))
            rows += P('<6hI', *corners, *edges, marks)
        low, high = [min(axis) for axis in zip(*points)], [max(axis) for axis in zip(*points)]
        grid = P('<I8fH', 1, high[0] - low[0], high[1] - low[1], *low, *high, len(ts)) + P(f'<{len(ts)}H', *range(len(ts)))
        said = field('NVER', 11) + field('DATA', P('<6I', cell_form(cell), len(points), len(ts), len(outside), 0, 0))
        said += field('NVVX', b''.join(P('<3f', *p) for p in points)) + field('NVTR', rows) + field('NVGD', grid)
        if outside: said += field('NVEX', b''.join(P('<IIH', 0, form, number) for form, number in outside))
        form = mesh_form(cell)
        made[cell] = record('NAVM', form, said)
        middle = [sum(axis) / len(points) for axis in zip(*points)]
        beside = sorted({neighbour for neighbour, _ in outside})
        listed += field('NVMI', P('<IIIhh3fI', 0, form, world, cell[1], cell[0], *middle, 0))
        linked += field('NVCI', P('<II', form, len(beside)) + b''.join(P('<I', n) for n in beside) + P('<II', 0, 0))
    return made, record('NAVI', ALL_WALKABLE, field('NVER', 11) + listed + linked)
