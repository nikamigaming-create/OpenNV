"""The Great Rivers: what the water brought, and what it took away again.

West to east: an ark on dry land, the middle of a bridge, with people on it, the last sandbags, a wall that held, a
fort round a cotton gin, an angler in a tree, a graveyard that came up, a town that moved to its roofs, and a power station
with one bulb left to light.
"""
import math

from ..strewn import fallen, resting
from . import Spot
from .footing import bones, down

GLOW, WIDE_GLOW, RED_GLOW, SMOKE = 0x10b186, 0x58568, 0x538d8, 0x71fed
LANTERN, CAMPFIRE = 0x10b187, 0x13e3fd
CAR, CAR2, SMALL, PICKUP, BUS, ARMY_TRUCK, FLATBED = 0x225e8, 0x225fe, 0x25fdc, 0xce9a6, 0x6014e79, 0x17221b, 0x14128b
SHIP, TRAWLER, LAUNCH, DINGHY = 0xf2041, 0x452f7, 0x453bc, 0x452f8
HOUSE, HOUSE_2, HOUSE_BROKEN, SHELL = 0x6ebe3, 0x60854db, 0x609aa07, 0x911a9
CHAIR, BATH, TOILET, WHEELCHAIR, MAILBOX, OUTHOUSE = 0xf203b, 0x18ddb, 0x602d8fa, 0xf2040, 0x17f2e, 0x57f0c
SANDBAGS, SANDBAG_CORNER, PLANKS, LOG = 0x213f2, 0x213f4, 0x39d0, 0x607df7c
GNOME, TEDDY, CART, TRICYCLE, SKULL = 0x5b634, 0x1f21f, 0x96bc0, 0x18dd9, 0xe299c
STASH, FOOD = 0x13a6e9, 0x167ace


def afloat(stage, base, right, ahead, turn=0, draught=0, **more):
    """Something that swims. ``draught``: how deep the middle of its model is under the water."""
    stage.put(base, right, ahead, -draught, turn, level=stage.r.water, **more)


def shore(stage, ahead, start, step=-64):
    """Where the land goes under, as one walks from ``start`` toward the water."""
    right = start
    while stage.terrain.ground(*stage.at(right, ahead)) > stage.r.water + 50 and abs(right - start) < 4500:
        right += step
    return right


def ark(stage):
    """Mr. Noonan was told to build it, and told why, and two of everything. He finished on a Friday."""
    top = stage.terrain.ground(stage.x, stage.y)
    for ahead in (-420, 0, 420):
        stage.put(LOG, 0, ahead, 70, 90, scale=.95, level=top)
    stage.put(SHIP, 0, 0, 400, level=top)
    pitch, roll = fallen(stage.turn + 90, 28)
    stage.put(0x200cc54, -610, 150, 330, 90, level=top, pitch=pitch, roll=roll)
    pairs = 0x921a0, GNOME, TOILET, CART, WHEELCHAIR, SKULL, TRICYCLE, BATH, MAILBOX, CHAIR
    for n, base in enumerate(pairs):
        for side in (-55, 55):
            right, ahead = -1000 - 80 * n, 150 + side + 60 * math.sin(n * .8)
            if base == GNOME:
                stage.put(base, right, ahead, 0, 90)
            else:
                down(stage, base, right, ahead, 90 if base != BATH else 0)
    for side in (-40, 40):
        stage.put(TEDDY, -960, 150 + side, 15, 90)
    down(stage, 0x57f0c, 560, -700, 200)
    down(stage, PICKUP, 300, 980, 130)
    for right, ahead, turn in ((430, 640, 20), (560, 300, 100), (-430, -720, 65)):
        down(stage, PLANKS, right, ahead, turn)
    stage.put(WIDE_GLOW, 0, -500, 900, level=top)
    bones(stage, 480, -60, 130)
    down(stage, STASH, 560, 30, 270)


