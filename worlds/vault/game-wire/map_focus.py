"""Diagnostic framing for the two dispatch plates in a private_run worker.

Use focus(profile, MOJAVE, press=True) in flat first person after putting the
card away. Positioning is diagnostic. The default taps the game's Use control.
On a fresh attempt method='keys' samples the private keyboard during a hold.
Neither path retries after sending input.

For a simulator take, stand(profile) before rolling, then use the two strings
from xr_reveal(CAPITAL) as separate spectator cues at about 20 mm. Let the
second cue finish before cutting to the hand. With spectator off, pass
*xr_pose(CAPITAL) to the simulator, settle, then press(profile, CAPITAL,
method='xr') to validate the reticle and tap A. The pose suggestions
themselves do not drive the simulator or record anything.
"""
import json
import math
from pathlib import Path
import re
import time
from typing import NamedTuple


MOJAVE, CAPITAL = 0, 1
# hall.py's stand (000801) is over the low tread, top Z14. Start just above
# the collision and let the feet settle. save.py and kit.py use eye Z1.88 m.
STAND = (0, -1752, 18)
UNIT = 70.0
EYE = 1.88 * UNIT


class Plate(NamedTuple):
    ref: str
    base: str
    center: tuple[float, float, float]


# begins.plates + hall.TABLE. Rotate half the plate height about X by -lean
# then Z by turn. The REFR itself is at the *foot* of the lettering.
PLATES = (Plate('000C5A', '0009A0', (-154.49570, -1395.35497, 57.17254)),
          Plate('000C5B', '0009A1', (168.81705, -1376.23627, 53.43047)))


def _plate(destination):
    if type(destination) is not int or destination not in (MOJAVE, CAPITAL):
        raise ValueError('Expected MOJAVE (0) or CAPITAL (1)')
    return PLATES[destination]


def angles(destination, eye=(*STAND[:2], EYE)):
    """Game angles in degrees. North is zero, positive pitch looks down."""
    dx, dy, dz = (a - b for a, b in zip(_plate(destination).center, eye))
    return math.degrees(math.atan2(dx, dy)), math.degrees(math.atan2(-dz, math.hypot(dx, dy)))


def _xr(destination, right, height, back, tilt=0):
    # kit.point: 23 cm to the tracked origin. The hand ray leaves 60 degrees
    # below the grip. Simulator yaw and pitch have the opposite signs to NV.
    eye = (right * UNIT, STAND[1] - back * UNIT, (height + .23) * UNIT)
    yaw, down = angles(destination, eye)
    return f'{right} {height} {back} {-yaw:.3f} {tilt - down:.3f} 0'


def xr_pose(destination):
    head = _xr(destination, 0, 1.65, 0)
    hand = _xr(destination, .20, 1.35, -.35, 60)
    return f'head pose {head}', f'hand r grip pose {hand}', f'hand r aim pose {hand}'


def xr_reveal(destination):
    """A wide, centered view of both placards, then a push toward one."""
    side = -.78 if destination == MOJAVE else .78
    end = _xr(destination, side, 1.56, -1.4)
    return 'spectator pose 0 2.14 .16 0 -18 0', f'spectator to {end} 3400'


def _private(profile):
    # Import lazily. Only private_run initializes these modules and redirects
    # wire.WIRE. Never use wire's default directory or any desktop key path.
    import flat_desktop
    import flat_game
    import wire

    flat_desktop.guard()
    root = wire.WIRE.parent
    organizer = root / 'organizer'
    profile = Path(profile)
    if (not root.name.startswith('private-wire-') or wire.WIRE.name != 'wire'
            or flat_game.HOME != organizer or profile.parent != organizer / 'profiles'
            or profile.name not in ('new-vegas', 'ttw')
            or any(not p.is_dir() or p.resolve() != p for p in
                   (profile, wire.WIRE / 'in', wire.WIRE / 'out'))):
        raise RuntimeError('Expected the private worker and its disposable profile')
    current = wire.state()
    if not wire.alive() or int(current.get('process', 0)) not in flat_game.games():
        raise RuntimeError('No live game owned by this worker')
    cell = re.fullmatch(r'form ([0-9A-F]{2})000800 kind 57', current.get('cell', ''))
    if not cell or any(current.get(field) != '0' for field in ('main_menu', 'loading', 'any_menu')):
        raise RuntimeError('Expected the vault in gameplay, with the card put away')
    return wire, cell[1]


def _pose(wire, lines):
    result = wire.script(f'''begin function {{}}
if MenuMode || (player.GetParentCell) != (GetFormFromMod "OpenNV.esp" "000800")
    SetFunctionValue 0
    return
endif
{lines}
SetFunctionValue 1
end''', 4)
    if result != '1':
        raise RuntimeError(f'Could not frame the table: {result}')


