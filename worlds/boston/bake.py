"""Makes a New Vegas mod out of a few cells of the player's own Fallout 4. The result may not be shared.

python -m worlds.boston.bake pieces|merged|light|melded <x> <y> <x> <y> [--folder local/boston] [--around 4]

pieces: every placed piece as its own reference, as Fallout 4 lists them. Triangles and pictures untouched.
merged: the pieces Bethesda had merged stay merged: one shape for each surface in each quarter of a cell. Triangles and pictures untouched.
light:  the merged quarters with fewer triangles, a distant version that is made here as well, and pictures half as wide.
melded: everything that nobody uses becomes scenery of a few strokes (meld.py). It needs the places that one can walk to: route.py --places.
"""
import argparse
import hashlib
import json
import math
import os
import struct
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path
from struct import pack

import numpy as np
from PIL import Image, ImageOps

from worlds.classic import archive
from worlds.crosscountry.records import children, group, rec, sub

from . import around, distant as lod, meld, nv, shapes, stuff
from .block import CELL, COMMONWEALTH, LIFT, WET, Block, form
from .owned import Files, Shared, number, text

NAME, WORLD = 'FCBoston', 'FCBostonBlock'
MASTER = 'FalloutNV.esm'
SEA = 0x30009                                   # the water of the Potomac and of Lake Mead
OWN = 1 << 24
MOST_SOLID = 30000                              # triangles in one collision body: their corners are counted with 16 bits
QUARTER = 2048                                  # units along a quarter of a cell
STOPS = {1, 2, 3, 4, 10, 13, 35}                # the layers of Fallout 4 that stop a walker
READERS = int(os.environ.get('OPENNV_BAKE_READERS', 0)) or max(2, (os.cpu_count() or 4) // 2)     # the other half stays free for a running game
NEAR_ERROR, FAR_ERROR = 1.5, 14.                # how far, in units, a surface may move: 2 cm near by, 20 cm far off
CHANGE = 4200                                   # units from which on a quarter shows its distant version: 60 m
SMALL = 90                                      # what is less wide than this is not in the distant version
OWN_PICTURE = .02                               # a surface with at least this part of a distant quarter keeps its picture
MAP = 'interface\\worldmap\\fcboston.dds'
MAP_BORDER = 104 / 1024                         # New Vegas leaves so much of a map's picture free on every side
FLAT, WHITE = 'textures\\boston\\flat_n.dds', 'textures\\boston\\white.dds'


@lru_cache(None)
def game():
    files = Files()
    return files, {number('fallout4 - geometry'): Shared(files.folder / 'Fallout4 - Geometry.csg')}


@lru_cache(None)
def material(name):
    files, _ = game()
    return stuff.material(files.read(name)) if name in files else None


def finish(shape, swap, row, drop):
    """How New Vegas draws a surface, and the pictures that this needs: name, and what it is made from."""
    name = stuff.path(shape.material) if shape.material else ''
    changed, colour = swap.get(name, (name, None))
    m = material(changed) or material(name)
    f, t = shape.blend or (0, 0)
    alpha, blend = t if f & 0x200 else -1, bool(f & 1)
    if m is None:
        pictures = [stuff.path(p, 'textures') if p else '' for p in (*shape.textures, '', '', '')]
        diffuse, normal, shine = pictures[0], pictures[1], pictures[7] if len(pictures) > 9 else ''
        ramp, both, decal, opacity, move, stretch = '', False, False, 1., (0, 0), (1, 1)
    else:
        diffuse, normal, shine, ramp, both, decal, opacity, move, stretch = (
            m.diffuse, m.normal, m.shine, m.ramp, m.both, m.decal, m.opacity, m.move, m.stretch)
        if m.cutout:
            alpha = m.threshold
        blend = blend or m.blend
    colour = next((x for x in (colour, shape.row, row, m.row if m else 0.) if x is not None), 0.) if ramp else 0.
    files, _ = game()
    if not diffuse or diffuse not in files:
        return None, {}
    seen = blend or alpha >= 0
    wanted = {}

    def ask(*key):
        made = 'textures\\boston\\' + hashlib.sha1(repr(key).encode()).hexdigest()[:16] + '.dds'
        wanted[made] = key
        return made

    day = ask('day', diffuse, ramp, round(colour, 3), seen, drop)
    bump = ask('bump', normal, shine if shine in files else '', drop) if normal in files else FLAT
    return (nv.Finish(day, bump, alpha, blend, both, decal, opacity, bool(shine)), move, stretch), wanted


def shows(look, alpha):
    """Which triangles can be seen at all: not those that have faded out at every corner."""
    if not look.blend and look.alpha < 0:
        return np.ones(len(alpha), bool)
    return alpha.max(1) * look.opacity * 255 > max(1, look.alpha)


def surfaces(drawn, swap, row, drop, wanted, missing):
    """Shapes by their finish, as rows that can be joined."""
    rows = defaultdict(list)
    for s in drawn:
        look, needs = finish(s, swap, row, drop)
        if look is None:
            missing[stuff.path(s.material) if s.material else '|'.join(s.textures[:1])] += len(s.t)
            continue
        wanted.update(needs)
        look, move, stretch = look
        c = np.ones((len(s.v), 4), 'f4') if s.c is None else tinted(needs[look.diffuse], s.c)
        rows[look].append((s.v, s.n, s.uv * stretch + move, c, s.t[shows(look, c[s.t, 3])]))
    return {look: some for look, some in rows.items() if any(len(r[4]) for r in some)}


def solid_of(model):
    base, v, t = 0, [], []
    for points, faces, layer in model.solid:
        if layer in STOPS:
            v.append(points)
            t.append(faces + base)
            base += len(points)
    return (np.concatenate(v), np.concatenate(t)) if v else (np.empty((0, 3)), np.empty((0, 3), int))


def piece(job):
    """One model of Fallout 4 as it is."""
    out, name, swap, row, drop = job
    files, shared = game()
    wanted, missing = {}, Counter()
    model = shapes.read(files.read(name), shared)
    rows = surfaces(model.drawn, swap, row, drop, wanted, missing)
    if not rows:
        return out, None, wanted, missing, {}
    meshes = [nv.mesh(f, nv.joined(r)) for f, r in rows.items()]
    solid = solid_of(model)
    raw, told = nv.model(out, meshes, solid)
    v = np.concatenate([m.v for m in meshes])
    told.update(box=[*np.floor(v.min(0)).astype(int).tolist(), *np.ceil(v.max(0)).astype(int).tolist()], unread=model.unread)
    return out, raw, wanted, missing, told


def lighter(rows, error):
    """The same surfaces with as few triangles as fit within ``error`` units."""
    from worlds.classic.thin import thin
    keys = list(rows)
    got = thin([rows[k] for k in keys], 1, error, error)
    return {k: r for k, r in zip(keys, got) if r is not None and len(r[4])}


@lru_cache(None)
def tone(key):
    """The middle colour of a picture, as light adds it up."""
    a = np.asarray(paint(key, small=True).convert('RGBA'), 'f4') / 255
    w = np.maximum(a[..., 3:], .02)
    return ((a[..., :3] ** 2.2 * w).sum((0, 1)) / w.sum()) ** (1 / 2.2)


def distant(parts, wanted, error=FAR_ERROR, share=OWN_PICTURE, small=SMALL):
    """What a quarter looks like from afar: large things only, coarse, and small surfaces in their middle colour on one shape."""
    rows = {}
    for look, some in parts.items():
        kept = [r for r in some if np.ptp(r[0], axis=0).max() >= small and not look.decal]
        if kept:
            rows[look] = nv.joined(kept)
    rows = lighter(rows, error)
    area = {k: np.linalg.norm(np.cross(r[0][r[4][:, 1]] - r[0][r[4][:, 0]], r[0][r[4][:, 2]] - r[0][r[4][:, 0]]), axis=1).sum() for k, r in rows.items()}
    whole, plain, meshes = sum(area.values()), [], []
    for look, r in rows.items():
        r = nv.welded(r)
        if not len(r[4]):
            continue
        if look.blend or look.alpha >= 0 or area[look] >= whole * share:
            meshes.append(nv.mesh(look, r))
        else:
            c = r[3].copy()
            c[:, :3] *= tone(wanted[look.diffuse])
            plain.append((*r[:3], c, r[4]))
    if plain:
        meshes.append(nv.mesh(nv.Finish(WHITE, FLAT, shiny=False), nv.joined(plain)))
    return meshes


def quarter_of(points):
    return tuple(np.floor(points / QUARTER).astype(int).tolist())


def bodies(points, faces):
    """Solid triangles in parts that one collision body of New Vegas can hold: halved across the longer side as often as it takes."""
    if len(faces) <= MOST_SOLID:
        used, again = np.unique(faces, return_inverse=True)
        return [(points[used], again.reshape(-1, 3))]
    middle = points[faces].mean(1)
    side = np.argmax(np.ptp(middle, axis=0))
    low = np.argsort(middle[:, side], kind='stable')
    return [part for some in np.array_split(low, 2) for part in bodies(points, faces[some])]


def merged(job):
    """The merged meshes of one cell, a model for each quarter of it."""
    cell, names, light, drop = job
    files, shared = game()
    wanted, missing, unread = {}, Counter(), Counter()
    quarters, solids, before = defaultdict(lambda: defaultdict(list)), defaultdict(list), 0
    for name in names:
        model = shapes.read(files.read(name), shared)
        unread.update(model.unread)
        before += sum(len(s.t) for s in model.drawn)
        for s in model.drawn:
            for look, rows in surfaces([s], {}, None, drop, wanted, missing).items():
                quarters[quarter_of((s.v.min(0) + s.v.max(0))[:2] / 2)][look] += rows
        v, t = solid_of(model)
        if len(t):
            at = np.floor(v[t].mean(1)[:, :2] / QUARTER).astype(int)
            for q in np.unique(at, axis=0):
                solids[tuple(q.tolist())].append((v, t[(at == q).all(1)]))
    made = []
    for q in sorted({*quarters, *solids}):
        parts = quarters.get(q, {})
        points = [r[0] for rows in parts.values() for r in rows] or [v[t].reshape(-1, 3) for v, t in solids[q]]
        middle = np.r_[(np.array(q) + .5) * QUARTER, np.round((min(p[:, 2].min() for p in points) + max(p[:, 2].max() for p in points)) / 2)]
        moved = {look: [(r[0] - middle.astype('f4'), *r[1:]) for r in rows] for look, rows in parts.items()}
        near, far = {look: nv.joined(rows) for look, rows in moved.items()}, None
        if light:
            solid_looks = {k: r for k, r in near.items() if not k.decal}
            near = {**{k: r for k, r in near.items() if k.decal}, **lighter(solid_looks, NEAR_ERROR)}
            far = distant(moved, wanted) or None
        base, v, t = 0, [np.empty((0, 3))], [np.empty((0, 3), int)]
        for points_, faces in solids.get(q, ()):
            used, again = np.unique(faces, return_inverse=True)
            v.append(points_[used] - middle)
            t.append(again.reshape(-1, 3) + base)
            base += len(used)
        solid, *more = bodies(np.concatenate(v), np.concatenate(t))
        out = f'boston\\m\\{cell[0]}_{cell[1]}_{q[0]}_{q[1]}.nif'
        nothing = nv.mesh(nv.Finish(WHITE, FLAT, shiny=False), (np.zeros((3, 3), 'f4'), np.float32([[0, 0, 1]] * 3), np.zeros((3, 2), 'f4'), np.ones((3, 4), 'f4'), np.array([[0, 1, 2]])))
        meshes = [nv.mesh(k, r) for k, r in near.items()] or [nothing]
        raw, told = nv.model(out, meshes, solid, far, CHANGE)
        lo = np.min([m.v.min(0) for m in meshes], 0)
        hi = np.max([m.v.max(0) for m in meshes], 0)
        told['box'] = [*np.floor(lo).astype(int).tolist(), *np.ceil(hi).astype(int).tolist()]
        made.append((out, raw, middle.tolist(), told))
        for n, (v, t) in enumerate(more):
            box = [*np.floor(v.min(0)).astype(int).tolist(), *np.ceil(v.max(0)).astype(int).tolist()]
            raw, said = nv.model(out, [nothing], (v, t))
            made.append((out[:-4] + f'_{n}.nif', raw, middle.tolist(), dict(said, box=box)))
    return made, wanted, missing, dict(before=before, unread=dict(unread))


# --- pictures ---------------------------------------------------------------------------------------------------------------------------------

@lru_cache(64)
def ramp_of(name):
    return np.asarray(stuff.pixels(*game()[0].picture(name)).convert('RGB'), 'f4')


def lines(table, rows):
    """Lines of a colour table, at heights from 0 to 1 and in between."""
    y = np.clip(rows * len(table) - .5, 0, len(table) - 1)
    low = y.astype(int)
    return table[low] + (table[np.minimum(low + 1, len(table) - 1)] - table[low]) * (y - low)[:, None, None]


def tinted(key, colours):
    """Corner colours for New Vegas. With a colour table, the red of a corner moves it down the table in Fallout 4 and darkens nothing."""
    _, _, ramp, row, _, _ = key
    if not ramp:
        return colours
    table = ramp_of(ramp)
    usual = lines(table, np.array([row])).mean(1)
    steps, which = np.unique(colours[:, 0], return_inverse=True)
    tint = lines(table, row - 1 + steps).mean(1) / np.maximum(usual, 1)
    return np.column_stack([np.minimum(tint, 1)[which], colours[:, 3]]).astype('f4')


def paint(key, small=False):
    """A colour picture as pixels, with its ramp worked in. ``small``: one of its last levels will do."""
    files, _ = game()
    _, name, ramp, colour, _, _ = key
    row, raw = files.picture(name)
    if small:
        level = max(0, row.levels - 5)
        skip = stuff.size(row) - stuff.size(row, level)
        row, raw = row._replace(width=max(1, row.width >> level), height=max(1, row.height >> level), levels=row.levels - level), raw[skip:]
    image = stuff.pixels(row, raw).convert('RGBA')
    if not ramp:
        return image
    a = np.asarray(image).copy()
    table = ramp_of(ramp)
    line, = lines(table, np.array([colour]))
    grey = np.arange(256) / 255
    x = np.clip(np.where(grey <= .04045, grey / 12.92, ((grey + .055) / 1.055) ** 2.4) * table.shape[1] - .5, 0, table.shape[1] - 1)
    ways = np.stack([np.interp(x, np.arange(table.shape[1]), line[:, c]) for c in range(3)], 1)
    a[..., :3] = np.round(ways[a[..., 1]])
    return Image.fromarray(a)


def levels(image, kind):
    """A picture and all its smaller levels in one of the forms New Vegas reads."""
    import io
    out, count, first = bytearray(), 0, image
    while True:
        file = io.BytesIO()
        image.save(file, format='DDS', pixel_format=kind)
        out += file.getvalue()[128:]
        count += 1
        if image.width == image.height == 1:
            break
        image = image.resize((max(1, image.width // 2), max(1, image.height // 2)), Image.Resampling.BOX)
    return header(first.width, first.height, count, kind) + bytes(out)


def header(width, height, count, kind):
    line = max(1, (width + 3) // 4) * max(1, (height + 3) // 4) * (8 if kind == 'DXT1' else 16)
    return (pack('<4s7I44x', b'DDS ', 124, 0xA1007, height, width, line, 0, count) + pack('<2I4s5I', 32, 4, kind.encode(), 0, 0, 0, 0, 0)
            + pack('<5I', 0x401008, 0, 0, 0, 0))


def fitted(image, edges):
    """Fallout 4's cells fill its map from edge to edge. New Vegas leaves a border, so fewer cells are named and the picture is cut to fit."""
    west, north, east, south = edges                                                     # the first and the last cell, from the north-west
    cells, whole = east - west + 1, image.width
    kept = round(cells * (1 - 2 * MAP_BORDER))
    skip = (cells - kept) // 2
    west, north = west + skip, north - skip
    grain, wide = whole / cells, kept / (1 - 2 * MAP_BORDER)                             # dots in a cell, and cells that the new picture shows
    pad = math.ceil((abs(skip - MAP_BORDER * wide) + abs(wide - cells)) * grain) + 1
    first = pad + (skip - MAP_BORDER * wide) * grain
    last = first + wide * grain
    image = Image.fromarray(np.pad(np.asarray(image), pad, mode='edge'))
    return (west, north, west + kept - 1, north - kept + 1), image.resize((whole, whole), Image.Resampling.LANCZOS, (first, first, last, last))


def chart(files, master, world=COMMONWEALTH):
    """Fallout 4's own map of its world, for the Pip-Boy: what the world's record says about it, and the picture. The game puts the player on it."""
    said = next(dict(r.fields()) for r in master.rows((b'WRLD',), (b'WRLD',)) if r.form == world)
    row, raw = files.picture(stuff.path(text(said[b'ICON']), 'textures'))
    edges, image = fitted(ImageOps.autocontrast(stuff.pixels(row, raw).convert('L'), cutoff=1), struct.unpack('<4h', said[b'MNAM'][8:16]))
    where = sub('MNAM', pack('<2I4h', *image.size, *edges))
    return sub('ICON', MAP) + where + sub('ONAM', pack('<3f', 1, 0, 0)), levels(image.convert('RGBA'), 'DXT1')


def picture(job):
    """One picture. A plain colour picture keeps its bytes. Only what New Vegas cannot read is made anew."""
    name, key = job
    files, _ = game()
    if key[0] == 'day':
        _, source, ramp, _, seen, drop = key
        row, raw = files.picture(source)
        drop = min(drop, max(0, int(math.log2(max(row.width, row.height))) - 8))        # nothing gets smaller than 256
        if not ramp and row.format in (71, 72, 77, 78) and not row.cube:
            cut = stuff.size(row) - stuff.size(row, drop)
            full = int(math.log2(max(row.width, row.height))) + 1
            if row.levels == full:
                return name, header(row.width >> drop, row.height >> drop, row.levels - drop, stuff.FORMS[row.format]) + raw[cut:]
        image = paint(key)
        return name, levels(image.resize((image.width >> drop, image.height >> drop), Image.Resampling.BOX), 'DXT5' if seen else 'DXT1')
    _, bump, shine, drop = key
    row, raw = files.picture(bump)
    drop = min(drop, max(0, int(math.log2(max(row.width, row.height))) - 8))
    a = np.asarray(stuff.pixels(row, raw).convert('RGB'), 'f4') / 127.5 - 1
    n = np.dstack([a[..., 0], a[..., 1], np.sqrt(np.clip(1 - a[..., 0] ** 2 - a[..., 1] ** 2, 0, 1))])
    small = lambda x: x.reshape(x.shape[0] >> drop, 1 << drop, x.shape[1] >> drop, 1 << drop, -1).mean((1, 3))
    n = small(n)
    n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-6)
    out = np.full((*n.shape[:2], 4), 40, 'u1')
    out[..., :3] = np.round(n * 127.5 + 127.5)
    if shine:
        gloss = stuff.pixels(*files.picture(shine)).convert('RGB').getchannel(0).resize((n.shape[1], n.shape[0]), Image.Resampling.BOX)
        out[..., 3] = np.asarray(gloss)
    return name, levels(Image.fromarray(out), 'DXT5')


# --- records ----------------------------------------------------------------------------------------------------------------------------------

class Numbers:
    def __init__(self):
        self.last = OWN | 0x7ff

    def __call__(self):
        self.last += 1
        return self.last


def ground(block, cells, new, drop, wanted):
    """The land's textures as New Vegas wants them, and the number that each of Fallout 4's gets."""
    files, _ = game()
    used = {form(v[:4]) for c in cells for k, v in c.land or () if k in (b'BTXT', b'ATXT')} - {0}
    pictures, soils, numbers = b'', b'', {}
    for old in sorted(used):
        kind, said = block.grounds.get(old, (None, {}))
        _, skin = block.grounds.get(form(said[b'TNAM']), (None, {})) if b'TNAM' in said else (None, {})
        m = material(stuff.path(text(skin[b'MNAM']))) if b'MNAM' in skin else None
        day, bump, shine = (m.diffuse, m.normal, m.shine) if m else (stuff.path(text(skin.get(k, b'')), 'textures') for k in (b'TX00', b'TX01', b'TX07'))
        if day not in files:
            print('   no picture for the ground', hex(old), day)
            continue
        key = 'day', day, '', 0., False, drop
        name = 'textures\\boston\\' + hashlib.sha1(repr(key).encode()).hexdigest()[:16] + '.dds'
        wanted[name] = key
        other = FLAT
        if bump in files:
            key = 'bump', bump, shine if shine in files else '', drop
            other = 'textures\\boston\\' + hashlib.sha1(repr(key).encode()).hexdigest()[:16] + '.dds'
            wanted[other] = key
        a, b = new(), new()
        numbers[old] = b
        title = f'{NAME}Ground{old & 0xffffff:06X}'
        pictures += rec('TXST', a, sub('EDID', title + 'P') + sub('OBND', bytes(12)) + sub('TX00', name[9:]) + sub('TX01', other[9:]) + sub('DNAM', pack('<H', 0)))
        soils += rec('LTEX', b, sub('EDID', title) + sub('TNAM', a) + sub('HNAM', bytes((0, 30, 30))) + sub('SNAM', bytes((8,))))
    return pictures, soils, numbers


def land(rows, numbers):
    out, keep = b'', True
    for key, value in rows:
        if key in (b'DATA', b'VNML', b'VCLR'):
            out += sub(key.decode(), value)
        elif key == b'VHGT':
            out += sub('VHGT', pack('<f', struct.unpack_from('<f', value)[0] + LIFT / 8) + value[4:])
        elif key in (b'BTXT', b'ATXT'):
            keep = form(value[:4]) in numbers
            if keep:
                out += sub(key.decode(), pack('<I', numbers[form(value[:4])]) + value[4:])
        elif key == b'VTXT' and keep:
            out += sub('VTXT', value)
    return out


def whole(cell):
    """Whether the game leaves the water of a cell in one piece: block.LIFT says what it cuts."""
    raw = next((v for k, v in cell.land or () if k == b'VHGT'), None)
    if cell.water is None or raw is None:
        return True
    high = meld.hills(raw, *cell.at)[..., 2]
    return bool(high.min() >= cell.water or np.ptp(high) / 2 <= cell.water + LIFT)


def bake(kind, corner, other, folder, places=None, lean=False, far=0, cutouts=True):
    begun, light, drop = time.time(), kind == 'light', int(kind in ('light', 'melded')) + lean
    folder.mkdir(parents=True, exist_ok=True)
    block, new = Block(np.array(corner) - far, np.array(other) + far), Numbers()
    inside = lambda at, more=0: all(a - more <= b <= c + more for a, b, c in zip(corner, at, other))
    city = [c.at for c in block.cells]
    beyond, scenery = [c for c in block.cells if not inside(c.at)], [r for r in block.refs if not inside(r.cell)]
    block.cells, block.refs = [c for c in block.cells if inside(c.at)], [r for r in block.refs if inside(r.cell)]
    cells = block.cells + [c for c in beyond if inside(c.at, around.LANDS)]
    print(f'{len(block.cells)} cells, {len(block.refs)} pieces, read in {time.time() - begun:.0f} s', flush=True)
    models, wanted, missing, statics, told = {}, {}, Counter(), {}, defaultdict(int)
    placed = defaultdict(list)                                                                              # cell: (model, place and turn, scale)
    alone = [r for r in block.refs if kind == 'pieces' or r.merged is None and (kind != 'melded' or meld.alone(block.bases[r.base].tag, r.place))]
    sheets = {}
    looks = {}
    for r in alone:
        look = block.look(r)
        looks.setdefault(look, 'boston\\p\\' + hashlib.sha1(repr(look).encode()).hexdigest()[:14] + '.nif')
        placed[r.cell].append((looks[look], r.place, r.scale))
    if light or kind == 'melded':
        from worlds.classic.thin import lib
        lib()                                                                                               # built once, before there are several of us
    with ProcessPoolExecutor(READERS) as hands:
        jobs = [(out, look[0], block.swaps.get(look[1], {}), look[2], drop) for look, out in looks.items()]
        for out, raw, needs, lost, said in hands.map(piece, jobs, chunksize=8):
            wanted.update(needs)
            missing.update(lost)
            if raw:
                models[out], statics[out] = raw, said
        if kind == 'melded':
            walking = np.load(places) - (0, 0, LIFT)                # they were found in the baked pieces
            if not len(walking):
                raise ValueError('No walkable places for visibility')
            walkable, sheets, needs, lost, said = meld.melded(block, hands, walking, drop, folder, lean)
            wanted.update(needs)
            missing.update(lost)
            told.update(said)
            fringe, files, more, needs, said = around.surroundings(block, beyond, scenery, hands, walking, drop, folder, {c.at for c in cells}, cutouts)
            models.update(files)
            sheets.update(more)
            wanted.update(needs)
            told.update(said)
            for at, out, raw, middle, about in walkable + fringe:
                models[out], statics[out] = raw, about
                placed[at].append((out, (*middle, 0, 0, 0), 1.))
        elif kind != 'pieces':
            done = hands.map(merged, [(c.at, block.merged_files(c), light, drop) for c in block.cells])
            for c, (made, needs, lost, said) in zip(block.cells, done):
                wanted.update(needs)
                missing.update(lost)
                told['merged_before'] += said['before']
                for out, raw, middle, about in made:
                    models[out], statics[out] = raw, about
                    placed[c.at].append((out, (*middle, 0, 0, 0), 1.))
        print(f'{len(models)} models in {time.time() - begun:.0f} s', flush=True)
        shots, soils, numbers = ground(block, cells, new, drop, wanted)
        pictures = {**sheets, **dict(hands.map(picture, sorted(wanted.items()), chunksize=4))}
    pictures[FLAT] = levels(Image.new('RGBA', (8, 8), (128, 128, 255, 40)), 'DXT5')
    pictures[WHITE] = levels(Image.new('RGBA', (8, 8), (255, 255, 255, 255)), 'DXT1')
    print(f'{len(pictures)} pictures in {time.time() - begun:.0f} s', flush=True)

    base, stats = {}, b''
    for out, said in statics.items():
        base[out] = new()
        stats += rec('STAT', base[out], sub('EDID', f'{NAME}{base[out] & 0xffffff:06X}') + sub('OBND', pack('<6h', *np.clip(said['box'], -32000, 32000))) + sub('MODL', out))
    world, root, blocks = new(), new(), defaultdict(lambda: defaultdict(bytes))
    for c in cells:
        inner = rec('LAND', new(), land(c.land, numbers), compress=True) if c.land else b''
        if kind == 'melded' and any(k == b'VHGT' for k, _ in c.land or ()):
            told['cell_triangles'][f'{c.at[0]},{c.at[1]}']['loaded'] += 32 * 32 * 2
        for out, place, scale in placed[c.at]:
            if out not in base:
                continue
            told['placed'] += 1
            if kind == 'melded':
                told['cell_triangles'][f'{c.at[0]},{c.at[1]}']['loaded'] += statics[out]['triangles']
            for key in ('triangles', 'shapes', 'solid', 'far_triangles', 'far_shapes'):
                told[key] += statics[out].get(key, 0)
            size = b'' if scale == 1 else sub('XSCL', pack('<f', scale))
            inner += rec('REFR', new(), sub('NAME', base[out]) + size + sub('DATA', pack('<6f', *place[:2], place[2] + LIFT, *place[3:])))
        x, y = c.at
        if not whole(c):
            raise ValueError(f'The game would cut holes into the water of {c.at}')
        cell, wet = new(), c.water is not None
        level = sub('XCLW', pack('<f', c.water + LIFT)) if wet else b''
        blocks[y // 32, x // 32][y // 8, x // 8] += rec('CELL', cell, sub('DATA', bytes([WET * wet])) + sub('XCLC', pack('<iiI', x, y, 0)) + level) + children(cell, 9, inner)
    where, pictures['textures\\' + MAP] = chart(block.files, block.master)
    low, high = np.min(city, 0) * CELL, (np.max(city, 0) + 1) * CELL
    head = sub('EDID', WORLD) + sub('FULL', 'Boston') + sub('CNAM', 0x8809b) + sub('NAM2', SEA) + sub('NAM3', SEA) + sub('NAM4', pack('<f', block.sea + LIFT)) + sub('DNAM', pack('<2f', LIFT, block.sea + LIFT)) + where + sub('INAM', 0x8809d)
    head += sub('DATA', b'\0') + sub('NAM0', pack('<2f', *low)) + sub('NAM9', pack('<2f', *high))
    cells = rec('CELL', root, sub('DATA', b'\0'), 0x400) + children(root, 8, b'')
    for at, parts in sorted(blocks.items()):
        cells += group(pack('<hh', *at), 4, b''.join(group(pack('<hh', *s), 5, d) for s, d in sorted(parts.items())))
    data = group('TXST', 0, shots) + group('LTEX', 0, soils) + group('STAT', 0, stats) + group('WRLD', 0, rec('WRLD', world, head) + group(world, 1, cells))
    count = data.count(b'GRUP') + sum(1 for _ in range(new.last - OWN - 0x7ff))
    title = 'One block of Boston, made on this PC from the player\'s own Fallout 4. Do not share it.'
    top = sub('HEDR', pack('<fII', 1.34, count, new.last + 1)) + sub('CNAM', 'OpenNV by Filthy Casuals') + sub('SNAM', title) + sub('MAST', MASTER) + sub('DATA', bytes(8))
    (folder / f'{NAME}.esp').write_bytes(rec('TES4', 0, top) + data)
    archive.write(folder / f'{NAME} - Main.bsa', {**{f'meshes\\{k}': v for k, v in models.items()}, **pictures}, 0x103)
    if kind == 'melded':
        settings = folder / 'LODSettings' / f'{WORLD}.DLODSettings'
        settings.parent.mkdir(exist_ok=True)
        settings.write_bytes(lod.settings(city))
    # Count each written block once, regardless of how many references use its model.
    geometry = {key: nv.counts() for key in ('near_shapes', 'far_shapes', 'solid_bodies')}
    for said in statics.values():
        for key, numbers in said['geometry'].items():
            for field, amount in numbers.items():
                geometry[key][field] += amount
    geometry['stand_ins'] = told.pop('stand_ins', nv.counts())
    told.update(kind=kind, cells=[c.at for c in block.cells], models=len(models), pictures=len(pictures), geometry=geometry,
                model_bytes=sum(map(len, models.values())), picture_bytes=sum(map(len, pictures.values())),
                surfaces=len({f for f in wanted if wanted[f][0] == 'day'}), left_out=block.skipped, missing=dict(missing), seconds=round(time.time() - begun))
    (folder / 'about.json').write_text(json.dumps(told, indent=1))
    print(json.dumps({k: v for k, v in told.items() if k not in ('cells', 'missing')}), '\nmissing', dict(missing.most_common(8)), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('kind', choices=('pieces', 'merged', 'light', 'melded'))
    parser.add_argument('cells', type=int, nargs=4, metavar=('x', 'y', 'X', 'Y'))
    parser.add_argument('--folder', type=Path, default=Path('local/boston'))
    parser.add_argument('--places', type=Path, help='for melded: what route.py found')
    parser.add_argument('--lean', action='store_true', help='for melded: pictures and detail for a large area, where memory is the limit')
    parser.add_argument('--around', type=int, default=0, metavar='CELLS', help='for melded: cells around the walkable rectangle')
    parser.add_argument('--no-cutouts', action='store_true', help='omit the distant shapes with holes')
    args = parser.parse_args()
    if args.kind == 'melded' and not args.places:
        parser.error('melded needs --places')
    if args.around < 0 or args.kind != 'melded' and (args.around or args.no_cutouts):
        parser.error('--around needs a nonnegative distance; both distance options are for melded')
    bake(args.kind, args.cells[:2], args.cells[2:], args.folder / args.kind, args.places, args.lean, args.around, not args.no_cutouts)
