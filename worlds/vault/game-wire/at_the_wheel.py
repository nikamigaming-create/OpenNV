"""Driving a New Vegas Drivables vehicle with the player's own keys: gas, brake and steering, and nothing else."""
import math
import time

from eyes import apart, bearing
from locker import require
import private_keys
from on_foot import BACK, FORWARD, LEFT, RIGHT, say
import wire

CRUISE = 11.                    # metres a second on a straight


def dash():
    """What the vehicle under the driver says of itself. None when he sits in none."""
    said = wire.script('''ref rCar
float fX
float fY
float fZ
float fTurn
float fSpeed
float fFuel
float fHull
begin function {}
let rCar := DrvGetPlayerVehicle
if eval !(IsReference rCar)
    SetFunctionValue "none"
    return
endif
let fX := rCar.GetPos X
let fY := rCar.GetPos Y
let fZ := rCar.GetPos Z
let fTurn := rCar.GetAngle Z
let fSpeed := rCar.DrvGetVehicleSpeed
let fFuel := rCar.DrvGetFuel
let fHull := rCar.DrvGetVehicleCondition
SetFunctionValue (sv_Construct "%.1f %.1f %.1f %.2f %.2f %.2f %.1f" fX fY fZ fTurn fSpeed fFuel fHull)
end''')
    if said == 'none':
        return None
    x, y, z, turn, speed, fuel, hull = map(float, said.split())
    return {'at': (x, y, z), 'facing': turn % 360, 'speed': speed, 'fuel': fuel, 'hull': hull}


def drive(way, near=350, longest=240):
    """Along the points of ``way``. Slows down for bends and stops at the last one. Gives the metres driven."""
    keys = {name: private_keys.binding(control) for name, control in (('gas', FORWARD), ('brake', BACK), ('left', LEFT), ('right', RIGHT))}
    begun = moving = time.monotonic()
    left = list(way)
    before, driven, shown = dash(), 0., 0.
    require(before is not None, True, 'at the wheel')
    try:
        while left:
            now = dash()
            require(now is not None, True, 'still at the wheel')
            driven += math.dist(before['at'][:2], now['at'][:2]) / 70
            before = now
            far = math.dist(now['at'][:2], left[0][:2])
            if far < near:
                left.pop(0)
                continue
            off = (bearing(now['at'], left[0]) - now['facing'] + 180) % 360 - 180
            wanted = CRUISE if abs(off) < 12 else 6. if abs(off) < 40 else 3.5
            if len(left) == 1:
                wanted = min(wanted, max(2., far / 70 / 3))
            held = [keys['right' if off > 0 else 'left']] if abs(off) > 3 else []
            held += [keys['gas']] if now['speed'] < wanted else [keys['brake']] if now['speed'] > wanted + 3 else []
            private_keys.set_key(*held or [0])
            if now['speed'] > .5:
                moving = time.monotonic()
            require(time.monotonic() - moving < 8, True, f'moving, at {now} towards {left[0]}')
            require(time.monotonic() - begun < longest, True, 'there in time')
            if time.monotonic() > shown + 5:
                say('wheel', [round(a) for a in now['at']], 'speed', round(now['speed'], 1), 'off', round(off), 'points left', len(left))
                shown = time.monotonic()
        halt(keys['brake'])
        return round(driven)
    finally:
        private_keys.set_key(0)


def halt(brake=None):
    brake = brake or private_keys.binding(BACK)
    end = time.monotonic() + 12
    while (now := dash()) and now['speed'] > .4 and time.monotonic() < end:
        private_keys.set_key(brake)
    private_keys.set_key(0)
