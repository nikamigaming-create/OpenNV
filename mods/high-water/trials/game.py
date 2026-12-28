"""Holds one flat New Vegas open for a trial and talks to it.

It stands on two tools that exist: ``flat_game`` of the T4WVR project, which makes a Mod Organizer folder of links and a window that
needs no focus, and the wire of the vault, which takes orders as files. The game never touches the owner's saves or profiles.

    with Game({'World': folder}, ['HWTrial.esp'], minutes=15) as game:
        game.enter('HWTrial', x, y, z)
        game.ask('player.GetPos X')
Run it from a terminal and through lane.sh.
"""
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

T4WVR = Path('D:/code/ttwvr-seated-controls')
sys.path[:0] = [str(T4WVR / 'tests'), str(T4WVR)]
import flat_game as flat

SCRATCH = Path(__file__).resolve().parents[3] / 'local/high-water'
WIRE_PLUGIN = Path('D:/code/OpenNV/local/game-wire/mod')
WIRE = SCRATCH / 'wire'
MAIN_MENU, FRESH = '1013', 2          # the menu's number; seconds after which the game's word is old


class Game:
    def __init__(self, mods, plugins, minutes, size=(1600, 900)):
        self.mods, self.plugins, self.minutes, self.size = mods, plugins, minutes, size
        flat.HOME = flat.ROOT / 'work/high-water-game'

    def __enter__(self):
        import shutil
        shutil.rmtree(WIRE, ignore_errors=True)
        for name in ('in', 'out'): (WIRE / name).mkdir(parents=True)
        flat.clean(flat.HOME)
        flat.organizer('new-vegas', {'Wire': WIRE_PLUGIN, **self.mods}, self.plugins, {}, {}, size=self.size)
        self.player = threading.Thread(target=flat.play, args=('new-vegas', self.minutes, lambda line, number: None), kwargs={'OPENNV_WIRE': str(WIRE)}, daemon=True)
        self.player.start()
        return self

    def __exit__(self, *_):
        for number in {self.state().get('process'), *map(str, flat.games())} - {None}:
            subprocess.run(['taskkill', '/F', '/PID', number], capture_output=True)
        self.player.join(60)
        flat.clean(flat.HOME)

    def state(self):
        """What the game last said about itself."""
        try: return dict(line.split(' ', 1) for line in (WIRE / 'state.txt').read_text(errors='replace').splitlines() if ' ' in line)
        except OSError: return {}

    def alive(self):
        try: return time.time() - (WIRE / 'state.txt').stat().st_mtime < FRESH
        except OSError: return False

    def until(self, true, seconds):
        """Waits for something to become true, and says whether it did."""
        end = time.time() + seconds
        while time.time() < end:
            if true(): return True
            time.sleep(.2)
        return False

    def _order(self, kind, text, seconds=15):
        name = f'{time.time_ns()}.txt'
        fresh, answer = WIRE / 'in' / (name + '.new'), WIRE / 'out' / name
        fresh.write_bytes(f'{kind}\n{text}\n'.encode('cp1252'))
        os.replace(fresh, WIRE / 'in' / name)
        if not self.until(answer.exists, seconds): return 'no answer'
        said = answer.read_text(errors='replace').strip()
        answer.unlink()
        return said

    def run(self, body, declared=''):
        """Runs lines of a script. ``declared``: its variables."""
        return self._order('script', f'{declared}\nbegin function {{}}\n{body}\nSetFunctionValue 1\nend')

    def answer(self, body, declared=''):
        """Runs lines of a script that set their own answer with SetFunctionValue."""
        return self._order('script', f'{declared}\nbegin function {{}}\n{body}\nend')

    def ask(self, value): return self._order('script', f'begin function {{}}\nSetFunctionValue ({value})\nend')
    def number(self, value): return float(self.ask(value))
    def console(self, line): return self._order('console', line)

    def picture(self, path):
        """What the game has drawn at this moment."""
        from PIL import Image
        raw, path = WIRE / 'sight.bmp', Path(path)
        said = self._order('picture', str(raw))
        if said != 'taken': return said
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.open(raw).convert('RGB').save(path, quality=92)
        raw.unlink()
        return path

    def enter(self, world, x, y, z):
        """From the start menu straight into a world."""
        if not self.until(lambda: self.alive() and self.state().get('main_menu') == '1', 150): raise SystemExit('The main menu never came')
        time.sleep(6)
        self.run(f'player.MoveToCell {world} {x} {y} {z}')
        if not self.until(lambda: self.alive() and self.state().get('main_menu') == '0' and self.state().get('loading') == '0' and self.state().get('cell') != 'no form', 90): raise SystemExit(f'Never arrived in {world}: {self.state()}')
        time.sleep(3)
        self.close_messages()
        self.run('SetInCharGen 0\nEnablePlayerControls\nplayer.SetAV Speedmult 100')

    def close_messages(self):
        """The add-ons explain themselves in boxes that stop everything."""
        while self.until(lambda: self.state().get('message') == '1', 2):
            self.run('CloseActiveMenu')
            time.sleep(.5)
