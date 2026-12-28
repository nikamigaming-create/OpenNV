"""Tells people and animals where they can walk: rectangular floors, level or sloping, cut along the cells they lie in."""
import math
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


def slopes(floors, holes, longest=STEP * 1.6):
    """Triangles by cell for floors (west, south, east, north, height at the four corners against the clock) without the holes.

    ``holes``: (height of the floor, west, south, east, north). All floors are cut along the same lines, so that neighbours share corners.
    """
    def lines(axis):
        ends = {round(f[k], 2) for f in floors for k in (axis, axis + 2)} | {round(h[k + 1], 2) for h in holes for k in (axis, axis + 2)}
        first, last = min(ends), max(ends)
        ends |= {n * CELL for n in range(math.ceil(first / CELL), math.floor(last / CELL) + 1)}
        ends = sorted(ends)
        return [a + (b - a) * k / n for a, b in zip(ends, ends[1:]) for n in (math.ceil((b - a) / longest),) for k in range(n)] + ends[-1:]
    across, up, cells = lines(0), lines(1), defaultdict(list)
    for west, south, east, north, *corners in floors:
        west, south, east, north = (round(v, 2) for v in (west, south, east, north))
        def point(x, y):
            u, v = (x - west) / (east - west), (y - south) / (north - south)
            z = (corners[0] * (1 - u) + corners[1] * u) * (1 - v) + (corners[3] * (1 - u) + corners[2] * u) * v
            return round(x, 2), round(y, 2), round(z, 2)
        for x0, x1 in zip(across, across[1:]):
            for y0, y1 in zip(up, up[1:]):
                x, y = (x0 + x1) / 2, (y0 + y1) / 2
                if not (west < x < east and south < y < north): continue
                if len(set(corners)) == 1 and any(abs(h - corners[0]) < 1 and a < x < c and b < y < d for h, a, b, c, d in holes): continue
                a, b, c, d = point(x0, y0), point(x1, y0), point(x1, y1), point(x0, y1)
                cells[int(x // CELL), int(y // CELL)] += [(a, b, c), (c, d, a)]
    return cells


def hills(heights, first, blocked):
    """Triangles by cell for ground that is given as a grid of heights, STEP apart. ``first``: where its first point lies.
    ``blocked``: for every square whether something stands there."""
    cells = defaultdict(list)
    for row in range(heights.shape[0] - 1):
        for column in range(heights.shape[1] - 1):
            if blocked[row, column]: continue
            a, b, c, d = ((first[0] + (column + i) * STEP, first[1] + (row + j) * STEP, float(heights[row + j, column + i])) for i, j in ((0, 0), (1, 0), (1, 1), (0, 1)))
            cells[int(a[0] // CELL), int(a[1] // CELL)] += [(a, b, c), (c, d, a)]
    return cells


def meshes(floors, world, cell_form, mesh_form):
    """The NAVM record of every cell with a floor, and what the NAVI record has to say about them: put it through ``listing``.
    ``floors``: Floors, or triangles by cell."""
    cells = floors if isinstance(floors, dict) else triangles(floors)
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
    return made, (listed, linked)


def listing(*worlds):
    """The one NAVI record for the walkable ground of several worlds."""
    return record('NAVI', ALL_WALKABLE, field('NVER', 11) + b''.join(listed for listed, _ in worlds) + b''.join(linked for _, linked in worlds))
