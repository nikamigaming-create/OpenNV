"""Twenty native journeys on High Water's house stairs. No story or input.

A fresh diagnostic session enters on the lower landing. One crew member is
spawned once. Only an invisible destination marker moves between attempts.
No positioning commands, collision changes or AI overrides touch the actor.
"""
import math
import time

from squad_wire import call, expect, query


def course():
    from land import UNIT, street

    house, south = street.HOUSE[:2]
    width = street.STAIR_WIDE
    crest = south + street.STAIR_TOP
    foot = crest + street.STEPS * street.STEP_RUN
    # The roof target is beyond the turn at the top, the lower target is
    # well past the last tread. Neither tolerance includes the stairs.
    bottom = (house - 2, foot + 6, street.TOP)
    top = (house + 5, crest + 3, street.ROOF)
    flight = (house - width, crest, house, foot, street.TOP, street.ROOF)
    return [tuple(round(n * UNIT, 2) for n in point) for point in (bottom, top, flight)]


def crossing(samples, goal, flight):
    west, south, east, north, low, high = flight
    on_steps = [row for row in samples
                if west <= row[0] <= east and south <= row[1] <= north and low + 32 < row[2] < high - 32]
    arrived = math.dist(samples[-1][:3], goal) < 150 and abs(samples[-1][2] - goal[2]) < 25
    return arrived, on_steps


def run():
    from wire import script, state

    bottom, top, flight = course()
    x, y, z = bottom
    query(f'player.MoveToCell HWMiami {x} {y} {z + 10}')
    deadline = time.monotonic() + 24
    while state().get('loading') != '0' or abs(float(state().get('y', 0)) - y) > 70:
        if time.monotonic() > deadline:
            raise RuntimeError(f'Could not enter the lower landing at {state()}')
        time.sleep(.4)
    expect('house world', query('let rBase := GetFormFromMod "HighWater.esp" "000800"',
                                'player.GetInWorldspace rBase'), 1)
    expect('story inactive', query('', 'player.AuxVarSize "*HWClock"'), 0)
    expect('spawn', query('''let rBase := GetFormFromMod "HighWater.esp" "001B10"
let rWho := player.PlaceAtMe rBase 1 65
player.AuxVarSetRef "*_HWCrewTrial" rWho 0''', 'IsReference rWho'), 1)
    deadline = time.monotonic() + 10
    while query('', 'rWho.GetNifBlockScale "Bip01"') <= 0:
        if time.monotonic() > deadline:
            raise RuntimeError('The soldier did not finish loading on the landing')
        time.sleep(.3)
    expect('join', call('Join', 'rWho'), 1)
    expect('hold fire', call('Order', 'rWho 6 player'), 1)
    expect('wait on landing', call('Order', 'rWho 2 player'), 1)
    expect('destination', query('''let rBase := GetFormFromMod "FalloutNV.esm" "00003B"
let rOther := player.PlaceAtMe rBase 1 0
player.AuxVarSetRef "*_HWStairTarget" rOther''', 'IsReference rOther'), 1)
    # Move the observer away from the route, onto the bridge.
    query('player.SetPosEx 530 2660 115')
    time.sleep(1)

    def current():
        value = script('''ref rWho
string_var sResult
begin function {}
let rWho := player.AuxVarGetRef "*_HWCrewTrial" 0
let sResult := "" + $(rWho.GetPos X) + " " + $(rWho.GetPos Y) + " " + $(rWho.GetPos Z)
let sResult := sResult + " " + $(rWho.AuxVarGetFlt "_FCSqMove") + " " + $(rWho.IsSneaking)
let sResult := sResult + " " + $(rWho.GetCombatDisabled) + " " + $(rWho.GetDead) + " " + $(rWho.GetForceSneak)
SetFunctionValue sResult
end''', 4)
        return tuple(map(float, value.split()))

    begin = time.monotonic()
    origin = current()
    print('stair start', origin, 'route', bottom, top, flight, flush=True)
    expect('on lower ledge', math.dist(origin[:3], bottom) < 320 and abs(origin[2] - z) < 30, True)
    now = origin
    for n in range(20):
        goal = bottom if n % 2 else top
        sneak = (n // 2) % 2
        if n % 2 == 0:
            expect('stance', call('Order', f'rWho {9 - sneak} player'), 1)
            time.sleep(.5)
        x, y, z = goal
        expect('send', query(f'''let rCall := CompileScript "Squad/Order.txt"
let rOther := player.AuxVarGetRef "*_HWStairTarget"
rOther.SetPosEx {x} {y} {z}''', 'Call rCall rWho 3 rOther'), 1)
        deadline = min(time.monotonic() + 13, begin + 240)
        samples = []
        while time.monotonic() < deadline:
            now = current()
            samples.append(now)
            arrived, steps = crossing(samples, goal, flight)
            if state().get('any_menu') == '1' or now[5:7] != (1., 0.):
                raise RuntimeError(f'Game interrupted on leg {n + 1} at {now}')
            if arrived and now[3] == 2:
                break
        else:
            raise RuntimeError(f'Stair leg {n + 1} timed out going to {goal} at {now}, samples {samples[-6:]}')
        print('stair leg', n + 1, 'steps', len(steps), 'state', now, flush=True)
        if not steps or now[4] != sneak or any(row[4] != sneak for row in steps):
            for _ in range(4):
                time.sleep(.15)
                print('stair stance after arrival', current(), flush=True)
            raise RuntimeError(f'Missing stair or stance evidence on leg {n + 1} at {now}, steps {steps}')
        # Check the actual stop too. A soldier can be in range while still
        # approaching, or briefly stand up during a package handoff.
        for _ in range(3):
            time.sleep(.2)
            still = current()
            parked, _ = crossing([still], goal, flight)
            if not parked or still[3:] != (2., sneak, 1., 0., sneak):
                raise RuntimeError(f'Stair leg {n + 1} did not hold at {still}, arrival {now}')
    expect('release', call('Leave', 'rWho'), 1)
    time.sleep(.75)
    for package in (0x800, 0x801, 0x811):
        expect('no leftover orders', query(f'let rBase := GetFormFromMod "Squad.esp" "{package:06X}"',
                                            '(rWho.GetCurrentStablePackage) == rBase'), 0)
    print('20 crossings, 10 up, 10 down, 10 crouched', flush=True)
