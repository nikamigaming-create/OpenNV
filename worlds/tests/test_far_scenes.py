"""What changes from trip to trip has no far copy, so nothing high may be among it. The landmarks always stand there."""
import random
import unittest

import numpy as np

from worlds.crosscountry import sights, strewn
from worlds.crosscountry.atlas import REGIONS

HIGH = 1000                                     # units, from where on a thing would be missed beyond the loaded squares


def height(name):
    """The highest thing of a sight, in units."""
    models = strewn.models()
    highest = 0
    for base, _, _, _, _, *more in sights.KINDS[name](random.Random(1)):
        points = strewn.solid_corners(models[base]) if base in models else ()
        if len(points):
            highest = max(highest, np.ptp(points[:, 2]) * (more[0] if more else 1))
    return highest


class FarScenes(unittest.TestCase):
    def test_every_stretch_has_two_landmarks_and_two_sites_to_deal(self):
        for r in REGIONS:
            cards = sights.hand(r)
            self.assertEqual(sorted(map(len, cards)), [1, 1, sights.DEALS, sights.DEALS])
            self.assertNotEqual(len(cards[0]), len(cards[1]))               # they take turns along the road
            for names in cards:
                self.assertLessEqual(set(names), set(sights.LANDMARKS) if len(names) == 1 else {*sights.LOW, *sights.WET})
            dealt = [name for names in cards if len(names) > 1 for name in names]
            self.assertEqual(len(set(dealt)), len(dealt))

    def test_no_landmark_is_met_twice_in_neighbouring_stretches(self):
        for one, other in zip(REGIONS, REGIONS[1:]):
            self.assertFalse(set(sights.landmarks(one)) & set(sights.landmarks(other)))

    def test_the_dice_switch_only_what_is_dealt(self):
        for r in REGIONS:
            script = sights.deal(r)
            for site, names in enumerate(sights.hand(r)):
                self.assertEqual(f'{r.key}Sight{site}0.Enable' in script, len(names) > 1)

    @unittest.skipUnless(strewn.models(), 'needs the player\'s own games')
    def test_nothing_high_is_dealt(self):
        self.assertLess(max(map(height, {**sights.LOW, **sights.WET})), HIGH)
        self.assertGreater(min(map(height, sights.LANDMARKS)), HIGH)


if __name__ == '__main__':
    unittest.main()
