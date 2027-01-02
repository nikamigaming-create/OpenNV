"""The player's launcher waits for a running test and says so."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASH = Path(os.environ['ProgramFiles']) / 'Git/bin/bash.exe'


class Wait(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        (self.home / 'launcher').mkdir()
        (self.home / 'launcher/playtest.py').write_text("print('PLAYED')", encoding='utf-8')
        self.lane = self.home / 'lane'
        self.env = dict(os.environ, LANE_DIR=self.lane.as_posix(), PC_TURN_TOOL=(self.home / 'no-turn.py').as_posix())

    def launch(self, before=''):
        script = f'{before}\nexec bash "{(HERE / "player.sh").as_posix()}"'
        return subprocess.run([BASH, '-c', script], cwd=self.home, env=self.env, capture_output=True, text=True, timeout=60)

    def test_opens_at_once_when_nothing_runs(self):
        done = self.launch()
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertNotIn('is using the PC', done.stdout)
        self.assertIn('PLAYED', done.stdout)

    def test_says_what_it_waits_for_and_then_opens(self):
        done = self.launch('mkdir -p "$LANE_DIR.running"; (echo $BASHPID > "$LANE_DIR.running/pid"; sleep 3; '
                           'rm -r "$LANE_DIR.running") > /dev/null 2>&1 &\nsleep 1')
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.count('A test game is using the PC'), 1)
        self.assertLess(done.stdout.index('is using the PC'), done.stdout.index('PLAYED'))
        self.assertFalse(Path(f'{self.lane}.running').exists())
        self.assertEqual(list(self.lane.iterdir()), [])

    def stopped_test(self, listed):
        self.env['GAME_LIST'] = 'echo ' + listed
        return self.launch('mkdir -p "$LANE_DIR.running"; (echo $BASHPID > "$LANE_DIR.running/pid")')

    def test_a_stopped_test_does_not_keep_the_player_out(self):
        done = self.stopped_test('explorer.exe')
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn('PLAYED', done.stdout)

    def test_a_game_that_a_stopped_test_left_open_is_named(self):
        done = self.stopped_test('FalloutNV.exe')
        self.assertEqual(done.returncode, 1)
        self.assertIn('left its game open', done.stderr)
        self.assertNotIn('PLAYED', done.stdout)


if __name__ == '__main__':
    unittest.main()
