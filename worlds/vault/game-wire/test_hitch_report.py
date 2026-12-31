import struct
import unittest

import hitch_report


class HitchReport(unittest.TestCase):
    def test_places_are_named_by_the_function_they_lie_in(self):
        code = b'\xcc' * 16 + b'\x55\x8b\xec' + b'\x90' * 28 + b'\xc3' + b'\x55\x8b\xec' + b'\x90' * 13
        begins = hitch_report.functions(code, 0x401000)
        self.assertEqual(begins, [0x401010, 0x401030])
        self.assertEqual(hitch_report.named('FalloutNV.exe+1018', begins), '00401010')
        self.assertEqual(hitch_report.named('d3d9.dll+18', begins), 'd3d9.dll')

    def test_a_function_twice_on_one_stack_counts_once(self):
        found = hitch_report.frames('frame 40\nd3d9.dll+1 FalloutNV.exe+1018 FalloutNV.exe+1019\nFalloutNV.exe+1018\n')
        whole, own = hitch_report.shares(found, [0x401010])
        self.assertEqual(whole['00401010'], 40)
        self.assertEqual(own, {'d3d9.dll': 20, '00401010': 20})


if __name__ == '__main__':
    unittest.main()
