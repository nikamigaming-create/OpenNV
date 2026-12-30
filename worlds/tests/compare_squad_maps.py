"""Measure the two squad campaigns from their compiled exterior paths.

Count floor area in the horizontal plane. Stacked decks count separately.
A connected set of navigation triangles is a pathfinding estimate. The width
of a world, boat routes, scenery and successful in-game travel are separate.
"""
from collections import defaultdict
from dataclasses import dataclass
import argparse
import json
import mmap
from pathlib import Path
import struct

from worlds import plugin_records

METRE = 70.
TRIANGLE = struct.Struct('<6hI')
EXTERNAL = struct.Struct('<IIH')
POINT = struct.Struct('<fff')


@dataclass(frozen=True)
class Floor:
    corners: tuple
    adjacent: tuple

    @property
    def area(self):
        a, b, c = self.corners
        return abs((a[0] - c[0]) * (b[1] - c[1]) - (b[0] - c[0]) * (a[1] - c[1])) * .5 / METRE ** 2


def triangles(form, fields):
    if struct.unpack('<I', fields[b'NVER'])[0] != 11:
        raise ValueError('Unsupported path version')
    _, count, size, external, _, _ = struct.unpack('<6I', fields[b'DATA'])
    points = list(POINT.iter_unpack(fields[b'NVVX']))
    edges = list(EXTERNAL.iter_unpack(fields.get(b'NVEX', b'')))
    if (len(points), len(fields[b'NVTR']), len(edges)) != (count, size * TRIANGLE.size, external):
        raise ValueError('Path count mismatch')
    for i, row in enumerate(TRIANGLE.iter_unpack(fields[b'NVTR'])):
        if min(row[:3]) < 0 or max(row[:3]) >= count:
            raise ValueError('Invalid path vertex')
        neighbours = []
        for side, index in enumerate(row[3:6]):
            if row[-1] & (1 << side):
                if not 0 <= index < external:
                    raise ValueError('Invalid outgoing path')
                _, target, number = edges[index]
                neighbours.append((target, number))
            elif index != -1:
                if not 0 <= index < size:
                    raise ValueError('Invalid local path')
                neighbours.append((form, index))
        yield (form, i), Floor(tuple(points[j] for j in row[:3]), tuple(neighbours))


def networks(path):
    result = defaultdict(dict)
    worlds = {}
    with path.open('rb') as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as db:
        for tag, form, flags, start, size, parents in plugin_records.records(db, tops=(b'WRLD',)):
            if tag not in (b'WRLD', b'NAVM') or flags & 32:
                continue
            fields = dict(plugin_records.fields(plugin_records.body(db, flags, start, size)))
            if tag == b'WRLD':
                worlds[form] = fields[b'EDID'].rstrip(b'\0').decode('ascii')
                continue
            name = worlds[int.from_bytes(parents[1][1], 'little')]
            floors = result[name]
            for key, floor in triangles(form, fields):
                if key in floors:
                    raise ValueError('Repeated triangle')
                floors[key] = floor
    if set(result) != set(worlds.values()) or not result:
        raise ValueError(f'Missing exterior navigation in {path.name}')
    return dict(result)


def islands(floors):
    """Connected components by reciprocal in-game edges, including links between cells."""
    unseen = set(floors)
    groups = []
    while unseen:
        group, pending = [], [unseen.pop()]
        while pending:
            key = pending.pop()
            group.append(floors[key])
            for neighbour in floors[key].adjacent:
                if neighbour not in floors or key not in floors[neighbour].adjacent:
                    raise ValueError(f'Broken return link {key} to {neighbour}')
                if neighbour in unseen:
                    pending.append(neighbour)
                    unseen.remove(neighbour)
        groups.append(group)
    return sorted(groups, key=lambda g: sum(f.area for f in g), reverse=True)


def survey(floors):
    groups = islands(floors)
    points = [p for f in floors.values() for p in f.corners]
    axes = list(zip(*points))
    return dict(triangles=len(floors), islands=len(groups),
                metres=[round((max(axis) - min(axis)) / METRE, 2) for axis in axes[:2]],
                floor_m2=round(sum(f.area for f in floors.values()), 1),
                largest_m2=round(sum(f.area for f in groups[0]), 1))


def comparison(tactics, florida, province):
    country = json.loads(province.read_text(encoding='utf8'))
    if country['Schema'] != 'opennv-shared/world.province/v1.0':
        raise ValueError('Unknown Tactics chart')
    width, height = (country[key] * country['Metres'] for key in ('Width', 'Height'))
    if min(width, height) <= 0:
        raise ValueError('Invalid scale')
    result = {}
    for key, file, size in (('tactics', tactics, (width, height)), ('florida', florida, (height, width))):
        plots = {name: survey(graph) for name, graph in networks(file).items()}
        result[key] = dict(target_metres=size, target_km2=width * height / 1e6, measured_maps=plots,
                           floor_m2=round(sum(item['floor_m2'] for item in plots.values()), 1))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tactics', type=Path)
    parser.add_argument('florida', type=Path)
    parser.add_argument('province', type=Path)
    print(json.dumps(comparison(**vars(parser.parse_args())), indent=2))
