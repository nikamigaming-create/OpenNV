"""First-party vehicles and aids to navigation, and route signs on the boards of the game.

The kit uses metres and local +Y forward. The rebuilt pickup reads the
owner's original meshes and references their installed material paths.
Private output stays on this machine.
"""
from dataclasses import replace
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np

from . import coastworks, industry, pavement, rail, roadfleet, seaway, tidewoods, wash
from .atlas import REGIONS
from .courier_plane import courier
from .records import GAME, P, group, rec, sub

FOLDER = 'FCHighway'
WATER = 0x850
MODEL = 0x860
BOARD = 0x900
NAMES = ('Kestrel', 'Skiff', 'GreenCan', 'RedNun', 'Pier', 'Light', 'Gangway',
         *coastworks.RECIPES, *tidewoods.TREES, *(v.model for v in roadfleet.FLEET),
         rail.MODEL, 'RailSpan', *industry.RECIPES, *pavement.NAMES.values())


@lru_cache
def workshop():
    source = Path(__file__).resolve().parents[2] / 'mods/king-tide'
    sys.path.insert(0, str(source))
    try:
        from kit import building, leaves, nights, nif, surfaces
        from kit.painting import save
        from things import airboat, growth
        for module in (nif, building, leaves, nights, surfaces, airboat, growth):
            if not Path(module.__file__).resolve().is_relative_to(source):
                raise RuntimeError(f'Unexpected workshop module {module.__name__}')
    finally:
        sys.path.pop(0)
    return SimpleNamespace(Build=building.Build, turn=building.turn, skin=building.skin, save=save,
                           surfaces=surfaces, nif=nif, airboat=airboat, water=nights.water,
                           leaves=leaves, growth=growth)


def marker(kit, red):
    b = kit.Build()
    paint = 'red' if red else 'turquoise'
    b.turned('rubber', [(.21, -.45), (.74, -.07), (.74, .14), (.46, .23), (0, .23)], sides=16)
    b.turned(paint, [(.43, .23), (.43, .53), (.31, .68), (.31, 1.37),
                     (.04 if red else .31, 1.90), (0, 1.9)], sides=16)
    b.turned('letters', [(.32, .83), (.32, 1.12)], sides=16)
    b.turned('lamplight', [(.08, 1.87), (.08, 2.06), (0, 2.10)], sides=10)
    return b


def pier(kit):
    b = kit.Build()
    for i in range(40):
        x = -5 + .25 * i
        b.box('planks', (x, -1.5, .26), (x + .242, 1.5, .46), .009, .83 + .14 * (i % 3 == 1))
    b.solid_box((-5, -1.5, .26), (5, 1.5, .46))
    for side in (-1, 1):
        for x in (-4.7, -.15, 4.7):
            b.rod('planks', [(x, side * 1.42, -11), (x, side * 1.42, .97)], .15, 9)
            for h in (.64, .75):
                b.turned('steel', [(.158, h), (.158, h + .07)], (x, side * 1.42, 0), sides=9)
        b.box('rust', (-5, side * 1.26 - .1, -.13), (5, side * 1.26 + .1, .26), .04)
        b.rod('planks', [(-4.7, side * 1.35, -3.), (4.7, side * 1.35, .17)], .10, 7)
    return b


def gangway(kit):
    """The ramp between the road and the first berth has real sloping collision."""
    b = kit.Build()
    run = (seaway.GANGWAY_END - seaway.GANGWAY_START) / 70
    rise = (seaway.GANGWAY_TOP - seaway.GANGWAY_FOOT) / 70
    pitch = kit.turn('x', math.degrees(math.atan2(rise, run)))
    half = math.hypot(run, rise) / 2
    b.box('planks', (-2, -half, -.22), (2, half, 0), .015, turned=pitch, solid=True)
    for side in (-1, 1):
        x = side * 1.87
        b.box('steel', (x - .06, -half + 2, .80), (x + .06, half, .92),
              .018, turned=pitch, solid=True)
        b.box('rust', (x - .11, -half + 2, 0), (x + .11, half, .17),
              .015, turned=pitch, solid=True)
        for i, y in enumerate(np.linspace(-half + 2, half, 31)):
            p = pitch @ (x, y, 0)
            b.rod('planks', [p - (0, 0, 12), p + (0, 0, .95)], .103, 8)
            if not i % 5:
                b.rod('yolk', [p + (0, 0, .92), p + (0, 0, 1.05)], .112)
    return b


