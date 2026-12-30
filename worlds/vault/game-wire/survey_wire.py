"""Bounded overhead inspection of a built mission. Diagnostic camera only, no route or mission credit."""
import json
import os
from pathlib import Path
import time

import machine_wire as desk
import room
import second_wire
import wire

LOCAL = Path(__file__).resolve().parents[1]
BUILT = LOCAL / 'worlds' / ('tactics-stage' if os.environ.get('FC_TACTICS_STAGE') == '1' else 'built-tactics')
PLUGINS = ('FCTactics.esp',)
DISPLAY = (1920, 1080)
WISHES = (('bDisable360Controller', 1), ('fDefaultMasterVolume', 0))


def prepare(root):
    if not (BUILT / 'Data' / PLUGINS[0]).is_file():
        raise FileNotFoundError('Missing Tactics data')
    return {'The Midwest': BUILT / 'Data'}


def say(*words):
    print('View', *words, flush=True)


def command(*lines):
    answer = room.do(*lines)
    if answer not in ('1', '1.0'):
        raise RuntimeError(f'View command {lines} failed: {answer}')


def arrived(world):
    end = time.monotonic() + 30
    while time.monotonic() < end:
        state = wire.state()
        if wire.alive() and state.get('loading') == '0':
            if wire.script(f'player.GetInWorldspace {world}', 3) in ('1', '1.0'):
                return
        time.sleep(.25)
    raise RuntimeError(f'Did not reach {world}: {wire.state()}')


def clear():
    second_wire.answered()
    if wire.state().get('any_menu') != '0':
        room.quiet()
    state = wire.state()
    if not wire.alive() or any(state.get(key) != '0' for key in ('any_menu', 'loading', 'message')):
        raise RuntimeError(f'Blocked camera: {state}')


def photograph(world, index, camera):
    east, north, up, heading, down = camera
    command(f'player.SetPosEx {east} {north} {up}', f'player.SetAngle Z {heading}', f'player.SetAngle X {down}')
    time.sleep(4)
    clear()
    state = wire.state()
    z = float(wire.script('player.GetPos Z'))
    say(world, index, state, 'camera height', z, 'pitch', wire.script('player.GetAngle X'))
    if abs(z - up) > 50 or not wire.alive() or wire.script(f'player.GetInWorldspace {world}') not in ('1', '1.0'):
        raise RuntimeError('Overhead camera fell or stopped responding')
    clear()
    desk.diagnostic_frame(f'{world}-{index}')


def run(profile):
    if profile.name != 'new-vegas' or not os.environ.get('FC_DIAGNOSTICS', '').startswith('current-'):
        raise RuntimeError('Expected a named, private flat diagnostic')
    missions = json.loads((BUILT / 'built.json').read_text(encoding='utf8'))
    room.enter('Goodsprings')
    command('SetInCharGen 0', 'ToggleFirstPerson 1', 'player.SetGhost 1')
    for mission in missions[:3]:
        world = mission['world']
        if world not in ('FCT01', 'FCT02', 'FCT03'):
            raise ValueError(world)
        here = ' '.join(str(round(v)) for v in mission['start']['at'])
        command(f'player.MoveToCell {world} {here}')
        arrived(world)
        time.sleep(3)
        second_wire.answered()
        room.quiet()
        command('set GameHour to 13')
        clear()
        say('flight', wire.order('console', 'tcl', 5))
        try:
            say('HUD', wire.order('console', 'tm', 5))
            try:
                for index, camera in enumerate(((0, -1650, 10900, 0, 82),
                                                (-2400, -5400, 5400, 24, 49),
                                                (5300, -3300, 3150, 308, 38)), 1):
                    photograph(world, index, camera)
            finally:
                wire.order('console', 'tm', 5)
        finally:
            if wire.alive():
                command(f'player.SetPosEx {here}')
                wire.order('console', 'tcl', 5)
    say('complete', len(missions[:3]), 'diagnostic worldspaces')
