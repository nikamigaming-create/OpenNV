"""Synthetic contact and rolling geometry tests. No proprietary content required."""
import unittest

import numpy as np

from worlds.crosscountry import drivable_pickup as addon, garage_fit, garage_matrix as matrix, pickup
from worlds.crosscountry import salvage_frames as frames, vehicle_kits


class GarageTests(unittest.TestCase):
    def setUp(self):
        self.panel = garage_fit.Surface('rail', [[[0, 0, 0], [4, 0, 0], [0, 4, 0]]])

    def test_matching_aabb_does_not_make_a_joint(self):
        near = garage_fit.Surface('floor', [[[4, 4, 0], [4, 1, 0], [1, 4, 0]]])
        self.assertFalse(self.panel.touches(near))
        self.assertFalse(near.touches(self.panel, .7))
        self.assertTrue(near.touches(self.panel, .71))
        with self.assertRaises(ValueError):
            self.panel.touches(near, -1)

    def test_piercing_edge_and_coplanar_crossing(self):
        stud = garage_fit.Surface('stud', [[[1, 1, -1], [1, 1, 1], [4, 5, 3]]])
        across = garage_fit.Surface('plate', [[[-1, 1, 0], [5, 1, 0], [2, 5, 0]]])
        self.assertTrue(stud.touches(self.panel))
        self.assertTrue(self.panel.touches(across))
        self.assertTrue(across.touches(self.panel))

    def test_mount_graph_is_transitive(self):
        rod = garage_fit.Surface('stud', [[[1, 1, 0], [1, 1, 2], [1, 2, 0]]])
        wheel = garage_fit.Surface('wheel', [self.panel.faces[0] + [0., 0., 2.]])
        top = garage_fit.Surface('rack', [self.panel.faces[0] + [0., 0., 3.]])
        parts = [self.panel, wheel, top, rod]
        self.assertEqual(garage_fit.disconnected(parts), [top])
        self.assertFalse(garage_fit.disconnected(parts, 1))
        for bad in ([], [[1, 2, 3]], [np.full((3, 3), np.nan)]):
            with self.assertRaises(ValueError):
                garage_fit.Surface('invalid', bad)

    def test_axle_geometry_and_vehicle_ids(self):
        self.assertEqual(set(frames.RECIPES), set(frames.IDENTITY))
        self.assertEqual(set(addon.CARS), set(frames.RECIPES) | set(vehicle_kits.CREWS))
        self.assertEqual(len(addon.CARS), len(set(addon.CARS.values())))
        for name, build in frames.RECIPES.items():
            spec = addon.chassis(name, build)
            hubs = dict(spec.hubs())
            self.assertEqual(hubs['FL'], (frames.FRONT, frames.TRACK[0], frames.TIRE))
            self.assertEqual(hubs['RR'], (frames.REAR, -frames.TRACK[1], frames.TIRE))
            ini = addon.definition(name, addon.CARS[name], spec, 12.)
            self.assertIn(f'fSuspensionHalfTrackF={frames.TRACK[0]}\n', ini)
            self.assertIn(f'fSuspensionHalfTrackR={frames.TRACK[1]}\n', ini)
            self.assertIn(f'fMass={spec.mass}\n', ini)
            self.assertIn(f'{addon.PLUGIN}|{addon.CARS[name]:06X}', ini)
            for low, high in spec.boxes:
                self.assertTrue(np.all(np.array(high) > low))
                self.assertGreater(low[2], 10)

    def test_both_axles_reach_the_tread_at_rest(self):
        for name, local in addon.CARS.items():
            build = frames.RECIPES[name] if name in frames.RECIPES else vehicle_kits.CREWS[name]
            spec = addon.chassis(name, build)
            text = addon.definition(name, local, spec, 12.)
            config = dict(row.split('=', 1) for row in text.splitlines()[1:])
            for axle, side in (('F', 'Front'), ('R', 'Rear')):
                with self.subTest(name=name, axle=axle):
                    radius = float(config['wheelRadiusUnit' + axle])
                    self.assertAlmostEqual(spec.radius, radius, places=3)
                    self.assertEqual(float(config['fProbe' + side + 'PosZ']), radius)
                    self.assertEqual(float(config['WheelUp' + axle]), -radius)
                    for key in ('springStiffness', 'damperStiffness', 'WheelTravelUp', 'WheelTravelDown'):
                        self.assertGreater(float(config[key + axle]), 0)

    def test_all_open_frame_choices_round_trip_without_silent_substitution(self):
        choices = list(frames.combinations())
        self.assertEqual(len(choices), 384)
        self.assertEqual(len(set(choices)), len(choices))
        self.assertTrue(set(frames.RECIPES.values()) <= set(choices))
        for car in choices:
            self.assertEqual(frames.Cut.parse(car.key()), car)
        for invalid in ('', 'cut.block.tank.blade', 'cut.block.tank.blade.flat',
                        'open.none.tank.teeth.trail', 'loader.twin.boiler.blade.road.extra'):
            with self.assertRaises(ValueError):
                frames.Cut.parse(invalid)

    def test_pickup_chassis_and_wheel_geometry_match_the_kit(self):
        car = addon.CAB
        for name, crew in vehicle_kits.CREWS.items():
            spec = addon.chassis(name, crew.build)
            self.assertTrue(spec.rotating_spindles)
            self.assertEqual(spec.lift, pickup.BODY_LIFT)
            self.assertEqual(spec.tracks, ((car.right - car.left) / 2 + pickup.TRACK_EXTENSION,) * 2)
            self.assertEqual(spec.radius, 70 * car.radius)
            self.assertEqual(dict(spec.hubs())['FR'][2], spec.radius)
            self.assertEqual(min(low[2] for low, _ in spec.boxes), 18 + spec.lift)
        for name, build in frames.RECIPES.items():
            self.assertFalse(addon.chassis(name, build).rotating_spindles)

    def test_other_combinations_cannot_supply_a_missing_mount(self):
        graph = [2, 5, 2, 0]
        self.assertEqual(matrix.disconnected(7, graph), 0)
        self.assertEqual(matrix.disconnected(5, graph), 4)
        self.assertEqual(matrix.disconnected(15, graph), 8)
        with self.assertRaises(ValueError):
            matrix.disconnected(0, graph)

    def test_forward_screen_rejects_both_sides_of_an_obstruction(self):
        eye = np.array([0., 0., 130.])
        tri = np.array([[-2., 32., 126.], [2., 32., 126.], [0., 32., 133.]])
        self.assertTrue(matrix.sight(eye, garage_fit.Surface('post', [tri])))
        self.assertTrue(matrix.sight(eye, garage_fit.Surface('post', [tri[::-1]])))
        for delta in ((20, 0, 0), (0, -35, 0), (0, 0, -10)):
            self.assertFalse(matrix.sight(eye, garage_fit.Surface('post', [tri + delta])))

    def test_driving_view_samples_follow_the_driver_and_column(self):
        left = matrix.seat_views(frames.LIFT)
        centre = matrix.seat_views(frames.LIFT, centre=True)
        self.assertEqual(len(left), 10)
        np.testing.assert_allclose(centre - left, np.tile([frames.X, 0., 0.], (10, 1)))
        self.assertGreaterEqual(left[:, 2].min(), 143.)
        self.assertLessEqual(left[:, 2].max(), 145.)
        self.assertLessEqual(left[:, 1].min(), 15.5)
        self.assertGreaterEqual(left[:, 1].max(), 24.)
        for name in ('runner', 'ram', 'relay', 'tug'):
            spec = addon.chassis(name, frames.RECIPES[name])
            settings = addon.definition(name, addon.CARS[name], spec, 12.)
            self.assertIn('bCamMountBehind=1\n', settings)
            self.assertIn('fSeat1stFwd=10.5\n', settings)
            self.assertIn(f'fDriverSeatZ={53. + pickup.SEAT_RISE + spec.lift}\n', settings)
            self.assertEqual(spec.driver_side == 0., name == 'ram')

    def test_bucket_collision_has_real_overhang(self):
        def extent(name):
            spec = addon.chassis(name, frames.RECIPES[name])
            return max(high[0] for _, high in spec.boxes)
        self.assertGreater(extent('ram'), extent('runner'))
        self.assertGreater(extent('runner'), extent('tug'))

    def test_parked_cars_belong_only_to_the_long_haul(self):
        from worlds import plugin_records
        from worlds.crosscountry import highway
        import struct
        sample = dict(west=750000, south=-1000000, north=760000)
        self.assertEqual(addon.parking(sample, ['runner']), b'')
        for pack in (['driver'], ['driver', 'runner']):
            raw = addon.parking(sample, pack)
            rows = list(plugin_records.records(raw))
            self.assertEqual([r[0] for r in rows], [b'WRLD', b'CELL'] + [b'REFR'] * len(pack))
            self.assertEqual(rows[0][1], highway.SELF + 0x800)
            self.assertEqual(rows[1][1], highway.SELF + 0x801)
            for car, row in zip(pack, rows[2:], strict=True):
                _, form, flags, pos, size, parents = row
                self.assertEqual(form >> 24, 3)
                self.assertEqual(flags, 0xc00)
                self.assertEqual(parents[-1][0], 8)
                fields = dict(plugin_records.fields(raw[pos:pos+size]))
                self.assertEqual(int.from_bytes(fields[b'NAME'], 'little'), addon.SELF | addon.CARS[car])
                x, y, z, _, _, yaw = struct.unpack('<6f', fields[b'DATA'])
                self.assertEqual(x, 0 if car == 'driver' else 244)
                self.assertEqual(y, sample['west'] - (620 if car == 'driver' else 4950))
                self.assertEqual(z, 3)
                self.assertAlmostEqual(yaw, np.pi / 2)
