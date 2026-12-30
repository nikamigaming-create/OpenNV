"""Match the horizon to the road and outcrops in the owner's New Vegas data.

One native segmented draw per block, with the same 16 cell ranges as the
near references. Build the material sheet locally, directly from the BSAs.
Do not publish the sheet or the meshes that point to it.
"""
from collections import defaultdict
from dataclasses import dataclass
import io

import numpy as np
from PIL import Image

from worlds import nif_shapes
from worlds.cinematic.crossing_assets import BSA, norm
from . import airfield, atlas, distance, pavement
from .records import Source, body, fields, text

PAVING = frozenset(pavement.NAMES)
BRIDGE = frozenset((atlas.PIER, 0x23829, atlas.DECK))
SIZE = 2048
GUTTER = 16
PALETTE = 256


@dataclass(frozen=True)
class Panel:
    origin: tuple
    start: tuple
    size: tuple
    period: int

    def map(self, uv):
        at = np.asarray(uv) * self.period - self.start
        if np.min(at) < GUTTER - .001 or np.max(at - self.size) > -GUTTER + .001:
            raise ValueError('UV crosses the texture gutter')
        return (at + self.origin) / SIZE

    def wrap(self, source):
        # Preserve UV tiling across triangles. Wrapping individual vertices
        # would interpolate backwards whenever a face crossed a tile edge.
        tile = np.asarray(source.resize((self.period, self.period), Image.Resampling.LANCZOS))
        x, y = [(np.arange(n) + i) % self.period for i, n in zip(self.start, self.size)]
        return tile[y[:, None], x[None, :]]


def pack(bounds):
    """Stable shelf packing. Include wrapped texels beyond each UV island."""
    for budget in (640, 512, 448, 384, 320, 256, 192, 128):
        pieces = []
        for key, (lo, hi) in bounds.items():
            span = max(1., *(hi - lo))
            period = max(16, 8 * int(budget / span / 8))
            start = (np.floor(lo * period / 4) * 4).astype(int) - GUTTER
            end = (np.ceil(hi * period / 4) * 4).astype(int) + GUTTER
            w, h = map(int, end - start)
            pieces.append((h, w, key, tuple(start), period))
        shelves = [[PALETTE, 0, PALETTE]]
        height, result = PALETTE, {}
        for h, w, key, start, period in sorted(pieces, reverse=True):
            row = next((s for s in shelves if s[2] >= h and s[0] + w <= SIZE), None)
            if row is None:
                if height + h > SIZE or w > SIZE:
                    break
                row = [0, height, h]
                shelves.append(row)
                height += h
            result[key] = Panel((row[0], row[1]), start, (w, h), period)
            row[0] += w
        if len(result) == len(bounds):
            return result
    raise ValueError('Unable to pack native road materials with safe mip gutters')


@dataclass(frozen=True)
class Mesh:
    path: str
    v: np.ndarray
    n: np.ndarray
    uv: np.ndarray
    t: np.ndarray

    def far(self, drawing):
        # Same clockwise heading, pivot and uniform scale as the near REFR.
        c, s = drawing.c, drawing.s
        basis = np.array(((c, -s, 0), (s, c, 0), (0, 0, drawing.scale)))
        first = len(drawing.v)
        drawing.v.extend(self.v @ basis + (drawing.x, drawing.y, drawing.z))
        drawing.shading.append((first, self.n @ (basis / drawing.scale)))
        drawing.uv.extend(self.uv)
        drawing.t.extend(first + self.t)


def models(data, wanted):
    source = Source('FalloutNV.esm', data / 'FalloutNV.esm', (0,))
    remaining = {pavement.DONORS.get(key, key) for key in wanted}
    for _, fid, flags, _, raw, pos, size in source.scan((b'STAT', b'MSTT', b'TREE')):
        if fid not in remaining or flags & 0x20:
            continue
        record = dict(fields(body(raw, flags, pos, size)))
        path = norm(text(record[b'MODL']))
        path = path if path.startswith('meshes/') else 'meshes/' + path
        if fid in wanted:
            yield fid, path
        if pavement.LEAD.get(fid) in wanted:
            yield pavement.LEAD[fid], path
        remaining.remove(fid)
    if remaining:
        raise ValueError(f'Unresolved horizon models {sorted(remaining)}')


