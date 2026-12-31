"""Every land that a player crosses goes on to the horizon. Without far ground only things stand out there, in haze."""
import unittest
from worlds.crosscountry import horizon
from worlds.crosscountry.atlas import REGIONS


class FarGround(unittest.TestCase):
    def test_every_stretch_reaches_the_horizon(self):
        if not horizon.DATA.is_dir():
            self.skipTest('The Long Haul is not built on this computer')
        missing = [path.name for region in REGIONS for path in horizon.paths(region) if not path.is_file()]
        self.assertEqual(missing, [])


if __name__ == '__main__':
    unittest.main()
