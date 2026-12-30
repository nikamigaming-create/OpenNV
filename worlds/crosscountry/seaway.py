"""The Atlantic leg of the through road. South is still negative Y.

A tidal inlet begins just below the Capital road end. The shipping channel
cuts between a mainland shelf and broken barrier islands. The same profile
feeds collision, the horizon, the buoys and the helm.
"""
from dataclasses import dataclass
import numpy as np

from . import tidewoods
from .atlas import CELL, GAP, REGIONS, Surface, highway_joint
from .coastworks import RECIPES
from .landforms import fade

SEA = -260
ROWS = 152
CHANNEL = 900
BEAM = 85
# The shortest bow-to-quay gap must also cover the boat's full
# fore-and-aft extent at maximum steering lock.
END_CLEARANCE = 320
PIER = 2 * CELL
GANGWAY_X = 105
GANGWAY_START = -128
GANGWAY_END = PIER
GANGWAY_TOP = 14
GANGWAY_FOOT = SEA + 33
LENGTH = ROWS * CELL
WAYPOINTS = (
    ('Capital Pier', 2, 'Harbour lights'),
    ('Cape Hatteras', 24, 'Black shoals'),
    ('Carolina Banks', 44, 'Sound side'),
    ('Savannah Sound', 63, 'The salt works'),
    ('First Coast', 80, 'St Johns bar'),
    ('Cape Canaveral', 101, 'Range station'),
    ('Biscayne Bay', 125, 'The hotel lights'),
    ('Florida Keys', 144, 'End of the line'),
    ('Keys landing', 150, 'South pier'),
)


def remove_shoals(height):
    """Submerge isolated, nearly flush crests. Preserve every attached beach.

    LAND is stored in steps of eight. At our tide a dry vertex can be
    only four units above water. Viewed from the helm a whole island of
    those vertices becomes a flashing, one-pixel slash. Start at the
    higher dunes and keep even their lowest points of contact.
    """
    z = np.rint(height / 8).astype('i4') * 8
    dry = z > SEA
    land = z >= SEA + 24
    # Eight neighbours include both possible LAND triangle diagonals.
    while True:
        ring = np.pad(land, 1)
        sides = ring[:, :-2] | ring[:, 1:-1] | ring[:, 2:]
        more = dry & (sides[:-2] | sides[1:-1] | sides[2:])
        if np.array_equal(land, more):
            break
        land = more
    return np.where(dry & ~land, SEA - 32, height)


def stations(north):
    return tuple((label, north - row * CELL) for label, row, _ in WAYPOINTS)


def soundings(rows, sections):
    """Join the artist's survey points without kinks at a county line."""
    positions, heights = np.asarray(sections).T
    return heights[0] + sum((b - a) * fade((rows - low) / (high - low))
                            for low, high, a, b in zip(positions, positions[1:], heights, heights[1:]))


def channel(distance):
    return 1250 * np.sin(distance * (2 * np.pi / 81920)) + 550 * np.sin(distance * (2 * np.pi / 32768))


