"""What a house of a mission needs to be a room of its own: ground under every foot, a whole wall behind the old ones, and lamps.

In the open these houses stood on the land and under the sun, and nobody saw them from within. A cell for a room has neither land nor sky, so
every gap shows the void. What the original built stays as it is; these things only fill in what it left out.
"""
from collections import defaultdict

import numpy as np

from ..classic.house_walls import STORE, wall
from ..classic.houses import spread
from ..classic.rooms import BELOW, HIGHEST, LAMPS_APART, LOWEST, Walls, panel
from ..classic.shape import Pile
from ..classic.source import M
from .floors import triangles
from .ground import SLAB
from .rasters import lowest, shifted
from .spots import BODY, CUBE, INTO, LEVEL, RISE, among, dotted, once
from .stuffs import held_back

STEP_DOWN = int(RISE / CUBE)              # cubes that the ground beside a foot may lie lower and still be the same floor
PAST = 2                                  # cubes that a floor goes on behind the walls, a little farther than the whole wall
EVEN = .05                                # metres: smaller differences of height do not matter in a floor
STOREY, WIDE = 9, 32                      # cubes from one storey to the next at least, and how many spots at one height make a storey
FINER, BEHIND = 2, 3                      # the whole wall stands so many parts of a cube behind the air, and never in one plane with an old wall
THRESHOLD = -1.5, .3                      # metres from a door, before it and behind it, between which the whole wall makes room for it
PICTURE = 2.5                             # metres of board that one picture covers
LOW = 2.5                                 # metres: under a lower ceiling a lamp hangs only where there is no other place
CLEAR = .3                                # metres between a bulb and even the lowest ceiling
AROUND = [(x, y) for y in (-1, 0, 1) for x in (-1, 0, 1) if x or y]
CORNERS = np.array([(0, 0), (1, 0), (1, 1), (0, 1)])


# --- floors
def old_floors(grid, points, normals, order, hard, inside):
    """Where a room has a floor of the original, for each house: the cubes of what carries people, and those of what is only drawn with its heights."""
    up = np.asarray(normals)[order].mean(1)[:, 2] > LEVEL
    for seen in inside:
        solid, drawn, heights = [], [np.zeros(0, 'i8')], [np.zeros(0)]
        for firm in (True, False):
            for _, dots, ways in dotted(points, normals, order[seen & up & (hard == firm)]):
                cubes = grid.cubes(dots - ways * INTO)
                if firm: solid.append(once(cubes))
                else:
                    drawn.append(cubes)
                    heights.append(dots[:, 2])
        yield once(*solid), np.concatenate(drawn), np.concatenate(heights)


def missing(spots, house, old):
    """The squares of ground that a house lacks, a little past its walls: cube, height in metres, and whether the land was the floor there."""
    solid, drawn, drawn_heights = old
    cubes, heights, earth = _trodden(spots, house)
    bare = ~among(solid, cubes)
    laid = list(zip(cubes[bare].tolist(), heights[bare].tolist(), earth[bare].tolist()))
    laid += _past(spots.grid, house, zip(cubes.tolist(), heights.tolist(), earth.tolist()), solid)
    if not laid: return np.zeros(0, 'i8'), np.zeros(0), np.zeros(0, bool)
    cubes, heights, earth = (np.array(side) for side in zip(*laid))
    return cubes, _sunk(cubes, heights, drawn, drawn_heights), earth


def _sunk(cubes, heights, drawn, drawn_heights):
    """The heights of a floor that gives way under whatever lies on it without a body, as the land does."""
    if not len(drawn): return heights
    order = np.lexsort((drawn_heights, drawn))
    drawn, first = np.unique(drawn[order], return_index=True)
    lowered = heights.copy()
    for step in (-1, 0, 1):
        there = drawn_heights[order][first][np.minimum(np.searchsorted(drawn, cubes + step), len(drawn) - 1)]
        near = among(drawn, cubes + step) & (np.abs(heights - there) < SLAB)
        lowered[near] = np.minimum(lowered, there - SLAB)[near]
    return lowered


