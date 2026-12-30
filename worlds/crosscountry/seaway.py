"""The Atlantic leg of the through road. South is still negative Y.

A tidal inlet begins just below the Capital road end. The shipping channel
cuts between a mainland shelf and broken barrier islands. The same profile
feeds collision, the horizon, the buoys and the helm.
"""
from dataclasses import dataclass
import numpy as np

from .atlas import CELL, GAP, REGIONS, Surface
from .coastworks import RECIPES
from .landforms import fade

SEA = -260
ROWS = 152
CHANNEL = 900
BEAM = 85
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


def stations(north):
    return tuple((label, north - row * CELL) for label, row, _ in WAYPOINTS)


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
        keys = fade((d / CELL - 121) / 14)
        cut = -3100 - 550 * shoal - 1950 * (.5 + .5 * np.cos(d / 13480))
        shelf = fade((cut - off + 600) / 1900)
        shelter = .5 + .5 * np.cos(d / 3960 - .3)
        dune = np.exp(-((off - 4340 - 780 * shoal) / 1700) ** 2)
        hills = (2 + np.cos(d / 1374 + x / 1659) + np.sin(d / 2220 - x / 1431)) * 120
        bottom = SEA - 525 - 90 * np.cos(d / 970) + 50 * np.sin(x / 310)
        dry = SEA + 120 + hills - keys * (hills + 465 * shelter)
        h = bottom + shelf * (dry - bottom)
        h += dune * (290 + 642 * shelter - 140 * keys)
        # The waterline and its clear width are a navigation contract.
        h = np.minimum(h, SEA - 172 + 3 * np.maximum(0, np.abs(off) - 1300))
        end = np.minimum(d, LENGTH - d)
        blend = fade((end - 128) / 3900)
        joint = -4 + .09 * np.maximum(0, np.abs(x) - 512)
        self.heights = np.rint((joint + (h - joint) * blend) / 8).astype('i2')
        self.normals = Surface.make_normals(self)
        sand = np.clip(1 - np.abs(h - SEA) / 370, 0, 1)
        self.dirt = .82 * sand
        self.asphalt = np.zeros_like(h)
        self.hills = np.clip((h - SEA - 60) / 340, 0, .9)
        self.grass = shelf * (1 - sand) * .62
        tint = np.clip(165 + 30 * np.sin(x / 1039 + d / 1146) + sand * 50, 125, 245)
        self.color = np.rint((183 + (tint - 183) * blend)[:, :, None] *
                             np.stack((1 - .04 * blend, 1 + .05 * blend, 1 - .11 * blend), axis=-1)).astype('u1')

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
            ('SouthPier', 8, -.19, -2320, 28, 1.3),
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
            if abs(offset) - reach * 1.202 <= CHANNEL + BEAM:
                raise ValueError(f'{name} obstructs the shipping lane at {WAYPOINTS[index][0]}')
            if abs(x) + reach >= self.width * CELL or not reach < distance < LENGTH - reach:
                raise ValueError(f'{name} outside the surveyed coast')
            yield objects[name], x, y, SEA, angle, scale
