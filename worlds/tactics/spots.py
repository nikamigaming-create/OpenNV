"""Where a body fits in a mission: on every storey, what hangs over it, and where one gets from there.

The original is built of cubes a quarter of a metre wide, and somebody who stands takes up two of them each way. So the mission is
cut into such cubes here too. A spot is a place for the feet: the corner at which four columns of cubes meet.
All places are in metres of the land: east, north and up from the middle of the map.
"""
from functools import cached_property

import numpy as np

from ..classic.nif import unit
from ..classic.source import FRAME, M
from .rasters import lowest, scattered

CUBE = .25                                # metres
BODY = 7                                  # free cubes that somebody needs above the feet
RISE = .55                                # metres that a step may go up or down
LEVEL = .6                                # how much a face has to look up to carry somebody
DOTS, INTO = .17, .06                     # metres between two dots on a face, and from a dot to the cube before or behind the face
OFF_EDGE = .05                            # metres that dots stay away from the edge of a face, which lies between two cubes
SUNK = .24                                # metres that the foot of a thing may lie in the floor. A storey is thicker
AROUND = 12                               # cubes round a roof that are looked at as well
BUILT = 'masonry', 'ceiling'              # what people built. Under the open sky a roof is masonry like the walls
MARGIN = 2                                # empty columns round the map, so that no neighbour lies on its other side


def faces(mission, *kinds):
    """The surfaces of some kinds: points, normals, triangles, and whether they stop people."""
    for kind in kinds:
        for points, normals, order, _, _, solid in mission.meshes(kind):
            yield mission.spot(points) / M, np.asarray(normals, 'f8') @ FRAME.T, order, solid


def dotted(points, normals, order):
    """Dots all over some faces: the number of the face of each, where it is, and which way the face looks."""
    corners = points[order]
    middles, ways = corners.mean(1), unit(normals[order].mean(1))
    for which, dots in scattered(corners, DOTS):
        inward = middles[which][:, None] - dots
        far = np.maximum(np.linalg.norm(inward, axis=2, keepdims=True), 1e-9)
        dots = dots + inward * np.minimum(1, OFF_EDGE / far)
        each = dots.shape[1]
        yield np.repeat(which, each), dots.reshape(-1, 3), np.repeat(ways[which], each, axis=0)


def among(numbers, wanted):
    """Which of the wanted numbers are there. ``numbers`` are sorted."""
    if not len(numbers): return np.zeros(len(wanted), bool)
    return numbers[np.minimum(np.searchsorted(numbers, wanted), len(numbers) - 1)] == wanted


def once(*parts):
    """All numbers of some lists in order, each once. The library's own way takes minutes for numbers that lie as evenly as these."""
    numbers = np.sort(np.concatenate([np.zeros(0, 'i8'), *parts]), kind='stable')
    return numbers[np.append(True, numbers[1:] != numbers[:-1])[:len(numbers)]]


