"""Recheck local art without repeating the procedural mesh generators.

The optional receipt contains one digest. It holds no records, file names
or measurements. Only a full build that matched the local art may create
it. All records including placements are written from source on every run.
"""
from dataclasses import dataclass
from hashlib import sha256
import struct
import sys

import numpy as np

RECEIPT = '.squad-model-receipt'


def fingerprint(source, art, inputs):
    """Use content and relative names. A time stamp alone can miss a change."""
    stamp = sha256(f'High Water 1 {sys.version_info[:3]} {np.__version__}'.encode('ascii'))
    scripts = [p for p in source.rglob('*.py')
               if 'trials' not in p.relative_to(source).parts or p.name in ('miami_wire.py', 'model_receipt.py')]
    for root, files in ((source, scripts), (art, inputs)):
        for path in sorted(files):
            if path.is_symlink() or not path.is_file():
                raise ValueError('Expected regular High Water inputs')
            stamp.update(path.relative_to(root).as_posix().encode('utf8') + b'\0')
            digest = sha256()
            with path.open('rb') as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b''):
                    digest.update(block)
            stamp.update(digest.digest())
    return stamp.hexdigest().encode('ascii') + b'\n'


class Receipt:
    def __init__(self, source, art, inputs):
        self.path = art.parent / RECEIPT
        self.source, self.art, self.inputs = source, art, inputs
        self.expected = self.compute()
        try:
            self.verify()
        except FileNotFoundError:
            self.reuse = False
        else:
            self.reuse = True

    def compute(self):
        return fingerprint(self.source, self.art, self.inputs())

    def verify(self):
        if self.path.is_symlink():
            raise ValueError('Unexpected link in place of a High Water receipt')
        with self.path.open('rb') as stream:
            if stream.read(len(self.expected) + 1) != self.expected:
                raise ValueError('High Water inputs changed or receipt malformed. Remeasure without HW_SQUAD_RECEIPT.')

    def finish(self):
        if self.compute() != self.expected:
            raise RuntimeError('High Water inputs changed during the build')
        if self.reuse:
            self.verify()
        else:
            with self.path.open('xb') as stream:
                stream.write(self.expected)


@dataclass(frozen=True)
class Measurements:
    city: dict
    town: dict
    grove: dict
    tiles: dict


def measurements(models, records):
    """Decode only the verified dimensions and sparse tile grid. No form,
    master index, package, or script from the previous mod is carried over.
    """
    import land
    from kit.people import fields

    glades = land.swampland
    remaining = dict(models)

    def group(first, stem, *, city=False):
        key, values = first & 0xffffff, {}
        while key in remaining:
            kind, edid, model, raw = remaining.pop(key)
            name = edid.removesuffix(b'\0').decode('ascii').removeprefix(stem)
            if (not name or name in values or edid != (stem + name).encode('ascii') + b'\0'
                    or model != f'HighWater\\{name}.nif\0'.encode('ascii')
                    or not city and kind != b'STAT'):
                raise ValueError('Unexpected High Water model identity')
            numbers = struct.unpack('<6h', raw)
            bounds = numbers[:3], numbers[3:]
            values[name] = (kind.decode('ascii'), bounds) if city else bounds
            key += 1
        if not values:
            raise ValueError('Missing High Water model group')
        return values

    city = group(land.THINGS, land.KEY, city=True)
    town = group(land.TOWN, land.KEY)
    grove = group(glades.THINGS, glades.KEY)
    low = group(glades.TILES, glades.KEY)
    if remaining or list(town) != list(land.deco.models()) or list(low) != [f'Low{i}' for i in range(len(low))]:
        raise ValueError('Unexpected High Water model order')

    # Low vegetation also extends past the central grid. Empty squares have
    # no model, so a simple square of consecutive tile IDs will be wrong.
    first = (glades.SCATTERED + glades.LOW) & 0xffffff
    wide = 2 * glades.swamp.HALF / glades.swamp.TILES
    grid = {}
    for tag, form, flags, body in records:
        n = (form & 0xffffff) - first
        if not 0 <= n < len(low):
            continue
        parts = dict(fields(body))
        if tag != b'REFR' or flags or n in grid or set(parts) != {'NAME', 'DATA'}:
            raise ValueError('Unexpected High Water vegetation placement')
        base, = struct.unpack('<I', parts['NAME'])
        if (base & 0xffffff) != ((glades.TILES + n) & 0xffffff):
            raise ValueError('Unexpected High Water vegetation model')
        xy = struct.unpack('<6f', parts['DATA'])[:2]
        tile = tuple(round((v / glades.UNIT + glades.swamp.HALF) / wide - .5) for v in xy)
        x, y = glades.tile_center(*tile)
        if parts['DATA'] != struct.pack('<6f', x * glades.UNIT, y * glades.UNIT, 0, 0, 0, 0):
            raise ValueError('Vegetation off the grid')
        grid[n] = tile
    if len(grid) != len(low) or [grid[n] for n in range(len(low))] != sorted(set(grid.values())):
        raise ValueError('Missing or unordered High Water vegetation')
    return Measurements(city, town, grove, {grid[n]: bounds for n, bounds in enumerate(low.values())})
