"""The ground beyond the loaded squares: its shape in as few triangles as it needs, and its paint out of the game's own pictures.

The game draws a far tile in one of three sizes, by how far away it is. Each size keeps to the real ground within a height
that is too small to see from where that size appears, so hills keep their outline and things stand on them.
"""
import functools
import math
from dataclasses import dataclass

import numpy as np
from PIL import Image

from ..classic.ground import ASPHALT, field, grain, smooth
from ..crosscountry import distant_water, horizon
from ..crosscountry.records import P
from ..crosscountry.signs import dds
from .survey import CELL, SIDE, STEP

Image.MAX_IMAGE_PIXELS = None


@dataclass(frozen=True)
class Size:
    squares: int                                # along a tile
    error: float                                # units that the middle of a side may lie off the ground, and no point lies twice as far off it
    widest: int                                 # units along the largest triangle
    picture: int                                # pixels along its picture
    beyond: int                                 # squares that it goes on past the edge of the land


# Large triangles would be torn down with the squares that the game hides under the real ground, so the nearest size has none.
SIZES = Size(4, 20, 1024, 512, 8), Size(8, 66, 4096, 512, 24), Size(16, 150, 16384, 256, 64)
SUNK = 8                                        # units that the nearest size lies under the real ground at the least
MARGIN = 20                                     # squares that the country has to go on past the edge of the land
SKIRT = 1600                                    # units that the rim of a tile hangs down, so that no crack shows between two sizes
REPEAT = 512                                    # units after which the picture of a material begins again
LARGER = 8                                      # how many times larger the second drawing of a material is
MOUNTAINS, FOOT = 2600, 7000                    # units: how high the country beyond the land rises, and over what width
CLIFFS = {f'landscape\\nv_rocks\\nvn_cliffcanyonl0{number}.nif' for number in (1, 2, 3)}
CLIFF_EVERY, CLIFF_STEEP = 4000, .3             # units between two cliffs on average, and how steep it is where they stand
CLIFF_DEEP, CLIFF_RISE, CLIFF_SUNK = 1600, 450, 200     # so far behind a cliff the mountain is so much higher, and the middle of the cliff lies so deep in it
SHORE = -860.                                   # units: the bed of the open sea


def relief(x, y, seed):
    """Peaks and hollows of wild country, near 1 in the middle, which never repeat."""
    return .55 + field(x / 9000, y / 9000, seed) * .7 + grain(x / 2300, y / 2300, seed + 2) * .22


def mountains(x, y, out, seed=5):
    """How high the country lies at a place beyond the land, ``out`` units past its edge, for a land that tells nothing else of it."""
    return MOUNTAINS * relief(x, y, seed) * (1 + .4 * np.clip(out / 46000, 0, 1))


