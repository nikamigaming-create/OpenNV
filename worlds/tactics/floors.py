"""The paths inside a house: triangles over every floor and up every stair, where no furniture stands.

Somebody on a spot covers two squares each way. All squares that are covered so are ground to walk on, and squares that two
neighbouring spots share are the same square, so storeys above each other stay apart and stairs join them.
"""
from collections import defaultdict

import numpy as np

from ..classic.houses import spread
from ..classic.paths import SIDE, blocks
from ..classic.source import M
from .spots import CUBE, among, once
from .walk import solid_points

ABOVE = 4                                 # units that paths lie above the floor, as in the open
FINE = CUBE / 2                           # metres: smaller differences of height do not matter, and level ground needs few triangles
STEEPEST = .7                             # metres between the corners of a square. What is steeper is the side of a stair
SHINS, HEAD = 2, 6                        # cubes above the feet, from the first that is in the way to the last
APART = .6 * CUBE * M                     # units between two points on a piece of furniture
POINTS = [(x, y) for y in range(3) for x in range(3)]        # the corners of the four squares under a body
SQUARES = [(x, y) for y in range(2) for x in range(2)]


def furnished(spots, models, places):
    """The spots where furniture leaves no room for a body."""
    grid = spots.grid
    found = [once(grid.cubes(points / M)) for points in solid_points(models, places, APART)]
    filled = once(grid.bodies(once(*found)))
    taken = np.zeros(len(spots.cubes), bool)
    for up in range(SHINS, HEAD + 1): taken |= among(filled, spots.cubes + up)
    return set(np.nonzero(taken)[0].tolist())


def paths(spots, house, taken, starts):
    """Triangles in units of the game over all ground of a house that somebody gets to from one of the starts."""
    free = set(house.spots.tolist()) - taken
    kept = spread([spot for spot in starts if spot in free], free.__contains__, spots.walk)
    if not kept: kept = house.spots.tolist()          # so full of furniture that only the bare floor is left
    return triangles(squares(spots, np.array(sorted(kept))), spots.grid)


def same(one, other, many):
    """Joins things in pairs. Answers for each thing the lowest number of all that hang together with it."""
    low = np.arange(many)
    while True:
        before = low.copy()
        least = np.minimum(low[one], low[other])
        for side in (one, other):
            np.minimum.at(low, before[side], least)
            np.minimum.at(low, side, least)
        low = low[low]
        if (low == before).all(): return low


def shared(one, other, across, upward, parts):
    """The parts that two bodies have in common, as pairs of numbers. ``across`` and ``upward``: where the other one stands."""
    pairs = [(parts.index((x + across, y + upward)), parts.index((x, y))) for x, y in parts if (x + across, y + upward) in parts]
    return [np.concatenate([bodies * len(parts) + pair[side] for pair in pairs]) for side, bodies in enumerate((one, other))]


def squares(spots, kept):
    """The ground under some spots: for each square its four corners, as column, row and height in metres."""
    place = np.full(len(spots.cubes), -1)
    place[kept] = np.arange(len(kept))
    one, other = (place[side] for side in spots.walk.pairs)
    both = (one >= 0) & (other >= 0)
    one, other = one[both], other[both]
    east = spots.columns[kept[other]] - spots.columns[kept[one]] == 1
    joined = []
    for parts in (POINTS, SQUARES):
        ways = [shared(one[east], other[east], 1, 0, parts), shared(one[~east], other[~east], 0, 1, parts)]
        joined.append(same(*(np.concatenate(side) for side in zip(*ways)), len(kept) * len(parts)))
    points, flats = joined
    heights = _heights(points, spots.heights[kept])
    row, column = np.divmod(spots.columns[kept], spots.grid.wide)
    corners = []
    for x, y in ((0, 0), (1, 0), (1, 1), (0, 1)):
        own = np.array([POINTS.index((x + right, y + up)) for right, up in SQUARES])
        right, up = np.array(SQUARES).T
        corner = [(column[:, None] + right + x).ravel(), (row[:, None] + up + y).ravel(), heights[points[(np.arange(len(kept))[:, None] * len(POINTS) + own).ravel()]]]
        corners.append(np.column_stack(corner))
    found = np.unique(np.stack(corners, 1)[once(flats)], axis=0)
    return found[np.ptp(found[:, :, 2], axis=1) <= STEEPEST]


def _heights(points, heights):
    """The height of every corner: that of whoever stands right on it, or else what those around it have between them."""
    many = len(POINTS)
    whose, middle = np.repeat(heights, many), np.arange(len(points)) % many == many // 2
    on, around = (np.bincount(points[these], minlength=len(points)) for these in (middle, slice(None)))
    sums = [np.bincount(points[these], whose[these], minlength=len(points)) for these in (middle, slice(None))]
    return np.round(np.where(on > 0, sums[0] / np.maximum(on, 1), sums[1] / np.maximum(around, 1)) / FINE) * FINE


def triangles(found, grid, above=ABOVE):
    """Level ground in large pieces and the rest square by square. All edges meet, because a piece takes in every corner along its rim.
    ``above``: how many units higher than the floor they lie."""
    level = (found[:, :, 2] == found[:, :1, 2]).all(1)
    rings = [[tuple(corner) for corner in square] for square in found[~level].tolist()]
    boards = defaultdict(lambda: np.zeros((SIDE, SIDE), bool))
    for column, row, height in found[level][:, 0].tolist():
        boards[height, column // SIDE, row // SIDE][int(row % SIDE), int(column % SIDE)] = True
    pieces = [(x + across * SIDE, y + up * SIDE, wide, deep, height) for (height, across, up), board in boards.items() for x, y, wide, deep in blocks(board)]
    corners = {corner for ring in rings for corner in ring}
    for x, y, wide, deep, height in pieces: corners |= {(x + right, y + up, height) for right in (0, wide) for up in (0, deep)}
    rings += [[corner for corner in rim(*piece) if corner in corners] for piece in pieces]
    at = lambda corner: (*(round(float(grid.low[axis] + corner[axis] * CUBE) * M, 1) for axis in (0, 1)), round(corner[2] * M + above, 1))
    return [triangle for ring in rings for triangle in fan([at(corner) for corner in ring])]


def rim(x, y, wide, deep, height):
    """Every corner of a square along the edge of a level piece, against the clock."""
    south, north = ([(x + n, side, height) for n in range(wide)] for side in (y, y + deep))
    return [*south, *((x + wide, y + n, height) for n in range(deep)), *((x + wide - n, y + deep, height) for n in range(len(north))), *((x, y + deep - n, height) for n in range(deep))]


def fan(ring):
    """A piece of ground as triangles: two for a plain one, otherwise all round its middle."""
    if len(ring) == 4: return [[ring[0], ring[1], ring[2]], [ring[0], ring[2], ring[3]]]
    middle = tuple(round(sum(axis) / len(ring), 1) for axis in zip(*ring))
    if len({corner[2] for corner in ring}) == 1:
        low, high = (tuple(side(corner[axis] for corner in ring) for axis in (0, 1)) for side in (min, max))
        middle = (round((low[0] + high[0]) / 2, 1), round((low[1] + high[1]) / 2, 1), ring[0][2])
    return [[middle, one, other] for one, other in zip(ring, ring[1:] + ring[:1])]
