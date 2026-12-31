"""Private comparison. No FC driving script, automatic road pilot or camera control.

Run through private_run with highway_wire and a disposable new-vegas profile.
The two tests mount the same geography. A diagnostic marker admits the tester,
then the only movement input is the private game's own keyboard adapter.
"""
from pathlib import Path
import json
import os
import shutil
import time

import private_keys
import room
import wire
from stream_wire import timing, intervals, summary

STOCK = {'drivables': ('000AFE', 'flatbed'), 'horsecheck': ('000C25', 'horse'),
         'seatrial': ('000C14', 'canaveral'),
         'launchcheck': ('000C14', 'launch'), 'twincheck': ('000C1B', 'twin'),
         'flightstrip': ('000C1B', 'runway'), 'stockcontact': ('000AFE', 'flatbed')}
CUSTOM = {'kitcheck': ('000801', 'jackrabbit'), 'runnercheck': ('000820', 'runner'),
          'ramcheck': ('000821', 'ram'), 'relaycheck': ('000822', 'relay'), 'tugcheck': ('000823', 'tug')}
FREIGHT = {'tollcheck', 'tollfilm', 'passcheck', 'delivercheck'}
DISPATCH = {'yardrun', 'yardfilm', 'yardresume'} | FREIGHT
for case in DISPATCH:
    CUSTOM[case] = CUSTOM['kitcheck']
CUSTOM['parkfleet'] = CUSTOM['kitcheck']
CUSTOM['seatcheck'] = CUSTOM['kitcheck']
CUSTOM['bendcheck'] = CUSTOM['runnercheck']
CUSTOM['bendfilm'] = CUSTOM['runnercheck']
COURSES = ('bendcheck', 'bendfilm', 'spancheck', 'spanfilm')
CUSTOM['spancheck'] = CUSTOM['runnercheck']
CUSTOM['spanfilm'] = CUSTOM['runnercheck']
CONTACT = {'stockcontact': 46.162}
for test, car, radius in (('kitcontact', 'kit', 29.75), ('ridecontact', 'runner', 43.),
                          ('ramcontact', 'ram', 43.), ('relaycontact', 'relay', 43.),
                          ('tugcontact', 'tug', 43.), ('gradecontact', 'runner', 43.),
                          ('downcontact', 'runner', 43.), ('bridgecontact', 'runner', 43.),
                          ('crossingfilm', 'runner', 43.)):
    CUSTOM[test] = CUSTOM[car + 'check']
    CONTACT[test] = radius
# Measured staging points on the two sides of the first crest, in the
# same exterior. After spawning the car only throttle and brakes are used.
GRADES = {'gradecontact': '0 702464 45', 'downcontact': '0 656384 1069',
          'bridgecontact': '0 520500 45'}
GRADES['crossingfilm'] = GRADES['bridgecontact']
CLOTHES = {'runner': ('02042F', '020432'), 'ram': ('109A92', '0E78C6'),
           'relay': ('03064D', '028EAD'), 'tug': ('1264FE', '10A0D0')}
ADDON = 'FCRoadCars.esp'
TRIALS = ('footcheck', *STOCK, *CUSTOM)
PLUGIN = 'New Vegas Drivables.esm'
LOCAL = Path(__file__).resolve().parents[1]


def say(*args):
    print('Highway comparison', *args, flush=True)


def prepare(root, road, far, keys):
    if (root.parent != LOCAL or not root.name.startswith('private-wire-') or root.resolve() != root
            or os.environ.get('FC_TRAVERSAL_XR') == '1' or os.environ.get('FC_DIAGNOSTICS', 'off') != 'off'):
        raise RuntimeError('Need the private flat game and disposable operator')
    mode = os.environ['FC_HIGHWAY']
    if mode not in TRIALS or road.name != 'highway-parts' or far.name != 'highway-native':
        raise RuntimeError('Unexpected road for independent driving comparison')
    if mode in DISPATCH:
        # This case deliberately includes the live dispatcher and the player's
        # complete starting room, unlike the isolated road geometry probes.
        mods = {'Through road': road, 'Through road horizon': far, 'Test keyboard': keys}
        if mode == 'delivercheck':
            import road_course
            mods['Course observer'] = root / 'course'
            road_course.prepare(mods['Course observer'])
        return with_provider(root, mode, mods)
    # Keep the two master files and static landscape only. This replaces
    # the host trial's "OpenNV" entry before the disposable profile exists.
    bare = root / 'road'
    bare.mkdir()
    hall = LOCAL / 'asterisk-build/fresh'
    for path in (hall / 'OpenNV.esp', road / 'FCHighway.esp'):
        shutil.copyfile(path, bare / path.name)
    gifts = Path('nvse/user_defined_functions/FCVault/Gifts.txt')
    (bare / gifts).parent.mkdir(parents=True)
    shutil.copyfile(hall / gifts, bare / gifts)
    if mode in CONTACT:
        import road_contact
        road_contact.prepare(bare)
    if mode in COURSES:
        import road_course
        road_course.prepare(bare)
    for folder in ('meshes', 'textures'):
        shutil.copytree(road / folder, bare / folder)
    result = {'OpenNV': bare, 'Through road horizon': far, 'Test keyboard': keys}
    return with_provider(root, mode, result)