def arches(stage):
    """Both of its ends went in one night. Nine cars were on the middle. They waited for help until they stopped wanting any."""
    road = stage.terrain.route(stage.y)[1]
    deck, span, rise = road + 640, 3584, 1306           # the height of the lanes, and how far they are above the middle of an arch
    for ahead in (-7300, 1200, 1200 + span):
        stage.put(0x6069364, 0, ahead, -rise, 90, level=deck)
    # The fourth came down at its far end, and is a ramp out of the water now.
    slope = math.radians(15)
    pitch, roll = fallen(stage.turn + 180, 15)
    joint = 1200 - span / 2
    stage.put(0x6069364, 0, joint - span / 2 * math.cos(slope) + rise * math.sin(slope), -span / 2 * math.sin(slope) - rise * math.cos(slope), 90,
              level=deck, pitch=pitch, roll=roll)
    for right, ahead, base, turn in ((200, 5900, BUS, 4), (210, 4900, CAR, 181), (-220, 4300, SMALL, 350), (-190, 5300, CAR2, 8), (230, 800, FLATBED, 264),
                                     (-230, 200, CAR2, 172), (210, -260, CAR, 20)):
        stage.put(base, right, ahead, {CAR: 57, CAR2: 57, FLATBED: 24}.get(base, 5), turn, level=deck)
    # Where they live: between the bus and the lorry, out of the wind.
    for right, ahead, turn in ((-170, 2900, 90), (150, 3500, 80), (-180, 2050, 95)):
        stage.put(0x128f26, right, ahead, 12, turn, level=deck)
    stage.put(CAMPFIRE, 40, 2500, 25, level=deck)
    stage.put(WIDE_GLOW, 40, 2500, 170, level=deck)
    stage.put(SMOKE, 40, 2500, 60, level=deck)
    for right, ahead, turn in ((130, 2420, 60), (-60, 2580, 290), (60, 2640, 190)):
        stage.put(CHAIR, right, ahead, 33, turn, level=deck)
    stage.put(0x35c52, -300, 2450, 5, 90, level=deck)
    stage.put(BATH, 330, 1500, 5, 10, level=deck)
    stage.put(OUTHOUSE, -350, 1250, 2, 90, level=deck)
    stage.put(STASH, 300, 2900, 2, 0, level=deck)
    for right, ahead in ((420, 620), (-420, 5700)):
        stage.put(RED_GLOW, right, ahead, 130, level=deck)


def last_sandbags(stage):
    """A hundred and six of them, one bag each, hand to hand from the trucks. It came over the top on the far side of the river."""
    for n, ahead in enumerate(range(-1830, 1831, 305)):
        right = shore(stage, ahead, 400) + 120
        beyond = shore(stage, ahead + 305, 400) + 120
        turn = math.degrees(math.atan2(beyond - right, 305))
        down(stage, SANDBAGS, right, ahead, turn, slope=150, sunk=.1)
        if 3 < n < 9:
            stage.put(SANDBAGS, right + 8, ahead + 20, 78, turn)
    line = shore(stage, 0, 400) + 260
    for n in range(8):
        bones(stage, line + 150 * n, 40 * math.sin(n), 90 + 20 * (n % 3), woman=n % 3 == 1)
    for right, ahead, turn in ((line + 1500, -330, 255), (line + 1560, 330, 285)):
        down(stage, ARMY_TRUCK, right, ahead, turn)
    for right, ahead, turn in ((line + 1120, 120, 20), (line + 1160, -130, 70)):
        down(stage, SANDBAG_CORNER, right, ahead, turn)
    stage.put(GLOW, line + 1300, 0, 130)
    down(stage, CHAIR, line + 200, 560, 270)
    down(stage, STASH, line + 1750, 60, 90)


