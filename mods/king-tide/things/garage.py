"""The hotel's garage: the first two hundred metres of its own road under the bay, closed by a door that has held. The lift from the night
desk comes out in the south wall. West of it lies the speed shop, east of it the road climbs to the door.

Units of the game, because the tunnel is its own and comes in lengths of 1024. x is east, y is north, the gutters of the road lie at 0. The
middle of the road is a slab, one step high. North of it is the lane that stays free: the car leaves by it.
"""
import math

LENGTH, CLIMB = 1022, math.radians(8)                         # the lengths overlap by a hair, or the dark shows between them
WEST, FOOT = -2030, 1022                                      # the back wall, and where the road begins to climb
DOOR = 2950                                                   # the face of the big door
SLAB, WALL = 16, 878                                          # a step, and how far north and south the tiles are
WATER = 5                                                     # it stands in the gutters and nowhere else
HALF_DOOR = 80                                                # from the middle of the lift's door to its sill


def road(x):
    """How high the gutters lie."""
    return max(x - FOOT, 0) * math.tan(CLIMB)


LIFT, ARRIVAL = (512, -WALL - 1, SLAB + HALF_DOOR), (512, -770, SLAB + 4)
CAR, NOSE_EAST = (-700, 490, 12), 0                           # the model of the car looks east by itself
VALET, VALET_LOOKS = (-395, 165, SLAB + 2), 125
BOARD = (-1010, 70)
PLAN = (BOARD[0] - 2.4, BOARD[1] + 24, SLAB + 104)            # the sheet with the work planned, pinned to the cork
PLAN_TURN, PLAN_SIZE = (0, -90, 270), 1.4


# Things of the game that only wear a model, because their records belong to a part of it that is not our master.
WORN = 'Tunnel', 'TunnelNiche', 'TunnelDoor', 'StrippedCar', 'PlanBoard'


def climbing(n, length):
    """One length of the road on the way up."""
    along = (n + .5) * LENGTH
    return length, (FOOT + along * math.cos(CLIMB), 0, along * math.sin(CLIMB)), (0, math.degrees(CLIMB), 0)


def shell():
    """(name, place, turn, size) of the tunnel, its two ends and the door."""
    top = road(DOOR)
    return [('Tunnel', (512 - 2 * LENGTH, 0, 0), 0), ('TunnelNiche', (512 - LENGTH, 0, 0), 0), ('TunnelDoor', (512, 0, 0), 0), climbing(0, 'Tunnel'), climbing(1, 'TunnelNiche'),
            ('end wall', (WEST, 0, 360), 180, 1.2), ('end wall', (DOOR + 10, 0, top + 360), 0, 1.2), ('great door', (DOOR + 1295 * 1.2, 0, top), 90, 1.2)]


def parked():
    """Whoever came down here in October 2077 and never asked for the car again. The water has moved some of them."""
    return [('farm truck', (-40, -150, SLAB + 49), 318), ('old sedan', (-420, -520, 62), 176), ('blue sedan', (1750, -560, road(1750) + 64), (0, 8, 4)), ('golf cart', (890, -640, 4), 105),
            ('black car', (-1420, -560, 4), 9)]


def shop():
    """Left as it was on the last evening: one car on the lift, one engine on the bench, every tool where a hand put it down."""
    return [('lift', (-1540, -10, SLAB + 81), 0), ('StrippedCar', (-1484, -10, SLAB + 81 + 9 + 57), 0),
            ('lathe', (WEST + 50, 560, SLAB - 6), 90), ('drill press', (WEST + 75, 250, SLAB), 90), ('grinder', (WEST + 40, 70, SLAB), 90), ('metal shelf', (WEST + 26, -130, SLAB), 0), ('bent shelf', (WEST + 28, -245, SLAB), 0),
            ('tool locker', (WEST + 30, -390, 6), 90), ('tyre pile', (WEST + 130, -690, 64), 20), ('tyre stack', (-1240, -215, SLAB), 0), ('wheel', (-1262, -150, SLAB + 22), 40),
            ('bench', (-1180, 215, SLAB), 4), ('engine', (-1180, 215, SLAB + 47 + 28), 84), ('tool cart', (-960, 235, SLAB), 12), ('PlanBoard', (*BOARD, SLAB + 106), 270),
            ('notices', (WEST + 2, -10, 190), 270), ('oil drum', (-1330, 800, SLAB), 0), ('oil drum', (-1268, 826, SLAB), 130), ('red drum', (-1700, 815, SLAB), 40)]


