"""Finds a way on foot through the baked block, so that every version is walked along the same line. It needs no game.

python -m worlds.boston.route <folder of a baked version> <route.json>

It asks the solid shapes, as New Vegas will: a floor under the feet, room round knees and head, and no step higher than a walker takes.
"""
import argparse
import heapq
import json
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'inspector'))
import scene as scenes
from rays import GROUND, SOLID

from .bake import NAME, WORLD
from .block import CELL, Master, level

STEP, CLIMB, ROOM = 64, 26, 44                  # units between two places, the highest step, and free space round the walker
KNEE, HEAD = 34, 105
DEEP = 60                                       # so far under water he swims
DOWN = (0., 0., -1.)
ROUND = np.array([(np.sin(a), np.cos(a), 0.) for a in np.arange(12) * np.pi / 6])


def solid(rays, start, way, far):
    reach, number, _ = rays.cast(start, way, far, wanted=SOLID | GROUND, passed=0)
    return np.where(number >= 0, reach, far)


def floors(rays, low, high):
    """The height of the floor on a grid, NaN where nobody fits."""
    x, y = np.meshgrid(np.arange(low[0], high[0], STEP), np.arange(low[1], high[1], STEP), indexing='ij')
    at = np.c_[x.ravel(), y.ravel(), np.full(x.size, 2e4)]
    land, number, _ = rays.cast(at, DOWN, wanted=GROUND, passed=0)
    land = np.where(number >= 0, 2e4 - land, np.nan)
    at[:, 2] = np.nan_to_num(land) + 150
    floor = at[:, 2] - solid(rays, at, DOWN, 400)
    fits = np.isfinite(land) & (solid(rays, np.c_[at[:, :2], floor + 20], (0., 0., 1.), 130) >= 130)
    for up in (KNEE, HEAD):
        eyes = np.repeat(np.c_[at[:, :2], floor + up], len(ROUND), 0)
        fits &= (solid(rays, eyes, np.tile(ROUND, (len(at), 1)), ROOM) >= ROOM).reshape(len(at), -1).all(1)
    return np.where(fits, floor, np.nan).reshape(x.shape)


