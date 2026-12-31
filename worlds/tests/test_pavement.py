"""Synthetic terrain and pavement tests for the continuous road."""
import unittest

import numpy as np

from worlds.crosscountry import atlas, pavement, road_layers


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

    @staticmethod
    def patches(*faces):
        points = np.asarray(faces, dtype=float).reshape(-1, 3)
        return dict(v=points, n=np.tile([0., 0., 1.], (len(points), 1)),
                    uv=points[:, :2] / 16., t=np.arange(len(points)).reshape(-1, 3),
                    col=np.column_stack((points[:, :2]/4, np.ones((len(points), 2)))))

    def test_two_intersecting_sheets_keep_the_visible_half_of_each(self):
        road = self.patches([(0, 0, 0), (4, 0, 4), (0, 4, 0)],
                            [(0, 0, 2), (4, 0, 2), (0, 4, 2)])
        clean = road_layers.upper(road)
        v = clean['v']
        used = v[clean['t']]
        self.assertAlmostEqual(sum(map(road_layers.area, used)), 16.)
        np.testing.assert_allclose(v[:, 2], np.maximum(v[:, 0], 2.))
        np.testing.assert_allclose(clean['uv'], v[:, :2] / 16.)
        np.testing.assert_allclose(clean['col'][:, :2], v[:, :2] / 4.)
        self.assertIs(road_layers.upper(clean), clean)

    def test_overlay_inside_larger_face_leaves_no_hole_or_double_coverage(self):
        big = [(0, 0, 1), (4, 0, 1), (0, 4, 1)]
        small = [(1, 1, 2), (2, 1, 2), (1, 2, 2)]
        for road in (self.patches(big, small), self.patches(small, big), self.patches(big, big, small)):
            clean = road_layers.upper(road)
            tris = clean['v'][clean['t']]
            self.assertAlmostEqual(sum(map(road_layers.area, tris)), 16.)
            self.assertAlmostEqual(sum(map(road_layers.area, tris[tris[:, 0, 2] > 1.5])), 1.)
            self.assertIs(road_layers.upper(clean), clean)

    def test_cutout_paint_stays_above_unbroken_asphalt(self):
        road = self.patches([(0, 0, 1), (4, 0, 1), (0, 4, 1)],
                            [(4, 0, 1), (4, 4, 1), (0, 4, 1)],
                            [(1, 1, .5), (2, 1, .5), (1, 2, .5)])
        road['name'] = 'WastelandRoad:0'
        clean = pavement.grade(atlas.WHOLE, road)
        self.assertEqual(len(clean['t']), 3)
        self.assertGreater(clean['v'][6:, 2].min() - clean['v'][:6, 2].max(), .3)
        with self.assertRaises(ValueError):
            road_layers.paint(road['v'], road['t'][[0, 2]])

    def test_stop_shimmer_at_paint_seams_and_sub_precision_splits(self):
        from worlds.tests.road_clearance import paint_clearance
        slab = [(512.00035, 0., 2.), (690., 0., 2.), (512.00024, 20., 2.)]
        top = [(512., 0., 2.4), (690., 0., 2.4), (512., 20., 2.4)]
        count, gap, _ = paint_clearance(np.array([slab, top]))
        self.assertEqual(count, 1)
        self.assertAlmostEqual(gap, .4)
        top[-1] = (512., 20., 1.8)
        self.assertEqual(paint_clearance(np.array([slab, top]))[1], 0)
        with self.assertRaises(ValueError):
            paint_clearance(np.full((2, 3, 3), np.nan))
        for code in (atlas.WHOLE, atlas.RAMP):
            mesh = pavement.grade(code, dict(self.patches(slab), name='Wear'))
            self.assertEqual(set(mesh['v'][:, 0]) & {512.00035, 512.00024}, set())

    def test_near_asphalt_covers_even_the_distant_stripe_during_handoff(self):
        from worlds.tests.road_clearance import paint_clearance
        bed = np.array([(0., 0., 1.), (512., 0., 1.), (0., 512., 1.)])
        paint = bed + (0., 0., .48)
        near = pavement.rendered_positions(bed, distant=False)
        far = pavement.rendered_positions(paint, distant=True)
        np.testing.assert_array_equal(near[:, :2], far[:, :2])
        np.testing.assert_array_equal(bed[:, 2], 1.)
        self.assertGreater(far[:, 2].min(), 0.)
        n, gap, _ = paint_clearance([near, far], split=1)
        self.assertEqual(n, 1)
        self.assertGreater(gap, .20)
        self.assertLess(paint_clearance([far, near], split=1)[1], 0.)
        self.assertEqual(paint_clearance([near, near], split=1)[1], 0.)
        with self.assertRaises(ValueError):
            paint_clearance([near], split=1)
            self.assertTrue(np.isfinite(mesh['v']).all())

    def test_notches_survive_the_stored_precision(self):
        road = self.patches([(1024, 2, 0), (1137, 4, 2), (1024, 17, 0)],
                            [(1024, 17, 0), (1139, 3.74, 2.12), (1143, 16, 2.4)])
        clean = road_layers.upper(road)
        from worlds.tests.road_clearance import paint_clearance
        triangles = clean['v'].astype('f4')[clean['t']]
        self.assertTrue(np.isfinite(triangles).all())
        self.assertEqual(paint_clearance(triangles)[0], 0)
