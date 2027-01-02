import os
from pathlib import Path
import struct
import tempfile
import unittest

import ordered_plugins as order


class OptionalOrder(unittest.TestCase):
    def test_preserves_longest_compatible_subsequence(self):
        self.assertEqual(order.corrected([1, 5, 9, 13, 17]), {})
        self.assertEqual(order.corrected([9, 13, 1, 17, 21, 19, 25]), {2: 15, 5: 23})
        self.assertEqual(order.corrected([3, 3, 7]), {1: 5})
        self.assertEqual(order.corrected([]), {})

    def test_only_the_new_copy_is_dated(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        dest = root / 'order'
        originals = root / 'input'
        originals.mkdir()
        names = ['base.esm', 'one.esp', 'two.esp', 'three.esp', 'four.esp']
        (root / 'plugins.txt').write_text('# header\n' + '\n'.join(names))
        for n, (name, stamp) in enumerate(zip(names, (10, 12, 14, 50, 16), strict=True)):
            f = originals / name
            f.write_bytes(struct.pack('<4sII', b'TES4', 0, int(n < 2)))
            seconds = 1_600_000_000 + stamp
            os.utime(f, (seconds, seconds))
        times = [f.stat().st_mtime_ns for f in originals.iterdir()]
        self.assertTrue(order.stage(root, [originals], dest))
        self.assertTrue(order.stage(root, [originals], dest))
        copied, = dest.iterdir()
        self.assertEqual(copied.name, 'four.esp')
        self.assertFalse(copied.samefile(originals / copied.name))
        self.assertEqual([f.stat().st_mtime_ns for f in originals.iterdir()], times)
        copied.write_bytes(b'bad')
        with self.assertRaises(RuntimeError):
            order.stage(root, [originals], dest)
        with self.assertRaises(ValueError):
            order.plan([originals / 'three.esp', originals / 'base.esm'])


if __name__ == '__main__':
    unittest.main()
