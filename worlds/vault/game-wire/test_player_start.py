import unittest

import player_start


class TitleFocus(unittest.TestCase):
    def test_only_acknowledge_single_ok(self):
        self.assertTrue(player_start.informational([' Ok ']))
        for prompt in ([], ['Yes'], ['OK', 'Cancel'], ['ok', 'ok'], ['Mojave', 'Capital']):
            self.assertFalse(player_start.informational(prompt))

    def test_physical_backbuffer_point_from_menu_units(self):
        rows = ['Quit', 'Downloadable Content', 'Credits', 'Settings', 'Load', 'New', 'Continue', '', '']
        panel = [1277, 312, 400, 336]
        self.assertEqual(player_start.position(rows, panel, [3840, 2160]), (3665, 864, 5))
        for invalid in (rows[:4], ['New', *rows], ['']+rows):
            with self.assertRaises(RuntimeError):
                player_start.position(invalid, panel, [3840, 2160])
        for rect in ([0, 0, -999, 1], [3600, 300, 40, 50], [1, 2, float('nan'), 4]):
            with self.assertRaises(RuntimeError):
                player_start.position(rows, rect, [3840, 2160])


if __name__ == '__main__':
    unittest.main()
