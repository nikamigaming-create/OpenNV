"""Synthetic terrain and pavement tests for the continuous road."""
import unittest

import numpy as np

from worlds.crosscountry import atlas, pavement


class PavementTests(unittest.TestCase):
    def test_long_grade_joins_two_flat_sockets_in_both_directions(self):
        self.assertEqual(len(pavement.CONTOUR), 33)
        self.assertEqual(pavement.GRADE[-1], pavement.FOOT[0] - 256)
        self.assertEqual(pavement.GRADE[0], 256)
        self.assertEqual(pavement.FOOT[-1], 0)
        for sign in (1, -1):
            grade = pavement.CONTOUR[::sign]
            delta = np.diff(grade)
            self.assertEqual((delta[0], delta[-1]), (0, 0))
            self.assertTrue(np.all(delta * sign <= 0))
            self.assertLessEqual(abs(delta).max(), 24)
            self.assertLessEqual(abs(np.diff(delta)).max(), 8)
            self.assertEqual(sum(delta) * sign, -512)

    def test_road_seam_supports_the_centre_lane(self):
        x = np.arange(-384, 385, 128)
        np.testing.assert_array_equal(atlas.highway_joint(x), np.zeros_like(x))

    @staticmethod
    def example():
        # This triangle straddles three breaks in the LAND grade.
        v = np.array([[-320., -110., 86.], [200., 0., -23.], [-320., 110., 86.]])
        return dict(v=v, n=np.tile([0., 0., 1.], (3, 1)), uv=v[:, :2] / [128., 256.],
                    t=np.array([[0, 1, 2]]), col=np.eye(3, 4), name='Wear')

    def test_ramp_keeps_coverage_and_interpolates_attributes(self):
        donor = self.example()
        old = donor['v'].copy()
        fitted = pavement.grade(atlas.RAMP, donor)
        np.testing.assert_array_equal(donor['v'], old)
        v = fitted['v']
        faces = v[fitted['t']]
        for section in pavement.STATIONS:
            self.assertFalse(np.any((faces[:, :, 0].min(1) < section) & (faces[:, :, 0].max(1) > section)))
        area = np.cross(faces[:, 1] - faces[:, 0], faces[:, 2] - faces[:, 0])[:, 2] / 2
        self.assertGreater(area.min(), 0)
        self.assertAlmostEqual(area.sum(), 520. * 110.)
        np.testing.assert_allclose(fitted['uv'], v[:, :2] / [128., 256.], atol=1e-9)
        np.testing.assert_allclose(fitted['col'].sum(1), 1.)
        for points in (v, faces.mean(1)):
            diff = points[:, 2] - np.interp(points[:, 0], pavement.STATIONS, pavement.GRADE)
            self.assertTrue(np.all((diff > 0.) & (diff < 3.)))

    def test_top_and_wear_are_above_ground(self):
        donor = self.example()
        for base in (atlas.WHOLE, atlas.PATCHED):
            pavement_z = pavement.grade(base, donor)['v'][:, 2]
            wear_z = pavement.grade(base, dict(donor, name='PittedDecal:0'))['v'][:, 2]
            self.assertGreater(pavement_z.min(), 0.)
            self.assertTrue(np.all(wear_z > pavement_z))
        with self.assertRaises(ValueError):
            pavement.grade(0, donor)
