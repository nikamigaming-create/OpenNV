"""New Vegas object LOD. Each shape has its own complete table of the sixteen cells, even when a cell fills several shapes."""
from collections import Counter, defaultdict
from struct import pack

import numpy as np
from PIL import Image

from worlds.classic.nif import tangents, unit
from . import meld, nv
from .block import CELL, LIFT

LIMIT = 65535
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


def split(parts, holes, origin):
    """Keep triangle order. Both counts are shorts; the first index in a segment is a full word."""
    rows, counts = [], []
    for i in range(16):
        some = parts.get((holes, i), ())
        rows.extend(some)
        counts.append(sum(len(r[4]) for r in some))
    if not rows:
        return
    row = nv.joined(rows, origin)
    ends = np.cumsum([0, *counts])
    start = 0
    while start < len(row[4]):
        faces = row[4][start:start + LIMIT]
        used, first, again = np.unique(faces, return_index=True, return_inverse=True)
        if len(used) > LIMIT:
            # Stop before the triangle that introduces vertex 65536.
            stop = np.partition(first, LIMIT)[LIMIT] // 3
            used, again = np.unique(faces[:stop], return_inverse=True)
        t = again.reshape(-1, 3)
        sizes = np.diff(np.clip(ends - start, 0, len(t)))
        yield nv.Mesh(None, row[0][used], unit(row[1][used]), row[2][used], None, t), sizes
        start += len(t)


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
    origin, stand = (x * CELL, y * CELL, 0), (x * CELL, y * CELL, LIFT)
    file = nv.File()
    file.blocks.append(None)
    children, bounds, numbers = [], [], nv.counts()
    for holes in (False, True):
        for m, counts in split(parts, holes, origin):
            start = len(file.blocks)
            children.append(shape(file, world, stand, m, counts, holes))
            numbers['bytes'] += sum(len(raw) for _, raw in file.blocks[start:])
            numbers['triangles'] += len(m.t)
            numbers['corners'] += len(m.v)
            bounds.extend((m.v.min(0), m.v.max(0)))
    lo, hi = np.min(bounds, 0), np.max(bounds, 0)
    bound = file.add('BSMultiBound', pack('<i', len(file.blocks) + 1))
    file.add('BSMultiBoundAABB', pack('<6f', *((lo + hi) / 2 + stand), *((hi - lo) / 2 + 2)))
    root = head(2062, (0, 0, 0)) + pack(f'<IiI{len(children)}iIi', 0, -1, len(children), *children, 0, bound)
    file.blocks[0] = 'BSMultiBoundNode', root
    return file.bytes(), len(children), numbers


def build(world, cells, wanted, cutouts):
    slots, bins = layout(cells, wanted, cutouts)
    files, numbers, stand_ins = {}, {}, nv.counts()
    per_cell = {f'{x},{y}': dict(loaded=0, stand_in=0) for x, y in cells}
    for (x, y), rows in sorted(bins.items()):
        parts = surfaces(slots, rows, wanted)
        if not parts:
            continue
        name = f'landscape\\lod\\{world}\\blocks\\{world}.Level4.X{x}.Y{y}.nif'
        files[name], shapes, written = model(world, x, y, parts)
        for (_, i), some in parts.items():
            count = sum(len(r[4]) for r in some)
            per_cell[f'{x + i // 4},{y + i % 4}']['stand_in'] += count
        numbers[name] = dict(triangles=written['triangles'], shapes=shapes)
        for key in stand_ins:
            stand_ins[key] += written[key]
    told = dict(lod_files=numbers, cell_triangles=per_cell, lod_triangles=stand_ins['triangles'], lod_shapes=sum(n['shapes'] for n in numbers.values()), stand_ins=stand_ins)
    return files, sheet(world, slots, wanted), told
