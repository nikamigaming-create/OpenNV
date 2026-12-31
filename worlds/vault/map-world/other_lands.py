"""The roads to the other lands: what the drives to Vault 13, Arroyo and Florida end in, and the list for the truck afterwards.

All of it stands in the cell of the road, like the last hill, so a change of place is half a second of black and no loading. The door of
Vault 13 stands at DOOR, the load that is burnt on the way to Arroyo at LOAD, and the flood of Florida comes to the truck itself.
begin/Land*.txt play it. The lands are plugins of their own. They are asked for at run time and are never masters of this one.
"""
from dataclasses import dataclass
from math import pi
from pathlib import Path
import struct

import numpy as np

import build as b
from hazards import Coachwork
from last_hill import AWAY, FOLDER as HILL_FOLDER, NIGHT, speck
from worlds.classic import nif
from wastes.crosscountry.records import group, rec, ref, sub

P = struct.pack
BASE, LIGHT, HELD, BURNING, STILL, QUEST, LETTER, PART = (b.OWN | k for k in (0x1E00, 0x1E10, 0x1E20, 0x1E28, 0x1E30, 0x1E80, 0x1E88, 0x1E90))
AIRSHIP = b.OWN | 0x1E38
CREW = b.OWN | 0x1E3C
DOOR, LOAD, SKY = (15000, -19500), (-15000, -19500), (21000, 14000)       # nothing is drawn much beyond 32000 from the middle of a cell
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


GREY, STEEL, LINK, LAMP, NIGHT_LAND, RIVER = (78, 80, 70), (52, 54, 50), (62, 52, 42), (255, 214, 140), (16, 22, 24), (58, 70, 78)
BELOW = 5200                                           # so far under the ship lies the land


def airship():
    """Seventy metres of patched canvas and steel, seen from under it. Its middle is the hatch in the floor of the gondola."""
    body = Coachwork()
    along, round_ = np.linspace(-1, 1, 33), np.linspace(0, 2 * pi, 33)[:-1]
    wide = 640 * np.sqrt(np.clip(1 - along ** 2, 0, 1)) ** .8 + 2
    rib = 1 + .018 * (np.arange(33) % 4 == 0)
    hull = np.stack([np.stack((r * k * np.sin(round_), np.full(32, 2600 * a), 880 + r * k * np.cos(round_)), 1) for a, r, k in zip(along, wide, rib)])
    patched = np.random.default_rng(97).uniform(.72, 1, (33, 32))[:, :, None] * np.array(GREY)
    body.surface(hull, patched, 'worn', closed=True)
    for side in (-1, 1):                               # fins, and the engines on their arms
        body.box((side * 330 - 200, -2560, 868), (side * 330 + 200, -2060, 892), STEEL, 'worn')
        for y in (-900, 700):
            body.rod([(side * 480, y, 560), (side * 720, y, 430)], 14, STEEL, 'worn')
            body.lathe((side * 720, y - 130, 430), (0, 1, 0), [(0, 20), (24, 62), (210, 70), (262, 34)], STEEL, 'worn')
            for turn in (.4, .4 + pi / 2):
                body.rod([(side * 720 - 150 * np.cos(turn), y + 276, 430 - 150 * np.sin(turn)), (side * 720 + 150 * np.cos(turn), y + 276, 430 + 150 * np.sin(turn))], 7, LINK, 'worn')
    body.box((-12, -2560, 1080), (12, -2060, 1430), STEEL, 'worn')
    for low, high in (((-150, -560, 0), (-46, 560, 210)), ((46, -560, 0), (150, 560, 210)), ((-46, -560, 0), (46, -52, 210)), ((-46, 52, 0), (46, 560, 210)), ((-46, -52, 196), (46, 52, 210))):
        body.box(low, high, STEEL, 'worn')
    for y in range(-480, 481, 160):                    # windows with somebody behind them who is still awake
        for side in (-1, 1):
            body.box((side * 151 - 2, y - 38, 96), (side * 151 + 2, y + 38, 150), LAMP, 'coal')
    for y in (-46, 46):
        body.box((-46, y - 3, 60), (46, y + 3, 72), LAMP, 'coal')
    for x in (-60, 60):                                # what holds the gondola to the hull
        for y in (-500, -160, 160, 500):
            body.rod([(x, y, 206), (x * 2.4, y * 1.2, 330)], 6, LINK, 'worn')
    body.box((-160, 540, -14), (-140, 560, 0), RED, 'tail')
    body.box((140, 540, -14), (160, 560, 0), RED, 'tail')
    return body.meshes()


