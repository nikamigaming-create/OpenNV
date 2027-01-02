"""Build a continuous horizon from the same eight surveys as FCHighway.esp."""
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
import argparse
import math

import numpy as np

from . import airfield, coastworks, distance, horizon, industry, pavement, rail, route_horizon, route_shop, seaway, tidewoods
from .atlas import CELL, Surface
from .highway import SELF, SPACING, WIDTH, WORLD, hardtop, join, layout, markers, river_level, verge
from .native_horizon import NativeAtlas
from .records import DATA, GAME, P


@dataclass(frozen=True)
class Road:
    key: str = WORLD
    number: int = 4  # The unmodified stone palette between desert and forest.
    seed: int = 77
    peak: int = 3350


def water_source(spans):
    """The Atlantic continues over the offshore floor beyond the playable strip."""
    coast = spans[-1].east // CELL
    rivers = {}
    for span in spans:
        for row in range(span.east // CELL, span.west // CELL):
            level = river_level(span.region, row - span.middle // CELL)
            if level is not None:
                rivers[row] = level

    def level_at(x, y):
        if y < coast:
            return seaway.SEA
        if -WIDTH <= x < WIDTH:
            return rivers.get(y)
        return None

    return level_at


def field():
    spans = list(layout())
    x0 = -WIDTH * CELL
    coast = seaway.Atlantic(spans[-1].east, WIDTH)
    y0 = coast.y0
    strip = airfield.Airfield(spans[0].west, WIDTH)
    shape = ((strip.north - y0) // SPACING + 3, -2 * x0 // SPACING + 3)
    h = np.zeros(shape, dtype=np.int16)
    rgb = np.zeros(shape + (3,), np.uint8)
    objects = route_shop.ids(SELF)
    structures = {objects[name]: make() for name, make in coastworks.RECIPES.items()}
    structures.update({objects[name]: make() for name, make in industry.RECIPES.items()})
    structures.update({objects[name]: tree for name, tree in tidewoods.TREES.items()})
    railway = rail.Horizon()
    trestle = objects['RailSpan']
    structures[trestle] = railway
    structures.update(route_horizon.structures(objects))
    far = list(coast.places(objects))
    cell_rows = {}
    written = np.zeros(shape[0], dtype=bool)
    count = coast.heights.shape[0] - 2
    h[1:count + 1, 1:-1] = coast.heights[1:-1, 1:-1]
    rgb[1:count + 1, 1:-1] = horizon.albedo(coast)[1:-1, 1:-1]
    written[1:count + 1] = True
    start = (strip.south - y0) // SPACING + 1
    h[start:-1, 1:-1] = strip.heights[1:-1, 1:-1]
    rgb[start:-1, 1:-1] = horizon.albedo(strip)[1:-1, 1:-1]
    written[start:-1] = True
    far.extend(strip.places())
    for i, s in enumerate(spans):
        t = Surface(s.region, through=True)
        join(t)
        far.extend(site.place(objects, s.middle) for site in t.industry)
        far.extend(railway.place(trestle, p, s.middle) for p in rail.spans(s.region))
        south = (-s.region.bound - t.y0) // SPACING + 1
        left = (x0 - t.x0) // SPACING + 1
        rows = 2 * s.region.bound // SPACING + 1
        start = (s.east - y0) // SPACING + 1
        source = np.s_[south:south + rows, left:left + shape[1] - 2]
        dest = np.s_[start:start + rows, 1:-1]
        for j in (0, rows - 1):
            if written[start + j] and not np.array_equal(h[dest][j], t.heights[source][j]):
                raise ValueError(f'Broken distant seam at {s.region.name}')
        h[dest] = t.heights[source]
        rgb[dest] = horizon.albedo(t)[source]
        written[start:start + rows] = True
        for pieces in (hardtop(t, i == len(spans) - 1), verge(t), markers(t, objects)):
            for base, x, y, z, turn, scale in pieces:
                base = pavement.placed(base, objects)
                if y == s.region.bound:
                    cell_rows[(base, x, y + s.middle)] = s.west // CELL - 1
                far.append((base, x, y + s.middle, z, turn, scale))
    atlas = NativeAtlas(GAME)
    structures.update((pavement.placed(base, objects), mesh) for base, mesh in atlas.meshes.items())
    missing = {item[0] for item in far} - structures.keys() - distance.catalog().keys()
    if missing:
        raise ValueError(f'Unrepresented through-road scenery: {sorted(missing)}')
    if not written[1:-1].all():
        raise ValueError('Distant road has missing height rows')
    surface = SimpleNamespace(r=Road(), heights=h, x0=x0, y0=y0, coast_north=coast.north)
    # Keep the fine grid around the carriageway through every split,
    # including the approaches where a tile straddles a route endpoint.
    def detail(level, x, y):
        if (y + level) * CELL < spans[-1].east - CELL or y * CELL > strip.north + CELL:
            return 0
        return -level if x == -level else level if x == 0 else 0
    surface.detail = detail
    surface.water_at = water_source(spans)
    surface.footing = lambda x, y: Surface.footing(surface, x, y)
    surface.atlas = atlas
    surface.structures = structures
    surface.cell_rows = cell_rows
    return surface, rgb, far


def tiles(south_rows, north_rows):
    # Adjacent children of one split parent must all exist. At flight
    # altitude the camera can see both sides of the entire parent tile.
    radius = 32
    # Open water exposes the last block well beyond the 32-cell mountain
    # margin. Carry the seabed and water to the next two complete parents.
    south = (math.ceil(south_rows / 16) + 4) * 16
    sea_limit = (math.ceil((seaway.ROWS - south_rows) / 16) + 2) * 16
    north = (math.ceil(north_rows / 16) + 2) * 16
    for level in (4, 8, 16):
        for y in range(-south, north, level):
            east = 2 * radius if y < sea_limit else radius
            for x in range(-radius, east, level):
                yield level, x, y


def build(folder):
    if folder.resolve() != DATA.resolve():
        raise ValueError('Set FC_ROAD_BUILD to the same isolated output as the destination')
    t, rgb, far = field()
    half = -t.y0 // CELL
    # The native tree spans a power-of-two square. Write only the strip the
    # road can see, with the next coarser ring extending beyond each end.
    edge = 1 << (half + 32 - 1).bit_length()
    conf = horizon.settings(t.r)
    conf.parent.mkdir(exist_ok=True, parents=True)
    conf.write_bytes(P('<3I4hI', 4, 16, edge * 2, -edge, -edge, edge - 1, edge - 1, 4))
    count = 0
    north = (t.y0 + (t.heights.shape[0] - 3) * SPACING) // CELL
    for level, x, y in tiles(half, north):
        args = (level, x, y)
        mesh, day, normal = horizon.filenames(t.r, *args)
        for path in (mesh, day, normal):
            path.parent.mkdir(exist_ok=True, parents=True)
        mesh.write_bytes(horizon.layer(t, *args))
        for path, image in zip((day, normal), horizon.images(t, rgb, *args), strict=True):
            horizon.dds(image, path.stem, path.parent)
        count += 1
    objects = distance.cook(SimpleNamespace(r=t.r, terrain=t, distant=far))
    print(f'{t.r.key} horizon {count} terrain tiles, {len(objects)} blocks, {len(far)} distant objects')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    build(parser.parse_args().folder)
