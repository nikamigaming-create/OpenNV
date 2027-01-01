"""Sandy Valley: a white dry lake, a gap in the hills, and a basin where people came to try things out.

West to east: the yard where the big signs of Las Vegas go to die, a telephone with a line, the only rock for thirty miles, an
airliner that landed where there was room, a street that was built to be blown up, and the people who came to watch. A dinosaur that
never got to his new home stands in the Narrows. Behind them: a ring of buses, a field of mirrors, and a motel up to its neck in sand.
"""
import math

from . import Spot
from .bones import MAN, RAGS, WOMAN, standing
from .footing import down, row, toward
from ..strewn import fallen

SMOKE, FIRE, LAMP, LANTERN, CAMPFIRE = 0x71fed, 0x17120e, 0x3bf5, 0x10b187, 0x13e3fa
CAR, CAR2, SMALL, LORRY, FLATBED, BUS = 0x225e8, 0x225fe, 0x25fdc, 0x17150c, 0x400dc73, 0x6014e79
FURROW = 0x1038ec
CHAIR, CHAIR_LOW, BENCH, MATTRESS, BATH, TRAILER = 0xf203b, 0xf203c, 0xaf697, 0x1f557, 0x18ddb, 0x928f3
GENERATOR, WORKBENCH, TANK, FLOODLIGHT = 0x281a8, 0x75005, 0x105cbb, 0x36c01
SUITCASE, BRIEFCASE, STASH, FOOD = 0xa9e65, 0x23999, 0x13a6e9, 0x163406
DUMMIES = 0x921a0, 0x921a1, 0x921a2, 0x921a3, 0x921a4


def sign_yard(stage):
    """The old signs came out here on trucks when the casinos grew new ones. One man stayed, and keeps one of them burning."""
    down(stage, 0x117003, -1050, 250, 62, lean=fallen(stage.turn + 242, 9), sunk=.3)          # the Lucky 38
    down(stage, 0x119862, -150, -620, 10, over=90, axis=(1, 0, 0), sunk=.25)         # the Tops, on its back
    down(stage, 0x117753, -250, 1250, 48, lean=fallen(stage.turn + 40, 11), sunk=.6)          # Gomorrah
    down(stage, 0x119863, -150, 50, 65, sunk=.06)                                             # Vault 21, the one that burns
    down(stage, 0x6065a8b, 1250, 350, 90, lean=fallen(stage.turn + 20, 5), sunk=.15)
    down(stage, 0xecac1, -1150, -900, 130, over=64, axis=(0, 1, 0), sunk=.5)
    down(stage, 0x167f07, 1450, -560, 90, lean=(0, 4), sunk=.1)
    down(stage, 0xa28f9, 750, 1150, 20, lean=fallen(stage.turn + 300, 77), sunk=.2)
    stage.put(LAMP, 20, 130, 260)
    stage.put(LAMP, -60, -80, 1500)
    down(stage, TRAILER, 420, -430, 160)
    down(stage, 0xf20dc, -60, 160, 65, lean=fallen(stage.turn + 245, 14))
    down(stage, GENERATOR, 60, -130, 30)
    down(stage, WORKBENCH, 210, -230, 160)
    down(stage, CHAIR, 260, 360, toward(260, 360, -150, 50))
    down(stage, CAMPFIRE, 330, 440)
    down(stage, FLATBED, 950, -1450, 60)
    down(stage, STASH, 160, -60, 70)
    for right, ahead, turn in ((700, 760, 40), (-420, -420, 110), (820, -40, 200)):
        down(stage, 0x14da83, right, ahead, turn, over=90 if turn == 110 else 0)


def telephone(stage):
    """It was the only one in the valley. They waited their turn."""
    down(stage, 0x602fb42, 0, 260, 180)
    down(stage, 0x22608, 60, 520, 90)
    for n in range(7):
        sway = (0, 18, -10, 6, 26, -4, 12)[n]
        standing(stage, (MAN, WOMAN, RAGS)[n % 3], sway, 110 - 92 * n, 8 * (n % 3) - 8)
        if n % 2:
            down(stage, SUITCASE if n % 4 == 1 else BRIEFCASE, sway + 58, 120 - 92 * n, 25 * n)
    standing(stage, WOMAN, -52, 20, 30, .62)
    down(stage, CAR, -430, 200, 8)
    down(stage, CAR2, -470, -420, -6)
    down(stage, SMALL, -130, -780, 24)


def only_rock(stage):
    """Thirty miles of nothing, and one rock in it. Three drivers have found it so far. Somebody hangs a lantern out now."""
    down(stage, 0x119884, 0, 0, 30, sunk=.25)
    down(stage, CAR2, 590, 470, 232, lean=(0, 0), sunk=.06)
    down(stage, CAR, 760, -180, 282, sunk=.1)
    down(stage, 0x25fdc, -240, 830, 170, over=178, sunk=.12)
    stage.put(SMOKE, 560, 420, 90, scale=.5)
    down(stage, LANTERN, 880, 240, 0)
    down(stage, 0xcb50b, 820, 620, 100)
    down(stage, 0x105858, 700, 760, 90)


