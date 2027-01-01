"""The long road is no corridor: it bends, the land beside it opens and closes, and no two stretches are alike."""
import unittest
from multiprocessing import Pool

import numpy as np

from worlds.crosscountry.atlas import REGIONS, Surface
from worlds.crosscountry.landforms import LIE, ROOMS


def drive(number):
    """What a driver has on both sides of the main road: how far it is to ground 500 higher, or that it falls away."""
    r = REGIONS[number]
    t = Surface(r)
    turns = [abs(t.heading(y, False, alt)) for y in range(-r.fork, r.fork, 512) for alt in (False, True)]
    apart = np.abs(t.main - t.alt).max()
    sides = []
    for y in range(-r.fork, r.fork, 4096):
        x, z = t.route(y)
        for side in (-1, 1):
            far = [t.ground(x + side * k, y) - z for k in range(1100, 14000, 300)]
            rise = next((1100 + 300 * n for n, up in enumerate(far) if up > 500), 14000)
            sides.append((rise, min(far)))
    return max(turns), apart, sides, max(np.abs(np.diff(t.heights, axis=k)).max() for k in (0, 1))


class OpenLand(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with Pool(4) as pool:
            cls.seen = pool.map(drive, range(len(REGIONS)))

    def test_the_road_bends_and_a_trip_takes_another_way(self):
        for r, (turn, apart, *_) in zip(REGIONS, self.seen):
            self.assertGreater(turn, 28, r.name)
            self.assertGreater(apart, 4000, r.name)

    def test_the_land_opens(self):
        for r, (_, _, sides, _) in zip(REGIONS, self.seen):
            self.assertGreater(sum(rise > 9000 for rise, _ in sides), len(sides) // 5, r.name)

    def test_the_game_can_keep_every_step_of_the_land(self):
        for r, (*_, step) in zip(REGIONS, self.seen):
            self.assertLess(step, 128, r.name)

    def test_no_two_stretches_have_the_same_rooms(self):
        self.assertEqual(len(set(ROOMS)), len(REGIONS))
        for r, rooms in zip(REGIONS, ROOMS):
            self.assertEqual([rooms[0][0], sorted((place for place, *_ in rooms), reverse=True)], [1., [place for place, *_ in rooms]], r.name)
            self.assertLessEqual({kind for _, *kinds in rooms for kind in kinds}, set(LIE))


if __name__ == '__main__':
    unittest.main()
