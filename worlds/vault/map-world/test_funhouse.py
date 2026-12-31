"""Verify machine placement, ownership and the master breaker without a game."""
from pathlib import Path
import struct
import tempfile
import unittest

import arcade_link
import funhouse
from wastes.crosscountry.records import group, rec, sub
from wastes.plugin_records import body, fields, records


def master(kind, rows):
    header = sub('MAST', 'FalloutNV.esm') + sub('DATA', bytes(8))
    return rec('TES4', 0, header, 1) + group(kind, 0, rows)


class Funhouse(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.hall = Path(directory.name) / 'OpenNV.esp'
        self.pinball = Path(directory.name) / 'FCPinball.esp'
        _, room, _ = funhouse.made()
        self.hall.write_bytes(master('CELL', room))
        self.pinball.write_bytes(master('ACTI', b''.join(
            rec('ACTI', 0x01000000 | k, sub('EDID', name + b'\0'))
            for k, name in arcade_link.ACTIVATORS.items())))

    def test_separate_machines_with_clear_fronts(self):
        data = arcade_link.plugin(self.hall, self.pinball)
        placed = {}
        for kind, number, flags, offset, size, _ in records(data):
            if kind == b'REFR':
                self.assertTrue(flags & 0x400)
                row = dict(fields(body(data, flags, offset, size)))
                placed[number] = int.from_bytes(row[b'NAME'], 'little')
                x, y, z, *angles = struct.unpack('<6f', row[b'DATA'])
                self.assertEqual((z, *angles), (0, 0, 0, 0))
                self.assertLess(abs(x) + 50, 320)
                self.assertLess(y + 123, 320)
                self.assertGreater(y - 122, 0)
        self.assertEqual(placed, {0x03000810: 0x02000800,
                                  0x03000811: 0x02000806,
                                  0x03000812: 0x02000807})
        self.assertGreaterEqual(min(b[1] - a[1] for a, b in
                                    zip(funhouse.MACHINES, funhouse.MACHINES[1:])), 100)

    def test_missing_boxers_cannot_open(self):
        self.pinball.write_bytes(self.pinball.read_bytes().replace(b'ScrapBoxers', b'OtherBoxers'))
        with self.assertRaisesRegex(ValueError, '000807'):
            arcade_link.plugin(self.hall, self.pinball)

    def test_guests_and_lamps_have_one_disabled_parent(self):
        data = self.hall.read_bytes()
        linked = []
        for kind, number, flags, offset, size, _ in records(data):
            row = dict(fields(body(data, flags, offset, size)))
            if number == funhouse.POWER:
                self.assertTrue(flags & 0x800)
            if b'XESP' in row:
                self.assertEqual(struct.unpack('<II', row[b'XESP']), (funhouse.POWER, 0))
                linked.append(kind)
        self.assertCountEqual(linked, [b'ACHR', b'ACHR', b'REFR', b'REFR'])

    def test_pendant_mounts_meet_the_ceiling_and_light_the_floor_below(self):
        data = self.hall.read_bytes()
        fixtures = {}
        bulbs = {}
        for kind, number, flags, offset, size, _ in records(data):
            if kind != b'REFR':
                continue
            row = dict(fields(body(data, flags, offset, size)))
            x, y, z, *_ = struct.unpack('<6f', row[b'DATA'])
            if int.from_bytes(row[b'NAME'], 'little') == 0x09AF5F:
                fixtures[x, y] = z
            elif b'XESP' in row:
                bulbs[x, y] = z
        self.assertEqual(len(fixtures), 2)
        self.assertEqual(fixtures.keys(), bulbs.keys())
        for point, height in fixtures.items():
            self.assertEqual(height, 224)
            self.assertLess(bulbs[point], height - 42)
            self.assertGreater(bulbs[point], 140)


if __name__ == '__main__':
    unittest.main()
