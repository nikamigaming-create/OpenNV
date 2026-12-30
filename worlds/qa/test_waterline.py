import unittest

import numpy as np

from .waterline import candidates, ridges, support
from .reel_lines import isolated


class BrokenLine(unittest.TestCase):
    def test_gaps_and_subpixel_rounding(self):
        for polarity in (1, -1):
            plane = np.full((220, 600), 100, dtype=np.uint8)
            x = np.arange(600)
            x = x[x % 32 < 12]
            y = np.rint(120 - x * .06).astype(int)
            plane[y, x] = 100 + polarity * 14
            score = support(ridges(plane), -.06, 120., 0, 600, sign=polarity)
            self.assertEqual(score['hits'], len(x))
            self.assertEqual(score['occupied'], 12)
            top = candidates(plane)[0]
            self.assertEqual(top['sign'], polarity)
            self.assertAlmostEqual(top['b'], 120, delta=2)
            self.assertAlmostEqual(top['m'], -.06, delta=.004)
            self.assertEqual(isolated(plane)[0]['sign'], polarity)

    def test_sparse_mark_near_a_bank_without_a_known_slope(self):
        plane = np.full((218, 738), 90, dtype=np.uint8)
        x = np.arange(738)
        plane[165:, 620:] = 58
        ticks = x[(x % 34 < 12) & (x < 701)]
        plane[np.rint(84 - ticks * .06).astype(int), ticks] += 15
        best = isolated(plane)[0]
        self.assertGreaterEqual(best['occupied'], 11)
        self.assertAlmostEqual(best['m'], -.06, delta=.003)
        self.assertEqual(best['background'], 0)
        # A regular screen-wide pattern is not an isolated seam.
        plane[1::2, :] = 71
        self.assertEqual(isolated(plane), [])

    def test_horizon_step_and_local_detail(self):
        plane = np.zeros((220, 600), np.uint8)
        plane[90:] = 156
        plane[124, 70:133] = 105
        self.assertEqual(candidates(plane), [])
        self.assertEqual(support(ridges(plane), 0, 90, 0, 600)['hits'], 0)
        self.assertEqual(support(ridges(plane, smooth_only=False), 0, 90, 0, 600)['hits'], 600)
        with self.assertRaises(ValueError):
            support(ridges(plane), -.5, 80, 0, 600)


if __name__ == '__main__':
    unittest.main()
