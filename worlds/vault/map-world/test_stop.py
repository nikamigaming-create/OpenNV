"""Check the terrain on the actual vertex grid, including both road exits."""
import unittest

import numpy as np
import stop


class StopGround(unittest.TestCase):
    def test_continuous_steep_ridge(self):
        axis = np.arange(-stop.HALF, stop.HALF + 1, stop.STEP)
        x, y = np.meshgrid(axis, axis)
        radius = np.maximum(abs(x), abs(y))
        z = stop.height(x, y)
        for dx, dy in ((0, 1), (1, 0), (1, 1), (1, -1)):
            other = np.roll(radius, (dx, dy), (0, 1))
            crossing = (radius == 6656) & (other == 6784)
            rise = np.roll(z, (dx, dy), (0, 1)) - z
            self.assertGreater(rise[crossing].min(), stop.STEP * np.hypot(dx, dy))

    def test_highway_and_yard(self):
        for y in (-5600, -3000, 0, 3000, 5600):
            self.assertEqual(stop.height(stop.ROAD_X, y), -4)
        self.assertEqual(stop.height(520, -430), -4)
        self.assertEqual(stop.height(690, 1720), -4)


if __name__ == '__main__':
    unittest.main()
