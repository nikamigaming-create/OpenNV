"""The High Desert: a place with so much room that people brought here whatever did not fit anywhere else.

West to east: eight great ears turned to the sky, the day they went to the moon, a missile that had to make do without its hole,
somebody who would like a lift, an observatory on its mesa, the town of Providence, the giants, a bar that lost its house, and a man who
means to fly.
"""
import math

from . import Spot
from .footing import bones, down
from ..strewn import fallen

LAMP, WIDE_LAMP, GLOW = 0x3bf5, 0x3c95, 0x10b186
LANTERN, SMOKE = 0x10b187, 0x71fed
CHAIR, FOLDED, TABLE, RADIO, GENERATOR = 0xf203b, 0xf203c, 0x15832, 0x2942e, 0x281a8
SUITCASE, BEDROLL, CRATE, DRUM = 0xa9e65, 0x1340a1, 0x137bd9, 0x3d5b0
CARAVAN, CAR, CAR2, SMALL, PICKUP = 0x928f3, 0x225e8, 0x225fe, 0x25fdc, 0xce9a6
STASH, FOOD = 0x13a6e9, 0x163406

EAR, EAR_STAND, EAR_BOWL = 0xe2b6e, 0xe6644, 0xe7131


def ear(stage, turn=75, base=EAR):
    """One of the eight. ``turn`` is from the north, whatever the road does."""
    down(stage, base, 0, 0, turn - stage.turn, scale=1.35, sunk=.015)


def deaf_ear(stage):
    """The wind had this one off in the second winter. Somebody has started to live in the bowl."""
    down(stage, EAR_STAND, 400, 640, 75 - stage.turn, scale=1.35, sunk=.02)
    down(stage, EAR_BOWL, -440, -760, 30, scale=1.1, sunk=.2, lean=(9, -14))
    down(stage, 0x100c680, 460, -760, 250, scale=.7, lean=(0, 24))
    stage.put(SMOKE, -440, -760, 420, scale=.8)
    stage.put(LAMP, -440, -760, 420)
    down(stage, CHAIR, 590, -960, 70)


def listener(stage):
    """One of them still turns. It has stopped looking at the sky, and somebody writes down what it hears."""
    ear(stage, 205, 0x90091a6)
    stage.put(0x1024cc, 0, 0, 2450)
    down(stage, CARAVAN, 780, -120, 65, sunk=.01)
    stage.put(LAMP, 780, -230, 170)
    down(stage, TABLE, 930, -260, 155)
    x, y = stage.at(930, -260)
    table = stage.terrain.ground(x, y) + 54
    stage.put(RADIO, 930, -260, 8, 155, level=table)
    down(stage, CHAIR, 905, -325, 340)
    down(stage, GENERATOR, 560, -420, 20)
    down(stage, 0xe5c6b, 840, 200, 130)
    down(stage, STASH, 990, -140, 250)
    for n in range(5):                          # the paper it has used up
        down(stage, 0x1f534, 610 + 62 * n, 330 + 9 * (n % 2), 150, lean=(0, (0, 4, 0, -5, 0)[n]))


def moon(stage):
    """The day they went to the moon. There is a chair for the director and one for the President."""
    for base, right, ahead, turn, size in (
            (0xe9b69, 800, 680, 20, 1.3), (0xe9b68, 820, 60, 200, 1.35), (0xe9b67, 700, -480, 70, 1.1), (0xe9b63, 300, -760, 140, 1.), (0xe9b66, 760, 980, 30, .9)):
        down(stage, base, right, ahead, turn, scale=size, sunk=.25)
    for n in range(13):                         # smaller stones, set out by somebody who had seen a photograph
        right, ahead = 40 + 95 * (n * 5 % 7), -430 + 74 * n
        down(stage, (0xeea01, 0xee9ff, 0xeea00)[n % 3], right, ahead, 67 * n, scale=.5 + .1 * (n % 4), sunk=.35)
    stage.put(0x6059456, 290, 120, 0, 200, 1.35)
    down(stage, 0x921a3, 40, -130, 250, scale=1.05)
    down(stage, 0xa5aa7, 110, -250, 290, scale=1.05)
    down(stage, 0x6e902, 10, -210, 0, scale=.5, sunk=.55)
    for right, ahead, turn in ((-240, 420, 150), (-280, -420, 40), (260, -700, 10)):
        down(stage, 0x36c01, right, ahead, turn, scale=1.3)
    stage.put(0x17222a, -150, 0, 330)
    for right, ahead, turn in ((-430, 60, 92), (-420, -40, 86)):
        down(stage, CHAIR, right, ahead, turn)
    for right, ahead in ((-560, 190), (-590, 100), (-600, -150)):
        down(stage, FOLDED, right, ahead, 17 * ahead)
    down(stage, 0x28a19, -330, 20, 90, scale=1.2)
    down(stage, CARAVAN, -250, -760, 20)
    down(stage, CARAVAN, 60, -1130, 188)
    down(stage, GENERATOR, -620, -420, 30)
    down(stage, 0x15a15f, -470, -170, 75)
    bones(stage, -480, 170, 240)
    bones(stage, 180, -90, 30)
    down(stage, STASH, -40, -650, 190)


