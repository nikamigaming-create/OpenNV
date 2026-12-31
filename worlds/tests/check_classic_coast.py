"""Audit offshore links against the assembled LAND records and cell water heights."""
import math
import mmap
from pathlib import Path
import struct
import sys

import numpy as np

from worlds import plugin_records as plugin
from worlds.classic.ground import CELL, SEA
from worlds.classic.source import Land, M
from worlds.tests.check_highway import require, surface


def links(land):
    parents = {p['name']: p for p in land.said['places'] if p.get('sea') and 'of' not in p}
    for district in land.said['places']:
        if district.get('of') not in parents:
            continue
        parent = parents[district['of']]
        a, b = (np.array(land.world(p['at'])) for p in (parent, district))
        distance = float(np.linalg.norm(b - a))
        require(distance > 0, f"Overlapping districts in {parent['name']}")
        side = np.array([b[1] - a[1], a[0] - b[0]]) / distance
        positions = np.linspace(a, b, 1 + math.ceil(distance / (M / 2)))
        # Both edges of a four metre walk and the centre, every half metre.
        yield district['name'], distance / M, np.concatenate([positions + n*side*M for n in (-2, 0, 2)])


def check(path):
    land = Land('fallout-2')
    crossings = list(links(land))
    require(crossings, 'No offshore districts')
    wanted = {tuple(map(int, point // CELL)) for _, _, points in crossings for point in points}
    cells, surface_by_xy, ocean = {}, {}, set()
    world = None
    with path.open('rb') as file, mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as raw:
        for tag, fid, flags, pos, size, parents in plugin.records(raw, tops=(b'WRLD',)):
            if tag == b'WRLD':
                data = dict(plugin.fields(plugin.body(raw, flags, pos, size)))
                if data[b'EDID'].rstrip(b'\0') == b'FCF2':
                    require(world is None, 'Duplicate world')
                    require(struct.unpack('<ff', data[b'DNAM'])[1] == SEA, 'Wrong world water level')
                    world = fid
                continue
            if world is None or (1, struct.pack('<I', world)) not in parents:
                continue
            if tag == b'CELL':
                data = dict(plugin.fields(plugin.body(raw, flags, pos, size)))
                if b'XCLC' not in data:
                    continue
                xy = struct.unpack_from('<ii', data[b'XCLC'])
                if xy not in wanted:
                    continue
                cells[fid] = xy
                if data[b'DATA'][0] & 2:
                    require(struct.unpack('<f', data[b'XCLW'])[0] == SEA, f'Wrong water at {xy}')
                    ocean.add(xy)
            elif tag == b'LAND':
                xy = cells.get(int.from_bytes(parents[-1][1], 'little'))
                if xy is not None:
                    require(xy not in surface_by_xy, f'Duplicate terrain at {xy}')
                    surface_by_xy[xy] = 8 * surface(plugin.body(raw, flags, pos, size))
    require(set(surface_by_xy) == wanted, f'Missing terrain at {wanted - set(surface_by_xy)}')
    require(ocean, 'No wet cell along any crossing')
    for xy, array in surface_by_xy.items():
        require((array.min() < SEA) == (xy in ocean), f'Incorrect wet flag {xy}')
    for name, metres, points in crossings:
        clearance = math.inf
        for x, y in points:
            xy = (int(x // CELL), int(y // CELL))
            u, v = int(x % CELL // 128), int(y % CELL // 128)
            corners = surface_by_xy[xy][v:v+2, u:u+2]
            require(corners.min() > SEA, f'{name} submerged at {x:.1f}, {y:.1f}')
            require(np.ptp(corners) <= 32, f'{name} slope at {x:.1f}, {y:.1f}')
            clearance = min(clearance, (corners.min() - SEA) / M)
        print(f'{name} {metres:.1f} m, {len(points)} samples, at least {clearance:.2f} m above water')
    print(f'{len(crossings)} links in {len(wanted)} compiled cells')


if __name__ == '__main__':
    check(Path(sys.argv[1]))
