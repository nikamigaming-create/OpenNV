"""Land and offshore plots must respect the source water mask and the deck height."""
import unittest

import numpy as np

from worlds.classic.ground import Ground, SEA
from worlds.classic.source import Land, M


def fixture(wet):
    land = Land.__new__(Land)
    land.width = land.height = 360
    land.water = np.full((360, 360), wet, dtype=bool)
    land.road = np.zeros((360, 360))
    land.heights = np.full((360, 360), -25 if wet else 17, dtype=float)
    parent = dict(name='Harbour', at=[180, 180], level=1, sea=wet)
    land.said = dict(half=[15, 18], places=[parent], sites=[])
    return land, parent


class Coast(unittest.TestCase):
    def test_gap_between_offshore_platforms_stays_wet_beside_the_walk(self):
        land, parent = fixture(True)
        other = dict(parent, name='Quay', at=[197, 180], of=parent['name'])
        ground = Ground.__new__(Ground)
        ground.land = land
        ground.x = ground.y = np.arange(-75, 76) * 128
        x, y = np.meshgrid(ground.x, ground.y)
        z = np.full(x.shape, -13.)
        for deck in (parent, other):
            ground._platform(x, y, z, deck)
        ground._causeway(x, y, z, parent, other)
        middle = np.abs(x / M - 25.5) < 1.5
        side = middle & (np.abs(np.abs(y / M) - 17) < 1.5)
        path = middle & (np.abs(y / M) < 3)
        self.assertTrue(side.any() and path.any())
        self.assertTrue((z[side]*M < SEA).all())
        self.assertTrue((z[path]*M > SEA).all())

    def test_water_and_dry_plots_cannot_substitute_for_each_other(self):
        for wet in (True, False):
            land, parent = fixture(wet)
            for i in range(6):
                at, level = land._plot(parent, str(i))
                self.assertEqual(level, 1 if wet else 17)
                for other in land.said['places']:
                    self.assertTrue(abs(at[0] - other['at'][0]) >= 16 or abs(at[1] - other['at'][1]) >= 18)
                land.said['places'].append(dict(at=at))
            land.water[:] = not wet
            with self.assertRaisesRegex(ValueError, 'No room'):
                land._plot(parent, 'blocked')

    def test_does_not_cross_a_headland(self):
        land, parent = fixture(True)
        land.water[:, 187:190] = False
        for i in range(12):
            at, _ = land._plot(parent, str(i))
            self.assertLess(at[0], 187)
            land.said['places'].append(dict(at=at))

    def test_travel_between_decks_above_water(self):
        land, parent = fixture(True)
        other = dict(name='Quay', at=[202, 200], level=parent['level'])
        ground = Ground.__new__(Ground)
        ground.land = land
        ground.x = ground.y = np.arange(-96, 96) * 128
        x, y = np.meshgrid(ground.x, ground.y)
        z = np.full(x.shape, -27.)
        ground._causeway(x, y, z, parent, other)
        a, b = [np.asarray(land.world(p['at'])) for p in (parent, other)]
        for t in np.linspace(0, 1, 90):
            u, v = (a + t*(b-a)) / 128 + 96
            tile = z[int(v):int(v)+2, int(u):int(u)+2]
            self.assertTrue(np.all(tile * M > SEA))
            self.assertTrue(np.all(tile == parent['level']))
        self.assertEqual(z.min(), -27)
        self.assertLess(np.mean(z * M > SEA), .05)
        with self.assertRaisesRegex(ValueError, 'deck height'):
            ground._causeway(x, y, z, parent, dict(other, level=-4))


if __name__ == '__main__':
    unittest.main()
