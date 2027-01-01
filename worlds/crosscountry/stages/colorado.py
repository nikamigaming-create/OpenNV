"""The Colorado: red rock, and a river that took back its valley on the day the dam let go.

West to east: a stone arch over the road, a family at the lookout, the dam with its broken tooth, the bus that missed the bridge, a shop
for stones, a train on its way down, a harbour without water, a town that hangs over the road, and another one that went under.
"""
import math

from . import Spot
from .bones import MAN, RAGS, WOMAN, standing
from .footing import down, toward
from ..strewn import fallen

SMOKE, LAMP, LANTERN, CAMPFIRE = 0x71fed, 0x3bf5, 0x10b187, 0x13e3fa
CAR, CAR2, SMALL, LORRY, BUS = 0x225e8, 0x225fe, 0x25fdc, 0x17150c, 0x6014e79
CHAIR, CHAIR_LOW, BENCH, MATTRESS, TABLE, UMBRELLA = 0xf203b, 0xf203c, 0xaf697, 0x1f557, 0x2f7b3, 0x11a703
SHACKS, SHACK_FEET = (0xf1cd0, 0xf1cd3, 0x10a16c), (168, 190, 274)     # each, and how far its foot is below its middle
CRUISER, LAUNCH, ROWBOAT = 0x452df, 0x45301, 0x45262
DOCK, DOCK_END = 0x45073, 0x450f0
ENGINE, BOXCAR, VIADUCT, PIER = 0x12060d, 0x7d323, 0x300f46f, 0x300f46c
RED_CLIFF, RED_ROCK = 0x20094f9, 0x20094f0
RED_ROCKS = 0x20094f6, 0x20094f5, 0x20094f4, 0x20094f3, 0x20094ee
SUITCASE, STASH, FOOD = 0xa9e65, 0x13a6e9, 0x163406
WATER = -260


def keep_clear(stage, right, ahead, room):
    """The ground round a scene over the road is not kept for it, so it has to ask: no plants here, and nothing thrown."""
    x, y = stage.at(right, ahead)
    stage.scene.quarters.append((x, y, room))
    stage.scene.put += [(x + u, y + v) for u in range(-room, room + 1, 250) for v in range(-room, room + 1, 250)]


def arch(stage):
    """The wind took a million years over it."""
    down(stage, 0x2009b89, 0, 0, 0, scale=2.1, sunk=.8)
    for foot in (-1850, -1350, 1350, 1850):
        keep_clear(stage, foot, 0, 500)
    down(stage, RED_ROCK, -2500, 250, 40, scale=1.1, sunk=.4)
    down(stage, RED_ROCKS[0], -1250, -700, 100, sunk=.35)


def lookout(stage):
    """They only wanted to see the lake for five minutes. The engine is still in gear. Somebody moved into the tower behind them since."""
    down(stage, 0x20094c7, 20, 330, 270, sunk=.03)
    stage.put(LAMP, 20, 330, 480)
    for ahead in (-560, -304, 210, 466):
        down(stage, 0x23829, 400, ahead, 180, sunk=.1)
    down(stage, CAR, 80, -175, 88)
    down(stage, SMALL, -60, -470, 70)
    for n, ahead in enumerate((-210, -130, -58)):
        standing(stage, (MAN, WOMAN, RAGS)[n], 290 - 8 * (n % 2), ahead, 90, 1 if n < 2 else .62)
    down(stage, 0x23999, 220, -90, 15)
    down(stage, TABLE, 270, -400, 20)
    down(stage, UMBRELLA, 350, -440, 0)
    down(stage, 0x50584, -340, 240, 90)
    down(stage, FOOD, 110, 330, 40)


