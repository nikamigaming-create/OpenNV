"""What stands far away is what always stands there, out of the files that the near thing comes from, and no thing hides a road sign."""
import struct
import unittest
from types import SimpleNamespace

import numpy as np

from worlds.crosscountry import skyline
from worlds.crosscountry.atlas import REGIONS
from worlds.crosscountry.records import ESP, group, rec, ref, sub
from worlds.crosscountry.switches import parent
from worlds.crosscountry.world import Scene
from worlds.farland import make, survey
from worlds.plugin_records import fields

SHACK = 0x100


class Skyline(unittest.TestCase):
    def thing(self, **more):
        """A shack as a stretch writes it, and as the far land reads it."""
        raw = ref(0x200, SHACK, (5, 6, 7), 30, pitch=10, roll=20, scale=1.5, **more)
        return survey._thing(dict(fields(raw[24:])))

    def test_a_far_thing_stands_as_the_near_one_does(self):
        base, x, y, z, turn, scale = self.thing()
        self.assertEqual((base, x, y, z, scale), (SHACK, 5, 6, 7, 1.5))
        np.testing.assert_allclose(turn, np.radians((10, 20, 30)), atol=1e-6)

    def test_what_stands_there_with_one_way_of_a_road_only_does_not_show(self):
        """A land of one square, with a shack in it that goes when the other way is taken."""
        looks = {SHACK: ('STAT', 'architecture\\shack.nif')}
        ground = rec('LAND', 0x150, sub('VHGT', struct.pack('<f', 0) + bytes(33 * 33 + 3)))
        for choice in range(4):
            for when in (False, True):
                shack = ref(0x200, SHACK, (5, 6, 7), extra=parent(REGIONS[0], choice, when))
                square = rec('CELL', 0x140, sub('DATA', b'\0') + sub('XCLC', struct.pack('<2iI', 0, 0, 0))) + group(0x140, 6, group(0x140, 9, ground + shack))
                world = rec('WRLD', 0x130, sub('EDID', b'Square\0')) + group(0x130, 1, square)
                land = survey.read(rec('TES4', 0, b'') + group('WRLD', 0, world), 'Square')
                self.assertEqual(land.things, [])
                self.assertEqual([way for _, way, _ in land.switched], [int(not when)])
                self.assertEqual(survey.either_way(land.switched, looks), [])

    def test_what_has_a_lock_or_a_door_shows(self):
        self.assertIsNotNone(self.thing(extra=sub('XLOC', struct.pack('<B19x', 25))))

    def test_birds_and_smoke_do_not_hang_still_in_the_air(self):
        plugin = rec('TES4', 0, b'') + group('STAT', 0, rec('STAT', SHACK, sub('MODL', b'Architecture\\Shack.nif\0'))
                                             + rec('STAT', SHACK + 1, sub('MODL', b'Effects\\Ambient\\FXVultures.nif\0')))
        self.assertEqual(survey.bases(plugin, ()), {SHACK: ('STAT', 'architecture\\shack.nif')})


class Country(unittest.TestCase):
    def test_each_stretch_has_its_own_mountains_which_begin_low(self):
        """No wall stands behind the border, and the plains stay plain."""
        out = np.array((0., 12000., 80000.))
        x, y = (v.ravel() for v in np.meshgrid(np.arange(-90, 91) * 2000., np.arange(-90, 91) * 2000.))
        highest = {}
        for r in REGIONS:
            near, hills, far = (skyline.ranges(r, x, y, way).mean() for way in out)
            self.assertLess(near, hills)
            self.assertLess(2 * hills, far)
            highest[r.name] = far
        self.assertEqual(min(highest, key=highest.get), 'The High Plains')

    def test_the_road_finds_its_masters_and_its_archives(self):
        try:
            home = make.home(ESP)
        except FileNotFoundError as missing:
            self.skipTest(f'{missing} is not on this computer')
        names = [path.name for path in home.games]
        self.assertEqual(len(names), len(set(names)))
        self.assertLess(names.index('Fallout3 - Meshes.bsa'), names.index('TaleOfTwoWastelands - Main.bsa'))
        self.assertEqual(set(home.beyond), {r.key for r in REGIONS})


class Signs(unittest.TestCase):
    def test_nothing_may_stand_close_to_a_sign(self):
        place = SimpleNamespace(signs=[(0, 0), (5000, 0)])
        self.assertFalse(Scene.legible(place, 5200, 0))
        self.assertTrue(Scene.legible(place, 5400, 0))
        self.assertFalse(Scene.legible(place, 5400, 0, 480))


if __name__ == '__main__':
    unittest.main()
