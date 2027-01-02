"""The stop on The Long Haul, over the vault: a small old gas station that somebody looks after, a diner beside it, and the road.

A place of its own in OpenNV.esp under the open sky, put together from New Vegas's own pieces, which the plugin only names. Ours are the
ground and the tall sign by the road. North is +y. The road runs along y in the east, the desert closes the place on all sides.
"""
import hashlib, struct
from math import radians
from pathlib import Path
import numpy as np
import build as b
import bay, folk, gear, places, shapes, walk
import funhouse, garage
from worlds.classic import nif
from wastes.crosscountry.records import group, rec, sub

P, OWN = struct.pack, 1 << 24
CELL, STAND, FIRST = OWN | 0xD00, OWN | 0xD01, OWN | 0xD20             # the place, where one comes in, the first of what stands here
ROAD_X, LONG, HALF, STEP = 1950, 1024, 7168, 128                       # where the road runs, one piece of it, how far the land reaches, and how fine it is
CLIFF = 6400                                                           # where the steep face round the place begins
HATCH_HERE, LADDER_HERE, OPENS = OWN | 0xD02, OWN | 0xD03, 0x120FBE  # the two ends of the way down, and how it sounds
CLIMATE, DAY = 0x08809B, b'\x81'                                       # an inside place with the sky of the land

STATION, PUMPS, DINER, ROAD, POLE = 0x0BAF4E, 0x0BAF4F, 0x0367DA, 0x01DD45, 0x12761F
JUKEBOX, NUKA, SUNSET, STOVE, UMBRELLA, WINDMILL, TANK, CLOTHES = 0x10973F, 0x167C08, 0x167C01, 0x07FC0E, 0x11A703, 0x11E6E3, 0x105CBB, 0x12B3F2
TRUCK, TRAILER, TIRES, TIRES2, BENCH, LAMP, GRILL, MAIL, BOARD = 0x17150C, 0x0BAFE6, 0x03DDBB, 0x0B834D, 0x0AF697, 0x109CAC, 0x07C245, 0x167A9F, 0x1728D6
JUNK = 0x0EADDD, 0x0EADDE
# The canyon the place lies in, out of the game's own rock: long walls, boulders for their foot, and the old highway tunnels.
WALLS, BOULDERS = (0x11988E, 0x11988D, 0x11988C), (0x119884, 0x119880, 0x11987A, 0x119879)
TUNNEL, COLLAPSE, TUNNEL_AT, TUNNEL_LONG = 0x055C1D, 0x03154C, 5650, 860      # the middle of the first piece, and from one to the next
YUCCAS, CACTI = (0x0E8B32, 0x0E8AA1, 0x0E8A9B), (0x10AB65, 0x10AB64, 0x0EC01A, 0x0EC019, 0x0EC017, 0x0EC016)

# What stands where: number, x, y, z, turn. The house and its pumps stand as they do in Goodsprings.
YARD = [(STATION, 0, 0, 0, 270), (PUMPS, 1012, 13, 22, 270), (DINER, 260, 2150, 218, 180),
        (NUKA, 520, -430, -4, 90), (SUNSET, 520, -330, -4, 90), (BENCH, 540, 330, -4, 90), (JUKEBOX, 690, 1720, 64, 270),
        (UMBRELLA, 1040, 1650, -4, 0), (UMBRELLA, 1130, 2560, -4, 40), (UMBRELLA, 980, 2820, -4, 80), (GRILL, 760, 1420, -4, 0),
        (WINDMILL, -900, 900, -4, 200), (TANK, -760, 1450, 0, 0), (CLOTHES, -700, -700, 0, 20), (MAIL, 1560, 900, -11, 90),
        (TRUCK, 60, -1400, 3, 4), (TRAILER, 660, -2960, 0, 96), (TIRES, -330, -520, 0, 0), (TIRES2, -250, -600, -4, 30),
        (LAMP, 1540, -760, -7, 270), (LAMP, 1540, 1180, -7, 270), (BOARD, 2900, 3300, 0, 215),
        (0x0225FE, -260, -2960, 8, 80), (TIRES, -790, -2250, 0, 40), (TIRES, -800, -2090, 0, 110), (TIRES2, -780, -2400, -4, 200)]
