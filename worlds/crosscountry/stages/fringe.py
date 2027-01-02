"""Capital Fringe: a hundred thousand people who all left at a quarter past eight.

West to east: a mall with its wall of carts, a street of houses that gets thinner toward the crater, a bus stop, the army's gun line and
the jam that it stopped, the graves that somebody dug for them, a ball field full of tents, a train over the road, the Monument, and the
city itself, which has been standing on the sky for the last half of the way.
"""
from . import Spot
from .footing import bones, down, loose

SMOKE, LAMP, LAMP_WIDE, GLOW = 0x71fed, 0x3bf5, 0x11e398, 0x10b186
CAR, CAR2, SMALL, LORRY, BUS = 0x225e8, 0x225fe, 0x25fdc, 0x17150c, 0x6014e79
ARMY, ARMY_HULK, GUN, STACKS = 0x17221b, 0xf237d, 0x10780f, (0x469d2, 0x469d4, 0x469d5, 0x469d6)
SANDBAGS, CORNER, JERSEY = 0x213f2, 0x213f4, 0x5f342
CART, CHAIR, MATTRESS, COUCH, BATH, PRAM = 0x96bc0, 0xf203b, 0x1f557, 0x35c52, 0x18ddb, 0x1c6f2
WHOLE, OPEN_ROOF, RUIN, RUIN_LOW, CHIMNEY = (0x6089662, 0x6089663, 0x6089664, 0x6089665), 0x609aa07, 0x15467, 0x1d402, 0x60155b8
TENT, LANTERN, OPEN_GRAVE, CROSS = 0x1384b4, 0x10b187, 0x10549f, 0x105855
SLABS = 0x800b7a2
STASH, FOOD = 0x13a6e9, 0x163406


def mall(stage):
    """Closing-down sale, everything must go. Everything did; then the people who stayed built their town wall out of the trolleys."""
    down(stage, 0x608b3f0, -900, 0, 90, sunk=.01)
    down(stage, 0x606f8d4, 1500, -1650, 90, sunk=.03)
    # The wall: two deep, three sides of a square before the doors, and one gate.
    for n in range(25):
        ahead = -1290 + 107 * n
        if n not in (12, 13):
            down(stage, CART, 1150, ahead, (-6, 4, 9)[n % 3], sunk=.05)
            stage.put(CART, 1156, ahead + 40, 84, (5, -8)[n % 2], roll=5)
    for side in (-1, 1):
        for n in range(8):
            down(stage, CART, 1060 - 112 * n, side * 1360, 90 + 7 * (n % 3), sunk=.05, over=0 if n % 4 else 90)
    down(stage, BUS, 1390, -250, 12, sunk=.03)
    down(stage, 0x3d5b0, 1230, 190)
    down(stage, 0x3d5b0, 1240, -40)
    stage.put(LAMP_WIDE, 700, 60, 260)
    for right, ahead, turn in ((620, 620, 70), (660, -560, 100), (250, 1000, 130)):
        down(stage, TENT, right, ahead, turn, sunk=.02)
    for right, ahead, turn in ((880, 130, 200), (930, 290, 250)):
        down(stage, CHAIR, right, ahead, turn)
    down(stage, 0x7c245, 830, 240, 15)
    stage.put(SMOKE, 830, 240, 80, scale=.6)
    down(stage, FOOD, 700, 250, 90)
    for right, ahead, turn in ((1950, 900, 90), (1930, 1250, 86), (1960, 1620, 97), (1560, 1300, 268), (1550, 1690, 274), (1960, -700, 90)):
        down(stage, (CAR, CAR2, SMALL)[ahead % 3], right, ahead, turn)
    for right, ahead in ((1750, 300), (2050, 120)):
        down(stage, CART, right, ahead, ahead, over=90)


