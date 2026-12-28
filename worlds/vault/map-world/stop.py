"""The stop on The Long Haul, over the vault: a small old gas station that somebody looks after, a diner beside it, and the road.

A place of its own in OpenNV.esp under the open sky, put together from New Vegas's own pieces, which the plugin only names. Ours are the
ground and the tall sign by the road. North is +y. The road runs along y in the east, the desert closes the place on all sides.
"""
import hashlib, struct
from math import radians
from pathlib import Path
import numpy as np
import build as b
import folk, shapes, walk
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
# Inside: what a guest sits on, eats from and walks past. The diner's floor is at 35 and its counter at 111, the garage's floor at 17.
TILL, STOOL, BOOTH, TABLE, CHAIR, LAWN = OWN | 0xD14, 0x07DF86, 0x07DF90, 0x1083A5, 0x0157F2, 0x153553
URN, RADIO, BENCHWORK, RACK, ENGINE, TIRE, BUCKET, SHADE = 0x02E3B2, 0x16B668, 0x075005, 0x01CC27, 0x0CBC8E, 0x03DDBA, 0x127B45, 0x015744
ROOMS = [(STOOL, 292, y, 59, 270) for y in range(1840, 2560, 100)]
for x, y in ((90, 2700), (300, 2700), (90, 1590), (300, 1590)): ROOMS += [(BOOTH, x - 48, y, 55, 90), (BOOTH, x + 48, y, 55, 270), (TABLE, x, y, 35, 90)]
ROOMS += [(TILL, 205, 2190, 111, 270), (URN, 205, 1880, 143, 90), (RADIO, 205, 2460, 111, 90)] + [(SHADE, x, y, 395, 0) for x, y in ((340, 1800), (340, 2150), (340, 2500), (100, 2150))]
ROOMS += [(BENCHWORK, 60, 70, 34, 0), (RACK, 70, 345, 17, 180), (RACK, 200, 345, 17, 180), (ENGINE, -170, 80, 45, 30), (TIRE, -170, 310, 17, 60), (BUCKET, 280, 330, 17, 0), (SHADE, 60, 200, 290, 0)]
ROOMS += [(LAWN, 470, 60, 29, 90), (LAWN, 480, -60, 29, 80), (LAWN, 1040, 1740, 29, 180), (LAWN, 1130, 2470, 29, 0)]
# Lights: colour, how far they reach, how strong, and where they hang.
LIGHTS = [('Diner', (255, 204, 138), 520, 1.5, ((320, 1750, 320), (320, 2150, 320), (320, 2550, 320), (90, 2150, 320))), ('Garage', (255, 190, 120), 430, 1.4, ((60, 200, 230),)),
          ('Pumps', (255, 214, 160), 620, 1.3, ((760, 13, 260),)), ('Porch', (255, 176, 104), 420, 1.2, ((640, 2150, 230),))]
WALK, GATE = OWN | 0xEA0, (40, 210, 17)                                 # the ground people walk on, and where one stands at the hatch
WALK_LOW, WALK_HIGH, WALK_FROM = (-480, -2496), (1728, 3024), (1500, -300)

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

def furnished(): return [(*row, 1.) for row in ROOMS]

def walked():
    """The walking ground's points and triangles. Looking at every shape takes a quarter of a minute, so it is kept until something here moves."""
    near = [row for row in rows() if WALK_LOW[0] - 200 < row[1] < WALK_HIGH[0] + 700 and WALK_LOW[1] - 300 < row[2] < WALK_HIGH[1] + 300] + [row for row in furnished() if row[0] != TILL]
    mark = hashlib.sha256(repr((near, WALK_LOW, WALK_HIGH, WALK_FROM)).encode() + Path(walk.__file__).read_bytes()).hexdigest(); kept = Path(__file__).with_name('walked.npz')
    if kept.exists() and str((old := np.load(kept))['mark']) == mark: return old['points'], old['faces']
    points, faces = walk.net(walk.Ground(WALK_LOW, WALK_HIGH, height, shapes.placed(near)).tiles(WALK_FROM), WALK_LOW); np.savez(kept, mark=mark, points=points, faces=faces); return points, faces

