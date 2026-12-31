"""Read the cells of built worlds for a spatial, source-only QA report.

Summaries, never a substitute for motion or play evidence. Plugins are
inspected independently. A master or another plugin can override a record.
The reference grid uses placement origins and does not model mesh bounds.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass, field
import json
import math
import mmap
from pathlib import Path
import struct

import numpy as np

from ..plugin_records import records, fields, body
from .grid import heights, CELL

TAGS = (b'WRLD', b'CELL')
PLACED = {b'REFR', b'ACHR', b'ACRE'}
DIVISIONS = 4
STEP = CELL // DIVISIONS


def word(value):
    return value.rstrip(b'\0').decode('cp1252', 'replace')


def member(parents, number):
    for kind, label in reversed(parents):
        if kind == number:
            return int.from_bytes(label, 'little')
    return None


def edges(values):
    return tuple(np.ascontiguousarray(row) for row in
                 (values[:, 0], values[0], values[:, -1], values[-1]))


def terrain(row):
    if len(row.get(b'VHGT', b'')) < 1093:
        raise ValueError('LAND without complete heights')
    h = heights(row[b'VHGT'])
    if not np.isfinite(h).all():
        raise ValueError('Nonfinite LAND')
    values = [h[:, :, None]]
    for tag, dtype in ((b'VCLR', 'u1'), (b'VNML', 'i1')):
        if tag in row:
            a = np.frombuffer(row[tag], dtype).reshape(33, 33, 3)
        else:
            a = np.full((33, 33, 3), np.nan)
        values.append(a)
    return (int(h.min()), int(h.max())), edges(np.concatenate(values, axis=2).astype('f4'))


def junctions(cells):
    """Report both ends. Compare channels only where both are present."""
    pairs = 0
    for (x, y), here in cells.items():
        if not here.edges:
            continue
        for k, pos in enumerate(((x+1, y), (x, y+1))):
            there = cells.get(pos)
            if there is None or not there.edges:
                continue
            pairs += 1
            gap = np.abs(here.edges[k+2] - there.edges[k])
            for slot, channel in enumerate((gap[:, :1], gap[:, 1:4], gap[:, 4:])):
                if not np.isfinite(channel).all():
                    continue
                worst = int(math.ceil(float(channel.max())))
                for square in (here, there):
                    square.seams[slot] = max(square.seams[slot], worst)
    return pairs


@dataclass
class Square:
    title: str = ''
    form: int = 0
    relief: tuple = ()
    edges: tuple = ()
    seams: list = field(default_factory=lambda: [-1, -1, -1])
    objects: int = 0
    actors: int = 0
    inactive: int = 0
    overlaps: int = 0
    water: float | None = None
    plots: Counter = field(default_factory=Counter)

    def output(self, x, y):
        bins = [self.plots[i] for i in range(DIVISIONS**2)]
        return [x, y, self.form, self.objects, self.actors, self.inactive, self.overlaps,
                *self.seams, *(self.relief or (None, None)), self.water, self.title,
                bins if any(bins) else None]


HEAD = ['x', 'y', 'form', 'objects', 'actors', 'inactive', 'overlaps',
        'heightGap', 'colourGap', 'normalGap', 'low', 'high', 'water', 'title', 'plots']

def inspect(plugin):
    """Resolve permanent references by their actual location, not the always cell."""
    spaces, cells = {}, {}
    outdoors, rooms = defaultdict(dict), {}
    unassigned, missing = Counter(), Counter()
    extra = {}
    positions = {}
    summaries = {}
    external = []
    with plugin.open('rb') as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as data:
        # A persistent reference can name a grid cell that occurs later.
        for tag, fid, flags, at, size, parents in records(data, tops=TAGS):
            if tag not in TAGS or flags & 32:
                continue
            record = dict(fields(body(data, flags, at, size)))
            label = word(record.get(b'EDID', b''))
            if tag == b'WRLD':
                spaces[fid] = label or f'World {fid:08X}'
                continue
            world = member(parents, 1)
            title = word(record.get(b'FULL', b'')) or label
            if world is None:
                cells[fid] = (None, None)
                rooms[fid] = Square(title=title or f'Room {fid:08X}', form=fid)
                continue
            if b'XCLC' not in record:
                cells[fid] = (world, None)
                continue
            pos = struct.unpack_from('<ii', record[b'XCLC'])
            cells[fid] = world, pos
            if pos in outdoors[world]:
                raise ValueError(f'Two cells at {pos} in {world:08X}')
            square = outdoors[world][pos] = Square(title=title, form=fid)
            if b'XCLW' in record:
                depth = struct.unpack_from('<f', record[b'XCLW'])[0]
                if math.isfinite(depth) and abs(depth) < 1e7:
                    square.water = depth

        for tag, fid, flags, at, size, parents in records(data, tops=TAGS):
            if (tag not in PLACED and tag != b'LAND') or flags & 32:
                continue
            key = member(parents, 6)
            if key not in cells:
                unassigned[tag.decode()] += 1
                continue
            world, pos = cells[key]
            row = dict(fields(body(data, flags, at, size)))
            if tag == b'LAND':
                if world is None or pos is None or b'VHGT' not in row:
                    missing['LAND'] += 1
                else:
                    cell = outdoors[world][pos]
                    if cell.relief:
                        raise ValueError(f'Duplicate LAND at {pos} in {world:08X}')
                    cell.relief, cell.edges = terrain(row)
                continue
            if len(row.get(b'DATA', b'')) < 24 or b'NAME' not in row:
                missing[tag.decode()] += 1
                continue
            placement = struct.unpack_from('<6f', row[b'DATA'])
            if not all(math.isfinite(v) for v in placement):
                raise ValueError(f'Nonfinite placement {fid:08X}')
            x, y = placement[:2]
            if world is None:
                cell = rooms[key]
            else:
                here = math.floor(x / CELL), math.floor(y / CELL)
                cell = outdoors[world].get(here)
                if cell is None:
                    # Some always-loaded travel markers are outside built LAND.
                    # Expose that as a separate count without inventing cells.
                    space = spaces.get(world, f'{world:08X}')
                    unassigned[space] += 1
                    external.append([space, *here, f'{fid:08X}', bool(flags & 0x800)])
                    continue
            if flags & 0x800:
                cell.inactive += 1
                continue
            if tag == b'REFR':
                cell.objects += 1
            else:
                cell.actors += 1
            if world is not None:
                cell.plots[math.floor(x / STEP) % 4 + 4 * (math.floor(y / STEP) % 4)] += 1
            if tag == b'REFR':
                # Same base, transform and scale. Conditional, disabled or
                # swapped references still need a visual check in the game.
                token = (cell.form, row[b'NAME'], row[b'DATA'][:24], row.get(b'XSCL', b'\0\0\x80?'))
                twin = positions.setdefault(token, fid)
                if twin != fid:
                    cell.overlaps += 1
                    extra.setdefault(f'{cell.form:08X}', []).append(
                        [f'{twin:08X}', f'{fid:08X}', f'{int.from_bytes(row[b"NAME"], "little"):08X}',
                         *[round(v, 2) for v in placement[:3]]])

        for world, group in outdoors.items():
            title = spaces.get(world, f'World {world:08X}')
            if title in summaries:
                title += f' ({world:08X})'
            summaries[title] = dict(pairs=junctions(group),
                                    cells=[cell.output(x, y) for (x, y), cell in sorted(group.items())])
    if rooms:
        summaries['Interiors'] = dict(pairs=0, cells=[cell.output(None, None) for cell in rooms.values()])
    return dict(file=plugin.name, size=plugin.stat().st_size, worlds=summaries,
                unassigned=unassigned, missing=missing, candidates=extra, external=external)


def run(plugins, target):
    if target.suffix != '.json':
        raise ValueError('Expected a JSON report')
    result = dict(fields=HEAD, areas={})
    for key, source in plugins:
        if key in result['areas']:
            raise ValueError(f'Duplicate label {key}')
        area = inspect(Path(source))
        result['areas'][key] = area
        rows = [row for group in area['worlds'].values() for row in group['cells']]
        print(key, len(rows), 'cells and rooms,', sum(r[6] for r in rows), 'possible duplicates,',
              sum(r[7] > 0 for r in rows), 'height,', sum(r[8] > 0 for r in rows), 'colour,',
              sum(r[9] > 0 for r in rows), 'normal edges', 'unassigned', sum(area['unassigned'].values()),
              'missing', sum(area['missing'].values()), flush=True)
    target.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':'), allow_nan=False),
                      encoding='utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('plugins', nargs='+', help='label=local plugin')
    args = parser.parse_args()
    run((entry.split('=', 1) for entry in args.plugins), args.output)