def with_provider(root, mode, result):
    if mode != 'footcheck':
        import flat_game as flat
        if PLUGIN in flat.MASTERS['new-vegas']:
            raise RuntimeError('Drivables was already loaded')
        directory = LOCAL / 'asterisk-build/Drivables'
        for file in (PLUGIN, 'NVSE/Plugins/NewVegasDrivables.dll', 'config/NewVegasDrivables.ini'):
            if not (directory / file).is_file():
                raise FileNotFoundError(file)
        # A master belongs before the two plugins, including when calculating
        # the startup quest form. This dictionary lives only in this worker.
        flat.MASTERS['new-vegas'] = (*flat.MASTERS['new-vegas'], PLUGIN)
        options = root / 'settings'
        (options / 'config').mkdir(parents=True)
        settings = {'NewVegasDrivables.ini': ('bWorldVehicleSpawning', 'bWorldPlacements', 'bWorldSites',
                                             'bVendorJerryCans', 'bVendorCoolant', 'bCoolantLoot',
                                             'bJerrycanLoot', 'bWildHorses', 'bHorseFeedDrops', 'bRidePopups', 'bStingers'),
                    'DrivablesTraffic.ini': ('bTraffic',)}
        for name, switches in settings.items():
            raw = (directory / 'config' / name).read_bytes()
            for flag in switches:
                old = (flag + '=1').encode('ascii')
                if raw.count(old) != 1:
                    raise ValueError(f'Unexpected setting {flag}')
                raw = raw.replace(old, (flag + '=0').encode('ascii'))
            if name == 'NewVegasDrivables.ini' and mode in CUSTOM:
                if raw.count(b'iCameraMotion=1') != 1:
                    raise ValueError('Unknown camera setting')
                raw = raw.replace(b'iCameraMotion=1', b'iCameraMotion=2')
            (options / 'config' / name).write_bytes(raw)
        result.update({'Comparison settings': options, 'New Vegas Drivables': directory})
    if mode in CUSTOM:
        pack = (LOCAL / 'asterisk-build' / ('road-stage' if os.environ.get('FC_ROAD_STAGE') == '1' else '')
                / 'road-cars')
        if not (pack / ADDON).is_file():
            raise FileNotFoundError(ADDON)
        result['Long Haul road-car add-on'] = pack
    return result


def preflight(profile):
    if profile.name != 'new-vegas':
        raise RuntimeError('Private flat New Vegas required')
    names = (profile / 'plugins.txt').read_text().splitlines()
    layers = (profile / 'modlist.txt').read_text().splitlines()
    expected = ['FalloutNV.esm', 'HonestHearts.esm', 'OldWorldBlues.esm', 'LonesomeRoad.esm']
    if os.environ['FC_HIGHWAY'] != 'footcheck':
        expected.append(PLUGIN)
    expected.extend(('OpenNV.esp', 'FCHighway.esp'))
    if os.environ['FC_HIGHWAY'] in CUSTOM:
        expected.append(ADDON)
    if names != expected:
        raise RuntimeError(f'Unexpected load order {names}')
    if any(k in label.lower() for label in layers for k in ('uhmatt', 'seated', 'filthycasual', 'ttwvr')):
        raise RuntimeError('Another vehicle provider loaded')
    say('isolated profile', names, layers)


