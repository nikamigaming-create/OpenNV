"""The roads to the other lands: what the drives to Vault 13, Arroyo and Florida end in, and the list for the truck afterwards.

All of it stands in the cell of the road, like the last hill, so a change of place is half a second of black and no loading. The door of
Vault 13 stands at DOOR, the load that is burnt on the way to Arroyo at LOAD, and the flood of Florida comes to the truck itself.
begin/Land*.txt play it. The lands are plugins of their own. They are asked for at run time and are never masters of this one.
"""
from math import pi
from pathlib import Path
import struct

import numpy as np

import build as b
from hazards import Coachwork
from last_hill import AWAY, FOLDER as HILL_FOLDER, NIGHT, speck
from wastes.classic import nif
from wastes.crosscountry.records import group, rec, ref, sub

P = struct.pack
BASE, LIGHT, HELD, BURNING, STILL, PART, QUEST, LETTER = (b.OWN | k for k in (0x1E00, 0x1E10, 0x1E20, 0x1E28, 0x1E30, 0x1E40, 0x1E50, 0x1E52))
DOOR, LOAD = (15000, -19500), (-15000, -19500)       # nothing is drawn much beyond 32000 from the middle of a cell
FOLDER = HILL_FOLDER.with_name('OtherLands')
GEAR_DOOR = b.OWN | 0x910                                              # hall.py's own great door, with the game's shape
SMALL_FIRE, FIRE, NOWHERE = 0x070587, 0x020CE1, 0x3B
BATTERY, CONDUCTOR, TAPE = 0x033BC6, 0x022102, 0x13B2B2
RED, BOARD, DEEP = (255, 60, 38), (28, 40, 42), (.05, .105, .11)


def bumps(x, y):
    """Desert about a level place on which one stands and a truck stands."""
    far = np.clip((np.hypot(x, y) - 620) / 900, 0, 1)
    return far * (30 * np.sin(x / 410 + 1) * np.cos(y / 370) + 60 * np.sin(x / 1300 - y / 900))


def sheet(x, y, z, normals, skin, shade, tile):
    rows, count = x.shape
    i = (np.arange(count - 1) + np.arange(rows - 1)[:, None] * count).ravel()
    corners = np.r_[np.c_[i, i + 1, i + count + 1], np.c_[i, i + count + 1, i + count]]
    colour = np.c_[np.tile(shade, (x.size, 1)), np.ones(x.size)]
    return nif.Mesh(skin, np.c_[x.ravel(), y.ravel(), z.ravel()], normals, np.c_[x.ravel(), (y + z).ravel()] / tile, colour, corners)


def upright(z, x, y):
    step_y, step_x = np.gradient(z, y[:, 0], x[0])
    n = np.c_[-step_x.ravel(), -step_y.ravel(), np.ones(z.size)]
    return n / np.linalg.norm(n, axis=1)[:, None]


def ground():
    x, y = np.meshgrid(np.linspace(-5000, 5000, 51), np.linspace(-5000, 5000, 51))
    z = bumps(x, y)
    skin = nif.Skin('textures\\landscape\\scrubdirtstripNV01.dds', 'textures\\landscape\\scrubdirtcanyon01_n.dds', shine=0., gloss=10.)
    return [sheet(x, y, z, upright(z, x, y), skin, (1, 1, 1), 512)]


def rock():
    """The mountain round the door: rings that begin under the rim of the steel and end far outside of what one sees."""
    turn, far = np.meshgrid(np.linspace(0, 2 * pi, 97), np.r_[150, 172, 190:421:33, 480:3300:190].astype(float))
    x, z = far * np.sin(turn) - 10, far * np.cos(turn) + 105
    rough = 34 * np.sin(x / 97 + z / 61) + 22 * np.sin(x / 41 - z / 53 + 2) + 60 * np.sin(x / 430 + 1) * np.cos(z / 390)
    y = np.clip((far - 200) / 240, 0, 1) * rough + .22 * np.clip(z - 330, 0, None) - .05 * np.abs(x) + 14 * (far < 160)
    v = np.stack((x, y, z), 2)
    along, out = np.gradient(v, axis=1), np.gradient(v, axis=0)
    n = np.cross(along, out).reshape(-1, 3)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    n *= -np.sign(n[:, 1:2])
    skin = nif.Skin('textures\\landscape\\scrubdirtstripNV01.dds', 'textures\\landscape\\scrubdirtcanyon01_n.dds', shine=0., gloss=10.)
    wall = sheet(x, y, z, n, skin, (.62, .5, .42), 420)
    corner = wall.v[wall.t]
    if np.cross(corner[:, 1] - corner[:, 0], corner[:, 2] - corner[:, 0])[:, 1].sum() > 0:
        wall.t = wall.t[:, ::-1]
    return [wall]


