"""The great things of a scene that only some trips have can be seen from any distance, and the small ones stay in their own square."""
import struct
import unittest
from types import SimpleNamespace
from unittest import mock

from worlds.crosscountry import strewn, tunnels, whole, world
from worlds.plugin_records import fields

GREAT, SMALL = 0x11, 0x12


class FarScenes(unittest.TestCase):
    def placed(self, base, scale=1, **kw):
        scene = object.__new__(world.Scene)
        scene.r = SimpleNamespace(world=0x12010000, name='One')
        scene.terrain = None
        scene.fixed, scene.loose, scene.serial = bytearray(), world.defaultdict(bytearray), 0x2000
        scene.standing, scene.standing_when, scene.put = [], [], []
        with mock.patch.object(strewn, 'span', {GREAT: 900., SMALL: 200.}.get), mock.patch.object(tunnels, 'gone', return_value=False), \
                mock.patch.object(whole, 'upright', lambda t, b, x, y, z, yaw, pitch, roll, size: (z, yaw, pitch, roll)), \
                mock.patch.object(whole, 'seat', lambda t, b, x, y, z, yaw, pitch, roll, size: (b, z, size)):
            scene.stat(base, 100, 200, 0, scale=scale, extra=world.sub('XESP', struct.pack('<II', 7, 0)), **kw)
        return bytes(scene.fixed), {key: bytes(raw) for key, raw in scene.loose.items() if raw}

    def test_a_great_thing_is_drawn_from_afar_and_keeps_its_switch(self):
        fixed, loose = self.placed(GREAT, far=True)
        self.assertEqual((fixed, list(loose)), (b'', [(0, 0)]))         # the games keep such things in their own square too
        self.assertEqual(struct.unpack_from('<I', loose[0, 0], 8)[0], world.WHOLE_WAY)
        self.assertEqual(dict(fields(loose[0, 0][24:]))[b'XESP'], struct.pack('<II', 7, 0))

    def test_everything_else_stays_in_its_square(self):
        for base, scale, far in ((SMALL, 1, True), (GREAT, .5, True), (GREAT, 1, False)):
            fixed, loose = self.placed(base, scale, far=far)
            self.assertEqual((fixed, list(loose)), (b'', [(0, 0)]))
            self.assertEqual(struct.unpack_from('<I', loose[0, 0], 8)[0], 0)


if __name__ == '__main__':
    unittest.main()