# Round the back of the truck yard, a fence of whatever the road left lying about.
FENCE = [(JUNK[k % 2], -900, -900 - 480 * k, 0, 0) for k in range(4)] + [(JUNK[k % 2], -650 + 480 * k, -2700, 0, 90) for k in range(2)]
# Inside: what a guest sits on, eats from and walks past. The diner's floor is at 35 and its counter at 111, the garage's floor at 17.
TILL, STOOL, BOOTH, TABLE, CHAIR, LAWN = OWN | 0xD14, 0x07DF86, 0x07DF90, 0x1083A5, 0x0157F2, 0x153553
URN, RADIO, BENCHWORK, RACK, ENGINE, TIRE, BUCKET, SHADE = 0x02E3B2, 0x16B668, 0x075005, 0x01CC27, 0x0CBC8E, 0x03DDBA, 0x127B45, 0x015744
ROOMS = [(STOOL, 292, y, 59, 270) for y in range(1840, 2560, 100)]
for x, y in ((90, 2700), (300, 2700), (90, 1590), (300, 1590)): ROOMS += [(BOOTH, x - 48, y, 55, 90), (BOOTH, x + 48, y, 55, 270), (TABLE, x, y, 35, 90)]
ROOMS += [(TILL, 205, 2190, 111, 270), (URN, 205, 1880, 143, 90), (RADIO, 205, 2460, 111, 90)] + [(SHADE, x, y, 400 if x == 340 else 395, 0) for x, y in ((340, 1800), (340, 2150), (340, 2500), (100, 2150))]
ROOMS += [(BENCHWORK, 60, 70, 34, 0), (RACK, 70, 345, 17, 90), (RACK, 200, 345, 17, 90), (ENGINE, -170, 80, 45, 30), (TIRE, -170, 310, 17, 60), (BUCKET, 280, 330, 17, 0), (SHADE, 60, 200, 290, 0)]
ROOMS += [(LAWN, 470, 60, 29, 90), (LAWN, 480, -60, 29, 80), (LAWN, 1040, 1740, 29, 180), (LAWN, 1130, 2470, 29, 0)]
# The salvage garage: an old Nellis hut, open to the road, with a truck in it that gives its parts to the others.
GARAGE = (OWN | 0xD17, 600, -1300, -4, 270)
ROOMS += [(BENCHWORK, -480, -990, 14, 0), (0x127B85, -330, -985, -1, 0), (0x127B85, -240, -988, -1, 4), (RACK, -130, -970, -1, 180), (RACK, -30, -970, -1, 180),
          (ENGINE, -235, -988, 74, 70), (ENGINE, -470, -1330, 27, 20), (TIRES, -590, -1560, -1, 0), (TIRES, -510, -1610, -1, 60), (TIRES2, -400, -1600, -1, 10), (TIRE, 250, -1590, -1, 30),
          (0x050E08, -610, -1180, -1, 0), (0x050E08, -625, -1240, -1, 50), (BUCKET, -300, -1200, -1, 0), (BUCKET, 330, -1010, -1, 0), (LAWN, 470, -1010, 29, 200), (RADIO, -330, -985, 48, 170)]
# The empty bay beside it, kept ready for something. Everything in it is clean and unused, and nobody says what it waits for. What comes to life there later is in bay.py.
BAY = (OWN | 0xD17, 600, -2140, -4, 270)
POWER, SPOT, WIRED = 0x036D29, 0x165BE1, 0x0281A8
ROOMS += [(POWER, -600, -2140, -1, 90), (WIRED, -600, -2040, 21, 90), (SPOT, -560, -1880, 5, 235), (SPOT, -560, -2400, 5, 305),
          (0x050E08, -330, -1822, -1, 0), (RACK, -200, -1812, -1, 180), (RACK, -100, -1812, -1, 180), (0x127B85, 40, -1828, -1, 0), (OWN | 0xE50, 52, -1832, 47, 12), (LAWN, 470, -1850, 29, 215)]          # 0xE50: the booking slip (gear.py)
