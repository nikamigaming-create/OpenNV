"""A takeoff strip beyond the western apron, in the existing road world.

The ordinary road, coast, timetable, saved vehicle slots and existing cell
identities keep their coordinates. Only the new end of the world is graded.
Near pavement, collision and long views all use the stock Andrews runway.
"""
from dataclasses import dataclass

import numpy as np

from .atlas import CELL, GAP, REGIONS, Surface, highway_joint
from .landforms import fade

FLAT = 0x1024D6
HANGAR = 0x0E2A8B
MODELS = frozenset((FLAT, HANGAR))
# Flat tile spans [-1536,1536] on each horizontal axis with the road
# surface at zero and 36 units of skirt. No overlapping pavement faces.
TILE = 3072
TILES = 8
RUN = TILE * TILES
MARGIN = CELL // 2
LENGTH = RUN + MARGIN * 2
HANGAR_HALF = 1792
SERVICE_X = -(TILE // 2 + HANGAR_HALF + 512)
SERVICE_Y = MARGIN + RUN - TILE * 2


@dataclass
class Airfield:
    south: int
    width: int

    def __post_init__(self):
        if self.south % CELL or LENGTH % CELL or self.width * CELL < abs(SERVICE_X) + HANGAR_HALF + GAP:
            raise ValueError('Airfield outside its grid')
        self.r = REGIONS[0]
        self.north = self.south + LENGTH
        self.x0 = -self.width * CELL
        self.y0 = self.south
        x = np.arange(self.x0 - GAP, -self.x0 + 2 * GAP, GAP)[None, :]
        d = np.arange(-GAP, LENGTH + 2 * GAP, GAP)[:, None]
        # Keep the road seam exact, including its border samples. The runway
        # and the service pad have full bearing on the same gravel bed.
        approach = fade((d - 256) / (MARGIN - 512))
        apron = np.maximum(np.abs(x - SERVICE_X) - HANGAR_HALF,
                           np.abs(d - SERVICE_Y) - HANGAR_HALF)
        apron = np.where((x > SERVICE_X) & (x < 0), np.abs(d - SERVICE_Y) - HANGAR_HALF, apron)
        edge = np.minimum(np.abs(x) - TILE / 2, apron)
        country = fade((edge - 384) / 6550)
        stone = 490 * np.sin(d / 2464 + x / 1964) + 320 * np.sin(x / 713 - d / 1842)
        stone += 135 * np.cos(x / 454 + d / 587)
        shoulder = fade((edge - GAP) / 1100)
        bed = -24 + 18 * shoulder + country * (1420 + stone)
        # At the south end, taper the taxiway to the existing road level.
        bed += 17 * (1 - fade((np.abs(x) - 250) / 450)) * (1 - fade((d - GAP) / (MARGIN - 512)))
        joint = highway_joint(x)
        self.heights = np.rint((joint + approach * (bed - joint)) / 8).astype('i2')
        self.normals = Surface.make_normals(self)
        self.dirt = approach * (1 - country) * (.56 + .11 * np.sin(x / 182 + d / 405))
        self.asphalt = approach * (1 - shoulder) * .48
        self.hills = approach * country * .81
        self.grass = approach * country * (.18 + .16 * np.cos(x / 370 + d / 661))
        tint = 183 + approach * (13 * np.cos(x / 407 + d / 379) - 17 * country)
        self.color = np.rint(tint[:, :, None] * (1 - approach[:, :, None] * (.01, .066, .14))).astype('u1')

    cell = Surface.cell
    ground = Surface.ground
    footing = Surface.footing

    @property
    def threshold(self):
        return (0, self.north - MARGIN - TILE // 2, 80)

    def places(self):
        for tile in range(TILES):
            # The symmetric pair of the native convex hull is on local X.
            yield FLAT, 0, self.south + MARGIN + TILE // 2 + tile * TILE, 0, 90, 1
        yield HANGAR, SERVICE_X, self.south + SERVICE_Y, 0, 90, 1
