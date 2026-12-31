"""Drive the through road using private game bindings. No desktop input or travel shortcuts."""
from contextlib import contextmanager
import json
import math
import os
from pathlib import Path
import secrets
import time

import psutil

import boxes
import machine_wire as desk
import private_keys
import road_comparison
import room
import wire
from stream_wire import intervals, summary, timing

LOCAL = Path(__file__).resolve().parents[1]
# The through road and its distant blocks share the same terrain grade.
# A pre-rebuild road would put two colliding surfaces under the tires.
BUILD = LOCAL / 'asterisk-build'
ROAD = BUILD / ('road-stage/highway-parts' if os.environ.get('FC_ROAD_STAGE') == '1' else 'highway-parts')
HORIZON = ROAD.parent / 'highway-native'
PLUGINS = ('FCHighway.esp',)
EXTRA_MODS = desk.EXTRA_MODS
WIRE_MOD = Path(__file__).resolve().parent / 'obj/timing'
DISPLAY = (1920, 1080)
WISHES = (('bDisable360Controller', 1), ('fDefaultMasterVolume', 0))
SCENARIO = os.environ.get('FC_HIGHWAY', 'drive')
RENDERER = os.environ.get('FC_TRAVERSAL_XR') == '1'
# The flat profile needs enough depth precision to keep the pavement
# separate from LAND at range. Never override a headset's near plane.
if not RENDERER:
    WISHES += (('fNearDistance', 12), ('iMultiSample', 4), ('iMaxAnisotropy', 16), ('bTransparencyMultisampling', 1))
CONNECTIONS = {'vault13': ('vault13', 'Vault 13'), 'arroyo': ('arroyo', 'Arroyo'),
               'midwest': ('midwest', 'the Midwest'), 'miami': ('florida', 'High Water')}
WEST = ('vault13', 'arroyo')
MOVIES = {'cabs': ((4, 'jackrabbit'), (6, 'night-mail'), (5, 'pioneer'), (1, 'fleet-77')),
          'chase': ((4, 'jackrabbit-chase'), (6, 'night-mail-chase'),
                    (5, 'pioneer-chase'), (1, 'fleet-77-chase')),
          'truckview': ((1, 'fleet-77-chase'),),
          'pickup': ((4, 'salvage-pickup'),),
          'showboat': ((3, 'skiff-chase'),),
          'flyover': ((2, 'kestrel-chase'),),
          'journey': ((2, 'capital-to-keys'),), 'airwalk': ((2, 'air-to-sea'),)}
if SCENARIO in ('sea', 'coast', 'miami', 'reloadboat', 'journey', 'airwalk', 'showboat', 'launchcheck',
                'boatdrive', 'coastgrid', 'routegrid', 'seatrial', 'whole') or SCENARIO.endswith('link'):
    # Native depth is required for a moving hull's wake. A quiet still
    # with depth disabled is not a substitute for a moving-water test.
    WISHES += (('bUseWaterDepth', 1), ('bUseWaterDisplacements', 1), ('bUseWaterReflections', 1),
               ('bUseWaterHiRes', 1), ('iWaterReflectWidth', 1024), ('iWaterReflectHeight', 1024))
if SCENARIO in road_comparison.TRIALS:
    if SCENARIO in road_comparison.CUSTOM:
        PLUGINS += (road_comparison.ADDON,)
    before_launch = road_comparison.preflight
    EXTRA_MODS = desk.EXTRA_MODS if SCENARIO in (*road_comparison.DISPATCH, 'crossingfilm', 'seatcheck') else ()
