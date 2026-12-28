"""The night road of the departures: the truck stands still and the road runs past it.

A place of its own in OpenNV.esp, put together from New Vegas's own road, poles and plants. Only the ground is ours.
North (+y) is ahead. Every piece on the road has a number in a row, so that the scripts can move them all.
"""
import struct
from math import radians
import numpy as np
import build as b
from wastes.classic import nif
from wastes.crosscountry.records import group, rec, sub

P, OWN = struct.pack, 1 << 24
CELL, STAND, FIRST = OWN | 0xA00, OWN | 0xA01, OWN | 0x1000        # the place, where the driver is, the first piece of the road
LONG, COUNT, WIDE = 1024, 14, 7168                                 # one stretch, how many there are, and how far the land reaches to each side
LANE = 150                                                         # the road lies this far to the left: one drives on the right
FLOOR, EYE = 44, 117.4                                             # what the driver stands on, unseen, and how high the eyes are over it
ROAD, POLE, YUCCAS, BOULDER = 0x01DD45, 0x12761F, (0x0E8B32, 0x0E8AA1, 0x0E8A9B), 0x0EA4C4
CLIMATE = 0x08809B

def height(x, y, kind):
    """Level beside the road, a ditch, then low waves of sand. The ends of all kinds fit each other."""
    away = np.abs(x + LANE); wild = np.clip((away - 420) / 900, 0, 1) ** 2 * np.sin(np.pi * y / LONG) ** 2
    waves = 70 * np.sin(x / 390 + kind * 2.1) * np.cos(y / 210 + kind) + 44 * np.sin(x / 170 - kind * 1.3 + y / 330)
    far = np.clip((away - 1400) / 5000, 0, 1) ** 1.5 * 700
    return -26 - 20 * np.exp(-((away - 480) / 90) ** 2) + wild * waves + far + np.clip((away - 420) / 900, 0, 1) * 36 * np.sin(x / 520)

def ground(kind):
    """One stretch of desert, finer near the road, in the game's own sand."""
    side = np.r_[-WIDE:-1600:512, -1600:1600:100, 1600:WIDE + 1:512].astype(float); along = np.linspace(0, LONG, 13)
    x, y = (k.ravel() for k in np.meshgrid(side, along)); z = height(x, y, kind); step = 4.
    slope = np.c_[(height(x - step, y, kind) - height(x + step, y, kind)) / (2 * step), (height(x, y - step, kind) - height(x, y + step, kind)) / (2 * step), np.ones(len(x))]
    n = slope / np.linalg.norm(slope, axis=1)[:, None]; a = len(side); i = (np.arange(a - 1) + np.arange(len(along) - 1)[:, None] * a).ravel()
    worn = np.clip(1 - .22 * np.exp(-((np.abs(x + LANE) - 360) / 70) ** 2), 0, 1)
    skin = nif.Skin('textures\\landscape\\scrubdirtstripNV01.dds', 'textures\\landscape\\scrubdirtcanyon01_n.dds', shine=0., gloss=10.)
    return nif.Mesh(skin, np.c_[x, y, z], n, np.c_[x, y] / 512, np.c_[np.tile(worn[:, None], 3), np.ones(len(x))], np.r_[np.c_[i, i + 1, i + a + 1], np.c_[i, i + a + 1, i + a]])

def pieces():
    """Everything that runs past: (what, x, y, z, turn, size)."""
    luck = np.random.default_rng(66); rows = []
    for k in range(COUNT):
        y = (k - 2) * LONG; kind = k % 3; rows += [(OWN | 0xA10 + kind, 0, y, 0, 0, 1.), (ROAD, -LANE, y + LONG / 2, -12, 90, 1.)]
        if k % 2 == 0: rows.append((POLE, 560, y + 300, 130, 90, 1.))
        for _ in range(4):
            x = float(luck.choice((-1, 1)) * luck.uniform(520, 1700)) - LANE; v = float(luck.uniform(80, LONG - 80)); size = float(luck.uniform(.8, 1.5))
            rows.append((int(luck.choice(YUCCAS)), x, y + v, float(height(np.array(x), np.array(v), kind)) + 4, float(luck.uniform(0, 360)), size))
        if k % 4 == 1: x, v = float(luck.choice((-1, 1)) * 1250), 500.; rows.append((BOULDER, x, y + v, float(height(np.array(x), np.array(v), kind)) + 40, float(luck.uniform(0, 360)), .9))
    return rows

# The beam of the truck, as three pools of light on the road: reach, strength, place. A cold moon is the light of the place itself.
BEAM = [(620, 1.5, (0, 420, 70)), (1050, 1.5, (-40, 1150, 120)), (1500, 1.1, (-90, 2300, 190))]

