"""Hits stay off the roads and yards, tunnels stay open, and what a blast felled lies away from it."""
import math
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / 'worlds/inspector')]
from worlds.crosscountry import occluders, passes, strewn
from worlds.crosscountry.atlas import REGIONS, Surface


class Strewn(unittest.TestCase):
    def test_a_felled_tree_points_away(self):
        for bearing in range(0, 360, 15):
            for yaw in (0, 77, 200):
                x, y, z = (0, 0, 1) @ strewn.turned(yaw, *strewn.fallen(bearing))
                self.assertAlmostEqual(math.cos(math.atan2(x, y) - math.radians(bearing)), 1, places=6)
                self.assertAlmostEqual(z, math.cos(math.radians(86)), places=6)

    def test_turns_as_the_scanner_does(self):
        import scene
        for turn in ((10, 20, 30), (86, -40, 200)):
            pitch, roll, yaw = turn
            np.testing.assert_allclose(strewn.turned(yaw, pitch, roll), scene.matrix(np.radians(turn), 1), atol=1e-9)

    def test_a_wreck_rolls_over_its_length_and_lies_with_the_slope(self):
        class Slope:
            def ground(self, x, y):
                return .3 * x - .2 * y

        normal = np.array([-.3, .2, 1]) / np.linalg.norm([-.3, .2, 1])
        for yaw in range(0, 360, 15):
            for over in (0, 24, -90, 100, 175):
                for axis in ((1, 0, 0), (0, 1, 0)):
                    turn = strewn.turned(*strewn.resting(Slope(), 0, 0, yaw, 200, axis, over))
                    self.assertAlmostEqual(float(np.array(axis) @ turn @ normal), 0, places=6)                     # its length lies along the ground
                    self.assertAlmostEqual(float(np.array((0, 0, 1)) @ turn @ normal), math.cos(math.radians(over)), places=6)
        for yaw in range(0, 360, 15):
            top = np.array((0, 0, 1)) @ strewn.turned(*strewn.resting(Slope(), 0, 0, yaw, 200, (1, 0, 0), -90))
            self.assertGreater(top[:2] @ (math.sin(math.radians(yaw)), math.cos(math.radians(yaw))), .9)          # a mast falls the way it was blown

    def test_the_tube_stays_open_and_the_wall_has_a_hill(self):
        back, side = np.meshgrid(np.arange(-1000, 4000, 128.), np.arange(0, 1300, 128.), indexing='ij')
        hill = passes.height(back, side, 2300, np.zeros_like(back))
        self.assertTrue((hill[(side < 512) & (back <= passes.TUBE)] == 0).all())
        self.assertTrue((hill[(side < 760) & (back < 1050)] == 0).all())
        self.assertTrue((hill[(side > 900) & (back > 1700)] > 715).all())
        self.assertTrue((hill[back > 2200] > 1033).all())


class Land(unittest.TestCase):
    def test_hits_keep_off_the_roads(self):
        for r in (REGIONS[1], REGIONS[3]):
            t = Surface(r)
            self.assertGreater(len(t.blast), 4)
            for blast in t.blast:
                self.assertGreater(t.clearance(blast.x, blast.y), 1.1 * blast.wide)
                self.assertFalse(t.property(blast.x, blast.y, blast.wide))
                rim = np.mean([t.ground(blast.x + 1.1 * blast.wide * math.sin(a), blast.y + 1.1 * blast.wide * math.cos(a)) for a in np.arange(0, 6.2, .2)])
                if blast.kind != 'air':
                    self.assertGreater(rim - t.ground(blast.x, blast.y), .6 * blast.deep)
            self.assertLess(max(np.abs(np.diff(t.heights, axis=k)).max() for k in (0, 1)), 128)

    def test_occlusion_planes_never_show(self):
        import struct
        t = Surface(REGIONS[1])
        found = occluders.planes(t)
        self.assertGreater(len(found), 3)
        for wide, tall, x, y, z, yaw in found:
            for off in np.arange(-wide, wide + 1, 32):
                at = (x + off, y) if yaw == 0 else (x, y + off)
                self.assertGreater(t.ground(*at), z + tall)
        # As in the game's own 1330BB: turned by 4.646, kept as 1.637 the other way round.
        kept = occluders.shape(100, 50, 1, 2, 3, math.degrees(4.6457))
        axis = struct.unpack_from('<4f', kept, kept.index(b'XOCP') + 6 + 20)
        np.testing.assert_allclose(axis, (0, 0, -1, 1.6375), atol=1e-3)


if __name__ == '__main__':
    unittest.main()
