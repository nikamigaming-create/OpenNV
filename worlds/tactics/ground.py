"""The ground of a mission as New Vegas terrain, and the made-up country round it.

Inside the original map every height, material and colour is the map's own. Outside, the edge of the map runs on:
its roads and its soil go straight out and fade, and hills close the valley long before the last square of land.
"""
import numpy as np

from ..classic import ground as classic
from ..classic.ground import CELL, field, smooth
from ..classic.source import M, PX
from ..crosscountry.records import P, sub
from .rasters import blur, distance, lowest, nearest
from .stuffs import BRIGHTEST, GAMMA, held_back

FINE = 2                                  # squares to a metre of the board on which the original ground is gathered
STEP = 128                                # units between two points of New Vegas terrain
CELLS = 8                                 # squares of land from the middle to each side
SLAB = .06                                # metres that the land stays below a floor somebody laid
VALLEY, RIDGE, WALL = 34, 150, 270        # metres beyond the map where hills begin, where they are high, where nobody climbs on
POND, SHORE = .9, .12                      # metres of water in a pond, and how far it stands below its shore
NEAR_ROCK = 8                             # metres within which a hole in the ground belongs to a wall of rock
SOIL, TRACK = 'dirt', 'sand'              # what lies everywhere, and what the tracks are made of
ROAD_ENDS = 150                           # metres beyond the map after which a road is lost
LANE, SIDES = 4, 2.2                      # metres beside a road that stay level, and how much longer than high the slopes beyond are
WANDER = 38                               # metres by which a road, or a strip of soil, may leave its straight line out there


class Board:
    """The original ground from above. Empty squares take after the nearest full one."""

    def __init__(self, mission):
        low, high = [], []
        rows = [(mission.spot(points) / M, normals, colours, stuffs) for points, normals, _, colours, stuffs, _ in mission.meshes('ground')]
        for points, *_ in rows: low.append(points.min(0)); high.append(points.max(0))
        self.low, self.high = np.min(low, 0)[:2], np.max(high, 0)[:2]
        self.shape = tuple(np.ceil((self.high - self.low) * FINE).astype(int)[::-1] + 1)
        flat = [(points[up], colours[up], stuffs[up]) for points, normals, colours, stuffs in rows for up in [normals[:, 1] > .3]]
        points, colours, stuffs = (np.concatenate(part) for part in zip(*flat))
        self.height = self.gathered(points, points[:, 2])
        self.colour = np.dstack([self.gathered(points, colours[:, i]) for i in range(3)])
        self.stuffs = np.dstack([self.gathered(points, stuffs[:, i]) for i in range(stuffs.shape[1])])
        self.floor = self.floors(mission)
        self.gorge = self._gorge(mission)
        self._pond(mission)

    def _gorge(self, mission):
        """Where the original lays no ground and rock goes down, the land goes down as far as the rock does."""
        low, high = mission.tiles('RockWALLS')
        rock, laid = np.zeros(self.shape, bool), np.zeros(self.shape, bool)
        if not len(low) or low[:, 1].min() > mission.middle[1] - 1: return rock
        rock[self.square(mission.spot((low + high) / 2) / M)] = True
        first, last = mission.tiles('')
        ground = (first[:, 1] < mission.middle[1]) & (last[:, 1] >= mission.middle[1] - .25)
        rows, columns = (np.sort(corner, axis=0) for corner in zip(*(self.square(mission.spot(side[ground]) / M) for side in (first, last))))
        for top, bottom, left, right in zip(*rows, *columns): laid[top:bottom + 1, left:right + 1] = True
        hole = ~laid & (distance(rock) < NEAR_ROCK * FINE)
        self.height[hole] = low[:, 1].min() - mission.middle[1]
        return hole

    def _pond(self, mission):
        """A bed under the water of the original. The water itself is placed later."""
        for low, high in zip(*mission.tiles('Water')):
            corners = np.array([low, high])
            rows, columns = self.square(mission.spot(corners) / M)
            self.height[slice(*sorted(rows)), slice(*sorted(columns))] = -POND

    def square(self, places):
        """Row and column of the board."""
        at = np.rint((np.asarray(places)[..., :2] - self.low) * FINE).astype(int)
        return np.clip(at[..., 1], 0, self.shape[0] - 1), np.clip(at[..., 0], 0, self.shape[1] - 1)

    def gathered(self, points, values):
        total, many = np.zeros(self.shape), np.zeros(self.shape)
        at = self.square(points)
        np.add.at(total, at, values)
        np.add.at(many, at, 1)
        return (total / np.maximum(many, 1))[nearest(many > 0)]

    def floors(self, mission):
        """How high the lowest laid floor is in each square, or infinity where there is none."""
        found = np.full(self.shape, np.inf)
        for points, normals, order, *_ in mission.meshes('masonry', 'ceiling'):
            level = np.all(normals[order][:, :, 1] > .9, axis=1)
            if not level.any(): continue
            corners = mission.spot(points)[order[level]] / M
            corners = corners[(corners[:, :, 2] < .6).all(1)]
            for share in ((1, 0, 0), (0, 1, 0), (0, 0, 1), (.5, .5, 0), (0, .5, .5), (.5, 0, .5), (1 / 3, 1 / 3, 1 / 3)):
                middle = np.einsum('i,nij->nj', share, corners)
                np.minimum.at(found, self.square(middle), middle[:, 2])
        return found


