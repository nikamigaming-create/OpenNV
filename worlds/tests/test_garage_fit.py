"""Synthetic contact and rolling geometry tests. No proprietary content required."""
import unittest

import numpy as np

from worlds.crosscountry import drivable_pickup as addon, garage_fit, salvage_frames as frames, vehicle_kits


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

    def test_bucket_collision_has_real_overhang(self):
        def extent(name):
            spec = addon.chassis(name, frames.RECIPES[name])
            return max(high[0] for _, high in spec.boxes)
        self.assertGreater(extent('ram'), extent('runner'))
        self.assertGreater(extent('runner'), extent('tug'))