def long_landing(stage):
    """No tower answered, so the captain put her down where there was room. Eighty-one got out. They waited for the other airline."""
    down(stage, 0xec913, 0, -250, 196, lean=(0, 5), sunk=.3)
    for n in range(5):                          # two furrows, as long as she took to stop, and what fell out on the way
        for wheel in (-300, 300):
            ahead = 1300 + 1040 * n
            down(stage, FURROW, 370 + 298 * n + wheel, ahead, 16, sunk=.3)
    for n in range(7):
        down(stage, (SUITCASE, CHAIR, BRIEFCASE, SUITCASE, 0x15857, CHAIR, SUITCASE)[n], 300 + 110 * n + 90 * (n % 3), 1150 + 420 * n, 47 * n, over=70 * (n % 2), sunk=.15)
    seats = 11
    for n in range(seats):                      # the circle: all of them look at the fire, one place is empty
        if n != 4:
            a = math.tau * n / seats
            right, ahead = 1250 + 330 * math.sin(a), -900 + 330 * math.cos(a)
            down(stage, CHAIR if n % 3 else CHAIR_LOW, right, ahead, toward(right, ahead, 1250, -900))
    down(stage, CAMPFIRE, 1250, -900)
    stage.put(SMOKE, 1250, -900, 60, scale=.6)
    for n, (right, ahead, turn) in enumerate(((740, -1420, 30), (1250, -1620, 0), (1800, -1250, -60))):
        down(stage, (0x128f26, 0x1384b4, 0x128f26)[n], right, ahead, turn)
    for n in range(15):
        down(stage, 0x105855 + n % 6, -1450 + 130 * (n % 5), -1150 - 230 * (n // 5), 90, lean=(0, (-4, 3, 6, -2, 0)[n % 5]), sunk=.1)
    down(stage, TANK, 420, -1950, 80, scale=.8)
    down(stage, 0x12a9a8, 1750, -560, 0)
    stage.put(LAMP, 180, -520, 260)
    down(stage, STASH, 820, -560, 30)


def doomed_street(stage):
    """One street, three houses, one family in each. They wanted to know how far away one had to live."""
    down(stage, 0x60155b8, -260, -1080, 90, sunk=.35)
    down(stage, 0x41384, -60, -1180, 40, scale=.9, sunk=.35)
    down(stage, 0x41384, -330, -880, 200, scale=.6, sunk=.4)
    down(stage, 0x177483, -150, 0, 90, sunk=.06)
    down(stage, 0xece6f, -150, 1080, 90, sunk=.04)
    for n, ahead in enumerate((-1080, 0, 1080)):
        down(stage, 0x22609, 760, ahead + 420, 0, lean=(0, (38, 14, 0)[n]), sunk=.1)
        down(stage, (CAR2, CAR, SMALL)[n], 420, ahead - 420, 92, over=(176, 0, 0)[n], sunk=.08)
        for m in range(3):
            fell = n == 0 or n == 1 and m
            right, where = 480 + 34 * m, ahead + 60 + 72 * m
            down(stage, DUMMIES[(n + 2 * m) % 5], right, where, 90 + 9 * m, scale=1 if m < 2 else .68, lean=fallen(stage.turn + 10, 88) if fell else (0, 0))
    down(stage, FLOODLIGHT, 900, 1450, 200)
    down(stage, FLOODLIGHT, 900, -350, 200)
    down(stage, STASH, 330, 1000, 90)


def observers(stage):
    """Dark glasses were handed out at the gate. When it came, everybody stood up to see better."""
    for line in range(3):
        for n in range(4):
            right, ahead = -390 + 250 * n, 190 * line
            down(stage, BENCH, right, ahead, 90)
            if (line, n) not in ((0, 3), (1, 0), (2, 2)):
                standing(stage, (MAN, RAGS, WOMAN)[(line + n) % 3], right + 30, ahead - 62, 180)
    down(stage, 0x6e902, -620, -120, 90)
    down(stage, 0x6e902, 560, -120, 90)
    down(stage, 0x11a703, 480, 250, 0)
    down(stage, 0x2f7b3, 520, 330, 90)
    down(stage, 0x100790ee, 0, -210, 0)
    down(stage, BUS, -80, 720, 88)
    down(stage, FOOD, 560, 430, 90)


def dinosaur(stage):
    """He was sold to a motel in Novac with his brother. The low-loader gave out in the gap. His new owner lives behind the teeth."""
    down(stage, 0x8d79c, 0, 0, 90, sunk=.12)
    down(stage, FLATBED, 620, 640, 20, sunk=.1)
    down(stage, LORRY, 560, 1250, 8)
    stage.put(LAMP, 330, 0, 1290)
    down(stage, 0xf20dc, 20, 470, 180, lean=fallen(stage.turn + 180, 14))
    down(stage, CAMPFIRE, 300, -560)
    down(stage, CHAIR, 400, -610, 300)
    down(stage, MATTRESS, 130, -690, 20)
    down(stage, 0x105858, -330, -620, 90)
    down(stage, 0x105859, -430, -620, 90)
    down(stage, STASH, 180, -470, 40)


def bus_ring(stage):
    """A school outing of seven buses. The children are grown now, and the ring has kept every wind and every raider out."""
    places = 8
    for n in range(1, places):
        a = math.tau * n / places + math.pi / 2
        down(stage, BUS, 1260 * math.sin(a), 1260 * math.cos(a), math.degrees(a) + 90, sunk=.1)
    for n in range(4):
        a = math.tau * n / 4 + .5
        right, ahead = 640 * math.sin(a), 640 * math.cos(a)
        down(stage, 0xe8688, right, ahead, toward(right, ahead, 0, 0), scale=.8)
    down(stage, CAMPFIRE, 0, 0, scale=1.3)
    stage.put(SMOKE, 0, 0, 80)
    for n in range(6):
        a = math.tau * n / 6
        down(stage, CHAIR, 190 * math.sin(a), 190 * math.cos(a), math.degrees(a) + 180)
    for line in range(4):
        row(stage, 0xea07f, 6, (-420, 1750 + 190 * line), (190, 0), 30 * line, sunk=.06)
    down(stage, TANK, -950, 1950, 90)
    down(stage, 0x6e902, 150, 190, 0)
    down(stage, 0x12a9a8, 180, 60, 0)
    down(stage, STASH, -250, 130, 60)


def mirrors(stage):
    """Nine hundred mirrors were turned on the tower. Somebody has turned the best row of them on a bathtub."""
    size = .45
    down(stage, 0xda71d, -900, 0, 90, scale=size, sunk=.02)
    for ring, count in ((1500, 5), (2050, 7), (2600, 9)):
        for n in range(count):
            a = math.radians(90 + (n - (count - 1) / 2) * 1500 / ring * 57 * .62)
            right, ahead = -900 + ring * math.sin(a), ring * math.cos(a)
            broken = (n * 7 + count) % 5 == 0
            down(stage, (0x9a203, 0x9a205, 0x9a207)[n % 3] if broken else 0xe28ad, right, ahead, toward(right, ahead, -900, 0), sunk=.04)
    bath = 2150, -1750
    for n in range(3):
        a = math.radians(-50 + 50 * n)
        right, ahead = bath[0] + 520 * math.sin(a), bath[1] + 520 * math.cos(a)
        down(stage, 0xe28ad, right, ahead, toward(right, ahead, *bath), scale=.7)
    down(stage, BATH, *bath, 20)
    down(stage, CHAIR, bath[0] + 130, bath[1] - 60, 300)
    down(stage, 0x11a703, bath[0] + 180, bath[1] - 150, 0)
    down(stage, 0x921a1, bath[0] - 150, bath[1] - 60, 40)
    down(stage, TRAILER, bath[0] + 120, bath[1] - 560, 95)
    stage.put(LAMP, bath[0] + 130, bath[1] - 340, 160)
    down(stage, STASH, bath[0] - 90, bath[1] - 220, 10)


def drowned_motel(stage):
    """The sand took the ground floor in one winter. Rooms 201 to 210 are still to let, and one now walks in over the rail."""
    stage.put(0xcb163, 0, 0, -300, 90)
    stage.put(0x17b7a2, 0, 0, -300, 90)
    down(stage, 0xfa2e2, -1000, -900, 80, lean=(0, 7), sunk=.25)
    stage.put(LAMP, -1030, -840, 300)
    for right, ahead, turn in ((820, 220, 80), (870, 560, 96)):
        down(stage, CAR, right, ahead, turn, sunk=.75)
    down(stage, SMALL, 1050, -350, 30)
    down(stage, CHAIR, 480, -60, 90)
    down(stage, GENERATOR, -900, -1000, 40)
    down(stage, 0xf20dc, -1060, -760, 170, lean=fallen(stage.turn + 190, 12))
    down(stage, STASH, 560, 160, 90)


SPOTS = (
    Spot('The sign yard', sign_yard, 58, -3200, 2400, 'level'),
    Spot('The only rock', only_rock, 52, -1900, 1050),
    Spot('The telephone', telephone, 41, 1500, 800, 'level'),
    Spot('The long landing', long_landing, 34.5, -3600, 2400, 'level'),
    Spot('The observers', observers, 21, -1550, 900, 'level', 60),
    Spot('The doomed street', doomed_street, 16, -2500, 1750, 'level'),
    Spot('The dinosaur', dinosaur, -17, -1680, 1050, 'level'),
    Spot('The ring of buses', bus_ring, -40, -4900, 2400, 'level', -170),
    Spot('The mirrors', mirrors, -67, -4900, 3300, 'level'),
    Spot('The drowned motel', drowned_motel, -72, 2900, 1900, 'level'),
)
