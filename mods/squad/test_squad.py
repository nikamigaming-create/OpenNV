"""Read the shared orders back independently of either campaign."""
import re
import struct
import tempfile
import unittest
from pathlib import Path

import squad


def read_records(block, tag):
    at = 0
    while at < len(block):
        kind, length, flags, form = struct.unpack_from('<4sIII', block, at)
        if kind != tag or flags:
            raise ValueError((kind, flags))
        at += 24
        end = at + length
        fields = []
        while at < end:
            key, size = struct.unpack_from('<4sH', block, at)
            at += 6
            fields.append((key, block[at:at + size]))
            at += size
        if at != end or at > len(block):
            raise ValueError('Truncated order')
        yield form, fields


def members(row):
    return [int.from_bytes(value, 'little') for key, value in row if key == b'LNAM']


class Orders(unittest.TestCase):
    def test_follow_and_three_orders_with_a_private_post_for_each_soldier(self):
        for first in (0x01002720, 0x04003720):
            data = squad.records(first, 'Test')
            packs = dict(read_records(data['PACK'], b'PACK'))
            lists = dict(read_records(data['FLST'], b'FLST'))
            self.assertEqual((len(packs), len(lists)), (16, 4))
            self.assertEqual(set(packs) | set(lists), set(range(first, first + 20)))
            follow, *orders = members(lists[first])
            self.assertEqual(dict(packs[follow])[b'PKDT'][4], 1)
            self.assertEqual(struct.unpack('<iIiI', dict(packs[follow])[b'PTDT']), (0, 0x14, 300, 0))
            self.assertEqual(len(orders), 3)
            assigned = {follow}
            for order, kind in zip(orders, (5, 6, 14)):
                soldiers = members(lists[order])
                self.assertEqual(len(soldiers), 5)
                for package in soldiers:
                    self.assertNotIn(package, assigned)
                    self.assertEqual(dict(packs[package])[b'PKDT'][4], kind)
                    assigned.add(package)
            self.assertEqual(assigned, set(packs))

    def test_no_forms_cross_plugin_boundaries(self):
        for start in (0, 0x01FFFFF0, 0xFF000800):
            with self.assertRaises(ValueError):
                squad.records(start, 'Test')

    def test_two_campaigns_can_ship_the_same_scripts(self):
        with tempfile.TemporaryDirectory() as tmp:
            mod = Path(tmp)
            squad.ship(mod)
            squad.ship(mod)
            folder = mod / 'nvse/user_defined_functions'
            startup = mod / 'nvse/plugins/scripts/gr_FCSquad.txt'
            self.assertTrue(startup.is_file())
            for script in [startup, *folder.rglob('*.txt')]:
                text = script.read_text(encoding='utf8')
                for call in re.findall(r'CompileScript "([^"]+)"', text):
                    self.assertTrue((folder / call).is_file(), (script.name, call))
                self.assertNotRegex(text, r'HighWater\.esp|FCTactics\.esp')
            join = (folder / 'FCSquad/Join.txt').read_text()
            self.assertLess(join.index('!(Call rCall rWho rWho)'), join.index('AuxVarSetRef "_FCSquad"'))


if __name__ == '__main__':
    unittest.main()
