"""Scripts of one person wait beside the folder that the game reads at its start, and everybody still finds them."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from worlds.classic import waiting


class Waiting(unittest.TestCase):
    def setUp(self):
        room = tempfile.TemporaryDirectory()
        self.addCleanup(room.cleanup)
        self.data = Path(room.name)
        self.write('NVSE/Plugins/Scripts/ln_Land.txt', 'ref r = CompileScript "FCWorlds/Main.txt"')
        self.write(f'{waiting.EARLY}/Main.txt', 'Call (CompileScript "FCWorlds/On_smith.txt")\r\n')
        self.write(f'{waiting.EARLY}/On_smith.txt', 'Call (CompileScript "FCWorlds/main.txt")\r\nCall (CompileScript "FCWorlds/On_miner.txt")')
        self.write(f'{waiting.EARLY}/On_miner.txt', 'print "FCWorlds/ is no script"')

    def write(self, name, text):
        path = self.data/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode('cp1252'))

    def read(self, name): return (self.data/name).read_bytes().decode('cp1252')

    def test_only_what_the_start_names_is_read_at_the_start(self):
        self.assertEqual(waiting.wait(self.data), 2)
        self.assertEqual([p.name for p in (self.data/waiting.EARLY).iterdir()], ['Main.txt'])
        self.assertEqual(self.read(f'{waiting.EARLY}/Main.txt'), 'Call (CompileScript "../FCWorlds/On_smith.txt")\r\n')
        self.assertEqual(self.read(f'{waiting.LATER}/On_smith.txt'),
                         'Call (CompileScript "FCWorlds/main.txt")\r\nCall (CompileScript "../FCWorlds/On_miner.txt")')

    def test_a_plugin_for_this_land_finds_them_too(self):
        waiting.wait(self.data)
        road = self.data/'road'
        self.write(f'road/{waiting.EARLY}/Gate.txt', 'Call (CompileScript "FCWorlds/On_smith.txt")\nCall (CompileScript "FCWorlds/Main.txt")')
        waiting.follow(road, self.data)
        self.assertEqual(self.read(f'road/{waiting.EARLY}/Gate.txt'),
                         'Call (CompileScript "../FCWorlds/On_smith.txt")\nCall (CompileScript "FCWorlds/Main.txt")')

    def test_only_some_scripts_can_be_written_anew(self):
        before = {path.name: path.read_bytes() for path in (self.data/waiting.EARLY).iterdir()}
        waiting.wait(self.data)
        waiting.wake(self.data)
        self.assertEqual({path.name: path.read_bytes() for path in (self.data/waiting.EARLY).iterdir()}, before)
        self.write(f'{waiting.EARLY}/On_smith.txt', 'new')
        self.assertEqual(waiting.wait(self.data), 2)
        self.assertEqual(self.read(f'{waiting.LATER}/On_smith.txt'), 'new')
        self.assertEqual(self.read(f'{waiting.LATER}/On_miner.txt'), 'print "FCWorlds/ is no script"')

    def test_a_second_build_leaves_nothing_old_behind(self):
        waiting.wait(self.data)
        self.write(f'{waiting.EARLY}/Main.txt', 'Call (CompileScript "FCWorlds/On_miner.txt")')
        self.write(f'{waiting.EARLY}/On_miner.txt', 'new')
        self.assertEqual(waiting.wait(self.data), 1)
        self.assertEqual([p.name for p in (self.data/waiting.LATER).iterdir()], ['On_miner.txt'])
        self.assertEqual(self.read(f'{waiting.LATER}/On_miner.txt'), 'new')


if __name__ == '__main__':
    unittest.main()