if SCENARIO in CONNECTIONS:
    if RENDERER or os.environ.get('FC_LAND') != CONNECTIONS[SCENARIO][0] or os.environ.get('FC_ASSIST_PARTS') == '1':
        raise RuntimeError('Expected a private flat connection without inventory assistance')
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
    for part in ('Worn', 'Patched', 'Curved', 'Graded'):
        if not (ROAD / f'meshes/FCHighway/{part}Asphalt.nif').is_file():
            raise RuntimeError(f'Missing {part} pavement. Rebuild the through road.')
    if not (HORIZON / 'LODSettings/FCHighway.DLODSettings').is_file():
        raise FileNotFoundError('Build the matching highway-native horizon before driving')
    if SCENARIO in road_comparison.TRIALS:
        return road_comparison.prepare(root, ROAD, HORIZON, keys)
    mods = {'Through road': ROAD, 'Through road horizon': HORIZON}
    if RENDERER:
        if rt_trial.RECORD or rt_trial.PHASE != 'probe':
            raise RuntimeError('Only an isolated, unrecorded simulator drive is supported')
        return {**mods, **rt_trial.prepare(root)}
    if SCENARIO in CONNECTIONS:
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
    if scenario in road_comparison.TRIALS and scenario not in road_comparison.DISPATCH:
        return road_comparison.run()
    if scenario in ('coastgrid', 'routegrid'):
        import scenery_wire
        return scenery_wire.run(scenario, ROAD, call)
    if scenario == 'horizon':
        return horizon()
    comparisons = {'truckdrive': (4, False), 'boatdrive': (3, False), 'planedrive': (2, False),
                   'traindrive': (6, False), 'fleetdrive': (1, False)}
    mode, all_way = {**comparisons, **{case: (4, False) for case in road_comparison.DISPATCH}, 'drive': (1, False), 'whole': (1, True), 'air': (2, True), 'link': (2, True),
                     'cabs': (4, False), 'chase': (4, False), 'outside': (4, False), 'truckview': (1, False),
                     'journey': (2, True), 'airwalk': (2, True),
                     'showboat': (3, False), 'flyover': (2, True), 'pickup': (4, False),
                     'salvage': (4, False), 'repairview': (4, False),
                     'contact': (4, False), 'coachcontact': (5, False),
                     'vault13': (4, False), 'arroyo': (5, False), 'midwest': (6, False),
                     'reload': (1, False), 'reloadtrain': (6, False), 'reloadboat': (3, False),
                     'roadlink': (1, True), 'airlink': (2, True),
                     'car': (4, False), 'scout': (4, True), 'carlink': (4, True),
                     'bus': (5, False), 'coach': (5, True), 'buslink': (5, True),
                     'train': (6, False), 'mail': (6, True), 'raillink': (6, True),
                     'sea': (3, False), 'coast': (3, True), 'miami': (3, True)}[scenario]
    service = next(route for route in routes if route['number'] == mode)
    if RENDERER:
        if profile.name != 'ttw' or os.environ.get('FC_DIAGNOSTICS', 'off') not in ('off', ''):
            raise RuntimeError('Expected private TTW stereo drive')
        rt_trial.settled_title(wire.WIRE.parent)
        say('stereo simulator', rt_trial.snapshot(wire.WIRE.parent))
    if scenario in CONNECTIONS:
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
    # Test fixture only. Travel uses the live controls. The repair film additionally
    # turns the camera toward the parts without changing position or granting parts.
    call('SetInCharGen 0', 'set GameHour to 14',
         'let rItem := GetFormFromMod "OpenNV.esp" "001902"', 'player.AddItem rItem 1 1',
         'let rItem := GetFormFromMod "FalloutNV.esm" "00000F"', 'player.AddItem rItem 117 1',
         'let rItem := GetFormFromMod "FalloutNV.esm" "004336"', 'player.AddItem rItem 1 1',
         'let rItem := GetFormFromMod "OpenNV.esp" "000D01"', 'player.MoveTo rItem', refs='ref rItem\n')
    if not wire.wait('cell', '000D00 kind 57', 20):
        raise RuntimeError(f'Yard unreachable {wire.state()}')
    room.quiet()
    if scenario in road_comparison.DISPATCH:
        dispatch_drive(service, scenario == 'yardfilm')
        if scenario == 'yardresume':
            resume_drive(profile)
        return
    if scenario == 'outside':
        if RENDERER or os.environ.get('FC_DIAGNOSTICS') != 'current-highway':
            raise RuntimeError('Expected isolated exterior inspection')
        call('ToggleFirstPerson 1', 'let rKit := CompileScript "FCVault/Kit.txt"', 'Call rKit 0',
             refs='ref rKit\n')
        for mode in (4, 6, 2, 3):
            selected = next(item for item in routes if item['number'] == mode)
            before = at_stop()
            board(selected)
            inspect_views(selected, before)
        return
    if scenario in comparisons:
        if RENDERER or os.environ.get('FC_DIAGNOSTICS', 'off') != 'off' or profile.name != 'new-vegas':
            raise RuntimeError('Comparison needs the private flat game and single recorder')
        call('ToggleFirstPerson 1', 'let rKit := CompileScript "FCVault/Kit.txt"', 'Call rKit 0',
             refs='ref rKit\n')
        at_stop()
        board(service)
        return compare_route(service)
    if scenario == 'repairview':
        if RENDERER or os.environ.get('FC_DIAGNOSTICS', 'off') != 'off' or profile.name != 'new-vegas':
            raise RuntimeError('Expected the private flat game with a single recorder')
        from pov_capture import take
        call('ToggleFirstPerson 1', 'let rKit := CompileScript "FCVault/Kit.txt"', 'Call rKit 0',
             refs='ref rKit\n')
        before = at_stop()
        board(service)
        await_vehicle(service)
        with take('field-repair'):
            salvage_run(profile, service, before)
        return
    if scenario in MOVIES:
        if RENDERER or os.environ.get('FC_DIAGNOSTICS', 'off') != 'off' or profile.name != 'new-vegas':
            raise RuntimeError('Expected an isolated flat game without another recorder')
        from pov_capture import take
        call('ToggleFirstPerson 1', 'let rKit := CompileScript "FCVault/Kit.txt"', 'Call rKit 0',
             refs='ref rKit\n')
        for route, name in MOVIES[scenario]:
            selected = next(item for item in routes if item['number'] == route)
            before = at_stop()
            if scenario == 'pickup':
                board(selected)
                await_vehicle(selected)
            with take(name) as reader:
                if scenario != 'pickup':
                    time.sleep(1.6)
                    board(selected, read_stops=name in ('jackrabbit', 'capital-to-keys'))
                if reader.error:
                    raise reader.error
                if scenario in ('showboat', 'flyover'):
                    leg(selected, all_way, before, False)
                elif route == 2:
                    leg(selected, True, before, True)
                    skiff = next(item for item in routes if item['number'] == 3)
                    walk_to_pier(skiff, before)
                    leg(skiff, scenario == 'journey', before, False, 'linked-')
                else:
                    drive_by_hand(selected, before)
                time.sleep(1.4)
        return
    before = at_stop()
    board(service)
    if scenario in ('contact', 'coachcontact'):
        return wheel_survey(service, before)
    if scenario == 'salvage':
        return salvage_run(profile, service, before)
    transfer = scenario.endswith('link')
    leg(service, all_way, before, transfer, checkpoint=profile if scenario.startswith('reload') else None)
    if transfer:
        boat = next(route for route in routes if route['number'] == 3)
        walk_to_pier(boat, before)
        leg(boat, scenario != 'link', before, False, 'linked-')


def at_stop():
    if '000D00 kind 57' not in wire.state()['cell']:
        raise RuntimeError('Missing departure apron')
    call('player.SetPosEx 1950 -4050 45')
    time.sleep(2)
    before = inventory()
    say('at apron, scripted key, caps and weapon, mortal, collision on', before, wire.state())
    return before


def board(service, read_stops=False, *, cargo=None):
    with hold(5):
        time.sleep(.45)
    time.sleep(.75)
    if wire.script('MenuMode 1001') != '1':
        raise RuntimeError(f'No departures board {wire.state()}')
    if os.environ.get('FC_DIAGNOSTICS') == 'current-highway':
        desk.diagnostic_frame('highway-services')
    if boxes.press(service['vehicle']) is not True:
        raise RuntimeError(f'No {service["vehicle"]} on the board {boxes.buttons()}')
    if read_stops or os.environ.get('FC_DIAGNOSTICS') == 'current-highway':
        if not read_stops:
            desk.diagnostic_frame('highway-departures')
        if boxes.press('Stops and times') is not True:
            raise RuntimeError('Route stops not available')
        if read_stops:
            time.sleep(2.3)
        else:
            desk.diagnostic_frame('highway-stops')
        if boxes.press('Return to route') is not True:
            raise RuntimeError('Cannot return to departures')
    if cargo:
        for words in ('Medicine run', cargo):
            if boxes.press(words) is not True:
                raise RuntimeError(f'Cannot select {words} from {boxes.buttons()}')
        return
    if boxes.press('Board ' + service['vehicle']) is not True:
        raise RuntimeError(f'Cannot board from the displayed route {boxes.buttons()}')


