"""Diagnostic framing for the two dispatch plates in a private_run worker.

Use focus(profile, MOJAVE, press=True) in flat first person after putting the
card away. Positioning is diagnostic. Only the bound Use key selects a job.

For a simulator take, stand(profile) before rolling, then use the two strings
from xr_reveal(CAPITAL) as separate spectator cues at about 20 mm. Let the
second cue finish before cutting to the hand. With spectator off, pass
*xr_pose(CAPITAL) to the simulator, settle, then confirm(profile, CAPITAL).
press(profile, CAPITAL) repeats the checks and sends one private key press.
These pose suggestions do not drive the simulator or record anything.
"""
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


def _binding(profile, destination):
    plate = _plate(destination)
    wire, index = _private(profile)
    if destination == CAPITAL and profile.name != 'ttw':
        raise RuntimeError('Capital dispatch requires the TTW profile')
    wanted = f'form {index}{plate.ref} kind 58'
    seen = wire.script('GetCrosshairRef', 4)
    if seen != wanted:
        raise RuntimeError(f'Crosshair expected {wanted}, saw {seen}')
    # Recheck the exact loaded reference and its base in the same frame as
    # the input binding. Never substitute a direct Activate or quest write.
    east = 'if GetModIndex "TaleOfTwoWastelands.esm" == 255\n    return\nendif' if destination == CAPITAL else ''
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
if IsControlDisabled 5 || IsControlPressed 5
    return
endif
SetFunctionValue (GetControl 5)
end''', 4)
    if not key.isdigit() or not 0 < int(key) < 255:
        raise RuntimeError(f'Plate, license, dispatch state or Activate binding failed: {key}')
    return wire, key


def confirm(profile, destination):
    """Read-only confirmation. Fail if the target is not ready for Use."""
    _binding(profile, destination)
    return True


def press(profile, destination):
    """One bound key through the private child. Require a new job for this plate."""
    wire, key = _binding(profile, destination)
    return _send(wire, key, destination)


def _send(wire, key, destination):
    try:
        if 'keys' not in wire.order('keys', key, 4).split():
            raise RuntimeError('No in-game keyboard in the private child')
    finally:
        # The wire services orders on successive 250 ms ticks. Release on
        # the very next tick, even if the first acknowledgement failed.
        if 'keys' not in wire.order('keys', '', 4).split():
            raise RuntimeError('Private child did not acknowledge release')
    for _ in range(8):
        result = wire.script('''begin function {}
if player.AuxVarGetFlt "_FCTripPhase" > 0
    SetFunctionValue (player.AuxVarGetFlt "_FCTripTo")
else
    SetFunctionValue 0
endif
end''', 4)
        if result == str(destination + 1):
            return True
        if result != '0':
            break
        time.sleep(.1)
    raise RuntimeError(f'Use on {_plate(destination).ref} did not open the expected job: {result}')


def focus(profile, destination, *, press=False):
    """Find the real plate in flat first person. Return the verified yaw and pitch."""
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
            checked, key = _binding(profile, destination)
            if press:
                _send(checked, key, destination)
            return yaw, pitch
    raise RuntimeError(f'No crosshair hit on {plate.ref} from the stand, last saw {seen}')
