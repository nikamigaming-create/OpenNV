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
WISHES = (('bDisable360Controller', 1), ('fDefaultMasterVolume', 0), ('iMultiSample', 4),
          ('iMaxAnisotropy', 16), ('bTransparencyMultisampling', 1))
FILM = os.environ.get('FC_SURVEY') == 'fly'
TRACK = 'FCSurvey/Pan.txt'
PATHS = {
    'FCT01': ((-2400, -5260, 4240), (-440, -1280, 3390), 24, 46),
    'FCT02': ((4870, -4990, 4910), (1930, -1720, 3650), 315, 47),
    'FCT03': ((-3720, -5030, 4850), (-1180, -1770, 3120), 38, 43),
}
if FILM:
    WIRE_MOD = Path(__file__).resolve().parent / 'obj/timing'


def prepare(root):
    if not (BUILT / 'Data' / PLUGINS[0]).is_file():
        raise FileNotFoundError('Missing Tactics data')
    mods = {'The Midwest': BUILT / 'Data'}
    if FILM:
        glide = root / 'glide'
        target = glide / 'NVSE/user_defined_functions' / TRACK
        target.parent.mkdir(parents=True)
        target.write_text(Path(__file__).with_name('survey_glide.txt').read_text('ascii'), encoding='ascii')
        mods['Survey'] = glide
    return mods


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


def glide(world):
    from pov_capture import take
    start, stop, yaw, pitch = PATHS[world]
    delta = tuple(b-a for a, b in zip(start, stop))
    program = f'let rCamera := CompileScript "{TRACK}"'
    command('player.SetPosEx ' + ' '.join(map(str, start)),
            f'player.SetAngle Z {yaw}', f'player.SetAngle X {pitch}',
            'player.AuxVarSetFlt "*FCOrbitAt" 0',
            *(f'player.AuxVarSetFlt "*FCOrbit{key}" ({val})' for key, val in
              zip(('X', 'Y', 'Z', 'DX', 'DY', 'DZ'), start + delta)))
    time.sleep(4.)
    clear()
    if room.do(program, 'SetGameMainLoopCallback rCamera 1 1 1', refs='ref rCamera\n') != '1':
        raise RuntimeError('Camera not installed')
    try:
        # Load the same visibility sets and handle one-time mission
        # notices while the recorder is off. Never skip a recorded menu.
        command('player.AuxVarSetFlt "*FCOrbit" 1')
        until = time.monotonic() + 30
        while wire.script('player.AuxVarGetFlt "*FCOrbit"') == '1':
            if time.monotonic() > until or not wire.alive():
                raise RuntimeError('Camera rehearsal stopped')
            if wire.state().get('any_menu') == '1':
                second_wire.answered()
                clear()
            time.sleep(.1)
        clear()
        command('player.SetPosEx ' + ' '.join(map(str, start)),
                f'player.SetAngle Z {yaw}', f'player.SetAngle X {pitch}',
                'player.AuxVarSetFlt "*FCOrbitAt" 0')
        time.sleep(2.)
        clear()
        with take('survey-' + world.lower()):
            command('player.AuxVarSetFlt "*FCOrbit" 1')
            until = time.monotonic() + 16
            while wire.script('player.AuxVarGetFlt "*FCOrbit"') == '1':
                state = wire.state()
                if (time.monotonic() > until or not wire.alive()
                        or state.get('any_menu') != '0' or state.get('loading') != '0'):
                    raise RuntimeError(f'Interrupted survey {world}: {state}')
                time.sleep(.15)
            clear()
            pos = wire.script('sv_Construct "%.3f %.3f %.3f" (player.GetPos X) (player.GetPos Y) (player.GetPos Z)')
            actual = list(map(float, pos.split()))
            if (len(actual) != 3 or any(abs(a-b) > 1 for a, b in zip(actual, stop))
                    or wire.script(f'player.GetInWorldspace {world}') not in ('1', '1.0')):
                raise RuntimeError(f'Camera missed {world} {actual}')
            say('diagnostic glide', world, start, actual)
    finally:
        if wire.alive():
            room.do('player.AuxVarSetFlt "*FCOrbit" 0', program, 'SetGameMainLoopCallback rCamera 0',
                    refs='ref rCamera\n')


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
                if FILM:
                    glide(world)
                    continue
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