# The way to the vault is meant to be found: a shelter sign over the garage door of the station, a second one over the hatch.
ROOMS += [(0x015476, 560, 470, 0, 270)]
# On the shelves, as New Vegas models them: the file, how far its middle is over its foot, and how wide it is.
GOODS = [('SugarBombs', r'Junk\SugarBombs', 9.1, 15), ('Beans', r'Junk\PorkNBeans', 6.2, 10), ('Cram', r'Junk\Cram01', 5, 11), ('Apples', r'Junk\DandyBoyApples', 6, 16), ('Turpentine', r'Junk\Turpentine01', 6.7, 6), ('Whiskey', r'LiquorBottles\WhiskeyBottle02', 0, 8),
         ('CoffeePot', r'Junk\coffeepot01', 15.4, 24), ('Nuka', r'Junk\SodaBottle01', 11.1, 10), ('Sunset', r'Junk\SSBottle01', 0, 9), ('Tape', r'Junk\NV\Ductape', 2, 19), ('Steak', r'Food\SteakBox01', 7, 16), ('Mug', r'Cafeteria\CoffeeMug01', 8.2, 9)]
GOOD, SHELVES = OWN | 0xEE0, (22, 65, 106, 148)
# Lamps: colour, how far they reach, how strong, where they hang, and whether they burn at night only. The game's night turns red and blue towards pink, so they are yellower than they look.
LIGHTS = [('Diner', (255, 204, 138), 480, .8, ((330, 1750, 300), (330, 2500, 300)), 0), ('Garage', (255, 190, 120), 430, 1.2, ((60, 200, 230),), 0), ('Counter', (255, 200, 44), 620, 1.7, ((340, 1700, 250), (340, 2150, 250), (340, 2600, 250)), 1),
          ('Pumps', (255, 206, 60), 1100, 2.2, ((800, 13, 270), (1130, 300, 270)), 1), ('Porch', (255, 192, 34), 760, 1.6, ((720, 2150, 210), (760, 1600, 190), (760, 2650, 190), (480, 1000, 190)), 1), ('Street', (255, 214, 84), 1100, 1.6, ((1451, -760, 500), (1451, 1180, 500)), 1),
          ('Bay', (255, 200, 128), 760, 1.7, ((330, -1300, 330), (-330, -1300, 330)), 0),
          ('Kept', (232, 240, 255), 780, 1.15, ((60, -2140, 330), (-420, -2140, 330)), 0), ('Hatch', (120, 200, 255), 260, 1.5, ((-90, 210, 120),), 0)]
NIGHT = OWN | 0xEA1                                                      # what burns at night only follows this mark
# Strings of small lamps: from, to, and how far they sag.
STRINGS = [((420, 420, 318), (590, 2010, 284), 80), ((484, 1500, 284), (586, 1990, 284), 26), ((586, 2310, 284), (484, 2810, 284), 26), ((1000, 640, 330), (590, 2010, 284), 70)]
WALK, GATE = OWN | 0xEA0, (40, 210, 17)                                 # the ground people walk on, and where one stands at the hatch
WALK_LOW, WALK_HIGH, WALK_FROM = (-480, -2640), (1728, 3024), (1500, -300)

HATCH, LADDER = (-90, 210, 27, 90), (500, -1760, 2, 0)             # the way down, in the back corner of the garage, and where it ends in the vault
SIGN = (1480, 560, 0, 90)                                              # our own THE LONG HAUL, tall enough to be read from far down the road

def rough(x, y, size, seed):
    """Smooth chance between -1 and 1 that never repeats inside the place. One bump is about ``size`` wide."""
    table = np.random.default_rng(seed).uniform(-1, 1, (64, 64)); a, b_ = np.asarray(x, float) / size + 32, np.asarray(y, float) / size + 32
    i, j = np.floor(a).astype(int), np.floor(b_).astype(int); u, v = a - i, b_ - j; u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
    at = lambda p, q: table[p % 64, q % 64]
    return (at(i, j) * (1 - u) + at(i + 1, j) * u) * (1 - v) + (at(i, j + 1) * (1 - u) + at(i + 1, j + 1) * u) * v