def _trodden(spots, house):
    """What is under each of the four columns of every body: cube, height, and whether that is the land."""
    grid, (floors, heights) = spots.grid, spots.floors
    feet = np.concatenate([spots.cubes[house.spots] + columns * grid.high for columns in grid.square])
    at = np.maximum(np.searchsorted(floors, feet, 'right') - 1, 0)
    below = (floors[at] <= feet) & (floors[at] // grid.high == feet // grid.high)
    near = below & (feet - floors[at] <= STEP_DOWN)
    earth = near & among(spots.earth, floors[at])
    on_land = np.tile(earth.reshape(len(grid.square), -1).any(0), len(grid.square))
    hole = ~near & ~(below & among(house.cubes, floors[at] + 1))      # what is open to a lower storey stays open
    kept = near | hole
    cubes = np.where(near, floors[at], feet)[kept]
    high = np.where(near, heights[at], np.tile(spots.heights[house.spots], len(grid.square)))[kept]
    cubes, first = np.unique(cubes, return_index=True)
    return cubes, high[first], np.where(near, earth, on_land)[kept][first]


def _past(grid, house, cells, solid):
    """The same floors behind the walls. Nothing is laid into the air of a room, and not two floors into one wall."""
    air, old = set(house.cubes.tolist()), set(solid.tolist())
    rim, levels, found = list(cells), defaultdict(list), []
    for cube, *_ in rim: levels[cube // grid.high].append(cube % grid.high)
    for _ in range(PAST):
        fresh = []
        for cube, height, earth in sorted(rim, key=lambda cell: cell[1]):
            column, level = divmod(cube, grid.high)
            for x, y in AROUND:
                beside = column + y * grid.wide + x
                there = beside * grid.high + level
                if there + 1 in air or there in old or any(abs(level - other) <= BODY for other in levels[beside]): continue
                levels[beside].append(level)
                fresh.append((there, height, earth))
        found += fresh
        rim = fresh
    return found


def joined(columns, rows, heights):
    """Four corners for each square. Squares that one can walk between meet at the height that they have on average.
    It is rounded down, so that a square beside a sunk one does not come up again through what lies there."""
    across, up = (columns[:, None] + CORNERS[:, 0]).ravel(), (rows[:, None] + CORNERS[:, 1]).ravel()
    each = np.repeat(heights, len(CORNERS))
    order = np.lexsort((each, across, up))
    apart = (np.diff(across[order]) != 0) | (np.diff(up[order]) != 0) | (np.diff(each[order]) > RISE)
    group = np.zeros(len(order), int)
    group[order] = np.append(0, np.cumsum(apart))
    level = np.floor(np.bincount(group, each) / np.bincount(group) / EVEN + 1e-6) * EVEN
    return np.column_stack((across, up, level[group])).reshape(-1, len(CORNERS), 3)


def floor(spots, house, old, ground, stuff, side):
    """The floor of a house as a pile round nothing, and the spot where it belongs. ``stuff`` makes a material of the land by its number, and ``side``
    is how wide a piece may be, because only a few lamps can light one shape."""
    cubes, heights, earth = missing(spots, house, old)
    pile = Pile()
    if not len(cubes): return pile, np.zeros(3)
    row, column = np.divmod(cubes // spots.grid.high, spots.grid.wide)
    squares = joined(column, row, heights)
    middle = np.append((spots.grid.low[:2] + squares[:, :, :2].mean((0, 1)) * CUBE) * M, heights.min() * M)
    for land in (True, False):
        if not (earth == land).any(): continue
        made = np.array(triangles(squares[earth == land], spots.grid, above=0))
        corners = made.reshape(-1, 3)
        if land: skin, metres, tones = _soil(ground, stuff, corners)
        else: skin, metres, tones = STORE, PICTURE, np.ones((len(corners), 3))
        uvs, colours = corners[:, :2] / M / metres * (1, -1), np.column_stack((tones, np.ones(len(corners))))
        blocks = np.floor(made.mean(1)[:, :2] / side).astype(int)
        for block in np.unique(blocks, axis=0):
            mine = np.repeat((blocks == block).all(1), 3)
            many = int(mine.sum())
            surface = corners[mine] - middle, np.tile((0., 0., 1.), (many, 1)), uvs[mine], colours[mine]
            pile.add(skin, (*(part.astype('f4') for part in surface), np.arange(many, dtype='i4').reshape(-1, 3)), separate=True)
    return pile, middle


def _soil(ground, stuff, corners):
    """How the land looks where a house stands: the most common material there, and the land's own colour at each corner."""
    board = ground.board
    at = board.square(corners / M)
    made = stuff(int(board.stuffs[at].sum(0).argmax()))
    return made.skin, made.metres, made.painted(held_back(board.colour[at][:, :3] * ground.tone))


# --- walls
def storeys(spots, house):
    """From which level of cubes to which each storey goes. A landing or a few stairs make none."""
    levels = spots.cubes[house.spots] % spots.grid.high
    bases = [int(levels.min())]
    for level in np.nonzero(np.bincount(levels) >= WIDE)[0].tolist():
        if level - bases[-1] >= STOREY: bases.append(level)
    return list(zip([bases[0] - 1, *bases[1:]], [*bases[1:], int((house.cubes % spots.grid.high).max()) + 2]))


def shell(spots, house, title):
    """A whole wall round every storey, behind the old ones. Only what lies behind a door is left out."""
    grid, pile = spots.grid, Walls(wall(title))
    columns, levels = np.divmod(house.cubes, grid.high)
    rows, columns = np.divmod(columns, grid.wide)
    corner = np.array((columns.min(), rows.min())) - PAST
    size = np.array((rows.max(), columns.max())) - corner[::-1] + PAST + 1
    middle = np.append((grid.low[:2] + (corner + size[::-1] / 2) * CUBE) * M, 0)
    for low, high in storeys(spots, house):
        here = (levels >= low) & (levels < high)
        board = np.zeros(size, 'i1')
        board[rows[here] - corner[1], columns[here] - corner[0]] = -1
        board = lowest(board.repeat(FINER, 0).repeat(FINER, 1), BEHIND) < 0
        bottom, top = (float(grid.low[2] + level * CUBE) for level in (low, high))
        place = lambda points: grid.low[:2] + (corner + points / FINER) * CUBE
        for start, end, way in _round(board, lambda points: _behind(house.doorways, place(points), bottom, top)):
            start, end = (place(point) * M - middle[:2] for point in (start, end))
            pieces = [(bottom, top)] if way < 0 else _beside(house.doorways[way], bottom, top)
            for first, last in pieces: panel(pile, start, end, first * M, last * M)
    return pile, middle


def _behind(doorways, points, bottom, top):
    """For each place on the whole wall the number of the doorway that it lies behind, or -1."""
    found = np.full(len(points), -1)
    for number, way in enumerate(doorways):
        if way.at[2] >= top or way.at[2] + way.height <= bottom: continue
        away = points - way.at[:2]
        deep, beside = away @ way.inward[:2], away @ (-way.inward[1], way.inward[0])
        found[(deep > THRESHOLD[0]) & (deep < THRESHOLD[1]) & (np.abs(beside) < way.width / 2)] = number
    return found


def _beside(way, bottom, top):
    """What is left of a wall below and above a door."""
    return [(first, last) for first, last in ((bottom, way.at[2]), (way.at[2] + way.height, top)) if last > first]


def _round(board, behind):
    """The straight stretches round the full squares of a board, which lie to the right of whoever follows them: start, end, and the doorway behind."""
    for out in ((1, 0), (0, 1), (-1, 0), (0, -1)):
        out, along = np.array(out), np.array((out[1], -out[0]))
        row, column = np.nonzero(board & ~shifted(board, -out[1], -out[0]))
        if not len(row): continue
        middles = np.column_stack((column, row)) + .5 + out / 2
        middles = middles[np.lexsort((middles @ along, middles @ out))]
        ways = behind(middles)
        ends = (np.diff(middles @ out) != 0) | (np.diff(middles @ along) != 1) | (np.diff(ways) != 0)
        for first, last in zip(np.append(0, np.nonzero(ends)[0] + 1), np.append(np.nonzero(ends)[0], len(middles) - 1)):
            yield middles[first] - along / 2, middles[last] + along / 2, int(ways[first])


# --- lamps
def lamps(spots, house, lit):
    """Where lamps have to hang so that nobody walks in the dark: the place at the ceiling and that of the light, in metres.
    ``lit``: the lamps of the original, as place and reach in metres."""
    grid, inside = spots.grid, set(house.spots.tolist())
    walls = [spot for spot in house.spots.tolist() if sum(beside in inside for beside in spots.air(spot)) < 4]
    roomy = spread(walls, inside.__contains__, spots.air)
    tall = (spots.tops - spots.columns * grid.high) * CUBE + grid.low[2] - spots.heights
    order = np.array(sorted(inside, key=lambda spot: (tall[spot] < LOW, -roomy.get(spot, 0), spot)))
    places, tall = spots.places[order], tall[order]

    def unlit(at, reach):
        above = at[2] - places[:, 2]
        return (np.hypot(*(places[:, :2] - at[:2]).T) >= min(reach, LAMPS_APART)) | (above < -CUBE) | (above > tall + CUBE)
    dark = np.ones(len(order), bool)
    for at, reach in lit: dark &= unlit(at, reach)
    while dark.any():
        first = int(dark.argmax())
        x, y, z = places[first]
        under = min(max(tall[first] - BELOW, LOWEST), HIGHEST, tall[first] - CLEAR)
        yield np.array((x, y, z + tall[first])), np.array((x, y, z + under))
        dark &= unlit((x, y, z + under), LAMPS_APART)
