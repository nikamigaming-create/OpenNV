"""Verify the compiled through-road world, its native land and its dependencies."""
from pathlib import Path
import json
import mmap
import struct
import sys

import numpy as np

from worlds import plugin_records as plugin
from worlds.crosscountry import highway as road


def require(ok, message):
    if not ok:
        raise ValueError(message)


def surface(raw):
    data = dict(plugin.fields(raw))[b'VHGT']
    require(len(data) == 1096, 'Truncated height samples')
    base, = struct.unpack_from('<f', data)
    grid = np.frombuffer(data, np.int8, 1089, 4).reshape((33, 33)).astype(float)
    grid[:, 0] = base + grid[:, 0].cumsum()
    return grid.cumsum(axis=1)


def check(folder, data):
    meta = json.loads((folder / 'road.json').read_text())
    ids, external, cells, edges = set(), set(), {}, {}
    pieces = 0
    spans = list(road.layout())
    stock = {int.from_bytes(r[12:16], 'little'): r[24:] for r in
             road.rolling_stock(spans[0].west, spans[-1].east)}
    with (folder / road.PLUGIN).open('rb') as src, mmap.mmap(src.fileno(), 0, access=mmap.ACCESS_READ) as raw:
        for tag, fid, flags, pos, size, parents in plugin.records(raw):
            require(fid not in ids and (tag == b'TES4' or fid >> 24 == 2), f'Unexpected record {fid:08X}')
            ids.add(fid)
            payload = plugin.body(raw, flags, pos, size)
            fields = dict(plugin.fields(payload))
            if tag == b'TES4':
                masters = [v[:-1].decode('ascii') for k, v in plugin.fields(payload) if k == b'MAST']
                require(masters == ['FalloutNV.esm', 'OpenNV.esp'], 'Unexpected highway masters')
            elif tag == b'CELL' and b'XCLC' in fields:
                x, y = struct.unpack_from('<ii', fields[b'XCLC'])
                require(parents[-1] == (5, struct.pack('<hh', y // 8, x // 8)), 'Cell in wrong sub-block')
                require(parents[-2] == (4, struct.pack('<hh', y // 32, x // 32)), 'Cell in wrong block')
                cells[fid] = (x, y)
            elif tag == b'LAND':
                cell = cells[int.from_bytes(parents[-1][1], 'little')]
                require(cell not in edges, f'Two landscapes for {cell}')
                h = surface(payload)
                edges[cell] = h[:, 0].copy(), h[:, -1].copy(), h[0].copy(), h[-1].copy()
                for key, value in plugin.fields(payload):
                    if key in (b'BTXT', b'ATXT'):
                        external.add(int.from_bytes(value[:4], 'little'))
            elif tag == b'REFR':
                base = int.from_bytes(fields[b'NAME'], 'little')
                if fid in stock:
                    require(flags & 0x400 and stock.pop(fid) == payload, f'Wrong vehicle part {fid:08X}')
                if base >> 24:
                    require(base in (0x1000a13, 0x1000a14, 0x1000a15), f'Unexpected cab part {base:08X}')
                else:
                    external.add(base)
                if not flags & 0x400:
                    pieces += 1
            elif tag == b'WRLD':
                external.add(int.from_bytes(fields[b'CNAM'], 'little'))
    require(not stock, f'Missing vehicle parts {len(stock)}')
    expected = {(x, y) for x in range(-road.WIDTH, road.WIDTH)
                for y in range(spans[-1].east // road.CELL, spans[0].west // road.CELL)}
    require(len(cells) == len(edges) == meta['cells'] and set(edges) == expected, 'Incomplete or duplicate cells')
    require(pieces == meta['placed'], 'Placed object count mismatch')
    for (x, y), (left, right, lower, upper) in edges.items():
        if (x + 1, y) in edges:
            require(np.array_equal(right, edges[x + 1, y][0]), f'East seam {x}, {y}')
        if (x, y + 1) in edges:
            require(np.array_equal(upper, edges[x, y + 1][2]), f'North seam {x}, {y}')
    with (data / 'FalloutNV.esm').open('rb') as src, mmap.mmap(src.fileno(), 0, access=mmap.ACCESS_READ) as raw:
        found = {fid for tag, fid, flags, *_ in plugin.records(raw) if fid in external and not flags & 0x20}
    require(external == found, f'Missing base-game forms {sorted(external - found)}')
    print(f'Highway: {len(cells)} exterior cells. All shared edges match. {pieces} roadside and road references. '
          f'{len(found)} owned forms resolved.')


if __name__ == '__main__':
    check(Path(sys.argv[1]), Path(sys.argv[2]))