def height(x, y):
    """Level where people walk and drive, then a ditch, uneven ground, and the slope up to the foot of the canyon's walls."""
    road = np.abs(x - ROAD_X); yard = np.maximum(np.abs(x - 500) - 1500, np.abs(y - 500) - 3100)
    away = np.minimum(np.maximum(road - 420, 0), np.maximum(yard, 0)); wild = np.clip(away / 900, 0, 1) ** 2
    bumps = 85 * rough(x, y, 1300, 1) + 42 * rough(x, y, 560, 2) + 14 * rough(x, y, 290, 3)
    edge = np.maximum(np.abs(x - 500), np.abs(y)); hills = np.clip((edge - 3800) / 2600, 0, 1) ** 1.6 * (620 + 170 * rough(x, y, 1700, 4))
    pass_ = 1 - np.exp(-(np.maximum(road - 380, 0) / 700) ** 2)        # the road finds its way through
    # Behind the rocks the ground itself closes the place: one steep face all
    # the way round, also across the corners. The same vertices carry collision.
    # It stays lower than the rocks before it, so nobody sees it.
    rim = np.maximum(np.abs(x), np.abs(y))
    cliff = np.clip((rim - CLIFF) / 640, 0, 1)
    return wild * bumps + hills * pass_ + cliff * (1420 + 60 * rough(x, y, 1500, 5)) - 4

def ground():
    """The desert of the stop with a shape to walk on. Darker where wheels and feet went for two hundred years."""
    side = np.arange(-HALF, HALF + 1, STEP, float); n = len(side); x, y = (k.ravel() for k in np.meshgrid(side, side)); z = height(x, y); e = 4.
    slope = np.c_[(height(x - e, y) - height(x + e, y)) / (2 * e), (height(x, y - e) - height(x, y + e)) / (2 * e), np.ones(len(x))]; normal = slope / np.linalg.norm(slope, axis=1)[:, None]
    i = (np.arange(n - 1) + np.arange(n - 1)[:, None] * n).ravel(); faces = np.r_[np.c_[i, i + 1, i + n + 1], np.c_[i, i + n + 1, i + n]]
    colour = np.tile((.93 + .1 * rough(x, y, 900, 6) + .06 * rough(x, y, 330, 7)).clip(0, 1)[:, None], 3)
    dirt = nif.Skin('textures\\landscape\\scrubdirtstripNV01.dds', 'textures\\landscape\\scrubdirtcanyon01_n.dds', shine=0., gloss=10.)
    rock = nif.Skin('textures\\landscape\\rockcanyon01nv.dds', 'textures\\landscape\\rockcanyon01_n.dds', shine=0., gloss=10.); parts = []
    # Seen from above a cliff is next to nothing, so its texture lies along its face: up the wall, and along whichever side it closes.
    middle = np.c_[x, y][faces].mean(1); wall = np.abs(middle).max(1) > CLIFF; east = np.abs(middle[:, 0]) > np.abs(middle[:, 1])
    from_above = np.array_split(faces[~wall], 4)                       # a shape holds at most 65535 points
    for skin, laid, some in [(dirt, (x, y), part) for part in from_above] + [(rock, (y, z), faces[wall & east]), (rock, (x, z), faces[wall & ~east])]:
        points, again = np.unique(some, return_inverse=True)
        parts.append(b.Piece([nif.Mesh(skin, np.c_[x, y, z][points], normal[points], np.c_[laid][points] / 512, np.c_[colour, np.ones(len(x))][points], again.reshape(-1, 3))]))
    # Rubble lies over the dirt below the walls and in patches, and fades out.
    rim = np.maximum(np.abs(x), np.abs(y))
    foot = (np.clip((rim - 4300) / 900, 0, 1) * .8 + np.clip(rough(x, y, 780, 9) * 1.7 - .5, 0, .85) * np.clip((rim - 2600) / 900, 0, 1)) * np.clip((np.abs(x - ROAD_X) - 400) / 400, 0, 1)
    skin = nif.Skin('textures\\landscape\\rockcanyonrubbledirt01.dds', 'textures\\landscape\\rockcanyonrubbledirt01_n.dds', shine=0., gloss=10., blend=True); share = foot.clip(0, 1); wanted = faces[~wall][share[faces[~wall]].max(1) > .02]
    points, again = np.unique(wanted, return_inverse=True)
    parts.append(b.Piece([nif.Mesh(skin, np.c_[x, y, z + 1.6][points], normal[points], np.c_[y, x][points] / 620, np.c_[colour, share][points], again.reshape(-1, 3))]))
    return b.model('FCStopGround', parts + list(yard()), (np.c_[x, y, z], faces))

