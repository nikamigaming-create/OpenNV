"""What is open below is never tipped over, and a soft edge is told to the game where it looks for it."""
import struct
import unittest
from unittest import mock

import numpy as np

from worlds.classic import nif
from worlds.crosscountry import strewn


def pyramid(closed):
    """Four sides over a square foot, with or without the foot."""
    a, b, c, d, top = np.array([(0, 0, 0), (9, 0, 0), (9, 9, 0), (0, 9, 0), (4.5, 4.5, 6)], float)
    sides = [(a, b, top), (b, c, top), (c, d, top), (d, a, top)]
    return np.array(sides + [(a, c, b), (a, d, c)] * closed).reshape(-1, 3)


class Heaps(unittest.TestCase):
    def test_only_what_is_open_below_is_a_heap(self):
        strewn.heap.cache_clear()
        with mock.patch.object(strewn, 'models', lambda: {1: True, 2: False}), mock.patch.object(strewn, 'solid_corners', pyramid):
            self.assertEqual((strewn.heap(1), strewn.heap(2)), (False, True))
        strewn.heap.cache_clear()


class SoftEdges(unittest.TestCase):
    def flags(self, **look):
        points = np.array([(0, 0, 0), (9, 0, 0), (0, 9, 0)], 'f4')
        mesh = nif.Mesh(nif.Skin('textures\\a.dds', 'textures\\a_n.dds', **look), points, np.tile((0, 0, 1.), (3, 1)).astype('f4'), points[:, :2], np.ones((3, 4), 'f4'),
                        np.array([(0, 1, 2)], 'i4'))
        row, = (row for kind, row in nif.blocks_of(nif.static('One', [mesh]))[0] if kind == 'BSShaderPPLightingProperty')
        return struct.unpack_from('<II', row, 18)

    def test_a_blended_thing_does_not_fade_by_its_corners_either(self):
        """The game draws such a shape whole or not at all, so the mark for it stays away."""
        first, second = self.flags(blend=True)
        self.assertEqual((first & 8, second & 8, second & 0x20), (0, 0, 0x20))

    def test_a_solid_thing_does_not_fade_by_its_corners(self):
        first, second = self.flags()
        self.assertEqual((first & 8, second & 8), (0, 0))


if __name__ == '__main__':
    unittest.main()
