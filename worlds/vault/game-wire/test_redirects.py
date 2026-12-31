import struct
import unittest

import redirects


class Redirects(unittest.TestCase):
    def test_a_new_jump_is_one_change_with_its_target(self):
        before = bytearray(range(1, 201)) * 60
        now = bytearray(before)
        now[5000:5005] = b'\xe9' + struct.pack('<i', 0x1000)
        (start, end), = redirects.changes(bytes(before), bytes(now))
        self.assertEqual(redirects.target_of(bytes(now), 0x401000, start, end), ('jump', 0x401000 + 5005 + 0x1000))

    def test_a_call_whose_opcode_stayed_is_still_found(self):
        before = b'\x90' * 16 + b'\xe8' + struct.pack('<i', 0x20) + b'\x90' * 16
        now = b'\x90' * 16 + b'\xe8' + struct.pack('<i', 0x12345678) + b'\x90' * 16
        (start, end), = redirects.changes(before, now)
        self.assertEqual(redirects.target_of(now, 0, start, end), ('call', 21 + 0x12345678))

    def test_unchanged_code_and_distant_changes(self):
        self.assertEqual(list(redirects.changes(b'a' * 9000, b'a' * 9000)), [])
        now = bytearray(b'a' * 9000)
        now[10] = now[8000] = 0
        self.assertEqual(list(redirects.changes(b'a' * 9000, bytes(now))), [(10, 11), (8000, 8001)])


if __name__ == '__main__':
    unittest.main()
