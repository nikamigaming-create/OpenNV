"""The King Tide: one car, out of the raiders' reach, faster than the rest and whole. The fit needs the player's own games."""
import io
import re
import unittest
from pathlib import Path

import numpy as np

from worlds import inspector_files
from worlds.crosscountry import drivable_gyro, drivable_king_tide, drivable_pickup, garage_fit, garage_matrix, king_tide, warband
from worlds.crosscountry.records import GAME

SETTINGS = Path(drivable_pickup.__file__).resolve().parents[2] / 'local/asterisk-build/Drivables/config/NewVegasDrivables.ini'


def own():
    return dict(line.split('=', 1) for line in drivable_king_tide.settings().splitlines()[1:])


class NumberTests(unittest.TestCase):
    def test_nobody_else_drives_one(self):
        self.assertNotIn(drivable_king_tide.NAME, drivable_pickup.CARS)
        self.assertNotIn(drivable_king_tide.NAME, warband.RIDES)
        self.assertNotIn(drivable_king_tide.ID, {*drivable_pickup.CARS.values(), *drivable_gyro.IDS.values()})

    def test_every_wheel_has_its_own_size(self):
        text = own()
        self.assertEqual((float(text['wheelRadiusUnitF']), float(text['wheelRadiusUnitR'])), (king_tide.FRONT.radius, king_tide.REAR.radius))
        self.assertEqual(text['sForm'], f'{drivable_pickup.PLUGIN}|{drivable_king_tide.ID:06X}')

    @unittest.skipUnless(SETTINGS.is_file(), 'needs the player\'s own Drivables')
    def test_it_outruns_every_road_car(self):
        text = SETTINGS.read_text(encoding='cp1252')
        cars = [drivable_gyro.section(text, name) for name in re.findall(r'(?m)^\[(Vehicle\d+)\]', text)]
        cars = [car for car in cars if car.get('sRouteClass') == 'car' and car['sPrompt'].startswith('Drive')]
        self.assertGreater(len(cars), 5)

        def push(car):
            return float(car['fEngineTorque']) * float(car['fGearRatio1']) * float(car['fFinalDrive']) / float(car['wheelRadiusUnitR']) / float(car['fMass'])

        for car in cars:
            self.assertGreater(float(own()['fTopSpeed']), float(car['fTopSpeed']) * 1.1, car['sPrompt'])
            self.assertGreater(float(own()['fGripHard']), float(car.get('fGripHard', 1)), car['sPrompt'])
        falcon, = (car for car in cars if 'Falcon' in car['sPrompt'])
        self.assertGreater(push(own()), push(falcon) * 1.2)


@unittest.skipUnless((Path(GAME) / 'Fallout - Meshes.bsa').is_file() and Path('D:/TTW/Installed').is_dir(), 'needs the player\'s own games')
class FitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stock = king_tide.Donors()
        cls.rig = king_tide.assemble(cls.stock)

    def test_the_king_and_the_tide_stand_twice_as_tall(self):
        for side in (-1, 1):
            tall = {}
            for surface in garage_fit.surfaces(self.rig):
                letter = surface.label.split()[1]
                if re.fullmatch('[A-Z]:0', letter) and (surface.lower[0] - king_tide.X) * side > 0:
                    tall.setdefault(letter[0], np.ptp(surface.faces[..., 2]))
            self.assertEqual(set(tall), set('KINGTIDE'))
            for letter, height in tall.items():
                self.assertAlmostEqual(height, 14 if letter in 'KT' else 7, places=3)

    def test_the_driver_sees_the_road_past_the_blower(self):
        """The blower hides the right of the view, as it does in any such car. Straight on and to the left are free."""
        for eye in garage_matrix.seat_views(drivable_king_tide.SPEC.lift):
            for angle in (-12., -6., 0.):
                for down in (0., 4.):
                    ray = np.array((np.tan(np.radians(angle)), 1., -np.tan(np.radians(down)))) * 420
                    for part in garage_fit.surfaces(self.rig):
                        self.assertFalse(garage_matrix.blocks(part.faces, eye, ray), part.label)

    def test_it_is_whole_and_wears_what_the_games_ship(self):
        from pyffi.formats.nif import NifFormat as N
        raw, bounds = drivable_king_tide.made()                 # nothing loose, no tire rubs
        data = N.Data()
        data.read(io.BytesIO(raw))
        blocks = list(data.roots[0].tree())
        names = {block.name.decode() for block in blocks if isinstance(block, N.NiNode)}
        self.assertLessEqual({'WheelFL', 'WheelFR', 'WheelRL', 'WheelRR', 'SteerFL', 'SteerFR', 'Steering', 'Supercharger', 'DriverSeat'}, names)
        sheets = [block.texture_set.textures for block in blocks if isinstance(block, N.BSShaderPPLightingProperty)]
        # Every sheet is one that the games ship.
        for path in {path.decode() for sheet in sheets for path in sheet if path}:
            self.assertIn(path.lower(), inspector_files.library().archived)
        self.assertTrue(any(sheet[4] == drivable_king_tide.CHROME for sheet in sheets))
        self.assertGreater(bounds[3] - bounds[0], 2 * (bounds[4] - bounds[1]))                                # long
        self.assertGreater(bounds[4] - bounds[1], 1.7 * (bounds[5] - bounds[2]))                              # and low

    def test_the_supercharger_fits_other_engines(self):
        from worlds.crosscountry import salvage, salvage_frames, vehicle_kits
        stock = salvage.Parts(GAME)
        cars = {'runner': salvage_frames.assemble(stock, salvage_frames.RECIPES['runner']),
                'driver': vehicle_kits.assemble(stock, vehicle_kits.CREWS['driver'].build)}
        self.assertEqual(cars.keys() | {'kingtide'}, king_tide.MOUNTS.keys())
        for name, rig in cars.items():
            king_tide.supercharger(rig, self.stock, *king_tide.MOUNTS[name])
            self.assertEqual(garage_fit.disconnected(garage_fit.surfaces(rig)), [], name)


if __name__ == '__main__':
    unittest.main()
