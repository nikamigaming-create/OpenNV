"""The High Plains: so flat and so empty that whatever stands here stands alone, and can be seen for a minute before one gets there.

West to east: ten cars that were planted like trees, a line of wind pumps and the herd that walked it, the path of a storm straight
across the road, a field with its keeper, the grain that is still waiting to be weighed, a yard of aeroplanes with one place empty,
a water tower that leans on purpose, and an hotel built at the edge of the plains to look out over nothing.
"""
import math

from . import Spot
from .footing import bones, down, row
from ..strewn import fallen

LAMP, WIDE_LAMP, LANTERN, GLOW = 0x3bf5, 0x3c95, 0x10b187, 0x10b186
CAR, CAR2, CAR3, EGG, PICKUP, LORRY = 0x15608, 0x14e78, 0x17790, 0x22893, 0xce9a6, 0x14128b
CHAIR, TABLE, BEDROLL, FENCE = 0xf203b, 0x15832, 0x1340a1, 0x54099
SKULL, RIBS, EARTH = 0xe299c, 0x167f00, 0x17256d
STASH, FOOD = 0x13a6e9, 0x163406


def planted_cars(stage):
    """A rich man had ten cars and no children. The hole for the eleventh is dug; the spade stands next to it."""
    for n in range(10):
        down(stage, (CAR, CAR3, CAR2)[n % 3], -1500 + 300 * n, 30 * math.sin(n), 0, over=-54 + 3 * (n % 2), axis=(0, 1, 0), scale=1.45, sunk=.37)
    down(stage, 0x10549f, 1560, 0, 90, sunk=.05)
    down(stage, CAR3, 1500, 680, 90)
    down(stage, CHAIR, 1180, -330, 15)
    down(stage, 0x10a720, 1110, -320)
    down(stage, FOOD, 1260, -380, 20)


def pump(stage, mill=0x10515f, dead=3, turn=0):
    """One wind pump of the line, its tank, a bit of its fence, and what came here to drink."""
    down(stage, mill, 0, 0, turn, scale=1.9, sunk=.01)
    down(stage, 0x105cbb, -40, 330, 90, scale=.62)
    row(stage, FENCE, 3, (-330, -330), (0, 256), 90, sunk=.08)
    for n in range(dead):
        angle, far = math.radians(200 + 47 * n), 170 + 60 * (n * 3 % 4)
        right, ahead = far * math.sin(angle), far * math.cos(angle)
        down(stage, RIBS, right, ahead, 70 * n, scale=1.9, sunk=.2)
        down(stage, SKULL, right + 60 * math.cos(n), ahead + 60 * math.sin(n), 100 * n, scale=1.5, sunk=.15)


def first_pump(stage):
    pump(stage, 0x10515f, 2)


def second_pump(stage):
    pump(stage, 0x8f24a, 4, 30)


def third_pump(stage):
    pump(stage, 0x8f24b, 7, 10)


def last_pump(stage):
    """The only one that still draws. The herd came within a mile of it. The drover got here."""
    pump(stage, 0x11e6e3, 0)
    down(stage, 0x200c630, 300, -190, 120)
    bones(stage, 250, -60, 40)
    down(stage, BEDROLL, 330, 60, 20)
    down(stage, STASH, 200, 190, 100)
    stage.put(LAMP, 60, 250, 170)


def storm_east(stage):
    """It came over the field at four in the afternoon, and had been to the railway first."""
    bearing = 250
    pitch, roll = fallen(bearing, 84)
    x, y = stage.at(-420, 260)
    stage.scene.stat(0x7d323, x, y, stage.terrain.ground(x, y) + 400, 30, pitch=pitch, roll=roll)
    down(stage, 0x90f71, 800, 700, 300, over=96, sunk=.12)
    down(stage, 0x70020ae, 1180, -700, 20, over=172, sunk=.15)
    for n in range(9):                          # the furrow that it drew
        down(stage, EARTH, 1650 - 400 * n, 420 - 105 * n + 60 * (n % 2), 74 + 20 * n, scale=1. + .25 * (n % 3), sunk=.25)
    for right, ahead, turn, over in ((420, -620, 40, 176), (1500, 140, 110, 84)):
        down(stage, CAR2, right, ahead, turn, over=over, sunk=.14)
    for right, ahead, lean in ((-1100, 1150, 34), (-1150, 420, 62), (-1080, -420, 80), (-1120, -1180, 12)):
        down(stage, 0x12761f, right, ahead, 90, lean=(0, lean), sunk=.12 if lean < 60 else .02)
    # It did not touch this.
    down(stage, TABLE, 160, 1300, 20)
    down(stage, CHAIR, 90, 1260, 70)
    down(stage, CHAIR, 235, 1330, 250)
    down(stage, 0x11a703, 160, 1390)
    down(stage, FOOD, 60, 1400, 90)


