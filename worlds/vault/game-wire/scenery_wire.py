"""Bounded, diagnostic viewpoints on the built highway. Never travel credit."""
import json
import math
import os
from pathlib import Path
import sys
import time

import machine_wire as desk
import room
import wire


def stations(kind, road):
    root = next(p for p in Path(__file__).resolve().parents if (p / 'worlds/crosscountry').is_dir())
    sys.path.insert(0, str(root))
    from worlds.crosscountry import seaway
    info = json.loads((road / 'road.json').read_text())
    if kind == 'coastgrid':
        for name, row, _ in seaway.WAYPOINTS:
            # Stop short of the piers. Face into the route at the far landing.
            d = max(2, min(149, row)) * seaway.CELL
            x = round(float(seaway.channel(d)))
            y = info['coast'] - d
            for cam, z, yaw, pitch in (('bow', 105, 180 if row < 141 else 0, 4),
                                       ('sea', 165, 90, 6), ('high', 3200, 102, 18)):
                yield f'{row:03}-{cam}', x, y, seaway.SEA + z, yaw, pitch
    elif kind == 'routegrid':
        for section in info['sections']:
            for index, fraction in enumerate((.15, .5, .85)):
                y = round(section['west'] + fraction * (section['east'] - section['west']))
                yield f'{section["id"]:02}-{index}', -1950, y, 6200, 17 if index == 2 else 160, 44
    else:
        raise ValueError(kind)


def run(kind, road, call):
    if os.environ.get('FC_DIAGNOSTICS') != 'current-highway' or os.environ.get('FC_TRAVERSAL_XR') == '1':
        raise RuntimeError('Expected a named diagnostic on the private flat worker')
    views = list(stations(kind, road))
    if not 1 <= len(views) <= 32:
        raise RuntimeError('Unbounded survey')
    room.enter('Goodsprings')
    call('SetInCharGen 0', 'ToggleFirstPerson 1', 'player.SetGhost 1', 'set GameHour to 14',
         'DisablePlayerControls 1 1 1 1 1 1 1')
    if 'done:' not in wire.order('console', 'tcl', 5):
        raise RuntimeError('Cannot isolate camera')
    print('Highway survey, diagnostic viewpoints only, ghost, collision off, tgm off', flush=True)
    hide = False
    try:
        call(f'player.MoveToCell FCHighway 0 {views[0][2]} 3300')
        if not wire.wait('world', '000800 kind 65', 25):
            raise RuntimeError('Missing road')
        room.quiet()
        hide = 'done:' in wire.order('console', 'tm', 5)
        for name, x, y, z, yaw, pitch in views:
            call(f'player.SetPosEx {x} {y} {z}', f'player.SetAngle Z {yaw}', f'player.SetAngle X {pitch}')
            time.sleep(3.4)
            state = wire.state()
            position = wire.script('sv_Construct "%.3f %.3f %.3f" (player.GetPos X) (player.GetPos Y) (player.GetPos Z)')
            actual = [float(v) for v in position.split()]
            # A default numeric wire reply rounds distant cells to four significant figures.
            if (not state['world'].endswith('000800 kind 65') or state['any_menu'] != '0'
                    or state['loading'] != '0' or not wire.alive()
                    or len(actual) != 3 or any(abs(a-b) > 1 for a, b in zip(actual, (x, y, z)))
                    or math.floor(actual[1]/4096) != y//4096):
                raise RuntimeError(f'Survey interrupted {actual} {y} {state}')
            print('Highway grid', name, x, y, z, yaw, pitch, state['cell'], state['fps'], flush=True)
            desk.diagnostic_frame(f'{kind}-{name}')
    finally:
        if wire.alive():
            if hide:
                wire.order('console', 'tm', 5)
            wire.order('console', 'tcl', 5)
            call('player.SetGhost 0', 'EnablePlayerControls 1 1 1 1 1 1 1')
