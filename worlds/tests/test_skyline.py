"""What stands far away is the thing one finds on arrival, and no thing hides a road sign."""
import unittest
from types import SimpleNamespace
from unittest import mock

import numpy as np

from worlds.classic import far
from worlds.crosscountry import skyline
from worlds.crosscountry.world import Scene

SHACK, MUG = 0x100, 0x200


def box(size):
    """A flat square of two faces, as the far writer keeps a shape."""
    corners = np.array([(0, 0, 0), (size, 0, 0), (size, size, 0), (0, size, 0)], dtype=float)
    return corners, np.array([(0, 1, 2), (0, 2, 3)]), np.ones((2, 3))


class Skyline(unittest.TestCase):
    def cooked(self, distant):
        """The rows that reach the writer, for a stretch with these things in it."""
        with mock.patch.object(skyline, 'models', lambda wanted: {base: str(base) for base in wanted}), \
                mock.patch.object(far, 'stock', lambda names: {str(SHACK): box(400), str(MUG): box(10)}), \
                mock.patch.object(far, 'write', return_value=(1, 2, 2, 0)) as write:
            skyline.cook(SimpleNamespace(r=SimpleNamespace(key='FCWR1'), distant=distant))
        return write.call_args.args[2]

    def test_a_far_thing_stands_as_the_near_one_does(self):
        (_, x, y, z, turn, scale), = self.cooked([(SHACK, 5, 6, 7, (30, 10, 20), 1.5)])
        self.assertEqual((x, y, z, scale), (5, 6, 7, 1.5))
        np.testing.assert_allclose(turn, skyline.turned(30, 10, 20))

    def test_small_things_are_left_out_unless_they_are_scaled_up(self):
        self.assertEqual(self.cooked([(MUG, 0, 0, 0, (0, 0, 0), 1)]), [])
        self.assertEqual(len(self.cooked([(MUG, 0, 0, 0, (0, 0, 0), 30)])), 1)

    def test_a_base_without_a_shape_is_left_out(self):
        self.assertEqual(self.cooked([(0x300, 0, 0, 0, (0, 0, 0), 1)]), [])

    def test_thinning_keeps_the_largest_faces(self):
        corners = np.array([(0, 0, 0), (1, 0, 0), (0, 1, 0), (9, 0, 0), (0, 9, 0)], dtype=float)
        faces = np.array([(0, 1, 2), (0, 3, 4)])
        np.testing.assert_array_equal(far.largest(corners, faces, 1), [1])
        np.testing.assert_array_equal(far.largest(corners, faces, 2), [0, 1])


class Signs(unittest.TestCase):
    def test_nothing_may_stand_close_to_a_sign(self):
        place = SimpleNamespace(signs=[(0, 0), (5000, 0)])
        self.assertFalse(Scene.legible(place, 5200, 0))
        self.assertTrue(Scene.legible(place, 5400, 0))
        self.assertFalse(Scene.legible(place, 5400, 0, 480))


if __name__ == '__main__':
    unittest.main()
