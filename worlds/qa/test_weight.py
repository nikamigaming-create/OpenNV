import struct
import unittest

from worlds.qa import weight


def strip_data(corners, strips):
    """A bare data block of strips: places only, no directions, colours or pictures."""
    row = struct.pack('<iHBBB', 0, corners, 0, 0, 1) + bytes(12 * corners) + struct.pack('<HB', 0, 0) + bytes(16) + b'\0' + bytes(6)
    row += struct.pack('<HH', sum(len(strip) - 2 for strip in strips), len(strips)) + struct.pack(f'<{len(strips)}H', *map(len, strips)) + b'\1'
    return row + b''.join(struct.pack(f'<{len(strip)}H', *strip) for strip in strips)


class Weight(unittest.TestCase):
    def test_empty_triangles_of_a_strip_do_not_count(self):
        self.assertEqual(weight.triangles_of('NiTriStripsData', strip_data(6, [(0, 1, 2, 2, 3, 3, 4, 5)])), 2)

    def test_names_of_a_set_of_pictures(self):
        row = struct.pack('<I', 3) + b''.join(struct.pack('<I', len(name)) + name for name in (b'a.dds', b'', b'b.dds'))
        self.assertEqual(list(weight.written(row)), ['a.dds', 'b.dds'])

    def test_a_square_is_weighed_with_those_around_it(self):
        costs = {'wall': (3, 100, ('brick',)), 'lamp': (1, 10, ('brick', 'glass'))}
        side = weight.CELL
        things = [('wall', 10, 10), ('wall', 2 * side + 1, 10), ('lamp', 3 * side + 1, 10)]
        found = weight.windows(things, costs, {'brick': 1000, 'glass': 50})
        self.assertEqual(found[0, 0][:3], (6, 200, 1000))           # the lamp is three squares away
        self.assertEqual(found[2, 0][:3], (7, 210, 1050))

    def test_a_model_that_cannot_be_read_is_told(self):
        self.assertIsInstance(weight.taken_apart(b'nonsense'), str)


if __name__ == '__main__':
    unittest.main()