class Country:
    """A land and what one sees round it, as one lattice."""

    def __init__(self, land, beyond=mountains):
        """``beyond`` answers how high the country lies past the edge, as ``mountains`` does."""
        self.land = land
        reach = max(-land.west, land.east, -land.south, land.north) + MARGIN
        self.edge = 1 << math.ceil(math.log2(reach))        # squares from the middle: the game lays its tiles in a power of two
        count = 2 * self.edge * SIDE + 1
        rows, self.out_y = self._inside(count, land.south, land.heights.shape[0])
        columns, self.out_x = self._inside(count, land.west, land.heights.shape[1])
        self.rows, self.columns = rows, columns
        self.heights = self._heights(beyond)

    def _inside(self, count, first, size):
        """The point of the land that each line of the country takes after: itself inside, its mirror image outside. And how far outside it is."""
        line = np.arange(count) - (self.edge + first) * SIDE
        away = np.maximum(np.maximum(-line, line - size + 1), 0)
        turn = 2 * (size - 1)
        mirrored = np.abs((line + size - 1) % turn - (size - 1))
        return mirrored, away

    def _heights(self, rising):
        land = self.land
        rows = np.clip(np.arange(len(self.rows)) - (self.edge + land.south) * SIDE, 0, land.heights.shape[0] - 1)
        columns = np.clip(np.arange(len(self.columns)) - (self.edge + land.west) * SIDE, 0, land.heights.shape[1] - 1)
        edge = land.heights[rows[:, None], columns]
        line = (np.arange(len(rows), dtype='f4') - self.edge * SIDE) * STEP
        out = np.hypot(self.out_x[None].astype('f4'), self.out_y[:, None].astype('f4')) * STEP
        beyond = rising(line[None], line[:, None], out)
        sea = self._open_sea(edge)
        beyond += (SHORE - beyond) * sea
        rise = smooth(0, FOOT, out)
        return edge + (beyond - edge) * rise

    def _open_sea(self, edge):
        """Where the land ends under water the sea goes on. A share, so that the coast ends in a slope and not in a wall."""
        if not self.land.water:
            return 0
        level = np.median(list(self.land.water.values()))
        small = Image.fromarray((edge[::SIDE, ::SIDE] < level - 20).astype('f4'))
        spread = np.asarray(small.resize((small.width // 2, small.height // 2), Image.Resampling.BOX).resize(edge.shape[::-1], Image.Resampling.BICUBIC))
        return smooth(.25, .75, spread)

    def at(self, column, row, squares):
        """Where a tile lies in the lattice, with its far rim."""
        x, y = (column + self.edge) * SIDE, (row + self.edge) * SIDE
        return np.s_[y:y + squares * SIDE + 1, x:x + squares * SIDE + 1]

    def water(self, column, row):
        """The level of the water in a square of the country."""
        land = self.land
        nearest = min(max(column, land.west), land.east - 1), min(max(row, land.south), land.north - 1)
        return land.water.get(nearest)

    def tiles(self):
        """Every tile as (size, column, row), always in whole families of four. With one missing the game also draws the coarse tile above them, through the near ground."""
        land = self.land
        for size in SIZES:
            family = 2 * size.squares if size is not SIZES[-1] else size.squares
            west, south = ((low - size.beyond) // family * family for low in (land.west, land.south))
            east, north = (-(-(high + size.beyond) // family) * family for high in (land.east, land.north))
            for row in range(max(south, -self.edge), min(north, self.edge), size.squares):
                for column in range(max(west, -self.edge), min(east, self.edge), size.squares):
                    yield size, column, row

    def crags(self, looks, seed=9):
        """Cliffs on the steep mountains beyond the land, in the way a survey tells of things. Nobody gets there, so they stand in the far files alone."""
        numbers = [number for number, (_, model) in looks.items() if model in CLIFFS]
        rng = np.random.default_rng(seed)
        count = int((2 * self.edge * CELL / CLIFF_EVERY) ** 2)
        x, y = rng.uniform(-self.edge * CELL, self.edge * CELL, (2, count))
        column, row = (np.rint(v / STEP).astype(int) + self.edge * SIDE for v in (x, y))
        out = np.hypot(self.out_x[column], self.out_y[row]) * STEP
        last = len(self.rows) - 1
        level = lambda east, north: self.heights[np.clip(row + north, 0, last), np.clip(column + east, 0, last)]
        slope_x, slope_y = (level(4, 0) - level(-4, 0)) / (8 * STEP), (level(0, 4) - level(0, -4)) / (8 * STEP)
        slope = np.hypot(slope_x, slope_y)
        # Only where the mountain goes on rising behind it: on a crest a cliff would stand against the sky like a slab.
        behind = level(*(np.rint(CLIFF_DEEP / STEP * lean / np.maximum(slope, 1e-6)).astype(int) for lean in (slope_x, slope_y))) - level(0, 0)
        for k in np.nonzero((out > 3000) & (out < 45000) & (slope > CLIFF_STEEP) & (behind > CLIFF_RISE))[0]:
            turn = math.atan2(slope_x[k], slope_y[k]) + rng.uniform(-.4, .4)       # its front looks down the slope
            yield int(rng.choice(numbers)), float(x[k]), float(y[k]), float(level(0, 0)[k]) - CLIFF_SUNK, (0., 0., turn), float(rng.uniform(.8, 1.3))

    def settings(self):
        """What the game reads first: the smallest and the largest tile, how far the whole goes, and its corners."""
        edge = self.edge
        return P('<3I4hI', SIZES[0].squares, SIZES[-1].squares, 2 * edge, -edge, -edge, edge - 1, edge - 1, SIZES[0].squares)


# ---- shape

def errors(heights):
    """How far off the ground is when a triangle has its longest side across a point, or any smaller triangle inside it.

    The triangles halve at the middle of their longest side, again and again. Halves of halves fit together without a crack.
    """
    side = len(heights) - 1
    found = np.zeros_like(heights)
    step = 1
    while step < side:
        whole = 2 * step
        ends = heights[::whole, ::whole]
        # The middles of the straight sides. Their halves meet at the middles of the smaller squares on either hand.
        level, upright = np.s_[::whole, step::whole], np.s_[step::whole, ::whole]
        inner = _middles(found, step) if step > 1 else None
        for line, a, b in ((level, ends[:, :-1], ends[:, 1:]), (upright, ends[:-1], ends[1:])):
            worst = np.abs(heights[line] - (a + b) / 2)
            if inner is not None:
                worst = np.maximum(worst, inner[line])
            found[line] = worst
        # The middles of the squares. Their slanting side runs one way or the other, like the fields of a draughtboard.
        middle = np.s_[step::whole, step::whole]
        row, column = np.indices((side // whole,) * 2)
        slant = np.where((row + column) % 2 == 0, ends[:-1, :-1] + ends[1:, 1:], ends[:-1, 1:] + ends[1:, :-1]) / 2
        worst = np.abs(heights[middle] - slant)
        for near in (found[:-1:whole, step::whole], found[whole::whole, step::whole], found[step::whole, :-1:whole], found[step::whole, whole::whole]):
            worst = np.maximum(worst, near)
        found[middle] = worst
        step = whole
    return found


def _middles(found, step):
    """For each point of the lattice the worst of the four middles of squares that lie half a step off it on the slant."""
    half = step // 2
    wide = np.pad(found, half)
    return np.maximum.reduce([wide[:-step, :-step], wide[:-step, step:], wide[step:, :-step], wide[step:, step:]])


def mesh(heights, allowed, widest):
    """Points (column, row) and triangles over a square lattice. ``widest``: steps along the largest side."""
    side = len(heights) - 1
    worst = errors(heights)
    step = side // 2
    while step * 2 > widest:
        worst[step::2 * step, ::2 * step] = worst[::2 * step, step::2 * step] = worst[step::2 * step, step::2 * step] = np.inf
        step //= 2
    # Two halves of the whole, each as the ends of its longest side and its corner, so that they look up.
    triangles = np.array([((side, side), (0, 0), (side, 0)), ((0, 0), (side, side), (0, side))])
    done = []
    while len(triangles):
        a, b, c = triangles[:, 0], triangles[:, 1], triangles[:, 2]
        middle = (a + b) // 2
        smallest = np.abs(a - b).max(1) == 1
        split = ~smallest & (worst[middle[:, 1], middle[:, 0]] > allowed)
        done.append(triangles[~split])
        a, b, c, middle = a[split], b[split], c[split], middle[split]
        triangles = np.concatenate((np.stack((c, a, middle), 1), np.stack((b, c, middle), 1)))
    corners = np.concatenate(done)
    flat = corners[..., 1] * (side + 1) + corners[..., 0]
    used, order = np.unique(flat, return_inverse=True)
    return np.stack((used % (side + 1), used // (side + 1)), 1), order.reshape(-1, 3)


def above(heights, points, triangles):
    """How far each triangle rises over the ground at its highest place."""
    corners = points[triangles]
    start = corners.min(1)
    shapes, which = np.unique((corners - start[:, None]).reshape(-1, 6), axis=0, return_inverse=True)
    found = np.zeros(len(triangles))
    for number, shape in enumerate(shapes.reshape(-1, 3, 2)):
        mine = np.nonzero(which.reshape(-1) == number)[0]
        a, b, c = shape
        row, column = np.mgrid[:shape[:, 1].max() + 1, :shape[:, 0].max() + 1]
        whole = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        of_b = ((column - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (row - a[1])) / whole
        of_c = ((b[0] - a[0]) * (row - a[1]) - (column - a[0]) * (b[1] - a[1])) / whole
        inside = (of_b >= 0) & (of_c >= 0) & (of_b + of_c <= 1)
        share = np.stack((1 - of_b - of_c, of_b, of_c))[:, inside]
        ends = heights[corners[mine][..., 1], corners[mine][..., 0]]
        real = heights[start[mine, 1, None] + row[inside], start[mine, 0, None] + column[inside]]
        found[mine] = (ends @ share - real).max(1)
    return found


def skirt(points, triangles, side):
    """A wall down from the rim. Answers which point hangs under which, and all triangles."""
    x, y = points.T
    south, east, north, west = (np.nonzero(on)[0] for on in (y == 0, x == side, y == side, x == 0))
    rim = np.concatenate((south[np.argsort(x[south])][:-1], east[np.argsort(y[east])][:-1], north[np.argsort(-x[north])][:-1], west[np.argsort(-y[west])][:-1]))
    low, after = len(points) + np.arange(len(rim)), np.roll(rim, -1)
    walls = np.concatenate((np.stack((rim, low, np.roll(low, -1)), 1), np.stack((rim, np.roll(low, -1), after), 1)))
    return rim, np.concatenate((triangles, walls))


def drawn(country, size, column, row):
    """The far ground of one tile as the game draws it: points in units from its corner, triangles, and where its skirt begins."""
    heights = country.heights[country.at(column, row, size.squares)].astype('f8')
    side = len(heights) - 1
    points, triangles = mesh(heights, size.error, size.widest // STEP)
    sink = np.zeros(len(points))
    if size is SIZES[0]:
        # It has to stay under the real ground next to it. Where a triangle rises over that, all its corners go down.
        sink += SUNK
        for corner in range(3):
            np.maximum.at(sink, triangles[:, corner], SUNK + above(heights, points, triangles))
    rim, triangles = skirt(points, triangles, side)
    first = len(points)
    points = np.concatenate((points, points[rim]))
    z = heights[points[:, 1], points[:, 0]] - np.concatenate((sink, sink[rim]))
    z[first:] -= SKIRT + 54 * size.squares
    return np.c_[points * float(STEP), z].astype('<f4'), triangles.astype('<u2'), first


# ---- paint

def _blend(count, pixels):
    """How much of each of ``count`` points along a line goes into each of the ``pixels`` along it."""
    wide = (count - 1) / pixels
    middle = (np.arange(pixels) + .5) * wide
    share = np.clip(1 - np.abs(np.arange(count)[None] - middle[:, None]) / max(1., wide), 0, None)
    return (share / share.sum(1, keepdims=True)).astype('f4')


class Paint:
    """The game's own pictures of the materials in a land, each in the sizes that its far ground needs."""

    def __init__(self, country, pictures):
        """``pictures``: for each material its picture and its relief, as open images."""
        land = country.land
        self.country, self.pictures = country, pictures
        slope_y, slope_x = np.gradient(land.heights, STEP)
        steep = np.hypot(slope_x, slope_y)
        steep = steep > np.quantile(steep, .95)
        self.rock = max(land.paint, key=lambda form: land.paint[form][steep].mean())    # what this land wears where it is steep
        self.soil = max(land.paint, key=lambda form: land.paint[form].mean())
        self.whole = functools.lru_cache(None)(self._whole)

    def _whole(self, form, size):
        """One material over a whole tile: red, green, blue, and how its relief leans east and north. It is the same in every tile.

        Half of it is the same picture several times larger. One size alone shows its squares from up here.
        """
        layers = np.zeros((size.picture, size.picture, 5), 'f4')
        for repeat in (REPEAT, REPEAT * LARGER):
            pixels = repeat * size.picture // (size.squares * CELL)
            colour, relief = (np.asarray(image.convert('RGB').resize((pixels, pixels), Image.Resampling.BOX), 'f4')[::-1] for image in self.pictures[form])
            one = np.concatenate((colour, (relief[..., :2] / 127.5 - 1) * (1, -1)), 2)
            layers += np.tile(one, (size.picture // pixels, size.picture // pixels, 1)) / 2
        return layers

    def tile(self, size, column, row):
        """The colours and the slopes of a tile as two pictures, turned the way the game reads them."""
        country, land = self.country, self.country.land
        at = country.at(column, row, size.squares)
        heights = country.heights[at]
        rows, columns = country.rows[at[0]], country.columns[at[1]]
        away = np.hypot(country.out_x[at[1]][None], country.out_y[at[0]][:, None]) * STEP
        slope_y, slope_x = np.gradient(heights, STEP)
        shares = self._shares(rows, columns, away, np.hypot(slope_x, slope_y))
        blend = _blend(len(heights), size.picture)
        layers = np.zeros((size.picture, size.picture, 5), 'f4')
        for form, share in shares.items():
            if share.any():
                layers += self.whole(form, size) * (blend @ share @ blend.T)[..., None]
        colour, lean = layers[..., :3], layers[..., 3:]
        tint = land.tint[rows[:, None], columns].astype('f4')
        colour *= np.stack([blend @ tint[..., i] @ blend.T for i in range(3)], 2) / 255
        up = np.stack((lean[..., 0] - blend @ slope_x @ blend.T, lean[..., 1] - blend @ slope_y @ blend.T, np.ones(lean.shape[:2])), 2)
        up /= np.linalg.norm(up, axis=2, keepdims=True)
        # The pictures begin in the south-east corner.
        return Image.fromarray(np.clip(colour, 0, 255).astype('u1')[:, ::-1]), Image.fromarray(np.rint(up * 127 + 128).astype('u1')[:, ::-1])

    def _shares(self, rows, columns, away, slope):
        """How much of each material shows. Past the edge no road goes on, and the mountains wear rock where they are steep."""
        land = self.country.land
        shares = {form: paint[rows[:, None], columns].astype('f4') / 255 for form, paint in land.paint.items()}
        if not away.any():
            return shares
        outside = smooth(0, 900, away)
        bare = smooth(.35, .75, slope) * outside
        for form in list(shares):
            shares[form] *= 1 - bare
        if ASPHALT in shares:
            tar = shares[ASPHALT] * outside
            shares[ASPHALT] -= tar
            shares[self.soil] += tar
        shares[self.rock] += bare
        return shares


# ---- file

SHAPE, LEVELS = 'NiTriShapeData', 'NiAdditionalGeometryData'


@functools.lru_cache(None)
def frame(length, water):
    """The game's own layout of a far tile round a single triangle: its bytes before, between and after the parts that differ in length."""
    document, root = horizon.nodes()
    horizon.shape_for(document, root, np.array(((0, 0), (1, 0), (0, 1)), '<f4'), [(0, 1, 2)], [horizon.DATA / (mark * length) for mark in 'ab'])
    sheets = distant_water.sheets(water)
    for sheet in sheets:
        sheet.attach(root)
    raw = horizon.write(document)
    for sheet in sheets:
        raw = sheet.segments(raw)
    raw = bytes(raw)
    sizes, kinds = list(document.header.block_size), [type(block).__name__ for block in document.blocks]
    shape, levels = kinds.index(SHAPE), kinds.index(LEVELS)
    table = raw.index(P(f'<{len(sizes)}I', *sizes))
    first = raw.index(P('<f', -333371.)) - 9
    last = first + sum(sizes[shape:levels])
    one = np.zeros((3, 3))
    if sizes[shape] != len(shape_block(one, one[:, :2], one[:1], (0, 0, 0, 0), levels)) or sizes[levels] != len(levels_block(one[0])):
        raise ValueError('The frame of a far tile has another layout')
    return raw[:first], raw[first + sizes[shape]:last], raw[last + sizes[levels]:], levels, table + 4 * shape, table + 4 * levels


def shape_block(points, uv, triangles, ball, link):
    count = len(points)
    return b''.join((P('<iHBBB', 0, count, 0, 0, 1), points.astype('<f4').tobytes(), P('<HB', 1, 0), P('<4f', *ball), b'\0', uv.astype('<f4').tobytes(),
                     P('<HiHIB', 0, link, len(triangles), 3 * len(triangles), 1), triangles.astype('<u2').tobytes(), bytes(2)))


def levels_block(z):
    """The height of each point once more, from which the game slides one size into the next."""
    size = 4 * len(z)
    return P('<HI4IIIBIBIIIII', len(z), 1, 1, 4, size, 4, 0, 0, 2, 1, 1, size, 1, 0, 1, 4) + z.astype('<f4').tobytes()


def encode(country, size, column, row, pictures):
    """The file of one tile."""
    points, triangles, _ = drawn(country, size, column, row)
    if max(len(points), len(triangles)) >= 1 << 16:
        raise ValueError(f'{len(triangles)} triangles are too many for a far tile')
    water = tuple(tuple(country.water(column + i, row + j) for j in range(size.squares)) for i in range(size.squares))
    wet = [level for line in water for level in line if level is not None]
    water = water if wet else ()
    before, between, after, link, shape_size, levels_size = frame(len(pictures[0]), water)
    span, x, y = size.squares * CELL, column * CELL, row * CELL
    low, high = min([points[:, 2].min(), *wet]), max([points[:, 2].max(), *wet])
    middle, half = (high + low) / 2, (high - low) / 2
    wide = span / 2 + (distant_water.APRON if wet and size is SIZES[0] else 0)
    uv = np.stack((1 - points[:, 0] / span, points[:, 1] / span), 1)
    shape = shape_block(points, uv, triangles, (span / 2, span / 2, middle, math.hypot(span / 2, span / 2, half) + 3), link)
    levels = levels_block(points[:, 2])
    before = bytearray(before)
    before[shape_size:shape_size + 4], before[levels_size:levels_size + 4] = P('<I', len(shape)), P('<I', len(levels))
    raw = bytearray(b''.join((before, shape, between, levels, after)))
    for mark, value in ((P('<2f', -333331., -333332.), P('<2f', x, y)),
                        (P('<3f', -333341., -333342., -333343.), P('<3f', x + span / 2, y + span / 2, middle)),
                        (P('<3f', 333351., 333352., 333353.), P('<3f', wide, wide, half + 4)),
                        (b'a' * len(pictures[0]), pictures[0]), (b'b' * len(pictures[1]), pictures[1]),
                        (P('<3f', *distant_water.ORIGIN), P('<3f', x, y, 0))):
        raw = raw.replace(mark, value)
    return bytes(raw)


def write(country, paint, data):
    """All far ground of a land, as files in ``data``. Answers how many tiles there are."""
    key = country.land.key
    settings = data / 'LODSettings' / f'{key}.DLODSettings'
    settings.parent.mkdir(parents=True, exist_ok=True)
    settings.write_bytes(country.settings())
    shapes, looks = (data / kind / 'landscape/lod' / key for kind in ('meshes', 'textures'))
    for folder in (shapes, looks / 'Diffuse', looks / 'Normals'):
        folder.mkdir(parents=True, exist_ok=True)
    count = 0
    for size, column, row in country.tiles():
        name = f'{key}.Level{size.squares}.X{column}.Y{row}'
        title = f'{key}.n.Level{size.squares}.X{column}.Y{row}'
        pictures = [f'textures\\landscape\\lod\\{key}\\{kind}\\{title}.dds'.encode() for kind in ('Diffuse', 'Normals')]
        raw = encode(country, size, column, row, pictures)
        (shapes / f'{name}.nif').write_bytes(raw)
        for image, kind in zip(paint.tile(size, column, row), ('Diffuse', 'Normals')):
            dds(image, title, looks / kind)
        count += 1
    return count