def yard():
    """Gravel where wheels turn, and concrete under the pumps and up to the road.

    The game lets no lamp shine on a layer that fades out. So both end the way they do in life: in crumbs, on a fine net."""
    fine = 32; a, c = np.arange(-1100, 1800, fine, float), np.arange(-2900, 3100, fine, float); n = len(a); x, y = (k.ravel() for k in np.meshgrid(a, c)); z = height(x, y)
    crumbs = np.random.default_rng(8).uniform(-1, 1, len(x)); ragged = lambda seed: 150 * rough(x, y, 420, seed) + 70 * rough(x, y, 130, seed + 1) + 34 * crumbs
    lot = 210 + ragged(20) - np.maximum(np.abs(x - 560) - 830, np.abs(y - 180) - 2580)
    slab = 26 * rough(x, y, 260, 11) + 14 * crumbs - np.maximum(np.abs(x - 1100) - 590, np.abs(y - 13) - 620)
    i = (np.arange(n - 1) + np.arange(len(c) - 1)[:, None] * n).ravel(); faces = np.r_[np.c_[i, i + 1, i + n + 1], np.c_[i, i + n + 1, i + n]]
    level = np.tile((0., 0, 1), (len(x), 1)); stone = slab[faces].min(1) > 0; gravel = (lot[faces].min(1) > 0) & ~stone
    for name, folder, some, inside, up, tile, light in (('watergravelsandnv01', 'landscape', gravel, lot, .8, 410, .66), ('concreteslab01', 'architecture\\wasteland', stone, slab, 1.4, 560, .92)):
        shade = (light * (.72 + .28 * np.clip(inside / 260, 0, 1)) + .07 * rough(x, y, 700, 14) + .04 * rough(x, y, 190, 15)).clip(0, 1); points, again = np.unique(faces[some], return_inverse=True)
        skin = nif.Skin(f'textures\\{folder}\\{name}.dds', f'textures\\{folder}\\{name}_n.dds', shine=0., gloss=10.)
        yield b.Piece([nif.Mesh(skin, np.c_[x, y, z + up][points], level[points], np.c_[y, x][points] / tile, np.c_[np.tile(shade[:, None], 3), np.ones(len(x))][points], again.reshape(-1, 3))])

def canyon():
    """The rock all round, and both ends of the highway in their tunnels: number, x, y, z, turn, size."""
    luck = np.random.default_rng(12); here = []; far, along = 5700, lambda side, t, r: ((t, r), (r, t), (t, -r), (-r, t))[side]
    for side, turn in enumerate((0, 90, 180, 270)):                    # north, east, south, west
        for t in np.linspace(300 - far, far - 300, 5):
            x, y = along(side, t + luck.uniform(-250, 250), far + luck.uniform(-150, 350)); piece, size, up, more = int(luck.integers(3)), luck.uniform(1.75, 2.25), luck.uniform(-60, 240), luck.uniform(-22, 22)
            if side in (0, 2) and abs(x - ROAD_X) < 3700: continue     # the tunnels have their own rock
            here.append((WALLS[piece], x, y, 420 + up, turn + more, size))
        for t in np.linspace(900 - far, far - 900, 7):
            x, y = along(side, t + luck.uniform(-300, 300), far - 1150 + luck.uniform(-250, 250)); piece, size, more = int(luck.integers(4)), luck.uniform(.7, 1.15), luck.uniform(0, 360)
            if abs(x - ROAD_X) < 1500: continue
            here.append((BOULDERS[piece], x, y, float(height(x, y)) + 60 * size, more, size))
    for way, turn in ((1, 90), (-1, 270)):
        out = lambda more: way * (TUNNEL_AT + more)
        here += [(TUNNEL, ROAD_X, out(0), -20, turn, 1.), (TUNNEL, ROAD_X, out(TUNNEL_LONG), -20, turn, 1.), (COLLAPSE, ROAD_X, out(2 * TUNNEL_LONG), -20, turn, 1.)]
        here += [(BOULDERS[0], ROAD_X + 1420, out(120), 330, 40, 1.25), (BOULDERS[0], ROAD_X - 1440, out(160), 320, 215, 1.25)]
        here += [(WALLS[0], ROAD_X + 2700, out(250), 420, turn - 90 + 12, 1.55), (WALLS[2], ROAD_X - 2700, out(300), 460, turn - 90 - 14, 1.5), (WALLS[1], ROAD_X + 60, out(640), 1560, turn - 90, 1.4)]
    return here

