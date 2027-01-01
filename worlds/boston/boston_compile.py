"""Lets New Vegas's own compiler judge the scripts that count.py --write left. private_run.py starts it, compile.cmd starts that.

Nothing is run. A script that compiles may still do something else than it did in Fallout 4, but one that does not compile does nothing at all.
"""
from collections import Counter
import json
import os
from pathlib import Path
import time

import room
import wire
from stream_wire import WIRE_MOD                                     # noqa: F401  (private_run reads it)

TEXTS, OUT = Path(os.environ['FC_BOSTON_TEXTS']), Path(os.environ['FC_BOSTON_OUT'])
PLUGINS, EXTRA_MODS, WISHES = (), (), (('fDefaultMasterVolume', 0),)
AT_ONCE = 40


def prepare(root):
    OUT.mkdir(parents=True, exist_ok=True)
    return {'Texts': TEXTS}


def compiled(names):
    """For each file 1 if the game took it, in one row."""
    lines = ['ref rCode', 'string_var sRow', 'begin function {}', 'let sRow := ""']
    for name in names:
        lines += [f'let rCode := CompileScript "{name}"', 'if rCode', 'let sRow += "1"', 'else', 'let sRow += "0"', 'endif']
    row = wire.script('\n'.join([*lines, 'SetFunctionValue sRow', 'end']), 60)
    if len(row) != len(names) or set(row) - {'0', '1'}:
        raise RuntimeError(f'No row for {names[0]}: {row[:80]}')
    return row


def run(profile):
    room.enter('FCVault')
    home = TEXTS / 'NVSE/user_defined_functions'
    names = sorted(p.relative_to(home).as_posix() for p in home.rglob('*.txt'))
    begun, bad = time.monotonic(), []
    good = compiled([names[0]])
    (OUT / 'compile.txt').write_text(f'first {names[0]} {good}\n')
    for at in range(0, len(names), AT_ONCE):
        some = names[at:at + AT_ONCE]
        bad += [name for name, taken in zip(some, compiled(some)) if taken == '0']
    told = dict(all=len(names), compiled=len(names) - len(bad), seconds=round(time.monotonic() - begun, 1), bad=bad)
    (OUT / 'compile.json').write_text(json.dumps(told, indent=1))
    print('Boston compile', {k: v for k, v in told.items() if k != 'bad'}, Counter(n.split('_')[0] for n in bad).most_common(8), flush=True)
