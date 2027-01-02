"""New Vegas object LOD. The game draws only the first shape of a file and switches only its table of sixteen cells, so a file holds one shape."""
from collections import Counter, defaultdict
from struct import pack

import numpy as np
from PIL import Image

from worlds.classic.nif import tangents, unit
from . import meld, nv
from .block import CELL

LIMIT = 65535                                   # triangles, and corners: the game counts both with sixteen bits
FLAT = 8.                                       # the ground may move by so many units, however heavy the file is
GENTLEST, HARSHEST, HALVINGS = 1., 32., 7       # how many times as coarse as its distance allows a file may get, and how finely that is found
TILE, PATCH = 128, 16
ACROSS = meld.SHEET // TILE
SWATCHES = 16 ** 3                              # four bits each of red, green and blue
ROOM = ACROSS ** 2 - SWATCHES * PATCH ** 2 // TILE ** 2


def settings(cells):
    """The same square as crosscountry/horizon.py, doubled until it covers the city."""
    half = 32
    while any(min(at) < -half or max(at) >= half for at in cells):
        half *= 2
    return pack('<3I4hI', 4, 16, 2 * half, -half, -half, half - 1, half - 1, 4)


def textures(world):
    return [f'textures\\landscape\\lod\\{world}\\blocks\\{world}.Buildings{s}.dds' for s in ('', '_n')]


