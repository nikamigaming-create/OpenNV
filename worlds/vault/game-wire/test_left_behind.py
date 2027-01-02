"""A run that was ended from outside leaves its folder. The next one removes it, and nothing behind its links."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'tests'))
import flat_game
import left_behind


class Sweep(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.mod = self.home / 'mod'
        self.mod.mkdir()
        (self.mod / 'kept.txt').write_text('mine')

    def scratch(self, name, number):
        root = self.home / f'private-wire-{name}'
        (root / 'organizer/mods').mkdir(parents=True)
        subprocess.run(['cmd', '/c', 'mklink', '/J', str(root / 'organizer/mods/Linked'), str(self.mod)], check=True, capture_output=True)
        if number:
            (root / 'run.txt').write_text(str(number))
        return root

    def test_only_what_an_ended_run_left_goes(self):
        ended = subprocess.Popen([sys.executable, '-c', ''])
        ended.wait()
        left, running, unsigned = self.scratch('left', ended.pid), self.scratch('running', os.getpid()), self.scratch('unsigned', None)
        left_behind.sweep(self.home, flat_game.clean)
        self.assertFalse(left.exists())
        self.assertTrue(running.exists())
        self.assertTrue(unsigned.exists())
        self.assertEqual((self.mod / 'kept.txt').read_text(), 'mine')
        for root in (running, unsigned):                                # the folder is removed without what is behind the links
            os.rmdir(root / 'organizer/mods/Linked')


if __name__ == '__main__':
    unittest.main()
