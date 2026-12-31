"""Non-game checks behind the two squad maps and classic quest inventory."""
import importlib
import struct
from types import SimpleNamespace
import unittest

from worlds.tests import compare_squad_maps as maps


def mesh(external, target):
    points = ((0, 0, 0), (70, 0, 0), (0, 70, 0))
    return {
        b'NVER': struct.pack('<I', 11),
        b'DATA': struct.pack('<6I', 100, 3, 1, int(external), 0, 0),
        b'NVVX': b''.join(maps.POINT.pack(*p) for p in points),
        b'NVTR': maps.TRIANGLE.pack(0, 1, 2, 0 if external else -1, -1, -1, int(external)),
        b'NVEX': maps.EXTERNAL.pack(0, target, 0) if external else b'',
    }


class MappedGround(unittest.TestCase):
    def test_counts_connected_paths_across_cells_and_keeps_islands_separate(self):
        floors = {}
        for form, target in ((1, 2), (2, 1), (3, 0)):
            floors.update(maps.triangles(form, mesh(bool(target), target)))
        self.assertEqual(maps.survey(floors), dict(
            triangles=3, islands=2, metres=[1., 1.], floor_m2=1.5, largest_m2=1.0))

    def test_unknown_versions_broken_links_and_bad_counts_cannot_earn_credit(self):
        for key, value in ((b'NVER', struct.pack('<I', 12)), (b'NVVX', b''), (b'NVEX', b'')):
            with self.subTest(key=key), self.assertRaises(ValueError):
                list(maps.triangles(1, {**mesh(True, 2), key: value}))
        floors = dict(maps.triangles(1, mesh(True, 2)))
        with self.assertRaises(ValueError):
            maps.survey(floors)
        floors.update(maps.triangles(2, mesh(False, 0)))
        with self.assertRaises(ValueError):
            maps.survey(floors)


class JournalPaths(unittest.TestCase):
    def test_writer_index_matches_full_scan_with_repeated_distinct_and_unrelated_sets(self):
        probe = importlib.import_module('worlds.tests.prove-old-quests')
        land = probe.World.__new__(probe.World)
        ops = [SimpleNamespace(sets=row) for row in (
            (), ((7, 1),), ((8, 1), (7, 1), (7, 2)), ((9, 2),), ((7, 3),))]
        land.plugin = SimpleNamespace(operators=ops)
        land.reach = SimpleNamespace(sum=lambda e: {e})
        for form in (7, 8, 9, 10):
            for value in (1, 2, 3):
                expected = [op for op in ops if land.brings(op, form, '==', value)]
                actual = [op for op in land.operators_by_form.get(form, ()) if land.brings(op, form, '==', value)]
                self.assertEqual(actual, expected)