class Grid:
    """The cubes of a mission. Each has one number, and those of a column follow each other from the ground up."""

    def __init__(self, mission):
        points = [points for points, *_ in faces(mission, 'ground', *BUILT)]
        low, high = np.min([part.min(0) for part in points], 0), np.max([part.max(0) for part in points], 0)
        corner = mission.spot(mission.scenery['From']) / M            # everything in the original lies whole cubes from here
        self.low = corner + np.floor((low - corner) / CUBE - MARGIN) * CUBE
        self.wide, self.deep, self.high = (np.ceil((high - self.low) / CUBE).astype(int) + MARGIN + BODY).tolist()

    def cubes(self, places):
        """The numbers of the cubes in which places lie. Whatever is outside goes to an empty cube at the edge."""
        column, row, level = np.floor((places - self.low) / CUBE).astype('i8').T
        outside = (column < 0) | (column >= self.wide) | (row < 0) | (row >= self.deep) | (level < 0) | (level >= self.high)
        return np.where(outside, 0, (row * self.wide + column) * self.high + level)

    def middles(self, cubes):
        """The middle of each cube."""
        columns, level = np.divmod(cubes, self.high)
        row, column = np.divmod(columns, self.wide)
        return self.low + (np.column_stack((column, row, level)) + .5) * CUBE

    def bodies(self, cubes):
        """The same cubes as seen from the spots whose four columns they lie in."""
        return np.concatenate([cubes - columns * self.high for columns in self.square])

    @property
    def square(self):
        """From a spot to its four columns."""
        return 0, 1, self.wide, self.wide + 1

    def following(self, cubes, after):
        """The next of some sorted cubes above each given one in the same column, or -1."""
        if not len(cubes): return np.full(len(after), -1)
        place = np.searchsorted(cubes, after, 'right')
        found = cubes[np.minimum(place, len(cubes) - 1)]
        return np.where((place < len(cubes)) & (found // self.high == after // self.high), found, -1)


class Ways:
    """Which spots lie beside which. Asked for a spot, it answers those beside it."""

    def __init__(self, one, other, many):
        self.pairs = one, other
        start, self.ends = np.concatenate((one, other)), np.concatenate((other, one))
        order = np.argsort(start, kind='stable')
        self.ends = self.ends[order].tolist()
        self.first = np.searchsorted(start[order], np.arange(many + 1)).tolist()

    def __call__(self, spot): return self.ends[self.first[spot]:self.first[spot + 1]]


class Spots:
    """All spots near something built. Each has a number; the lists here are in the order of these numbers.

    ``cubes``: the cube under the feet. ``tops``: the first cube overhead that is not free, or the end of the column.
    ``covered``: whether something built hangs over it.
    ``floors``: every cube with a floor on it and how high that is, near a house or not, and ``earth`` those on which it is the bare ground.
    """

    def __init__(self, mission):
        self.grid = Grid(mission)
        self.floors = floors, heights = self._fill(mission)
        self._keep_near_roofs(floors, heights)
        self._join()

    def _fill(self, mission):
        """What is solid, what is built, and every cube with a floor on it."""
        grid, solid, built, floors, heights, earth = self.grid, [], [], [], [], []
        for kind in ('ground', *BUILT):
            for points, normals, order, hard in faces(mission, kind):
                for _, dots, ways in dotted(points, normals, order):
                    cubes = grid.cubes(dots - ways * INTO)
                    if kind in BUILT: built.append(once(cubes))
                    if not hard: continue
                    solid.append(once(cubes))
                    carries = ways[:, 2] > LEVEL
                    floors.append(cubes[carries])
                    heights.append(dots[carries, 2])
                    if kind == 'ground': earth.append(once(cubes[carries]))
        self.solid, self.built, self.earth = once(*solid), once(*built), once(*earth)
        return self._highest(np.concatenate(floors), np.concatenate(heights))

    @staticmethod
    def _highest(cubes, heights):
        """Each cube once, with the greatest of its heights."""
        order = np.lexsort((heights, cubes))
        cubes, heights = cubes[order], heights[order]
        last = np.append(cubes[1:] != cubes[:-1], True)[:len(cubes)]
        return cubes[last], heights[last]

    def _keep_near_roofs(self, floors, heights):
        """The spots themselves. Open country has none: nothing there can be a house or its street."""
        grid = self.grid
        board = np.zeros(grid.deep * grid.wide, 'i1')
        board[floors[grid.following(self.built, floors + BODY) >= 0] // grid.high] = -1
        near = lowest(board.reshape(grid.deep, grid.wide), AROUND).ravel() < 0
        here = lambda cubes: near[cubes // grid.high]
        cubes, heights = self._highest(grid.bodies(floors[here(floors)]), np.tile(heights[here(floors)], len(grid.square)))
        above = grid.following(once(grid.bodies(self.solid[here(self.solid)])), cubes)
        roof = grid.following(once(grid.bodies(self.built[here(self.built)])), cubes)
        fits = (above < 0) | (above - cubes > BODY)
        cubes, above, roof = cubes[fits], above[fits], roof[fits]
        self.cubes, self.heights, self.covered = cubes, heights[fits], roof >= 0
        self.columns = cubes // grid.high
        # A walk that runs off the part we kept may go on into open country.
        self.edge = np.zeros(len(cubes), bool)
        for step in (1, -1, grid.wide, -grid.wide):
            self.edge |= ~near[self.columns + step]
        sky = (self.columns + 1) * grid.high
        self.tops = np.minimum(np.where(above < 0, sky, above), np.where(roof < 0, sky, roof))

    def _join(self):
        """``air``: where a body could go if it could fly, over a counter or down from a gallery. ``walk``: where it can go on foot."""
        pairs = [self._beside(columns) for columns in (1, self.grid.wide)]
        one, other = (np.concatenate(side) for side in zip(*pairs))
        on_foot = np.abs(self.heights[one] - self.heights[other]) <= RISE
        self.air = Ways(one, other, len(self.cubes))
        self.walk = Ways(one[on_foot], other[on_foot], len(self.cubes))

    def _beside(self, columns):
        """All pairs of spots so many columns apart with room for a body from one to the other."""
        first, last = (np.searchsorted(self.columns, self.columns + columns, side) for side in ('left', 'right'))
        many = last - first
        one = np.repeat(np.arange(len(many)), many)
        other = np.arange(many.sum()) - np.repeat(np.cumsum(many) - many, many) + np.repeat(first, many)
        level, top = self.cubes - self.columns * self.grid.high, self.tops - self.columns * self.grid.high
        free = np.minimum(top[one], top[other]) - np.maximum(level[one], level[other]) > BODY
        return one[free], other[free]

    @cached_property
    def places(self):
        """Where the feet are."""
        row, column = np.divmod(self.columns, self.grid.wide)
        east, north = (self.grid.low[axis] + (side + 1) * CUBE for axis, side in enumerate((column, row)))
        return np.column_stack((east, north, self.heights))

    def nearest(self, place, far=3):
        """The spot closest to a place, if one is at most so many cubes away and the place lies between its floor and its ceiling."""
        grid = self.grid
        column, row = np.rint((np.asarray(place)[:2] - grid.low[:2]) / CUBE).astype(int) - 1
        level = (place[2] - grid.low[2]) / CUBE
        around = np.arange(-far, far + 1)
        columns = ((row + around)[:, None] * grid.wide + column + around).ravel()
        first, last = (np.searchsorted(self.columns, columns, side) for side in ('left', 'right'))
        near = np.concatenate([np.arange(low, high) for low, high in zip(first, last)])
        near = near[(self.heights[near] <= place[2] + SUNK) & (self.tops[near] - self.columns[near] * grid.high >= level - .5)]
        if not len(near): return None
        away = np.hypot(*(self.places[near, :2] - place[:2]).T)
        return int(near[np.lexsort((~self.covered[near], np.round(away, 3)))[0]])