def rows():
    """Everything that stands here: number, x, y, z, turn, size."""
    rock = canyon(); here = [(*row, 1.) for row in YARD] + [(ROAD, ROAD_X, y + LONG / 2, 0, 90, 1.) for y in range(-HALF, HALF, LONG)] + [(POLE, ROAD_X + 620, y, 150, 90, 1.) for y in range(-4150, 4400, 2048)]
    luck = np.random.default_rng(66); plants = []
    while len(plants) < 110:
        x, y = luck.uniform(-5000, 5000, 2); near_road, in_yard = abs(x - ROAD_X) < 680, -1050 < x < 1750 and -2750 < y < 3000
        if near_road or in_yard or any(np.hypot(x - row[1], y - row[2]) < 800 * row[5] for row in rock): continue
        plant = int(luck.choice(YUCCAS if luck.random() < .7 else CACTI)); plants.append((plant, x, y, float(height(x, y)) - 1, luck.uniform(0, 360), luck.uniform(.8, 1.5)))
    return here + [(*row, 1.) for row in FENCE] + plants + rock

def furnished(): return [(*row, 1.) for row in ROOMS] + [(OWN | 0xD15, 0, 0, 0, 0, 1.), (*GARAGE, 1.), (*BAY, 1.), (OWN | 0xD18, 0, 0, 0, 0, 1.)] + list(goods())

def walked():
    """The walking ground's points and triangles. Looking at every shape takes a quarter of a minute, so it is kept until something here moves."""
    near = [row for row in rows() if WALK_LOW[0] - 200 < row[1] < WALK_HIGH[0] + 700 and WALK_LOW[1] - 300 < row[2] < WALK_HIGH[1] + 300] + [row for row in furnished() if row[0] < OWN] + bay.placed()
    mark = hashlib.sha256(repr((near, GARAGE, BAY, WALK_LOW, WALK_HIGH, WALK_FROM)).encode() + Path(walk.__file__).read_bytes() + Path(garage.__file__).read_bytes()).hexdigest(); kept = Path(__file__).with_name('walked.npz')
    if kept.exists() and str((old := np.load(kept))['mark']) == mark: return old['points'], old['faces']
    points, faces = walk.net(walk.Ground(WALK_LOW, WALK_HIGH, height, [*shapes.placed(near), garage.placed(*GARAGE[1:]), garage.placed(*BAY[1:])]).tiles(WALK_FROM), WALK_LOW); np.savez(kept, mark=mark, points=points, faces=faces); return points, faces

def goods():
    """What fills the shelves: a row on each, close together, never twice the same."""
    luck = np.random.default_rng(7); racks = [row for row in ROOMS if row[0] == RACK and row[2] > -1700]       # those of the empty bay are empty too
    for _, x, y, z, _ in racks:
        for shelf in SHELVES:
            at = x - 42
            while (what := int(luck.integers(len(GOODS)))) is not None and at + GOODS[what][3] < x + 42:
                wide = GOODS[what][3]; yield GOOD + what, at + wide / 2, y - luck.uniform(0, 7), z + shelf + GOODS[what][2], luck.uniform(-20, 20), 1.; at += wide + luck.uniform(1, 9)

def joined(meshes):
    """Many small shapes with the same skin as one."""
    before = np.cumsum([0] + [len(m.v) for m in meshes]); put = lambda what: np.concatenate([getattr(m, what) for m in meshes])
    return nif.Mesh(meshes[0].skin, put('v'), put('n'), put('uv'), put('c'), np.concatenate([m.t + k for m, k in zip(meshes, before)]))

