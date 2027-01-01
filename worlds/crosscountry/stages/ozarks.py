"""The Ozarks: families, and what the hills did with them.

West to east: a cave that still sells tickets, a ranger who watched for fires, a summer camp on both rims of a gorge with a rope bridge
between, a tree full of dolls, a couple who divided everything, a bridge that the river took away with the people on it, a family
reunion, a roller coaster that stopped at the top, and an hotel that is coming down its hill one wing at a time.
"""
import math

from ..strewn import fallen, resting
from . import Spot
from .footing import bones, down, row, toward

GLOW, WIDE_GLOW, SMOKE = 0x10b186, 0x58568, 0x71fed
LANTERN, CAMPFIRE, LIGHTS, WHITE_LIGHTS = 0x10b187, 0x13e3fd, 0x1d3ed, 0x1d3eb
SHACK, SHACK_PORCH, OUTHOUSE = 0xf1cd0, 0xf1cd1, 0x57f0c
CAR, CAR2, SMALL, PICKUP, BUS = 0x225e8, 0x225fe, 0x25fdc, 0xce9a6, 0x6014e79
CHAIR, BED, COUCH, BATH, MAILBOX = 0xf203b, 0x1f557, 0x35c52, 0x18ddb, 0x17f2e
CEDAR, STUMP, LOG, BRANCHES = 0x1479de, 0x5cba6, 0x5cba9, 0x5de9d
POST, MAST, FLAGPOLE = 0x2009da6, 0xf21a3, 0x6e902
TEDDY, TRICYCLE, FIREWOOD, CAMP_LOG = 0x1f21f, 0x18dd9, 0xf1e16, 0x7c24b
STASH, FOOD = 0x13a6e9, 0x167ace


def string(stage, start, end, height, base=LIGHTS, level=None):
    """A string of lights from one place to another. A string is 1024 long and hangs down from both of its ends."""
    right, ahead = end[0] - start[0], end[1] - start[1]
    x, y = stage.at(*start)
    foot = stage.terrain.ground(x, y) if level is None else level
    stage.put(base, *start, height, math.degrees(math.atan2(ahead, -right)), math.hypot(right, ahead) / 1024, level=foot)


def lodge(stage):
    """Every room has a view. The east wing has had three of them since the rain got under it."""
    terrain = stage.terrain
    main = terrain.ground(*stage.at(-500, 0))
    stage.put(0x144c26, -500, 0, -10, level=main)
    pitch, roll = fallen(stage.turn + 90, 24)
    stage.put(0x144c24, 2950, 250, -160, 90, pitch=pitch, roll=roll)
    for right, ahead, base, turn in ((3900, -500, BATH, 30), (4050, 420, BED, 70), (4300, 60, BATH, 160), (3700, 1150, COUCH, 20), (4500, 700, BED, 130),
                                     (2250, -1000, CAR, 20), (3650, -950, 0x39d0, 65), (4420, -560, CHAIR, 200)):
        down(stage, base, right, ahead, turn, slope=128, sunk=.1)
    for ahead in (-1650, -900, 900, 1650):
        stage.put(WIDE_GLOW, 1300, ahead, 330, level=main)
    stage.put(SMOKE, -700, 0, 1480, level=main, scale=1.5)
    down(stage, FLAGPOLE, 1620, -1750)
    for right, ahead, size in ((700, -2450, 1.5), (-100, -2700, 1.9), (900, 2500, 1.7), (100, 2850, 1.4), (-1400, 2600, 1.8)):
        stage.rooted(CEDAR, right, ahead, 60, -12, 50 * size, size)
    for right, ahead, base, turn in ((1500, -2150, CAR, 100), (1480, -2420, SMALL, 92), (1450, 2050, CAR2, 78)):
        down(stage, base, right, ahead, turn)
    down(stage, STASH, 1400, 300, 90)


