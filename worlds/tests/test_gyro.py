"""The gyroplane's 69,120 setups. The fit needs the player's own New Vegas archives; the names and numbers do not."""
import unittest
from pathlib import Path

import numpy as np

from worlds.crosscountry import drivable_gyro, drivable_pickup, gyro
from worlds.crosscountry.records import GAME

SETTINGS = '''[Vehicle44]
sForm=Other.esm|000001

[Vehicle45]
; the biplane
sForm=Other.esm|000CCC
sHulkID=000CCD
sGearCollisionID=000CCE
bFixedWing=1
fMass=900
'''


class GyroTests(unittest.TestCase):
    def test_slots(self):
        self.assertEqual(sum(1 for _ in gyro.combinations()), int(np.prod([len(kinds) for kinds in gyro.SLOTS.values()])))
        with self.assertRaises(ValueError):
            gyro.Build(rotor='seven')

    def test_every_part_is_shown_by_somebody(self):
        builds = [build for *_, build in gyro.RECIPES.values()]
        self.assertEqual(len(set(builds)), len(builds))
        for slot in ('motor', 'rotor', 'tail', 'seat', 'nose'):
            self.assertEqual({getattr(build, slot) for build in builds}, set(gyro.SLOTS[slot]))

    def test_each_has_its_own_number(self):
        self.assertEqual(len(set(drivable_gyro.IDS.values())), len(gyro.RECIPES))
        text = drivable_gyro.vehicles(SETTINGS, 'Own.esp', ['gyro', 'gyrocart'])
        first, second = (drivable_gyro.section(text, f'Vehicle{n}') for n in (46, 47))
        self.assertEqual(first['sForm'], f"Own.esp|{drivable_gyro.IDS['gyro']:06X}")
        self.assertEqual((first['bFixedWing'], second['sPrompt']), ('1', 'Fly Aisle Nine'))
        self.assertNotIn('sHulkID', first)
        self.assertNotIn('sGearCollisionID', first)


@unittest.skipUnless((Path(GAME) / 'Fallout - Meshes.bsa').is_file(), 'needs the player\'s own New Vegas')
class FitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from worlds.crosscountry import salvage
        cls.stock = salvage.Parts(GAME)

    def test_every_setup_holds_together(self):
        self.assertEqual(gyro.misfits(self.stock), [])

    def test_the_wheels_hang_on_their_legs_and_meet_the_ground(self):
        import io
        from pyffi.formats.nif import NifFormat as N
        data, _ = drivable_gyro.rigged(gyro.assemble(self.stock), 'FCGyro')
        nif = N.Data()
        nif.read(io.BytesIO(data))
        joints = {joint.name.decode(): joint for joint in nif.roots[0].tree() if isinstance(joint, N.NiNode)}
        for leg, wheel in enumerate((gyro.NOSE_WHEEL, gyro.MAIN_WHEEL, gyro.MAIN_WHEEL)):
            gear, steer = joints[f'PlaneGear{leg}'], joints[f'PlaneSteer{leg}']
            self.assertAlmostEqual(steer.translation.z, -drivable_gyro.LEGS[leg], places=2)
            self.assertAlmostEqual(gear.translation.z + steer.translation.z, wheel[2], places=2)
            self.assertIn(joints[f'PlaneWheel{leg}'], list(steer.children))
        self.assertIn(joints['PlaneFork0'], list(joints['PlaneSteer0'].children))


if __name__ == '__main__':
    unittest.main()