def the_street(stage):
    """Juniper Court, five rooms and a garage each. The bomb fell across the road, so the far houses stand and the near ones are a plan."""
    down(stage, 0x60393ef, 0, 0, 0, sunk=.22)
    houses = ((WHOLE[0], -2450, 1250, 115), (WHOLE[1], -2600, 0, 90), (WHOLE[3], -2350, -1250, 60),
              (OPEN_ROOF, -1150, 2250, 170), (OPEN_ROOF, -1100, -2250, 10),
              (RUIN, 250, 2350, 180), (RUIN, 300, -2350, 0),
              (RUIN_LOW, 1550, 1800, 215), (RUIN_LOW, 1600, -1750, 325))
    for base, right, ahead, turn in houses:
        down(stage, base, right, ahead, turn, sunk=.06)
    # Nearest the bomb: a chimney, a bath, and where the walls were.
    for ahead, turn in ((-620, 80), (620, 96)):
        down(stage, CHIMNEY, 2500, ahead, turn, lean=(0, 7 if ahead > 0 else -3))
        down(stage, 0x1d4b0, 2420, ahead + 60, turn, sunk=.52)
        down(stage, BATH, 2330, ahead - 130, turn)
    for n in range(12):                         # what stood in the gardens points away from it
        right, ahead = (-1500, -400, 700, 1500, 2100, 2700)[n % 6], (1350 + 90 * (n % 6)) * (1 if n < 6 else -1)
        down(stage, 0x155a9, right, ahead, 270 + 9 * (n % 5), over=86, axis=(1, 0, 0), sunk=.03, slope=300)
    for right, ahead, turn, over in ((-1900, 760, 110, 0), (-1650, -950, 65, 0), (-500, 1700, 20, 88), (900, -1450, 150, 180), (1750, 900, 70, 172)):
        down(stage, CAR if over else CAR2, right, ahead, turn, over=over, sunk=.14 if over else .03)
    for right, ahead, piece in ((-1980, 330, 0x18dd9), (-1900, -160, 0x6025419), (-1750, 1150, 0x17f2d), (-1700, -560, 0x17f2d), (-420, -1750, 0x154cf)):
        down(stage, piece, right, ahead, 90)
    down(stage, STASH, -2150, 420, 90)
    stage.put(LAMP, -2250, -40, 220)            # number five is at home


def quarter_past(stage):
    """The 8:15 was late. They had walked over to the shelter that takes one person at a time, and they were still being polite about it."""
    down(stage, 0x60b9db9, -330, 130, 40, sunk=.02)
    down(stage, 0x14a8b, 60, -330, 90)
    down(stage, 0xf2030, 190, -330, 90)
    down(stage, 0x6019498, 200, 420, 270)
    for n in range(7):
        bones(stage, 310 + 14 * (n % 3), 330 - 92 * n, 70 + 41 * n, woman=n % 2)
    down(stage, PRAM, 400, 90, 200)
    loose(stage, 0x1f21f, 420, 160, 16, 60)
    down(stage, 0x17f2d, 260, -560, 90)
    down(stage, STASH, 20, 430, 90)
    stage.put(LAMP, 200, 420, 200)


def gun_line(stage):
    """Nobody was to leave the city. The guns still point at the people who tried."""
    for right, ahead, turn in ((-820, -60, 176), (-1420, 40, 184), (780, 0, 181)):
        down(stage, GUN, right, ahead, turn)
    for right in (-1620, -1310, -1000, 600, 910):
        down(stage, SANDBAGS, right, -470, 90, sunk=.05)
    for right, ahead, turn in ((-620, -430, 0), (640, -250, 90), (-640, 250, 90)):
        down(stage, CORNER, right, ahead, turn, sunk=.05)
    down(stage, 0xb9351, -700, -760, 0, sunk=.02)
    down(stage, 0xbe80b, 720, -760, 0, sunk=.06)
    down(stage, ARMY, -1250, 820, 75, sunk=.02)
    down(stage, ARMY, 800, 760, 110, sunk=.02)
    down(stage, 0xf214a, -2050, 560, 90, sunk=.02)
    for n in range(5):
        down(stage, 0x23a20 if n % 2 else JERSEY, -520 - 260 * n, -900, 90 + 4 * n, sunk=.05)
    for right, ahead, turn in ((-690, -230, 30), (-1180, -260, 110), (640, -230, 200)):
        bones(stage, right, ahead, turn)
    down(stage, CHAIR, -930, 260, 180)
    down(stage, STASH, -2050, 300, 180)