def water():
    x, y = np.meshgrid(np.linspace(-7000, 7000, 71), np.linspace(-1200, 11000, 62))
    z = 5 * np.sin(x / 83 + y / 131) + 4 * np.sin(x / 190 - y / 71)
    return [sheet(x, y, z, upright(z, x, y), nif.Skin(b.art('white'), b.art('flat_n'), shine=.9, gloss=70.), DEEP, 512)]


# Each letter of the sign as its tubes are bent, in a box one high and six tenths wide.
ROUND = [(.3 + .3 * np.cos(a), .5 + .5 * np.sin(a)) for a in np.linspace(0, 2 * pi, 21)]
TUBES = {'O': [ROUND], 'L': [[(0, 1), (0, 0), (.55, 0)]], 'N': [[(0, 0), (0, 1), (.55, 0), (.55, 1)]],
         'E': [[(.55, 1), (0, 1), (0, 0), (.55, 0)], [(0, .5), (.45, .5)]],
         'P': [[(0, 0), (0, 1), (.38, 1), (.55, .88), (.55, .62), (.38, .5), (0, .5)]]}


def neon():
    """POOL OPEN, a motel's, off its post and still burning."""
    body = Coachwork()
    body.box((-104, 3, -10), (104, 9, 112), BOARD, 'worn')
    for line, foot in (('POOL', 60), ('OPEN', 6)):
        for k, letter in enumerate(line):
            for tube in TUBES[letter]:
                body.rod([(-84 + 46 * k + 44 * u, 0, foot + 42 * v) for u, v in tube], 1.7, RED, 'tail', 7)
    return body.meshes()


def cargo():
    """What was in the trailer for the north: three crates, strapped, one of them open."""
    body = Coachwork()
    for (x, y, z), (wide, deep, high), shade in (((-34, 0, 0), (62, 44, 40), (128, 98, 62)), ((32, 4, 0), (58, 48, 36), (112, 84, 52)), ((-6, 0, 40), (54, 38, 32), (142, 110, 70))):
        low, top = np.array((x - wide / 2, y - deep / 2, z)), np.array((x + wide / 2, y + deep / 2, z + high))
        body.box(low, top, shade, 'worn')
        for up in (.12, .5, .88):
            body.box(low + (-1.4, -1.4, high * up - 2.6), (top[0] + 1.4, top[1] + 1.4, z + high * up + 2.6), tuple(int(c * .74) for c in shade), 'worn')
    return body.meshes()


# name, model, name under the crosshair, solid block. Their order is the order of their numbers from BASE on.
THINGS = (('Door', None, 'Vault Door', ((-150, -14, 0), (150, 14, 260))), ('Load', cargo, 'The Load', ((-66, -26, 0), (62, 30, 74))),
          ('Water', water, None, None), ('Sign', neon, None, None), ('Ground', ground, None, None), ('Rock', rock, None, None))
# name, place, reach, colour, power: as LandLight.txt counts them
LIGHTS = (('Moon', (DOOR[0] + 180, DOOR[1] - 160, 230), 1500, (120, 142, 184), 1.1), ('Noon', (DOOR[0] - 200, DOOR[1] - 260, 700), 2600, (255, 240, 208), 2.2),
          ('Dusk', (DOOR[0] - 500, DOOR[1] - 260, 200), 1900, (255, 128, 62), 1.5), ('Fire', (LOAD[0], LOAD[1] + 130, 120), 1300, (255, 146, 58), 2.),
          ('Crack', (DOOR[0], DOOR[1] + 130, 110), 900, (255, 236, 190), 3.))
NOTES = (('Vault 13', 'Vault 15, Shady Sands, the crash house at Junktown'), ('Arroyo', 'the village at Arroyo, Klamath, the Den'))


def records(script):
    """(files, ACTI, STAT, LIGH)"""
    files, uses, stats = {}, [], []
    for k, (name, make, shown, block) in enumerate(THINGS):
        meshes = make() if make else [speck()]
        solid = None
        if block:
            box = b.box(*block, NIGHT)
            solid = box.v, box.t
        path = FOLDER / f'{name}.nif'
        files[Path('meshes') / path] = b.nif.static('FCLand' + name, meshes, solid) if solid else b.nif.static('FCLand' + name, meshes)
        points = np.vstack([m.v for m in meshes] + ([np.array(block)] if block else []))
        data = sub('EDID', 'FCLand' + name) + sub('OBND', P('<6h', *np.floor(points.min(0)).astype(int), *np.ceil(points.max(0)).astype(int)))
        data += (sub('FULL', shown) if shown else b'') + sub('MODL', str(path).replace('/', '\\'))
        if shown:
            uses.append(rec('ACTI', BASE + k, data + sub('SCRI', script)))
        else:
            stats.append(rec('STAT', BASE + k, data))
    lamps = [rec('LIGH', LIGHT + k, sub('EDID', 'FCLand' + name) + sub('OBND', bytes(12)) + sub('DATA', P('<iI4BIffIf', -1, reach, *rgb, 0, 0, 1., 90., 0, 0.)) + sub('FNAM', P('<f', power)))
             for k, (name, _, reach, rgb, power) in enumerate(LIGHTS)]
    return files, uses, stats, lamps