def coaster(stage):
    """El Diablo. The wind of the bomb laid the whole wood flat, and went straight through a thing made of holes. The eleven o'clock
    train had just reached the top, and there it is."""
    floor = stage.terrain.ground(stage.x, stage.y)
    right, ahead = -1650, -700
    stage.put(0xd7b1b, right, ahead, 30, level=floor)
    for along, drop, tip in ((990, 84, 9), (450, 0, 0), (-90, 36, -7)):
        pitch, roll = fallen(stage.turn, tip)
        stage.put(0xe5d2c, right + TRACK[0], ahead + along, 30 + TRACK[1] - drop, level=floor, pitch=pitch, roll=roll)
    stage.put(WIDE_GLOW, right + TRACK[0], ahead + 330, 3200, level=floor)
    down(stage, 0xa0040a9, 3400, -3000, 90, sunk=0)
    down(stage, 0xbf5e4, 2900, -3700, 90, sunk=0)
    down(stage, 0xa00f702, 1200, 2400, 200, sunk=.02)
    down(stage, 0xa005136, 900, 1400, 75, sunk=.02)
    down(stage, 0xe5d2c, -500, 1700, 130, over=150, sunk=.1)
    down(stage, 0xe5d2c, 3100, 2300, 24, sunk=.1)
    for n in range(7):
        down(stage, LOG, 3300 + 260 * (n % 3), -1900 + 830 * n, 100 + 5 * (n % 4), sunk=.15)
    for right, ahead, turn in ((3050, -3350, 20), (2950, -3250, 130), (3120, -3120, 250)):
        bones(stage, right, ahead, turn, woman=turn > 200)
    down(stage, STASH, 2960, -3820, 90)


TRACK = 3752, 2872                              # where a car stands on its highest rails


def campers(stage):
    """Camp for boys, on the west rim. Parents were to fetch them on Sunday. They are still there, and have boys of their own."""
    rim = stage.terrain.ground(stage.x, stage.y)
    pitch, roll = fallen(stage.turn + 90, 9)
    stage.put(BUS, 930, -650, -45, 90, level=rim, pitch=pitch, roll=roll)
    down(stage, SHACK, -350, 650, 90, sunk=.1)
    down(stage, SHACK, 250, 1100, 90, sunk=.1)
    down(stage, BUS, -150, -900, 15)
    down(stage, FLAGPOLE, 560, 380)
    stage.put(CAMPFIRE, 250, 60)
    for turn in range(0, 360, 60):
        a = math.radians(turn)
        down(stage, CAMP_LOG, 250 + 190 * math.sin(a), 60 + 190 * math.cos(a), turn + 90)
    for ahead, totem in ((-260, 0xa00b539), (260, 0xa00b53b)):
        down(stage, totem, 1000, ahead, 90)
    down(stage, 0x154d7, -600, -250, 30)
    down(stage, 0x154d5, -780, 200, 75)
    down(stage, OUTHOUSE, -950, 900, 110)
    string(stage, (560, 380), (1000, -260), 250)
    for right, ahead in ((310, 480), (620, -480)):
        stage.put(TEDDY, right, ahead, 15, 80)
    down(stage, FOOD, 120, 640, 90)


def bridge(stage):
    """Two rims, two camps, and a bridge that no grown-up ever allowed. The boys built it out of the dining hall."""
    terrain = stage.terrain
    rim = min(terrain.ground(*stage.at(side * 1180, 0)) for side in (-1, 1))
    for right in range(-1024, 1025, 256):
        stage.put(0x13e0b9, right, 0, -8, level=rim)
    for side, turn in ((-1, 180), (1, 0)):
        stage.put(0x1401b6, side * 800, 0, -8, turn + 180, level=rim)         # its struts stand in the cliff, clear of the road
        stage.put(0x13e0b6, side * 1180, 0, 0, turn, level=rim)   # the gate; its brace stands behind it, on the land
        for ahead in (-96, 96):
            string(stage, (side * 1090, ahead), (side * 250, ahead), 78, level=rim)


def girls(stage):
    """The camp for girls, on the east rim. They had the better cabin and have never let the boys forget it."""
    down(stage, SHACK_PORCH, 350, 420, 90, sunk=.1)
    down(stage, 0xa00b53a, -430, 220, 270)
    down(stage, 0x154cf, 60, -330)
    down(stage, 0x1f359, 420, -560, 200, sunk=0)
    down(stage, COUCH, -250, -120, 270)
    stage.put(WIDE_GLOW, 60, 300, 210)
    string(stage, (-430, 220), (60, -500), 250)
    down(stage, POST, 60, -500)
    stage.put(TEDDY, -250, -110, 60, 270)
    down(stage, FIREWOOD, 120, 30, 10)