def made(folder, scripts):
    """Writes the models and the list of the pieces. Gives the records by kind, and the inside of the place."""
    stats = lights = refs = b''
    for kind in range(3):
        (folder / f'Ground{kind}.nif').write_bytes(b.model(f'FCGround{kind}', [b.Piece([ground(kind)])]))
        stats += rec('STAT', OWN | 0xA10 + kind, sub('EDID', f'FCRoadGround{kind}') + sub('OBND', P('<6h', -WIDE, 0, -200, WIDE, LONG, 900)) + sub('MODL', f'{b.FOLDER}\\Ground{kind}.nif'))
    floor = b.box((-60, -60, -4), (60, 60, 0), (.02, .02, .02)); (folder / 'CabFloor.nif').write_bytes(b.model('FCCabFloor', [b.Piece([floor])], (floor.v, floor.t)))
    stats += rec('STAT', OWN | 0xA13, sub('EDID', 'FCCabFloor') + sub('OBND', P('<6h', -60, -60, -4, 60, 60, 0)) + sub('MODL', f'{b.FOLDER}\\CabFloor.nif'))
    def put(number, base, x, y, z, turn, size=1.): return rec('REFR', number, sub('NAME', P('<I', base)) + (sub('XSCL', P('<f', size)) if size != 1 else b'') + sub('DATA', P('<6f', x, y, z, 0, 0, radians(turn))))
    for number, name, size in ((0xA14, 'Cab', (-60, -50, -100, 140, 180, 40)), (0xA15, 'CabWheel', (-18, -18, -6, 18, 18, 2))): stats += rec('STAT', OWN | number, sub('EDID', 'FC' + name) + sub('OBND', P('<6h', *size)) + sub('MODL', f'{b.FOLDER}\\{name}.nif'))
    refs += put(OWN | 0xA21, OWN | 0xA14, 0, 0, FLOOR + EYE, 0)
    refs += rec('REFR', OWN | 0xA22, sub('NAME', P('<I', OWN | 0xA15)) + sub('DATA', P('<6f', 0, 35, FLOOR + EYE - 35, radians(-62), 0, 0)))      # the wheel lies back
    lights += rec('LIGH', OWN | 0xA34, sub('EDID', 'FCCabDials') + sub('OBND', bytes(12)) + sub('DATA', P('<iI4BIffIf', -1, 110, 255, 168, 88, 0, 0, 1., 90., 0, 0.)) + sub('FNAM', P('<f', 1.1))); refs += put(OWN | 0xA3C, OWN | 0xA34, 6, 26, FLOOR + EYE - 22, 0)
    rows = pieces(); refs += b''.join(put(FIRST + k, *row) for k, row in enumerate(rows)); refs += put(OWN | 0xA20, OWN | 0xA13, 0, 0, FLOOR, 0)
    for k, (reach, strength, at) in enumerate(BEAM):
        lights += rec('LIGH', OWN | 0xA30 + k, sub('EDID', f'FCRoadBeam{k}') + sub('OBND', bytes(12)) + sub('DATA', P('<iI4BIffIf', -1, reach, 255, 226, 178, 0, 0, 1., 90., 0, 0.)) + sub('FNAM', P('<f', strength))); refs += put(OWN | 0xA38 + k, OWN | 0xA30 + k, *at, 0)
    listed = [f'\tlet rPiece := GetFormFromMod "OpenNV.esp" "{FIRST + k & 0xffffff:06X}"\n\tplayer.AuxVarSetRef "*FCRoadPieces" rPiece {k}' for k in range(len(rows))]
    listed += [f'\tlet rPiece := GetFormFromMod "OpenNV.esp" "{0xA38 + k:06X}"\n\tplayer.AuxVarSetRef "*FCRoadBeams" rPiece {k}' for k in range(len(BEAM))]
    (scripts / 'RoadList.txt').write_text('; Written by road.py: every piece of the road by its number. Gives how many there are.\nref rPiece\nbegin function {}\n\tplayer.AuxVarErase "*FCRoadPieces"\n' + '\n'.join(listed) + f'\n\tSetFunctionValue {len(rows)}\nend\n', newline='\r\n')
    # A clear night with stars. The bit 80 gives an inside place the sky of the land.
    night = bytes((14, 18, 30, 0)) + bytes((20, 26, 42, 0)) + bytes((6, 8, 14, 0)) + P('<2f2i3f', 1500, 12000, 220, 40, 1., 12000, 1.)
    said = sub('EDID', 'FCRoad') + sub('FULL', 'The road') + sub('DATA', b'\x81') + sub('XCLL', night) + sub('XCCM', P('<I', CLIMATE))
    inside = rec('CELL', CELL, said) + group(CELL, 6, group(CELL, 8, b.ref(STAND, 0x34, (0, 0, FLOOR + 1), name='FCRoadStand', persist=True)) + group(CELL, 9, refs))
    return stats, lights, inside