def lamps():
    """The lamps as things, and each where it hangs."""
    things = refs = b''; count = 0
    for k, (name, colour, reach, strength, places) in enumerate(LIGHTS):
        things += rec('LIGH', OWN | 0xEB0 + k, sub('EDID', f'FCStop{name}Light') + sub('OBND', bytes(12)) + sub('DATA', P('<iI4BIffIf', -1, reach, *colour, 0, 0, 1., 90., 0, 0.)) + sub('FNAM', P('<f', strength)))
        for at in places: refs += b.ref(OWN | 0xEC0 + count, OWN | 0xEB0 + k, at); count += 1
    return things, refs

def way_down():
    """The hatch and the ladder, each the other's end. The ladder is not there until somebody has found the stop. Gives the doors, the hatch and the ladder."""
    door = lambda number, name, says, model, *size: rec('DOOR', OWN | number, sub('EDID', name) + sub('OBND', P('<6h', *size)) + sub('FULL', says) + sub('MODL', model) + sub('SNAM', P('<I', OPENS)) + sub('FNAM', b'\0'))
    ends = lambda number, base, here, other, x, y, z, turn, flags: rec('REFR', number, sub('NAME', P('<I', OWN | base)) + sub('XTEL', P('<I6fI', other, x, y, z, 0, 0, radians(turn), 0)) + sub('DATA', P('<6f', *here[:3], 0, 0, radians(here[3]))), flags)
    doors = door(0xD12, 'FCStopHatch', 'Hatch', r'architecture\HooverDam\NVHooverDamSecurityCheckpointHatch.NIF', -53, -59, -10, 54, 59, 8) + door(0xD13, 'FCVaultLadder', 'Ladder to the stop', r'dungeons\NVHooverDam\NVHooverDamSecurityCheckpointLadderHatch.NIF', -104, -60, 0, 3, 58, 371)
    return doors, ends(HATCH_HERE, 0xD12, HATCH, LADDER_HERE, LADDER[0] - 110, LADDER[1], 4, 270, 0x400), ends(LADDER_HERE, 0xD13, LADDER, HATCH_HERE, HATCH[0] + 130, HATCH[1], 24, 90, 0xC00)

def made(folder, hatch):
    """Writes the ground. Gives the records of the models, of the lamps, of the walking ground, of the people by kind, and the place with the ``hatch`` in it."""
    (folder / 'StopGround.nif').write_bytes(ground())
    stat = lambda number, name, *size: rec('STAT', OWN | number, sub('EDID', 'FC' + name) + sub('OBND', P('<6h', *size)) + sub('MODL', f'{b.FOLDER}\\{name}.nif'))
    stats = stat(0xD10, 'StopGround', -HALF, -HALF, -100, HALF, HALF, 1400) + stat(0xD11, 'RoadSign', -120, -120, 0, 120, 120, 720)
    stats += rec('STAT', TILL, sub('EDID', 'FCTill') + sub('OBND', P('<6h', -15, -19, 0, 14, 10, 34)) + sub('MODL', r'Clutter\Grocery\CashRegister01.NIF'))
    put = lambda first, things: b''.join(rec('REFR', first + k, sub('NAME', P('<I', base)) + (sub('XSCL', P('<f', size)) if size != 1 else b'') + sub('DATA', P('<6f', x, y, z, 0, 0, radians(turn)))) for k, (base, x, y, z, turn, size) in enumerate(things))
    bulbs, shine = lamps(); points, faces = walked(); path, known = walk.made(WALK, CELL, points, faces, [(HATCH_HERE, GATE)]); things, talk, quest, days, here = folk.made()
    refs = put(FIRST, [(OWN | 0xD10, 0, 0, 0, 0, 1.), (OWN | 0xD11, *SIGN, 1.)] + rows()) + put(OWN | 0xF00, furnished()) + shine
    light = bytes((92, 88, 84, 0)) + bytes((255, 226, 178, 0)) + bytes((196, 178, 150, 0)) + P('<2f2i3f', 3000, 26000, 300, 45, 1., 26000, 1.)
    said = sub('EDID', 'FCStop') + sub('FULL', 'The Long Haul') + sub('DATA', DAY) + sub('XCLL', light) + sub('XCCM', P('<I', CLIMATE))
    place = rec('CELL', CELL, said) + group(CELL, 6, group(CELL, 8, b.ref(STAND, 0x34, (1500, -300, 20), name='FCStopStand', persist=True) + hatch + here) + group(CELL, 9, path + refs))
    return stats, bulbs, known, (things, talk, quest, days), place