def taken_bridge(stage):
    """It was the prettiest bridge in the county, and it went down the river with nine people on its roof. They had brought paint."""
    bed = stage.terrain.ground(stage.x, stage.y)
    pitch, roll = fallen(stage.turn + 104, 14)
    stage.put(0xa00b041, 0, 0, 250, 14, level=bed, pitch=pitch, roll=roll)
    for along, turn in ((330, 40), (-360, 200)):        # two of them, on its ridge
        yaw, pitch, roll = resting(stage.terrain, stage.x, stage.y, turn, 128, (1, 0, 0), 88)
        right, ahead = along * math.sin(math.radians(14)) + 64, along * math.cos(math.radians(14)) - 16
        stage.put(0x16192c, right, ahead, 250 + 280, yaw, level=bed, pitch=pitch, roll=roll)
    for right, ahead, turn, over in ((-620, 240, 40, 0), (560, -500, 130, 90), (-350, 980, 12, 180)):
        down(stage, CAR if over else CAR2, right, ahead, turn, over=over, sunk=.2, slope=128)
    for right, ahead, turn in ((-430, -560, 75), (420, 640, 110), (-720, -150, 30), (700, 200, 160)):
        down(stage, LOG, right, ahead, turn, slope=200, sunk=.2)
    down(stage, BRANCHES, 200, -820, 20, sunk=.2)
    down(stage, 0x452f8, 420, -60, 100, over=160, sunk=.2)
    down(stage, FOOD, -200, 30, 90)


def reunion(stage):
    """The whole family, every October. Cousin Earl is late. They have kept the lights on for him."""
    poles = [(right, ahead) for ahead in (-900, 0, 900) for right in (-420, 420)]
    for right, ahead in poles:
        down(stage, MAST, right, ahead, sunk=.05)
    for n in range(4):
        string(stage, poles[n], poles[n + 2], 590, WHITE_LIGHTS if n % 2 else LIGHTS)
    string(stage, poles[0], poles[3], 590)
    string(stage, poles[3], poles[4], 590)
    for n in range(3):
        down(stage, 0xa003dd1, 0, -850 + 850 * n, sunk=0)
    for side in (-1, 1):
        for n in range(8):
            ahead = -1150 + 330 * n + 40 * side
            if (side, n) == (1, 5):             # Earl's
                down(stage, CHAIR, 140, ahead, toward(140, ahead, 0, ahead), sunk=0)
                continue
            bones(stage, side * (175 + 14 * (n % 3)), ahead, side * 90 + 9 * (n % 4) - 12, woman=n % 3 == 0)
    for ahead in (-900, 900):
        stage.put(WIDE_GLOW, 0, ahead, 420)
    stage.put(0xa005a2d, 0, 1290, 190)
    down(stage, 0x7c245, -520, 420, 100)
    down(stage, 0x2f7b3, 560, -500, 12)
    for right, ahead in ((620, -380), (520, -620)):
        down(stage, TRICYCLE, right, ahead, 40 + right)
    down(stage, SHACK_PORCH, 1050, 500, 90, sunk=.1)
    for right, ahead, base, turn in ((-850, -1150, PICKUP, 75), (-880, -860, CAR, 96), (-860, -560, SMALL, 84), (-900, -260, CAR2, 91), (-850, 60, CAR, 88)):
        down(stage, base, right, ahead, turn)
    down(stage, FOOD, 560, 300, 250)


def show_cave(stage):
    """Three million years in the making, ninety cents for adults. The girl in the booth never sold the last ticket."""
    floor = stage.terrain.ground(stage.x, stage.y)
    stage.put(0xe815f, 620, 380, 690, 90, level=floor)
    down(stage, 0xbf5e4, -350, -520, 90, sunk=0)
    stage.put(0x6020265, 60, -10, 36)               # five turnstiles in one piece, right across the mouth
    down(stage, 0x14c444, -950, 700, 90, sunk=.02)
    for right, ahead, turn in ((-700, 420, 84), (-720, 760, 95), (-690, -900, 88)):
        down(stage, (CAR, BUS, SMALL)[turn % 3], right, ahead, turn)
    for right, ahead, base in ((760, -170, 0xa0049be), (860, 150, 0xa0049bf), (1120, -50, 0xa0049be)):
        down(stage, base, right, ahead, 30 * ahead, scale=.55, sunk=.08)
    for right in (200, 620, 1000):
        stage.put(WIDE_GLOW, right, 30, 200)
    bones(stage, -330, -500, 70, woman=True)
    down(stage, STASH, 960, 40, 270)