class Land:
    """What the planting of the older lands asks of a map."""

    def __init__(self): self.width = self.height = 2 * CELLS * CELL / PX

    def map(self, x, y): return x / PX + self.width / 2, self.height / 2 - y / PX


class Ground(classic.Ground):
    """The terrain, one row wider than its cells on every side, as the writer of the older lands wants it."""

    def __init__(self, mission, key, forms, tone=(1, 1, 1)):
        """``forms``: the ground materials in the order of the document, as records. ``tone``: the tint of this country."""
        self.key, self.land, self.hx, self.hy = key, Land(), CELLS, CELLS
        self.tone, self.away = np.array(tone), mission.number * 500      # each mission has hills of its own
        self.x0 = self.y0 = -CELLS * CELL
        self.x = self.y = self.x0 + (np.arange(2 * CELLS * 32 + 3) - 1.) * STEP
        X, Y = np.meshgrid(self.x, self.y)
        self.board = board = Board(mission)
        straight = np.maximum(np.maximum(board.low[0] - X / M, X / M - board.high[0]), np.maximum(board.low[1] - Y / M, Y / M - board.high[1]))
        bend = smooth(8, 130, straight) * WANDER * 2
        X_, Y_ = (axis / M + bend * (field(X / M / 80 + self.away, Y / M / 80, seed) - .5) * 2 for axis, seed in ((X, 21), (Y, 22)))
        inside = np.dstack((np.clip(X_, *(board.low[0], board.high[0])), np.clip(Y_, *(board.low[1], board.high[1]))))
        rows = board.square(inside)
        out = np.hypot(*(axis - np.clip(axis, low, high) for axis, low, high in zip((X / M, Y / M), board.low, board.high)))
        self.town = np.where(out > 0, out, -1.)
        soft = lambda values: blur(values, FINE * .6)
        paved = [i for i, name in enumerate(mission.scenery['Ground']) if name in ('asphalt', 'pavement', 'pale_concrete', 'herringbone')]
        way = [*paved, mission.scenery['Ground'].index(TRACK)]
        self.heights = np.rint((self._country(X, Y, out, (soft(board.stuffs[..., way].sum(-1))[rows] > .5) & (out < ROAD_ENDS)) + self._original(mission, rows, out)) * M / 8).astype('i4')
        self._climb()
        gy, gx = np.gradient(self.heights * 8., STEP)
        up = 1 / np.sqrt(gx * gx + gy * gy + 1)
        self.normals = np.rint(np.stack((-gx * up, -gy * up, up), 2)[1:-1, 1:-1] * 127).astype('i1')
        self._cover(mission, X, Y, out, rows, up, soft, forms)
        street = soft(board.stuffs[..., paved].sum(-1))[rows] > .5
        self.road = np.minimum(distance(street & (out < ROAD_ENDS)) * STEP / M, 60)

    def _original(self, mission, rows, out):
        """The map's own heights in metres. Under a floor the land gives way, so that it never comes through."""
        board = self.board
        floors = board.floor
        under = np.minimum(board.height, floors - SLAB)
        lowered = np.where(np.isfinite(floors), under, np.inf)
        lowered = lowest(lowered, int(STEP / M * FINE / 2) + 1)
        height = np.minimum(blur(board.height, FINE * .5), lowered)
        self.under = np.isfinite(lowest(floors, 1))
        return height[rows] * smooth(40, 0, out)

    def _country(self, X, Y, out, way):
        """Hills outside the map. They stand back from a road for as long as it lasts, the farther the higher they are."""
        x, y = X / M + self.away * 100, Y / M
        rolling = (field(x / 21, y / 21, 5) - .5) * 1.6 * smooth(4, 40, out)
        foot = 46 * (field(x / 55, y / 55, 17) - .5)
        hills = smooth(VALLEY + foot, RIDGE + foot, out) * (24 + 34 * field(x / 95, y / 95, 3))
        beside = blur(np.minimum(distance(way) * STEP / M, 200), 2)
        hills *= .06 + .94 * smooth(LANE, LANE + SIDES * np.maximum(hills, 1), beside)
        wall = WALL + 70 * (field(x / 60, y / 60, 9) - .5)
        return rolling + hills + smooth(wall, wall + 75, out) * (50 + 60 * field(x / 120, y / 120, 13))

    def _cover(self, mission, X, Y, out, rows, up, soft, forms):
        """Materials and colours: the map's own inside, soil, scrub and rock farther out."""
        names = mission.scenery['Ground']
        x, y = X / M + self.away * 100, Y / M
        patches, fine = field(x * .021, y * .021, 11), field(x * .17, y * .17, 12)
        shares = np.dstack([soft(self.board.stuffs[..., i])[rows] for i in range(len(names))])
        far = smooth(ROAD_ENDS * .25, ROAD_ENDS, out + (fine - .5) * 60)
        far = np.maximum(far, smooth(.1, .4, 1 - up) * (blur(self.board.gorge * 1., FINE)[rows] > .05))
        wild = np.zeros_like(shares)
        rock = smooth(.09, .2, 1 - up + (fine - .5) * .12)
        scrub = smooth(.46, .6, patches + (fine - .5) * .35) * (1 - rock)
        wild[..., names.index('rock')], wild[..., names.index('grassy')] = rock, scrub
        wild[..., names.index(SOIL)] = 1 - rock - scrub
        shares += (wild - shares) * far[..., None]
        soil = np.median(self.board.colour[self.board.stuffs[..., names.index(SOIL)] > .8], axis=0)
        plain = np.einsum('yxn,nc->yxc', wild, [soil * {'rock': (.8, .78, .76), 'grassy': (.72, .8, .62)}.get(name, 1) for name in names])
        plain = plain * (.86 + .28 * patches + .16 * (fine - .5))[..., None]
        light = np.dstack([soft(self.board.colour[..., i])[rows] for i in range(3)])
        light += (plain - light) * far[..., None]
        self.color = np.clip((np.clip(held_back(light * self.tone) / BRIGHTEST, 0, 1) ** (1 / GAMMA)) * 255, 12, 255).astype('u1')
        self.base = forms[names.index(SOIL)]
        self.layers = [(form, share) for form, share in ((form, shares[..., i]) for i, form in enumerate(forms)) if form != self.base and share.max() > .03]

    def wet(self, x, y):
        """No square is flooded: a gorge may be deeper than the sea. Ponds bring water of their own."""
        return False

    def surface(self, x, y):
        """What one walks on: the land, or a floor or a bridge above it."""
        rows = self.board.square(np.stack((np.asarray(x), np.asarray(y)), -1) / M)
        floor = -lowest(-np.where(np.isfinite(self.board.floor), self.board.floor, -np.inf), 1)[rows] * M
        return np.maximum(self.z(x, y), floor)

    def cell(self, x, y):
        """The record of one square, as the older lands write it, on the soil of this map."""
        raw = super().cell(x, y)
        return raw.replace(sub('BTXT', P('<I', classic.DIRT))[6:], P('<I', self.base))

    def albedo(self): return np.clip(self.color.astype('f4') * BRIGHTEST ** (1 / GAMMA) * .82, 8, 235).astype('u1')

    def drop(self, places):
        """How far each place, in game units, has to move up or down because the terrain is coarser than the original."""
        places = np.atleast_2d(places)
        rows = self.board.square(places / M)
        original = self.board.height[rows] * M
        off = self.z(places[:, 0], places[:, 1]) - original
        loose = (np.abs(places[:, 2] - original) < .2 * M) & (np.abs(off) < .4 * M) & ~self.under[rows]
        return np.where(loose, off, 0)