def light(kit):
    b = kit.Build()
    b.turned('concrete', [(4., -13), (4., 1.6), (3.4, 2.2), (0, 2.2)], sides=24)
    for i in range(6):
        z, r = 2 + 3 * i, 3.15 - .26 * i
        b.turned('red' if i % 2 else 'letters', [(r, z), (r - .26, z + 3)], sides=28)
        b.box('tar', (-.28, -r + .05, z + 1.), (.28, -r + .26, z + 1.85), .02)
    b.turned('steel', [(1.57, 20), (2.55, 20.65), (2.55, 20.92), (0, 20.92)], sides=24)
    b.turned('lamplight', [(1.34, 20.94), (1.34, 23.25)], sides=18)
    b.turned('red', [(1.66, 23.22), (1.66, 23.38), (.1, 24.67), (0, 25.04)], sides=18)
    for i in range(12):
        a = i * math.pi / 6
        x, y = math.cos(a), math.sin(a)
        b.rod('steel', [(1.34 * x, 1.34 * y, 20.90), (1.34 * x, 1.34 * y, 23.33)], .067, 6)
        b.rod('steel', [(2.42 * x, 2.42 * y, 20.90), (2.42 * x, 2.42 * y, 21.97)], .041, 6)
    b.turned('steel', [(2.43, 21.9), (2.43, 21.98)], sides=24)
    return b


def catalogue():
    for n, r in enumerate(REGIONS):
        yield f'Gate{n}', f'Mile {(n + 1) * 28}', r.name, r.high, 'mile', 2
        yield f'Next{n}', 'Through road', r.cut, r.low, 'west', 0
    for n, (label, row, prompt) in enumerate(seaway.WAYPOINTS):
        yield f'Chart{n}', f'Atlantic {n + 1}', label, prompt, 'quiet', 0


def ids(own):
    numbers = {label: own + MODEL + n for n, label in enumerate(NAMES)}
    if len(set(name.casefold() for name in NAMES)) != len(NAMES) or MODEL + len(NAMES) > BOARD:
        raise ValueError('Duplicate highway model name or overlapping form range')
    for i, (name, *_) in enumerate(catalogue()):
        if name.casefold() in {key.casefold() for key in numbers}:
            raise ValueError(f'Sign name in use by another model: {name}')
        numbers[name] = own + BOARD + i
    return numbers


def model(form, name, bounds):
    fields = sub('EDID', 'FCHR' + name) + sub('OBND', P('<6h', *bounds))
    return rec('STAT', form, fields + sub('MODL', f'{FOLDER}\\{name}.nif'))


