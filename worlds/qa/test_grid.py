"""The arithmetic of the square audit, on ground and archives made up here. No game file is read: python -m worlds.qa.test_grid"""
import struct
import tempfile
import unittest
from pathlib import Path

import numpy as np

from . import grid


def kept(rows):
    """Heights as a plugin keeps them, in steps of eight."""
    steps = np.round(np.asarray(rows) / 8).astype(int)
    grown = np.diff(steps, axis=1, prepend=0)
    grown[1:, 0] = np.diff(steps[:, 0])
    base, grown[0, 0] = steps[0, 0], 0
    return struct.pack('<f', base) + grown.astype('i1').tobytes() + bytes(3)


def flat(height=0.): return np.full((33, 33), height)


class Ground(unittest.TestCase):
    def test_heights_come_back(self):
        y, x = np.mgrid[:33, :33]
        rows = 8 * (40 + 3 * x - 2 * y)
        np.testing.assert_array_equal(grid.heights(kept(rows)), rows)

    def test_a_seam_is_seen_from_both_sides(self):
        steps = grid.seams({(0, 0): flat(), (1, 0): flat(80), (0, 1): flat()})
        self.assertEqual((steps[0, 0], steps[1, 0], steps.get((0, 1), 0)), (80, 80, 0))

    def test_fifty_degrees_is_the_end(self):
        slope = np.arange(3) * grid.STEP * 1.
        self.assertTrue(grid.walkable(np.tile(slope, (3, 1))).all())
        self.assertFalse(grid.walkable(np.tile(slope * 2, (3, 1))).any())
        self.assertFalse(grid.walkable(np.full((3, 3), np.nan)).any())

    def test_parts_join_round_a_corner(self):
        parts = grid.joined(np.array([[1, 0, 1], [1, 0, 1], [1, 1, 1], [0, 0, 0], [1, 0, 0]], bool))
        self.assertEqual(parts[0, 0], parts[0, 2])
        self.assertNotEqual(parts[0, 0], parts[4, 0])
        self.assertEqual(parts[3].max(), 0)

    def test_a_wall_keeps_one_out(self):
        wall = flat()
        wall[:, 16:] = 4000
        share = grid.reached({(0, 0): flat(), (1, 0): wall, (2, 0): flat(4000)}, (600, 600))
        self.assertEqual(share[0, 0], 1)
        self.assertAlmostEqual(share[1, 0], 15 / 32, 2)
        self.assertEqual(share[2, 0], 0)


class Squares(unittest.TestCase):
    def test_bands_run_from_the_north(self):
        named = [grid.square_of(('B1', 'C1', 'D1'), y, -39, 39) for y in (38, 13, 12, -13, -14, -39)]
        self.assertEqual(named, ['B1', 'B1', 'C1', 'C1', 'D1', 'D1'])

    def test_tactics_corners(self):
        self.assertEqual([grid.on_the_country(at, 4875, 2550) for at in ((0, 0), (4874, 0), (0, 2549), (4874, 2549))], ['C4', 'C8', 'D4', 'D8'])

    def test_a_turned_piece_reaches_where_it_lies(self):
        box = 0, 0, 0, 5000, 10, 10
        self.assertEqual(grid.covered(box, 100, 100, 0, 1), {(0, 0), (1, 0)})
        self.assertEqual(grid.covered(box, 100, 100, np.pi / 2, 1), {(0, 0), (0, -1), (0, -2)})        # the game turns with the clock
        self.assertEqual(grid.covered(box, 100, 100, 0, .5), {(0, 0)})

    def judged(self, step=0., share=1., twin='', broken=0, gone=0, outdoors=True, **what):
        return grid.verdict(grid.Square(**{'ground': True, **what}), True, step, share, twin, broken, gone, outdoors)

    def test_states(self):
        self.assertEqual(self.judged(ground=False)[0], 'missing')
        self.assertEqual(self.judged(pieces=2)[0], 'empty')
        self.assertEqual(self.judged(pieces=1, over=2)[0], 'rough')
        self.assertEqual(self.judged(people=1, paths=1)[0], 'rough')

    def test_numbers_never_finish_a_square(self):
        state, why = self.judged(pieces=500, people=9, paths=1, lights=5, loot=9)
        self.assertEqual((state, why), ('rough', ['nothing wrong measured, never walked']))

    def test_scenery_alone_is_said(self):
        self.assertEqual(self.judged(pieces=20)[1], ['scenery only'])

    def test_maps_join_by_edges_and_lifts(self):
        way = lambda to: {'to': {'map': f'maps/{to}.map'}}
        said = {'maps': [{'map': 'maps/a.map', 'edges': [way('b'), {'to': None}], 'climbs': []}, {'map': 'maps/b.map', 'edges': [], 'climbs': []},
                         {'map': 'maps/d.map', 'edges': [way('a')], 'climbs': []}],
                'lifts': [{'line': 1, 'map': 'maps/b.map'}, {'line': 1, 'map': 'maps/c.map'}]}
        self.assertEqual(grid.connected({'a'}, said), {'a', 'b', 'c'})

    def test_every_fault_is_named(self):
        why = ' '.join(self.judged(step=70, share=0, twin='3,4', broken=2, gone=1, pieces=9, people=3, mute=2, disguised=4)[1])
        for word in ('step of 1.0 m', 'the same as 3,4', '2 doors', '1 models', 'no way in', '2 of 3 people without a word', '4 animals', 'without a path'): self.assertIn(word, why)


class Archive(unittest.TestCase):
    def test_names_and_places(self):
        folder, name, raw = b'meshes\\a\0', b'b.nif\0', b'textures\\x\\y.dds'
        lists = struct.pack('<QII', 1, 1, 0) + bytes([len(folder)]) + folder + struct.pack('<QII', 2, len(raw), 0) + name
        with tempfile.TemporaryDirectory() as place:
            path = Path(place) / 'one.bsa'
            path.write_bytes(struct.pack('<4s8I', b'BSA\0', 104, 36, 3, 1, 1, len(folder), len(name), 0) + lists + raw)
            files, titled = grid.archive(path)
        self.assertEqual((files, titled), ({'meshes\\a\\b.nif': (0, len(raw), False)}, False))
        self.assertEqual(grid.pictures(raw), {'textures\\x\\y.dds'})


if __name__ == '__main__': unittest.main()