def storm_west(stage):
    """Over the road, the house. It is the right way up as far as the people under it are concerned."""
    down(stage, 0x601a329, -150, 0, 20, over=173, sunk=.3)
    for n in range(2):
        down(stage, 0x200f581, 260 + 45 * n, -130 - 20 * n, 60, over=90, axis=(1, 0, 0), sunk=.1)
    for right, ahead, piece, turn, over in ((520, 330, 0x18ddb, 40, 130), (640, -360, 0x1f557, 10, 0), (-760, 420, 0xf1e28, 130, 90), (-560, -560, 0x35c52, 200, 0), (200, 640, 0x35c52, 70, 180)):
        down(stage, piece, right, ahead, turn, over=over, sunk=.12)
    down(stage, PICKUP, -900, -140, 130, over=180, sunk=.2)
    for n in range(5):
        down(stage, 0x7b218 + n % 4, 700 - 340 * n, -120 + 190 * (-1) ** n, 70 * n, scale=1.2, sunk=.1)
    for n in range(4):
        down(stage, EARTH, 900 - 520 * n, 40 - 90 * n, 60 + 25 * n, scale=1. + .2 * (n % 2), sunk=.3)
    # The privy stands where it stood.
    down(stage, 0x57f0c, 420, 860, 180)
    down(stage, LANTERN, 420, 760)
    stage.put(GLOW, 420, 760, 40)


def keeper(stage):
    """He was bought for the porch. Nobody has told him that the birds are gone."""
    down(stage, 0x128ff5, -125, 0, 90, scale=1.4, sunk=.02)
    stage.put(0xe8aef, 75, 0, 250, 90, 2)
    for line in range(6):
        for n in range(7):
            right, ahead = -420 + 165 * line, -480 + 160 * n + 30 * (line % 2)
            if abs(right) > 120 or abs(ahead) > 130:
                down(stage, 0xea07e if (n + line) % 3 else 0xe9390, right, ahead, 53 * n + 31 * line, sunk=.03)
    row(stage, FENCE, 4, (590, -512), (0, 256), 90, sunk=.08)
    down(stage, 0x10a713, 240, 690, 300)
    down(stage, STASH, 130, 640, 20)


def elevator(stage):
    """Deliveries until six. The harvest of 2077 is still in the queue, and the last lorry has kept its lights on."""
    for n in range(4):
        down(stage, 0x400461c, 560, -1500 + 1010 * n, 90, scale=.78, sunk=.005)
    stage.put(WIDE_LAMP, 560, 1530, 2680)
    stage.put(0x1024cc, 560, 1530, 2640)
    for n in range(3):
        down(stage, 0x8f248, 1420, -900 + 620 * n, 40 * n, scale=1.1)
    down(stage, 0x90a27, 1420, 1010, 100, scale=1.1)
    down(stage, 0x90a26, 1750, 1500, 60, scale=1.1, sunk=.08)
    # The one that burst gave its grain back to the field.
    for right, ahead, size in ((1420, 1010, 2.1), (1150, 1350, 1.7), (1650, 1250, 1.5)):
        down(stage, EARTH, right, ahead, 30 * size, scale=size, sunk=.15)
    down(stage, 0x1009c2, -330, 560, 90, scale=1.1)
    for n in range(6):
        down(stage, LORRY if n % 2 == 0 else PICKUP, -560 - 30 * n, -250 - 330 * n * .98, 84 - 2 * n)
    stage.put(LAMP, -700, -2100, 90)
    down(stage, 0xe73b7, -150, -900, 250)
    down(stage, EARTH, 120, -1150, 15, scale=1.2, sunk=.1)
    down(stage, CHAIR, -480, 300, 190)
    down(stage, STASH, -260, 130, 180)
    bones(stage, -420, -480, 80)