def dispatch_drive(service, film):
    """Use the actual apron and public pickup. The fixture owns only the yard start."""
    from contextlib import nullcontext
    from pov_capture import take
    road = road_comparison
    for name in ('Ride', 'Inspect', 'Pursue', 'StandDown'):
        check = wire.script('ref rCall\nbegin function {}\n'
                            f'let rCall := CompileScript "FCRoadCars/{name}.txt"\n'
                            'SetFunctionValue (IsFormValid rCall)\nend')
        if check != '1':
            raise RuntimeError(f'Failed optional driving function {name}')
    call('EnablePlayerControls 1 1 1 1 1 1 1', 'ToggleFirstPerson 1',
         'let rKit := CompileScript "FCVault/Kit.txt"', 'Call rKit 0', refs='ref rKit\n')
    before = at_stop()
    cargo = None
    if SCENARIO in road.FREIGHT:
        cargo = 'Buy a pass' if SCENARIO in ('passcheck', 'delivercheck') else 'Run the toll'
    board(service, cargo=cargo)
    if not wire.wait('world', '000800 kind 65', 25):
        raise RuntimeError(f'Pickup did not reach the road, phase {value("")}')
    for _ in range(20):
        if value('') == 6:
            break
        time.sleep(.35)
    if value('') != 6 or value('Kit') or value('Route') != 4:
        raise RuntimeError(f'External road provider did not own the cab {value("")}, {value("Kit")}')
    call('player.AuxVarSetRef "*FCCompare" (player.AuxVarGetRef "_FCRoadPickup")')
    pos = road.read('dispatched')
    if road.on_vehicle('rCar.GetBaseObject == (GetFormFromMod "FCRoadCars.esp" "000801")') != '1':
        raise RuntimeError('Dispatched the wrong pickup')
    if abs(pos[0]) > 50 or abs(pos[1] - 755092) > 60:
        raise RuntimeError('Pickup did not arrive in the bay')
    controls = {i: private_keys.binding(i) for i in (0, 1, 5)}
    time.sleep(1.)
    if abs(road.read('waiting at bay')[2]) > 10:
        raise RuntimeError('Parked pickup did not settle at the road')
    with take('drivables-departure') if film else nullcontext():
        walk_up_and_drive(road, before, controls, pos, film)


def walk_up_and_drive(road, before, controls, pos, film):
    # Only movement and activation from here. No direct DrvMount,
    # Drive or SetPos calls can satisfy this test.
    say('driver door', wire.state().get('x'), wire.state().get('facing'))
    with private_keys.held(controls[0]):
        for _ in range(10):
            if float(road.on_vehicle('player.GetDistance rCar')) < 170.:
                break
    time.sleep(.3)
    say('approach', road.on_vehicle('player.GetDistance rCar'), wire.state().get('facing'),
        'target', road.on_vehicle('GetCrosshairRef == rCar'))
    say('activate', controls[5], 'disabled', wire.script('IsControlDisabled 5'),
        'access', road.on_vehicle('rCar.DrvGetVehicleUseFailure player'))
    if road.on_vehicle('GetCrosshairRef == rCar') != '1':
        raise RuntimeError('Player is not aiming at the pickup')
    say('Activate control tap')
    call('TapControl 5')
    # On a new save, placed vehicles ask about tips before boarding.
    # This is the provider's overlay, invisible to the vanilla menu API.
    time.sleep(1.6)
    private_keys.press(205, .13)
    private_keys.press(28, .13)
    time.sleep(1.8)
    if not road.mounted() and road.on_vehicle('GetCrosshairRef == rCar') == '1':
        say('Board after first-use prompt')
        call('TapControl 5')
        time.sleep(2.)
    if not road.mounted() or value('') != 7:
        say('mount refused', wire.state(), road.on_vehicle('rCar.DrvGetVehicleUseFailure player'))
        raise RuntimeError('Could not board the waiting pickup with Activate')
    road.read('entered from apron')
    if not road.mounted() or wire.state()['any_menu'] != '0':
        raise RuntimeError('Initial instructions still active')
    # Wait for the provider's mounting animation to release the camera.
    time.sleep(2.)
    if SCENARIO in road.FREIGHT:
        import road_toll
        return road_toll.test(SCENARIO, controls)
    if wire.script('IsPC1stPerson') != '1':
        road.enter_cab(set(), diagnostic=False)
    if not road.read('in the cab')[6]:
        raise RuntimeError('Need driver view')
    time.sleep(1.5)
    road.cab_eye()
    if value('Seconds') != 0 or value('Started'):
        raise RuntimeError('Clock ran while boarding the pickup')
    fuel = float(road.on_vehicle('rCar.DrvGetFuel'))
    started = time.monotonic()
    with private_keys.held(controls[0]):
        cells = road.observe(9.)
        driving = road.read('departed')
    with private_keys.held(controls[1]):
        for _ in range(22):
            if float(road.on_vehicle('rCar.DrvGetVehicleSpeed')) < .85:
                break
    road.observe(1.4)
    stopped = road.read('stopped at side')
    elapsed = time.monotonic() - started
    counted = value('Seconds')
    remaining = float(road.on_vehicle('rCar.DrvGetFuel'))
    say('dispatch', len(cells), 'cells', counted, 'seconds', value('Region'), 'region',
        'wall', round(elapsed, 2), 'fuel', fuel, remaining)
    if abs(counted - elapsed) > 2. or not 0 < remaining < fuel or stopped[5] < 99.:
        raise RuntimeError('Unexpected clock, fuel or vehicle damage')
    if (not road.mounted() or len(cells) < 2 or pos[1] - driving[1] < 3500 or value('Kit')
            or value('') != 7 or value('Seconds') < 5 or value('Region') != 1 or abs(stopped[4]) > 1.
            or abs(stopped[0]) > 80 or before != inventory()):
        raise RuntimeError('Incomplete pickup departure, braking or elapsed time')
    private_keys.press(controls[5], .2)
    time.sleep(1.)
    if road.mounted():
        say('Exit control tap')
        call('TapControl 5')
    for _ in range(15):
        if not road.mounted():
            break
        time.sleep(.25)
    time.sleep(.6)
    road.read('stepped out')
    if road.mounted() or value('') != 6 or value('Kit') or before != inventory():
        raise RuntimeError('Driver, gear and pickup did not separate at the roadside')


