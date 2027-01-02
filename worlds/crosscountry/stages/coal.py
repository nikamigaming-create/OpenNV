"""Coal Country: what the mountain gave, and what it cost.

West to east: a still in the hollow, a company town on its hillside, the tipple over the road, the great pit and its machine, a train
that came down without brakes, a slag heap that never went out, the men of the last shift, the mills of the Pitt on the sky, and a
strike that nobody has called off.
"""
import math

from . import Spot
from .footing import bones, down, loose, row

SMOKE, FIRE, EMBERS, LAMP, GLOW = 0x71fed, 0x17120e, 0x11e398, 0x3bf5, 0x10b186
LANTERN = 0x10b187
CHAIR, MATTRESS, COUCH, BATH = 0xf203b, 0x1f557, 0x35c52, 0x18ddb
SHACK, BURNT, MANOR = 0xf1cd0, 0x201005f, 0x6ebe3
CAR, CAR2, SMALL, LORRY, TIPPER = 0x225e8, 0x225fe, 0x25fdc, 0x17150c, 0x96bc8
ENGINE, BOXCAR, BOXCAR_GREY, HOPPER, TRACK = 0x11fc09, 0x7d323, 0x90f71, 0x90f25, 0x6253c
ROCKS, SLABS = 0x4003739, 0x800b7a2
STASH, FOOD = 0x13a6e9, 0x163406


