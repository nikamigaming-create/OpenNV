"""The seven jobs of bay 2 on the King Tide: each leaves her whole, drivable and better than before. Needs the player's own games."""
import io
import unittest
from pathlib import Path

import numpy as np

from worlds import inspector_files
from worlds.crosscountry import drivable_gyro, drivable_king_tide as car, drivable_pickup, garage_fit, garage_matrix, king_tide, king_tide_works as works, war_train, warband
from worlds.crosscountry.records import GAME

BETTER = {'blower': ('fEngineTorque', 'fTopSpeed', 'fBoostPower'), 'tires': ('fGripSoft', 'fGripHard'), 'plates': ('fHullHealth',), 'ram': ('fHullHealth',), 'guns': (),
          'second blower': ('fEngineTorque', 'fTopSpeed', 'fBoostPower'), 'rockets': ('fBoostPower', 'fBoostRatioCap', 'fFuelCap')}


def profile(done):
    return dict(line.split('=', 1) for line in car.settings(done).splitlines()[1:])


class ProfileTests(unittest.TestCase):
    def test_her_numbers_are_nobody_else_s(self):
        others = {*drivable_pickup.CARS.values(), *drivable_gyro.IDS.values(), *war_train.IDS.values()}
        self.assertEqual(len(set(car.IDS)), len(works.WORKS) + 1)
        self.assertFalse(set(car.IDS) & others)
        self.assertFalse({car.local_id(done) for done in range(len(car.IDS))} & {*drivable_pickup.CARS, *warband.RIDES})

    def test_every_job_does_what_it_says(self):
        self.assertEqual(tuple(car.JOBS), works.WORKS)
        for done, job in enumerate(works.WORKS, 1):
            before, after = profile(done - 1), profile(done)
            self.assertEqual(after['sForm'], f'{drivable_pickup.PLUGIN}|{car.IDS[done]:06X}')
            for key in BETTER[job]:
                self.assertGreater(float(after[key]), float(before.get(key, 1.5)), (job, key))       # 1.5: what Drivables takes for the boost if nobody says more
            self.assertGreaterEqual(float(after['fMass']), float(before['fMass']))
        self.assertLess(float(profile(4)['fCrashDamageMult']), .03)                                  # what every other car has

    def test_guns_and_rockets_are_sold_to_her_and_only_when_they_are_up(self):
        sections = {}
        for line in car.kit_settings().splitlines():
            if line.startswith('['):
                sections[line.strip('[]')] = part = {}
            elif line:
                key, value = line.split('=', 1)
                part[key] = value
        parts = {name.split(':')[1]: section['sParts'] for name, section in sections.items()}
        self.assertEqual(parts, {'kingtide5': 'belts', 'kingtide6': 'belts', 'kingtide7': 'belts,reggie'})


@unittest.skipUnless((Path(GAME) / 'Fallout - Meshes.bsa').is_file() and Path('D:/TTW/Installed').is_dir(), 'needs the player\'s own games')
class FitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stock = king_tide.Donors()

    def test_she_is_whole_after_every_job(self):
        for done, job in enumerate(works.WORKS, 1):
            with self.subTest(job):
                rig = works.assemble(self.stock, done)
                surfaces = list(garage_fit.surfaces(rig))
                self.assertEqual([part.label for part in garage_fit.disconnected(surfaces)], [])
                swing = (-car.STEER, -car.STEER / 2, 0., car.STEER / 2, car.STEER)
                self.assertEqual(list(garage_fit.tire_clearance(rig, swing, (-car.DOWN, 0., car.UP))), [])
                for eye in garage_matrix.seat_views(car.SPEC.lift):
                    for angle in (-12., -6., 0.):
                        for down in (0., 4.):
                            ray = np.array((np.tan(np.radians(angle)), 1., -np.tan(np.radians(down)))) * 420
                            self.assertEqual([part.label for part in surfaces if garage_matrix.blocks(part.faces, eye, ray)], [])

    def test_every_sheet_is_one_the_games_ship(self):
        for rig in (works.assemble(self.stock, len(works.WORKS)), works.kit(self.stock, works.belts), works.kit(self.stock, works.launchers)):
            for mesh in [*rig.fixed, *(mesh for _, group in rig.joints.values() for mesh in group)]:
                path = mesh.skin.diffuse.lower()
                self.assertIn(path if path.startswith('textures') else 'textures\\' + path, inspector_files.library().archived)

    def test_the_parts_touch_what_is_already_on_the_car(self):
        """Drivables hangs them on by their place alone, so they have to be made for hers."""
        for part, (job, fit, *_) in car.KIT.items():
            shop = king_tide.Speedshop(self.stock)
            shop.rig = works.assemble(self.stock, works.WORKS.index(job) + 1)
            fit(shop)
            self.assertEqual([found.label for found in garage_fit.disconnected(garage_fit.surfaces(shop.rig))], [], part)

    def test_shots_leave_ahead_of_every_barrel(self):
        from pyffi.formats.nif import NifFormat as N
        for part, (_, _, mouth, _) in car.KIT.items():
            data = N.Data()
            data.read(io.BytesIO(car.kit_part(part)))
            turning = [child for child in data.roots[0].children if child and child.name.startswith(b'KitSwivel')]
            self.assertEqual(len(turning), 2)
            for swivel in turning:
                mouths = [child for child in swivel.children if child and child.name.startswith(mouth.encode())]
                self.assertEqual(len(mouths), 1)
                self.assertGreater(mouths[0].translation.x, 0)


if __name__ == '__main__':
    unittest.main()