def resume_drive(profile):
    """Reload an on-foot checkpoint inside this worker's disposable profile."""
    root = private_keys.private_game().parent
    folder = profile / 'saves'
    name = 'SandyValleyShoulder'
    pair = [folder / (name + suffix) for suffix in ('.fos', '.nvse')]
    if (profile != root / 'organizer/profiles/new-vegas' or folder.resolve() != folder
            or not folder.is_dir() or any(p.exists() for p in pair)):
        raise RuntimeError('Need a fresh local save slot')
    road = road_comparison
    before = inventory()
    here = road.read('before save')
    if road.mounted() or value('') != 6 or not value('Started'):
        raise RuntimeError('Driver has not stepped out after a journey')
    fuel = float(road.on_vehicle('rCar.DrvGetFuel'))
    seconds = value('Seconds')
    call('player.AuxVarSetFlt "_FCShoulderProof" 1')
    say('checkpoint', wire.order('console', 'save ' + name, 15))
    time.sleep(4)
    if not all(p.is_file() and p.resolve() == p and p.stat().st_size > 100 for p in pair):
        raise RuntimeError('Missing game or extender save')
    call('player.AuxVarSetFlt "_FCShoulderProof" 2')
    if wire.script('player.AuxVarGetFlt "_FCShoulderProof"') != '2':
        raise RuntimeError('Save boundary not armed')
    say('reload', wire.order('console', 'load ' + name, 15))
    time.sleep(7)
    if (wire.script('player.AuxVarGetFlt "_FCShoulderProof"') != '1'
            or '000800 kind 65' not in wire.state()['world'] or not wire.alive()):
        raise RuntimeError('Checkpoint did not restore the road')
    call('player.AuxVarSetRef "*FCCompare" (player.AuxVarGetRef "_FCRoadPickup")')
    at = road.read('after load')
    remaining = float(road.on_vehicle('rCar.DrvGetFuel'))
    restored = value('Seconds')
    same = road.on_vehicle('rCar == (GetFormFromMod "FCRoadCars.esp" "000840")')
    say('shoulder', same, 'fuel', fuel, remaining, 'clock', seconds, restored, 'inventory', before, inventory())
    if (same != '1' or value('') != 6 or value('Route') != 4 or value('Kit') or road.mounted()
            or wire.script('player.AuxVarGetFlt "_FCRoadIssued"') != '1'
            or road.on_vehicle('rCar.HasLoaded3D') != '1' or abs(fuel - remaining) > .01
            or abs(here[5] - at[5]) > .01 or abs(at[4]) > .1 or abs(here[3] - at[3]) > 1.
            or any(abs(a-b) > 5. for a, b in zip(here[:3], at[:3])) or inventory() != before
            or restored < seconds or restored - seconds > 12.):
        raise RuntimeError('Vehicle identity, location, trip or supplies changed on load')
    # Read the clock in isolation. Other wire requests all take game ticks.
    def sample():
        start = time.monotonic()
        stamp = value('Seconds')
        end = time.monotonic()
        return (start + end) / 2, stamp, end - start

    start, first, left = sample()
    time.sleep(2.)
    stop, last, right = sample()
    elapsed, cost = stop - start, last - first
    say('road clock after reload', round(cost, 3), 'wall', round(elapsed, 3),
        'read time', round(left + right, 3))
    if not (.5 < cost < 3. and .80 * elapsed < cost < 1.2 * elapsed and left + right < .6):
        raise RuntimeError('Stopped trip clock was lost or doubled on load')
    say('restored parked pickup and trip clock')


def change_view(expected):
    private_keys.press(46, .25)
    view = wire.script('player.AuxVarGetFlt "*FCHighwayView"')
    first = wire.script('IsPC1stPerson')
    say('view selected', view, 'first', first, 'route', value('Route'), 'speed', value('Speed'))
    if view != str(expected) or first != str(int(expected == 0)):
        raise RuntimeError(f'Expected view {expected}, got {view}, first {first}')


def await_vehicle(service):
    end = time.monotonic() + 20
    while time.monotonic() < end and value('') != 2:
        time.sleep(.2)
    if value('') != 2 or value('Route') != service['number'] or wire.script('IsPC1stPerson') != '1':
        raise RuntimeError('Failed to board in first person')
    time.sleep(2)


def inspect_views(service, before):
    """Cycle the driver's exterior controls before departure. Recheck after disembarking."""
    await_vehicle(service)
    for view in (1, 2, 3, 0):
        change_view(view)
        desk.diagnostic_frame(f'highway-v{service["number"]}-{view}')
    change_view(1)
    with hold(5):
        time.sleep(.45)
    if not wire.wait('cell', '000D00 kind 57', 14) or value('') or inventory() != before:
        raise RuntimeError('Failed to leave with exterior view on')
    if wire.script('player.AuxVarGetFlt "*FCHighwayView"') != '0' or wire.script('IsPC1stPerson') != '1':
        raise RuntimeError('Camera stayed behind after exit')


def compare_route(service):
    """Original controller, same gates and dry runs as the independent comparison."""
    from pov_capture import take
    mode = service['number']
    view = {1: 'road-hauler', 2: 'road-twin', 3: 'road-launch', 4: 'road-chase', 6: 'road-train'}[mode]
    await_vehicle(service)
    change_view(1)
    steps = []

    def sample(label):
        fields = ('Y', 'Speed', 'Side', 'Heading')
        args = ' '.join(f'(player.AuxVarGetFlt "_FCHighway{k}")' for k in fields)
        reply = wire.script(f'sv_Construct "%.3f %.3f %.3f %.3f %.3f" {args} (player.GetPos Z)')
        say(view, label, reply)
        step = list(map(float, reply.split()))
        if len(step) != 5:
            raise RuntimeError(f'Lost route data {reply}')
        steps.append(step)
        return step

    def apply(binding, seconds, label):
        with hold(binding):
            road_comparison.observe(seconds)
            return sample(label)

    time.sleep(2)
    with take(view):
        at = sample('parked')
        road_comparison.observe(1)
        apply(0, 3, 'throttle')
        cruise = apply(0, 6, 'cruise')
        if mode == 2:
            apply(0, 4, 'climb')
            apply(3, .86, 'bank')
            apply(0, 4, 'level')
        elif mode == 6:
            apply(0, 4, 'more power')
            apply(1, 5, 'brake')
        else:
            steer = apply(3, .32, 'coast and steer')
            brake = apply(1, .7, 'brake')
            apply(2, .43, 'left')
            apply(0, 3, 'power')
            apply(1, 4, 'brake again')
        road_comparison.observe(.6)
        sample('finish')
    end = steps[-1]
    if (value('') != 2 or value('Route') != mode or value('Speed') < 0
            or at[0] - end[0] < 700 or wire.script('player.GetDead') != '0'
            or wire.script('player.AuxVarGetFlt "*FCHighwayMissing"') != '0'):
        raise RuntimeError('Lost vehicle or driver')
    if mode == 2:
        if end[4] - at[4] < 500:
            raise RuntimeError('No scheduled climb')
    elif mode == 6:
        if end[1] >= cruise[1]:
            raise RuntimeError('No rail braking')
    elif abs(steer[2] - cruise[2]) < .2 or brake[1] >= cruise[1]:
        raise RuntimeError('No steering or braking')