def missile(stage):
    """It was meant for hole number three. The hole was gone when they got here, so they set it up by hand, and then the order never came."""
    bearing, rise, size, cradle = 245, 33.7, 1.3, 1.45
    down(stage, 0x8d775, 0, 0, bearing - stage.turn, scale=cradle, sunk=.03)
    pitch, roll = fallen(bearing, 90 - rise)
    x, y = stage.at(0, 0)
    flat, up = math.cos(math.radians(rise)), math.sin(math.radians(rise))
    middle = stage.terrain.ground(x, y) + 470 * cradle
    back = middle - stage.terrain.ground(x, y) + 60
    along = back / up
    x -= along * flat * math.sin(math.radians(bearing))
    y -= along * flat * math.cos(math.radians(bearing))
    stage.scene.stat(0x40046c5, x, y, middle - along * up, 0, scale=size, pitch=pitch, roll=roll)
    for right, ahead, turn in ((420, 860, 80), (-250, 1030, 98)):
        down(stage, 0x14128b, right, ahead, turn, scale=1.1)
    down(stage, 0x17221b, -920, 940, 88, scale=1.1)
    down(stage, 0x17221b, 620, -830, 160, scale=1.1)
    for right, ahead, turn in ((-180, -1060, 95), (-620, -1020, 80)):
        down(stage, 0x1384b4, right, ahead, turn, sunk=.02)
    down(stage, TABLE, -560, -560, 20)
    down(stage, 0x1f534, -640, -500, 200)
    down(stage, 0x1f534, -700, -520, 190)
    down(stage, CHAIR, -530, -630, 10)
    down(stage, GENERATOR, -800, -520, 70)
    for right, ahead, turn in ((280, -640, 0), (350, -740, 30), (190, -730, 80)):
        down(stage, CRATE, right, ahead, turn)
    for n in range(4):
        down(stage, 0x36c01, *((-760, 330, 120), (820, 300, 240), (560, -480, 320), (-800, -160, 60))[n], scale=1.2)
    bones(stage, -470, -700, 200)
    bones(stage, 680, 330, 60)
    bones(stage, -120, 690, 130)
    down(stage, STASH, -400, -900, 10)
    stage.put(LANTERN, -560, -560, 55)
    stage.put(GLOW, -560, -560, 90)


def hitchhiker(stage):
    """She has had her arm up for years. Nobody asked who dresses her, or what the tyres behind her are for."""
    down(stage, 0x921a3, 440, 0, 30, scale=1.1, sunk=.01)
    down(stage, SUITCASE, 400, -44, 70)
    down(stage, 0x1068f5, 380, 190, 80, scale=1.3)
    for n, (right, ahead) in enumerate(((20, -190), (-10, -40), (0, 110))):
        down(stage, 0x3ddb4, right, ahead, 90 + 8 * n)
    down(stage, BEDROLL, -150, 40, 15)
    down(stage, BEDROLL, -170, -120, -20)
    down(stage, CHAIR, -60, -60, 95)
    down(stage, 0x2009946, -250, -20)
    down(stage, STASH, -210, 170, 200)
    down(stage, PICKUP, -260, 330, 100)
    # The last one who stopped for her.
    down(stage, SMALL, 300, -330, 12)
    bones(stage, 180, -300, 250)