def strings():
    """Two models: the wires with their bulbs, always there, and the light in the bulbs."""
    wires, bulbs, lit = [], [], []; ball = np.array([(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)], float); sides = np.array([(0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)])
    for start, end, sag in STRINGS:
        start, end = np.array(start, float), np.array(end, float); n = int(np.linalg.norm(end - start) / 52); t = np.linspace(0, 1, n + 1)[:, None]; way = start + (end - start) * t; way[:, 2] -= 4 * sag * (t * (1 - t))[:, 0]
        side = np.cross(end - start, (0, 0, 1.)); side /= np.linalg.norm(side); around = [side * .7, np.array((0, 0, .7)), -side * .7]; v = np.concatenate([way + a for a in around]); i = np.arange(n)
        wires.append(b.mesh(v, np.repeat(around, n + 1, 0) / .7, np.full((len(v), 3), .03), np.concatenate([np.r_[np.c_[i + j * (n + 1), i + 1 + j * (n + 1), i + 1 + k * (n + 1)], np.c_[i + j * (n + 1), i + 1 + k * (n + 1), i + k * (n + 1)]] for j, k in ((0, 1), (1, 2), (2, 0))])))
        for k, at in enumerate(way[1:-1]):
            colour = ((1, .52, .10), (1, .34, .06), (1, .66, .20))[k % 3]; bulbs.append(b.mesh(ball * (2.6, 2.6, 3.6) + at - (0, 0, 4.5), ball, np.tile((.30, .24, .16), (6, 1)), sides)); lit.append(b.mesh(ball * (3.1, 3.1, 4.2) + at - (0, 0, 4.5), ball, np.tile(colour, (6, 1)), sides))
    return b.model('FCStopStrings', [b.Piece([joined(wires), joined(bulbs)])]), b.model('FCStopGlow', [b.Piece([joined(lit)], bright=True)])

def lamps():
    """The lamps as things, and each where it hangs. What burns at night only is off until a script turns their mark on."""
    things = refs = b''; count = 0; after_dark = sub('XESP', P('<IB3x', NIGHT, 0))
    for k, (name, colour, reach, strength, places, night) in enumerate(LIGHTS):
        things += rec('LIGH', OWN | 0xEB0 + k, sub('EDID', f'FCStop{name}Light') + sub('OBND', bytes(12)) + sub('DATA', P('<iI4BIffIf', -1, reach, *colour, 0, 0, 1., 90., 0, 0.)) + sub('FNAM', P('<f', strength)))
        for at in places: refs += b.ref(OWN | 0xEC0 + count, OWN | 0xEB0 + k, at, extra=after_dark if night else b'', flags=0x800 if night else 0); count += 1
    return things, refs + b.ref(OWN | 0xEBF, OWN | 0xD16, (0, 0, 0), extra=after_dark, flags=0x800), b.ref(NIGHT, 0x3B, (0, 0, -300), persist=True, flags=0x800)

def way_down():
    """The hatch and the ladder, each the other's end. The ladder is not there until somebody has found the stop. Gives the doors, the hatch and the ladder."""
    door = lambda number, name, says, model, *size: rec('DOOR', OWN | number, sub('EDID', name) + sub('OBND', P('<6h', *size)) + sub('FULL', says) + sub('MODL', model) + sub('SNAM', P('<I', OPENS)) + sub('FNAM', b'\0'))
    ends = lambda number, base, here, other, x, y, z, turn, flags: rec('REFR', number, sub('NAME', P('<I', OWN | base)) + sub('XTEL', P('<I6fI', other, x, y, z, 0, 0, radians(turn), 0)) + sub('DATA', P('<6f', *here[:3], 0, 0, radians(here[3]))), flags)
    doors = door(0xD12, 'FCStopHatch', 'Hatch', r'architecture\HooverDam\NVHooverDamSecurityCheckpointHatch.NIF', -53, -59, -10, 54, 59, 8) + door(0xD13, 'FCVaultLadder', 'Ladder to the stop', r'dungeons\NVHooverDam\NVHooverDamSecurityCheckpointLadderHatch.NIF', -104, -60, 0, 3, 58, 371)
    return doors, ends(HATCH_HERE, 0xD12, HATCH, LADDER_HERE, LADDER[0] - 110, LADDER[1], 4, 270, 0x400), ends(LADDER_HERE, 0xD13, LADDER, HATCH_HERE, HATCH[0] + 130, HATCH[1], 24, 90, 0xC00)