def drive_by_hand(service, before):
    """Accelerate, coast, put the wheel over, brake and exit via the actual controls."""
    await_vehicle(service)
    exterior = SCENARIO in ('chase', 'truckview', 'pickup')
    if exterior:
        change_view(1)
    cells = set()

    def observe(seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            state = wire.state()
            if (not wire.alive() or state['loading'] != '0' or state['any_menu'] != '0'
                    or '000800 kind 65' not in state['world']):
                raise RuntimeError(f'Lost vehicle {state}')
            cells.add(state['cell'])
            time.sleep(.15)

    train = service['mode'] == 'RAIL'
    with hold(0):
        observe(16 if train else 12)
        cruise = value('Speed')
    with hold(5):
        observe(.36)
    observe(1.5)
    coasting = value('Speed')
    if not 0 < coasting < cruise:
        raise RuntimeError(f'No coast after throttle release {cruise}, {coasting}')
    if exterior:
        change_view(2)
        with hold(0):
            observe(10)
    if not train:
        side = value('Side')
        with hold(3):
            observe(.62)
        latter = value('Side')
        with hold(0):
            observe(3)
        with hold(2):
            observe(.62)
        final = value('Side')
        if min(abs(latter - side), abs(final - latter)) < 12 or (latter - side) * (final - latter) >= 0:
            raise RuntimeError(f'No steering response {side}, {latter}, {final}')
        say('steering', side, latter, final)
    if exterior:
        change_view(3)
    with hold(0):
        observe(13)
    if exterior:
        change_view(0)
        with hold(0):
            observe(4)
    with hold(1):
        stop_by = time.monotonic() + 19
        while time.monotonic() < stop_by and value('Speed') > 0:
            observe(.3)
    observe(2)
    say('driver view', service['vehicle'], 'peak', cruise, 'coast', coasting, 'brake', value('Speed'),
        'distinct cells', len(cells), 'elapsed', value('Seconds'), 'hours', value('Clock'))
    if (cruise < service['speed'] * .8 or value('Speed') or len(cells) < 6 or inventory() != before
            or wire.script('player.AuxVarGetFlt "*FCHighwayMissing"') != '0' or wire.script('player.GetDead') != '0'):
        raise RuntimeError('Drive, gear or braking check failed')
    with hold(5):
        time.sleep(.45)
    if not wire.wait('cell', '000D00 kind 57', 14) or value('') or inventory() != before:
        raise RuntimeError('Missing driver on return to departure hall')


def pilot_inputs(mode, origin, points):
    """A few visible turns under actual input. Keep the final approach straight."""
    if SCENARIO not in MOVIES:
        return []
    span = origin - points[-1]['y']
    if mode == 2:
        return [(span * fraction, control, duration) for fraction, control, duration in (
            (.047, 3, 1.08), (.072, 2, 1.65), (.097, 3, .62), (.203, 5, .36),
            (.336, 2, 1.06), (.368, 3, 1.79), (.426, 2, .72),
            (.661, 3, 1.21), (.686, 2, 1.25), (.834, 5, .37))]
    # The walk ends at the right-hand rail of the channel. Steer away
    # from the pier first, then test both directions under power.
    return [(span * fraction, control, duration) for fraction, control, duration in (
        (.022, 2, 1.47), (.037, 3, 1.32), (.073, 5, .3),
        (.314, 2, 1.1), (.341, 3, 1.22), (.525, 5, .31),
        (.726, 2, 1.16), (.776, 3, .95), (.914, 5, .35))]


def pilot_views(mode, distance):
    """The same C key as the car. Fit each press between steering inputs."""
    if SCENARIO not in ('journey', 'airwalk', 'showboat', 'flyover'):
        return []
    cuts = ((.003, .062, .121, .165, .264, .385, .470, .550, .630, .728, .812, .898)
            if mode == 2 else (.005, .048, .085, .134, .212, .301, .385, .458, .552, .657, .789, .882))
    return [(fraction * distance, (i + 1) % 4) for i, fraction in enumerate(cuts)]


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


def continue_to_land():
    name = CONNECTIONS[SCENARIO][1]
    if boxes.press('Continue to ' + name) is not True:
        raise RuntimeError(f'Missing connection to {name} {boxes.buttons()}')
    land_wire.hold_on()
    try:
        land_wire.trip(dispatched=True)
        if value('') or desk.card_count() != '1':
            raise RuntimeError('Vehicle still active or license missing after return')
        say('continued through', name, 'and returned with license, tgm off')
    finally:
        land_wire.KERNEL.CloseHandle(land_wire.GAME)


def western_junction(service, gear):
    """Brake within Sandy Valley, well before the Colorado line."""
    origin = service['origin']
    cells = set()
    with hold(0):
        until = time.monotonic() + 50
        while time.monotonic() < until:
            state = wire.state()
            if state.get('loading') != '0' or state.get('any_menu') != '0' or not wire.alive():
                raise RuntimeError(f'Lost driver at western connection {state}')
            cells.add(state['cell'])
            if origin - float(state['y']) >= 32000:
                break
            time.sleep(.32)
        else:
            raise RuntimeError('Never reached the western connection')
    with hold(1):
        stop_by = time.monotonic() + 10
        while value('Speed') > 0 and time.monotonic() < stop_by:
            time.sleep(.15)
    if (len(cells) < 6 or value('Region') != 1 or value('Speed') or value('') != 2
            or wire.script('player.GetInWorldspace FCHighway') != '1' or inventory() != gear
            or wire.script('player.AuxVarGetFlt "*FCHighwayMissing"') != '0' or wire.script('player.GetDead') != '0'):
        raise RuntimeError(f'Failed to stop at Sandy Valley {wire.state()}')
    say('Sandy Valley transfer', len(cells), 'cells', value('Seconds'), 'seconds', value('Clock'), 'hours')
    with hold(5):
        time.sleep(.4)
    continue_to_land()


def wheel_survey(service, gear):
    """Sample the four displayed wheel nodes and the first collision under each.
    Read every position in one game tick. Leave the car and its controls alone.
    """
    await_vehicle(service)
    say('angles', *(wire.script(e) for e in ('ATan2 1 1', 'cos 180', 'sin 90')))
    probe = '''ref rCab
array_var aHub
float fX
float fY
float fZ
float fDown
float fHeight
string_var sAll
begin function {}
let rCab := BuildRef (GetModIndex "FCHighway.esp") (player.AuxVarGetFlt "_FCHighwayKit")
if eval !(IsReference rCab) || !(rCab.HasLoaded3D)
    SetFunctionValue "unloaded"
    return
endif
let sAll := sv_Construct "%.3f %.3f %.3f %.3f %.3f %.3f %.3f" (rCab.GetPos X) (rCab.GetPos Y) (rCab.GetPos Z) (rCab.GetAngle X) (rCab.GetAngle Y) (rCab.GetAngle Z) (player.AuxVarGetFlt "_FCHighwaySpeed")
'''
    for node in ('FrontL', 'FrontR', 'RearL', 'RearR'):
        origin_z = 'fZ - 16' if service['number'] == 5 and node == 'FrontL' else 'fZ + 180'
        probe += f'''let aHub := rCab.GetNifBlockTranslation "{node}" 1 0
let fX := aHub[0]
let fY := aHub[1]
let fZ := aHub[2]
let fDown := GetP2PRayCastRange fX fY ({origin_z}) fX fY (fZ - 380) 6
let fHeight := GetTerrainHeight fX fY
let sAll := sAll + (sv_Construct " %.3f %.3f %.3f %.3f %.3f" fX fY fZ fDown fHeight)
'''
    probe += 'SetFunctionValue sAll\nend'

    observations = []
    radius = {4: 29.75, 5: 36.05}[service['number']]

    def read():
        response = wire.script(probe)
        if response == 'unloaded':
            raise RuntimeError('Wheel model missing during survey')
        try:
            fields = list(map(float, response.split()))
        except ValueError as exc:
            raise RuntimeError(f'Bad wheel probe {response}') from exc
        if len(fields) != 27 or any(fields[i] <= 0 or fields[i] >= 560 for i in (10, 15, 20, 25)):
            raise RuntimeError(f'Bad suspension or collision return {response}')
        if not all(map(math.isfinite, fields)):
            raise RuntimeError(f'Nonfinite collision return {response}')
        hubs = fields[9::5]
        pavement = [z + ray - 380 for z, ray in zip(hubs, fields[10::5], strict=True)]
        clearance = radius / math.cos(math.radians(fields[3]))
        gaps = [z - height - clearance for z, height in zip(hubs, pavement, strict=True)]

        def rise(samples):
            return (sum(samples[:2]) - sum(samples[2:])) / 2

        observations.append((fields[3], rise(hubs), rise(pavement), max(map(abs, gaps))))
        print('Highway tread', response, flush=True)
        return fields[1]

    read()
    change_view(1)
    change_view(2)
    origin = json.loads((ROAD / 'road.json').read_text())['sections'][0]['west']
    # Sample both sides of a crest and two bends before braking.
    deadline = time.monotonic() + 150
    with hold(0):
        while time.monotonic() < deadline:
            if read() < origin - 120 * 1024:
                break
        else:
            raise RuntimeError('Suspension survey did not finish')
    with hold(1):
        while time.monotonic() < deadline and value('Speed'):
            read()
    read()
    invalid = wire.script('player.AuxVarGetFlt "*FCHighwayRoadGap"')
    grades = [a * b for angle, a, b, _ in observations if abs(angle) > 5]
    worst = max(row[-1] for row in observations)
    say('suspension out of range', invalid, 'positions', len(observations), 'steep', len(grades),
        'reversed', sum(product <= 0 for product in grades), 'worst clearance', worst)
    if invalid != '0' or not grades or min(grades) <= 0 or worst > 7:
        raise RuntimeError('Tire more than 10 cm from its contact, invalid cast or reversed pitch')
    if value('Speed') or inventory() != gear or wire.script('player.GetDead') != '0':
        raise RuntimeError('Suspension survey lost the driver')
    with hold(5):
        time.sleep(.32)
    if not wire.wait('cell', '000D00 kind 57', 14) or value(''):
        raise RuntimeError('Could not disembark after survey')


def salvage_run(profile, service, gear):
    """Use the keyboard adapter, the in-game workbench and an isolated moving save."""
    if RENDERER or service['number'] != 4:
        raise RuntimeError('Expected the private flat pickup')
    film = SCENARIO == 'repairview'
    if not film:
        await_vehicle(service)
    controls = {n: private_keys.binding(n) for n in (0, 1, 2, 3, 5, 7)}

    def use(key=5):
        private_keys.press(controls[key], .28)

    def part(fid, expression):
        return float(wire.script(f'ref rPart\nbegin function {{}}\nlet rPart := BuildRef (GetModIndex "FCHighway.esp") {fid}\n'
                                 f'SetFunctionValue ({expression})\nend'))

    def sets(label, expected):
        got = (value('Trail'), part(0x810, 'player.GetItemCount rPart'),
               part(0x811, 'player.GetItemCount rPart'), part(0x821, 'rPart.GetDisabled'))
        say(label, 'trail installed / road loose / trail loose / stripped', *got)
        if got != expected or inventory() != gear or wire.script('player.GetDead') != '0':
            raise RuntimeError(f'Wheel stock, health or starting gear changed at {label}: {got}')
        if value('') in (2, 4):
            flags = ''
            for where in ('FrontL', 'FrontR', 'RearL', 'RearR'):
                bits = ' '.join(f'(rCab.GetNifBlockFlag "{where}:{i}" 0)' for i in range(4))
                flags += wire.script('ref rCab\nbegin function {}\nlet rCab := BuildRef (GetModIndex "FCHighway.esp") '
                                     '(player.AuxVarGetFlt "_FCHighwayKit")\nSetFunctionValue (sv_Construct "'
                                     + '%.0f' * 4 + '" ' + bits + ')\nend')
            if flags != ('1100' if got[0] else '0011') * 4:
                raise RuntimeError(f'Wrong wheel or rim visibility at {label}: {flags}')

    def look_at(form, pitch, side=0):
        if not film or value('') != 4:
            raise RuntimeError('Expected an on-foot inspection shot')
        say('camera turn only', form, pitch, side)
        call(f'let rIt := BuildRef (GetModIndex "FCHighway.esp") {form}',
             f'player.SetAngle Z ((player.GetAngle Z) + (player.GetHeadingAngle rIt) + {side})',
             f'player.SetAngle X {pitch}', refs='ref rIt\n')
        time.sleep(1.8)

    def bench(text):
        use()
        answer = boxes.press(text)
        if answer is not True:
            raise RuntimeError(f'No {text} near pickup: {answer}')
        say('service', text, 'mode', value(''))

    def walk(x, y):
        # Park faces the player west. No position, camera or speed writes.
        start = time.monotonic()
        for axis, target, negative, positive in (('y', y, 2, 3), ('x', x, 0, 1)):
            for _ in range(6):
                state = wire.state()
                gap = float(state[axis]) - target
                if abs(gap) < (65 if axis == 'y' else 35):
                    break
                key = negative if gap > 0 else positive
                with private_keys.held(controls[key]):
                    while time.monotonic() - start < 15:
                        time.sleep(.05)
                        now = wire.state()
                        if now.get('loading') != '0' or now.get('any_menu') != '0' or now['world'] != state['world']:
                            raise RuntimeError(f'Interrupted search {now}')
                        left = float(now[axis]) - target
                        if left * gap <= 0 or abs(left) < 22:
                            break
                    else:
                        raise RuntimeError(f'Could not walk to parts at {x}, {y} from {state} now {now}')
                time.sleep(.17)
        state = wire.state()
        say('walked', state['x'], state['y'], state['z'], 'target', x, y,
            'near', wire.script('player.AuxVarGetFlt "*FCHighwayNear"'))
        if max(abs(float(state['x']) - x), abs(float(state['y']) - y)) > 80:
            raise RuntimeError('Walk failed to reach the work area')

    def brake():
        start = float(wire.state()['y'])
        with private_keys.held(controls[1]):
            end = time.monotonic() + 10
            while time.monotonic() < end and value('Speed'):
                time.sleep(.08)
        time.sleep(.3)
        if value('Speed') or value('') != 2:
            raise RuntimeError('The truck did not stop')
        distance = start - float(wire.state()['y'])
        say('stopped', value('Y'), 'braking distance', round(distance * .0142875, 2), 'm')
        return distance

    stock, loose, fitted = (0, 0, 0, 0), (0, 0, 1, 1), (1, 1, 0, 1)
    sets('start', stock)
    x = part(0x821, 'rPart.GetPos X')
    y = part(0x821, 'rPart.GetPos Y')
    say('stack', x, y, 'ready binding', controls[7])
    if not abs(y - value('Y')) < 80000 or abs(x) > 5000:
        raise RuntimeError('Missing first service shoulder')
    change_view(1)
    with private_keys.held(controls[0]):
        deadline = time.monotonic() + 80
        while time.monotonic() < deadline:
            time.sleep(.05)
            if float(wire.state()['y']) - y < 3400:
                break
        else:
            raise RuntimeError('Missed the first roadside stack')
    stock_stop = brake()
    if abs(value('Y') - y) > 1100 or wire.script('player.AuxVarGetFlt "*FCHighwayHint"') != '1':
        raise RuntimeError('No timely indication of the first stop')
    use(7)
    state = wire.state()
    say('parked', value(''), state['x'], state['y'], state['z'], wire.script('player.GetAngle Z'))
    if value('') != 4 or wire.script('IsPC1stPerson') != '1':
        raise RuntimeError('Could not get out of the pickup')
    stopped = value('Seconds')
    if not film:
        bench('Fit trail wheels')
        sets('no free set', stock)
    walk(x + 100, y)
    if film:
        look_at(0x821, 29)
    use()
    sets('salvaged', loose)
    if film:
        call('player.SetAngle Z 270', 'player.SetAngle X 8')
    else:
        use()
        sets('searched twice', loose)
    walk(float(state['x']) + 16, float(state['y']))
    if film:
        look_at(int(value('Kit')), 24, 43)
    bench('Fit trail wheels')
    sets('installed', fitted)
    if not film:
        bench('Fit road wheels')
        sets('removed', loose)
        bench('Fit trail wheels')
        sets('fitted again', fitted)
    else:
        time.sleep(2)
    bench('Drive on')
    if value('') != 2 or value('Seconds') - stopped < 4 or abs(value('Y') - float(state['y'])) > 55:
        raise RuntimeError('Lost the parked truck position or trip clock')
    if film:
        change_view(1)
        change_view(2)
    with private_keys.held(controls[0]):
        time.sleep(9)
        if SCENARIO == 'salvage':
            restore_moving_vehicle(profile, service, gear)
            sets('after reload', fitted)
        time.sleep(3)
        if value('Speed') < service['speed'] * .96:
            raise RuntimeError('Missing approach speed on trail tires')
    trail_stop = brake()
    if not 0 < trail_stop < stock_stop * .85:
        raise RuntimeError('Trail wheels failed to reduce stopping distance')
    sets('after streaming', fitted)
    if film:
        return
    use()
    if not wire.wait('cell', '000D00 kind 57', 14) or value(''):
        raise RuntimeError('Missing driver on return to departure hall')
    sets('returned', fitted)
    if SCENARIO == 'salvage':
        if at_stop() != gear:
            raise RuntimeError('Departure hall changed the original gear')
        board(service)
        await_vehicle(service)
        sets('boarded again', fitted)
        use()
        if not wire.wait('cell', '000D00 kind 57', 14) or value(''):
            raise RuntimeError('Could not leave the same truck')
    say('salvage passed', 'road', round(stock_stop * .0142875, 1), 'trail', round(trail_stop * .0142875, 1))


def restore_moving_vehicle(profile, service, gear):
    """Cross a verified private .fos and co-save boundary with the throttle held."""
    from recall_wire import _slot
    if RENDERER:
        raise RuntimeError('Expected a private flat checkpoint')
    name = 'FCRoute' + secrets.token_hex(6)
    pair = _slot(profile, name)
    game = wire.state()['process']

    def snapshot():
        state = wire.state()
        if (not wire.alive() or state.get('process') != game or state.get('loading') != '0'
                or state.get('any_menu') != '0' or wire.script('player.GetInWorldspace FCHighway') != '1'
                or wire.script('player.GetDead') != '0' or value('') != 2
                or value('Route') != service['number'] or inventory() != gear):
            raise RuntimeError(f'Lost the driver or vehicle during the checkpoint {state}')
        # The moving seat changes references at every streaming boundary.
        # Compare with the correct local bay at this instant, and read all
        # fields in one game tick. Successive wire calls can cross two bays.
        fields = ' '.join(f'(player.AuxVarGetFlt "_FCHighway{key}")'
                          for key in ('Y', 'Seconds', 'Clock', 'Speed', 'Kit', 'Region'))
        result = wire.script(f'''ref rBody
begin function {{}}
    let rBody := BuildRef (GetModIndex "FCHighway.esp") (player.AuxVarGetFlt "_FCHighwayKit")
    if eval (IsReference rBody) && (rBody.HasLoaded3D)
        SetFunctionValue (sv_Construct "%.3f %.3f %.6f %.3f %.0f %.0f %.3f" {fields} (player.GetPos Y))
    endif
end''')
        y, seconds, hours, speed, kit, region, position = map(float, result.split())
        rail_origin = json.loads((ROAD / 'road.json').read_text())['sections'][0]['west']
        berth = {1: 0, 3: 5, 4: 7, 6: 11}[service['number']]
        expected = 0x4000 + 16 * ((rail_origin - y) // 8192) + berth
        if kit != expected or abs(position - y) > 2:
            raise RuntimeError(f'Vehicle detached, expected {expected} with driver at {y}, observed {result}')
        return y, seconds, hours, speed, kit, region

    def command(action):
        order = f'{action} {name}'
        if wire.order('console', order, 15) != 'done: ' + order:
            raise RuntimeError(f'Private checkpoint {action} failed')

    saved = snapshot()
    if saved[3] < service['speed'] * .6 or saved[5] != 1:
        raise RuntimeError(f'No moving vehicle for checkpoint {saved}')
    say('saving on the move', saved)
    command('save')
    time.sleep(6)
    if not all(p.is_file() and p.resolve() == p and p.stat().st_size > 100 for p in pair):
        raise RuntimeError('Private save or co-save missing')
    later = snapshot()
    if saved[0] - later[0] < 4 * service['speed'] or later[1] - saved[1] < 4:
        raise RuntimeError(f'No progress before reload {saved} to {later}')
    say('before reload', later)
    command('load')
    time.sleep(1)
    if not wire.wait('loading', '0', 25):
        raise RuntimeError('Route reload timed out')
    time.sleep(.6)
    restored = snapshot()
    say('restored on the move', restored)
    y, seconds, hours, speed, kit, region = restored
    if not (later[0] + service['speed'] < y <= saved[0] + 1 and saved[1] <= seconds < later[1]
            and saved[2] <= hours < later[2] and speed >= saved[3] * .8 and region == saved[5]):
        raise RuntimeError('Vehicle, clock or saved progress did not roll back together')
    time.sleep(2)
    resumed = snapshot()
    if y - resumed[0] < service['speed'] or resumed[1] <= seconds or resumed[2] <= hours:
        raise RuntimeError('Vehicle failed to continue on the same throttle after reload')
    say('continued after reload', resumed)


def leg(service, all_way, before, transfer, prefix='', checkpoint=None):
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
    if SCENARIO in WEST:
        return western_junction(service, before)
    seen, areas, last, cells = set(), [], 0, set()
    samples = {'bend': 25000, 'crest': 76000, 'joint': origin - points[1]['y'] - 3900}
    if mode == 3 and all_way:
        # Eight bounded approach views of the working waterfronts.
        for i, point in enumerate(points[1:], 1):
            samples[f'port-{i}'] = origin - point['y'] - 9600
    border = 5 if SCENARIO == 'midwest' else 1
    target = finish + 600 if all_way else points[border]['y'] - 12000
    scale = float(wire.script('GetGlobalValue TimeScale'))
    say('departing', 'time scale', scale, 'hour', wire.script('GetGlobalValue GameHour'))
    duration = points[-1]['seconds'] if all_way else points[border]['seconds'] + 12000 / service['speed']
    end = time.monotonic() + duration * 1.45 + 60
    lowest, highest = float('inf'), -float('inf')
    previous_y = origin
    game = psutil.Process(int(wire.state()['process']))
    timed = (checkpoint is None and SCENARIO not in MOVIES
             and os.environ.get('FC_DIAGNOSTICS', 'off') in ('off', ''))
    reloaded = False
    commands = pilot_inputs(mode, origin, points)
    views = pilot_views(mode, origin - finish)
    controls = {n: private_keys.binding(n) for n in (0, 2, 3, 5)} if commands else {}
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
            if views and origin - y >= views[0][0]:
                _, view = views.pop(0)
                change_view(view)
                private_keys.set_key(controls[0])
            elif commands and origin - y >= commands[0][0]:
                _, control, duration = commands.pop(0)
                side = value('Side')
                private_keys.set_key(controls[control])
                time.sleep(duration)
                private_keys.set_key(controls[0])
                time.sleep(.33)
                moved = value('Side') - side
                say('pilot input', control, 'lateral response', round(moved, 1))
                if control != 5 and moved * (1 if control == 3 else -1) < 30:
                    raise RuntimeError('No steering response in the driver view')
            if checkpoint is not None and not reloaded and origin - y >= 21000:
                restore_moving_vehicle(checkpoint, service, before)
                reloaded = True
                continue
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
        if checkpoint is not None and not reloaded:
            raise RuntimeError('Missed the checkpoint')
        if all_way and (commands or views):
            raise RuntimeError('Missed a steering or camera input')
        if timed:
            captured = intervals(timing('end'))
            measured = summary(captured)
            if abs(measured['elapsed_s'] - elapsed) > 1.5:
                raise RuntimeError(f'Incomplete timing coverage {elapsed} {measured}')
            say('main loop', json.dumps(dict(vehicle=service['vehicle'], stereo=RENDERER, **measured)))
    # One short brake press stops a car. The mail diesel has a much
    # longer stopping distance. Use the published service brake and
    # observe the actual speed before requesting the station menu.
    brake = service.get('brake') or 1150
    stop_by = time.monotonic() + service['speed'] / brake + 5
    with hold(1):
        while value('Speed') > 0 and time.monotonic() < stop_by:
            time.sleep(.18)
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
    expected = list(range(1, len(points) if all_way else border + 2))
    if stopped > 1:
        raise RuntimeError(f"Service brake did not stop {service['vehicle']}, speed {stopped}")
    if (before != after or before[0] < 117 or not before[1] or areas != expected or
            len(cells) < 20 or wire.script('player.GetInWorldspace FCHighway') != '1'):
        raise RuntimeError('Did not retain a live driver and gear across the boundary')
    with hold(5):
        time.sleep(.4)
    if SCENARIO in ('miami', 'midwest'):
        if (missed != '0' or errors or (SCENARIO == 'miami' and (not all_way or mode != 3))
                or (SCENARIO == 'midwest' and (mode != 6 or value('Region') != 6))):
            raise RuntimeError(f'Incomplete connection, missing vehicle ticks {missed}, {errors}')
        return continue_to_land()
    if all_way and mode != 3:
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