def broken_dam(stage):
    """It held for a hundred and forty years. Then it did not, and the whole lake went down the valley in an afternoon."""
    crest, courses = 690, 1145
    middle = crest - courses
    parts = ((0x1344a8, -6652, -3082), (0x1344aa, -2852, 0), (0x1344ae, 6655, -3125))
    for base, right, ahead in parts:
        stage.put(base, right, ahead, 0, level=middle)
    stage.put(0x1344ac, 2600, -2300, -760, 24, level=middle, pitch=38, roll=-14)          # the part that gave
    for right, ahead, turn, base in ((-2706, 135, 340, 0x13492e), (-6278, -2484, 308, 0x13492e), (6278, -2484, 53, 0x137fb6)):
        stage.put(base, right, ahead, 814, turn, level=middle)
    for right, ahead, size in ((900, -900, 1.9), (3600, -300, 2.3), (1700, -4300, 1.8), (4300, -3600, 2.1), (400, -3000, 1.8)):
        down(stage, 0x41384, right, ahead, 90 * size, scale=size * 1.75, sunk=.1)
    stage.put(RED_CLIFF, -8250, -6100, 80 - 1457 * 1.25, 82, 1.25, level=crest)          # the rock that it was built into
    down(stage, RED_ROCK, -8100, -4200, 200, scale=1.5, sunk=.5)
    stage.put(SMOKE, -900, 60, 60, level=crest)
    stage.put(LAMP, -860, 20, 120, level=crest)


def missed_the_bridge(stage):
    """Three of them took the bridge at once. The last one came to rest on the other two, and looks in over the rail."""
    pile = 860                                  # right of the road, clear of the bridge
    west = stage.turn + 270
    _, _, bed = stage.put(BUS, pile, 0, 262, 12, roll=180)
    pitch, roll = fallen(west, 6)
    stage.put(LORRY, pile - 10, 60, 262, 75, level=bed, pitch=pitch, roll=roll)
    pitch, roll = fallen(west, -75)
    stage.put(BUS, pile - 140, 0, 790, 90, level=bed, pitch=pitch, roll=roll)
    down(stage, CAR2, pile + 430, 330, 100, sunk=.1)
    down(stage, SUITCASE, pile + 330, -200, 20)


def rock_shop(stage):
    """Genuine rocks. Business was never good, but the stock keeps."""
    down(stage, 0x2009da3, 180, 120, 270, sunk=.02)
    down(stage, 0xfa2e2, -420, 470, 60, sunk=.2)
    for n in range(5):
        down(stage, RED_ROCKS[n], -520 + 40 * (n % 2), -520 + 190 * n, 70 * n, scale=(.5, .34, .7, .42, .3)[n], sunk=.1)
    for ahead in (-300, 20):                    # the small ones are on tables
        _, _, ground = stage.put(TABLE, -330, ahead)
        for m in range(3):
            stage.put(RED_ROCKS[(m + ahead) % 5], -330, ahead - 75 + 75 * m, 82, 50 * m, .11, level=ground)
    down(stage, RED_ROCK, -400, -600, 30, scale=.34, sunk=.1)
    down(stage, CHAIR, -230, 190, 270)
    down(stage, CAR, 80, -560, 15)
    stage.put(LAMP, -230, 120, 170)
    down(stage, STASH, 560, 200, 90)


def last_train(stage):
    """The bridge went before the train came. The driver had eleven seconds, and used them on the whistle."""
    rails = stage.terrain.route(stage.y)[1] - 130
    bed = stage.terrain.ground(*stage.at(5600, 0))
    east = stage.turn + 90
    for right in (-2400, 80, 8300):
        stage.put(VIADUCT, right, 0, 0, 90, level=rails)
    for right in (-3020, -1780, -540, 700, 7680, 8920):
        stage.put(PIER, right, 0, -880 - 690, 90, 1.5, level=rails)   # its top carries the column, its foot is in the bed
    for right in (-2330, -1150, 30):
        stage.put(BOXCAR, right, 0, 6, 90, level=rails)
    pitch, roll = fallen(east, 31)
    stage.put(BOXCAR, 1290, 0, -30, 90, level=rails, pitch=pitch, roll=roll)              # this one cannot make up its mind
    down(stage, ENGINE, 1960, -30, 270, lean=fallen(east, 97), sunk=.1)
    stage.put(VIADUCT, 5500, 260, 800, 101, level=bed, roll=11)                            # the span that is missing