def sheet(world, slots, wanted):
    from . import bake
    entries = [(entry, i % ACROSS, i // ACROSS, wanted[entry[0]], wanted.get(entry[1])) for entry, i in slots.items()]
    day, bump = meld.pixels(entries, TILE)
    colours = np.arange(SWATCHES)[:, None] // (256, 16, 1) % 16 * 17
    patches = colours.astype('u1').reshape(-1, meld.SHEET // PATCH, 3).repeat(PATCH, 0).repeat(PATCH, 1)
    day[-len(patches):, :, :3] = patches
    day[-len(patches):, :, 3] = 255
    return {name: bake.levels(Image.fromarray(image), 'DXT5') for name, image in zip(textures(world), (day, bump))}


def plain(row, tone):
    """Give each face one swatch. Sharing a corner between colours would draw a stripe across the sheet."""
    v, n, _, c, t = row
    rgb = np.rint(np.clip(c[t, :3].mean(1) * tone, 0, 1) * 15).astype(int)
    number = rgb @ (256, 16, 1)
    keys, again = np.unique(t.astype('i8') * SWATCHES + number[:, None], return_inverse=True)
    used, patch = np.divmod(keys, SWATCHES)
    y, x = np.divmod(patch, meld.SHEET // PATCH)
    uv = (np.c_[x, y] + .5) * PATCH / meld.SHEET
    uv[:, 1] += ROOM // ACROSS * TILE / meld.SHEET
    return v[used], n[used], uv, c[used], again.reshape(-1, 3)


def layout(cells, wanted, cutouts):
    """Keep the largest surfaces on the sheet first. A grille without its holes would be a wall."""
    from . import bake
    sizes, bins, shared = Counter(), defaultdict(list), {}
    for (x, y), parts in sorted(cells.items()):
        # X is the outside loop. The owner survives every cut, even across a file boundary.
        segment = x % 4 * 4 + y % 4
        for skin, row in parts:
            holes = skin.alpha >= 0 or skin.blend
            if holes and not cutouts:
                continue
            entry = None
            if skin.diffuse != bake.WHITE and meld.pieces(row) <= 6 * len(row[4]) + 32:
                # The fringe can ask for several resolutions of one picture. Here all get the same tile.
                day, bump, mode = meld.entry_of(skin)
                key = wanted[day][:-1], wanted.get(bump, ())[:-1], mode
                entry = shared.setdefault(key, (day, bump, mode))
                sizes[entry] += float(meld.area(row[0], row[4]).sum())
            bins[x // 4 * 4, y // 4 * 4].append((segment, holes, entry, skin, row))
    slots = {entry: i for i, (entry, _) in enumerate(sizes.most_common(ROOM))}
    return slots, bins


def surfaces(slots, rows, wanted):
    """Cut pictures for one file at a time. A large city needs only one sheet."""
    from . import bake
    by_finish, parts = defaultdict(list), defaultdict(list)
    for segment, holes, entry, skin, row in rows:
        if entry in slots:
            i = slots[entry]
            v, n, uv, c, t = meld.cut(row, TILE)
            uv = (np.array([i % ACROSS, i // ACROSS]) * TILE + meld.EDGE + uv * (TILE - 2 * meld.EDGE)) / meld.SHEET
            row = v, n, uv, c, t
        elif holes:
            continue
        else:
            row = plain(row, 1 if skin.diffuse == bake.WHITE else bake.tone(wanted[skin.diffuse]))
        if len(row[4]):
            by_finish[holes, segment, skin].append(row)
    for (holes, segment, _), some in by_finish.items():
        row = nv.welded(nv.joined(some))
        if len(row[4]):
            parts[holes, segment].append(row)
    return parts


def one_shape(parts, origin):
    """Everything in a file as one mesh in the order of the cells, and how many triangles each of them has."""
    rows, counts = [], []
    for i in range(16):
        some = [r for holes in (False, True) for r in parts.get((holes, i), ())]
        rows.extend(some)
        counts.append(sum(len(r[4]) for r in some))
    v, n, uv, _, t = nv.joined(rows, origin)
    if max(len(v), len(t)) > LIMIT:
        raise ValueError(f'{len(t)} triangles and {len(v)} corners: New Vegas draws only the first {LIMIT} of them')
    return nv.Mesh(None, v, unit(n), uv, None, t), counts


def geometry(m):
    """distance.encode's streams: local points, normals, tangent and bitangent, one UV set, no vertex colours."""
    lo, hi = m.v.min(0), m.v.max(0)
    along, across = tangents(m)
    side = unit(np.cross(m.n, along))
    side[(side * across).sum(1) < 0] *= -1
    radius = float(np.linalg.norm((hi - lo) / 2)) + 1
    return (pack('<IHBBB', 0, len(m.v), 0, 0, 1) + m.v.tobytes() + bytes((1, 16, 1)) + m.n.tobytes() + along.tobytes() + side.tobytes()
            + pack('<4fB', *((lo + hi) / 2), radius, 0) + m.uv.tobytes() + pack('<HiHIB', 0, -1, len(m.t), m.t.size, 1) + m.t.astype('<u2').tobytes() + bytes(2))


def head(flags, origin):
    return pack('<iIiHH3f', -1, 0, -1, flags, 8, *origin) + nv.STAND[12:]


def shape(file, world, origin, m, counts, holes):
    # Keep PyFFI's block order. Each shape needs its own lighting property.
    index = len(file.blocks)
    file.blocks.append(None)
    prop = pack('<iIi', -1, 0, -1)
    lighting = prop + pack('<HIIIfIififf', 1, 1, 0x2000, 4, 1., 0, index + 2, 0., 0, 8., 1.)
    props = [file.add('BSShaderPPLightingProperty', lighting)]
    paths = ['Data\\' + name for name in textures(world)]
    file.add('BSShaderTextureSet', pack('<I', 6) + b''.join(pack('<I', len(p)) + p.encode('ascii') for p in paths) + bytes(16))
    if holes:
        # nv.TEST is strictly greater; meld.as_open keeps pixels from 128 up.
        props.append(file.add('NiAlphaProperty', prop + pack('<HB', nv.TEST, 127)))
    data = file.add('NiTriShapeData', geometry(m))
    raw = head(14, origin) + pack(f'<I{len(props)}i', len(props), *props) + pack('<iiiIiBI', -1, data, -1, 0, 0, 0, 16)
    first = 0
    for count in counts:
        raw += pack('<BII', 0, first, count)
        first += 3 * count
    file.blocks[index] = 'BSSegmentedTriShape', raw
    return index


def model(world, x, y, parts):
    origin = x * CELL, y * CELL, 0
    file, numbers = nv.File(), nv.counts()
    file.blocks.append(None)
    m, counts = one_shape(parts, origin)
    child = shape(file, world, origin, m, counts, any(holes and rows for (holes, _), rows in parts.items()))
    numbers.update(bytes=sum(len(raw) for _, raw in file.blocks[child:]), triangles=len(m.t), corners=len(m.v))
    lo, hi = m.v.min(0), m.v.max(0)
    bound = file.add('BSMultiBound', pack('<i', len(file.blocks) + 1))
    file.add('BSMultiBoundAABB', pack('<6f', *((lo + hi) / 2 + origin), *((hi - lo) / 2 + 2)))
    root = head(2062, (0, 0, 0)) + pack('<IiIiIi', 0, -1, 1, child, 0, bound)
    file.blocks[0] = 'BSMultiBoundNode', root
    return file.bytes(), numbers


def loose_parts(faces, corners):
    """For every triangle the number of the connected part it belongs to."""
    low = np.arange(corners)
    while True:
        new = low.copy()
        np.minimum.at(new, faces.ravel(), low[faces].min(1).repeat(3))
        new = new[new]
        if (new == low).all():
            return low[faces[:, 0]]
        low = new


def large(row, least):
    """The surface without its loose parts that are smaller than ``least`` units."""
    v, t = row[0], row[4]
    places, again = np.unique(np.rint(v * 4).astype('i8'), axis=0, return_inverse=True)
    _, part = np.unique(loose_parts(again.ravel()[t], len(places)), return_inverse=True)
    low, high = np.full((part.max() + 1, 3), np.inf), np.full((part.max() + 1, 3), -np.inf)
    np.minimum.at(low, part, v[t].min(1))
    np.maximum.at(high, part, v[t].max(1))
    return meld.picked(row, t[(high - low).max(1)[part] >= least])


def coarser(rows, slots, wanted, times):
    """A file's surfaces when they may be ``times`` as coarse as their distance asks for. What has no picture is one surface in many colours."""
    from . import around, bake
    cells, out = defaultdict(lambda: defaultdict(list)), []
    for segment, holes, entry, skin, row, gap in rows:
        pictured = entry in slots
        if holes and not pictured:
            continue
        if not pictured and skin != around.EARTH:
            colour = row[3].copy()
            colour[:, :3] = np.clip(colour[:, :3] * (1 if skin.diffuse == bake.WHITE else bake.tone(wanted[skin.diffuse])), 0, 1)
            row, skin, entry = (row[0], row[1], np.zeros_like(row[2]), colour, row[4]), nv.Finish(bake.WHITE, bake.FLAT, shiny=False), None
        cells[segment, gap][holes, entry, skin].append(row)
    for (segment, gap), looks in cells.items():
        earth = {k: nv.joined(some) for k, some in looks.items() if k[2] == around.EARTH}
        least = around.by(around.SIZES, gap) * times
        things = {k: large(nv.joined(some), least if times > 1 else 0) for k, some in looks.items() if k not in earth}
        for some, error in ((earth, FLAT), (things, gap / around.SLOPE * times)):
            some = {k: r for k, r in some.items() if len(r[4])}
            for (holes, entry, skin), row in (bake.lighter(some, error) if some else {}).items():
                out.append((segment, holes, entry, skin, row))
    return surfaces(slots, out, wanted)


def fitted(job):
    """One file, no coarser than it takes to get it into one shape. Says how many triangles it had and how coarse it has become."""
    world, x, y, rows, slots, wanted = job
    size = lambda parts: max((sum(len(r[k]) for some in parts.values() for r in some) for k in (0, 4)), default=0)
    parts, times = coarser(rows, slots, wanted, GENTLEST), GENTLEST
    if size(parts) > LIMIT:
        low, times = GENTLEST, HARSHEST
        parts = coarser(rows, slots, wanted, times)
        for _ in range(HALVINGS):
            middle = (low * times) ** .5
            tried = coarser(rows, slots, wanted, middle)
            if size(tried) > LIMIT:
                low = middle
            else:
                times, parts = middle, tried
    before = sum(len(row[4]) for _, _, _, _, row, _ in rows)
    return x, y, before, times, {k: sum(len(r[4]) for r in some) for k, some in parts.items()}, model(world, x, y, parts) if parts else None


def build(world, cells, wanted, cutouts, gaps=None, hands=None):
    """``gaps``: how near one can come to the stand-in of each cell. Nobody sees one from nearer than the loaded cells reach."""
    from . import around
    slots, bins = layout(cells, wanted, cutouts)
    files, numbers, stand_ins = {}, {}, nv.counts()
    per_cell = {f'{x},{y}': dict(loaded=0, stand_in=0) for x, y in cells}
    jobs = []
    for (x, y), rows in sorted(bins.items()):
        rows = [(i, holes, entry, skin, row, (gaps or {}).get((x + i // 4, y + i % 4), around.LANDS * CELL)) for i, holes, entry, skin, row in rows]
        own, looks = {r[2] for r in rows} & slots.keys(), {r[3].diffuse for r in rows}
        jobs.append((world, x, y, rows, {k: slots[k] for k in own}, {k: wanted[k] for k in looks if k in wanted}))
    for x, y, before, times, counts, made in (hands.map if hands else map)(fitted, jobs):
        if not made:
            continue
        name = f'landscape\\lod\\{world}\\blocks\\{world}.Level4.X{x}.Y{y}.nif'
        files[name], written = made
        for (_, i), count in counts.items():
            per_cell[f'{x + i // 4},{y + i % 4}']['stand_in'] += count
        numbers[name] = dict(triangles=written['triangles'], before=before, times=round(times, 2))
        for key in stand_ins:
            stand_ins[key] += written[key]
    told = dict(lod_files=numbers, cell_triangles=per_cell, lod_triangles=stand_ins['triangles'], lod_shapes=len(files), stand_ins=stand_ins)
    return files, sheet(world, slots, wanted), told
