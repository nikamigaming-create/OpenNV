"""Every land that a player crosses goes on to the horizon. Without far ground only things stand out there, in haze."""
import struct
import unittest

import numpy as np

from worlds.crosscountry import horizon, skies
from worlds.crosscountry.atlas import REGIONS, Surface
from worlds.crosscountry.records import sources


class FarGround(unittest.TestCase):
    def test_every_stretch_reaches_the_horizon(self):
        if not horizon.DATA.is_dir():
            self.skipTest('The Long Haul is not built on this computer')
        for region in REGIONS:
            _, largest, _, west, south, east, north, _ = struct.unpack('<3I4hI', horizon.settings(region).read_bytes())
            self.assertEqual(largest, 16)
            missing = [path.name for y in range(south, north + 1, largest) for x in range(west, east + 1, largest)
                       for path in horizon.filenames(region, largest, x, y) if not path.is_file()]
            self.assertEqual(missing, [])

    def test_no_tile_lacks_a_brother(self):
        """Where one of four is missing, the game draws the coarse tile above them as well, and it comes through the near ground."""
        have = set(horizon.tiles(REGIONS[0]))
        for level, x, y in have:
            if level < 16:
                corner = (x // (2 * level) * 2 * level, y // (2 * level) * 2 * level)
                family = {(level, corner[0] + i * level, corner[1] + j * level) for i in (0, 1) for j in (0, 1)}
                self.assertLessEqual(family, have)
                self.assertIn((2 * level, *corner), have)

    def test_the_far_ground_stays_under_the_real_ground(self):
        for region in (REGIONS[1], REGIONS[3]):
            t = Surface(region)
            pitch = 4 * horizon.CELL / horizon.NEAR
            x, y = np.meshgrid(np.arange(-40, 41) * pitch, np.arange(-200, 201) * pitch)
            low = horizon.under(t, x, y, pitch)
            between = [(low[:, 1:] + low[:, :-1]) / 2 - horizon.heights(t, x[:, :-1] + pitch / 2, y[:, :-1])[0],
                       (low[1:] + low[:-1]) / 2 - horizon.heights(t, x[:-1], y[:-1] + pitch / 2)[0]]
            for one, other in ((low[1:, 1:], low[:-1, :-1]), (low[1:, :-1], low[:-1, 1:])):
                between.append((one + other) / 2 - horizon.heights(t, x[:-1, :-1] + pitch / 2, y[:-1, :-1] + pitch / 2)[0])
            self.assertLess(max(over.max() for over in between), 0)
            self.assertLess(np.median(horizon.heights(t, x, y)[0] - low), 60)


class Skies(unittest.TestCase):
    def test_no_day_is_black(self):
        """Each of the four weathers of a stretch has light at noon, on the ground and in the sky."""
        weathers, _ = skies.definitions(sources())
        at = found = 0
        while at < len(weathers):
            size = struct.unpack_from('<I', weathers, at + 4)[0]
            data, k = weathers[at + 24:at + 24 + size], 0
            at += 24 + size
            while k < len(data):
                name, length = bytes(data[k:k + 4]), struct.unpack_from('<H', data, k + 4)[0]
                if name == b'NAM0':
                    table = data[k + 6:k + 6 + length]
                    rows = (0, skies.AMBIENT, skies.SUNLIGHT, skies.LOWER)
                    darkest = min(max(table[row * 24 + time * 4:row * 24 + time * 4 + 3]) for row in rows for time in (1, 4))          # by day, and at noon
                    self.assertGreater(darkest, 60)
                    found += 1
                k += 6 + length
        self.assertEqual(found, 4 * len(REGIONS))


if __name__ == '__main__':
    unittest.main()