def start(course=None):
    private_keys.private_game()
    room.enter('Goodsprings')
    # Test entry only. Movement after the initial position is unassisted.
    sea = os.environ['FC_HIGHWAY'] == 'launchcheck'
    gate, origin = ('000807', '105 (-765824) (-180)') if sea else ('000805', '0 755712 45')
    origin = GRADES.get(os.environ['FC_HIGHWAY'], origin)
    offshore = os.environ['FC_HIGHWAY'] == 'seatrial'
    if offshore:
        # The solid pier beside the range tower. A swimmer can sink before
        # Drivables has acquired its launch. Board from the dock instead.
        origin = '-1640 -1171456 -178'
    if course is not None:
        origin = course.stage
    runway = os.environ['FC_HIGHWAY'] == 'flightstrip'
    if runway:
        gate = '000809'
    entry_move = 'player.MoveTo rGate'
    remote = course is not None or os.environ['FC_HIGHWAY'] in GRADES or offshore
    if remote:
        # Load the requested grid directly as part of the world change.
        # SetPosEx across unloaded cells can strand a new vehicle below LAND.
        x, y, z = map(float, origin.split())
        entry_move += f' ({x+500:.1f}) ({y-755712:.1f}) ({z-100:.1f})'
    if room.do(f'let rGate := GetFormFromMod "FCHighway.esp" "{gate}"',
               entry_move, refs='ref rGate\n') != '1' or not wire.wait('world', '000800 kind 65', 25):
        raise RuntimeError(f'No gate {gate} {wire.state()}')
    time.sleep(2)
    if remote:
        actual = float(wire.script('sv_Construct "%.3f" (player.GetPos Y)'))
        if abs(actual - y) > 128:
            raise RuntimeError(f'Road staging missed {y} at {actual}')
        time.sleep(3)
    entry = [] if runway or remote else [f'player.SetPosEx {origin}']
    if room.do(*entry, 'SetInCharGen 0', 'EnablePlayerControls 1 1 1 1 1 1 1', 'player.SetAngle Z 180',
               'player.SetAngle X 4', 'ToggleFirstPerson 1') != '1':
        raise RuntimeError('Setup failed')
    time.sleep(3)
    state = wire.state()
    say('staged mortal driver', gate, state['world'], state['cell'], state['z'], state['any_menu'])
    if offshore and abs(float(state['z']) + 228) > 20:
        raise RuntimeError(f'Canaveral pier missed at {state["z"]}')
    if (wire.script('player.GetDead') != '0' or wire.script('player.AuxVarGetFlt "_FCHighway"') != '0'
            or state['any_menu'] != '0'):
        raise RuntimeError('Another motion provider, menu or dead driver')


def observe(seconds):
    moved = time.monotonic()
    cells = set()
    while time.monotonic() - moved < seconds:
        # The operator can be between truncating and filling its state file.
        # Retry only incomplete snapshots. Always reject a real loading state.
        for _ in range(6):
            state = wire.state()
            if state.keys() >= {'loading', 'world', 'cell'}:
                break
            time.sleep(.01)
        else:
            raise RuntimeError('Missing road state')
        if not wire.alive() or state['loading'] != '0' or '000800 kind 65' not in state['world']:
            raise RuntimeError(f'Lost road {state}')
        cells.add(state['cell'])
        time.sleep(.1)
    return cells


def walk():
    origin = float(wire.script('player.GetPos Y'))
    forward = private_keys.binding(0)
    if timing('start') != 'timing':
        raise RuntimeError('No main-loop timing')
    with private_keys.held(forward):
        cells = observe(15)
    times = summary(intervals(timing('end')))
    end = float(wire.script('player.GetPos Y'))
    say('foot', origin, end, 'cells', len(cells), json.dumps(times))
    if (origin - end < 1000 or abs(times['elapsed_s'] - 15) > 1.0 or wire.script('player.GetDead') != '0'
            or wire.script('player.AuxVarGetFlt "_FCHighway"') != '0'):
        raise RuntimeError('Unassisted road walk failed')


def on_vehicle(expression):
    answer = wire.script('ref rCar\nbegin function {}\nlet rCar := player.AuxVarGetRef "*FCCompare"\n'
                         'if eval !(IsReference rCar)\nSetFunctionValue "missing"\nreturn\nendif\n'
                         f'SetFunctionValue ({expression})\nend')
    if answer == 'missing':
        raise RuntimeError('Lost spawned reference')
    return answer