def dry_harbour(stage):
    """Forty berths, full service, and no water since the dam let go. Nobody has told the harbour master."""
    ground = stage.terrain.ground(stage.x, stage.y)
    planks = ground + 205
    for n in range(7):
        stage.put(DOCK, -1150 + 256 * n, 0, 0, 0, level=planks)
        if n in (1, 3, 5):
            for m in (1, 2):
                stage.put(DOCK, -1150 + 256 * n, 256 * m, 0, 0, level=planks)
                stage.put(DOCK, -1150 + 256 * n, -256 * m, 0, 0, level=planks)
            stage.put(DOCK_END, -1150 + 256 * n, 768, 0, 90, level=planks)
    for right, ahead, turn, over, base in ((-640, 430, 4, 24, LAUNCH), (-120, 470, 176, -27, LAUNCH), (-640, -430, 8, -22, LAUNCH),
                                           (420, -520, 184, 31, LAUNCH), (1050, 260, 20, 26, CRUISER), (-1250, 800, 250, -21, CRUISER), (-130, -420, 30, 170, LAUNCH)):
        down(stage, base, right, ahead, turn, over=over, sunk=.12)
    for right, ahead, turn in ((-1350, 420, 40), (-1480, -330, 100), (700, 760, 60)):
        down(stage, ROWBOAT, right, ahead, turn, over=170 if turn == 100 else 12)
    stage.put(SHACKS[1], -1560, 30, 192, 90, level=planks - 10)
    stage.put(LAMP, -1250, 40, 150, level=planks)
    stage.put(CHAIR, -700, 30, 33, 120, level=planks + 1)
    down(stage, STASH, 1420, -260, 20)


def cliff_town(stage):
    """Nobody takes the road through the gap by night. The people who live over it do not take the road at all."""
    height = stage.terrain.route(stage.y)[1]
    deck = height + 1330
    needle = -760
    keep_clear(stage, needle, 0, 500)
    for ahead in (0, 950):
        keep_clear(stage, 1930, ahead, 500)
    stage.put(0x200940d, needle, 0, -40, 20, (deck - height + 40) / 5961, level=height)
    for right, ahead, turn, kind in ((needle, 0, 10, 0x6014b87), (1900, -60, 0, 0x6014ad4), (1960, 950, 80, 0x6014ad4), (2000, -1000, 15, 0x6014b87),
                                     (-2750, 820, 20, 0x6014b87), (-3050, -950, 95, 0x6014b87)):
        stage.put(kind, right, ahead, 0, turn, level=deck)
    for right, ahead, turn, kind in ((needle - 60, 90, 180, 0), (1980, 20, 270, 0), (2100, 1040, 250, 1), (2080, -1060, 300, 1), (-2800, 860, 90, 1), (-3080, -1000, 80, 0)):
        stage.put(SHACKS[kind], right, ahead, SHACK_FEET[kind], turn, level=deck)
    stage.put(0x2009e63, 570, 0, 0, 0, level=deck)
    stage.put(0x2009e63, -1960, 0, 0, 0, level=deck)
    for right, ahead in ((needle + 260, 120), (1700, -180), (-2580, 700), (2000, 700)):
        stage.put(LAMP, right, ahead, 150, level=deck)
    stage.put(SMOKE, 2100, 100, 330, level=deck)
    stage.put(SMOKE, -2850, 900, 330, level=deck)


def drowned_town(stage):
    """The dam made the lake, and the lake took the town. When the wind is right the bell still rings, and somebody rows out to it."""
    down(stage, 0x3e5de, 250, 0, 200, scale=1.15, sunk=.05)
    for right, ahead, turn, base in ((-1650, -1000, 15, 0x6089663), (-1500, 700, 190, 0x6089662), (-700, -500, 100, 0x15467), (-900, 1500, 30, 0x6089663)):
        down(stage, base, right, ahead, turn, sunk=.05)
    for n in range(6):
        down(stage, 0x22609, -1500 + 330 * n, 330 + 40 * (n % 2), 90, lean=(0, (4, -7, 10, 3, -14, 6)[n]), sunk=.1)
    stage.put(ROWBOAT, 20, 420, 16, 60, level=WATER)
    stage.put(LAMP, 20, 420, 70, level=WATER)


SPOTS = (
    Spot('The arch', arch, 62, 0),
    Spot('The lookout', lookout, 44, 1450, 760, 'level'),
    Spot('The broken dam', broken_dam, 31, 10800, 8000),
    Spot('The bus that missed the bridge', missed_the_bridge, 16, 0),
    Spot('The rock shop', rock_shop, 5.5, 1450, 780, 'level'),
    Spot('The last train', last_train, -19, 4600, 2600),
    Spot('The dry harbour', dry_harbour, -30, 5000, 1450, 'level', -110),
    Spot('The cliff town', cliff_town, -49, 0),
    Spot('The drowned town', drowned_town, -64, 3000, 1900),
)