def stand(profile):
    """Place the player on the authored map step, facing north."""
    wire, _ = _private(profile)
    x, y, z = STAND
    _pose(wire, f'player.SetPosEx {x} {y} {z}\nplayer.SetAngle Z 0\nplayer.SetAngle X 0')
    # The wire publishes state just before processing each order. A slow
    # rendering tick can still report the cabinet on our first read.
    time.sleep(.5)
    for _ in range(14):
        state = wire.state()
        here = tuple(float(state.get(axis, 'nan')) for axis in 'xyz')
        if math.dist(here[:2], STAND[:2]) <= 3 and 10 <= here[2] <= 24:
            _private(profile)
            return here
        time.sleep(.1)
    raise RuntimeError(f'Did not settle on the low map step: {here}')


def _binding(profile, destination, *, expected=None, tap=False, xr=False):
    plate = _plate(destination)
    wire, index = _private(profile)
    if destination == CAPITAL and Path(profile).name != 'ttw':
        raise RuntimeError('Capital dispatch requires the TTW profile')
    wanted = f'form {index}{plate.ref} kind 58'
    seen = wire.script('GetCrosshairRef', 4)
    if seen != wanted:
        raise RuntimeError(f'Crosshair expected {wanted}, saw {seen}')
    # Recheck the exact loaded reference and its base in the same frame as
    # the input binding. Never substitute a direct Activate or quest write.
    east = 'if GetModIndex "TaleOfTwoWastelands.esm" == 255\n    return\nendif' if destination == CAPITAL else ''
    action = 'SetFunctionValue 1' if xr else 'SetFunctionValue (GetControl 5)'
    if expected is not None:
        # Use the same binding that was checked before the neutral tick.
        action = f'if (GetControl 5) != {int(expected)}\n    return\nendif\n'
        if tap:
            action += 'TapControl 5\n'
        action += f'SetFunctionValue {int(expected)}'
    # The headset uses its own A action. Never synthesize the keyboard
    # binding when the game says it is disabled. We can still exercise
    # the separate controller path without changing a single binding.
    disabled = '' if xr else 'IsControlDisabled 5 || '
    key = wire.script(f'''ref rPlate
ref rCard
begin function {{}}
SetFunctionValue 0
if MenuMode || (player.GetParentCell) != (GetFormFromMod "OpenNV.esp" "000800")
    return
endif
{east}
let rPlate := GetFormFromMod "OpenNV.esp" "{plate.ref}"
if IsFormValid rPlate == 0 || GetCrosshairRef != rPlate
    return
endif
if rPlate.GetDisabled || (rPlate.GetBaseForm) != (GetFormFromMod "OpenNV.esp" "{plate.base}")
    return
endif
let rCard := GetFormFromMod "OpenNV.esp" "000A50"
if player.AuxVarGetFlt "_FCLIssued" != 1 || player.GetItemCount rCard != 1 || player.AuxVarGetFlt "_FCLTray"
    return
endif
if player.AuxVarGetFlt "*FCLMode" || player.AuxVarGetFlt "*FCLNew" || player.AuxVarGetFlt "*FCLInspect"
    return
endif
if player.AuxVarGetFlt "_FCTripPhase" || player.AuxVarGetFlt "_FCTripOrigin" || player.AuxVarGetFlt "*FCRide" || player.AuxVarGetFlt "*FCKitPlace"
    return
endif
if {disabled}IsControlPressed 5
    return
endif
{action}
end''', 4)
    if (not key.isdigit() or not 0 < int(key) < 255 or (xr and key != '1')
            or (expected is not None and key != expected)):
        raise RuntimeError(f'Plate, license, dispatch state or Activate binding failed: {key}')
    return wire, key


def confirm(profile, destination, *, xr=False):
    """Read-only confirmation. Fail if the target is not ready for Use."""
    wire, _ = _binding(profile, destination, xr=xr)
    if xr:
        _simulator(wire)
    return True


def _simulator(wire):
    folder = wire.WIRE / 'xr'
    path = folder / 'state.json'
    if not path.is_file() or path.resolve() != path or time.time() - path.stat().st_mtime > 2:
        raise RuntimeError('No current private simulator state')
    try:
        state = json.loads(path.read_bytes())
    except (ValueError, OSError) as error:
        raise RuntimeError('Could not read the private simulator state') from error
    if (not isinstance(state, dict) or state.get('sessionRunning') is not True
            or state.get('actionsAttached') is not True
            or state.get('pid') != int(wire.state().get('process', 0))
            or not isinstance(state.get('controls'), dict) or state['controls'].get('a') is not False):
        raise RuntimeError('Need a live simulator for this game with A released')
    temp = folder / 'next.tmp'
    batch = folder / 'command.txt'
    if temp.exists() or temp.is_symlink() or batch.is_symlink():
        raise RuntimeError('Another simulator command is pending')
    if batch.exists():
        # The simulator keeps the latest command file, including one it
        # already consumed. Match the complete batch and live sequence.
        ack = folder / 'ack.txt'
        if not ack.is_file() or ack.resolve() != ack or ack.stat().st_mtime_ns < batch.stat().st_mtime_ns:
            raise RuntimeError('Another simulator command is pending')
        try:
            last = ack.read_text('ascii').splitlines()
            sent = batch.read_text('ascii').splitlines()
        except (OSError, UnicodeError) as error:
            raise RuntimeError('Could not verify the simulator acknowledgement') from error
        seq = state.get('cmdSeq')
        if (type(seq) is not int or seq < 1 or not sent or len(last) != 2
                or re.fullmatch(rf'seq={seq} frame=[0-9]+ error=-', last[0]) is None
                or last[1] != 'last=' + ' | '.join(sent)):
            raise RuntimeError('Another simulator command is pending')