def parking():
    """Watch native placement through first contact. No transform writes."""
    started = time.monotonic()
    samples = []
    for _ in range(17):
        reply = wire.script('ref rCar\narray_var aAt\nfloat fBodyHeight\nfloat fFrontHeight\nbegin function {}\n'
                            'let rCar := player.AuxVarGetRef "*FCCompare"\n'
                            'let aAt := rCar.GetNifBlockTranslation "Body" 1 0\n'
                            'if eval (ar_Size aAt) != 3\nSetFunctionValue "pending"\nreturn\nendif\n'
                            'let fBodyHeight := aAt[2]\n'
                            'let aAt := rCar.GetNifBlockTranslation "WheelFL" 1 0\n'
                            'if eval (ar_Size aAt) != 3\nSetFunctionValue "pending"\nreturn\nendif\n'
                            'let fFrontHeight := aAt[2]\n'
                            'SetFunctionValue (sv_Construct "%.2f/%.2f/%.2f" (rCar.GetPos Z) fBodyHeight fFrontHeight)\nend')
        samples.append(f'{time.monotonic() - started:.2f}:{reply}')
        if time.monotonic() - started > 4 or reply in ('does not compile', 'did not run'):
            break
        time.sleep(.085)
    say('parking s:root/body/front', *samples)
    if samples[-1].count('/') != 2:
        raise RuntimeError('Vehicle graph missing from the parking bay')


def read(label):
    fields = ['rCar.GetPos X', 'rCar.GetPos Y', 'rCar.GetPos Z', 'rCar.GetAngle Z', 'rCar.DrvGetVehicleSpeed',
              'rCar.DrvGetVehicleCondition', 'IsPC1stPerson', 'player.GetPos Y', 'player.GetDead',
              'player.AuxVarGetFlt "_FCHighway"', 'rCar.GetAngle X', 'rCar.GetAngle Y']
    reply = on_vehicle('sv_Construct "' + ' '.join('%.3f' for _ in fields) + '" '
                       + ' '.join(f'({field})' for field in fields))
    say(label, reply, 'menu', wire.state()['any_menu'])
    data = list(map(float, reply.split()))
    expected = (6, 7) if os.environ['FC_HIGHWAY'] in DISPATCH else (0,)
    if len(data) != len(fields) or data[8] or data[9] not in expected:
        raise RuntimeError('Dead driver or another controller active')
    return data


def mounted():
    return on_vehicle('rCar == (DrvGetPlayerVehicle)') == '1'


def driver_fit():
    """Compare the actual rider and steering node on the same parked tick.

    At the southern test heading, negative world Y is forward and negative
    world X is right. Keep the observed yaw and all three offsets in the log.
    """
    parts = ''
    for ref, bone in [('rCar', 'Steering'), ('rCar', 'DriverSeat'), ('player', 'Bip01 Pelvis'),
                      ('player', 'Bip01 Head'), ('player', 'Bip01 L Hand'), ('player', 'Bip01 R Hand')]:
        parts += f'let aAt := {ref}.GetNifBlockTranslation "{bone}" 1 0\n'
        parts += 'if eval (ar_Size aAt) != 3\nSetFunctionValue "unavailable"\nreturn\nendif\n'
        for i, axis in enumerate('XYZ'):
            parts += f'let fA := aAt[{i}] - rCar.GetPos {axis}\nlet sAll := sAll + $fA + " "\n'
    raw = wire.script('ref rCar\narray_var aAt\nstring_var sAll\nfloat fA\nbegin function {}\n'
                      'let rCar := player.AuxVarGetRef "*FCCompare"\nlet sAll := ""\n'
                      + parts + 'SetFunctionValue sAll\nend')
    if raw == 'unavailable':
        raise RuntimeError('Seat positions unavailable')
    values = list(map(float, raw.split()))
    if len(values) != 18:
        raise RuntimeError('Invalid seat measurement')
    for i, label in enumerate(('rim', 'anchor', 'hips', 'head', 'left', 'right')):
        x, y, z = values[i * 3:i * 3 + 3]
        say('fit', label, round(-x, 1), round(-y, 1), round(z, 1))
    if os.environ['FC_HIGHWAY'] == 'seatcheck':
        # Each hand should land on its own side of the 29-unit rim.
        for index, side in ((12, 1.), (15, -1.)):
            dx, dy, dz = (values[index + j] - values[j] for j in range(3))
            if not (12. < side * dx < 17. and abs(dy) < 3. and abs(dz) < 3.):
                raise RuntimeError('Hand missed the steering wheel')


def check_rig(owner, code):
    """Load and validate the issued model before calling the physics provider."""
    reply = wire.script(f'''ref rModel
begin function {{}}
let rModel := GetFormFromMod "{owner}" "{code}"
if eval !(IsFormValid rModel)
    SetFunctionValue "missing"
    return
endif
SetFunctionValue (ModelHasBlock rModel "WheelFL")
end''')
    say('check rig', code, reply)
    if reply != '1':
        raise RuntimeError(f'Invalid custom front hub {reply}')
    time.sleep(1.)


