import unittest

import numpy as np

import grass_calm


def ground():
    rough = np.random.default_rng(3).integers(60, 180, (40, 48), np.uint8)
    return np.kron(rough, np.ones((6, 6), np.uint8))


class Blink(unittest.TestCase):
    def test_a_still_picture_does_not_blink(self):
        one = ground()
        self.assertEqual(grass_calm.blink([one, one, one], True).max(), 0)

    def test_one_bright_moment_blinks(self):
        one, flash = ground(), ground()
        flash[100:110, 100:110] += 40
        seen = grass_calm.blink([one, flash, one], True)
        self.assertEqual((seen > grass_calm.VISIBLE).sum(), 100)

    def test_something_that_gets_brighter_and_stays_does_not(self):
        one = ground()
        self.assertEqual(grass_calm.blink([one, one + 20, one + 40], True).max(), 0)


if __name__ == '__main__':
    unittest.main()
