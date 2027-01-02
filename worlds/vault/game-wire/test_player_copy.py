import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

with mock.patch.dict(sys.modules, flat_game=mock.MagicMock()):
    import profile_trial


class PlayerCopy(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.folder = Path(scratch.name)
        (self.folder / 'profile/saves').mkdir(parents=True)

    def order(self, *names):
        (self.folder / 'profile/modlist.txt').write_text('# made by a tool\n' + ''.join(f'+{name}\n' for name in names))

    def test_their_own_mods_stay_in_order(self):
        self.order('OpenNV Smooth Land', 'OpenNV Headset Compatibility', 'Road', 'Town')
        self.assertEqual(profile_trial.player_copy(self.folder), ['Road', 'Town'])

    def test_another_order_is_refused(self):
        self.order('Road', 'OpenNV Smooth Land', 'OpenNV Headset Compatibility')
        with self.assertRaises(ValueError):
            profile_trial.player_copy(self.folder)

    def test_the_newest_save_comes_with_its_second_file(self):
        saves = self.folder / 'profile/saves'
        for name, age in (('old.fos', 10), ('autosave.fos', 20), ('autosave.nvse', 20), ('autosave.fos.bak', 30)):
            (saves / name).write_bytes(b'x')
            os.utime(saves / name, (age, age))
        self.assertEqual([file.name for file in profile_trial.newest_save(saves)], ['autosave.fos', 'autosave.nvse'])


if __name__ == '__main__':
    unittest.main()