def road_marker():
    """Supply a stationary ground-level XMarker in this disposable test.

    Match the dispatch bay at a distant surveyed start. The camera and
    player have character-controller clearance and are unsuitable as the
    terrain reference. This happens before the vehicle is requested.
    """
    response = wire.script('''ref rMarker
ref rAnchor
float fWest
float fNorth
float fRoad
float fY
float fZ
begin function {}
let rMarker := GetFormFromMod "FalloutNV.esm" "000010"
if eval !(IsFormValid rMarker)
    SetFunctionValue "missing"
    return
endif
let fWest := player.GetPos X
let fNorth := player.GetPos Y
let fZ := player.GetPos Z
let fY := fNorth - 620
let fRoad := GetP2PRayCastRange fWest fY (fZ + 160) fWest fY (fZ - 248) 6
if fRoad < 160 || fRoad > 320
    SetFunctionValue "no-ground"
    return
endif
let fRoad := fZ - 248 + fRoad
let rAnchor := player.PlaceAtMe rMarker 1 0 0
if eval !(IsReference rAnchor)
    SetFunctionValue "no-marker"
    return
endif
rAnchor.SetPosEx fWest fNorth fRoad
rAnchor.SetAngle Z 180
player.AuxVarSetRef "*FCVehicleDatum" rAnchor
SetFunctionValue (sv_Construct "%.3f %.3f %.3f" (rAnchor.GetPos X) (rAnchor.GetPos Y) (rAnchor.GetPos Z))
end''')
    say('bay on grade', response)
    if len(response.split()) != 3:
        raise RuntimeError(f'No launch datum on the road {response}')
    return 'player.AuxVarGetRef "*FCVehicleDatum"'


def spawn(owner, code, anchor, offset):
    result = wire.script(f'''ref rModel
ref rRide
ref rAnchor
begin function {{}}
let rAnchor := {anchor}
if eval !(IsReference rAnchor)
    SetFunctionValue "unknown-bay"
    return
endif
let rModel := GetFormFromMod "{owner}" "{code}"
if eval !(IsFormValid rModel)
    SetFunctionValue "unknown-model"
    return
endif
let rRide := DrvSpawnVehicle rModel rAnchor {offset}
if eval !(IsReference rRide)
    SetFunctionValue "unavailable"
    return
endif
player.AuxVarSetRef "*FCCompare" rRide
SetFunctionValue 1
end''')
    say('spawn request', owner, code, anchor, result)
    if result != '1':
        raise RuntimeError('Could not instantiate ride at gate')


def parking_line():
    """One of each assembly in unoccupied bays, using the same grounded marker."""
    start()
    for i, test in enumerate(('runnercheck', 'kitcheck', 'ramcheck', 'tugcheck', 'relaycheck')):
        code, name = CUSTOM[test]
        check_rig(ADDON, code)
        distance = 620 + i * 597
        spawn(ADDON, code, 'GetFormFromMod "FCHighway.esp" "00080A"', f'{distance} 0')
        time.sleep(1.)
        at = read('waiting ' + name)
        if (abs(at[0]) > 2 or abs(at[1] - 755712 + distance) > 2 or abs(at[2]) > 5
                or abs(at[3] - 90.) > 1 or abs(at[4]) > .05 or at[5] < 99.
                or on_vehicle('rCar.HasLoaded3D') != '1'):
            raise RuntimeError(f'Misaligned parked vehicle {name}')
    say('parking line complete')


def seat_check():
    """Measure the mounted camera, the wheel and both hands on each real rig."""
    start()
    for i, key in enumerate(('kit', 'runner', 'ram', 'relay', 'tug')):
        code, name = CUSTOM[key + 'check']
        check_rig(ADDON, code)
        spawn(ADDON, code, 'GetFormFromMod "FCHighway.esp" "00080A"', f'{620 + i * 597} 0')
        time.sleep(1.5)
        say('parked seat', name, 'request', on_vehicle('DrvMount rCar'))
        for _ in range(24):
            if mounted():
                break
            time.sleep(.25)
        if not mounted():
            raise RuntimeError('No driver in ' + name)
        if not i:
            time.sleep(2.)
            private_keys.press(205, .13)
            private_keys.press(28, .13)
        time.sleep(5.)
        driver_fit()
        if not read('seated ' + name)[6]:
            enter_cab(set(), diagnostic=False)
        time.sleep(1.2)
        if not read('eyes ' + name)[6] or not mounted():
            raise RuntimeError('First person unavailable for ' + name)
        cab_eye(centre=key == 'ram')
        private_keys.press(private_keys.binding(5), .2)
        time.sleep(1.)
        if mounted():
            room.do('TapControl 5')
        for _ in range(20):
            if not mounted():
                break
            time.sleep(.25)
        if mounted():
            raise RuntimeError('Still seated in ' + name)
        time.sleep(1.)
    say('fleet seats complete')