def material(shape):
    paths = shape['mat']['tex'][:2]
    if (len(paths) != 2 or not all(paths) or shape['uv'] is None or shape['n'] is None
            or shape['mat']['blend'] or shape['mat'].get('additive')):
        raise ValueError(f'Unsupported horizon material in {shape["name"]}')
    return tuple(norm(nif_shapes.norm(path)) for path in paths)


def select(base, shapes):
    for shape in shapes:
        if shape['hidden']:
            continue
        if base in PAVING and shape['name'].lower().startswith('pitteddecal'):
            continue
        if base == atlas.DECK:
            # The perforated rail, drips and grime use cutout shaders on
            # the near bridge. Keep the opaque wall, curb and pavement.
            if shape['name'].split(':')[-1] not in ('0', '2', '3', '4'):
                continue
        yield shape


class NativeAtlas:
    swatch = PALETTE / SIZE

    def __init__(self, data):
        self.data = data
        archive = BSA(data / 'Fallout - Meshes.bsa')
        source = {}
        bounds = {}
        colors = defaultdict(list)
        for base, path in models(data, PAVING | BRIDGE | set(distance.ROCKS) | airfield.MODELS):
            lod = path[:-4] + '_lod.nif'
            if base not in PAVING and lod in archive.index:
                path = lod
            parts = (pavement.surfaces(base, archive, path, distant=True) if base in PAVING
                     else nif_shapes.read_stream(io.BytesIO(archive.read(path))))
            shapes = list(select(base, parts))
            if not shapes:
                raise ValueError(f'Missing geometry in {path}')
            source[base] = path, shapes
            for shape in shapes:
                key = material(shape)
                uv = shape['uv']
                lo, hi = bounds.get(key, (np.inf, -np.inf))
                bounds[key] = np.minimum(lo, uv.min(0)), np.maximum(hi, uv.max(0))
                col = shape['col']
                colors[key].append(col[:, :3].mean(0) if col is not None else np.ones(3))
        self.panels = pack(bounds)
        # Retail segmented blocks have no vertex colour stream. Preserve
        # the mean vertex tint of each source material in its albedo.
        self.colors = {k: np.mean(values, axis=0) for k, values in colors.items()}
        self.meshes = {}
        for base, (path, shapes) in source.items():
            offset = 0
            faces, uv = [], []
            for shape in shapes:
                faces.append(shape['t'] + offset)
                offset += len(shape['v'])
                uv.append(self.panels[material(shape)].map(shape['uv']))
            self.meshes[base] = Mesh(path, np.vstack([s['v'] for s in shapes]),
                                     np.vstack([s['n'] for s in shapes]), np.vstack(uv), np.vstack(faces))

    def images(self, palettes):
        textures = {}
        for name in ('Fallout - Textures.bsa', 'Fallout - Textures2.bsa'):
            if (self.data / name).is_file():
                archive = BSA(self.data / name)
                textures.update(dict.fromkeys(archive.index, archive))
        for i, palette in enumerate(palettes):
            image = Image.new('RGB', (SIZE, SIZE), (128, 128, 255) if i else (104, 98, 83))
            image.paste(palette, (0, 0))
            for key, panel in self.panels.items():
                path = key[i]
                if path not in textures:
                    raise FileNotFoundError(path)
                with Image.open(io.BytesIO(textures[path].read(path))) as original:
                    pixels = panel.wrap(original.convert('RGB'))
                if not i:
                    pixels = np.rint(pixels * self.colors[key]).clip(0, 255).astype('u1')
                image.paste(Image.fromarray(pixels), panel.origin)
            yield image
