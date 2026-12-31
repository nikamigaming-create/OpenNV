"""Synthetic checks for world seams and the separate screen-space survey."""
import struct
import unittest
from types import SimpleNamespace

import numpy as np

from . import scene_grid as scene
from . import motion_grid as motion
from .field_guide import thin
from .reel_check import runs
from ..crosscountry import highway


def ground(base=0, colour=128, normal=36):
    return {b'VHGT': struct.pack('<f', base) + bytes(1089),
            b'VCLR': bytes([colour]) * 33 * 33 * 3,
            b'VNML': bytes([normal]) * 33 * 33 * 3}


class Survey(unittest.TestCase):
    def test_same_length_replacement_needs_a_new_grid(self):
        archive = {'asterisk/launch.mp4': dict(source=[100, 123], seconds=1., size=[12, 8])}
        trace = dict(clip='launch.mp4', source=[100, 123], frames=30, fps=30, size=[12, 8],
                     cols=1, rows=1, fields=['sampled'], seconds={'0': [[1]]})
        self.assertEqual(thin([trace], archive), [trace])
        for source in ([100, 124], [101, 123], None):
            with self.assertRaises(ValueError):
                thin([dict(trace, source=source)], archive)

    def test_seams_count_once_and_reach_both_owners(self):
        cells = {}
        for i, blob in enumerate((ground(), ground(0, 130, 34), ground(1, 130, 29))):
            cells[(i-2, 0)] = scene.Square(edges=scene.terrain(blob)[1])
        self.assertEqual(scene.junctions(cells), 2)
        self.assertEqual(cells[-2, 0].seams, [0, 2, 2])
        self.assertEqual(cells[-1, 0].seams, [8, 2, 5])
        self.assertEqual(cells[0, 0].seams, [8, 0, 5])

    def test_missing_data_is_not_a_match(self):
        data = ground()
        del data[b'VNML']
        a, b = scene.Square(edges=scene.terrain(data)[1]), scene.Square(edges=scene.terrain(ground())[1])
        scene.junctions({(0, 0): a, (0, 1): b})
        self.assertEqual(a.seams, [0, 0, -1])
        with self.assertRaises(ValueError):
            scene.terrain({b'VHGT': bytes(640)})

    def test_real_neighbours_supply_normals(self):
        def block():
            w = 2 * highway.WIDTH * highway.CELL // highway.SPACING
            return SimpleNamespace(x0=-highway.WIDTH * highway.CELL, y0=0,
                                   heights=np.zeros((35, w+3), 'i2'),
                                   normals=np.zeros((33, w+1, 3), 'i1'))
        north, south = block(), block()
        north.heights[0] = 55
        north.heights[2] = 8
        south.heights[-3] = -8
        south.heights[-1] = -66
        before = north.heights.copy()
        highway.match_normals(north, 0, south, highway.CELL)
        self.assertTrue(np.array_equal(north.heights, before))
        self.assertTrue(np.array_equal(north.normals[0], south.normals[-1]))
        self.assertTrue((north.normals[0, :, 1] == -57).all())
        south.heights[-2, 25] += 1
        with self.assertRaises(ValueError):
            highway.match_normals(north, 0, south, highway.CELL)


class Screen(unittest.TestCase):
    def test_flash_both_directions_and_signed_range(self):
        a = np.array([255, 0, 120, 130], 'u1')
        b = np.array([0, 255, 130, 125], 'u1')
        c = np.array([250, 10, 140, 40], 'u1')
        self.assertEqual(motion.reversals(a, b, c).tolist(), [250., 245., 0., 0.])

    def test_exactly_repeated_frames_do_not_imply_a_clean_run(self):
        grid = motion.Motion((180, 320))
        frame = np.zeros((180, 320), 'u1')
        self.assertIsNone(grid.triple(frame, frame, 255-frame))
        self.assertEqual(int(grid.total.sum()), len(grid.xy))

    def test_pan_and_flash_track_different_cells(self):
        grid = motion.Motion((300, 480), motion.Layout(4, 3, 8))
        f = np.random.default_rng(33).integers(30, 155, grid.size, dtype='u1')
        past, future = np.roll(f, -2, axis=1), np.roll(f, 2, axis=1)
        pan = grid.triple(past, f, future)
        self.assertGreater(pan[2].sum(), pan[0].sum()*.6)
        self.assertLess(pan[3].sum(), pan[2].sum()*.01)
        f[110:191, 135:226] += 30
        flash = grid.triple(past, f, future)
        self.assertGreater(flash[3, 5], 12)
        self.assertEqual(flash[3].argmax(), 5)

    def test_holds_and_fades_preserve_edges(self):
        self.assertEqual(runs([True, True, False, True, True, True], .5), [[0., .5], [.75, 1.5]])
        self.assertEqual(runs([True, False, False], .5), [])
