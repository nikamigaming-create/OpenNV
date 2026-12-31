"""Verify the compiled through-road world, its native land and its dependencies."""
from pathlib import Path
from collections import Counter
from itertools import chain
import io
import json
import mmap
import re
import struct
import sys

import numpy as np

from worlds import nif_shapes, plugin_records as plugin
from worlds.crosscountry import highway as road
from worlds.crosscountry import timetable
from worlds.crosscountry import highway_lod, layby, pickup, salvage
from worlds.cinematic.crossing_assets import BSA, norm


def require(ok, message):
    if not ok:
        raise ValueError(message)


def check_pavement(raw, data, name, fields):
    """Check the near material and triangle streams against the owned donor."""
    from worlds.crosscountry import native_horizon, pavement
    base, = [k for k, label in pavement.NAMES.items() if label == name]
    _, path = next(native_horizon.models(data, {base}))
    stock = salvage.Parts(data)
    source = pavement.surfaces(base, stock.meshes, path)
    parts = nif_shapes.read_stream(io.BytesIO(raw))
    require(len(parts) == len(source) and b'bhk' not in raw, f'Extra or missing surface in {name}')
    for part, expected in zip(parts, source, strict=True):
        original = stock.shape(path.removeprefix('meshes/'), expected['name'])
        paths = tuple(map(norm, part['mat']['tex'][:2]))
        require(paths == (norm(original.skin.diffuse), norm(original.skin.normal)), f'Wrong texture on {name}')
        require(not part['hidden'] and np.array_equal(part['t'], expected['t']), f'Wrong faces on {name}')
        for key in ('v', 'uv', 'n'):
            require(np.allclose(part[key], expected[key], rtol=0, atol=.0003), f'Bad {key} stream on {name}')
    v = np.vstack([part['v'] for part in source])
    bounds = tuple([*np.floor(v.min(0)), *np.ceil(v.max(0))])
    require(struct.unpack('<6h', fields[b'OBND']) == bounds, f'Bad bounds on {name}')


def check_pickup(raw, data, fields):
    """Check the actual installed textures, serialized model and wheel positions."""
    stock = salvage.Parts(data)
    assembly = pickup.pickup(stock)
    name = road.roadfleet.CAR.model
    require(raw == assembly.encode('FCHR' + name), 'Unexpected pickup geometry, materials or rig')
    shape = assembly.vertices()
    expected = (*np.floor(shape.min(0)).astype(int), *np.ceil(shape.max(0)).astype(int))
    require(struct.unpack('<6h', fields[b'OBND']) == expected, 'Pickup bounds do not enclose the parts')
    require(set(assembly.joints) == {'FrontL', 'FrontR', 'RearL', 'RearR', 'Speed', 'Range', 'Steering'},
            'Missing script-controlled pickup joints')
    parsed = nif_shapes.read_stream(io.BytesIO(raw))
    hidden = {part['name'] for part in parsed if part['hidden']}
    require(hidden == assembly.unfitted == {f'{k}:{i}' for k in layby.AXLES for i in (2, 3)},
            'Unfitted wheels must start culled')
    require(len(parsed) == len(assembly.receipt), 'Missing or split parts')
    for key in layby.AXLES:
        origin, parts = assembly.joints[key]
        require(len(parts) == 4, f'Missing or doubled wheel on {key}')
        for i in (0, 2):
            tire, rim = parts[i:i+2]
            require(abs(origin[2] + tire.v[:, 2].min()) < .01, f'Bad tire contact {key} {i}')
            radius = np.linalg.norm(tire.v[:, 1:], axis=1)
            lip = np.linalg.norm(rim.v[:, 1:], axis=1).max()
            require(radius.min() < lip < radius.max(), f'Rim does not overlap the bore on {key} {i}')
            require(abs(origin[2] - radius.max()) < .01, f'Bad rolling radius on {key} {i}')
        require(np.ptp(parts[2].v[:, 0]) > np.ptp(parts[0].v[:, 0]) + 4, 'Trail tread too narrow')
    wanted = {norm(p[k]) for p in assembly.receipt for k in ('diffuse', 'normal')}
    require(wanted, 'No material sources on pickup')
    for archive in ('Fallout - Textures.bsa', 'Fallout - Textures2.bsa'):
        reader = BSA(data / archive)
        for texture in wanted.intersection(reader.index):
            dds = reader.read(texture)
            require(dds[:4] == b'DDS ' and len(dds) > 128, f'Invalid source texture {texture}')
            wanted.remove(texture)
    require(not wanted, f'Missing pickup texture files {sorted(wanted)}')
    print(f'Pickup uses {len(parsed) - len(hidden)} fitted parts, {len(hidden)} alternate parts '
          f'and {len(assembly.joints)} moving nodes.')


