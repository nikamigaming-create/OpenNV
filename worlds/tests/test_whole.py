"""Nothing hollow stands along the road, and a far plant is as bright as the real one."""
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / 'worlds/inspector')]
from worlds.crosscountry import whole
from worlds.crosscountry.strewn import models, outline, turned
from worlds.farland.models import _light


class Flat:
    def ground(self, x, y):
        return 0.


class Seat(unittest.TestCase):
    def test_every_shell_becomes_a_whole_vehicle_on_the_same_ground(self):
        for shell, choice in whole.WHOLE.items():
            for x in range(len(choice) * 2):
                base, z, size = whole.seat(Flat(), shell, x, 0, 50, 30)
                self.assertIn(base, choice)
                self.assertNotIn('hulk', models()[base].lower())
                low = [z + outline(base)[:, 2].min(), 50 + outline(shell)[:, 2].min()]
                self.assertAlmostEqual(*low, delta=6, msg=f'{shell:x} {base:x}')

    def test_the_open_side_of_a_rock_lies_in_the_ground(self):
        for rock in (0x120f34, 0x11987b, 0x200a542, 0x70019c8):
            for lift in (0, 60):
                top = -outline(rock)[:, 2].min() * .9
                base, z, size = whole.seat(Flat(), rock, 0, 0, top + lift, 40)
                edge, tall, _, _ = whole.opening(base)
                over = z + (edge @ turned(40, 0, 0))[:, 2].max() * size
                self.assertLessEqual(over, max(0, top + lift + edge[:, 2].max() + whole.HIDDEN - whole.DEEPEST * tall), f'{rock:x}')

    def test_no_black_rock_is_left(self):
        for rock in (0x120f34, 0x120f36, 0x120f3b, 0x120f42, 0x120f3f, 0x120f46):
            base, _, _ = whole.seat(Flat(), rock, 0, 0, 0)
            self.assertNotIn(base, whole.BLACK)
            self.assertIn(base, models())

    def test_a_cliff_without_a_back_stays_only_where_a_hill_hides_it(self):
        class Hill(Flat):
            def ground(self, x, y):
                return 5000.
        self.assertNotEqual(whole.seat(Flat(), 0x11988b, 0, 0, 390)[0], 0x11988b)
        self.assertEqual(whole.seat(Hill(), 0x11988b, 0, 0, 390)[0], 0x11988b)


class Light(unittest.TestCase):
    def test_leaves_that_look_every_way_are_darker_than_a_face_to_the_sky(self):
        every = np.array([(a, b, c) for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1) if (a, b, c) != (0, 0, 0)], float)
        ratio = _light(every, np.ones(len(every))) / _light(np.array([(0, 0, 1.)]), np.ones(1))
        self.assertTrue(.3 < ratio < .5, ratio)


if __name__ == '__main__':
    unittest.main()