def cab_eye(*, centre=False):
    """Measure the final view relative to the visible body at rest facing south."""
    raw = wire.script('''ref rCar
array_var aAt
float fEyeX
float fEyeY
float fEyeZ
float fHeading
begin function {}
let rCar := player.AuxVarGetRef "*FCCompare"
let aAt := rCar.GetNifBlockTranslation "Body" 1 0
if eval (ar_Size aAt) != 3
    SetFunctionValue "missing"
    return
endif
GetCameraTranslation fEyeX fEyeY fEyeZ 0
let fEyeX := aAt[0] - fEyeX
let fEyeY := aAt[1] - fEyeY
let fEyeZ := fEyeZ - aAt[2]
let fHeading := rCar.GetAngle Z
SetFunctionValue (sv_Construct "%.3f %.3f %.3f %.3f" fEyeX fEyeY fEyeZ fHeading)
end''')
    yaw = float(wire.script('player.GetAngle Z'))
    say('eye right/forward/up/heading', raw, 'player yaw', yaw)
    if len(raw.split()) != 4:
        raise RuntimeError('Seat camera measurements unavailable')
    right, forward, height, heading = map(float, raw.split())
    # The left-seat rigs park facing south. Turning left into the cab
    # from the driver's door used to retain a view out the far window.
    in_seat = abs(right) < 3. if centre else -32. < right < -26.
    if not (in_seat and 17. < forward < 24. and 143. < height < 147.
            and 89. < heading < 91. and 179. < yaw < 181.):
        raise RuntimeError('First person camera is outside the forward seat')
    return right, forward, height


