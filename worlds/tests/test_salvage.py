"""The rigid parts contract uses synthetic shapes and needs no installed NIF."""
from dataclasses import replace
import io
import unittest

import numpy as np

from worlds import nif_shapes
from worlds.crosscountry import layby, pickup, route_shop, salvage


class Scrap(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.nif = route_shop.workshop().nif
        cls.v = np.array([(0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 1, 0),
                          (1, 0, 0), (1, 1, 0), (4, 0, 0), (5, 0, 0), (4, 0, 1)], float)
        cls.part = salvage.Piece('sample.nif', 'Sheet', cls.v, np.tile([0., 0., 1.], (9, 1)),
                                 np.arange(18).reshape(-1, 2) / 16, None,
                                 np.arange(9).reshape(-1, 3),
                                 cls.nif.Skin('textures/sample.dds', 'textures/sample_n.dds',
                                              colours=False))

    def test_disconnected_faces_and_duplicate_seams(self):
        self.assertEqual(salvage.islands(self.v, self.part.t), [[0, 1], [2]])
        panel = self.part.component(2, (.5, .5, 0))
        np.testing.assert_array_equal(panel.uv, self.part.uv[:6])
        np.testing.assert_array_equal(panel.t, [[0, 1, 2], [3, 4, 5]])
        bracket = replace(self.part, t=self.part.t[::-1]).component(1, (4.5, 0, .5))
        np.testing.assert_array_equal(bracket.t, [[0, 1, 2]])
        np.testing.assert_array_equal(bracket.v, self.v[6:])
        with self.assertRaisesRegex(ValueError, 'got 0'):
            self.part.component(2, (10, 3, 0))
        with self.assertRaisesRegex(ValueError, 'got 2'):
            replace(self.part, t=self.part.t[[0, 2]]).component(1, (.5, 0, .5), tolerance=5)
        with self.assertRaisesRegex(ValueError, 'axle layout'):
            pickup.split_axles(self.part)

    def test_reject_mirror_bad_attributes_and_disagreeing_bearings(self):
        rig = salvage.Assembly(self.nif)
        for bad in (dict(turn=np.diag([1, 1, -1])), dict(scale=0), dict(origin=(0, 1)),
                    dict(joint=('Invalid', [np.nan, 2, 3])), dict(turn=np.ones((2, 2)))):
            with self.assertRaises(ValueError):
                rig.add(self.part, (0, 0, 0), **bad)
        for bad in (dict(uv=self.part.uv[:-1]), dict(t=np.array([[0, 1, 9]])),
                    dict(t=np.array([[-1, 0, 2]])), dict(n=self.part.n * np.nan)):
            with self.assertRaises(ValueError):
                rig.add(replace(self.part, **bad), (0, 0, 0))
        self.assertFalse(rig.joints or rig.fixed or rig.receipt)
        rig.add(self.part, (0, 0, 0), joint=('Link', (0, 0, 0)))
        with self.assertRaisesRegex(ValueError, 'Conflicting pivots'):
            rig.add(self.part, (0, 0, 0), joint=('Link', (1, 0, 0)))
        self.assertEqual(len(rig.receipt), 1)

    def test_serialized_joint_keeps_world_anchors_normals_uv_and_skin(self):
        rig = salvage.Assembly(self.nif)
        plate = self.part.component(2, (.5, .5, 0))
        rig.add(plate, (10, 2, 3), origin=(1, 0, 0), turn=salvage.rotation('x', 90),
                scale=2, joint=('Door', (20, 0, 2)))
        raw = rig.encode('Frame')
        self.assertEqual(raw, rig.encode('Frame'))
        shape, = nif_shapes.read_stream(io.BytesIO(raw))
        self.assertEqual(shape['name'], 'Door:0')
        self.assertFalse(shape['hidden'])
        np.testing.assert_allclose(shape['v'], rig.vertices(), atol=1e-5)
        np.testing.assert_allclose(shape['v'][:3], [(8, 2, 3), (10, 2, 3), (8, 2, 5)])
        np.testing.assert_allclose(shape['n'], np.tile((0, -1, 0), (6, 1)), atol=1e-5)
        np.testing.assert_array_equal(shape['t'], plate.t)
        np.testing.assert_allclose(shape['uv'], plate.uv)
        self.assertEqual(shape['mat']['tex'][:2], [plate.skin.diffuse, plate.skin.normal])

    def test_only_the_installed_mesh_is_visible_on_first_load(self):
        rig = salvage.Assembly(self.nif)
        for active in (True, False):
            rig.add(self.part, (1, 0, 0), joint=('Wheel', (1, 0, 0)), fitted=active)
        shapes = nif_shapes.read_stream(io.BytesIO(rig.encode('Frame')))
        self.assertEqual([(p['name'], p['hidden']) for p in shapes],
                         [('Wheel:0', False), ('Wheel:1', True)])
        with self.assertRaisesRegex(ValueError, 'named joint'):
            rig.add(self.part, (0, 0, 0), fitted=False)
        rig.unfitted.add('Missing:1')
        with self.assertRaisesRegex(ValueError, 'unknown hidden part'):
            rig.encode('Frame')

    def test_each_configured_block_is_both_written_and_read(self):
        self.assertLess(layby.ROAD.brake, layby.TRAIL.brake)
        self.assertGreater(layby.ROAD.steer, layby.TRAIL.steer)
        code = layby.switch()
        for axle in layby.AXLES:
            for i in range(4):
                name = f'"{axle}:{i}"'
                fitted = 'iTrail' if i < 2 else 'iRoad'
                self.assertEqual(code.count(f'SetNifBlockFlag {name} 0 {fitted} 0'), 1)
                self.assertEqual(code.count(f'GetNifBlockFlag {name} 0) != {fitted}'), 1)
        self.assertEqual(code.count('SetNifBlockFlag'), 16)
