"""Check fixed reference coverage and native level-four segment ownership."""
from collections import Counter
import math
import mmap
from pathlib import Path
import struct
import sys
from types import SimpleNamespace

from worlds import plugin_records as plugin
from worlds.crosscountry import distance, highway_lod, highway, horizon
from worlds.tests.check_highway import require
from worlds.tests import road_clearance


def identity(base, x, y, z):
    # TES4 stores the transform as float32. Compare the stored values,
    # including ground height. A coordinate rounded to metres masks gaps.
    return struct.pack('<Ifff', base, x, y, z)


def placements(path):
    cells = {}
    fixed = Counter()
    with path.open('rb') as file, mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as raw:
        for tag, fid, flags, pos, size, parents in plugin.records(raw, tops=(b'WRLD',)):
            if tag not in (b'CELL', b'REFR') or flags & 0x400:
                continue
            fields = dict(plugin.fields(plugin.body(raw, flags, pos, size)))
            if tag == b'CELL':
                cells[fid] = struct.unpack_from('<ii', fields[b'XCLC'])
            else:
                xy = cells[int.from_bytes(parents[-1][1], 'little')]
                base = int.from_bytes(fields[b'NAME'], 'little')
                fixed[xy, identity(base, *struct.unpack_from('<fff', fields[b'DATA']))] += 1
    return fixed


def check_shore(terrain, far):
    """Check emitted terrain, including every offshore ring and the river crossings."""
    south = -terrain.y0 // highway.CELL
    north = (terrain.y0 + (terrain.heights.shape[0] - 3) * highway.SPACING) // highway.CELL
    expected = set()
    sheets = Counter()
    for level, x, y in highway_lod.tiles(south, north):
        paths = [far / path.relative_to(horizon.DATA)
                 for path in horizon.filenames(terrain.r, level, x, y)]
        mesh = paths[0]
        expected.add(mesh)
        require(all(path.is_file() for path in paths), f'Missing terrain file at {mesh.name}')
        if horizon.distant_water.table(terrain, level, x, y):
            require(mesh.read_bytes() == horizon.layer(terrain, level, x, y),
                    f'Stale or damaged water geometry at {mesh.name}')
            sheets[level] += 1
    require(set(sheets) == {4, 8, 16}, 'Incomplete water levels')
    directory = next(iter(expected)).parent
    require(set(directory.glob(terrain.r.key + '.Level*.nif')) == expected, 'Unexpected distant terrain tiles')
    print(f'{len(expected)} terrain tiles, matched water tiles by level {dict(sheets)}')


def check(near, far):
    fixed = placements(near / highway.PLUGIN)
    terrain, _, models = highway_lod.field()
    check_shore(terrain, far)
    road_clearance.verify_bridges(models)
    road_clearance.verify_layers(terrain, near)
    scene = SimpleNamespace(r=terrain.r, terrain=terrain, distant=models)
    blocks = distance.sections(scene)
    require(bool(fixed) and bool(blocks), 'No through-road objects')
    below = Counter()
    (_, (_, _, _, segments, _, _)) = distance.shell(terrain.r)
    folder = far / 'meshes/landscape/lod' / terrain.r.key / 'blocks'
    expected = set()
    total = 0
    for (x, y), lists in blocks.items():
        path = folder / distance.destination(terrain.r, x, y).name
        expected.add(path.name)
        raw = path.read_bytes()
        drawing = distance.Drawing(terrain)
        parts = []
        for index, group in enumerate(lists):
            xy = x + index // 4, y + index % 4
            start = len(drawing.t)
            for model in group:
                below[xy, identity(*model[:4])] += 1
                previous = len(drawing.t)
                drawing.sketch(*model)
                require(len(drawing.t) > previous, f'Empty silhouette for {model[0]:08X} in {xy}')
            part = len(drawing.t) - start
            actual = struct.unpack_from('<BII', raw, segments + 9 * index)
            require(actual == (0, 3 * start, part), f'Wrong segment in {path.name}, cell {xy}')
            parts.append(part)
        origin = x * highway.CELL, y * highway.CELL, 0
        require(all(math.isfinite(a) for vertex in drawing.v for a in vertex), f'Nonfinite mesh {path.name}')
        require(raw == distance.encode(terrain.r, origin, drawing.v, drawing.uv, drawing.t, parts,
                                       shading=drawing.shading),
                f'Stale or mismatched distance mesh {path.name}')
        total += sum(parts)
    require({p.name for p in folder.glob(terrain.r.key + '.Level4.*.nif')} == expected,
            'Stale level-four block outside the current route')
    if fixed != below:
        raise ValueError(f'Missing {(fixed-below).total()} fixed objects, extra {(below-fixed).total()}, '
                         f'first mismatches {(fixed-below).most_common(2)} {(below-fixed).most_common(2)}')
    checked = 0
    for base, detail, count, hits, low, high, point in road_clearance.gaps(terrain, models, near):
        require(count > 0 and not hits and 0 < low <= high <= 3.,
                f'Paving {base:08X} {detail}, {hits}/{count} contacts, {low:.3f}..{high:.3f} near {point}')
        checked += count
    require(checked > 0, 'No surveyed paving')
    matched = road_clearance.verify_detail(terrain, far)
    require(matched > 0, 'No distant terrain vertices under the highway')
    print(f'{matched} terrain and morph samples match LAND')
    print(f'{checked} near/far pavement samples above one terrain grade')
    print(f'{fixed.total()} fixed placements in their owning cells, {len(blocks)} blocks, {total} triangles')


if __name__ == '__main__':
    check(Path(sys.argv[1]), Path(sys.argv[2]))