@dataclass
class Atlantic:
    north: int
    width: int

    def __post_init__(self):
        self.r = REGIONS[-1]
        self.x0 = -self.width * CELL
        self.y0 = self.north - LENGTH
        x = np.arange(self.x0 - GAP, -self.x0 + 2 * GAP, GAP)[None, :]
        d = self.north - np.arange(self.y0 - GAP, self.north + 2 * GAP, GAP)[:, None]
        off = x - channel(d)
        # The coast recedes over the broad sounds. South of Biscayne
        # the mainland breaks into a string of low coral islands.
        shoal = np.sin(d / 2217) + .43 * np.sin(d / 537) + .24 * np.cos(d / 303)
        rows = d / CELL
        keys = fade((rows - 121) / 14)
        # Sheltered capital inlet, the dark headlands, long open sounds,
        # winding Georgia marshes, steep river bank, Florida lagoons.
        cliffs = soundings(rows, ((0, .4), (6, 2.), (17, 2.8), (26, 1.35), (34, .24),
                                  (43, .57), (48, 1.), (54, .22), (69, .16), (76, 2.2),
                                  (83, 1.), (90, .38), (105, .09), (114, .7), (123, .2), (151, .04)))
        retreat = soundings(rows, ((0, 3100), (9, 2250), (21, 3500), (25, 5600),
                                   (36, 7150), (43, 3250), (48, 3940), (56, 2400),
                                   (63, 3560), (71, 2290), (77, 2810), (80, 4600),
                                   (87, 2500), (94, 5400), (103, 7250), (111, 3070),
                                   (116, 2200), (125, 4580), (133, 2400), (147, 3740), (152, 3820)))
        cut = -retreat - 475 * shoal - 357 * np.cos(d / 7810)
        shelf = fade((cut - off + 600) / 1900)
        shelter = .5 + .5 * np.cos(d / 3960 - .3)
        # One side opens onto the ocean. Broken dune chains lie across
        # it, double at the shoals and absent off the launch range.
        bar = soundings(rows, ((0, 1), (9, 1.37), (22, .65), (31, .48), (44, 1.45),
                               (55, .89), (66, 1.03), (75, 1.1), (90, .23), (102, .34),
                               (112, 1.02), (126, .68), (132, 1.13), (150, .89)))
        dune = np.exp(-((off - 4560 - 987 * shoal) / (1210 + 421 * bar)) ** 2)
        outer = np.exp(-((off - 7730 - 620 * np.sin(d / 3435)) / 1276) ** 2)
        hills = (2 + np.cos(d / 1374 + x / 1659) + np.sin(d / 2220 - x / 1431)) * 120
        bottom = SEA - 525 - 90 * np.cos(d / 970) + 50 * np.sin(x / 310)
        ledge = fade(((-off - retreat) + .32 * hills) / 1410)
        breaks = 42 * np.sin(x / 402 - d / 505) + 16 * np.sin(x / 139 + d / 320)
        dry = SEA + 78 + cliffs * (hills + ledge * 215 + breaks)
        dry -= keys * (333 * shelter - 63 * np.sin(x / 837 + d / 1296))
        h = bottom + shelf * (dry - bottom)
        h += dune * bar * (358 + 678 * shelter - 140 * keys)
        h += outer * (855 * (1 - shelter) + 137) * np.minimum(1, bar * 1.22)
        # The waterline and its clear width are a navigation contract.
        h = np.minimum(h, SEA - 172 + 3 * np.maximum(0, np.abs(off) - 1300))
        # The road abuts only the north end. At the final port carry
        # the seabed through the boundary instead of returning to asphalt.
        blend = fade((d - 128) / 3900)
        h += (bottom - h) * fade((d - LENGTH + CELL) / (CELL - 512))
        h = remove_shoals(h)
        joint = highway_joint(x)
        self.heights = np.rint((joint + (h - joint) * blend) / 8).astype('i2')
        self.normals = Surface.make_normals(self)
        sand = np.clip(1 - np.abs(h - SEA) / 370, 0, 1)
        self.dirt = .82 * sand
        self.asphalt = np.zeros_like(h)
        self.hills = np.clip((h - SEA - 60) / 340, 0, .9)
        marsh = fade((rows - 45) / 10) * (1 - fade((rows - 85) / 12))
        self.grass = shelf * ((1 - sand) * .57 + marsh * sand * .76)
        tint = np.clip(165 + 30 * np.sin(x / 1039 + d / 1146) + sand * 50, 125, 245)
        self.color = np.rint((183 + (tint - 183) * blend)[:, :, None] *
                             np.stack((1 - (.04 + .21 * marsh) * blend,
                                       1 + (.02 + .07 * keys) * blend,
                                       1 - (.11 + .24 * marsh - .14 * keys) * blend), axis=-1)
                             ).clip(0, 255).astype('u1')

    cell = Surface.cell
    ground = Surface.ground
    footing = Surface.footing

    def verify(self):
        # Check the actual quantised heights at both edges and the keel.
        for d in range(PIER, LENGTH - PIER + 1, GAP):
            for dx in (-CHANNEL - BEAM, 0, CHANNEL + BEAM):
                if self.ground(float(channel(d)) + dx, self.north - d) > SEA - 100:
                    raise ValueError(f'Shallow shipping lane {d}, {dx}')

    def places(self, objects):
        """Pair the leading markers and leave the steering envelope clear."""
        for n, d in enumerate(range(PIER, LENGTH - PIER + 1, CELL)):
            x, y = float(channel(d)), self.north - d
            for side, name in ((-1, 'GreenCan'), (1, 'RedNun')):
                if n == 0 and side == -1:
                    continue
                yield objects[name], x + side * 1210, y, SEA, (31 * n) % 360, 1
        for n, (label, row, _) in enumerate(WAYPOINTS):
            y = self.north - row * CELL
            x = float(channel(row * CELL))
            if n == len(WAYPOINTS) - 1:
                # The final boarding house is ahead of the bow. Keep the
                # turning basin between the end buoy and the front boards.
                for i in range(-2, 3):
                    yield objects['Pier'], x - 150 + i * 700, y - 1500, SEA, 0, 1
                yield objects[f'Chart{n}'], x - 150, y - 1440, SEA + 32, 180, 2.55
            else:
                yield objects[f'Chart{n}'], x - 1530, y - 110, SEA + 32, 180, 1.8
            yield objects['Pier'], x - 1530, y, SEA, 0, 1
            if n in (0, 4, 8):
                base = max(SEA, self.ground(x + 2950, y - 530) - 32)
                yield objects['Light'], x + 2950, y - 530, base, 20 * n, .72
            if n in (0, 3, 5, 8):
                for i in range(4):
                    yield objects['Pier'], x - 1530 - 700 * (i + 1), y, SEA, 0, 1
        yield (objects['Gangway'], GANGWAY_X, self.north - (GANGWAY_START + GANGWAY_END) / 2,
               (GANGWAY_TOP + GANGWAY_FOOT) / 2, 0, 1)
        yield from self.waterfront(objects)
        yield from tidewoods.stands(self, objects)

    def waterfront(self, objects):
        """Approach views, measured from the line of buoys at each port."""
        # station, rows north of berth, cross-channel offset, bearing, scale
        plans = [
            ('PortCrane', 0, -.75, -2930, 8, 1),
            ('PortCrane', 0, -1.44, -2950, 42, .85),
            ('BlackShoals', 1, -.35, 2300, -18, 1.35),
            ('Trawler', 1, 1.34, -2070, 43, .86),
            ('Trawler', 2, 1.68, 2130, 34, 1),
            ('Trawler', 2, 1.1, 2220, -21, .97),
            ('SouthPier', 2, -.43, -2130, 32, .94),
            ('SaltWorks', 3, .6, -2640, 28, 1),
            ('Trawler', 3, .33, 2180, 76, .8),
            ('Range', 5, -.42, 2580, -36, 1.21),
            ('SaltWorks', 5, -1.48, 2600, -27, .75),
            ('Biscayne', 6, -.51, -2980, 44, 1.14),
            ('Biscayne', 6, -1.48, -2870, 66, .84),
            ('Trawler', 6, 1.28, 2210, -53, .89),
            ('SouthPier', 8, -.55, -650, 0, 1.37),
            ('PortCrane', 8, -.61, 920, -63, .81),
            ('Trawler', 8, .61, 2300, 30, 1),
        ]
        for station, rows, side in ((4, 1.1, -1), (4, 1.1, 1), (7, .63, 1)):
            for span in range(3):
                plans.append(('Trestle', station, rows, side * (2550 + 1820 * span), 90, 1))
        for name, index, ahead, offset, angle, scale in plans:
            distance = (WAYPOINTS[index][1] - ahead) * CELL
            x = float(channel(distance)) + offset
            y = self.north - distance
            # The channel centre can shift laterally by at most 0.202 per
            # longitudinal unit. Bound every vertex, including long spars.
            reach = RECIPES[name]().radius * 70 * scale
            if distance > LENGTH - PIER:
                if distance - reach <= LENGTH - PIER + END_CLEARANCE:
                    raise ValueError(f'{name} obstructs the turning basin')
            elif abs(offset) - reach * 1.202 <= CHANNEL + BEAM:
                raise ValueError(f'{name} obstructs the shipping lane at {WAYPOINTS[index][0]}')
            if abs(x) + reach >= self.width * CELL or not reach < distance < LENGTH - reach:
                raise ValueError(f'{name} outside the surveyed coast')
            yield objects[name], x, y, SEA, angle, scale