def ride(course=None):
    mode = os.environ['FC_HIGHWAY']
    owner = ADDON if mode in CUSTOM else PLUGIN
    code, model = (CUSTOM if mode in CUSTOM else STOCK)[mode]
    for gear in CLOTHES.get(model, ('1264FE',)):
        if room.do(f'let rGear := GetFormFromMod "FalloutNV.esm" "{gear}"', 'player.AddItem rGear 1 1',
                   'player.EquipItem rGear 0 1', refs='ref rGear\n') != '1':
            raise RuntimeError('Cannot fit diagnostic outfit')
        time.sleep(.35)
        equipped = wire.script('ref rGear\nbegin function {}\n'
                               f'let rGear := GetFormFromMod "FalloutNV.esm" "{gear}"\n'
                               'SetFunctionValue (player.GetEquipped rGear)\nend')
        say('outfit', gear, equipped)
        if equipped != '1':
            raise RuntimeError('Missing driver outfit')
    offset = '830 (-1160)' if mode == 'launchcheck' else '620 0'
    if mode == 'seatrial':
        offset = '830 (-2640)'
    if mode in CUSTOM:
        check_rig(owner, code)
    anchor = 'player'
    if mode in GRADES or course is not None:
        anchor = road_marker()
    elif mode in CONTACT or mode in CUSTOM:
        anchor = 'GetFormFromMod "FCHighway.esp" "00080A"'
    spawn(owner, code, anchor, offset)
    if mode in CONTACT:
        parking()
    else:
        time.sleep(2)
    at = read('parked')
    say('fuel, capacity, access', on_vehicle('rCar.DrvGetFuel'), on_vehicle('rCar.DrvGetFuelCapacity'),
        on_vehicle('rCar.DrvGetVehicleUseFailure player'))
    result = on_vehicle('DrvMount rCar')
    say('mount request', result)
    for _ in range(16):
        time.sleep(.4)
        if mounted():
            break
    if not mounted():
        read('refused')
        raise RuntimeError('Driver did not actually mount')
    time.sleep(2.5)
    read('boarded')
    if wire.state()['any_menu'] != '0':
        import boxes
        say('prompt', boxes.open_menu(), boxes.buttons())
        raise RuntimeError('First ride prompt requires review')
    # 1.1.1 presents a private overlay on a fresh character. It does not
    # appear in MenuMode. Right and Enter answer "No tips" once, as on screen.
    private_keys.press(205, .13)
    private_keys.press(28, .13)
    time.sleep(1.2)
    if not mounted():
        raise RuntimeError('Ride lost while answering the first-use prompt')
    controls = [private_keys.binding(i) for i in range(4)]
    say('controls', controls)
    if mode in CONTACT:
        import road_contact
        from contextlib import nullcontext
        from pov_capture import take
        film = mode == 'crossingfilm'
        if film:
            time.sleep(9.)
            enter_cab(set())
            if not read('at the bridge')[6]:
                raise RuntimeError('Could not enter the driving seat')
            cab_eye()
            time.sleep(9.)
        with take('drivables-crossing') if film else nullcontext():
            road_contact.drive(controls, read, observe, CONTACT[mode], grade=mode in GRADES,
                               crossing=509440 if film or mode == 'bridgecontact' else None)
            if film and not read('past the bridge')[6]:
                raise RuntimeError('Lost the drivers view')
        if not mounted():
            raise RuntimeError('Driver lost during contact probe')
        return
    from pov_capture import take
    if course is not None:
        import road_course
        from contextlib import nullcontext
        time.sleep(9)
        enter_cab(set())
        if not read('cab ready')[6]:
            raise RuntimeError('Could not enter the driving seat')
        # Use the same settle time and elapsed-time window with readback
        # off and on. The encoder's 30 fps clock is not the main loop.
        time.sleep(10)
        movie = mode in ('bendfilm', 'spanfilm')
        label = 'drivables-span' if mode.startswith('span') else 'drivables-bend'
        with take(label) if movie else nullcontext():
            if timing('start') != 'timing':
                raise RuntimeError('Missing course timing')
            began = time.monotonic()
            try:
                road_course.drive(course, on_vehicle, controls, mounted)
            finally:
                clock = summary(intervals(timing('end')))
                wall = time.monotonic() - began
                say('course timing', mode, json.dumps(clock), 'wall', round(wall, 2))
            if abs(clock['elapsed_s'] - wall) > 1.:
                raise RuntimeError('Course clock mismatch')
        if not read('finished bend')[6]:
            raise RuntimeError('Cab view lost during bend')
        return
    if mode in CUSTOM:
        time.sleep(19)
        read('settled')
        driver_fit()
    if mode == 'seatrial':
        time.sleep(6)
        with take('drivables-' + model):
            open_sea(at, controls)
        return
    with take('drivables-' + model):
        if mode in ('twincheck', 'flightstrip'):
            flew = flight(at, controls)
        else:
            cruise, steer, brake = exercise(mode, at, controls)
    if mode in ('twincheck', 'flightstrip'):
        if not flew:
            raise RuntimeError('Sustained climb not confirmed')
        return
    if (not mounted() or at[1] - brake[1] < 700 or cruise[4] <= 1 or abs(steer[3] - cruise[3]) < .2
            or brake[4] >= cruise[4] or abs(brake[7] - brake[1]) > 600):
        raise RuntimeError('Movement, steering or braking not confirmed')


def open_sea(at, controls):
    """Hold the launch on a stretch of surveyed water and check a real turn."""
    cells = set()
    if not mounted() or abs(at[2] + 260) > 150:
        raise RuntimeError('The launch was not afloat at the start')
    time.sleep(.6)
    started = time.monotonic()
    with private_keys.held(controls[0]):
        while True:
            cells.update(observe(.5))
            cruise = read('open water')
            if abs(cruise[2] + 260) > 150 or not mounted():
                raise RuntimeError('Launch left the water')
            if cruise[1] < -1195650 or time.monotonic() - started > 25:
                break
    with private_keys.held(controls[2]):
        cells.update(observe(.62))
    steer = read('turn seaward')
    cells.update(observe(1.3))
    with private_keys.held(controls[1]):
        for _ in range(43):
            cells.update(observe(.15))
            if abs(float(on_vehicle('rCar.DrvGetVehicleSpeed'))) < .7:
                break
    cells.update(observe(1.4))
    brake = read('after sea brake')
    metre = (at[1] - brake[1]) * .0142875
    say('launch south metres', round(metre, 1), 'cells', len(cells), 'time', round(time.monotonic() - started, 1))
    if (not mounted() or len(cells) < 3 or metre < 150 or cruise[4] < 1
            or abs((steer[3] - cruise[3] + 180) % 360 - 180) < .2 or brake[4] >= cruise[4]
            or abs(brake[2] + 260) > 150 or brake[5] < at[5] or abs(brake[7] - brake[1]) > 600):
        raise RuntimeError('Incomplete open-water movement, steering or braking')


