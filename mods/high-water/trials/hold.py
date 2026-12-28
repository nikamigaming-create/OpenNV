"""Holds the trial world open so that it can be looked at and tried by hand: python hold.py <minutes> [x y z]

Another program talks to it with ``Game([], [], 0)`` from game.py. The file ``end`` in the wire's folder closes it.
"""
import sys
import time
from pathlib import Path

from game import SCRATCH, WIRE, Game

SQUAD_MOD = Path('D:/TTWVR/Filthy Flashlight/mods/Enclave Commander - Optional Original')
FUNCTIONS = Path(__file__).parents[1] / 'data'                          # what the finished mod runs too
MODS = {'Trial world': SCRATCH / 'world', 'Functions': FUNCTIONS, 'Squad orders': SQUAD_MOD}
PLUGINS = ['EnclaveCommanderNV.esm', 'HWTrial.esp']
ON_DECK = (-6144, 0, 140)

if __name__ == '__main__':
    minutes, place = float(sys.argv[1]), tuple(map(float, sys.argv[2:5])) or ON_DECK
    with Game(MODS, PLUGINS, minutes) as game:
        game.enter('HWTrial', *place)
        print('entered', game.state(), flush=True)
        end = time.time() + minutes * 60 - 40
        while time.time() < end and game.alive() and not (WIRE / 'end').exists(): time.sleep(1)
        faults = WIRE / 'faults.txt'
        print('closing', faults.read_text() if faults.exists() else 'no faults', flush=True)