def wall(stage):
    """Ten years in the building. The river looked at it, and went round the end."""
    level = stage.terrain.route(stage.y)[1]
    for side in (-1, 1):
        for n in range(4):
            for face in (-1, 1):                # a wall of this kit has one face only
                stage.put(0x800a701, side * (985 + 1024 * n), 190 * face, 0, 0 if face < 0 else 180, level=level - 15)
        for lift in (286, -197):                # and the same stone, smaller, closes its end at the gap
            stage.put(0x800a701, side * 486, 0, lift, 90 * side, scale=.44, level=level)
        for right, ahead, turn in ((620, 300, 70), (640, 560, 95), (760, 130, 20)):
            down(stage, SANDBAGS, side * right, ahead, turn * side)
    pitch, roll = fallen(stage.turn + 180, 7)
    stage.put(TRAWLER, -2050, 60, 800, 12, level=level, pitch=pitch, roll=roll)
    down(stage, LAUNCH, 1750, -900, 130, over=160, sunk=.15)
    down(stage, HOUSE_BROKEN, 2900, 1150, 75, lean=(6, 9), sunk=.25)
    down(stage, SHELL, -3300, -1100, 20, sunk=.55)
    for right, ahead, turn in ((-1250, -560, 40), (2350, 620, 100), (-2700, 700, 10)):
        down(stage, LOG, right, ahead, turn, slope=200, sunk=.2)
    stage.put(RED_GLOW, -2050, 60, 1560, level=level)
    down(stage, STASH, -1180, 320, 200)


