"""Build the optional through road. One exterior world with a single continuous grade.

The eight original surveys run west to east along negative Y. The hardtop,
the rider's path and the collision surface use the same socket measurements.
The regional plugins keep their own towns, quests and branch roads.
"""
from collections import defaultdict
from dataclasses import dataclass
import json
import math
from pathlib import Path
import random
from types import SimpleNamespace

import numpy as np

from .atlas import (CELL, DECK, DECK_Z, M, REGIONS, Surface, THREE, FULL, WHOLE,
                    bridge_supports, highway_joint, road_models)
from .landforms import FOLIAGE, fade
from .records import P, children, group, rec, ref, sub
from .roadside import STYLE
from . import airfield, industry, layby, pavement, rail, roadfleet, route_shop, seaway

PLUGIN = 'FCHighway.esp'
WORLD = 'FCHighway'
SELF = 2 << 24
WIDTH = 3
SCRIPT = 'NVSE/user_defined_functions/FCHighway'
SPACING = 128
START, FINISH = SELF + 0x805, SELF + 0x806
PIER = SELF + 0x807
DEPOT = SELF + 0x808
THRESHOLD = SELF + 0x809
PARKING = SELF + 0x80a
FOOT = SELF + 0x80b
BAY = 2 * CELL
BAY_BASE = 0x4000
BAY_STRIDE = 16
STOW = -12000


