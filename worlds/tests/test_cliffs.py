"""No rock stands over the heads of those who drive into a tunnel."""
import unittest
from types import SimpleNamespace

import numpy as np

from worlds.crosscountry import cliffs
from worlds.crosscountry.atlas import REGIONS
from worlds.crosscountry.passes import WING


class Stones(unittest.TestCase):
    def wanted(self, region, end):
        """Where stones are wanted around a mouth when all the land there is one steep slope."""
        across, along = np.arange(-60, 61) * cliffs.STEP, end * region.mouths + np.arange(-40, 41) * cliffs.STEP
        slope = np.broadcast_to(1.6 * (along - along[0])[:, None] / 8, (len(along), len(across))).copy()
        surface = SimpleNamespace(r=region, heights=slope, onroad=np.zeros_like(slope), x0=across[0] + cliffs.STEP, axis=along)
        return cliffs.walls(surface)[:, :2]

    def test_the_banks_beside_a_tunnel_stay_free(self):
        for region in REGIONS:
            for end in (1, -1):
                spots = self.wanted(region, end)
                self.assertGreater(len(spots), 0)
                beside = np.min([np.abs(spots[:, 0] - place) for place in (0, region.lane)], 0)
                behind = end * (spots[:, 1] - end * region.mouths)
                self.assertFalse(np.any((behind > -200) & (beside < WING + cliffs.BANK)), region.key)


if __name__ == '__main__':
    unittest.main()
