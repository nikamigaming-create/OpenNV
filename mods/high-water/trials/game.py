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
OWN_WIRE = SCRATCH / 'wire-src/mod'                 # a copy that also writes down who called when the game breaks
WIRE_PLUGIN = OWN_WIRE if OWN_WIRE.exists() else Path('D:/code/OpenNV/local/game-wire/mod')
WIRE = SCRATCH / 'wire'
# The window lies outside the screen, out of the way and out of reach of a click. The wire films and photographs what the game draws, wherever that is.
ASIDE = ('iPresentInterval', 0), ('iLocation X', -6000), ('iLocation Y', 0)
# The game's own best water.
WATER = (('bUseWaterReflections', 1), ('bUseWaterDepth', 1), ('bUseWaterDisplacements', 1), ('bAutoWaterSilhouetteReflections', 0), ('iWaterReflectWidth', 1024), ('iWaterReflectHeight', 1024), ('bForceHighDetailReflections', 1), ('bUseWaterHiRes', 1), ('bUseWaterReflectionBlur', 0))
MAIN_MENU, FRESH = '1013', 2          # the menu's number; seconds after which the game's word is old


def said(what, value): print(f'{what}: {value}', flush=True)


def wait_for(true, seconds):
    """Waits for something to become true, and says whether it did."""
    end = time.time() + seconds
    while time.time() < end:
        if true(): return True
        time.sleep(.2)
    return False


def the(name):
    """How a script says the thing that ``Game.place`` has put down. The game knows no function that takes the number of a form."""
    return f'player.AuxVarGetRef "{name}"'


class Game:
    def __init__(self, mods, plugins, minutes, size=(1920, 1080), settings=()):
        """``settings``: names and values to change in the game's settings files."""
        self.mods, self.plugins, self.minutes, self.size, self.settings = mods, plugins, minutes, size, settings
        flat.HOME = flat.ROOT / 'work/high-water-game'

    def __enter__(self):
        import shutil
        shutil.rmtree(WIRE, ignore_errors=True)
        for name in ('in', 'out'): (WIRE / name).mkdir(parents=True)
        flat.clean(flat.HOME)
        flat.organizer('new-vegas', {'Wire': WIRE_PLUGIN, **self.mods}, self.plugins, {}, {}, size=self.size, wishes=(*ASIDE, *self.settings))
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

    def runs(self):
        """Whether its process still exists, however silent it is."""
        number = self.state().get('process', '0')
        return number in subprocess.run(['tasklist', '/FI', f'PID eq {number}', '/NH'], capture_output=True, text=True).stdout

    def until(self, true, seconds):
        return wait_for(true, seconds)

    def _order(self, kind, text, seconds=15):
        name = f'{time.time_ns()}.txt'
        fresh, answer = WIRE / 'in' / (name + '.new'), WIRE / 'out' / name
        fresh.write_bytes(f'{kind}\n{text}\n'.encode('cp1252'))
        os.replace(fresh, WIRE / 'in' / name)
        if not self.until(answer.exists, seconds):
            if not self.runs(): raise SystemExit('The game is gone')
            return 'no answer'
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
    def place(self, base, far=200):
        """Puts something new beside the player and gives the name under which scripts find it: ``the(name)``."""
        name = f'*Thing{time.time_ns()}'
        said = self.answer(f'let rNew := player.PlaceAtMe ({base}) 1 {far}\nplayer.AuxVarSetRef "{name}" rNew\nSetFunctionValue rNew', 'ref rNew')
        if not said.startswith('form'): raise ValueError(f'{base} was not placed: {said}')
        return name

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

    def enter(self, world, x, y, z, before=''):
        """From the start menu straight into a world. ``before``: lines of a script that run first."""
        if not self.until(lambda: self.alive() and self.state().get('main_menu') == '1', 150): raise SystemExit('The main menu never came')
        time.sleep(6)
        self.run(f'{before}\nplayer.MoveToCell {world} {x} {y} {z}')
        if not self.until(lambda: self.alive() and self.state().get('main_menu') == '0' and self.state().get('loading') == '0' and self.state().get('cell') != 'no form', 90): raise SystemExit(f'Never arrived in {world}: {self.state()}')
        (WIRE / 'world').write_text(world)
        time.sleep(3)
        self.close_messages(quiet=12)
        self.run('SetInCharGen 0\nEnablePlayerControls\nplayer.SetAV Speedmult 100')
        self.run('SetNumericGameSetting iXPBase 1000000')                         # nobody rises a level: the page for that stops the game
        self.run('SetNumericINISetting "fAutoVanityModeDelay:Camera" 99999')      # or the camera walks round a player who touches nothing

    def move(self, world, x, y, z):
        """From one world into another. The game never says a world's name, but the place tells it. A jump inside one world would leave
        the ground there unloaded, so that goes by way of another."""
        last = WIRE / 'world'
        if last.exists() and last.read_text() == world and not self._jump(*(('HWMiami', 0, 0, 840) if world != 'HWMiami' else ('HWGlades', 0, 0, 700))): return False
        last.write_text(world)
        return self._jump(world, x, y, z)

    def _jump(self, world, x, y, z):
        self.run(f'player.MoveToCell {world} {x} {y} {z}')
        near = lambda state: abs(float(state.get('x', 1e9)) - x) < 400 and abs(float(state.get('y', 1e9)) - y) < 400
        if not self.until(lambda: self.state().get('loading') == '0' and self.state().get('cell') != 'no form' and near(self.state()), 40): return False
        self.awake()
        return True

    def awake(self):
        """Closes a menu that lies over the game. Behind a menu time stands still, scripts go on answering, and a trial would count things
        that never happened."""
        for _ in range(5):
            if self.state().get('any_menu') == '0': return
            self.run('CloseActiveMenu 1')
            time.sleep(.7)
        raise SystemExit(f'A menu lies over the game and does not close: {self.state()}')

    def close_messages(self, quiet=2):
        """The add-ons explain themselves in boxes that stop everything. Ends when none has come for ``quiet`` seconds."""
        while self.until(lambda: self.state().get('message') == '1', quiet):
            self.run('CloseActiveMenu')
            time.sleep(.5)