def paint_stock(kit, folder, materials):
    """Reuse only this workshop's unchanged first-party paint in the current build."""
    source = Path(kit.surfaces.__file__).parent
    stamp = folder / 'materials.json'
    def digest(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()
    recipe = {name: digest(source / name) for name in ('surfaces.py', 'sculpt.py', 'painting.py', 'leaves.py')}
    try:
        old = json.loads(stamp.read_text(encoding='ascii'))
    except (FileNotFoundError, ValueError):
        old = {}
    checks = old.get('files', {}) if old.get('recipe') == recipe else {}
    results = {}
    for key in sorted(materials):
        paths = [folder / f'{key}{suffix}.dds' for suffix in ('', '_n')]
        if not all(p.is_file() and digest(p) == checks.get(p.name) for p in paths):
            if key in kit.leaves.LEAVES:
                normal = np.full((16, 16, 4), (128, 128, 255, 0), dtype='u1')
                pair = kit.leaves.drawn(key), normal
            else:
                pair = kit.surfaces.picture(key)
            for path, pixels in zip(paths, pair, strict=True):
                kit.save(path, pixels)
        results.update({p.name: digest(p) for p in paths})
    stamp.write_text(json.dumps(dict(recipe=recipe, files=results), indent=2) + '\n', encoding='ascii')


def build(folder, own):
    from . import boards, pickup, salvage, signs
    kit = workshop()
    tex = folder / 'textures' / FOLDER
    meshes = folder / 'meshes' / FOLDER
    for target in (tex / 'Stock', meshes):
        target.mkdir(parents=True, exist_ok=True)
    numbers = ids(own)
    models, paints = bytearray(), bytearray()
    for name, *words in catalogue():
        kind, paint = boards.board(numbers[name], *words)
        signs.dds(paint, 'FCHR' + name, tex)
        sign, wear = boards.records(numbers[name], numbers[name] + signs.PAINT, 'FCHR' + name, kind, FOLDER)
        models += sign
        paints += wear
    # Keep the route, script joints, base ID and controls. Derive the record
    # bounds from the same attached parts that go into the private NIF.
    car = roadfleet.CAR.model
    stock = salvage.Parts(GAME)
    models += pavement.build(stock, meshes, numbers)
    scout = pickup.pickup(stock)
    vertices = scout.vertices()
    bounds = (*np.floor(vertices.min(0)).astype(int), *np.ceil(vertices.max(0)).astype(int))
    (meshes / f'{car}.nif').write_bytes(scout.encode('FCHR' + car))
    models += model(numbers[car], car, bounds)
    materials = {}
    for name, (body, nodes) in {
        'Kestrel': courier(kit.Build, kit.turn),
        'Skiff': wash.skiff(kit),
        'GreenCan': (marker(kit, False), {}),
        'RedNun': (marker(kit, True), {}),
        'Pier': (pier(kit), {}),
        'Light': (light(kit), {}),
        'Gangway': (gangway(kit), {}),
        **{name: (make().build(kit), {}) for name, make in coastworks.RECIPES.items()},
        **{name: (make().build(kit), {}) for name, make in industry.RECIPES.items()},
        **{name: (tree.build(kit), {}) for name, tree in tidewoods.TREES.items()},
        roadfleet.BUS.model: roadfleet.coach(kit),
        rail.MODEL: rail.locomotive(kit),
        'RailSpan': (rail.trestle(kit), {}),
    }.items():
        for b in [body] + [part for _, part in nodes.values()]:
            for key in b.pieces:
                if key not in materials:
                    stem = f'textures\\{FOLDER}\\Stock\\{key}'
                    materials[key] = replace(kit.skin(key), diffuse=stem + '.dds', normal=stem + '_n.dds',
                                             glow=(.76, .55, .19) if key == 'lamplight' else (0, 0, 0))
        parts = body.meshes(materials)
        movable = [(label, np.array(at) * 70, part.meshes(materials))
                   for label, (at, part) in nodes.items()]
        vertices = np.concatenate([p.v for p in parts] + [u + p.v for _, u, items in movable for p in items])
        if name in tidewoods.TREES:
            if np.linalg.norm(vertices[:, :2], axis=1).max() > tidewoods.TREES[name].radius * 70:
                raise ValueError(f'{name} outgrew the reserved footprint')
        bounds = (*np.floor(vertices.min(0)).astype(int), *np.ceil(vertices.max(0)).astype(int))
        solid = body.solid() if name in ('Pier', 'Gangway', 'RailSpan', *coastworks.RECIPES,
                                         *industry.RECIPES, *tidewoods.TREES) else None
        data = kit.nif.static('FCHR' + name, parts, solid, nodes=movable)
        (meshes / f'{name}.nif').write_bytes(data)
        models += model(numbers[name], name, bounds)
    paint_stock(kit, tex / 'Stock', materials)
    # Keep depth, reflections and the displacement pass together. Lower
    # Fresnel values expose a dotted line across the detailed sea.
    water = kit.water(own + WATER, 'FCHRCoastalWater', (39, 75, 77), (11, 32, 41), (179, 169, 157),
                      murk=360., chop=2.5, fresnel=.95)
    return group('TXST', 0, paints) + group('STAT', 0, models), group('WATR', 0, water)
