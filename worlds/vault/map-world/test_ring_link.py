"""Use synthetic master files to check both doors without a game installation."""
from pathlib import Path
import tempfile
import unittest

import ring_link as link
from wastes.plugin_records import body, fields, records


def source(name, model=0x04063E):
    header = link.sub('MAST', 'FalloutNV.esm') + link.sub('DATA', bytes(8))
    cell = link.rec('CELL', link.HALL, link.sub('EDID', name))
    wall = link.build.ref(0x01000C22, model, (-256, -1792, 0))
    return link.rec('TES4', 0, header, 1) + link.group('CELL', 0, cell + link.group(link.HALL, 6, wall))


class RingPatch(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.hall = Path(folder.name) / 'OpenNV.esp'
        self.ring = Path(folder.name) / 'FCRing.esp'
        self.hall.write_bytes(source('FCVault'))
        self.ring.write_bytes(source('FCRing'))

    def test_destinations(self):
        data = link.plugin(self.hall, self.ring)
        exits = {}
        for tag, key, flags, start, length, parents in records(data):
            entry = dict(fields(body(data, flags, start, length)))
            if tag == b'REFR' and b'XTEL' in entry:
                cell = next(int.from_bytes(label, 'little') for kind, label in parents if kind == 6)
                exits[key] = cell, int.from_bytes(entry[b'XTEL'][:4], 'little')
        self.assertEqual(exits, {link.INWARD: (link.HALL, link.OUTWARD),
                                 link.OUTWARD: (link.RING, link.INWARD)})

    def test_foreign_wall_is_preserved(self):
        self.hall.write_bytes(source('FCVault', 123))
        with self.assertRaisesRegex(ValueError, 'wall'):
            link.plugin(self.hall, self.ring)

    def test_reused_output_is_rejected(self):
        with self.assertRaises(FileExistsError):
            link.write(self.hall, self.ring, self.ring.parent)


if __name__ == '__main__':
    unittest.main()
