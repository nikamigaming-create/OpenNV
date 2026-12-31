"""One turn in the game: looks at the trial world, tries feet, boat and flight there, looks at the real street, and then holds the
game open for what is left of the time, so that it can be tried by hand: python hold.py <minutes> [names of trials, or none]

Another program talks to it with ``Game([], [], 0)`` from game.py. The file ``end`` in the wire's folder closes it.
"""
import importlib
import sys
import time
import traceback
from pathlib import Path

from game import SCRATCH, WATER, WIRE, Game

MODS_HERE = Path(__file__).parents[2]                                   # their scripts win over the copies in the finished mod
MODS = {'Trial helm': Path(__file__).parent / 'helm', 'Trial world': SCRATCH / 'world', 'Squad': MODS_HERE / 'squad/data', 'Functions': MODS_HERE / 'high-water/data', 'High Water': SCRATCH / 'mod'}
PLUGINS = ['HWTrial.esp', 'HighWater.esp']
ON_DECK = (-6144, 0, 140)

TRIALS = ('lines', 'water_look', 'crossings', 'boat', 'feet', 'play', 'street_look', 'squad_orders')       # the look comes after the story, or the story would begin during it
CLOSING = 100                                                           # seconds kept for the end
PAUSE = 20                                                              # seconds the game may be silent while it loads


def attempt(name):
    """One trial, or only some parts of it: trial:part+part. If it breaks, it says so and leaves the turn to the next one."""
    start = time.time()
    trial, _, parts = name.partition(':')
    try:
        importlib.import_module(trial).main(*filter(None, [parts]))
    except (Exception, SystemExit):
        traceback.print_exc()
        return False
    finally:
        print(f'---- {name}: {time.time() - start:.0f} s', flush=True)
    return True


def turn(names, end):
    """One start of the game, with all trials. Says whether it drew at all: now and then Windows takes the graphics card away from it
    while it loads, and then it never draws again."""
    with Game(MODS, PLUGINS, (end - time.time()) / 60, settings=WATER) as game:
        game.enter('HWTrial', *ON_DECK)
        print('entered', game.state(), flush=True)
        if not isinstance(seen := game.picture(SCRATCH / 'look/first.jpg'), Path):
            print(f'The game does not draw: {seen}', flush=True)
            return False
        failed = []
        for name in names:
            if time.time() >= end - CLOSING or not game.until(game.alive, PAUSE):
                failed.append(f'{name} did not start')
            elif not attempt(name):
                failed.append(name)
        while time.time() < end - CLOSING and game.until(game.alive, PAUSE) and not (WIRE / 'end').exists(): time.sleep(1)
        faults = WIRE / 'faults.txt'
        print('closing', faults.read_text() if faults.exists() else 'no faults', flush=True)
        if failed:
            raise RuntimeError('Incomplete trials: ' + ', '.join(failed))
        return True


if __name__ == '__main__':
    minutes, wanted = float(sys.argv[1]), [name for name in sys.argv[2:] if name != 'none'] if sys.argv[2:] else TRIALS
    end = time.time() + minutes * 60
    while not turn(wanted, end):
        if time.time() > end - 240: raise SystemExit('No start of the game drew anything')