def flight(at, controls):
    """Use throttle and the private mouse axis throughout rotation."""
    time.sleep(1)
    legs = []
    with private_keys.held(controls[0]):
        for _ in range(9):
            observe(1.35)
            legs.append(read('roll'))
            if legs[-1][5] < 50:
                return False
            if legs[-1][4] > 26:
                break
    with private_keys.held(controls[0], mouse_up=5):
        for _ in range(11):
            observe(.68)
            legs.append(read('back'))
            if legs[-1][5] < 50:
                return False
            if legs[-1][2] - at[2] > 1100:
                break
    with private_keys.held(controls[0]):
        for _ in range(6):
            observe(1.35)
            legs.append(read('climb'))
    rise = max(step[2] - at[2] for step in legs)
    south = at[1] - legs[-1][1]
    say('flight', 'rise', rise, 'south', south, 'mounted', mounted())
    return south > 5000 and mounted() and all(row[2] - at[2] > 500 and row[4] > 12 for row in legs[-3:])


def enter_cab(cells, *, diagnostic=True):
    pov = private_keys.binding(13)
    say('POV', pov, 'disabled', wire.script('IsControlDisabled 13'))
    private_keys.press(pov, .12)
    cells.update(observe(.45))
    view = read('after tap')
    if not view[6]:
        say('POV control tap', room.do('TapControl 13'))
        cells.update(observe(.75))
        view = read('after control')
    if diagnostic and not view[6]:
        # Report command-based views separately from ordinary input.
        say('diagnostic view request', room.do('ToggleFirstPerson 1'))
        cells.update(observe(.65))


def exercise(mode, at, controls):
    time.sleep(1)
    cells = set()
    if timing('start') != 'timing':
        raise RuntimeError('No timing for independent driving test')
    with private_keys.held(controls[0]):
        cells.update(observe(3))
        moving = read('throttle')
        say('throttle down', wire.script(f'IsKeyPressed {controls[0]} 1'), wire.script('IsControlPressed 0'),
            on_vehicle('rCar.DrvGetFuel'))
    if moving[4] < 1 and mode in ('launchcheck', 'twincheck', 'flightstrip'):
        private_keys.press(47)
        time.sleep(2)
        read('ignition')
    with private_keys.held(controls[0]):
        cells.update(observe(6))
        cruise = read('cruise')
    if mode in CUSTOM:
        # End the view test while the car is still pointing down the
        # straight. A held curve during a camera switch crosses the verge.
        with private_keys.held(46):
            cells.update(observe(2.2))
            read('look back')
        cells.update(observe(.55))
        with private_keys.held(controls[1]):
            stopped = time.monotonic() + 3.4
            while time.monotonic() < stopped:
                cells.update(observe(.10))
                if float(on_vehicle('rCar.DrvGetVehicleSpeed')) < 6.5:
                    break
        read('before cab')
        enter_cab(cells)
        with private_keys.held(controls[0]):
            cells.update(observe(2.4))
        cockpit = read('end view')
        if not cockpit[6] or abs(cockpit[0]) > 100. or cockpit[1] < 732672.:
            raise RuntimeError('Did not hold the lane through the cab test')
    with private_keys.held(controls[3]):
        cells.update(observe(.16 if mode in CUSTOM else .32))
    steer = read('coast and steer')
    with private_keys.held(controls[1]):
        cells.update(observe(.7))
        brake = read('brake')
    times = summary(intervals(timing('end')))
    say('travel', round(at[1]-brake[1], 1), 'cells', len(cells), 'timing', json.dumps(times))
    if mode in CUSTOM and (abs(brake[0]) > 100. or brake[1] < 732672.):
        raise RuntimeError('Steering test ran off the straight')
    return cruise, steer, brake


def run():
    course = None
    if os.environ['FC_HIGHWAY'] in COURSES:
        import road_course
        course = road_course.Course.survey(over_water=os.environ['FC_HIGHWAY'] in ('spancheck', 'spanfilm'))
    if os.environ['FC_HIGHWAY'] == 'seatcheck':
        return seat_check()
    if os.environ['FC_HIGHWAY'] == 'parkfleet':
        return parking_line()
    start(course)
    if os.environ['FC_HIGHWAY'] == 'footcheck':
        return walk()
    return ride(course)