def anchor():
    """An anchor made for something that floats on water, and the chain it hangs on. Its middle is the shackle, the chain goes up from there."""
    body = Coachwork()
    body.rod([(0, 0, 0), (0, 0, -176)], (9, 13), STEEL, 'worn', 10)
    body.rod([(-58, 0, -22), (58, 0, -22)], 7, STEEL, 'worn', 8)
    for side in (-1, 1):
        bend = [(side * 104 * np.sin(a), 0, -72 - 104 * np.cos(a)) for a in np.linspace(0, 1.32, 9)]
        body.rod(bend, np.linspace(14, 8, 9), STEEL, 'worn', 9)
        tip, along = np.array(bend[-1]), np.array((side * np.cos(1.32), 0, np.sin(1.32)))
        inward = np.array((-side * np.sin(1.32), 0, np.cos(1.32))) * 5
        spade = [[tip + inward * deep + along * far + (0, wide * edge, 0) for edge in (-1, 1)] for far, wide, deep in ((-46, 5, 1), (-14, 30, 1.6), (6, 27, 1.6), (44, 1, 0))]
        body.surface(spade, STEEL, 'worn', both=True)
    for k in range(34):
        z, flat = 12 + 21.5 * k, k % 2
        ring = [(6.6 * np.cos(a), 0, z + 13 * np.sin(a)) if flat else (0, 6.6 * np.cos(a), z + 13 * np.sin(a)) for a in np.linspace(0, 2 * pi, 13)]
        body.rod(ring, 2.5, LINK, 'worn', 6, caps=False)
    return body.meshes()


def below():
    """Three states by night: black fields, a river that still shines, and seven fires."""
    body = Coachwork()
    x, y = np.meshgrid(np.linspace(-11000, 11000, 34), np.linspace(-11000, 11000, 34))
    shade = np.random.default_rng(1804).uniform(.6, 1.25, x.shape)[:, :, None] * np.array(NIGHT_LAND)
    body.surface(np.stack((x, y, 0 * x), 2), shade, 'matte')
    line = np.linspace(-11000, 11000, 60)
    bed = 900 * np.sin(line / 2100) + 420 * np.sin(line / 830 + 1)
    body.surface(np.stack((np.stack((bed - 210, line, 0 * line + 14), 1), np.stack((bed + 210 + 60 * np.sin(line / 500), line, 0 * line + 14), 1))), RIVER, 'metal', both=True)
    for px, py in ((1500, 900), (1580, 980), (-2300, 2600), (-900, -1700), (3600, -2400), (2900, 4100), (-4200, -900)):
        body.box((px - 16, py - 16, 16), (px + 16, py + 16, 40), LAMP, 'coal')
    return body.meshes()


# name, model, name under the crosshair, solid block. Their order is the order of their numbers from BASE on.
THINGS = (('Door', None, 'Vault Door', ((-150, -14, 0), (150, 14, 260))), ('Load', cargo, 'The Load', ((-66, -26, 0), (62, 30, 74))),
          ('Water', water, None, None), ('Sign', neon, None, None), ('Ground', ground, None, None), ('Rock', rock, None, None),
          ('Airship', airship, None, None), ('Anchor', anchor, None, None), ('Below', below, None, None))
# name, place, reach, colour, power: as LandLight.txt counts them
LIGHTS = (('Moon', (DOOR[0] + 180, DOOR[1] - 160, 230), 1500, (120, 142, 184), 1.1), ('Noon', (DOOR[0] - 200, DOOR[1] - 260, 700), 2600, (255, 240, 208), 2.2),
          ('Dusk', (DOOR[0] - 500, DOOR[1] - 260, 200), 1900, (255, 128, 62), 1.5), ('Fire', (LOAD[0], LOAD[1] + 130, 120), 1300, (255, 146, 58), 2.),
          ('Crack', (DOOR[0], DOOR[1] + 130, 110), 900, (255, 236, 190), 3.),
          ('Flash', (300, 900, 900), 5200, (196, 212, 255), 3.4), ('Hatch', (SKY[0], SKY[1], 40), 760, (255, 204, 132), 2.4),
          ('Cloud', (SKY[0] - 700, SKY[1] - 500, -500), 4200, (128, 146, 190), .7))


@dataclass(frozen=True)
class Spot:
    """A place in somebody else's plugin: so far from one of its markers, and where a truck there looks. `ground`: nobody has measured the height."""
    plugin: str
    marker: str
    off: tuple = (0, 0, 0)
    ground: bool = False
    turn: int = 0


