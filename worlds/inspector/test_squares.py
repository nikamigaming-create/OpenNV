"""Map addresses and the checks required for a finished square."""
import unittest

import numpy as np

from squares import Grid


class Squares(unittest.TestCase):
    def test_depth_two_bijection_and_coverage(self):
        grid = Grid((-4096, -8192), (4096, 4096), 4096)
        self.assertEqual(grid.names(), ['A1', 'B1', 'B2', 'A2', 'A3', 'B3'])
        for root in grid.names():
            rows = list(grid.descend(root))
            self.assertEqual(len(rows), 91)
            self.assertEqual(len(set(k for k, _, _ in rows)), 91)
            low, high = grid.corners(root)
            for name, first, last in rows:
                self.assertEqual(grid.of((first + last) / 2, name.count('.')), name)
                self.assertTrue(np.all(first >= low - 1.e-8) and np.all(last <= high + 1.e-8))
            leaves = [(first, last) for name, first, last in rows if name.count('.') == 2]
            self.assertEqual(len(leaves), 81)
            self.assertAlmostEqual(sum(float(np.prod(b - a)) for a, b in leaves), 4096**2, places=5)
            self.assertEqual(len(set(tuple(a) for a, _ in leaves)), 81)

    def test_borders_and_high_columns(self):
        grid = Grid((-9, -9), (9 * 53, 9), 9)
        self.assertEqual(grid.name(25, 1), 'Z2')
        self.assertEqual(grid.name(26, 1), 'AA2')
        self.assertEqual(grid.of((9 * 52, 1)), 'BB2')
        self.assertEqual(grid.of((0, 0), 2), 'B2.a1.a1')
        self.assertEqual(grid.of((-6, -3), 2), 'A1.b3.a1')
        self.assertEqual(grid.of((-999, 999), 2), 'A2.a3.a3')
        self.assertEqual(grid.of((999, -999), 2), 'BB1.c1.c1')
        np.testing.assert_array_equal(grid.corners('B2.b1.c3'), ((5, 2), (6, 3)))

    def test_reject_bad_addresses_and_nonfinite_areas(self):
        grid = Grid((0, 0), (10, 10), 10)
        for name in ('', 'A0', 'a1', 'A01', 'A2', 'B1', 'A1.d2', 'A1.b2.a4', 'A1.a1.', 'A1/a2'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                grid.corners(name)
        with self.assertRaises(ValueError):
            list(grid.descend('A1', -1))
        with self.assertRaises(ValueError):
            grid.of((float('inf'), 2))
        for side in (float('nan'), -1, 0):
            with self.assertRaises(ValueError):
                Grid((0, 0), (2, 2), side)
        with self.assertRaises(ValueError):
            Grid((0, 0), (1, 0), 1)


if __name__ == '__main__':
    unittest.main()