def _keyboard(wire, key):
    # An unsupported command can also end in the word "keys".
    if wire.order('keys', key, 4).split() not in (['keys'], ['keys', 'sound']):
        raise RuntimeError('Private keyboard did not acknowledge ' + ('press' if key else 'release'))


def _sample(wire, key):
    # The adapter's acknowledgement only identifies the installed devices.
    # Measure the game-side reads in one tick before releasing the key.
    try:
        _keyboard(wire, key)
        sample = wire.script(f'(IsKeyPressed {key}) + 2 * (IsControlPressed 5) + 4 * (MenuMode)', 2)
    finally:
        _keyboard(wire, '')
    if not sample.isdigit() or not 0 <= int(sample) <= 7:
        return f'key {key} sample failed: {sample}'
    bits = int(sample)
    return f'key {key} down={bits & 1} Use={bits >> 1 & 1} menu={bits >> 2 & 1}'


def _submit(profile, destination, method):
    if method == 'xr':
        wire, _ = _binding(profile, destination, xr=True)
        _simulator(wire)
        # xrsim releases a timed press on a frame boundary.
        if wire.headset('btn a press 150') is not True:
            raise RuntimeError('No acknowledgement for simulator A')
        evidence = 'simulator A'
    elif method in ('tap', 'keys'):
        wire, key = _binding(profile, destination)
        # film.hpp starts with its private keyboard inactive. Let the game
        # observe neutral input before asking for a new press.
        _keyboard(wire, '')
        wire, key = _binding(profile, destination, expected=key, tap=method == 'tap')
        evidence = f'TapControl 5 bound to {key}' if method == 'tap' else _sample(wire, key)
    else:
        raise ValueError('Expected tap, keys or xr')
    print('Dispatch input', evidence, flush=True)
    for _ in range(8):
        result = wire.script('''begin function {}
SetFunctionValue 0
if player.AuxVarGetFlt "_FCTripPhase" == 1
    if player.AuxVarGetFlt "*FCTripPage" == 1 && MenuMode 1001
        SetFunctionValue (player.AuxVarGetFlt "_FCTripTo")
    endif
elseif player.AuxVarGetFlt "_FCTripPhase"
    SetFunctionValue -1
endif
end''', 4)
        if result == str(destination + 1):
            return True
        if result != '0':
            break
        time.sleep(.1)
    reticle = wire.script('GetCrosshairRef', 3)
    reach = wire.script('GetNumericGameSetting "iActivatePickLength"', 3)
    raise RuntimeError(f'Use on {_plate(destination).ref} did not open the expected job: '
                       f'{result}, {evidence}, reach {reach}, now looking at {reticle}')


def press(profile, destination, *, method='tap'):
    """Send one input to the confirmed plate and require its dispatch prompt."""
    return _submit(profile, destination, method)


def focus(profile, destination, *, press=False, method='tap'):
    """Find the real plate in flat first person. Return the verified yaw and pitch."""
    if method not in ('tap', 'keys'):
        raise ValueError('Flat first person requires tap or keys')
    plate = _plate(destination)
    x, y, _ = stand(profile)
    wire, index = _private(profile)
    if wire.script('IsPC1stPerson', 4) != '1':
        raise RuntimeError('Flat map framing needs first person')
    yaw, down = angles(destination, (x, y, EYE))
    # The camera may be higher or lower with a different player race.
    for delta in (0, .6, -.6, 1.3, -1.3, 2.1, -2.1, 3, -3, 4, -4):
        pitch = down + delta
        _pose(wire, f'player.SetAngle Z {yaw:.4f}\nplayer.SetAngle X {pitch:.4f}')
        seen = wire.script('GetCrosshairRef', 4)
        if seen == f'form {index}{plate.ref} kind 58':
            if press:
                _submit(profile, destination, method)
            else:
                confirm(profile, destination)
            return yaw, pitch
    raise RuntimeError(f'No crosshair hit on {plate.ref} from the stand, last saw {seen}')
