"""Observe the public medicine run from the private game's actual driver's seat."""
from contextlib import nullcontext
from dataclasses import dataclass
import math
import time

import private_keys
import road_comparison as road
import wire


@dataclass(frozen=True)
class State:
    y: float
    speed: float
    job: float
    loaded: float
    doses: float
    caps: float
    called: float
    pursuing: float
    status: float
    driver: float
    target: float
    bay: float
    rival: float
    velocity: float
    disabled: float
    aboard: float
    dead: float
    phase: float

    def chase(self):
        return (self.job == 3 and self.called == self.pursuing == self.driver == self.target == 1
                and self.status == 5 and not self.disabled and abs(self.rival - self.bay) > 35
                and self.velocity > .6)


FIELDS = (
    'rCar.GetPos Y', 'rCar.DrvGetVehicleSpeed',
    'player.AuxVarGetFlt "_FCRoadJob"', 'player.AuxVarGetFlt "_FCRoadLoaded"',
    'player.GetItemCount rDose', 'player.GetItemCount rMoney',
    'player.AuxVarGetFlt "_FCRoadCalled"', 'player.AuxVarGetFlt "_FCRoadPursued"',
    'iState', 'iDriver', 'iTarget', 'player.AuxVarGetFlt "_FCRoadBayY"',
    'rRival.GetPos Y', 'fVelocity', 'rRival.GetDisabled', '(DrvGetPlayerVehicle) == rCar',
    'player.GetDead', 'player.AuxVarGetFlt "_FCHighway"')


# Keep all fields in one engine call. Separate reads could combine an
# old rival position and a new target. Split the format across short
# statements so the NVSE compiler can read every argument.
def manifest():
    parts = []
    for i in range(0, len(FIELDS), 6):
        fields = FIELDS[i:i + 6]
        spec = ('%z ' if i else '') + ' '.join('%.3f' for _ in fields)
        args = ('sManifest ' if i else '') + ' '.join(f'({field})' for field in fields)
        parts.append(f'    let sManifest := sv_Construct "{spec}" {args}')
    return '\n'.join(parts)


READ = '''string_var sManifest
ref rCar
ref rRival
ref rDose
ref rMoney
ref rDriver
int iState
int iDriver
int iTarget
float fVelocity
begin function {}
    let rCar := player.AuxVarGetRef "_FCRoadPickup"
    let rRival := GetFormFromMod "FCRoadCars.esp" "000841"
    let rDose := GetFormFromMod "FalloutNV.esm" "0E2C6F"
    let rMoney := GetFormFromMod "FalloutNV.esm" "00000F"
    let rDriver := player.AuxVarGetRef "_FCRoadDriver"
    if eval !(IsReference rCar) || !(IsReference rRival)
        return
    endif
    if eval (rRival.HasLoaded3D) && !(rRival.GetDisabled)
        let iState := DrvGetRideState rRival
        let fVelocity := rRival.DrvGetVehicleSpeed
        let iTarget := (DrvGetRideTarget rRival) == rCar
        if eval (IsReference rDriver) && ((DrvGetRideDriver rRival) == rDriver) && !(rDriver.GetDead)
            let iDriver := 1
        endif
    endif
''' + manifest() + '\n    SetFunctionValue (sv_Construct "%z" sManifest)\n    sv_Destruct sManifest\nend'


def sample(aboard=True):
    result = wire.script(READ)
    if len(result.split()) != len(FIELDS):
        raise RuntimeError(f'Missing delivery telemetry {result}')
    step = State(*map(float, result.split()))
    road.say('medicine', result)
    if step.dead or step.aboard != int(aboard) or step.phase != (7 if aboard else 6):
        raise RuntimeError('Unexpected driver, health or ownership')
    return step