def way_out():
    """What a guest passes on the way to the door."""
    return [('open gate', (FOOT - 30, 205, SLAB), 180), ('ticket machine', (FOOT - 230, 240, SLAB), 90), ('exit sign', (512, -WALL + 1, 262), 270), ('dividers', (2420, -520, road(2420) + 50), (0, 8, 78))]


# (place, way it looks, whether it flickers) of the cage lamps on the walls. The electrician's two lamps stand with the car.
WARM, TIRED, WHITE = (255, 190, 116), (255, 150, 84), (255, 232, 196)
CAGE_LAMPS = (((-1290, WALL - 8, 300), 0, False), ((-1800, -WALL + 8, 300), 180, True), ((-230, -WALL + 8, 300), 180, True), ((760, -WALL + 8, 300), 180, False),
              ((800, WALL - 8, 300), 0, False), ((1900, -WALL + 8, road(1900) + 300), 180, True), ((DOOR - 8, 700, road(DOOR) + 300), 90, False), ((DOOR - 8, -700, road(DOOR) + 300), 90, False),
              ((WEST + 8, 400, 300), 270, False))
STAND_LAMPS = (((-930, 695, 10), 120), ((-430, 255, SLAB), 300))
SHOWN = ((-880, 640, 190), (-480, 300, 200))                  # where their light comes from
SHOWN_REACH, OFF_THE_WALL = 620, 45


def lamps():
    return [('cage lamp', at, way) for at, way, _ in CAGE_LAMPS] + [('work lamp', at, way) for at, way in STAND_LAMPS]


def cage_lights():
    """Where the light of every cage lamp comes from, a little off the wall, and whether it flickers."""
    for (x, y, z), way, flickers in CAGE_LAMPS: yield (x - OFF_THE_WALL * math.sin(math.radians(way)), y - OFF_THE_WALL * math.cos(math.radians(way)), z + 40), flickers


def under_the_climb():
    """A plain sheet of concrete a hand below the road. The slab has cracks right through, and further down the water fills them."""
    return [('end wall', (FOOT + LENGTH * math.cos(CLIMB), 0, LENGTH * math.sin(CLIMB) - 9), (0, math.degrees(CLIMB) - 90, 0), 3.3)]


def stains():
    """Where the bay has found a way in and been stopped again."""
    return [('water stain', (-900, WALL - 1, 270), 0, 2.), ('water stain', (330, -WALL + 1, 300), 180, 1.5), ('water stain', (1500, WALL - 1, road(1500) + 240), 0, 1.8), ('water stain', (-1650, -WALL + 1, 250), 180, 1.8)]


def rows():
    """Everything that stands still. The order gives the forms: add at the end."""
    return shell() + parked() + shop() + way_out() + lamps() + stains() + under_the_climb()


LEVEL = 10                                                    # between slab and gutter: whoever walks takes the kerb without noticing


def floors():
    """Where one can walk, for slopes(): west, south, east, north, and the height of the four corners. The south lane is full on the way up."""
    low, high, end = LEVEL, road(DOOR - 130) + LEVEL, DOOR - 130
    return [(WEST + 110, -860, FOOT, 860, *(low,) * 4)] + [(FOOT, south, end, north, low, high, high, low) for south, north in ((-860, -740), (-270, 860))]


def holes():
    """What nobody walks through: (height of the floor, west, south, east, north)."""
    lanes = [(-720, -640, -120, -400), (-1660, -680, -1180, -440), (780, -740, 1000, -540), (-1000, 360, -420, 620), (WEST + 110, -860, WEST + 250, -500), (WEST + 110, 440, WEST + 160, 680)]
    slab = [(-1760, -230, -1200, 210), (-260, -270, 190, 80), (-1250, 150, -900, 270), (-1060, -20, -960, 150), (WEST + 110, -270, WEST + 150, 270), (FOOT - 80, 150, FOOT, 270), (-1360, 760, -1230, 860), (-1740, 780, -1660, 860)]
    return [(LEVEL, *hole) for hole in lanes + slab]


def everything(): return rows()