@dataclass(frozen=True)
class Land:
    """Where 77 stands, where the battery, the conductor and the tape lie, where one gets out, and how the list names the three places."""
    name: str
    truck: Spot
    parts: tuple
    out: Spot
    places: str

    @property
    def spots(self):
        return self.truck, *self.parts, self.out


# The numbers are those of the plates on the map. Parts lie beside something that was there before: a camp, somebody's bottles, a trailer.
LANDS = {
    1: Land('the Mojave', Spot('FalloutNV.esm', '109040', (1376, -302, -43), turn=350),
            (Spot('FalloutNV.esm', '1531FD', (-142, -250, -43)), Spot('FalloutNV.esm', '0E3938', (72, -1610, -868)), Spot('FalloutNV.esm', '1088F6', (930, 340, -208))),
            Spot('FalloutNV.esm', '109040', (814, -48, -23)), 'the trailer with the wolf on it, the well at Goodsprings Source, the cemetery on the hill. The tape is where they cut it off me'),
    2: Land('the Capital', Spot('Fallout3.esm', '01D4E3'),
            (Spot('Fallout3.esm', '0032D4', (1080, -420, -728)), Spot('Fallout3.esm', '0438B2', (70, 880, -112)), Spot('Fallout3.esm', '01D4E3', (-30, 455, -2))),
            Spot('Fallout3.esm', '01D4E3', (340, 171, -20)), 'the slope under the vault, the rubble by Megaton, a doorstep in Springvale'),
    3: Land('Vault 13', Spot('FCFallout1.esp', '001100', (420, 260, 0), True),
            tuple(Spot('FCFallout1.esp', at, (60, 40, 30)) for at in ('001101', '001102', '00110D')),
            Spot('FCFallout1.esp', '001100'), 'Vault 15, Shady Sands, the crash house at Junktown'),
    4: Land('Arroyo', Spot('FCFallout2.esp', '001100', (420, 260, 0), True),
            tuple(Spot('FCFallout2.esp', at, (60, 40, 30)) for at in ('001116', '001102', '001101')),
            Spot('FCFallout2.esp', '001100'), 'the village at Arroyo, Klamath, the Den'),
    5: Land('the Midwest', Spot('FCTactics.esp', '040013', turn=90), tuple(Spot('FCTactics.esp', at, (0, 0, 12)) for at in ('040014', '040015', '040016')),
            Spot('FCTactics.esp', '040010'), 'the hut in the north-west of Brahmin Wood, the yard in the north-east, the ruin south of the gorge road'),
    7: Land('Florida', Spot('HighWater.esp', '001440', turn=198), tuple(Spot('HighWater.esp', at, (0, 0, 12)) for at in ('001442', '001443', '000A3E')),
            Spot('HighWater.esp', '00143F'), 'the big nest off the Low Road, where the man lies, the camp of the skinners, the luggage on the hotel terrace in Miami'),
}


def spots():
    """LandSpot.txt, written from LANDS: puts a thing where that land has the truck (0), a part (1 to 3) or somebody who gets out (4)."""
    lines = ['; Written by other_lands.py. Gives 0 if there is no such place, 2 if the thing still has to be set on the ground.',
             'int iLand', 'int iWhat', 'int iGround', 'float fX', 'float fY', 'float fZ', 'float fTurn', 'ref rThing', 'ref rMark',
             'begin function {iLand, iWhat, rThing}', '    SetFunctionValue 0']
    word = 'if'
    for number, land in LANDS.items():
        for what, spot in enumerate(land.spots):
            lines += [f'    {word} iLand == {number} && iWhat == {what}', f'        let rMark := GetFormFromMod "{spot.plugin}" "{spot.marker}"']
            lines += [f'        let f{axis} := {far}' if far >= 0 else f'        let f{axis} := 0 - {-far}' for axis, far in zip('XYZ', spot.off) if far]
            lines += [f'        let fTurn := {spot.turn}'] * bool(spot.turn) + ['        let iGround := 1'] * spot.ground
            word = 'elseif'
    lines += ['    endif', '    if eval !(IsReference rMark) || !(IsReference rThing)', '        return', '    endif',
              '    rThing.MoveTo rMark fX fY fZ', '    if iWhat == 0', '        rThing.SetAngle Z fTurn', '    endif', '    SetFunctionValue (1 + iGround)', 'end', '']
    return '\n'.join(lines)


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
            ref(HELD + 6, NOWHERE, AWAY[:3], name='FCLandTruckHere', persist=True),
            ref(HELD + 7, NOWHERE, AWAY[:3], name='FCLandThere', persist=True),
            ref(AIRSHIP, BASE + 6, (0, -27000, -9000), name='FCLandAirshipRef', persist=True),
            ref(AIRSHIP + 1, BASE + 7, (0, -27000, -9000), name='FCLandAnchorRef', persist=True),
            ref(AIRSHIP + 2, BASE + 8, (0, -27000, -9000), name='FCLandBelowRef', persist=True)]
    held += [ref(BURNING + k, LIGHT + k, at, name=f'FCLand{name}Ref', persist=True, flags=off) for k, (name, at, *_) in enumerate(LIGHTS)]
    held += [ref(PART + 3 * land + n, thing, (60 * land + 20 * n, AWAY[1], -900), name=f'FCLand{land}Part{n}', persist=True)
             for land in LANDS for n, thing in enumerate((BATTERY, CONDUCTOR, TAPE))]
    still = [ref(STILL, BASE + 4, (*DOOR, 0)), ref(STILL + 1, BASE + 5, (DOOR[0], DOOR[1] + 200, 0)), ref(STILL + 2, GEAR_DOOR, (DOOR[0], DOOR[1] + 200, 0)),
             ref(STILL + 3, BASE + 4, (*LOAD, 0))]
    return b''.join(held), b''.join(still)


