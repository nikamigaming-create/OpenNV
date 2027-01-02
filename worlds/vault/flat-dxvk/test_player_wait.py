"""The player's launcher waits for a running test and says so."""
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASH = Path(os.environ['ProgramFiles']) / 'Git/bin/bash.exe'
LINE = Path(os.environ.get('LANE_SCRIPT', HERE.parent / 'bench/lane.sh'))
CLOSING = 'is being closed for you'
# Like a test run: a program that starts another one, which starts the game. Nobody tidies up after them.
RUN = '''import subprocess, sys, time
if len(sys.argv) > 1: subprocess.Popen([sys.executable, sys.argv[0], *sys.argv[2:]])
else: open('game.txt', 'w').write(str(__import__('os').getpid()))
time.sleep(60)
'''
LIST = '''read -r number < game.txt && tasklist.exe //FI "PID eq $number" //NH | grep -q " $number " && echo FalloutNV.exe
'''


class Wait(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        (self.home / 'launcher').mkdir()
        (self.home / 'launcher/playtest.py').write_text("print('PLAYED')", encoding='utf-8')
        self.lane = self.home / 'lane'
        self.env = dict(os.environ, LANE_DIR=self.lane.as_posix(), PC_TURN_TOOL=(self.home / 'no-turn.py').as_posix(),
                        PC_TURN_FILE=(self.home / 'turn.json').as_posix(), GAME_LIST='echo explorer.exe')

    def launch(self, before=''):
        script = f'{before}\nexec bash "{(HERE / "player.sh").as_posix()}"'
        return subprocess.run([BASH, '-c', script], cwd=self.home, env=self.env, capture_output=True, text=True, timeout=60)

    def test_opens_at_once_when_nothing_runs(self):
        done = self.launch()
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertNotIn(CLOSING, done.stdout)
        self.assertIn('PLAYED', done.stdout)

    def test_says_what_it_waits_for_and_then_opens(self):
        done = self.launch('mkdir -p "$LANE_DIR.running"; (echo $BASHPID > "$LANE_DIR.running/pid"; sleep 3; '
                           'rm -r "$LANE_DIR.running") > /dev/null 2>&1 &\nsleep 1')
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.count(CLOSING), 1)
        self.assertLess(done.stdout.index(CLOSING), done.stdout.index('PLAYED'))
        self.assertFalse(Path(f'{self.lane}.running').exists())
        self.assertEqual(list(self.lane.iterdir()), [])

    def stopped_test(self, listed):
        self.env.update(GAME_LIST='echo ' + listed, CLOSING_SECONDS='2')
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

    def test_waits_for_the_game_of_an_ended_test_to_close(self):
        (self.home / 'list.sh').write_text('[ $(date +%s) -lt $(cat closes.txt) ] && echo FalloutNV.exe\n', encoding='utf-8', newline='\n')
        self.env['GAME_LIST'] = 'bash list.sh'
        done = self.launch('echo $(($(date +%s) + 3)) > closes.txt')
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertLess(done.stdout.index(CLOSING), done.stdout.index('PLAYED'))

    def test_a_game_that_is_already_open_is_named(self):
        self.env.update(GAME_LIST='echo FalloutNV.exe', CLOSING_SECONDS='2')
        done = self.launch()
        self.assertEqual(done.returncode, 1)
        self.assertIn('already open', done.stderr)
        self.assertNotIn('PLAYED', done.stdout)
        self.assertFalse(Path(f'{self.lane}.running').exists())

    @unittest.skipUnless('player_waits' in LINE.read_text(encoding='utf-8'), 'this lane.sh does not end a run for the player yet')
    def test_a_running_test_ends_and_the_game_opens_within_seconds(self):
        (self.home / 'run.py').write_text(RUN, encoding='utf-8')
        (self.home / 'list.sh').write_text(LIST, encoding='utf-8', newline='\n')
        self.env['GAME_LIST'] = 'bash list.sh'
        with open(self.home / 'line.log', 'w') as log:
            line = subprocess.Popen([BASH, '-c', f'exec bash "{LINE.as_posix()}" 17 1 python run.py one'], cwd=self.home, env=self.env, stdout=log, stderr=log)
            try:
                until = time.monotonic() + 30
                while not (self.home / 'game.txt').is_file():
                    self.assertLess(time.monotonic(), until, 'the stand-in game never started')
                    time.sleep(.1)
                began = time.monotonic()
                done = self.launch()
                took = time.monotonic() - began
            finally:
                line.wait(timeout=90)
        print('The player got in after', round(took, 1), 's', flush=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn('PLAYED', done.stdout)
        self.assertIn('stopped for the player', (self.home / 'line.log').read_text())
        self.assertLess(took, 15)
        self.assertEqual(list(self.lane.iterdir()), [])


if __name__ == '__main__':
    unittest.main()