def fire_lookout(stage):
    """He reported the smoke at 9:47. Then he reported the next one, and the next. The book on the table is full."""
    _, _, foot = stage.rooted(0xad6c9, 0, 0, 250, -12, 168)
    stage.put(WIDE_GLOW, 0, 0, 880, level=foot)
    stage.put(0x2942e, -40, 60, 752, 30, level=foot)
    down(stage, 0x200bf17, 520, -420, 130)
    down(stage, FIREWOOD, -420, -250, 20)
    down(stage, OUTHOUSE, -700, 420, 130)
    for right, ahead, turn in ((-550, -620, 30), (700, 300, 200)):
        down(stage, STUMP, right, ahead, turn, slope=150)
    down(stage, STASH, -300, 380, 180)


def half(stage, side):
    """Judge Harlan gave each of them half of everything. They took him at his word. ``side``: 1 east of the road, -1 west."""
    away, front = side, -90 * side              # away from the road, and toward it
    down(stage, SHACK_PORCH, away * 330, 330, -front, sunk=.1)    # its porch is on the back of its model
    down(stage, CHAIR, -away * 330, 330, front)
    down(stage, MAILBOX, -away * 640, 560, front)
    row(stage, 0x15761, 11, (-away * 600, -760), (0, 129), 90, sunk=.05)
    stage.put(GLOW, -away * 60, 330, 150)
    down(stage, 0x17150d if side > 0 else 0x17150c, -away * 300, -330, 90, sunk=.02)
    down(stage, 0x90a26 if side > 0 else 0x90a27, away * 400, -790, 90, slope=200, sunk=.06)
    down(stage, BATH if side > 0 else 0x602d8fa, -away * 330, 720, 40)
    down(stage, 0x154d5 if side > 0 else TRICYCLE, -away * 200, 20, 70)
    down(stage, 0x105855, -away * 480, 120, front)


def his(stage):
    half(stage, 1)


def hers(stage):
    half(stage, -1)


def doll_tree(stage):
    """One for every birthday. The first is from before the war, and the last was hung up this spring."""
    down(stage, 0xa002b8b, 0, 0, 40, sunk=.03)
    for n in range(11):
        a, far = math.radians(33 * n), 170 + 45 * (n % 4)
        stage.put((0xa00d7c6, 0xa00d7c9)[n % 2], far * math.sin(a), far * math.cos(a), 610 - 22 * (n % 5), 50 * n, scale=.8 + .06 * (n % 4))
    down(stage, 0x105857, 330, -60, 90)
    down(stage, LANTERN, 380, -30)
    stage.put(GLOW, 400, -30, 60)
    stage.put(TEDDY, 385, -95, 15, 100)
    down(stage, TRICYCLE, 430, 90, 30)
    down(stage, CHAIR, 300, 190, 130)
    down(stage, STASH, -230, -140, 20)


SPOTS = (
    Spot('The lodge', lodge, 70, -5600, 2500, 'level', 1500),
    Spot('The top of El Diablo', coaster, 32, -9500, 4600, 'level', -400),
    Spot('The reunion', reunion, 22, 2300, 1500, 'level', 20),
    Spot('The bridge that left', taken_bridge, -16, -3750, 900),
    Spot('His', his, -27, 1750, 950, 'level'),
    Spot('Hers', hers, -27, -1750, 950, 'level'),
    Spot('The dolls', doll_tree, -33.5, -1300, 560),
    Spot('Camp, the west rim', campers, -37, -2150, 1350, 'level', 1000),
    Spot('Camp, the east rim', girls, -37, 1650, 850, 'level', 1000),
    Spot('The bridge between', bridge, -37, 0, 0),
    Spot('The fire watch', fire_lookout, -62, -2500, 800, 'mound', 650),
    Spot('The cave', show_cave, -76, 2300, 1400, 'level'),
)
