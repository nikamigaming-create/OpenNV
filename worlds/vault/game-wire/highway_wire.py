"""Drive the through road using private game bindings. No desktop input or travel shortcuts."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import time

import boxes
import machine_wire as desk
import room
import wire

LOCAL = Path(__file__).resolve().parents[1]
ROAD = LOCAL / 'asterisk-build/highway'
PLUGINS = ('FCHighway.esp',)
WIRE_MOD = Path(__file__).resolve().parent / 'obj/timing'
DISPLAY = (1920, 1080)
WISHES = (('bDisable360Controller', 1), ('fDefaultMasterVolume', 0))
RENDERER = os.environ.get('FC_TRAVERSAL_XR') == '1'
if RENDERER:
    import rt_trial
    from stream_wire import stereo
    DISPLAY, WISHES = rt_trial.DISPLAY, rt_trial.WISHES
    launch_environment = rt_trial.launch_environment


def prepare(root):
    keys = LOCAL.parents[1] / 'ttwvr-seated-controls/build/test-picture'
    for file in (ROAD / PLUGINS[0], ROAD / 'road.json'):
        if not file.is_file():
            raise FileNotFoundError(file.name)
    far = LOCAL / 'asterisk-build/highway-distance'
    mods = {'Through road': ROAD}
    if far.is_dir():
        if not (far / 'LODSettings/FCHighway.DLODSettings').is_file():
            raise RuntimeError('Unfinished distant road')
        mods['Through road horizon'] = far
    if RENDERER:
        if rt_trial.RECORD or rt_trial.PHASE != 'probe':
            raise RuntimeError('Only an isolated, unrecorded simulator drive is supported')
        return {**mods, **rt_trial.prepare(root)}
    if not (keys / 'NVSE/Plugins/FCTestPicture.dll').is_file():
        raise FileNotFoundError('Missing private keyboard adapter')
    return {**mods, 'Test keyboard': keys}


def say(*words):
    print('Highway', *words, flush=True)


def report_worker(root):
    if RENDERER:
        rt_trial.report_worker(root)
    log = root / 'game/nvse.log'
    if log.is_file():
        lines = log.read_text(errors='replace').splitlines()
        for n, line in enumerate(lines):
            if 'failed' in line.lower() and 'fchighway' in line.lower():
                for detail in lines[max(0, n - 6):n + 1]:
                    say('route compiler', detail[:250])
        for n in [i for i, line in enumerate(lines) if 'error line' in line.lower() or 'failed to compile' in line.lower()][-4:]:
            for line in lines[max(0, n - 2):n + 5]:
                say('script log', line[:250])


@contextmanager
def hold(control):
    from flat_desktop import guard
    guard()
    game = wire.WIRE.parent / 'game'
    if game.parent.parent != LOCAL or not game.parent.name.startswith('private-wire-') or game.resolve() != game:
        raise ValueError('Not our private game')
    if RENDERER:
        from eye_check import sim
        stereo()
        if control == 5:
            sim('btn a press 150')
            yield
        else:
            try:
                sim({0: 'stick l 0 1', 1: 'stick l 0 -1', 2: 'stick l -1 0', 3: 'stick l 1 0'}[control])
                yield
            finally:
                sim('stick l 0 0')
        return
    held = game / 'FCTestKeys.txt'
    fresh = held.with_suffix('.new')
    key = int(float(wire.script(f'GetControl {control}')))
    if not 0 < key < 255:
        raise ValueError(f'No binding for {control}')
    try:
        # The adapter reads one keyboard scan code followed by vertical mouse movement.
        fresh.write_text(f'{key} 0', encoding='ascii')
        fresh.replace(held)
        yield
    finally:
        fresh.write_text('0 0', encoding='ascii')
        fresh.replace(held)


def call(*lines, refs=''):
    if room.do(*lines, refs=refs) != '1':
        raise RuntimeError('Highway setup failed')


def value(key):
    return float(wire.script(f'player.AuxVarGetFlt "_FCHighway{key}"'))


def inventory():
    return tuple(int(float(wire.script(f'ref rItem\nbegin function {{}}\nlet rItem := GetFormFromMod "{mod}.esm" "{number}"\n'
                                      'SetFunctionValue (player.GetItemCount rItem)\nend')))
                 for mod, number in (('FalloutNV', '00000F'), ('FalloutNV', '004336')))


def snap(label):
    if os.environ.get('FC_DIAGNOSTICS') == 'current-highway':
        def cab(expression):
            return wire.script('ref rCab\nbegin function {}\nlet rCab := BuildRef (GetModIndex "FCHighway.esp") (player.AuxVarGetFlt "_FCHighwayKit")\n'
                               f'SetFunctionValue (rCab.{expression})\nend')
        say('camera', label, 'pitch', wire.script('player.GetAngle X'), 'yaw', wire.script('player.GetAngle Z'),
            'first', wire.script('IsPC1stPerson'), 'cab Y', cab('GetPos Y'),
            'cab loaded', cab('HasLoaded3D'), 'cab Z', cab('GetPos Z'), 'cab cell', cab('GetParentCell'),
            'player cell', wire.script('player.GetParentCell'), 'misses', wire.script('player.AuxVarGetFlt "*FCHighwayMissing"'),
            'seat', wire.script('player.GetPos Y'), 'heading', value('Heading'), 'speed', value('Speed'))
        desk.diagnostic_frame('highway-' + label)


def run(profile):
    info = json.loads((ROAD / 'road.json').read_text())
    if RENDERER:
        if profile.name != 'ttw' or os.environ.get('FC_DIAGNOSTICS'):
            raise RuntimeError('Expected private TTW stereo drive')
        rt_trial.settled_title(wire.WIRE.parent)
        say('stereo simulator', rt_trial.snapshot(wire.WIRE.parent))
    room.enter('Goodsprings')
    udf = ROAD / 'NVSE/user_defined_functions/FCHighway'
    for file in sorted(udf.glob('*.txt'), key=lambda f: (f.name.startswith('Grade'), f.name)):
        result = wire.script(f'ref rCall\nbegin function {{}}\nlet rCall := CompileScript "FCHighway/{file.name}"\n'
                             'SetFunctionValue (IsFormValid rCall)\nend')
        if result != '1':
            raise RuntimeError(f'Failed highway function {file.name}: {result}')
    say('compiled', len(list(udf.glob('*.txt'))), 'functions')
    # Test fixture only. No changes to gear, position or controls after entering the south apron.
    call('SetInCharGen 0', 'set GameHour to 14',
         'let rItem := GetFormFromMod "OpenNV.esp" "001902"', 'player.AddItem rItem 1 1',
         'let rItem := GetFormFromMod "FalloutNV.esm" "00000F"', 'player.AddItem rItem 117 1',
         'let rItem := GetFormFromMod "FalloutNV.esm" "004336"', 'player.AddItem rItem 1 1',
         'let rItem := GetFormFromMod "OpenNV.esp" "000D01"', 'player.MoveTo rItem', refs='ref rItem\n')
    if not wire.wait('cell', '000D00 kind 57', 20):
        raise RuntimeError(f'Yard unreachable {wire.state()}')
    room.quiet()
    call('player.SetPosEx 1950 -4050 45')
    time.sleep(2)
    before = inventory()
    say('at apron, scripted key, caps and weapon, mortal, collision on', before, wire.state())
    with hold(5):
        time.sleep(.45)
    time.sleep(.75)
    if wire.script('MenuMode 1001') != '1':
        raise RuntimeError(f'No departures card {wire.state()}')
    if os.environ.get('FC_DIAGNOSTICS') == 'current-highway':
        desk.diagnostic_frame('highway-departures')
        if boxes.press('Stops and times') is not True:
            raise RuntimeError('Route stops not available')
        desk.diagnostic_frame('highway-stops')
        if boxes.press('Return to route') is not True:
            raise RuntimeError('Cannot return to departures')
    if boxes.press('Board Fleet 77') is not True:
        raise RuntimeError(f'Cannot board from the displayed route {boxes.buttons()}')
    end = time.monotonic() + 25
    while time.monotonic() < end and value('') != 2:
        time.sleep(.5)
    if value('') != 2:
        raise RuntimeError(f'Board failed on {value("")} {wire.state()}')
    say('boarded', wire.state(), 'region', value('Region'))
    if RENDERER:
        _, layers, hz = stereo()
    time.sleep(2)
    snap('start')
    seen, areas, last, cells = set(), [], 0, set()
    samples = {'bend': 25000, 'crest': 76000, 'joint': 166000}
    all_way = os.environ.get('FC_HIGHWAY') == 'whole'
    target = info['east'] + 100 if all_way else info['sections'][0]['east'] - 12000
    scale = float(wire.script('GetGlobalValue TimeScale'))
    say('departing', 'time scale', scale, 'hour', wire.script('GetGlobalValue GameHour'))
    end = time.monotonic() + (1150 if all_way else 160)
    with hold(0):
        departed = time.monotonic()
        while time.monotonic() < end:
            time.sleep(.45)
            state = wire.state()
            if not wire.alive() or state.get('loading') != '0' or state.get('any_menu') != '0':
                raise RuntimeError(f'Interrupted drive {state}')
            y = float(state['y'])
            cells.add(state['cell'])
            for label, distance in tuple(samples.items()):
                if info['west'] - y >= distance:
                    snap(label)
                    samples.pop(label)
            if time.monotonic() - last > 8 or y <= target:
                last = time.monotonic()
                region, speed = int(value('Region')), round(value('Speed'))
                say('travel', region, 'speed', speed, 'cells', len(cells), 'xyz', state['x'], state['y'], state['z'])
                if value('') != 2 or wire.script('player.GetDead') != '0':
                    raise RuntimeError('Cab stopped or driver died')
                if RENDERER:
                    _, current, rate = stereo()
                    if current <= layers or rate != hz:
                        raise RuntimeError('Stereo submission did not advance at the requested rate')
                    layers = current
                if region not in seen:
                    seen.add(region)
                    areas.append(region)
                    if region <= 2:
                        snap('area-' + str(region))
                if speed < 100 and len(cells) < 2 and info['west'] - y < 100:
                    raise RuntimeError('No throttle from the bound forward control')
            if y <= target and (not all_way or value('Arrived') == 1):
                elapsed = time.monotonic() - departed
                break
        else:
            raise RuntimeError('Never reached the next stretch')
    with hold(1):
        time.sleep(3.5)
    stopped = value('Speed')
    after = inventory()
    say('clocks', 'wall seconds', round(elapsed, 2), 'play seconds', value('Seconds'),
        'game hours', value('Clock'), 'hour now', wire.script('GetGlobalValue GameHour'))
    for area in areas[1:] + ([0] if all_way else []):
        play, hours = (float(wire.script(f'player.AuxVarGetFlt "_FCHighway{key}" {area}'))
                       for key in ('Splits', 'Hours'))
        say('split', area, 'seconds', play, 'hours', hours)
        if play <= 0 or (scale > 0 and hours <= 0):
            raise RuntimeError('Missing route clock sample')
    if all_way and (abs(value('Y') - info['east']) > 60 or not value('Arrived')):
        raise RuntimeError('The vehicle never reached the terminal')
    missed = wire.script('player.AuxVarGetFlt "*FCHighwayMissing"')
    if missed != '0':
        say('missing deck, wheel, cab', *(wire.script(f'player.AuxVarGetFlt "*FCHighwayMissing" {n}') for n in (1, 2, 3)))
    say('stopped', stopped, 'gear', after, 'areas', areas, 'distinct cells', len(cells), 'missing cab frames', missed)
    expected = list(range(1, (8 if all_way else 2) + 1))
    if (before != after or before[0] < 117 or not before[1] or areas != expected or stopped > 1 or
            len(cells) < 20 or wire.script('player.GetInWorldspace FCHighway') != '1'):
        raise RuntimeError('Did not retain a live driver and gear across the boundary')
    with hold(5):
        time.sleep(.4)
    if not wire.wait('cell', '000D00 kind 57', 20) or value('') or wire.script('player.GetDead') != '0' or inventory() != before:
        raise RuntimeError('Exit failed')
    if missed != '0':
        raise RuntimeError(f'Through road lost cab, wheel or deck for {missed} ticks')
    say('complete, home with gear', before, 'tgm off')
