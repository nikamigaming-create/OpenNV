"""Look at the lands as the player has them: the mods, the load order and a copy of the newest save of the installed playtest."""
import json
import os
import time

import light_steps
from light_steps import HOUSE_OUT, eyes, load, state, through
import light_views
import room
import stream_wire
import wire

BOSTON = 24840, -13688, 640
LANDS = (('road', 'FCWR1', 0, -21), ('fallout-1', 'FCF1', 10, -1), ('fallout-2', 'FCF2', 11, -9), ('shore', 'FCF2', -30, -10))


def around(steps, name):
    """Four pictures, a quarter turn apart."""
    away = float(wire.script('player.GetAngle Z'))
    for turn in range(4):
        stream_wire.checked(f'player.SetAngle Z {(away + 90 * turn) % 360:.2f}', 'player.SetAngle X 0')
        time.sleep(1.5)
        if wire.sight(steps.folder / f'{name}-{turn}.png') is not True:
            raise RuntimeError('No picture of ' + name)


def visit(steps, name, world, x, y):
    began = time.monotonic()
    print('Go', name, wire.order('console', f'cow {world} {x} {y}', 60), flush=True)
    time.sleep(2)
    if not wire.wait('loading', '0', 90):
        raise RuntimeError(f'Never loaded {name}: alive {wire.alive()}, {state()}')
    took = time.monotonic() - began
    time.sleep(4)
    room.quiet()
    there = wire.script(f'player.GetInWorldspace {world}')
    if there not in ('1', '1.0'):
        raise RuntimeError(f'{name} is not in {world}: {state()}')
    print('Land look', json.dumps(dict(land=name, seconds=round(took, 1), at=[round(float(wire.script(f'player.GetPos {axis}'))) for axis in 'XYZ'])), flush=True)
    eyes(0)
    steps.check(name)
    around(steps, name)


def room_left(trial, pid, moment):
    """The game dies when its 4 GB are full, long before the PC is."""
    print('Land room', moment, json.dumps(trial.address_space(pid)), flush=True)


def boston(steps, pid, trial):
    """Where its own walks start, in third person, and a save made and loaded there."""
    room_left(trial, pid, 'before Boston')
    print('Go', wire.order('console', 'cow FCBostonBlock 6 -4', 90), flush=True)
    time.sleep(2)
    if not wire.wait('loading', '0', 120):
        raise RuntimeError(f'Never loaded Boston: alive {wire.alive()}, {state()}')
    room.quiet()
    stream_wire.checked(*(f'player.SetPos {axis} {value}' for axis, value in zip('XYZ', BOSTON)))
    time.sleep(6)
    if wire.script('player.GetInWorldspace FCBostonBlock') not in ('1', '1.0'):
        raise RuntimeError(f'Not in Boston: {state()}')
    print('Stands at', [round(float(wire.script(f'player.GetPos {axis}'))) for axis in 'XYZ'], flush=True)
    room_left(trial, pid, 'in Boston')
    steps.both('boston')
    eyes(0)
    around(steps, 'boston')
    print('Save', wire.order('console', 'save BostonTrial', 60), flush=True)
    load('BostonTrial')
    if wire.script('player.GetInWorldspace FCBostonBlock') not in ('1', '1.0'):
        raise RuntimeError(f'The save did not come back to Boston: {state()}')
    steps.both('boston-loaded')
    room_left(trial, pid, 'after the save')


def home(steps):
    """Out of the doctor's house in third person."""
    print('Go house', wire.order('console', 'coc GSDocMitchellHouse', 60), flush=True)
    time.sleep(2)
    if not wire.wait('loading', '0', 60):
        raise RuntimeError('Never loaded the house')
    time.sleep(3)
    room.quiet()
    eyes(0)
    through(HOUSE_OUT)
    steps.check('doctors-door')


def run(folder, pid, trial):
    steps = light_steps.Steps(folder, pid)
    (wire.WIRE.parent / 'game/rays.txt').write_text(f'{light_views.LIGHT} 0')
    save = next((wire.WIRE.parent / 'organizer/profiles/ttw/saves').glob('*.fos')).stem
    load(save)
    print('Their save', save, state(), flush=True)
    steps.check('their-save')
    stream_wire.checked('player.SetGhost 1')
    only = os.environ.get('LANDS_ONLY', '').split()
    for name, step in (('doctors-door', lambda: home(steps)), *((land[0], lambda land=land: visit(steps, *land)) for land in LANDS),
                       *([('boston', lambda: boston(steps, pid, trial))] if os.environ.get('ADDED_MOD') else [])):
        if not only or name in only:
            steps.attempt(name, step)
    failed = [row['step'] for row in steps.rows if not row['passed']]
    print('Land steps', len(steps.rows) - len(failed), 'of', len(steps.rows), 'passed, not', failed, flush=True)
    trial.check_shared(traversal=False)
    if failed:
        raise RuntimeError('Not right: ' + ', '.join(failed))
    trial.say('complete')