# A hand reaches 150 units from the eyes. Both things one uses here stand inside of that.
def places():
    """(what the scripts take hold of, what only stands there)"""
    off = 0x800
    held = [ref(HELD, BASE, (DOOR[0] - 10, DOOR[1] + 115, 0), name='FCLandDoorRef', persist=True),
            ref(HELD + 1, BASE + 1, (LOAD[0], LOAD[1] + 125, 0), name='FCLandLoadRef', persist=True),
            ref(HELD + 2, BASE + 2, (0, 0, -900), name='FCLandWaterRef', persist=True),
            ref(HELD + 3, BASE + 3, (0, 0, -900), name='FCLandSignRef', persist=True),
            ref(HELD + 4, SMALL_FIRE, (LOAD[0] + 20, LOAD[1] + 115, 66), name='FCLandSparkRef', persist=True, flags=off),
            ref(HELD + 5, FIRE, (LOAD[0], LOAD[1] + 130, 74), name='FCLandFireRef', persist=True, flags=off),
            ref(HELD + 6, NOWHERE, AWAY[:3], name='FCLandTruckHere', persist=True)]
    held += [ref(BURNING + k, LIGHT + k, at, name=f'FCLand{name}Ref', persist=True, flags=off) for k, (name, at, *_) in enumerate(LIGHTS)]
    held += [ref(PART + k, (BATTERY, CONDUCTOR, TAPE)[k % 3], (60 * k, AWAY[1], -900), name=f'FCLandPart{k}', persist=True) for k in range(6)]
    still = [ref(STILL, BASE + 4, (*DOOR, 0)), ref(STILL + 1, BASE + 5, (DOOR[0], DOOR[1] + 200, 0)), ref(STILL + 2, GEAR_DOOR, (DOOR[0], DOOR[1] + 200, 0)),
             ref(STILL + 3, BASE + 4, (*LOAD, 0))]
    return b''.join(held), b''.join(still)


def lists():
    """The note and the quest for each land that has ground for a truck."""
    empty = sub('SCHR', bytes(18) + b'\1\0')
    quests, notes = [], []
    for k, (land, where) in enumerate(NOTES):
        text = (f'77, {land}. In my own hand, so I must have been out here before the lights went.\r\n\r\nShe wants a fission battery, a conductor and a roll of duct tape. '
                f'I drove past all three on the way: {where}.\r\n\r\nThen back to her. She stands by the road where I left her.')
        notes.append(rec('NOTE', LETTER + k, sub('EDID', f'FCLandList{k}') + sub('OBND', bytes(12)) + sub('FULL', f'What 77 Needs - {land}') + sub('DATA', b'\1') + sub('TNAM', text)))
        data = sub('EDID', f'FCLandTruck{k}') + sub('FULL', f'What 77 Needs: {land}') + sub('DATA', b'\0\x37' + bytes(6))
        for stage, log in ((10, 'I woke up without my truck. There is a list in my pocket, and it is in my own hand.'), (100, 'I drove 77 home.')):
            data += sub('INDX', P('<h', stage)) + sub('QSDT', bytes([stage == 100])) + sub('CNAM', log) + empty
        goals = [(10 + 10 * n, f'Find {thing}.', PART + 3 * k + n) for n, thing in enumerate(('a fission battery', 'a conductor', 'duct tape'))]
        for number, words, target in (*goals, (40, 'Get 77 running.', HELD + 6), (50, 'Drive 77 home.', HELD + 6)):
            data += sub('QOBJ', P('<i', number)) + sub('NNAM', words) + sub('QSTA', P('<II', target, 0))
        quests.append(rec('QUST', QUEST + k, data))
    return notes, quests


def made(out, script):
    """Gives (groups for the plugin; statics; lights; persistent places; still places), as last_hill.made does."""
    files, uses, stats, lamps = records(script)
    held, still = places()
    notes, quests = lists()
    for path, raw in files.items():
        target = Path(out) / path
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as stream:
            stream.write(raw)
    groups = b''.join(group(kind, 0, b''.join(rows)) for kind, rows in (('ACTI', uses), ('NOTE', notes), ('QUST', quests)))
    return groups, b''.join(stats), b''.join(lamps), held, still