def dry(floor, low, waters):
    """The same floor without the places where a walker would swim. ``waters``: how high the water of a cell stands."""
    i, j = np.indices(floor.shape)
    x, y = ((low[axis] + k * STEP) // CELL for axis, k in ((0, i), (1, j)))
    out = floor.copy()
    for (column, row), high in waters.items():
        out[(x == column) & (y == row) & (floor < high - DEEP)] = np.nan
    return out


def waters_of(plugin):
    """{cell: height} of a baked world."""
    cells = (dict(r.fields()) for r in Master(plugin).rows((b'WRLD',), (b'CELL',)))
    found = {struct.unpack_from('<2i', said[b'XCLC']): level(said, 0.) for said in cells if b'XCLC' in said}
    return {at: high for at, high in found.items() if high is not None}


def everywhere(rays, low, high, starts, layers=12):
    """Every place that one can come to from ``starts`` on foot, by stairs, by jumping up to 70 units or down any height. On all floors."""
    x, y = np.meshgrid(np.arange(low[0], high[0], STEP), np.arange(low[1], high[1], STEP), indexing='ij')
    flat, height = np.c_[x.ravel(), y.ravel()], np.full(x.size, 2e4)
    floors_ = np.full((x.size, layers), np.nan)
    for k in range(layers):
        here = np.flatnonzero(np.isfinite(height))
        at = np.c_[flat[here], height[here]]
        reach, number, _ = rays.cast(at, DOWN, wanted=SOLID | GROUND, passed=0)
        height[here] = np.where(number >= 0, height[here] - reach, np.nan)
        here = here[number >= 0]
        if not len(here):
            break
        room = solid(rays, np.c_[flat[here], height[here] + 6], (0., 0., 1.), 110) >= 110
        floors_[here[room], k] = height[here[room]]
        height[here] -= 8
    shape = (*x.shape, layers)
    floors_ = floors_.reshape(shape)
    known, ahead = np.zeros(shape, bool), []
    for p in starts:
        i, j = (int(round((p[a] - low[a]) / STEP)) for a in (0, 1))
        k = np.nanargmin(np.abs(floors_[i, j] - p[2])) if np.isfinite(floors_[i, j]).any() else None
        if k is not None and not known[i, j, k]:
            known[i, j, k] = True
            ahead.append((i, j, k))
    ahead = np.array(ahead)
    while len(ahead):
        found = []
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            i, j = ahead[:, 0] + dx, ahead[:, 1] + dy
            good = (i >= 0) & (i < shape[0]) & (j >= 0) & (j < shape[1])
            i, j, z = i[good], j[good], floors_[tuple(ahead[good].T)]
            can = ~known[i, j] & (floors_[i, j] <= z[:, None] + 70)
            row, k = np.nonzero(can)
            found.append(np.c_[i[row], j[row], k])
        ahead = np.unique(np.concatenate(found), axis=0)
        known[tuple(ahead.T)] = True
    i, j, k = np.nonzero(known)
    return np.c_[low[0] + i * STEP, low[1] + j * STEP, floors_[i, j, k]]


def spread(floor, start):
    """How far every place is from one of them, and from where one comes to it."""
    far, before, ahead = {start: 0.}, {}, [(0., start)]
    while ahead:
        gone, at = heapq.heappop(ahead)
        if gone > far[at]:
            continue
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                to = at[0] + dx, at[1] + dy
                if to == at or not (0 <= to[0] < floor.shape[0] and 0 <= to[1] < floor.shape[1]):
                    continue
                if not abs(floor[to] - floor[at]) <= CLIMB:
                    continue
                longer = gone + (dx * dx + dy * dy) ** .5
                if longer < far.get(to, 1e9):
                    far[to], before[to] = longer, at
                    heapq.heappush(ahead, (longer, to))
    return far, before


def longest(floor):
    """The two ends of the longest way that needs no turning back."""
    left, best = set(zip(*np.nonzero(np.isfinite(floor)))), {}
    while left:
        reached, _ = spread(floor, next(iter(left)))
        left -= set(reached)
        if len(reached) > len(best):
            best = reached
    one = max(best, key=best.get)
    far, before = spread(floor, one)
    at = max(far, key=far.get)
    way = [at]
    while at != one:
        at = before[at]
        way.append(at)
    return way[::-1], len(best)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('folder', type=Path)
    parser.add_argument('route', type=Path)
    parser.add_argument('--within', type=float, nargs=4, required=True)
    parser.add_argument('--places', type=Path, help='writes down every place that one can walk to, for the melded version')
    args = parser.parse_args()
    scene = scenes.load(scenes.Book(args.folder / f'{NAME}.esp', [], games=[]), WORLD, args.route.parent / 'rays')
    low, high = np.array(args.within[:2]) + 200, np.array(args.within[2:]) - 200
    floor = dry(floors(scene.rays, low, high), low, waters_of(args.folder / f'{NAME}.esp'))
    way, reached = longest(floor)
    points = [[float(low[0] + i * STEP), float(low[1] + j * STEP), round(float(floor[i, j]), 1)] for i, j in way]
    corners = [points[0], *points[2:-1:2], points[-1]]
    args.route.write_text(json.dumps(corners))
    if args.places:
        places = everywhere(scene.rays, np.array(args.within[:2]) + STEP / 2, np.array(args.within[2:]), points)
        np.save(args.places, places)
        print(len(places), 'places to look from,', f'{(places[:, 2] > np.nanmax(floor)).mean():.0%} of them above the street')
    print(f'{np.isfinite(floor).mean():.0%} of the ground can be stood on, {reached} places hang together, '
          f'the way is {sum(np.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(points, points[1:])) / 70:.0f} m long with {len(corners)} corners')


if __name__ == '__main__':
    main()