def boneyard(stage):
    """Four hundred and nine came here to be forgotten. One has been remembered: its place is empty, and the tracks go to the road."""
    for right, ahead, turn in ((-500, 1150, 200), (900, 1050, 200), (-450, -1300, 200), (900, -1400, 200)):
        down(stage, 0xec914, right, ahead, turn, scale=1.1)
    for n in range(6):
        if n != 3:
            down(stage, 0x604ea4a, -1850, 1450 - 580 * n, 265, scale=1.2)
    empty = 1450 - 580 * 3
    down(stage, 0x36c01, -1500, empty + 150, 260)
    down(stage, 0x3d5b0, -1640, empty - 120)
    down(stage, 0x3d5b0, -1600, empty - 190)
    down(stage, 0x100c680, -1700, empty + 200, 80, scale=.6, over=90, axis=(1, 0, 0))
    stage.put(LAMP, -1700, empty, 150)
    down(stage, 0x106649, 1750, -950, 60)
    down(stage, 0x106648, 1500, 200, 100)
    down(stage, CHAIR, 1560, -1230, 190)
    down(stage, 0x2009946, 1480, -1330)
    stage.put(LAMP, 1750, -950, 150)
    down(stage, STASH, 1620, -1100, 210)


def leaning_tower(stage):
    """It was put up crooked so that people would stop and look. They still stop. One of them trusts it."""
    scale = 1.25
    pitch, roll = fallen(stage.turn + 60, 13)
    x, y = stage.at(0, 0)
    stage.scene.stat(0x154b5, x, y, stage.terrain.ground(x, y) + 760 * scale, 0, pitch=pitch, roll=roll, scale=scale)
    down(stage, 0x1384b4, 620, 360, 60, sunk=.02)
    down(stage, CHAIR, 520, 180, 120)
    down(stage, 0x2009946, 660, 140)
    down(stage, 0x15a15f, 350, -520, 60)
    row(stage, 0x14c36, 3, (-620, -520), (0, 240), 90)
    down(stage, CAR2, 130, -860, 96)
    down(stage, EGG, 200, -640, 84)
    stage.put(LAMP, 560, 260, 170)
    down(stage, FOOD, 720, 260, 250)


def hotel(stage):
    """Forty rooms, all facing east, where there is nothing. The guests came for the nothing. The pool was going to be next year."""
    stage.put(0x11d2cc, -100, 0, -3, 90, 1.5, level=stage.terrain.ground(*stage.at(0, 0)))
    stage.put(LAMP, 800, 380, 1250)
    stage.put(0x1024cc, -1060, 0, 420)
    for n in range(8):
        down(stage, 0x119821, 1180 + 30 * (n % 2), -1050 + 250 * n + 260 * (n > 3), 90 + 4 * (n % 3))
        if n % 3 == 0:
            down(stage, 0x11a703, 1090, -930 + 250 * n + 260 * (n > 3))
    down(stage, 0x118df8, 1480, 60, 180, sunk=0)
    for n in (2, 3, 6):
        bones(stage, 1310, -1035 + 250 * n + 260 * (n > 3), 90, woman=n % 2)
    for n in range(5):
        down(stage, (CAR, CAR3, EGG, CAR2, CAR3)[n], -1380, -1250 + 250 * n, 4 * (-1) ** n)
    down(stage, 0x6e902, -1250, 950, 0, sunk=.5)
    stage.put(WIDE_LAMP, 1000, 500, 330)
    down(stage, STASH, 1060, 860, 90)


SPOTS = (
    Spot('The planted cars', planted_cars, 83.5, 2700, 1560),
    Spot('Pump 1', first_pump, 72, 2600, 480),
    Spot('Pump 2', second_pump, 67.5, 1320, 480),
    Spot('Pump 3', third_pump, 63, 1320, 480),
    Spot('Pump 4', third_pump, 58.5, 1320, 480),
    Spot('Pump 5', last_pump, 54, 1320, 480),
    Spot('The storm, east', storm_east, 33, 3100, 1850),
    Spot('The storm, west', storm_west, 31.5, -2300, 1150),
    Spot('The keeper', keeper, 9, -1500, 720, 'level'),
    Spot('The elevator', elevator, -14.5, 3072, 2350, 'level'),
    Spot('The boneyard', boneyard, -36, 3072, 2400, 'level'),
    Spot('The leaning tower', leaning_tower, -57, -3900, 1050),
    Spot('The hotel', hotel, -76, 8700, 1600, 'level'),
)