def the_jam(stage):
    """Everybody who owned a car. Years later one man with a loader cleared a lane through it, and this is as far as he got."""
    lanes = ((-705, 0), (-920, 7), (-1150, -5), (-1390, 11), (-1640, -14), (710, 5), (950, -9))
    kinds = (CAR, SMALL, CAR2, CAR, LORRY, CAR2, SMALL, CAR, CAR2, BUS, SMALL, CAR)
    for lane, (right, skew) in enumerate(lanes):
        ahead = -3100 + 130 * lane
        for n in range(13):
            kind = kinds[(n * 5 + lane * 3) % len(kinds)]
            long = {BUS: 900, LORRY: 640}.get(kind, 470)
            ahead += long / 2
            if kind == LORRY:
                down(stage, kind, right, ahead, 90 + skew / 2, slope=250)
            elif (n + lane) % 9:
                down(stage, kind, right, ahead, 180 + skew * (1 if n % 2 else -1), slope=200, sunk=.05)
            ahead += long / 2 + 40 + 23 * (n % 3)
            if ahead > 2900:
                break
    for n, (right, ahead) in enumerate(((-720, 3250), (-1000, 3300), (790, 3250), (-1900, 1200), (-1930, -900))):
        down(stage, STACKS[n % 4], right, ahead, 180 + 9 * n, sunk=.03)
    for right, ahead, piece in ((-500, 900, PRAM), (-1870, 300, COUCH), (-1950, 420, MATTRESS)):
        down(stage, piece, right, ahead, 40)
    down(stage, 0xe73b7, -640, -3500, 0, sunk=.02)
    bones(stage, -860, -3450, 120)


def the_graves(stage):
    """He buried every one that he took out of the cars. The last hole is his own, and he brought a chair."""
    for n in range(42):
        line, place = divmod(n, 7)
        down(stage, CROSS + (n * 3) % 6, 900 - 300 * line, -660 + 190 * place, 90, sunk=.1, lean=(0, (-4, 2, 5, -1, 0)[n % 5]))
    down(stage, OPEN_GRAVE, 850, 980, 90, scale=.75, sunk=.02)
    down(stage, CHAIR, 640, 1180, 120)
    bones(stage, 560, 1080, 100)
    down(stage, LANTERN, 720, 1210)
    stage.put(GLOW, 720, 1210, 40)
    down(stage, 0xe87c2, 560, 1260, 30)
    down(stage, 0x57ef4, -500, 1700, 170, sunk=.04)
    down(stage, STASH, -330, 920, 180)


def ball_field(stage):
    """District relief centre number nine. The score is still up to the third inning; after that they needed the grass."""
    down(stage, 0x606e8d1, -1750, 0, 90)
    down(stage, 0x60229ad, -1000, 3050, 20, sunk=.05)
    for right, ahead in ((-1450, 0), (-820, 630), (-190, 0), (-820, -630)):
        down(stage, 0x606e8d2, right, ahead, 45)
    for n in range(20):
        line, place = divmod(n, 5)
        if n not in (7, 12):
            down(stage, TENT, -900 + 700 * line, -1500 + 750 * place + 60 * (line % 2), 90 + (5, -4, 2, 9, -7)[n % 5], sunk=.02, lean=(0, 0) if n != 16 else (0, 38))
    for side in (-1, 1):
        for n in range(5):
            down(stage, 0x1d553, -900 + 530 * n, side * 2050, 0, sunk=.15)
    down(stage, 0xf214a, 2250, -900, 90, sunk=.02)
    down(stage, ARMY, 1750, 450, 20)
    down(stage, 0x105cbb, 1500, 1500, 90)
    for n in range(4):
        down(stage, CHAIR, -560 + 90 * n, -160 + 30 * n, 270 + 12 * n)
    loose(stage, 0x2b40e, -820, 40, 9)
    down(stage, 0x3d5b0, -380, 330)
    down(stage, FOOD, 2250, -420, 180)


def stopped_train(stage):
    """The 8:15, as it turns out. It stopped with the doors shut where the track does, and the families drove out to stand under it."""
    terrain = stage.terrain
    road, height = terrain.route(stage.y)
    beside = stage.x - road

    def over_road(base, right, lift, turn=0, **more):
        stage.put(base, right - beside, 0, lift, turn, level=height + 560, **more)

    # Two lengths of it meet over each of the two ways that the road may take here: there the pillars are furthest apart.
    for base, right in ((0x60a00fe, -5936), (0x60a00fe, -1851), (0x60a00ff, 1781)):
        over_road(base, right, 0, 90)
    # The next length, and the car that was on it, lie on the far side of the hole. Its middle belongs to those who live there.
    down(stage, 0x60a0100, 6735, 410, 74, over=78, slope=700, sunk=.15)
    down(stage, 0x60764bd, 5970, -790, 28, over=12, slope=700, sunk=.2)
    over_road(0x60764bb, 1850, 1100, 0)
    over_road(0x60764bd, -350, 1100, 0)
    over_road(0x60764bd, -2250, 1100, 0)
    for n in range(4):
        down(stage, 0x225fe if n % 2 else 0x25fdc, -2200 - 380 * n, 560 + 70 * n, 70 + 13 * n)
    stage.put(0x11e398, -900 - beside, 0, 1760, level=height)


