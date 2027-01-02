import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import switch_save as bridge


class RoundTrip(unittest.TestCase):
    def setUp(self):
        self.local = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.folder = self.local / 'opennv-round-trip-test'
        self.folder.mkdir()
        self.mod = self.local / 'mod'
        land = self.mod / 'NVSE/Plugins/OpenNVSmoothLand.dll'
        land.parent.mkdir(parents=True)
        land.write_bytes(b'same dll')
        land.with_suffix('.ini').write_bytes(b'same settings')
        self.profile = self.local / 'private-wire-first/organizer/profiles/ttw'
        (self.profile / 'saves').mkdir(parents=True)
        for n in ('loadorder.txt', 'plugins.txt'):
            (self.profile / n).write_text('mod.esm')
        self.enterContext(patch.dict(os.environ, FC_WIRE_LOCAL=str(self.local),
                           FC_ROUND_TRIP=str(self.folder), FC_ROUND_LEG='flat-out'))
        self.enterContext(patch.object(bridge.stream_wire, 'RENDERER', False))
        bridge.prepare(self.profile, self.mod)
        self.files = bridge.pair(self.folder, 'FromFlat')
        for p in self.files:
            p.write_bytes(p.name.encode() * 80)
        (self.folder / 'FromFlat.json').write_text(json.dumps({'hash': {p.suffix: bridge.digest(p) for p in self.files}}))
        os.environ['FC_ROUND_LEG'] = 'stereo'
        bridge.stream_wire.RENDERER = True

    def test_pair_transfers_once(self):
        bridge.prepare(self.profile, self.mod)
        for p in self.files:
            self.assertEqual((self.profile / 'saves' / p.name).read_bytes(), p.read_bytes())
        with self.assertRaises(FileExistsError):
            bridge.prepare(self.profile, self.mod)

    def test_pair_rejects_changed_cosave(self):
        self.files[1].write_bytes(b'changed')
        with self.assertRaises(RuntimeError):
            bridge.prepare(self.profile, self.mod)

    def test_rejects_changed_order_or_shared_code(self):
        for path in (self.profile / 'loadorder.txt', self.profile / 'plugins.txt',
                     self.mod / 'NVSE/Plugins/OpenNVSmoothLand.dll', self.mod / 'NVSE/Plugins/OpenNVSmoothLand.ini'):
            old = path.read_bytes()
            path.write_bytes(b'changed')
            with self.assertRaises(RuntimeError):
                bridge.prepare(self.profile, self.mod)
            path.write_bytes(old)

    def test_private_boundary(self):
        with self.assertRaises(RuntimeError):
            bridge.prepare(self.profile.parent, self.mod)
        with patch.dict(os.environ, FC_ROUND_TRIP=str(self.local)):
            with self.assertRaises(RuntimeError):
                bridge.prepare(self.profile, self.mod)

    def test_compare(self):
        expected = dict(position=[1, 1, 1], cell='a', items={'thing': 1}, hp=23, quest=10, cosave=73.25)
        self.assertEqual(bridge.compare(expected, dict(expected, position=[1, 5, 4])), 5)
        for diff in (dict(position=[1, 1, 22]), dict(position=[1, 1, float('nan')]),
                     dict(items={'thing': 2}), dict(items={'other': 1}), dict(quest=0), dict(hp=0),
                     dict(cell='b'), dict(cosave=0), dict(cosave=94.5)):
            with self.subTest(diff=diff), self.assertRaises(RuntimeError):
                bridge.compare(expected, dict(expected, **diff))


if __name__ == '__main__':
    unittest.main()
