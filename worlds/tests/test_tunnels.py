"""The trench that a tunnel stands in, and the mountain over it."""
import types
import unittest

import numpy as np

from worlds.crosscountry import countries, passes, tunnels
from worlds.crosscountry.atlas import Surface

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
            self.assertLessEqual(np.abs(np.diff(self.mountain, axis=way)).max(), 127)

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


class Hillside(unittest.TestCase):
    def test_the_roof_blends_into_both_flanks(self):
        r = types.SimpleNamespace(**vars(ROADS), number=1, seed=17, end_x=21504, town_y=0)
        x = np.arange(-6144, 6145, 128.)[None, :]
        y = -r.mouths - np.arange(1024, 9217, 128.)[:, None]
        back, side = tunnels.beside(r, x, y)
        side = np.broadcast_to(side, (len(y), x.size))
        # On a low range the roof must level off with the flanks.
        lift, flat = passes.drive_in(back, side, 1700, np.full_like(side, .55))
        ground = np.rint(LEVEL + lift / 8)
        far = np.full_like(ground, 20000)
        surface = types.SimpleNamespace(r=r, axis=y[:, 0], heights=ground, onroad=side, droad=side, drive=side,
                                        shoulder=side - 840, dvalley=far, parcel=far, lots=far, street=far,
                                        blast=(), grass=np.zeros_like(ground))
        Surface.paint(surface, x, y, np.full_like(ground, .5), False)
        tunnels.floor(surface, x, y)

        centre = x.size // 2
        flanks = (np.abs(x[0]) >= 2000) & (np.abs(x[0]) <= 4000)
        near = (back[:, 0] >= 2304) & (back[:, 0] <= 3328)
        deep = (back[:, 0] >= 5376) & (back[:, 0] < tunnels.DEEP)
        tint = surface.mountain_color
        rock = surface.mountain_shares[countries.TWIN[countries.RED_ROCK]]
        with self.subTest('colour near the wall'):
            np.testing.assert_allclose(tint[near, centre].mean(0), tint[np.ix_(near, flanks)].mean((0, 1)), atol=16)
        with self.subTest('rock share over the tube'):
            self.assertAlmostEqual(rock[deep, centre].mean(), rock[np.ix_(deep, flanks)].mean(), delta=.25)
        with self.subTest('height over the tube'):
            np.testing.assert_allclose(8 * ground[deep, centre], 8 * ground[np.ix_(deep, flanks)].mean(1), atol=128)

        crown = (back == tunnels.BEGINS) & (side <= tunnels.TRENCH)
        roof = (back > tunnels.BEGINS) & (back < tunnels.DEEP) & (side <= tunnels.TRENCH)
        approach = (back >= passes.LEVEL_AT + 300) & (back < tunnels.BEGINS) & (side <= passes.MOUTH)
        np.testing.assert_array_equal(lift[crown], passes.CROWN)
        self.assertGreaterEqual(lift[roof].min(), passes.OVER)
        np.testing.assert_array_equal(flat[approach], 1)
        np.testing.assert_array_equal(lift[approach], 0)


class Bank(unittest.TestCase):
    """Beside the wall the ground rises as a slope, or its picture is drawn out into streaks."""

    def test_no_cliff_stands_beside_the_wall(self):
        from worlds.crosscountry import passes
        side, back = np.arange(1280, 2689, 128.)[None, :], np.arange(896, 2177, 128.)[:, None]
        lift, _ = passes.drive_in(back, side, min(passes.TOPS), 0)
        self.assertLess(max(np.abs(np.diff(lift, axis=way)).max() for way in (0, 1)) / 128, 1.6)

    def test_the_land_covers_the_tube_and_leaves_the_road_free(self):
        from worlds.crosscountry import passes
        side, back = np.arange(0, 2689, 128.)[None, :], np.arange(0, 4097, 128.)[:, None]
        lift, _ = passes.drive_in(back, side, min(passes.TOPS), 0)
        over = (back >= tunnels.BEGINS) & (side <= tunnels.WIDE)
        self.assertGreaterEqual(lift[over].min(), passes.CROWN - 1)
        self.assertEqual(lift[(back < tunnels.BEGINS) & (side < passes.MOUTH)].max(), 0)


if __name__ == '__main__':
    unittest.main()
