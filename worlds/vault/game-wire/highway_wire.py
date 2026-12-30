"""Drive the through road using private game bindings. No desktop input or travel shortcuts."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import time

import psutil

import boxes
import machine_wire as desk
import private_keys
import room
import wire
from stream_wire import intervals, summary, timing

LOCAL = Path(__file__).resolve().parents[1]
ROAD = LOCAL / 'asterisk-build/highway'
PLUGINS = ('FCHighway.esp',)
WIRE_MOD = Path(__file__).resolve().parent / 'obj/timing'
DISPLAY = (1920, 1080)
WISHES = (('bDisable360Controller', 1), ('fDefaultMasterVolume', 0))
SCENARIO = os.environ.get('FC_HIGHWAY', 'drive')
if SCENARIO in ('sea', 'coast', 'link', 'roadlink', 'airlink', 'miami'):
    # Private flat profile only. Keep the native water shader, ripples and
    # depth pass on for the sea leg, including the walk down to the berth.
    WISHES += (('bUseWaterDepth', 1), ('bUseWaterDisplacements', 1), ('bUseWaterReflections', 1),
               ('bUseWaterHiRes', 1), ('iWaterReflectWidth', 1024), ('iWaterReflectHeight', 1024))
RENDERER = os.environ.get('FC_TRAVERSAL_XR') == '1'
if SCENARIO == 'miami':
    if RENDERER or os.environ.get('FC_LAND') != 'florida' or os.environ.get('FC_ASSIST_PARTS') == '1':
        raise RuntimeError('Expected a private flat Florida test without inventory assistance')
    import land_wire
    PLUGINS += land_wire.PLUGINS
    before_launch = land_wire.before_launch
    EXTRA_MODS = land_wire.EXTRA_MODS
    WISHES = (*land_wire.WISHES, *WISHES)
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
    if SCENARIO == 'miami':
        return {**mods, **land_wire.prepare(root)}
    if not (keys / 'NVSE/Plugins/FCTestPicture.dll').is_file():
        raise FileNotFoundError('Missing private keyboard adapter')
    return {**mods, 'Test keyboard': keys}


def say(*words):
    print('Highway', *words, flush=True)


def report_worker(root):
    faults = wire.WIRE / 'faults.txt'
    if faults.is_file():
        for line in faults.read_text(errors='replace').splitlines()[-8:]:
            # Keep the exception class and module in the local report, not the registers.
            details = line.partition(', ')[2].partition(' + ')[0]
            say('first chance', line[:8], Path(details).name)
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
    if RENDERER:
        private_keys.private_game()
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
    with private_keys.held(private_keys.binding(control)):
        yield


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


def horizon():
    """Hold the problem tiles still to distinguish missing terrain from late streaming."""
    if RENDERER or os.environ.get('FC_DIAGNOSTICS') != 'current-highway':
        raise RuntimeError('A bounded private flat survey is required')
    room.enter('Goodsprings')
    call('SetInCharGen 0', 'ToggleFirstPerson 1', 'player.SetGhost 1', 'set GameHour to 14',
         'DisablePlayerControls 1 1 1 1 1 1 1')
    if 'done:' not in wire.order('console', 'tcl', 5):
        raise RuntimeError('Cannot isolate flight camera')
    say('diagnostic sightlines, fixed positions, collision off, ghost on, tgm off')
    try:
        call('player.MoveToCell FCHighway 0 674000 6603')
        if not wire.wait('world', '000800 kind 65', 25):
            raise RuntimeError(f'Could not load highway {wire.state()}')
        room.quiet()
        for i, y in enumerate((674000, 668000, 663000, 661000, 659000, 655500, 651000, 532000, 528000,
                               523500, -262000, -269900, -271000, -276000)):
            call(f'player.SetPosEx 0 {y} 6603', 'player.SetAngle Z 180', 'player.SetAngle X 12')
            time.sleep(3)
            state = wire.state()
            if (not state['world'].endswith('000800 kind 65') or state['any_menu'] != '0'
                    or abs(float(state['y']) - y) > 80 or abs(float(state['z']) - 6603) > 10):
                raise RuntimeError(f'Interrupted terrain check {state}')
            say('sightline', i, y, state['cell'], state['fps'])
            desk.diagnostic_frame(f'highway-view-{i}')
    finally:
        if wire.alive():
            wire.order('console', 'tcl', 5)
            call('player.SetGhost 0', 'EnablePlayerControls 1 1 1 1 1 1 1')


def run(profile):
    routes = json.loads((ROAD / 'routes.json').read_text())
    scenario = SCENARIO
    if scenario == 'horizon':
        return horizon()
    mode, all_way = {'drive': (1, False), 'whole': (1, True), 'air': (2, True), 'link': (2, True),
                     'roadlink': (1, True), 'airlink': (2, True),
                     'sea': (3, False), 'coast': (3, True), 'miami': (3, True)}[scenario]
    service = next(route for route in routes if route['number'] == mode)
    if RENDERER:
        if profile.name != 'ttw' or os.environ.get('FC_DIAGNOSTICS', 'off') not in ('off', ''):
            raise RuntimeError('Expected private TTW stereo drive')
        rt_trial.settled_title(wire.WIRE.parent)
        say('stereo simulator', rt_trial.snapshot(wire.WIRE.parent))
    if scenario == 'miami':
        land_wire.signed(profile)
        if wire.script('player.AuxVarGetFlt "_FCLIssued"') != '1' or desk.card_count() != '1':
            raise RuntimeError('The through passenger is not signed')
    else:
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
        raise RuntimeError(f'No departures board {wire.state()}')
    if os.environ.get('FC_DIAGNOSTICS') == 'current-highway':
        desk.diagnostic_frame('highway-services')
    if boxes.press(service['vehicle']) is not True:
        raise RuntimeError(f'No {service["vehicle"]} on the board {boxes.buttons()}')
    if os.environ.get('FC_DIAGNOSTICS') == 'current-highway':
        desk.diagnostic_frame('highway-departures')
        if boxes.press('Stops and times') is not True:
            raise RuntimeError('Route stops not available')
        desk.diagnostic_frame('highway-stops')
        if boxes.press('Return to route') is not True:
            raise RuntimeError('Cannot return to departures')
    if boxes.press('Board ' + service['vehicle']) is not True:
        raise RuntimeError(f'Cannot board from the displayed route {boxes.buttons()}')
    transfer = scenario.endswith('link')
    leg(service, all_way, before, transfer)
    if transfer:
        boat = next(route for route in routes if route['number'] == 3)
        walk_to_pier(boat, before)
        leg(boat, scenario != 'link', before, False, 'linked-')


def walk_to_pier(boat, before):
    """After arrival the only displacement comes from pressing Forward."""
    if boxes.press('Walk to Capital Pier') is not True:
        raise RuntimeError('No pedestrian connection')
    time.sleep(1)
    if value('') != 3:
        raise RuntimeError('Did not release the seat')
    start = wire.state()
    say('on foot', start, 'route', value('Route'))
    if value('Route') == 1 and float(wire.script('player.AuxVarGetFlt "*FCHighwayParked"')) < 6:
        raise RuntimeError('Fleet 77 did not park')
    end = time.monotonic() + 90
    began = time.monotonic()
    last, count = 0, 0
    with hold(0):
        while time.monotonic() < end:
            time.sleep(.1)
            state = wire.state()
            if state['world'] != start['world'] or state['loading'] != '0' or state['any_menu'] != '0':
                raise RuntimeError(f'Interrupted walk {state}')
            left = float(state['y']) - boat['origin']
            if time.monotonic() - last >= 3:
                last = time.monotonic()
                count += 1
                say('walk', state['x'], state['y'], state['z'], 'remaining', left)
                if wire.script('player.IsInWater') != '0' or wire.script('player.GetDead') != '0':
                    raise RuntimeError('The pedestrian fell into the water or died')
                if count in (1, 4) and os.environ.get('FC_DIAGNOSTICS') == 'current-highway':
                    desk.diagnostic_frame('highway-walk-' + str(count))
            if left < 120:
                break
        else:
            raise RuntimeError('Could not reach the skiff on foot')
    time.sleep(.5)
    say('walked to berth', wire.state(), 'seconds', round(time.monotonic() - began, 2))
    if (float(start['y']) - float(wire.state()['y']) < 9200 or inventory() != before or
            wire.script('player.AuxVarGetFlt "*FCHighwayBerth"') != '1'):
        raise RuntimeError('Gangway, boarding prompt or gear check failed')
    if os.environ.get('FC_DIAGNOSTICS') == 'current-highway':
        desk.diagnostic_frame('highway-berth')
    with hold(5):
        time.sleep(.35)


def leg(service, all_way, before, transfer, prefix=''):
    mode, points = service['number'], service['stations']
    origin, finish = service['origin'], service['end']
    end = time.monotonic() + 25
    while time.monotonic() < end and value('') != 2:
        time.sleep(.5)
    if value('') != 2 or value('Route') != mode:
        raise RuntimeError(f'Board failed on {value("")} {wire.state()}')
    say('boarded', service['vehicle'], wire.state(), 'region', value('Region'))
    if RENDERER:
        _, layers, hz = stereo()
    time.sleep(2)
    snap(prefix + 'start')
    seen, areas, last, cells = set(), [], 0, set()
    samples = {'bend': 25000, 'crest': 76000, 'joint': origin - points[1]['y'] - 3900}
    if mode == 3 and all_way:
        # Eight bounded approach views of the working waterfronts.
        for i, point in enumerate(points[1:], 1):
            samples[f'port-{i}'] = origin - point['y'] - 9600
    target = finish + 600 if all_way else points[1]['y'] - 12000
    scale = float(wire.script('GetGlobalValue TimeScale'))
    say('departing', 'time scale', scale, 'hour', wire.script('GetGlobalValue GameHour'))
    end = time.monotonic() + (points[-1]['seconds'] * 1.45 + 60 if all_way else 170)
    lowest, highest = float('inf'), -float('inf')
    previous_y = origin
    game = psutil.Process(int(wire.state()['process']))
    timed = os.environ.get('FC_DIAGNOSTICS', 'off') in ('off', '')
    with hold(0):
        departed = time.monotonic()
        if timed and timing('start') != 'timing':
            raise RuntimeError('Timing wire did not start')
        while time.monotonic() < end:
            time.sleep(.45)
            state = wire.state()
            if not wire.alive() or state.get('loading') != '0' or state.get('any_menu') != '0':
                raise RuntimeError(f'Interrupted drive {state}')
            y = float(state['y'])
            z = float(state['z'])
            lowest, highest = min(lowest, z), max(highest, z)
            if state['world'].split()[1][-6:] != '000800' or y > previous_y + 1000:
                raise RuntimeError(f'Unexpected world or rollback {state}')
            previous_y = y
            cells.add(state['cell'])
            for label, distance in tuple(samples.items()):
                if origin - y >= distance:
                    snap(prefix + label)
                    samples.pop(label)
            if time.monotonic() - last > 8 or y <= target:
                last = time.monotonic()
                region, speed = int(value('Region')), round(value('Speed'))
                say('travel', region, 'speed', speed, 'cells', len(cells), 'xyz', state['x'], state['y'], state['z'],
                    'private MiB', game.memory_info().private >> 20, 'misses', wire.script('player.AuxVarGetFlt "*FCHighwayMissing"'))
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
                    if region <= 2 or (all_way and region in (4, 6, 8)):
                        snap(prefix + 'area-' + str(region))
                if speed < 100 and len(cells) < 2 and origin - y < 100:
                    raise RuntimeError('No throttle from the bound forward control')
            if y <= target and (not all_way or value('Arrived') == 1):
                elapsed = time.monotonic() - departed
                break
        else:
            raise RuntimeError('Never reached the next stretch')
        if timed:
            captured = intervals(timing('end'))
            measured = summary(captured)
            if abs(measured['elapsed_s'] - elapsed) > 1.5:
                raise RuntimeError(f'Incomplete timing coverage {elapsed} {measured}')
            say('main loop', json.dumps(dict(vehicle=service['vehicle'], stereo=RENDERER, **measured)))
    with hold(1):
        time.sleep(3.5)
    stopped = value('Speed')
    after = inventory()
    say('altitude range', lowest, highest)
    if mode == 2 and (highest < 6000 or lowest > 200 or float(wire.state()['z']) > 200):
        raise RuntimeError('Flight did not take off and land')
    if mode == 3 and (lowest < -270 or highest > -195):
        raise RuntimeError('The boat left the water')
    if all_way:
        snap(prefix + 'terminal')
    say('clocks', 'wall seconds', round(elapsed, 2), 'play seconds', value('Seconds'),
        'game hours', value('Clock'), 'hour now', wire.script('GetGlobalValue GameHour'))
    missed = wire.script('player.AuxVarGetFlt "*FCHighwayMissing"')
    if missed != '0':
        say('missing deck, wheel, cab', *(wire.script(f'player.AuxVarGetFlt "*FCHighwayMissing" {n}') for n in (1, 2, 3)))
    say('stopped', stopped, 'gear', after, 'areas', areas, 'distinct cells', len(cells), 'missing cab frames', missed)
    last_play, last_hours = 0, 0
    errors = []
    for area in areas[1:] + ([0] if all_way else []):
        play, hours = (float(wire.script(f'player.AuxVarGetFlt "_FCHighway{key}" {area}'))
                       for key in ('Splits', 'Hours'))
        say('split', area, 'seconds', play, 'hours', hours)
        if play <= last_play or (scale > 0 and hours <= last_hours):
            errors.append(f'Invalid route clock at {area}')
        last_play, last_hours = play, hours
    if all_way:
        actual = abs(float(wire.script(f'(player.GetPos Y) - ({finish})')))
        logical = abs(float(wire.script(f'(player.AuxVarGetFlt "_FCHighwayY") - ({finish})')))
        if actual > 2 or logical > 1 or not value('Arrived'):
            raise RuntimeError(f'Terminal error {actual} world units, {logical} route units')
    expected = list(range(1, len(points) if all_way else 3))
    if (before != after or before[0] < 117 or not before[1] or areas != expected or stopped > 1 or
            len(cells) < 20 or wire.script('player.GetInWorldspace FCHighway') != '1'):
        raise RuntimeError('Did not retain a live driver and gear across the boundary')
    with hold(5):
        time.sleep(.4)
    if SCENARIO == 'miami':
        if missed != '0' or errors or not all_way or mode != 3:
            raise RuntimeError(f'Incomplete connection, missing vehicle ticks {missed}, {errors}')
        if boxes.press('Continue to High Water') is not True:
            raise RuntimeError(f'Missing Florida connection {boxes.buttons()}')
        land_wire.hold_on()
        try:
            land_wire.trip(dispatched=True)
            if value('') or desk.card_count() != '1':
                raise RuntimeError('Vehicle still active or license missing after return')
            say('continued through High Water and returned with license, tgm off')
        finally:
            land_wire.KERNEL.CloseHandle(land_wire.GAME)
        return
    if all_way and mode < 3:
        time.sleep(.6)
        if transfer:
            if missed != '0' or errors:
                raise RuntimeError(f'Incomplete leg, missing vehicle ticks {missed}, {errors}')
            return
        if boxes.press('Return to the stop') is not True:
            raise RuntimeError('No landing choice')
    if not wire.wait('cell', '000D00 kind 57', 20) or value('') or wire.script('player.GetDead') != '0' or inventory() != before:
        raise RuntimeError('Exit failed')
    if missed != '0':
        errors.append(f'Through road lost cab, wheel or deck for {missed} ticks')
    if errors:
        raise RuntimeError(', '.join(errors))
    say('complete, home with gear', before, 'tgm off')
