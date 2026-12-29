"""Receipt checks use tiny synthetic files. No art directory or game needed."""
from pathlib import Path
import sys
import tempfile
import unittest

import squad

sys.path.insert(0, str(squad.HERE.parent / 'high-water/trials'))
import miami_wire
import model_receipt as receipt
import land
from kit import models
from kit.records import placed


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.home = Path(home.name)
        self.source = self.home / 'src'
        self.art = self.home / 'mod'
        self.art.mkdir()
        self.source.mkdir()
        self.script = self.source / 'land.py'
        self.script.write_bytes(b'first')
        self.mesh = self.art / 'test.nif'
        self.mesh.write_bytes(b'test')
        self.path = self.home / receipt.RECEIPT

    def begin(self):
        return receipt.Receipt(self.source, self.art, lambda: list(self.art.glob('*.nif')))

    def test_receipt_is_opt_in_and_digest_only(self):
        initial = self.begin()
        self.assertFalse(initial.reuse)
        self.assertFalse(self.path.exists())
        initial.finish()
        saved = self.path.read_bytes()
        self.assertRegex(saved, rb'\A[a-f0-9]{64}\n\Z')
        again = self.begin()
        self.assertTrue(again.reuse)
        again.finish()
        self.assertEqual(self.path.read_bytes(), saved)
        with self.assertRaises(FileExistsError):
            initial.finish()

    def test_changed_missing_or_added_input_stops_reuse(self):
        self.begin().finish()
        original = self.path.read_bytes()
        for path in (self.mesh, self.script):
            before = path.read_bytes()
            path.write_bytes(b'X' * len(before))
            with self.assertRaisesRegex(ValueError, 'changed'):
                self.begin()
            path.unlink()
            with self.assertRaisesRegex(ValueError, 'changed'):
                self.begin()
            path.write_bytes(before)
            self.assertTrue(self.begin().reuse)
        (self.art / 'new.nif').write_bytes(b'added')
        with self.assertRaisesRegex(ValueError, 'changed'):
            self.begin()
        self.assertEqual(self.path.read_bytes(), original)

    def test_garbage_or_extra_bytes_never_overwritten(self):
        expected = self.begin().expected
        for invalid in (b'', b'x' * 65, expected[:-1], expected + b'extra'):
            self.path.write_bytes(invalid)
            with self.assertRaisesRegex(ValueError, 'malformed'):
                self.begin()
            self.assertEqual(self.path.read_bytes(), invalid)

    def test_midbuild_change_does_not_issue_a_receipt(self):
        start = self.begin()
        self.script.write_bytes(b'second')
        with self.assertRaisesRegex(RuntimeError, 'during the build'):
            start.finish()
        self.assertFalse(self.path.exists())

    def test_receipt_replaced_midbuild_fails(self):
        self.begin().finish()
        second = self.begin()
        self.path.write_bytes(b'unrelated')
        with self.assertRaisesRegex(ValueError, 'malformed'):
            second.finish()
        self.assertEqual(self.path.read_bytes(), b'unrelated')

    def test_seeded_forest_can_be_shared(self):
        swamp = land.swampland.swamp
        for placements in (swamp.trees, swamp.trees_beyond):
            rows = placements()
            self.assertIsInstance(rows, tuple)
            self.assertTrue(all(isinstance(row, tuple) for row in rows))
            self.assertIs(placements(), rows)
            self.assertEqual(rows, placements.__wrapped__())

    def test_full_output_cannot_skip_mesh_generation(self):
        target = self.home / 'new'
        with self.assertRaisesRegex(ValueError, 'temporary'):
            land.build(target, measured=object())
        self.assertFalse(target.exists())

    def measured(self, index, tiles):
        glades = land.swampland
        bounds = (-3, -2, -1), (4, 5, 6)

        def form(number):
            return index << 24 | number & 0xffffff

        catalog = models.said(land.KEY, 'Sign', 'ACTI', form(land.THINGS), bounds)
        for n, name in enumerate(land.deco.models()):
            catalog += models.said(land.KEY, name, 'STAT', form(land.TOWN + n), bounds)
        catalog += models.said(glades.KEY, 'Tree', 'STAT', form(glades.THINGS), bounds)
        for n in range(2):
            catalog += models.said(glades.KEY, f'Low{n}', 'STAT', form(glades.TILES + n), bounds)
        for n, (column, row, drift) in enumerate(tiles):
            x, y = glades.tile_center(column, row)
            catalog += placed(form(glades.SCATTERED + glades.LOW + n), form(glades.TILES + n),
                              (glades.UNIT * x + drift, glades.UNIT * y, 0))
        sample = self.art / 'synthetic'
        sample.write_bytes(catalog)
        return receipt.measurements(miami_wire.models(sample), miami_wire.records(catalog))

    def test_sparse_grid_keeps_only_measurements(self):
        tiles = [(-2, 2, 0), (5, 7, 0)]
        first = self.measured(2, tiles)
        self.assertEqual(first, self.measured(1, tiles))
        self.assertEqual(list(first.tiles), [(-2, 2), (5, 7)])
        self.assertEqual(first.city, {'Sign': ('ACTI', ((-3, -2, -1), (4, 5, 6)))})

    def test_missing_duplicate_unordered_or_off_grid_tile_fails(self):
        for tiles in ([(0, 0, 0)], [(0, 0, 0)] * 2, [(1, 0, 0), (0, 0, 0)], [(0, 0, 1), (1, 0, 0)]):
            with self.subTest(tiles=tiles), self.assertRaises(ValueError):
                self.measured(1, tiles)


if __name__ == '__main__':
    unittest.main()