def test(scenario, controls):
    from pov_capture import take
    paid = scenario in ('passcheck', 'delivercheck')
    first = sample()
    if (first.job != (2 if paid else 1) or first.loaded or first.called or first.pursuing
            or not first.disabled or not road.mounted()):
        raise RuntimeError('Unexpected load or Viper before departure')
    road.say('medicine fields', *State.__annotations__)
    if scenario == 'delivercheck':
        return deliver(first, controls)
    if scenario == 'tollfilm' and wire.script('IsPC1stPerson') != '0':
        raise RuntimeError('Expected a native chase view')
    points = []
    with take('drivables-toll') if scenario == 'tollfilm' else nullcontext():
        deadline = time.monotonic() + 30
        with private_keys.held(controls[0]):
            while time.monotonic() < deadline:
                here = sample()
                points.append(here)
                if here.job == 7 or here.y < 742800:
                    break
                time.sleep(.18)
        with private_keys.held(controls[1]):
            for _ in range(32):
                here = sample()
                points.append(here)
                if here.speed < .7:
                    break
        time.sleep(.75)
        last = sample()
    if (last.speed >= 1. or last.y >= 742800 or last.loaded != 1 or last.doses != first.doses + 3
            or last.caps != first.caps - (40 if paid else 0)):
        raise RuntimeError('Did not brake beyond the gate with correct inventory')
    if paid:
        if last.job != 5 or any(not p.disabled or p.called or p.pursuing or p.status for p in points):
            raise RuntimeError('Paid passage failed')
    else:
        pursuit = [p for p in points if p.chase()]
        if len(pursuit) < 3 or max(p.rival for p in pursuit) - min(p.rival for p in pursuit) < 300:
            raise RuntimeError('Living driver, movement and pursuit target not confirmed together')
        road.say('verified chase', len(pursuit), 'samples, intercepted at', pursuit[0].y)
    road.say('gate passed', 'paid' if paid else 'risk', last.caps, 'caps', last.doses, 'doses')


def stop_position():
    reply = wire.script('''ref rStack
begin function {}
let rStack := GetFormFromMod "FCHighway.esp" "000821"
if eval (IsReference rStack) && !(rStack.GetDisabled)
    SetFunctionValue (sv_Construct "%.3f %.3f %.3f %.0f" (rStack.GetPos X) (rStack.GetPos Y) (player.GetDistance rStack) (rStack.HasLoaded3D))
endif
end''')
    x, y, distance, loaded = map(float, reply.split())
    if not 680000 < y < 701000 or abs(x) > 5000:
        raise RuntimeError('Missing service shoulder')
    return x, y, distance, loaded


def walk_to_stop(controls):
    """Pick a movement key from the actual world heading after dismount."""
    x, y, distance, loaded = stop_position()
    if not loaded or distance > 1750:
        raise RuntimeError('Unloaded stop or parked too far away')
    target = (x + 86, y)
    start = time.monotonic()
    while time.monotonic() < start + 21:
        _, _, distance, loaded = stop_position()
        if not loaded:
            raise RuntimeError('Lost the service shoulder')
        if distance < 130:
            return
        at = wire.script('sv_Construct "%.3f %.3f %.3f" (player.GetPos X) (player.GetPos Y) (player.GetAngle Z)')
        px, py, heading = map(float, at.split())
        dx, dy = target[0] - px, target[1] - py
        turn = round((math.degrees(math.atan2(dx, dy)) - heading) / 90) % 4
        key = (0, 3, 1, 2)[turn]
        road.say('walk', px, py, heading, 'toward', *target, key, distance)
        with private_keys.held(controls[key]):
            time.sleep(max(.08, min(.5, math.hypot(dx, dy) / 590.)))
        time.sleep(.12)
    raise RuntimeError('Could not walk up to the tire sign')


def deliver(first, controls):
    import road_course
    import room
    _, y, _, _ = stop_position()
    course = road_course.Course.survey(stop=y)
    controls = dict(controls)
    controls.update({i: private_keys.binding(i) for i in (2, 3)})
    if wire.script('IsPC1stPerson') != '1':
        road.enter_cab(set(), diagnostic=False)
    if not road.read('hauling')[6]:
        raise RuntimeError('Need the first-person view')
    road_course.drive(course, road.on_vehicle, controls, road.mounted)
    here = sample()
    if (here.job != 5 or here.called or here.pursuing or here.doses != first.doses + 3
            or here.caps != first.caps - 40 or here.loaded != 1 or here.speed >= 1):
        raise RuntimeError('Missing medicine or wrong account at tire stack')
    if room.do('TapControl 5') != '1':
        raise RuntimeError('No exit input')
    for _ in range(20):
        time.sleep(.25)
        if not road.mounted():
            break
    time.sleep(1.)
    sample(aboard=False)
    walk_to_stop(controls)
    private_keys.press(controls[5], .22)
    paid = sample(aboard=False)
    if (paid.loaded or paid.job != 6 or paid.doses != first.doses or paid.caps != first.caps + 40):
        raise RuntimeError('Wrong fee or inventory after drop')
    private_keys.press(controls[5], .22)
    again = sample(aboard=False)
    if paid.doses != again.doses or paid.caps != again.caps or again.job != 6:
        raise RuntimeError('Shipment could be handed in twice')
    road.say('delivered once', first.caps, here.caps, paid.caps, paid.doses)
