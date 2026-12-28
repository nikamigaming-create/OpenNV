"""The stop on The Long Haul, over the vault: a small old gas station that somebody looks after, a diner beside it, and the road.

A place of its own in OpenNV.esp under the open sky, put together from New Vegas's own pieces, which the plugin only names. Ours are the
ground and the tall sign by the road. North is +y. The road runs along y in the east, the desert closes the place on all sides.
"""
import struct
from math import radians
import numpy as np
import build as b
from wastes.classic import nif
from wastes.crosscountry.records import group, rec, sub

P, OWN = struct.pack, 1 << 24
CELL, STAND, FIRST = OWN | 0xD00, OWN | 0xD01, OWN | 0xD20             # the place, where one comes in, the first of what stands here
ROAD_X, LONG, HALF, STEP = 1950, 1024, 7168, 128                       # where the road runs, one piece of it, how far the land reaches, and how fine it is
HATCH_HERE, LADDER_HERE, OPENS = OWN | 0xD02, OWN | 0xD03, 0x120FBE  # the two ends of the way down, and how it sounds
CLIMATE, DAY = 0x08809B, b'\x81'                                       # an inside place with the sky of the land

STATION, PUMPS, DINER, ROAD, POLE = 0x0BAF4E, 0x0BAF4F, 0x0367DA, 0x01DD45, 0x12761F
JUKEBOX, NUKA, SUNSET, STOVE, UMBRELLA, WINDMILL, TANK, CLOTHES = 0x10973F, 0x167C08, 0x167C01, 0x07FC0E, 0x11A703, 0x11E6E3, 0x105CBB, 0x12B3F2
TRUCK, TRAILER, TIRES, TIRES2, BENCH, LAMP, GRILL, MAIL, BOARD = 0x17150C, 0x0BAFE6, 0x03DDBB, 0x0B834D, 0x0AF697, 0x109CAC, 0x07C245, 0x167A9F, 0x1728D6
YUCCAS, CACTI = (0x0E8B32, 0x0E8AA1, 0x0E8A9B), (0x10AB65, 0x10AB64, 0x0EC01A, 0x0EC019, 0x0EC017, 0x0EC016)

# What stands where: number, x, y, z, turn. The house and its pumps stand as they do in Goodsprings.
YARD = [(STATION, 0, 0, 0, 270), (PUMPS, 1012, 13, 33, 270), (DINER, 260, 2150, 218, 180),
        (NUKA, 520, -430, 0, 90), (SUNSET, 520, -330, 0, 90), (BENCH, 540, 330, 0, 90), (JUKEBOX, 690, 1720, 68, 90),
        (UMBRELLA, 1040, 1650, 0, 0), (UMBRELLA, 1130, 2560, 0, 40), (UMBRELLA, 980, 2820, 0, 80), (GRILL, 760, 1420, 0, 0),
        (WINDMILL, -900, 900, 0, 200), (TANK, -760, 1450, 0, 0), (CLOTHES, -700, -700, 0, 20), (MAIL, 1560, 900, 0, 90),
        (TRUCK, 620, -1500, 0, 20), (TRAILER, 150, -2150, 0, 8), (TIRES, -330, -520, 0, 0), (TIRES2, -250, -600, 0, 30),
        (LAMP, 1500, -700, 0, 270), (LAMP, 1500, 1500, 0, 270), (BOARD, 2900, 3300, 0, 215)]
HATCH, LADDER = (-90, 210, 27, 90), (500, -1760, 2, 0)             # the way down, in the back corner of the garage, and where it ends in the vault
SIGN = (1480, 560, 0, 90)                                              # our own THE LONG HAUL, tall enough to be read from far down the road

def height(x, y):
    """Level where people walk and drive, then a ditch, low waves, and hills that close the place."""
    road = np.abs(x - ROAD_X); yard = np.maximum(np.abs(x - 500) - 1500, np.abs(y - 500) - 3100)
    away = np.minimum(np.maximum(road - 420, 0), np.maximum(yard, 0)); wild = np.clip(away / 900, 0, 1) ** 2
    waves = 80 * np.sin(x / 410 + 1) * np.cos(y / 290) + 40 * np.sin(x / 170 - y / 330)
    edge = np.maximum(np.abs(x - 500), np.abs(y)); hills = np.clip((edge - 3800) / 2600, 0, 1) ** 1.6 * (900 + 260 * np.sin(x / 700 + 2) + 240 * np.cos(y / 610))
    pass_ = 1 - np.exp(-(np.maximum(road - 380, 0) / 700) ** 2)        # the road finds its way through
    return wild * waves + hills * pass_ - 4

