"""Read back the quarters' teleport pairs and navigation entries."""
import struct
import unittest

import quarters as q
import walk


def records(data):
    at = 0
    while at < len(data):
        kind, length = struct.unpack_from('<4sI', data, at)
        if kind == b'GRUP':
            at += 24
            continue
        number = struct.unpack_from('<I', data, at + 12)[0]
        yield kind, number, data[at + 24:at + 24 + length]
        at += 24 + length


def fields(data):
    at = 0
    while at < len(data):
        kind, size = struct.unpack_from('<4sH', data, at)
        at += 6
        yield kind, data[at:at + size]
        at += size


class Quarters(unittest.TestCase):
    def test_doors_and_paths(self):
        _, mess, dorm, first, second = q.made()
        doors = {}
        gates = {}
        for kind, number, data in records(mess + dorm):
            entry = dict(fields(data))
            if b'XTEL' in entry:
                doors[number] = struct.unpack_from('<I', entry[b'XTEL'])[0]
            if kind == b'NAVM':
                cell, _, count = struct.unpack_from('<3I', entry[b'DATA'])
                for door, triangle, _ in struct.iter_unpack('<IHH', entry[b'NVDP']):
                    self.assertLess(triangle, count)
                    gates[door] = cell
        self.assertEqual(doors, {q.FROM_HALL: q.TO_MESS, q.TO_BUNKS: q.FROM_BUNKS,
                                 q.FROM_BUNKS: q.TO_BUNKS})
        self.assertEqual(gates, {q.FROM_HALL: q.MESS, q.TO_BUNKS: q.MESS, q.FROM_BUNKS: q.BUNKS})
        index, = records(walk.index([first, second]))
        self.assertEqual(index[:2], (b'NAVI', 0x14B92))
        self.assertEqual([kind for kind, _ in fields(index[2])],
                         [b'NVER', b'NVMI', b'NVMI', b'NVCI', b'NVCI'])

    def test_corner_contact_is_not_a_path(self):
        with self.assertRaisesRegex(ValueError, 'Disconnected'):
            q.floor(1, 2, [(0, 0, 1, 1), (1, 1, 2, 2)], [])

    def test_door_outside_aisle_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'off the floor'):
            q.floor(1, 2, [(0, 0, 2, 2)], [(3, (-1, 0, 0))])


if __name__ == '__main__':
    unittest.main()
