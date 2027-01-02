"""Where people can walk: every square of open ground that no wall and no thing stands on."""
from types import SimpleNamespace

import numpy as np

from ..classic.paths import SIDE, STEP, Paths
from ..classic.source import M
from ..classic.ground import CELL
from .rasters import dots

REACH = 14 * M                            # how far beyond the edge of the map people may still walk
KNEE, HEAD = 28, 112                      # units above the ground between which something is in the way


def solid_points(models, places, apart):
    """Points all over what stops people, for each model that stands somewhere. ``places``: name, spot, yaw and scale."""
    shapes = {}
    for name, spot, yaw, scale in places:
        solid = models[name][1]
        if solid is None: continue
        if name not in shapes: shapes[name] = list(dots(solid[0][solid[1]].astype('f8'), apart))
        turn = np.radians(yaw)
        turned = np.array([[np.cos(turn), -np.sin(turn), 0], [np.sin(turn), np.cos(turn), 0], [0, 0, 1]]) * scale
        for points in shapes[name]: yield points @ turned + spot


class Walk(Paths):
    """The paths of one mission in the open. ``open`` answers whether a square lets somebody through. Houses have paths of their own."""

    def __init__(self, first, world, ground, cells, standing):
        super().__init__(first, world, SimpleNamespace(cells=ground.cells, z=ground.surface), cells)
        self.half = int(np.ceil((ground.board.high.max() * M + REACH) / CELL)) * SIDE
        across = np.arange(-self.half, self.half) * float(STEP) + STEP / 2
        self.land = ground.surface(*np.meshgrid(across, across))
        edge = ground.board
        near = [(across > edge.low[axis] * M - REACH) & (across < edge.high[axis] * M + REACH) for axis in (0, 1)]
        free = near[1][:, None] & near[0][None]
        steep = np.hypot(*np.gradient(self.land, STEP)) > 1
        free &= ~steep & ~self._taken(standing)
        two = free[:-1, :-1] & free[1:, :-1] & free[:-1, 1:] & free[1:, 1:]
        self.open = np.zeros_like(free)
        for down in (0, 1):
            for right in (0, 1): self.open[down:down + two.shape[0], right:right + two.shape[1]] |= two
        for y in range(-self.half // SIDE, self.half // SIDE):
            for x in range(-self.half // SIDE, self.half // SIDE):
                sheet = self.open[y * SIDE + self.half:(y + 1) * SIDE + self.half, x * SIDE + self.half:(x + 1) * SIDE + self.half]
                if sheet.any(): self.free[x, y] = sheet.copy()

    def _taken(self, standing):
        taken = np.zeros_like(self.land, bool)
        outside = [place for place, home in zip(standing.places, standing.owners) if home is None]
        for points in solid_points(standing.models, outside, STEP * .6):
            row, column = self.square(points)
            above = points[:, 2] - self.land[row, column]
            inside = (above > KNEE) & (above < HEAD)
            taken[row[inside], column[inside]] = True
        floors = standing.homes.plan()
        row, column = self.square(floors)
        level = np.abs(floors[:, 2] - self.land[row, column]) < HEAD
        taken[row[level], column[level]] = True
        return taken

    def reaches(self, spot, far=4):
        """Whether somebody who walks in the open comes within so many squares of a spot, at its height."""
        row, column = self.square(spot)
        around = np.s_[max(0, row - far):row + far + 1, max(0, column - far):column + far + 1]
        return bool((self.open[around] & (np.abs(self.land[around] - spot[2]) < HEAD / 2)).any())

    def square(self, places):
        at = np.clip(np.floor(np.asarray(places)[..., :2] / STEP).astype(int) + self.half, 0, 2 * self.half - 1)
        return at[..., 1], at[..., 0]

    def facing(self, spot, heading, far=10 * M):
        """The heading nearest to the wished one in which nothing stands in front of the eyes for some way."""
        away = np.arange(STEP, far, STEP / 2)[:, None]
        def seen(way):
            fan = np.radians(way + np.arange(-20, 21, 5))
            row, column = self.square(np.stack((spot[0] + away * np.sin(fan), spot[1] + away * np.cos(fan)), -1))
            return self.open[row, column].mean()
        ways = [(heading + turn * side) % 360 for turn in range(0, 181, 15) for side in (1, -1)]
        return next((way for way in ways if seen(way) > .86), max(ways, key=seen))

    def clear(self, spot, around=4):
        """The nearest place to a spot with open ground all round it."""
        roomy = np.min([np.roll(self.open, (down, right), (0, 1)) for down in range(-around, around + 1) for right in range(-around, around + 1)], axis=0)
        rows, columns = np.nonzero(roomy)
        x, y = ((axis - self.half + .5) * STEP for axis in (columns, rows))
        best = np.argmin(np.hypot(x - spot[0], y - spot[1]))
        return float(x[best]), float(y[best]), float(self.land[rows[best], columns[best]])