def ground():
    """The desert of the stop with a shape to walk on. Darker where wheels and feet went for two hundred years."""
    side = np.arange(-HALF, HALF + 1, STEP, float); n = len(side); x, y = (k.ravel() for k in np.meshgrid(side, side)); z = height(x, y); e = 4.
    slope = np.c_[(height(x - e, y) - height(x + e, y)) / (2 * e), (height(x, y - e) - height(x, y + e)) / (2 * e), np.ones(len(x))]; normal = slope / np.linalg.norm(slope, axis=1)[:, None]
    i = (np.arange(n - 1) + np.arange(n - 1)[:, None] * n).ravel(); faces = np.r_[np.c_[i, i + 1, i + n + 1], np.c_[i, i + n + 1, i + n]]
    used = np.exp(-(np.maximum(np.maximum(np.abs(x - 950) - 700, np.abs(y - 600) - 1900), 0) / 420) ** 2); colour = np.tile((1 - .26 * used)[:, None], 3)
    skin = nif.Skin('textures\\landscape\\scrubdirtstripNV01.dds', 'textures\\landscape\\scrubdirtcanyon01_n.dds', shine=0., gloss=10.); parts = []
    for part in np.array_split(faces.reshape(2, n - 1, n - 1, 3).swapaxes(0, 1).reshape(-1, 3), 4):                 # a shape holds at most 65535 points
        points, again = np.unique(part, return_inverse=True); parts.append(b.Piece([nif.Mesh(skin, np.c_[x, y, z][points], normal[points], np.c_[x, y][points] / 512, np.c_[colour, np.ones(len(x))][points], again.reshape(-1, 3))]))
    return b.model('FCStopGround', parts, (np.c_[x, y, z], faces))

def rows():
    """Everything that stands here: number, x, y, z, turn, size."""
    here = [(*row, 1.) for row in YARD] + [(ROAD, ROAD_X, y + LONG / 2, 0, 90, 1.) for y in range(-HALF, HALF, LONG)] + [(POLE, ROAD_X + 620, y, 150, 90, 1.) for y in range(-6200, 6400, 2048)]
    luck = np.random.default_rng(66)
    while len(here) < 190:
        x, y = luck.uniform(-5600, 5600, 2); near_road, in_yard = abs(x - ROAD_X) < 460, -500 < x < 1750 and -2500 < y < 3000
        if near_road or in_yard: continue
        plant = int(luck.choice(YUCCAS if luck.random() < .7 else CACTI)); here.append((plant, x, y, float(height(x, y)) + 2, luck.uniform(0, 360), luck.uniform(.8, 1.5)))
    return here

def way_down():
    """The hatch and the ladder, each the other's end. The ladder is not there until somebody has found the stop. Gives the doors, the hatch and the ladder."""
    door = lambda number, name, says, model, *size: rec('DOOR', OWN | number, sub('EDID', name) + sub('OBND', P('<6h', *size)) + sub('FULL', says) + sub('MODL', model) + sub('SNAM', P('<I', OPENS)) + sub('FNAM', b'\0'))
    ends = lambda number, base, here, other, x, y, z, turn, flags: rec('REFR', number, sub('NAME', P('<I', OWN | base)) + sub('XTEL', P('<I6fI', other, x, y, z, 0, 0, radians(turn), 0)) + sub('DATA', P('<6f', *here[:3], 0, 0, radians(here[3]))), flags)
    doors = door(0xD12, 'FCStopHatch', 'Hatch', r'architecture\HooverDam\NVHooverDamSecurityCheckpointHatch.NIF', -53, -59, -10, 54, 59, 8) + door(0xD13, 'FCVaultLadder', 'Ladder to the stop', r'dungeons\NVHooverDam\NVHooverDamSecurityCheckpointLadderHatch.NIF', -104, -60, 0, 3, 58, 371)
    return doors, ends(HATCH_HERE, 0xD12, HATCH, LADDER_HERE, LADDER[0] - 110, LADDER[1], 4, 270, 0x400), ends(LADDER_HERE, 0xD13, LADDER, HATCH_HERE, HATCH[0] + 130, HATCH[1], 24, 90, 0xC00)

def made(folder, hatch):
    """Writes the ground. Gives the records of the models, and the place with the ``hatch`` in it."""
    (folder / 'StopGround.nif').write_bytes(ground())
    stat = lambda number, name, *size: rec('STAT', OWN | number, sub('EDID', 'FC' + name) + sub('OBND', P('<6h', *size)) + sub('MODL', f'{b.FOLDER}\\{name}.nif'))
    stats = stat(0xD10, 'StopGround', -HALF, -HALF, -100, HALF, HALF, 1400) + stat(0xD11, 'RoadSign', -120, -120, 0, 120, 120, 720)
    refs = b''.join(rec('REFR', FIRST + k, sub('NAME', P('<I', base)) + (sub('XSCL', P('<f', size)) if size != 1 else b'') + sub('DATA', P('<6f', x, y, z, 0, 0, radians(turn))))
                    for k, (base, x, y, z, turn, size) in enumerate([(OWN | 0xD10, 0, 0, 0, 0, 1.), (OWN | 0xD11, *SIGN, 1.)] + rows()))
    light = bytes((92, 88, 84, 0)) + bytes((255, 226, 178, 0)) + bytes((196, 178, 150, 0)) + P('<2f2i3f', 3000, 26000, 300, 45, 1., 26000, 1.)
    said = sub('EDID', 'FCStop') + sub('FULL', 'The Long Haul') + sub('DATA', DAY) + sub('XCLL', light) + sub('XCCM', P('<I', CLIMATE))
    return stats, rec('CELL', CELL, said) + group(CELL, 6, group(CELL, 8, b.ref(STAND, 0x34, (1500, -300, 20), name='FCStopStand', persist=True) + hatch) + group(CELL, 9, refs))