def surface(raw):
    data = dict(plugin.fields(raw))[b'VHGT']
    require(len(data) == 1096, 'Truncated height samples')
    base, = struct.unpack_from('<f', data)
    grid = np.frombuffer(data, np.int8, 1089, 4).reshape((33, 33)).astype(float)
    grid[:, 0] = base + grid[:, 0].cumsum()
    return grid.cumsum(axis=1)


def check(folder, data):
    meta = json.loads((folder / 'road.json').read_text())
    routes = json.loads((folder / 'routes.json').read_text())
    require(routes == [r.card() for r in timetable.services(meta)], 'Stale departures')
    ids, external, cells, edges = set(), set(), {}, {}
    pieces = 0
    spans = list(road.layout())
    water_at = highway_lod.water_source(spans)
    surface_found = False
    wet = 0
    own = {v: k for k, v in road.route_shop.ids(road.SELF).items()}
    first, port = spans[0].west, spans[-1].east
    strip = road.airfield.Airfield(first, road.WIDTH)
    runway = Counter((base, x, y, z) for base, x, y, z, _, _ in strip.places())
    require(meta['north'] == strip.north and tuple(meta['runway']['threshold']) == strip.threshold,
            'Stale airfield coordinates')
    south = port - road.seaway.LENGTH
    require(port == meta['coast'] and south == meta['south'], 'Stale coast limits')
    both = chain(road.rolling_stock(first, port),
                 road.rolling_stock(port, south, water=True, first=(first - port) // road.BAY))
    stock = {int.from_bytes(r[12:16], 'little'): r[24:] for r in both}
    stacks = {road.SELF + layby.FIRST + s.region.number: s.middle + s.region.bound // 4 for s in spans}
    items = {road.SELF + wheel.form: wheel for wheel in layby.SETS}
    meshes_bsa = BSA(data / 'Fallout - Meshes.bsa')
    item_textures = set()
    meshes = set()
    landmarks = {fid for fid, name in own.items()
                 if name in road.route_shop.coastworks.RECIPES or name in road.route_shop.tidewoods.TREES}
    placed_landmarks = set()
    industry = Counter(name for row in road.industry.SITES for name, *_ in row)
    observed = Counter()
    with (folder / road.PLUGIN).open('rb') as src, mmap.mmap(src.fileno(), 0, access=mmap.ACCESS_READ) as raw:
        for tag, fid, flags, pos, size, parents in plugin.records(raw):
            require(fid not in ids and (tag == b'TES4' or fid >> 24 == 2), f'Unexpected record {fid:08X}')
            ids.add(fid)
            payload = plugin.body(raw, flags, pos, size)
            fields = dict(plugin.fields(payload))
            if tag == b'TES4':
                masters = [v[:-1].decode('ascii') for k, v in plugin.fields(payload) if k == b'MAST']
                require(masters == ['FalloutNV.esm', 'OpenNV.esp'], 'Unexpected highway masters')
            elif tag == b'MISC':
                require(fid in items, f'Unknown service part {fid:08X}')
                wheel = items.pop(fid)
                model = norm(fields[b'MODL'][:-1].decode('ascii'))
                require(model == f'clutter/junk/{wheel.tire.lower()}.nif' and
                        'meshes/' + model in meshes_bsa.index, f'Missing loose tire {model}')
                icon = norm(fields[b'ICON'][:-1].decode('ascii'))
                require(icon == norm(layby.ICON), 'Unexpected wheel icon')
                item_textures.add('textures/' + icon)
                require(struct.unpack('<If', fields[b'DATA']) == (30, wheel.weight), 'Bad wheel value or weight')
            elif tag == b'WATR':
                require(fid == road.SELF + road.route_shop.WATER, 'Unexpected highway water type')
                dnam = fields[b'DNAM']
                require(len(dnam) == 196 and dnam[20:28] == struct.pack('<ff', .85, .95),
                        'Unexpected coastal reflectivity or Fresnel factor')
                require(dnam[184:] == struct.pack('<fff', .875, 1.25, .4), 'Unexpected coastal wave amplitudes')
                surface_found = True
            elif tag == b'CELL' and b'XCLC' in fields:
                x, y = struct.unpack_from('<ii', fields[b'XCLC'])
                level = water_at(x, y)
                if y < port // road.CELL:
                    require(level == road.seaway.SEA, f'No sea at {x}, {y}')
                if level is not None:
                    require(fields[b'DATA'][0] & 2 and struct.unpack('<f', fields[b'XCLW'])[0] == level,
                            f'Near and distant water disagree at {x}, {y}')
                    require(int.from_bytes(fields[b'XCWT'], 'little') == road.SELF + road.route_shop.WATER,
                            f'Missing coastal water type at {x}, {y}')
                    wet += 1
                else:
                    require(not (fields[b'DATA'][0] & 2) and b'XCLW' not in fields and b'XCWT' not in fields,
                            f'Water on a dry road cell {x}, {y}')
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
            elif tag == b'STAT':
                path = fields[b'MODL'].rstrip(b'\0').decode('cp1252')
                require(fid in own and path == f'FCHighway\\{own[fid]}.nif', f'Wrong model for {fid:08X}')
                raw_model = (folder / 'meshes' / path).read_bytes()
                require(raw_model.startswith(b'Gamebryo File Format'), f'Bad NIF header {path}')
                if own[fid] == 'Skiff':
                    for node in (b'Foam', b'SprayPort', b'SprayStarboard', b'Fan', b'RudderL', b'RudderR'):
                        require(node in raw_model, f'Missing moving skiff part {node!r}')
                if fid in landmarks or own[fid] in industry or own[fid] in ('Gangway', 'Pier', 'RailSpan'):
                    require(b'bhkMoppBvTreeShape' in raw_model and b'bhkCollisionObject' in raw_model,
                            f'Missing physical collision {path}')
                if own[fid] == road.roadfleet.CAR.model:
                    check_pickup(raw_model, data, fields)
                elif own[fid] in road.pavement.NAMES.values():
                    check_pavement(raw_model, data, own[fid], fields)
                else:
                    textures = re.findall(rb'textures\\FCHighway\\[\w\\]+\.dds', raw_model, flags=re.I)
                    require(textures, f'Untextured model {path}')
                    for texture in set(textures):
                        with (folder / texture.decode('ascii')).open('rb') as tex:
                            require(tex.read(4) == b'DDS ', f'Bad texture {texture}')
                meshes.add(fid)
            elif tag == b'REFR':
                base = int.from_bytes(fields[b'NAME'], 'little')
                if fid == road.THRESHOLD:
                    require(base == 0x10 and flags & 0x400 and
                            struct.unpack_from('<fff', fields[b'DATA']) == strip.threshold, 'Bad threshold')
                if base in road.airfield.MODELS:
                    key = (base, *struct.unpack_from('<fff', fields[b'DATA']))
                    require(runway[key] > 0 and not flags & 0x400, f'Unexpected runway reference {key}')
                    runway[key] -= 1
                if fid in stock:
                    require(flags & 0x400 and stock.pop(fid) == payload, f'Wrong vehicle part {fid:08X}')
                if fid in stacks or base == layby.STACK:
                    require(fid in stacks and flags & 0x400 and base == layby.STACK, 'Wrong roadside stack')
                    x, y, z = struct.unpack_from('<3f', fields[b'DATA'])
                    require(y - stacks.pop(fid) in layby.LEAD and abs(x + layby.SHOULDER) < 1 and np.isfinite(z),
                            'Stack must be on its shoulder and clear of the sign')
                if base >> 24 == 2:
                    require(base in meshes, f'Missing route model {base:08X}')
                    if base in landmarks:
                        placed_landmarks.add(base)
                    if own[base] in industry:
                        observed[own[base]] += 1
                elif base >> 24:
                    require(base in (0x1000a13, 0x1000a14, 0x1000a15), f'Unexpected cab part {base:08X}')
                else:
                    external.add(base)
                if not flags & 0x400:
                    pieces += 1
            elif tag == b'WRLD':
                external.add(int.from_bytes(fields[b'CNAM'], 'little'))
                for key in (b'NAM2', b'NAM3'):
                    water = int.from_bytes(fields[key], 'little')
                    require(water in ids and water == road.SELF + road.route_shop.WATER, 'Missing WATR')
    require(surface_found and wet > 0, 'Missing water material or coverage')
    require(not stock, f'Missing vehicle parts {len(stock)}')
    require(road.THRESHOLD in ids and not runway.total(), 'Missing airfield references')
    require(not stacks and not items, 'Missing roadside stock or service item')
    for name in ('Fallout - Textures.bsa', 'Fallout - Textures2.bsa'):
        archive = BSA(data / name)
        for key in list(item_textures.intersection(archive.index)):
            require(archive.read(key)[:4] == b'DDS ', 'Damaged wheel icon')
            item_textures.remove(key)
    require(not item_textures, 'Missing wheel icon')
    require(meshes == set(own), 'Incomplete route models')
    require(landmarks and placed_landmarks == landmarks, 'Incomplete waterfront')
    require(observed == industry, f'Wrong road industries {industry - observed} missing, {observed - industry} extra')
    expected = {(x, y) for x in range(-road.WIDTH, road.WIDTH)
                for y in range(south // road.CELL, strip.north // road.CELL)}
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
    print(f'Highway: {len(cells)} exterior cells, {wet} with water. All shared edges match. {pieces} roadside and road references. '
          f'{len(found)} owned forms resolved.')


if __name__ == '__main__':
    check(Path(sys.argv[1]), Path(sys.argv[2]))