def still(stage):
    """Number Nine's other industry. The revenue men came three times, and their cars make a good wall."""
    down(stage, 0x14f02, -230, 60, 90)
    down(stage, 0x3014961, 90, -40, 200)
    stage.put(SMOKE, 60, -60, 120, scale=.7)
    stage.put(LAMP, 40, 40, 130)
    for right, ahead, turn in ((190, 130, 20), (250, 60, 75)):
        down(stage, BATH, right, ahead, turn)
    for n in range(9):
        down(stage, 0xf1e87, 150 + 26 * (n % 5), -160 - 30 * (n // 5), 40 * n)
    for right, ahead, turn, over in ((350, -340, 75, 0), (400, 300, 98, 0), (-60, -470, 12, 172)):
        down(stage, 0x148a47, right, ahead, turn, over=over, sunk=.12)
    down(stage, CHAIR, 330, 80, 270)
    down(stage, FOOD, -60, 260, 180)


def company_town(stage):
    """Nine houses alike, up the hillside on legs, and the manager's above them all. In one of the nine somebody still keeps the lamp lit."""
    burnt, lived_in, fallen = 3, 7, 8
    streets = ((1150, -30), (1150, 30), (1700, -40), (1700, 0), (1700, 40), (2200, -47), (2200, -16), (2200, 15), (2200, 46))
    for n, (out, round_it) in enumerate(streets):
        right, ahead = out * math.cos(math.radians(round_it)), out * math.sin(math.radians(round_it))
        if n == burnt:
            down(stage, BURNT, right, ahead, 0, slope=300, sunk=.1)
            continue
        down(stage, SHACK, right, ahead, 90 - round_it, sunk=.03, lean=(0, 5) if n == fallen else (0, 0))
        if n == lived_in:
            stage.put(SMOKE, right - 60, ahead, 420, scale=.8)
            stage.put(LAMP, right + 330, ahead + 60, 130)
            down(stage, CHAIR, right + 400, ahead - 150, 90)
            down(stage, 0x105cbb, right - 420, ahead + 690, 90)
            down(stage, FOOD, right + 410, ahead + 200, 90)
        elif n % 2:
            down(stage, (MATTRESS, BATH, COUCH, 0xf1e28)[n // 2], right + 420, ahead + 170 - 60 * n, 37 * n, slope=128)
    down(stage, MANOR, -60, 60, 90, sunk=.06)
    row(stage, 0x106651, 6, (430, -640), (0, 256), 90, sunk=.1)
    down(stage, 0x6e902, 330, 620, 0, sunk=.02)
    for n in range(6):
        down(stage, 0x22609, 620 + 270 * n, -620 + 60 * (n % 2), 90, lean=(0, (-6, 4, 9, -3, 0, 5)[n]), sunk=.12)


def tipple(stage):
    """It loaded a train every eleven minutes. The belt comes up out of the pit, over the road and into its roof."""
    terrain = stage.terrain
    road, height = terrain.route(stage.y)
    beside = stage.x - road                     # west of the road
    belt = height - 300

    def over_road(base, right, lift, turn=0, scale=1, ahead=0):
        stage.put(base, right - beside, ahead, lift, turn, scale, level=belt)

    down(stage, 0x70057b8, 0, 0, 0, scale=2.45, sunk=.01)
    over_road(0x8003739, -1500, 0)
    for right, under in ((-1250, 2480), (1000, 1230), (2700, 170)):
        for ahead in (-175, 175):
            over_road(0x7007456, right, under + 60, scale=1.75, ahead=ahead)
    down(stage, 0x8003b6f, -700, 1050, 15, scale=1.15)
    down(stage, 0x8003b6e, -760, -1150, 70, scale=1.15)
    stage.put(0x3c95, 200, 60, 2350)
    for n in range(4):
        down(stage, TIPPER if n % 2 else LORRY, 1050 + 20 * n, -1250 + 640 * n, 92 - 5 * n)
    for right, ahead, size in ((300, 1000, 1.1), (480, -1050, .9), (-250, 1420, .8)):
        down(stage, SLABS, right, ahead, 70 * size, scale=size, sunk=.1)


def great_pit(stage):
    """It dug until it had eaten the town that it was dug for. Somebody has moved into the bucket."""
    big = 2.3
    stage.put(0xe5a5a, 0, 0, 91 * big - 30, 60, big)
    stage.put(0xe5a5b, 0, 0, 91 * big + 70, 60, big)
    down(stage, 0xec01f, -2650, 4480, 150, scale=big, sunk=.06)
    stage.put(0x3c95, -2650, 4300, 260)
    down(stage, CHAIR, -2500, 4020, 190)
    stage.put(SMOKE, -2450, 3930, 20)
    for n, (right, ahead, turn) in enumerate(((-1500, -700, 12), (-1620, 300, 8), (-1700, 1250, -4), (-1900, 2250, -14))):
        down(stage, TIPPER if n != 1 else LORRY, right, ahead, 90 + turn)
    down(stage, 0xe67be, 1700, -2100, 30, scale=1.2)
    stage.put(0xe67c7, 1700, -2100, 150, 30, 1.2)
    # What is left of the town: it went in house by house.
    down(stage, 0x609aa07, 1500, 2300, 24, lean=(17, 9), sunk=.3)
    down(stage, 0x6089665, 2300, 1300, 110, lean=(-8, 24), sunk=.35)
    down(stage, 0x3e5de, 1900, 3500, 200, lean=(6, -12), sunk=.5)
    for right, ahead, size in ((900, 2700, 1.6), (2700, 2500, 1.9), (1200, 3600, 1.3), (-600, -2300, 1.8), (700, -1500, 1.2)):
        down(stage, ROCKS, right, ahead, 90 * size, scale=size, sunk=.3)


def overlook(stage):
    """Free to the public, Sundays. They had brought chairs to watch the big machine, and then there was something else to watch."""
    for n, piece in enumerate((0x23829, 0x23829, 0x23a26, None, 0x23a20, 0x23829)):
        if piece:
            down(stage, piece, 400, -640 + 256 * n, 180, sunk=.1)
    down(stage, CHAIR, 270, -210, 90)
    down(stage, CHAIR, 260, -110, 84)
    bones(stage, 320, -230, 80)
    bones(stage, 310, -95, 95, woman=True)
    down(stage, 0x11a703, 190, -160, 0, lean=(0, 7))
    down(stage, 0x50584, -40, 420, 180)
    down(stage, 0x7c245, 90, 180, 40)
    down(stage, 0xaf697, 20, 60, 0)
    down(stage, CAR, -170, -260, 84)
    down(stage, SMALL, -180, 190, 97)
    # Somebody left in a hurry, and straight on.
    down(stage, CAR2, 1150, 90, 88, slope=300, sunk=.1)
    down(stage, FOOD, 220, -40, 250)


def runaway(stage):
    """Nine cars, no brakes, and a whistle that the whole town heard. It is still standing where it stopped: in the Millers' kitchen."""
    for n in range(4):
        down(stage, TRACK, 2250 - 500 * n, 120, 90, slope=256, sunk=.2)
    down(stage, TRACK, 270, 60, 104, slope=256, sunk=.1, axis=(0, 1, 0), over=14)
    down(stage, 0x6089663, -1650, -1180, 90, sunk=.06)
    down(stage, 0x15467, -1560, 150, 90, sunk=.3)
    down(stage, 0x60854db, -1700, 1400, 90, sunk=.06)
    down(stage, ENGINE, -1480, 130, 268, slope=500, sunk=.1)
    down(stage, BOXCAR, -330, 210, 255, slope=400, sunk=.08)
    down(stage, BOXCAR_GREY, 620, -420, 318, slope=400, over=86, sunk=.15)
    for n, (right, ahead, turn, over) in enumerate(((560, 420, 240, 0), (900, 640, 200, 74), (330, 940, 140, 128), (1270, 300, 262, 0), (1700, 120, 270, 0), (2150, 120, 270, 0))):
        down(stage, HOPPER, right, ahead, turn, slope=200, over=over, scale=2.8, sunk=.06 if over == 0 else .2)
    for right, ahead, size in ((420, 760, .7), (760, 220, .55), (60, 640, .5), (-1950, 300, .45)):
        down(stage, SLABS, right, ahead, 130 * size, scale=size, sunk=.25)
    for n in range(12):                         # the town buried its own, and then left the train where it was
        down(stage, 0x105855 + n % 6, -1050 + 95 * (n % 6), -1150 - 210 * (n // 6), 90, sunk=.1, lean=(0, (-4, 3, 6, -2, 0)[n % 5]))
    stage.put(LAMP, -1500, -1180, 260)


def slag_heap(stage):
    """On fire since before the war. Nobody in the county has chopped wood since, and tomatoes grow there in January."""
    for n in range(16):
        line, place = divmod(n, 4)
        right, ahead = 1750 - 520 * line, -1150 + 720 * place + 330 * (line % 2)
        down(stage, SLABS, right, ahead, 73 * n, scale=1.15 + .13 * (n % 4), sunk=.25, slope=300)
        if n % 2:
            stage.put(SMOKE, right, ahead, 120, scale=2.4)
        else:
            stage.put(FIRE, right + 180, ahead - 90, 60, scale=1.7)
            stage.put(EMBERS, right + 180, ahead - 90, 180)
    for right, ahead, lean in ((-500, 500, 8), (-200, -900, -14), (900, 1500, 20), (1250, -1550, 11)):
        down(stage, 0x155ab, right, ahead, 60 * lean, lean=(0, lean), sunk=.05)
    # The warm side of it is where people live.
    down(stage, 0x12a25d, 2330, -1000, 8, sunk=.03)
    down(stage, 0x57ef2, 2330, 760, 84, sunk=.04)
    stage.put(LAMP, 2330, 760, 190)
    stage.put(LAMP, 2330, -950, 220)
    down(stage, BATH, 2210, 210, 30)
    down(stage, 0x11a703, 2290, 320)
    for right, ahead, turn in ((2250, 0, 280), (2230, -190, 260)):
        down(stage, COUCH, right, ahead, turn, slope=128)
    down(stage, CHAIR, 2350, -350, 300)
    down(stage, 0xf1e28, 2110, -90, 90, slope=128)
    down(stage, 0xe7016, 2260, 1390, 90)
    down(stage, FOOD, 2380, 330, 90)


def last_shift(stage):
    """Twenty-nine went down and the fire came after. Each has his hat. Somebody still fills the lamps."""
    hats = 0xe78c6
    count = 0
    for line in range(4):
        for n in range(8 if line < 3 else 5):
            right, ahead = 190 - 135 * line, -430 + 120 * n + 45 * (line % 2)
            down(stage, 0x105855 + (n + line) % 6, right, ahead, 90, sunk=.06)
            if count != 17:                     # one of them is on somebody's head again
                loose(stage, hats, right, ahead, 79, 90 + 23 * (count % 5))
            count += 1
        stage.put(LANTERN, 245 - 135 * line, -470 + 45 * (line % 2), 8)
        stage.put(GLOW, 245 - 135 * line, -470 + 45 * (line % 2), 40)
    down(stage, 0xaf697, 330, 60, 0)
    down(stage, 0x6e902, 380, -520, 90, sunk=.02)
    down(stage, 0xe87c2, 300, 190, 20, lean=(0, 0))
    down(stage, FOOD, 350, 250, 270)


def the_mills(stage):
    """The Pitt, from as near as a sensible person goes. At night one can see that somebody there is working."""
    for right, ahead, turn, size in ((1100, 3300, 24, 1.2), (-1400, -3100, -35, 1.), (2200, -3600, 160, 1.15)):
        stage.put(0x800a6fc, right, ahead, -40, turn, size)          # its one pipe goes underground
        stage.put(SMOKE, right, ahead, 3900 * size, scale=5)
        stage.put(0x800b404, right, ahead, 1500 * size, scale=3)
    for n in range(5):
        down(stage, 0x800282a, -700 + 420 * n, 1900 + 260 * (n % 2), 0, scale=1.1 + .12 * (n % 3), sunk=.03)
    for right, ahead, base, size in ((3900, 1500, 0x8005fb2, 1.), (4200, -1400, 0x800a487, .9), (3600, 4300, 0x800a484, .7), (4300, -4300, 0x800a492, .75)):
        down(stage, base, right, ahead, 90, scale=size, sunk=.02)
    for n in range(3):
        down(stage, 0x8003b6f, -2600 + 620 * n, -1700, 30 * n, scale=1.2)
    # The bridge was how one got there.
    road = stage.terrain.route(stage.y)[1]
    for base, right in ((0x8004134, -5200), (0x8004135, 2992)):
        stage.put(base, right, 0, 1010, level=road)
    down(stage, 0x8004133, -1100, 60, 3, lean=(0, 15), sunk=.25)


def picket(stage):
    """Day one of the strike was the twenty-third of October. Neither side has gone home."""
    down(stage, 0x8d41b, -1000, 0, 270, sunk=.22)
    for ahead in (-150, 150):
        down(stage, 0xa01142a, -560, ahead * .9, 90, scale=.95)
    for n in range(3):
        down(stage, HOPPER, -60 + 150 * n, -420 - 20 * n, 88, scale=1.2)
    down(stage, 0xf237d, -40, 560, 15)
    for n in range(4):
        down(stage, 0x213f2, 240, -470 + 310 * n, 0)
    for n in range(3):
        bones(stage, 70 - 25 * n, -300 + 300 * n, 250 + 40 * n)
    # Ten paces of ground between the two, and then the other side of the argument.
    for n in range(11):
        sign = (0x601d73f, 0x601ecf5, 0x601ecf6)[n % 3]
        down(stage, sign, 640 + 20 * (n % 2), -560 + 112 * n, 270 + (-9, 4, 12, -3)[n % 4], sunk=.08, lean=(0, (5, -7, 2, 11)[n % 4]))
        if n % 3 == 0:
            bones(stage, 760, -560 + 112 * n, 250 + 31 * n, woman=n % 2)
    for right, ahead in ((820, -330), (840, 250)):
        down(stage, 0x1dd62, right, ahead)
    for right, ahead, turn in ((560, 1130, 4), (1180, 1060, 80), (700, -1180, -7)):
        down(stage, 0x1384b4, right, ahead, 90 + turn, sunk=.02)
    down(stage, 0x50584, 900, 700, 270)
    down(stage, CHAIR, 880, -150, 275)
    down(stage, STASH, 1000, 560, 270)


SPOTS = (
    Spot('The still', still, 87.5, -1500, 680, 'level', 30),
    Spot('Company town', company_town, 75, -3100, 2200, 'mound', 580),
    Spot('The tipple', tipple, 43.5, -3300, 1500, 'level'),
    Spot('The great pit', great_pit, 27, 7300, 2900, 'level', -1500),
    Spot('The overlook', overlook, 20.5, 1250, 560, 'level', 10),
    Spot('The runaway', runaway, 14, 3100, 2350, 'mound', 800),
    Spot('The slag heap', slag_heap, -12.5, -3800, 1900, 'mound', 1050),
    Spot('The last shift', last_shift, -25, 1250, 560, 'level', 20),
    Spot('The mills of the Pitt', the_mills, -57, 15200, 4700, 'level', -1450),
    Spot('The picket line', picket, -73, -2300, 1400, 'level'),
)
