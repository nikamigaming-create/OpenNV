"""Build places of Fallout Tactics for New Vegas from the player's own games: python -m worlds.tactics.build mission01

The exporter has to have written the module ``world``, ``missions/<name>`` and ``districts/<name>`` first. Each mission
becomes a world of its own, on its own block of form numbers, so that a further one is only a further name.
"""
import argparse
import json
import math
import shutil
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from .. import home
from ..classic import chart, far
from ..classic.build import described, plugin, worldspace
from ..classic.ground import CELL, distant
from ..classic.source import M
from ..classic.target import OWN, sources
from ..classic.town import write
from ..crosscountry.navigation import index
from ..crosscountry.records import P, group, marker, rec, ref, sub, text
from ..classic.lamps import Lamps
from . import export, play, squad
from .export import document
from .ground import CELLS, SHORE, Ground
from .mission import Mission
from .play import HEADING, Play
from .people import People
from .stuffs import PICTURES, Stuff
from .tales import TALES, Kill
from .things import Standing
from .walk import Walk
from .wild import grown

PLUGIN, TITLE = 'FCTactics.esp', 'Fallout Tactics'
SHARED = OWN | 0x800                      # what every mission uses: the materials of the ground
BLOCK = 0x40000                           # form numbers for each mission
START, MARK, WORLD, ROOT, SQUARES, PATHS, FOLK, LAMPS, MODELS, PLACED = 0x10, 0x11, 0x20, 0x21, 0x100, 0x400, 0x1000, 0x1c00, 0x2000, 0x4000
TALL = 1.6 * 70                           # units from which something is worth seeing on the horizon
WATER, POOL = 0x11b9c6, 512               # the game's own clean water, and how many units one sheet of it is wide
PLAIN_SKY = 0x8809b                       # the climate of the Mojave, which the older lands have too
RAIN, RAINING, DRY = OWN | 0x944, 0x1010c78, 0x100eeb1       # a climate of our own: Zion's, but only with its rain
SKIES = {'mission01': 0x100eeb1, 'mission02': RAIN, 'mission03': 0x30044ba}      # Zion's clear valley, the rain on the river, the dust of the Divide
TONES = {'mission01': (.60, .63, .68), 'mission02': (.74, .78, .80), 'mission03': (1.02, .80, .62)}      # forest floor, river silt, red quarry dust
FAR = (4, CELLS, CELLS), (8, CELLS, CELLS), (16, 16, 16)


def rain():
    """Zion's climate with its rain as the only weather."""
    zion = next(row for source in sources() for form, row in source.named(b'CLMT') if form == DRY)
    given = {b'EDID': b'FCTacticsRain\0', b'WLST': P('<IiI', RAINING, 100, 0)}
    return rec('CLMT', RAIN, b''.join(sub(key.decode(), given.get(key, value)) for key, value in zion))


def soil(names, data):
    """The materials of the ground: their numbers in the order asked for, and the records by number."""
    every, textures, lands = sorted(document('world/stuffs')['Stuffs']), {}, {}
    for name in names:
        Stuff(name).write(data)
        texture = SHARED + 2 * every.index(name)
        path = f'{PICTURES}/{name}'.replace('/', '\\')
        textures[texture] = rec('TXST', texture, sub('EDID', f'FCTacticsSoil{name}') + sub('OBND', bytes(12)) + sub('TX00', path + '.dds') + sub('TX01', path + '_n.dds') + sub('DNAM', P('<H', 0)))
        lands[texture + 1] = rec('LTEX', texture + 1, sub('EDID', f'FCTacticsLand{name}') + sub('TNAM', texture) + sub('HNAM', bytes((0, 30, 30))) + sub('SNAM', bytes((8,))))
    return [SHARED + 2 * every.index(name) + 1 for name in names], textures, lands


def ponds(mission):
    """A sheet of water for every square of so many units in which the original has some."""
    low, high = mission.tiles('Water')
    if not len(low): return
    middles = mission.spot((low + high) / 2)
    corner = middles[:, :2].min(0) - 60
    for x, y in {tuple(square) for square in np.floor((middles[:, :2] - corner) / POOL).astype(int)}:
        yield corner[0] + (x + .5) * POOL, corner[1] + (y + .5) * POOL, -SHORE * M


