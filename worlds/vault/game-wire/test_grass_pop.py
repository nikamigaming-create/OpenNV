import unittest

import numpy as np

import grass_pop
from test_grass_calm import ground


class Pop(unittest.TestCase):
    def films(self, sudden):
        bare = [ground() for _ in range(8)]
        film = [b.copy() for b in bare]
        for i, picture in enumerate(film):
            if i >= sudden:
                picture[96:160, 96:192] //= 2
        return film, bare

    def test_grass_that_stays_is_not_new(self):
        film, bare = self.films(0)
        self.assertEqual(grass_pop.came(film, bare, 7), 0)

    def test_grass_that_appears_is_seen(self):
        film, bare = self.films(5)
        self.assertGreater(grass_pop.came(film, bare, 7), 5)

    def test_a_film_that_began_later_is_lined_up(self):
        rough = np.random.default_rng(5).integers(0, 255, (200, 40, 40), np.uint8)
        self.assertEqual(grass_pop.later(rough[7:190], rough[:183]), 7)

    def test_the_way_starts_before_a_border(self):
        for route in grass_pop.ROUTES:
            self.assertEqual(-grass_pop.start(route)[1] % grass_pop.CELL, grass_pop.BEFORE)


if __name__ == '__main__':
    unittest.main()