def monument(stage):
    """It has a piece out of it and it is the tallest thing for two hundred miles."""
    down(stage, 0x601f546, 0, 0, 0, sunk=.01)
    for n in range(8):
        right, ahead = ((1250, 0), (900, 900), (0, 1250), (-900, 900), (-1250, 0), (-900, -900), (0, -1250), (900, -900))[n]
        down(stage, 0x6e902, right, ahead, 45 * n, lean=(0, 0) if n not in (2, 5) else (0, 24), sunk=.05)
    for right, ahead, size in ((1100, 1500, 1.3), (-700, 1700, 1.), (1700, -500, .8)):
        down(stage, SLABS, right, ahead, 50 * size, scale=size, sunk=.25)
    down(stage, ARMY_HULK, 1600, 650, 30)
    down(stage, CHAIR, 1500, 180, 270)
    down(stage, LANTERN, 1540, 240)
    stage.put(GLOW, 1540, 240, 40)
    down(stage, FOOD, 1420, 330, 90)


def skyline(stage, towers, rubble, fires):
    for base, right, ahead, turn, size, lean in towers:
        down(stage, base, right, ahead, turn, scale=size, sunk=.02, lean=(0, lean))
    for right, ahead, size in rubble:
        down(stage, SLABS, right, ahead, 60 * size, scale=size, sunk=.2)
    for right, ahead, lift in fires:
        stage.put(SMOKE, right, ahead, lift, scale=4)


def downtown(stage):
    """What is left of it. It has been on the sky since the mall, and it does not get any friendlier."""
    skyline(stage,
            ((0x800a47c, -1500, -3300, 20, .95, 4), (0x800a484, 1300, -3500, 100, .9, 0), (0x800a492, -3300, -1900, 75, .85, 0),
             (0x4004627, 2200, -1500, 15, 1.2, 0), (0x604baeb, -800, -700, 200, 1.5, 0), (0x400363b, 2700, 900, 95, 1.2, 0),
             (0x400363a, -2700, 800, 180, 1.2, 0), (0x4003636, 300, 1700, 40, 1.1, 0), (0x400363d, -1300, 2900, 90, 1., 0)),
            ((-300, 3700, 1.5), (1900, 2900, 1.2), (-2900, 2700, 1.7), (900, 500, 1.4)),
            ((-800, -700, 1500), (2700, 900, 1900), (-1500, -3300, 4200)))


def capitol_hill(stage):
    """The dome, or the half of it that everybody knows, with the offices that came down round it."""
    skyline(stage,
            ((0x60230a6, 600, 0, 90, 1.1, 0), (0x800a484, -2600, -3300, 30, .8, 0), (0x4004627, -2900, 1700, 60, 1.1, 0),
             (0x400363b, -2800, -700, 10, 1.1, 0), (0x400363a, 2600, -3700, 100, 1.1, 0), (0x604baeb, -900, 3700, 90, 1.3, 7)),
            ((2900, 1300, 1.4), (2700, -1500, 1.7), (1300, 4300, 1.2)),
            ((600, 0, 2600), (-2600, -3300, 5200)))


SPOTS = (
    Spot('The mall', mall, 39, -3400, 2400, 'level'),
    Spot('Juniper Court', the_street, 20, -4450, 3400, 'level'),
    Spot('A quarter past eight', quarter_past, 3, -1250, 560, 'level', 10),
    Spot('The gun line', gun_line, -21.5, 0),
    Spot('The jam', the_jam, -28, 0),
    Spot('The graves', the_graves, -28.5, -4200, 1700, 'level', 40),
    Spot('The ball field', ball_field, -45, 4800, 2600, 'level', -60),
    Spot('The 8:15', stopped_train, -55, 0),
    Spot('The Monument', monument, -67, -5600, 2000, 'mound', 380),
    Spot('Downtown', downtown, -78, 15800, 4600, 'level'),
    Spot('Capitol Hill', capitol_hill, -79, -15200, 4600),
)