def made(folder, hatch):
    """Writes the ground. Gives the records of the models, of the lamps, of the walking ground, of the people by kind, and the place with the ``hatch`` in it."""
    (folder / 'StopGround.nif').write_bytes(ground()); wires, glow = strings(); (folder / 'StopStrings.nif').write_bytes(wires); (folder / 'StopGlow.nif').write_bytes(glow)
    (folder / 'StopGarage.nif').write_bytes(garage.made()); (folder / 'StopHatchPaint.nif').write_bytes(b.model('FCStopHatchPaint', [b.Piece(garage.hatch_frame(*HATCH[:2], HATCH[2] - 9))]))
    stat = lambda number, name, *size: rec('STAT', OWN | number, sub('EDID', 'FC' + name) + sub('OBND', P('<6h', *size)) + sub('MODL', f'{b.FOLDER}\\{name}.nif'))
    stats = stat(0xD10, 'StopGround', -HALF, -HALF, -100, HALF, HALF, 1400) + stat(0xD11, 'RoadSign', -120, -120, 0, 120, 120, 720)
    stats += rec('STAT', TILL, sub('EDID', 'FCTill') + sub('OBND', P('<6h', -15, -19, 0, 14, 10, 34)) + sub('MODL', r'Clutter\Grocery\CashRegister01.NIF'))
    stats += stat(0xD15, 'StopStrings', 400, 400, 180, 1010, 2820, 340) + stat(0xD16, 'StopGlow', 400, 400, 180, 1010, 2820, 340)
    stats += stat(0xD17, 'StopGarage', -430, -330, 0, 430, 1300, 460) + stat(0xD18, 'StopHatchPaint', -190, 110, 10, 10, 310, 30)
    stats += b''.join(rec('STAT', GOOD + k, sub('EDID', 'FCGood' + name) + sub('OBND', P('<6h', -8, -8, -16, 8, 8, 24)) + sub('MODL', f'Clutter\\{model}.NIF')) for k, (name, model, *_) in enumerate(GOODS))
    put = lambda first, things: b''.join(rec('REFR', first + k, sub('NAME', P('<I', base)) + (sub('XSCL', P('<f', size)) if size != 1 else b'') + sub('DATA', P('<6f', x, y, z, 0, 0, radians(turn)))) for k, (base, x, y, z, turn, size) in enumerate(things))
    bulbs, shine, dusk = lamps(); works, called, still = bay.made(gear.letter); points, faces = walked(); path, known = walk.made(WALK, CELL, points, faces, [(HATCH_HERE, GATE), (funhouse.HATCH, funhouse.OUTSIDE)]); root = folder.parents[1]
    def write(path, raw): file = root / path.replace('\\', '/'); file.parent.mkdir(parents=True, exist_ok=True); file.write_bytes(raw)
    things, talk, quest, days, here, bag = folk.made(write)
    things += funhouse.guests(write) + works
    refs = put(FIRST, [(OWN | 0xD10, 0, 0, 0, 0, 1.), (OWN | 0xD11, *SIGN, 1.)] + rows()) + put(OWN | 0xF00, furnished()) + shine + still
    light = bytes((112, 105, 97, 0)) + bytes((255, 226, 178, 0)) + bytes((196, 178, 150, 0)) + P('<2f2i3f', 3000, 26000, 300, 45, 1., 26000, 1.)
    said = sub('EDID', 'FCStop') + sub('FULL', 'The Long Haul') + sub('DATA', DAY) + sub('XCLL', light) + sub('XCCM', P('<I', CLIMATE))
    place = rec('CELL', CELL, said) + group(CELL, 6, group(CELL, 8, b.ref(STAND, 0x34, (1500, -300, 20), name='FCStopStand', persist=True) + b.ref(OWN | 0x19B0, 0x34, (1280, -1300, -4), name='FCTruckYard', persist=True) + hatch + funhouse.entrance() + here + places.waiting() + dusk + called) + group(CELL, 9, path + refs))
    return stats, bulbs, known, (things, talk, quest, days), place, bag