def gin(stage):
    """Nobody has taken Landing's Gin yet. They still bring the crop in: a white shirt is worth a rifle, in these parts."""
    down(stage, 0x800b99d, 350, 0, 270, sunk=.17)
    walls = [(-780, -700 + 480 * n, 0) for n in range(4) if n != 1] + [(-540 + 480 * n, side, 90) for side in (-1000, 1000) for n in range(4)]
    for n, (right, ahead, turn) in enumerate(walls):
        down(stage, (0x42621, 0x42623, 0xeaddd)[n % 3], right, ahead, turn, sunk=.1 if n % 3 == 2 else .4)
    for right, ahead in ((-620, 820), (-620, -820)):
        stage.rooted(0xf1dfe, right, ahead, 180, 415, 90)
        stage.put(GLOW, right, ahead, 560)
    for n in range(5):
        for side in (-1, 1):
            for k in range(2):
                down(stage, 0x10a731, -1060 - 250 * (n % 3), side * (430 + 560 * k + 330 * (n // 3)) + 60, 0, sunk=.1, slope=200)
    down(stage, FLATBED, -330, -230, 175)
    down(stage, CAMPFIRE, -360, 360)
    down(stage, 0x35c52, -210, 470, 200)
    stage.put(SMOKE, 420, 0, 640)
    stage.put(WIDE_GLOW, -230, 0, 330)
    for right, ahead in ((-120, -520), (-180, -590), (-60, -600)):
        down(stage, 0x15f31c, right, ahead, right)
    down(stage, STASH, -130, 640, 180)


def angler(stage):
    """The water left in a hurry, and left him up there. He had just had a bite."""
    down(stage, 0xa003da3, 0, 0, 35, sunk=.05, scale=2.5)
    pitch, roll = fallen(stage.turn + 100, 14)
    stage.put(DINGHY, 20, 10, 560, 70, scale=1.5, pitch=pitch, roll=roll)
    yaw, pitch, roll = resting(stage.terrain, stage.x, stage.y, stage.turn + 70, 128, (1, 0, 0), 55)
    stage.put(0x16192c, 0, 10, 565, yaw, pitch=pitch, roll=roll)
    stage.put(0xa00cf14, 110, 40, 640, 80)
    down(stage, 0xa007bf8, -240, 420, 60, sunk=.1)
    down(stage, LAUNCH, -330, -420, 200, over=24, sunk=.12)
    down(stage, FOOD, 90, -200, 30)


def station(stage):
    """It drowned at full power. One turbine is above the water, and one bulb hangs from it. Somebody rows out to change it."""
    bed = stage.r.water - 620
    stage.put(0xb0a0d, 1804, -1024, 365, 90, level=bed)
    for right, ahead, height in ((3100, 900, 260), (3100, -900, 260), (1500, 0, 1500)):
        stage.put(WIDE_GLOW, right, ahead, height, level=stage.r.water)
    stage.put(RED_GLOW, 0, 0, 2650, level=bed + 365)
    for right, ahead, turn in ((3350, 300, 40), (3500, 800, 120)):
        afloat(stage, LAUNCH, right, ahead, turn, draught=-35)


def coffins(stage):
    """Saint Martin's buried on low ground. In the third week they all came up, and set off for the Gulf together."""
    fleet = [(row, place) for row in range(5) for place in range(6) if (row + place) % 4]
    for n, (row, place) in enumerate(fleet):
        ahead = -700 + 260 * place + 90 * (row % 2)
        right = shore(stage, ahead, -820, 64) - 180 + 270 * row
        base, turn = (0xa00b437, 0x60ca01b, 0xa00b435)[n % 3], 75 + 30 * math.sin(n * 2.1)
        if row < 1:
            down(stage, base, right, ahead, turn, slope=100, sunk=.25)
        else:
            afloat(stage, base, right, ahead, turn, draught=-8, roll=5 * math.sin(n))
    edge = shore(stage, 0, -820, 64)
    for n in range(7):
        right, ahead = edge - 560 - 190 * (n % 2), -560 + 200 * n
        down(stage, (0xa00ea93, 0xa01097c, 0x60c0d28)[n % 3], right, ahead, 270, lean=(3 * (n % 3), 5 - 2 * n), sunk=.1)
        if n % 2:
            down(stage, 0xca016, right + 130, ahead, 90, slope=128, sunk=.3)
    down(stage, 0xa00b43a, edge - 330, 120, 80, slope=100, sunk=.2)
    down(stage, STASH, edge - 420, 40, 260)
    down(stage, LANTERN, edge - 400, -140)
    stage.put(GLOW, edge - 400, -140, 60)


def drowned_town(stage):
    """Cairo Bend, population 212. The streets went in the spring, so now it has others, and the town meeting is held on the hall."""
    water = stage.r.water
    spacing = 1480
    for n, base in enumerate((HOUSE, HOUSE_2, HOUSE_BROKEN, HOUSE_2, None, HOUSE, HOUSE, HOUSE_BROKEN, HOUSE_2)):
        right, ahead = spacing * (n // 3 - 1), spacing * (n % 3 - 1)
        if base:
            stage.put(base, right, ahead, -370 + 30 * (n % 2), 90 * (n % 2), level=water)
    stage.put(0x13d7e3, 60, 30, -330, 270, scale=.62, level=water)
    ridge = water + 270
    half = spacing / 2
    for right, ahead, turn in ((-spacing, -half, 0), (-spacing, half, 0), (spacing, half, 0), (-half, spacing, 90), (half, -spacing, 90)):
        stage.put(0x6038a46, right, ahead, 90, turn, scale=1.34, level=ridge)
    for right, ahead, turn in ((-700, -720, 30), (-2050, 300, 75), (720, 560, 140), (-1000, 800, 10)):
        afloat(stage, DINGHY, right, ahead, turn, draught=-8)
    afloat(stage, LAUNCH, -2150, -650, 20, draught=-35)
    for right, ahead in ((-spacing, 0), (0, spacing), (spacing, -spacing)):
        stage.put(GLOW, right, ahead, 130, level=ridge)
        stage.put(SMOKE, right + 60, ahead, 70, level=ridge, scale=.7)


SPOTS = (
    Spot('The ark', ark, 82, 2300, 1350, 'mound', 620),
    Spot('The arches', arches, 57.5, -5600, 2600),
    Spot('The last sandbags', last_sandbags, 50, -2800, 2000),
    Spot('The wall', wall, 27, 0, 0),
    Spot('The gin', gin, -20, 2600, 1500, 'level'),
    Spot('The angler', angler, -40.5, -1250, 560),
    Spot('The coffins', coffins, -57.5, 1900, 1000),
    Spot('Cairo Bend', drowned_town, -62, 4600, 2500, 'level', -640),
    Spot('The power station', station, -65, -9800, 3300),
)