def lists():
    """The note and the quest for each land that has ground for a truck."""
    empty = sub('SCHR', bytes(18) + b'\1\0')
    quests, notes = [], []
    for k, land in LANDS.items():
        text = (f'77, {land.name}. In my own hand, so I must have been out here before the lights went.\r\n\r\nShe wants a fission battery, a conductor and a roll of duct tape. '
                f'I drove past all three on the way: {land.places}.\r\n\r\nThen back to her. She stands by the road where I left her.')
        notes.append(rec('NOTE', LETTER + k, sub('EDID', f'FCLandList{k}') + sub('OBND', bytes(12)) + sub('FULL', f'What 77 Needs - {land.name}') + sub('DATA', b'\1') + sub('TNAM', text)))
        data = sub('EDID', f'FCLandTruck{k}') + sub('FULL', f'What 77 Needs: {land.name}') + sub('DATA', b'\0\x37' + bytes(6))
        for stage, log in ((10, 'I woke up without my truck. There is a list in my pocket, and it is in my own hand.'), (100, 'I drove 77 home.')):
            data += sub('INDX', P('<h', stage)) + sub('QSDT', bytes([stage == 100])) + sub('CNAM', log) + empty
        goals = [(10 + 10 * n, f'Find {thing}.', PART + 3 * k + n) for n, thing in enumerate(('a fission battery', 'a conductor', 'duct tape'))]
        for number, words, target in (*goals, (40, 'Get 77 running.', HELD + 6), (50, 'Drive 77 home.', HELD + 6)):
            data += sub('QOBJ', P('<i', number)) + sub('NNAM', words) + sub('QSTA', P('<II', target, 0))
        quests.append(rec('QUST', QUEST + k, data))
    return notes, quests


def crew():
    """What the crew of the airship says, sky_crew.py has recorded it. In both ears, as the hatch is right overhead."""
    shape = P('<BBbBIhBB5hhiii', 84, 28, 0, 0, 0x40, 0, 0, 0, 100, 50, 20, 5, 0, 60, 128, 0, 0)
    return rec('SOUN', CREW, sub('EDID', 'FCLandHookCrew') + sub('OBND', bytes(12)) + sub('FNAM', 'fx\\FCVault\\HookCrew.wav') + sub('RNAM', b'\0') + sub('SNDD', shape))


def made(out, script):
    """Gives (groups for the plugin; statics; lights; persistent places; still places), as last_hill.made does."""
    files, uses, stats, lamps = records(script)
    held, still = places()
    notes, quests = lists()
    files[Path('nvse/user_defined_functions/FCVault/LandSpot.txt')] = spots().encode('ascii')
    files[Path('sound/fx/FCVault/HookCrew.wav')] = (Path(__file__).resolve().parent / 'sounds/hook_crew.wav').read_bytes()
    for path, raw in files.items():
        target = Path(out) / path
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as stream:
            stream.write(raw)
    groups = b''.join(group(kind, 0, b''.join(rows)) for kind, rows in (('ACTI', uses), ('NOTE', notes), ('QUST', quests), ('SOUN', [crew()])))
    return groups, b''.join(stats), b''.join(lamps), held, still