def rolling_stock(west, east, *, water=False, first=0):
    """Stream the cab, wheel and physical floor with the terrain they traverse.

    Moving a persistent static inside a world does not move its streaming
    origin. Give each pair of rows a render and collision set, loaded by
    the normal exterior grid. Only the occupied bay is at road level.
    """
    objects = route_shop.ids(SELF)
    deck = 0x1000a13
    parts = [(5, objects['Skiff']), (6, deck)] if water else [
        (0, 0x1000a14), (1, 0x1000a15), (2, deck), (3, objects['Kestrel']), (4, deck)]
    if not water:
        for v in roadfleet.FLEET:
            parts += [(v.slot, objects[v.model]), (v.slot + 1, deck)]
        parts += [(rail.SLOT, objects[rail.MODEL]), (rail.SLOT + 1, deck)]
    slots = [offset for offset, _ in parts]
    if len(set(slots)) != len(slots) or min(slots) < 0 or max(slots) >= BAY_STRIDE:
        raise ValueError('Overlapping or unallocated vehicle slots')
    for n, high in enumerate(range(west, east, -BAY)):
        if high - BAY < east:
            raise ValueError('Incomplete vehicle bay')
        i = SELF + BAY_BASE + (n + first) * BAY_STRIDE
        if i + BAY_STRIDE > SELF + 0x10000:
            raise ValueError('Too many vehicle bays')
        for offset, model in parts:
            # The track can be three columns east of the road. Stream the
            # train from a cell no farther than one column from either bend.
            home = (CELL + 512 if offset in (rail.SLOT, rail.SLOT + 1) else -150, high - CELL // 2, STOW)
            yield ref(i + offset, model, home, 180, persist=True)


@dataclass(frozen=True)
class Stretch:
    region: object
    middle: int

    @property
    def west(self):
        return self.middle + self.region.bound

    @property
    def east(self):
        return self.middle - self.region.bound


def layout(regions=REGIONS):
    half = sum(r.bound for r in regions)
    at = half
    for r in regions:
        if r.bound % CELL:
            raise ValueError(f'Socket is between cells in {r.name}')
        yield Stretch(r, at - r.bound)
        at -= 2 * r.bound
    if at != -half:
        raise ValueError('Highway is not centred')


def join(surface):
    """Blend the outer shoulders to the same contour on both sides of every joint."""
    x = np.arange(surface.heights.shape[1])[None, :] * 128 + surface.x0 - 128
    to_end = surface.r.bound - np.abs(surface.axis[:, None])
    weight = fade((to_end - 256) / (CELL * 1.5))
    profile = np.rint(highway_joint(x) / 8)
    surface.heights[:] = np.rint(weight * surface.heights + (1 - weight) * profile)
    # A continuous, quantized wheel contact surface. Keep the excavated
    # river under the actual bridge and meet both deck abutments at grade.
    lateral = np.abs(x - surface.main[:, None])
    blend = 1 - fade((lateral - 384) / 128)
    if surface.r.bridge is not None:
        span = np.abs(surface.axis[:, None] - surface.r.bridge)
        blend *= fade((span - 2048) / 512)
    pavement.regrade(surface)
    grade = np.rint(surface.level[:, None] / 8)
    surface.heights[:] = np.rint(surface.heights + blend * (grade - surface.heights))
    surface.color[:] = np.rint(weight[..., None] * surface.color + (1 - weight[..., None]) * 183)
    track = rail.cut(surface)
    surface.industry = industry.grade(surface)
    return track


def hardtop(t, last):
    # Adjacent surveys own one copy of each shared end socket. Side junctions
    # are plain pavement until the corresponding branches are connected.
    lead = {flat.y: ramp.yaw for flat, ramp, _ in pavement.approaches(t)}
    for p in t.parts:
        if p.y == -t.r.bound and not last:
            continue
        if p.y in lead:
            yield pavement.LEAD[p.base], p.x, p.y, p.z, lead[p.y], 1.
            continue
        if t.r.bridge is not None and abs(p.y - t.r.bridge) <= 2 * M:
            for offset in (-256, 256):
                yield DECK, 0, p.y + offset, p.z + DECK_Z, 90, 1
        else:
            for model, x, y, z, yaw, scale in road_models(p):
                if model in (*THREE.values(), FULL):
                    model, yaw = WHOLE, 90
                yield model, x, y, z, yaw, scale
    if t.r.bridge is not None:
        for pier in bridge_supports(t.r):
            yield (*pier, 1.)
        for side in (-1, 1):
            for end in (-1, 1):
                yield 0x23829, side * 332, t.r.bridge + end * 2688, t.r.ridge + 42, (0 if side > 0 else 180), 1


def verge(t):
    r = t.r
    rng = random.Random(r.seed)
    plants, stone, density = STYLE[r.number - 1]
    for y in range(-r.bound + 768, r.bound, 384):
        if r.bridge and abs(y - r.bridge) < 3200:
            continue
        x, _ = t.route(y)
        for side in (-1, 1):
            east = x + side * rng.uniform(630, 3950)
            if rng.random() < .48 + density:
                item = rng.choice(plants), east, y, t.ground(east, y) - 8, rng.randrange(360), rng.uniform(.73, 1.25)
                if rail.clear(t, east, y, 480) and not industry.reserved(t.industry, east, y, 480):
                    yield item
            if rng.random() < density:
                east = x + side * rng.uniform(2350, 8000)
                floor = min(t.ground(east + 590 * math.cos(a), y + 590 * math.sin(a))
                            for a in (i * math.pi / 8 for i in range(16)))
                item = rng.choice(stone), east, y, floor - 110, rng.randrange(360), rng.uniform(.8, 1.15)
                if rail.clear(t, east, y, 1030) and not industry.reserved(t.industry, east, y, 1030):
                    yield item


def markers(t, objects):
    n = t.r.number - 1
    for y, label in ((t.r.bound - 3990, 'Gate'), (t.r.bound // 4, 'Next')):
        centre, _ = t.route(y)
        x = centre - 720
        yield objects[f'{label}{n}'], x, y, t.ground(x, y), 180, 1.45


def emit(folder, name, text):
    raw = (text.strip() + '\n').replace('\n', '\r\n').encode('cp1252')
    if len(raw) > 24500 or max(map(len, raw.splitlines())) > 450:
        raise ValueError(f'Highway script exceeds compiler limit: {name}')
    path = folder / (name + '.txt')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)


def sample_path(s, t):
    """From the western joint to the eastern joint, inclusive."""
    y = np.arange(s.region.bound, -s.region.bound - 1, -SPACING)
    return np.stack((np.interp(y, t.axis, t.main), np.interp(y, t.axis, t.level)), axis=1)


def path_functions(folder, samples, stretches, *, prefix='', spacing=SPACING, block=256):
    """Short interpolation scripts for changing sections. Flat straight runs cost a single test."""
    lines = ['float fY', 'int iAxis', 'ref rPart', 'begin function {fY, iAxis}']
    for i, offset in enumerate(range(0, len(samples) - 1, block)):
        points = samples[offset:offset + block + 1]
        high = stretches[0].west - offset * spacing
        low = high - (len(points) - 1) * spacing
        lines.append(f'    {"elseif" if i else "if"} fY >= ({low})')
        lines.append(f'        let rPart := CompileScript "FCHighway/{prefix}Grade{i}.txt"')
        parts = ['float fAt', 'int iAxis', 'begin function {fAt, iAxis}']
        for axis in range(2):
            parts.append('    if iAxis == 0' if not axis else '    else')
            values = np.round(points[:, axis], 3)
            slopes = np.diff(values)
            starts = [0, *(np.nonzero(abs(np.diff(slopes)) > .001)[0] + 1)]
            for n, (left, right) in enumerate(zip(starts, [*starts[1:], len(values) - 1])):
                v = values[left]
                d = (values[right] - v) / ((right - left) * spacing)
                formula = '(' + f'{v:.3f}'.rstrip('0').rstrip('.') + ')'
                if d:
                    formula += f' + ({d:.9f}) * (fAt - {left * spacing})'
                parts += [f'        {"elseif" if n else "if"} fAt <= {right * spacing}',
                          f'            SetFunctionValue ({formula})']
            parts.append('        endif')
        parts += ['    endif', 'end']
        emit(folder, f'{prefix}Grade{i}', '\n'.join(parts))
        lines.append(f'        SetFunctionValue (Call rPart (({high}) - fY) iAxis)')
    lines += ['    endif', 'end']
    emit(folder, prefix + 'Path', '\n'.join(lines))
    if prefix:
        return
    where = ['float fY', 'begin function {fY}']
    for i, s in enumerate(stretches):
        where += [f'    {"elseif" if i else "if"} fY >= ({s.east})',
                  f'        SetFunctionValue {s.region.number}']
    emit(folder, 'Region', '\n'.join(where + ['    endif', 'end']))


def world_header(south, north):
    """The highway and its optional parking references share one world."""
    world = sub('EDID', WORLD) + sub('FULL', 'The Long Haul') + sub('CNAM', 0x8809b)
    world += sub('NAM2', SELF + route_shop.WATER) + sub('NAM3', SELF + route_shop.WATER)
    # Match the sea floor and shore flags used by King Tide. Keep far land
    # enabled here because the Atlantic and the road share their horizon.
    world += sub('NAM4', P('<f', seaway.SEA)) + sub('DNAM', P('<2f', -1024, seaway.SEA))
    world += sub('DATA', b'\x80')
    world += sub('NAM0', P('<2f', -WIDTH * CELL, south)) + sub('NAM9', P('<2f', WIDTH * CELL, north))
    return world


def match_normals(north, bottom, south, top):
    """Both LAND records shade the same edge from the two real neighbouring rows.

    The top or bottom of a through-road stretch need not coincide with the
    edge of its original, larger terrain survey. Keep those local offsets.
    """
    def edge(surface, local):
        j = (local - surface.y0) // SPACING + 1
        i = (-WIDTH * CELL - surface.x0) // SPACING + 1
        count = 2 * WIDTH * CELL // SPACING + 1
        rows = surface.heights[j-1:j+2, i-1:i+count+1]
        if rows.shape != (3, count+2):
            raise ValueError('Missing terrain samples either side of road join')
        return rows, surface.normals[j-1, i-1:i-1+count]

    high, upper = edge(north, bottom)
    low, lower = edge(south, top)
    if not np.array_equal(high[1, 1:-1], low[1, 1:-1]):
        raise ValueError(f'Height discontinuity at road join {bottom}, {top}')
    stitched = np.stack((low[0], high[1], high[2]))
    upper[:] = lower[:] = Surface.make_normals(SimpleNamespace(heights=stitched))[0]


def river_level(region, row):
    """Local cell row, shared by the attached cells and the terrain LOD."""
    if region.water > -4096 and abs((row + .5) * CELL - region.bridge) < 6000:
        return region.water
    return None


def compile_road(folder, regions=REGIONS):
    """Make one native WRLD. Preserve the grade and only one LAND at each address."""
    stretches = list(layout(regions))
    west, east = stretches[0].west, stretches[-1].east
    start, finish = west - 2 * M, east + 2 * M
    coast = seaway.Atlantic(east, WIDTH)
    strip = airfield.Airfield(west, WIDTH)
    coast.verify()
    objects = route_shop.ids(SELF)
    stats, water = route_shop.build(folder, SELF)
    fixed = ref(START, 0x10, (-500, start, 100), 180, name='FCWesternApron', persist=True)
    # The player arrival has fall clearance. A native parked pose needs
    # an independent ground datum on the level apron.
    fixed += ref(PARKING, 0x10, (0, start, 0), 180, name='FCWesternParking', persist=True)
    # Face the driver door. The rear bumper is the provider's service point.
    fixed += ref(FOOT, 0x10, (355, start - 620, 40), 270, name='FCWesternWalkUp', persist=True)
    fixed += ref(FINISH, 0x10, (-500, finish, 100), 0, name='FCEasternApron', persist=True)
    pier = float(seaway.channel(seaway.PIER)), east - seaway.PIER, seaway.SEA + 80
    fixed += ref(PIER, 0x10, pier, 180, name='FCCapitalPier', persist=True)
    fixed += ref(DEPOT, 0x10, (rail.END_X, start, rail.END_Z + rail.FLOOR), 180, name='FCMailDepot', persist=True)
    fixed += ref(THRESHOLD, 0x10, strip.threshold, 180, name='FCWestRunway', persist=True)
    fixed += b''.join(rolling_stock(west, east))
    fixed += b''.join(rolling_stock(east, coast.y0, water=True, first=(west - east) // BAY))
    world = world_header(coast.y0, strip.north)
    root = SELF + 0x801
    blocks = defaultdict(lambda: defaultdict(bytearray))
    chains, tracks, cell_count, refs = [], [], 0, 0

    def insert(surface, rows, offset, streams, water_at):
        nonlocal cell_count, refs
        placed = defaultdict(bytearray)
        for stream in streams:
            for base, x, y, z, yaw, scale, *angles in stream:
                base = pavement.placed(base, objects)
                if base >> 24 and base not in objects.values():
                    raise ValueError(f'Unresolved model {base:08X}')
                # A tile centred on the upper edge belongs to the first row it enters.
                row = min(math.floor(y / CELL), rows.stop - 1)
                col = math.floor(x / CELL)
                refs += 1
                placed[(col, row)] += ref(SELF + 0x10000 + refs, base, (x, y + offset, z), yaw,
                                          scale=scale, pitch=angles[0] if angles else 0)
        brush = FOLIAGE[surface.r.number - 1]
        for local in rows:
            y = local + offset // CELL
            depth = water_at(local)
            for x in range(-WIDTH, WIDTH):
                i = SELF + 0x1000 + cell_count * 2
                if i + 1 >= SELF + BAY_BASE:
                    raise ValueError('Road reference and cell ranges collide')
                cell_count += 1
                raw = rec('LAND', i + 1, surface.cell(x, local, brush=brush), compress=True)
                raw += placed.pop((x, local), b'')
                cell = sub('DATA', bytes([2 if depth is not None else 0])) + sub('XCLC', P('<iiI', x, y, 0))
                if depth is not None:
                    cell += sub('XCLW', P('<f', depth))
                    cell += sub('XCWT', SELF + route_shop.WATER)
                blocks[(y // 32, x // 32)][(y // 8, x // 8)] += rec('CELL', i, cell) + children(i, 9, raw)
        if placed:
            raise ValueError(f'Unclaimed route pieces {list(placed)}')

    def insert_stretch(section, t, shoulder):
        s = stretches[section]
        r = s.region
        viaduct = ((objects['RailSpan'], p.x, p.y, p.z, p.yaw, p.scale, p.pitch) for p in rail.spans(r))
        buildings = (site.place(objects) for site in t.industry)
        insert(t, range(-r.bound // CELL, r.bound // CELL), s.middle,
               (hardtop(t, section == len(stretches) - 1), shoulder, markers(t, objects), viaduct, buildings),
               lambda row: river_level(r, row))
        print(r.name, s.west, s.east, cell_count, 'cells', refs, 'references', flush=True)

    # Hold only the preceding survey until its neighbour has supplied the
    # other half of the normal. Preserve the cell and placement order.
    previous = None
    for section, s in enumerate(stretches):
        r = s.region
        t = Surface(r, through=True)
        track = join(t)
        shoulder = list(verge(t))
        fixed += layby.pile(SELF, t, s.middle, shoulder)
        if tracks and not np.array_equal(tracks[-1][-1], track[0]):
            raise ValueError(f'Unmatched rail joint at {r.name}')
        tracks.append(track)
        if previous is not None:
            match_normals(previous[1], -previous[1].r.bound, t, r.bound)
            insert_stretch(*previous)
        else:
            match_normals(strip, strip.south, t, r.bound)
        previous = section, t, shoulder
        chain = sample_path(s, t)
        if chains and not np.array_equal(chains[-1][-1], chain[0]):
            raise ValueError(f'Unmatched road socket at {r.name}')
        chains.append(chain)
    match_normals(previous[1], -previous[1].r.bound, coast, coast.north)
    insert_stretch(*previous)
    insert(coast, range(coast.y0 // CELL, east // CELL), 0, (coast.places(objects),), lambda _: seaway.SEA)
    # Append the strip after all existing cells. Do not renumber the
    # previous route's LAND, CELL or fixed scenery references in saves.
    insert(strip, range(strip.south // CELL, strip.north // CELL), 0, (strip.places(),), lambda _: None)
    samples = np.concatenate([*(chain[:-1] for chain in chains), chains[-1][-1:]])
    if not np.isfinite(samples).all() or np.max(abs(np.diff(samples, axis=0))) > SPACING:
        raise ValueError('Highway grade has a gap')
    path_functions(folder / SCRIPT, samples, stretches)
    railway = np.concatenate([*(line[:-1] for line in tracks), tracks[-1][-1:]])
    path_functions(folder / SCRIPT, railway, stretches, prefix='Rail', spacing=rail.SPAN, block=64)
    cells = bytearray(rec('CELL', root, sub('DATA', b'\2'), 0x400) + children(root, 8, fixed))
    for block, pieces in sorted(blocks.items()):
        cells += group(P('<hh', *block), 4, b''.join(group(P('<hh', *k), 5, v) for k, v in sorted(pieces.items())))
    raw = layby.items(SELF) + stats + water + group('WRLD', 0, rec('WRLD', SELF + 0x800, world) + group(SELF + 0x800, 1, cells))
    from .records import plugin
    raw = plugin(raw, 0x10001 + refs, masters=('FalloutNV.esm', 'OpenNV.esp'),
                 description='Fleet 77 | Continuous highway')
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / PLUGIN
    scratch = path.with_suffix('.part')
    scratch.write_bytes(raw)
    scratch.replace(path)
    info = dict(west=start, east=finish, length_m=round((start - finish) * .0142875, 2),
                cells=cell_count, placed=refs, coast=east, south=coast.y0, north=strip.north,
                runway=dict(threshold=strip.threshold, length_m=round(airfield.RUN * .0142875, 2)),
                sections=[dict(id=s.region.number, name=s.region.name, west=s.west, east=s.east)
                          for s in stretches])
    (folder / 'road.json').write_text(json.dumps(info, indent=2), encoding='utf8')
    return info


def controls(folder, info):
    from . import timetable
    emit(folder / SCRIPT, 'Schedule', timetable.generate(folder, info))
    emit(folder / SCRIPT, 'Stops', timetable.stops(info))
    routes = list(timetable.services(info))
    road, air, sea = routes[:3]
    signs = ['int iArea', 'begin function {iArea}']
    for i, s in enumerate(info['sections']):
        signs += [f'    {"elseif" if i else "if"} iArea == {s["id"]}',
                  f'        MessageEx "Eastbound   /   {s["name"]}"']
    emit(folder / SCRIPT, 'Sign', '\n'.join(signs + ['    endif', 'end']))
    stops = ['float fY', 'begin function {fY}']
    harbour = ['int iArea', 'begin function {iArea}']
    for i, (label, y) in enumerate(sea.stations[:-1]):
        stops += [f'    {"elseif" if i else "if"} fY > ({sea.stations[i+1][1]})' if i + 2 < len(sea.stations)
                  else '    else', f'        SetFunctionValue {i + 1}']
        harbour += [f'    {"elseif" if i else "if"} iArea == {i + 1}',
                    f'        MessageEx "Atlantic   /   {label}"']
    emit(folder / SCRIPT, 'Port', '\n'.join(stops + ['    endif', 'end']))
    emit(folder / SCRIPT, 'Buoy', '\n'.join(harbour + ['    endif', 'end']))
    source = Path(__file__).with_name('highway')
    for script in source.glob('*.txt'):
        target = 'NVSE/Plugins/Scripts' if script.name.startswith(('gr_', 'ln_')) else SCRIPT
        text = script.read_text(encoding='utf8')
        for key in ('west', 'east'):
            text = text.replace('@' + key.upper() + '@', str(info[key]))
        for key, value in dict(BAY=BAY, ORIGIN=info['sections'][0]['west'], BASE=BAY_BASE,
                               DEPARTURES=timetable.departures(routes), ROUTES=len(routes),
                               STOCK=roadfleet.settings(), MAIL=rail.ROUTE, LOCOMOTIVE=rail.SLOT,
                               SPRINGS=roadfleet.springs(), COACH=roadfleet.BUS.route,
                               PICKUP=roadfleet.CAR.route, SEAT=roadfleet.CAR.floor,
                               TIRES=layby.FIRST, SWITCH=layby.switch(),
                               ROADSET=layby.ROAD.form, TRAILSET=layby.TRAIL.form,
                               ROADBRAKE=layby.ROAD.brake, TRAILBRAKE=layby.TRAIL.brake,
                               CAROFFSET=(roadfleet.CAR.left + roadfleet.CAR.right) / 2,
                               BUSOFFSET=(roadfleet.BUS.left + roadfleet.BUS.right) / 2,
                               ROADTURN=layby.ROAD.steer, TRAILTURN=layby.TRAIL.steer,
                               TRAIN=rail.SPEED, NOTCH=rail.RESPONSE, BRAKE=rail.BRAKE, CAB=rail.FLOOR,
                               AXLES=rail.rotate(),
                               STRIDE=BAY_STRIDE, STOW=STOW, CRUISE=road.speed, RESPONSE=road.response,
                               SKY=air.speed, LIFT=air.response, ROLL=air.brake,
                               SEA=seaway.SEA, CHANNEL=seaway.CHANNEL, PORT=sea.origin, KEYS=sea.end,
                               COAST=info['coast'], SKIFF=sea.speed, FAN=sea.response, DRAG=sea.brake,
                               BERTH=BAY_BASE + ((info['sections'][0]['west'] - sea.origin) // BAY) * BAY_STRIDE + 5,
                               GATE=seaway.GANGWAY_X, TIE=round(float(seaway.channel(seaway.PIER)) - seaway.CHANNEL, 2)).items():
            text = text.replace('@' + key + '@', str(value))
        if '@' in text:
            raise ValueError(f'Unresolved highway script variable in {script}')
        emit(folder / target, script.stem, text)


def build(folder, scripts_only=False):
    info = json.loads((folder / 'road.json').read_text()) if scripts_only else compile_road(folder)
    controls(folder, info)
    print(PLUGIN, info['cells'], 'cells', info['length_m'], 'metres')


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--scripts-only', action='store_true')
    args = parser.parse_args()
    build(args.folder, args.scripts_only)
