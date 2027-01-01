"""The hill over a tunnel has the soils of the land round it, mixed into one picture that lies as the land's own pictures do."""
import io
import unittest
from types import SimpleNamespace
from unittest import mock

import numpy as np
from PIL import Image

from worlds.crosscountry import lids
from worlds.crosscountry.tunnels import BEGINS, ENDS, WIDE

SIZE = 64, 128
ROWS, COLUMNS = (ENDS - BEGINS) // lids.STEP + 1, 2 * WIDE // lids.STEP + 1


def picture(pixels):
    out = io.BytesIO()
    Image.fromarray(np.asarray(pixels, 'u1')).save(out, 'PNG')
    return out.getvalue()


class Lids(unittest.TestCase):
    def mixed(self, shares, tiles, west=0, north=0):
        with mock.patch.object(lids, 'shelf', lambda: SimpleNamespace(read=lambda name: picture(tiles[name.rsplit('\\', 1)[1]]))):
            return np.asarray(lids.mixed(shares, west, north, SIZE, str)).astype(int)

    def test_one_soil_goes_over_into_the_other_without_an_edge(self):
        north = np.linspace(0, 1, ROWS)[:, None].repeat(COLUMNS, 1)             # the rows of the land run from south to north
        got = self.mixed({'red': north, 'blue': 1 - north}, {'red': np.full((8, 8, 3), (200, 0, 0)), 'blue': np.full((8, 8, 3), (0, 0, 200))})
        self.assertGreater(got[0, 0, 0], 195)                                   # a picture begins in the north
        self.assertGreater(got[-1, 0, 2], 195)
        self.assertLess(np.abs(np.diff(got, axis=0)).max(), 5)
        self.assertLess(np.abs(got.sum(2) - 200).max(), 3)                      # no place is darker than its soils

    def test_the_stones_lie_where_the_land_beside_it_has_them(self):
        tile = np.zeros((16, 16, 3))
        tile[:, :8] = 200                                                       # light in the first half of each repeat to the east
        even = np.ones((ROWS, COLUMNS))
        for west in (0, lids.REPEAT // 2):
            got = self.mixed({'soil': even}, {'soil': tile}, west=west)[40, :, 0] > 100
            place = (west + (np.arange(SIZE[0]) + .5) * 2 * WIDE / SIZE[0]) % lids.REPEAT
            clear = np.abs(place % (lids.REPEAT // 2) - lids.REPEAT // 4) < 60   # away from the edges, which a smaller picture softens
            np.testing.assert_array_equal(got[clear], place[clear] < lids.REPEAT // 2)


if __name__ == '__main__':
    unittest.main()
