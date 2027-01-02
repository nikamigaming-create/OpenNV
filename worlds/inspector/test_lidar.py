"""The scan finds an unseen wall and a thing one walks through, and leaves an honest box alone."""
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import lidar
from rays import GROUND, SOLID, Rays
from shapes import _box


def box(middle, half):
    return _box(np.array(half, float)) + np.array(middle, float)


class Lidar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        side = 1500
        a, b, c, d = (-side, -side, 0), (side, -side, 0), (side, side, 0), (-side, side, 0)
        rows = [(-1, GROUND, np.array([(a, b, c), (a, c, d)], float)),
                (0, 0, box((-800, 0, 150), (60, 60, 150))), (0, SOLID, box((-800, 0, 150), (60, 60, 150))),        # honest
                (1, 0, box((0, 700, 500), (300, 40, 60))), (1, SOLID, box((0, 700, 300), (300, 40, 260))),         # hangs lower than it looks
                (2, 0, box((800, 0, 150), (60, 60, 150)))]                                                         # not solid at all
        cls.kept = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        rays = Rays(Path(cls.kept.name), np.concatenate([row[2] for row in rows]), np.concatenate([np.full(len(row[2]), row[0], np.int32) for row in rows]),
                    np.concatenate([np.full(len(row[2]), row[1], np.uint8) for row in rows]))
        things = [SimpleNamespace(number=n, said=name, model=name) for n, name in enumerate(('honest', 'low arch', 'ghost'))]
        cls.scene = SimpleNamespace(rays=rays, things=things)
        cls.faults = lidar.sweep(cls.scene, np.array((-1400, -1400)), np.array((1400, 1400)))

    def test_finds_only_what_differs(self):
        self.assertEqual({(one.what, one.thing) for one in self.faults if one.what != 'INSIDE'}, {('WALL', 'low arch'), ('GHOST', 'ghost')})
        self.assertNotIn('honest', {one.thing for one in self.faults})

    def test_shows_it_in_red_and_blue(self):
        view = lidar.dome(self.scene, (0, 0, 150), wide=360).astype(int)
        ahead, right, left = view[88, 180], view[88, 270], view[88, 90]
        self.assertGreater(ahead[0], ahead[2] + 60)
        self.assertGreater(right[2], right[0] + 40)
        self.assertLess(abs(left[0] - left[2]), 25)

    def test_sees_a_rock_that_is_open_behind(self):
        half = box((0, 0, 200), (200, 30, 200))
        half = half[~(half[..., 1] > 29).all(1)]         # a wall of rock without its north side
        side = 1500
        a, b, c, d = (-side, -side, 0), (side, -side, 0), (side, side, 0), (-side, side, 0)
        land = np.array([(a, b, c), (a, c, d)], float)
        rays = Rays(Path(self.kept.name), np.concatenate([land, half]), np.r_[[-1, -1], np.zeros(len(half))].astype(np.int32), np.r_[[GROUND] * 2, [0] * len(half)].astype(np.uint8))
        scene = SimpleNamespace(rays=rays, things=[SimpleNamespace(number=0, said='cliff', model='cliff')])
        north, south = lidar.hollow(scene, np.array((-512, 300)), np.array((512, 1324))), lidar.hollow(scene, np.array((-512, -1324)), np.array((512, -300)))
        self.assertEqual([one.thing for one in north], ['cliff'])
        self.assertEqual(south, [])


if __name__ == '__main__':
    unittest.main()