def observatory(stage):
    """Three hundred clear nights a year. She has never gone down to look at what happened; she says that it is the same sky."""
    level = stage.terrain.ground(*stage.at(0, 0))
    size = .3
    stage.put(0x863fd, -80, 0, 70, 250, size, level=level)
    stage.put(WIDE_LAMP, 0, 0, 720, level=level)
    stage.put(LAMP, -860, 260, 170)
    down(stage, 0x10654d, 640, 1010, 190, scale=.8, sunk=.03)
    down(stage, 0x105cbb, 830, -620, 30, scale=.7)
    down(stage, 0x57f0c, 1080, 380, 100)
    down(stage, 0xe5c6c, -260, 1080, 200, scale=1.4)
    down(stage, GENERATOR, 560, -760, 15)
    down(stage, CHAIR, -1000, -60, 275)
    down(stage, TABLE, -990, 40, 10)
    down(stage, FOOD, -930, 190, 250)


def providence(stage):
    """Providence, New Mexico. They asked for a sign from heaven, and one came down and did not go off. It gives the best water in the county."""
    down(stage, 0x10243e, 760, 1060, 270, sunk=.02)
    down(stage, 0x13d5f8, -700, 1100, 270, sunk=.02)
    down(stage, 0x13d5f9, 1130, -860, 90, sunk=.02)
    down(stage, 0x101ca3, 220, -860, 90, sunk=.02)
    down(stage, 0x13d5f8, -1000, -1080, 90, sunk=.02)
    down(stage, 0x106c1e, -2000, 0, 270, sunk=.02)
    # The sign from heaven, in the middle of the street, where it came down.
    down(stage, 0x6a8f1, -40, 30, 20, scale=.28, sunk=.3)
    down(stage, 0x40046c8, -40, 30, 40, lean=(7, 11), sunk=.12)
    for n in range(7):
        angle = math.radians(40 + 46 * n)
        stage.put(LANTERN, -40 + 230 * math.sin(angle), 30 + 230 * math.cos(angle))
    stage.put(WIDE_LAMP, -40, 30, 330)
    for right, turn in ((-360, 90), (-500, 90)):
        for ahead in (-130, 130):
            down(stage, 0xaf697, right, ahead, turn - 90)
    down(stage, 0x105cbb, 1660, 760, 90)
    down(stage, 0x8f24a, 1680, 1280, 60, scale=1.35, sunk=.02)
    down(stage, 0x10a713, 700, 200, 75)
    down(stage, 0x10a713, -760, -250, 110)
    for right, ahead in ((430, 560), (470, 610), (-360, 570), (620, -520)):
        down(stage, 0x10a720, right, ahead)
    down(stage, CHAIR, 210, 640, 180)
    stage.put(LAMP, 500, 560, 170)
    stage.put(LAMP, -700, 620, 170)
    down(stage, FOOD, 350, -480, 0)
    for n in range(9):
        down(stage, 0x105855 + n % 6, -1750 + 150 * (n % 5), 1500 + 230 * (n // 5), 175 + 9 * (n % 3), lean=(0, (4, -6, 0, 9, -3)[n % 5]))


def giants(stage):
    """SEE THE GIANTS, forty cents. They are windmills. Everybody who paid laughed, and they have outlived them all."""
    down(stage, 0x10515f, 450, 520, 60, scale=2.4, sunk=.02)
    down(stage, 0x10515f, -700, -1180, 84, scale=2.1, sunk=.02)
    down(stage, 0x10515f, -1500, 260, 70, scale=1.6, sunk=.02)
    down(stage, 0x2009843, 1180, -560, 270)
    down(stage, 0x172436, 1230, -1250, 285)
    for n in range(3):
        down(stage, (CAR, SMALL, CAR2)[n], 1480 + 20 * n, 60 + 210 * n, 92 - 7 * n)
    for n in range(4):
        down(stage, 0x14c36, 330 - 30 * n, -620 + 180 * n, 330)
    down(stage, 0x6015653, 840, -260, 0)
    down(stage, STASH, 1060, -420, 130)
    stage.put(WIDE_LAMP, 620, 200, 260)


def bar(stage):
    """The blast took the house and left the bar. The regulars see no reason to go anywhere else."""
    x, y = stage.at(0, 0)
    floor = stage.terrain.ground(x, y) + 14
    wide, long, board = 262, 235, 1.45
    for n in range(12):
        line, place = divmod(n, 3)
        stage.put(0x93681, (place - 1) * wide, (line - 1.5) * long, -2, 0, board, level=floor - 4)
    top = floor + 18
    for base, right, ahead, foot, turn in (
            (0x14e20, -290, 60, 38, 90), (0x14e20, -290, 330, 38, 90), (0x10973f, 200, 430, 68, 180), (0x2b413, 130, -210, 30, 8),
            *((0x5669a, -205, -20 + 85 * n, 24, 20 * n) for n in range(5))):
        stage.put(base, right, ahead, foot, turn, level=top)
    stage.put(0x11caa4, 200, 400, 60, level=top)
    stage.put(LAMP, -150, 180, 190, level=top)
    down(stage, 0x1100648d, 395, 60, 90, sunk=.02)
    down(stage, 0x3d402, 455, 60, 90, sunk=.1)
    down(stage, 0x607699c, 720, -520, 75, sunk=.01)
    for right, ahead, turn in ((620, 420, 262), (640, 640, 275)):
        down(stage, SMALL if ahead > 500 else PICKUP, right, ahead, turn)
    for n in range(5):                          # what was the house lies where the wind left it
        down(stage, 0x7b218 + n % 4, -560 - 120 * n, 260 - 190 * n, 70 * n, scale=1.3, sunk=.1)
    down(stage, 0xf1e28, -520, 560, 130)
    down(stage, FOOD, -300, -240, 90)


def flyer(stage):
    """Each of them flew a little further than the one before. The fourth is ready, and there is a good wind."""
    for n in range(6):
        stage.put(0x93681, 560 - 262 * n, 0, -6, 0, 1.45)
    down(stage, 0x604d039, 130, 0, 270, scale=1.45, sunk=.01)
    for n in range(4):
        for side in (-170, 170):
            stage.put(LANTERN, 480 - 380 * n, side)
    stage.put(GLOW, -660, 170, 50)
    stage.put(GLOW, -660, -170, 50)
    down(stage, 0x1ea11, -560, 420, 0, scale=.6, sunk=.3)
    stage.put(0x58beb, -560, 484, 190, 0, .6)
    down(stage, 0x127b85, 330, 400, 20)
    down(stage, 0x100c680, 300, -420, 100, scale=.5, over=90, axis=(1, 0, 0))
    down(stage, DRUM, 430, 330)
    down(stage, STASH, 480, -360, 140)
    down(stage, 0x1384b4, 420, -760, 95, sunk=.02)
    # Number one, number two, number three.
    down(stage, 0x604d039, -1180, 210, 300, scale=1.45, slope=300, over=35, sunk=.2)
    down(stage, 0x604d039, -1950, -260, 240, scale=1.45, slope=300, over=160, sunk=.2)
    down(stage, 0x604d039, -2900, 240, 285, scale=1.45, slope=300, over=-30, axis=(1, 0, 0), sunk=.25)
    bones(stage, -2700, 60, 70)


# The road bends three times on its way past the ears, and they stand in one straight line: so each has its own numbers.
EARS = (71, -6466), (70, -6085), (68.2, -6068), (67.65, -6700), (66.05, -7952), (59.6, -9150), (53.15, -7835), (51.45, -6414)

SPOTS = (
    *(Spot(f'Ear {n + 1}', listener if n == 4 else deaf_ear if n == 2 else ear, along, off, 1080) for n, (along, off) in enumerate(EARS)),
    Spot('The moon', moon, 57, 2300, 1000, 'level'),
    Spot('The missile', missile, 41.5, 2500, 1500, 'level'),
    Spot('The hitchhiker', hitchhiker, 8, -2150, 460, 'level'),
    Spot('The observatory', observatory, -16.5, 2350, 950, 'level', 2150),
    Spot('Providence', providence, -28.5, -3300, 2350, 'level', 10),
    Spot('The giants', giants, -41, -3700, 1700, 'level'),
    Spot('The bar', bar, -59.65, -2362, 800, 'level'),
    Spot('The flyer', flyer, -75.2, -1750, 540, 'level'),
)