def models(standing, folder, workers):
    """Writes every model and answers which of them got no collision, and how many triangles there are."""
    faults, triangles = [], {}
    jobs = [(name, folder / f'{name}.nif', meshes, solid) for name, (meshes, solid, _) in standing.models.items()]
    with ProcessPoolExecutor(workers) as pool:
        for name, _, fault, many, _ in pool.map(write, jobs, chunksize=4):
            triangles[name] = many
            if fault: faults.append((name, fault))
    return faults, triangles


def build(name, data, work, workers=5):
    """One mission. Answers the records by kind, and a report."""
    clock, mission = time.time(), Mission(name)
    base, key = OWN | mission.number * BLOCK, f'FCT{mission.number:02}'
    tell = lambda words: print(f'  {time.time() - clock:4.0f}s {words}', flush=True)
    names = mission.scenery['Ground']
    forms, textures, lands = soil(names, data)
    ground = Ground(mission, key, forms, TONES.get(name, (1, 1, 1)))
    tell('ground')

    standing = Standing(mission, ground, data, work)
    standing.stand()
    walk = Walk(base + PATHS, base + WORLD, ground, base + SQUARES, standing)
    sheets, listed = walk.bake()
    tell(f'{len(standing.models)} models at {len(standing.places)} places, {sum(map(len, walk.sheets.values()))} path triangles')
    folder = data / 'meshes/FCTactics' / key
    faults, triangles = models(standing, folder, workers)
    tell(f'{sum(triangles.values())} triangles in files, {len(faults)} without collision')

    statics, ids = b'', {}
    for number, (model, (_, _, box)) in enumerate(standing.models.items()):
        ids[model] = base + MODELS + number
        statics += rec('STAT', ids[model], sub('EDID', f'{key}_{model}') + sub('OBND', P('<6h', *np.clip(box, -32000, 32000))) + sub('MODL', f'FCTactics\\{key}\\{model}.nif'))
    if base + MODELS + len(ids) > base + PLACED: raise ValueError('More models than there are numbers for')

    tale = TALES.get(name)
    needed = {who for goal in tale.goals if isinstance(goal.how, Kill) for who in goal.how.people} | {speaker.person for speaker in tale.speakers} if tale else ()
    people = People(mission, key, base + FOLK, tale.names if tale else (), needed, asleep=bool(tale and tale.quiet))
    people.settle(ground)
    sides = people.factions()
    tell(f'{sum(people.count.values())} people and animals')

    loose, serial = defaultdict(bytearray), base + PLACED
    square = lambda spot: (math.floor(spot[0] / CELL), math.floor(spot[1] / CELL))
    for cell, sheet in sheets.items(): loose[cell] += sheet
    for model, spot, yaw, scale in standing.places:
        loose[square(spot)] += ref(serial, ids[model], spot, yaw, scale=round(scale, 4))
        serial += 1
    wild = list(grown(name, ground, standing))
    for thing, spot, yaw, scale in wild:
        loose[square(spot)] += ref(serial, ids.get(thing, thing), spot, yaw, scale=round(scale, 4))
        serial += 1
    for spot in ponds(mission):
        loose[square(spot)] += ref(serial, WATER, spot)
        serial += 1
    lamps = Lamps(base + LAMPS)
    for lamp, (x, y, z) in mission.lamps:
        loose[square((x, y))] += ref(serial, lamps.form(lamp), (x, y, z + ground.drop((x, y, z))[0]), 0)
        serial += 1
    fixed, refs = b'', {}
    for form, spot, yaw, kind, called in people.places:
        fixed += ref(serial, form, spot, yaw, kind=kind, name=called, persist=True)
        refs[called] = serial
        serial += 1

    x, y, z = walk.clear(mission.arrival)
    start = x, y, z + 8
    look = walk.facing((x, y), math.degrees(math.atan2(-x, -y)) % 360)
    fixed += ref(base + START, HEADING, start, look, name=f'{key}Start', persist=True) + marker(base + MARK, mission.title, (x, y, z + 40), icon=1, name=f'{key}Mark')
    game, told = None, {}
    if tale:
        game = Play(name, mission.title, key, base, people, refs, {form: text(dict(row)[b'EDID']) for source in sources() for form, row in source.named(b'VTYP')})
        told = game.records()
        fixed += game.marks(walk.clear)
        for n, recruit in enumerate(squad.SQUAD):
            if recruit.joins != mission.number: continue
            # Spread out as soldiers do, and no two at the same distance.
            side, apart = math.radians(look + 80 + 55 * n), 210 + 110 * (n % 3)
            spot = walk.clear((x + apart * math.sin(side), y + apart * math.cos(side)), 1)
            fixed += ref(squad.PLACED + n, squad.PEOPLE + n, (*spot[:2], spot[2] + 4), look, kind='ACHR', name=f'FCTacticsRecruit{n + 1}Ref', persist=True)
    world = worldspace(key, mission.title, ground, base + WORLD, base + SQUARES, fixed, loose).replace(sub('CNAM', PLAIN_SKY), sub('CNAM', SKIES.get(name, PLAIN_SKY)), 1)
    chart.draw(ground, key, mission.title, data)

    tall = {model: folder / f'{model}.nif' for model, (_, _, box) in standing.models.items() if box[5] - box[2] > TALL}
    shapes = far.ours(tall, data)
    tiles = far.write(key, data, [(shapes[model], *spot, yaw, scale) for model, spot, yaw, scale in (*standing.places, *wild) if shapes.get(model)])
    tell(f'horizon: {distant(ground, data, FAR)} tiles of land, {tiles} of things')
    report = {'mission': name, 'title': mission.title, 'world': key, 'worldspace': f'{base + WORLD:08x}', 'start': {'form': f'{base + START:08x}', 'name': f'{key}Start', 'at': [round(v, 1) for v in start], 'yaw': round(look, 1)},
              'models': len(ids), 'placed': len(standing.places), 'grown': len(wild), 'people': dict(people.count), 'people left out': dict(people.missing), 'triangles': sum(triangles.values()),
              'drawn': sum(triangles[model] for model, *_ in standing.places), 'without collision': faults, 'path triangles': sum(map(len, walk.sheets.values())), 'too bright': {name: share for name, share in standing.dull.items() if share > .01}, 'left out': dict(standing.left)}
    return {'TXST': textures, 'LTEX': lands, 'FACT': sides, 'NPC_': bytes(people.records['NPC_']), 'CREA': bytes(people.records['CREA']), 'STAT': statics, 'LIGH': bytes(lamps.records), 'WRLD': world, 'NAVI': listed} | told, serial, report, game


