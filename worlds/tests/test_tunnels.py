"""The trench that a tunnel stands in, and the mountain over it."""
import types
import unittest

import numpy as np

from worlds.crosscountry import passes, tunnels

ROADS = types.SimpleNamespace(mouths=84992, lane=11264)
LEVEL = 100                                     # the ground under the road, in steps of 8 units


class Trench(unittest.TestCase):
    def setUp(self):
        self.x = np.arange(-2048, 2049, 128.)
        self.y = ROADS.mouths + np.arange(1024, 9217, 128.)[:, None]
        back, side = tunnels.beside(ROADS, self.x, self.y)
        lift, _ = passes.drive_in(back, side, 2500, np.zeros((len(self.y), len(self.x))))
        self.back, self.side = np.broadcast_arrays(back, side)
        self.mountain = (LEVEL + lift / 8).round()
        self.land = tunnels.trench(ROADS, self.x, self.y, self.mountain, LEVEL)

    def test_the_road_goes_on_as_level_as_before(self):
        tube = (self.side <= 717) & (self.back < tunnels.DEEP)
        self.assertTrue((self.land[tube] == LEVEL).all())

    def test_the_mountain_closes_over_the_tube(self):
        over = (self.side <= tunnels.TRENCH) & (self.back > tunnels.BEGINS)
        self.assertGreater((self.mountain[over] - LEVEL).min() * 8, 771 + 16)

    def test_the_game_can_keep_every_step(self):
        for way in (0, 1):
            self.assertLessEqual(np.abs(np.diff(self.land, axis=way)).max(), 127)

    def test_beside_the_trench_it_is_the_mountain(self):
        beside = ~((self.back >= tunnels.BEGINS) & (self.back < tunnels.ENDS) & (self.side < tunnels.WIDE))
        np.testing.assert_array_equal(self.land[beside], self.mountain[beside])

    def test_the_other_end_and_the_back_road_have_the_same(self):
        for x, y in ((self.x + ROADS.lane, self.y), (self.x, -self.y)):
            np.testing.assert_array_equal(tunnels.trench(ROADS, x, y, self.mountain, LEVEL), self.land)

    def test_the_ground_in_there_is_dark_and_bare(self):
        """Grass grew in the tunnels, and the sun lay on strips of ground between the plates of the road."""
        grass, sand = 0x10, 0x11
        shape = self.land.shape
        shares = {grass: np.full(shape, .4, 'f4'), sand: np.full(shape, .6, 'f4')}
        surface = types.SimpleNamespace(r=ROADS, color=np.full((*shape, 3), 200, 'u1'), country=types.SimpleNamespace(shares=shares))
        tunnels.floor(surface, self.x, self.y)
        inside = tunnels.gone(ROADS, self.x, self.y) & np.ones(shape, bool)
        self.assertTrue((shares[grass][inside] == 0).all() and (shares[sand][inside] == 0).all())
        np.testing.assert_allclose(sum(shares.values()), 1, atol=1e-6)
        self.assertLess(surface.color[inside & (self.back > 5250)].max(), 10)
        self.assertTrue((surface.color[~inside] == 200).all())
        self.assertTrue((surface.mountain_color == 200).all(), 'the lid over it looks like the mountain')
        self.assertAlmostEqual(float(surface.mountain_shares[grass].min()), .4, places=6)


if __name__ == '__main__':
    unittest.main()