ORDER = 'TXST', 'GLOB', 'FACT', 'LTEX', 'STAT', 'LIGH', 'MISC', 'NPC_', 'CREA', 'CLMT', 'NAVI', 'WRLD', 'DIAL', 'QUST', 'PACK', 'FLST'


def main():
    ask = argparse.ArgumentParser(description=__doc__)
    ask.add_argument('missions', nargs='*', default=['mission01'], help='as the export calls them')
    ask.add_argument('--export', type=Path, default=export.FOLDER, help='the folder "fallout-tactics" of the shared export')
    ask.add_argument('--to', type=Path, default=home.HOME / 'built-tactics', help='where the finished mod and the workroom go')
    ask.add_argument('--voices', type=Path, default=home.HOME / 'built-tactics/voices', help='what the voice studio has recorded')
    ask = ask.parse_args()
    export.FOLDER = ask.export
    data, work = ask.to / 'Data', ask.to / 'work'
    if data.exists(): shutil.rmtree(data)
    data.mkdir(parents=True)
    parts, shared, last, reports = defaultdict(list), {'TXST': {}, 'LTEX': {}}, OWN, []
    plays = []
    for name in ask.missions:
        print(name, flush=True)
        made, serial, report, game = build(name, data, work)
        if game: plays.append(game)
        for kind, records in made.items():
            if kind in shared: shared[kind].update(records)
            else: parts[kind].append(records)
        last = max(last, serial)
        reports.append(report)
    for kind, records in shared.items(): parts[kind] = list(records.values())
    if plays:
        voices = {text(dict(row)[b'EDID']): form for source in sources() for form, row in source.named(b'VTYP')}
        for more in (play.shared(plays), squad.records(voices)):
            for kind, records in more.items(): parts[kind].append(records)
        (ask.to / 'lines.json').write_text(json.dumps(play.ship(plays, data, ask.voices), indent=0), encoding='utf8')
    parts['CLMT'].append(rain())
    if set(parts) - set(ORDER): raise ValueError(f'Records without a place in the plugin: {sorted(set(parts) - set(ORDER))}')
    whole = b''
    for kind in ORDER:
        records = index([row for rows in parts[kind] for row in rows]) if kind == 'NAVI' else b''.join(parts[kind])
        whole += group(kind, 0, records)
    (data / PLUGIN).write_bytes(plugin(whole, (last & 0xffffff) + 1, described(TITLE)))
    (ask.to / 'built.json').write_text(json.dumps(reports, indent=1))
    print(json.dumps(reports, indent=1))


if __name__ == '__main__': main()
