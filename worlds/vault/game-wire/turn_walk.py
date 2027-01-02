"""One bounded private, collision-enabled on-foot input sequence. Never set a pose."""
from contextlib import nullcontext
import hashlib
import json
import math
import os
from pathlib import Path
import re
import time

import flight_film
import flight_trace
import room
import storage_trace
import stream_wire
import wire

PLAN = Path(__file__).with_name('turns.inc')


def destination(default):
    if 'FC_TURN_CELL' not in os.environ:
        return default
    x, y = map(int, os.environ['FC_TURN_CELL'].split())
    if not (-32768 <= x <= 32767 and -32768 <= y <= 32767):
        raise ValueError('Invalid turn cell')
    return f'cow WastelandNV {x} {y}'


def course():
    result = []
    for line in PLAN.read_text(encoding='ascii').splitlines():
        m = re.fullmatch(r'TURN\((\d+), ([0-4]), (-?\d+), "([^"]+)"\)', line)
        if not m or int(m[1]) <= (result[-1][0] * 1000 if result else 0):
            raise ValueError('Unexpected private input course')
        result.append((int(m[1]) / 1000, int(m[2]), int(m[3]), m[4]))
    if not result or result[-1][0] > 40 or result[-1][1:3] != (4, 0):
        raise ValueError('The private input course must finish at rest')
    return result


def signature():
    return hashlib.sha256(PLAN.read_bytes()).hexdigest()


def difference(a, b):
    return math.remainder(a - b, 360.)


def sections(rows, values):
    """Attribute an interval to the control applied at its preceding boundary."""
    plan = course()
    look = {i for i, (_, _, end, _) in enumerate(plan) if end != (plan[i-1][2] if i else 0)}
    turning, steady = [], [values[0]]
    for row, interval in zip(rows, values[1:], strict=True):
        (turning if row[9] in look else steady).append(interval)
    return dict(turning=stream_wire.summary(turning), steady=stream_wire.summary(steady))


def checked(rows, values):
    plan = course()
    if not rows or len(rows) != len(values) - 1:
        raise ValueError('Lost movement samples')
    tick = 0.
    expected = 0
    for row, interval in zip(rows, values[:-1], strict=True):
        if len(row) != 13 or not all(math.isfinite(x) for x in row) or not interval > 0:
            raise ValueError('Invalid motion sample')
        tick += interval / 1000.
        while expected < len(plan) and row[0] >= plan[expected][0]:
            expected += 1
        if abs(row[0] - tick) > .000002 or row[9] != expected:
            raise ValueError('Movement clocks disagree')
    if expected != len(plan) or rows[-2][0] >= plan[-1][0]:
        raise ValueError('Incomplete movement endpoint')
    start = rows[0]
    # Each independent action must actually move or stop the actor. Read
    # flags, floor response, heading and coordinates from the game itself.
    before, legs, errors = 0., [], []
    for end, key, direction, label in plan:
        samples = [r for r in rows if before + .3 <= r[0] < end]
        if len(samples) < 3 or end - samples[-1][0] > .25:
            raise ValueError(f'Insufficient observations of {label}')
        delta = math.dist(samples[0][2:4], samples[-1][2:4])
        along = 0.
        if key != 4:
            for a, b in zip(samples, samples[1:]):
                angle = math.radians(a[1] + (0, 180, -90, 90)[key])
                along += (b[2] - a[2]) * math.sin(angle) + (b[3] - a[3]) * math.cos(angle)
        mask = 0 if key == 4 else 1 << key
        moving = sum((int(r[5]) & 15) == mask for r in samples) / len(samples)
        floor = sum(r[6] >= 0 and r[7] == 0 for r in samples) / len(samples)
        error = abs(difference(samples[-1][1] - start[1], direction))
        legs.append([label, round(samples[-1][1], 1), round(delta), round(along), round(moving, 2), round(floor, 2)])
        if (error > 12 or moving < .65 or floor < .5 or
                (delta > 25 if key == 4 else delta < 55 or along < 55)):
            errors.append(label)
        before = end
    stream_wire.say('movement checkpoints', json.dumps(legs, separators=(',', ':')))
    if errors:
        raise ValueError('Missing movement, ground support, stop or turn at ' + ', '.join(errors))
    if (not rows[-1][10] or not rows[-1][11] or int(rows[-1][5]) & 15
            or any(r[7] or r[6] < 0 for r in (start, rows[-1]))):
        raise ValueError('No grounded start or stop, or no private device polls')
    steps = list(zip(rows, rows[1:]))
    if any(b[10] < a[10] or b[11] < a[11] or abs(b[12]) > 96 or
           math.dist(a[2:5], b[2:5]) > 1250 * (b[0] - a[0]) + 50 for a, b in steps):
        raise ValueError('Unexpected input counter or position jump')
    distance = sum(math.dist(a[2:4], b[2:4]) for a, b in steps) * stream_wire.METRES
    right = sum(max(0., difference(b[1], a[1])) for a, b in steps)
    left = sum(max(0., difference(a[1], b[1])) for a, b in steps)
    if min(left, right) < 235 or max(left, right) > 345:
        raise ValueError(f'Incorrect travel through the turn sequence: {left:.1f} left, {right:.1f} right')
    return dict(metres=round(distance, 2), left=round(left, 1), right=round(right, 1),
                floor_pct=round(sum(r[6] >= 0 and not r[7] for r in rows) * 100 / len(rows), 2),
                mouse=int(rows[-1][11]), keyboard=int(rows[-1][10]))


def maneuver(pid):
    start = wire.state()
    world = start['world']
    if (not world.startswith('form ') or not start['cell'].startswith('form ') or
            int(start['process']) != pid or start.get('course') != 'active'):
        raise RuntimeError('Expected a ready private exterior')
    if stream_wire.timing('start') != 'timing':
        raise RuntimeError('Failed to start the control clock')
    try:
        cells = [start['cell']]
        until = time.monotonic() + course()[-1][0] + 8
        heard = time.monotonic()
        while time.monotonic() < until:
            state = wire.state()
            if not state and time.monotonic() - heard < 1:      # read while the game was replacing it
                time.sleep(.004)
                continue
            heard = time.monotonic()
            if (state.get('process') != str(pid) or state.get('world') != world or
                    state.get('any_menu') != '0' or state.get('loading') != '0'
                    or not state.get('cell', '').startswith('form ')):
                raise RuntimeError('Lost the original player, world or window: ' + ', '.join(
                    f'{key} {state.get(key)}' for key in ('process', 'world', 'cell', 'any_menu', 'loading')))
            if cells[-1] != state['cell']:
                cells.append(state['cell'])
            if state.get('course') in ('done', 'failed'):
                break
            time.sleep(.04)
        else:
            raise RuntimeError('The input course did not end')
    finally:
        reply = stream_wire.timing('end')
    rows = [list(map(float, l.split())) for l in (wire.WIRE / 'movement.txt').read_text().splitlines()]
    stream_wire.say('input samples', len(rows), 'last', rows[-1:] if rows else 'none')
    values = stream_wire.intervals(reply)
    result = checked(rows, values)
    stats = stream_wire.summary(values)
    stream_wire.say('result', json.dumps(dict(
        path='turns', course=signature(), clock='wall', cells_seen=len(set(cells)), transitions=len(cells)-1,
        returned=len(cells) > 1 and cells[-1] == cells[0],
        origin=[world, start['cell'], *rows[0][1:5]], sections=sections(rows, values),
        achieved_kmh=round(3.6 * result['metres'] / stats['elapsed_s'], 2), **result, **stats),
        separators=(',', ':')))
    # These heading and displacement samples live only in the temporary take.
    return values, dict(world=world, cell=start['cell'], result=result,
                        samples=[[round(v, 5) for v in r[:5]] for r in rows])


def run(profile, pid, trial):
    stream_wire.checked('player.SetGhost 1')
    if 'done:' not in wire.order('console', destination(trial.PLACES[0][1]), 60):
        raise RuntimeError('Could not start outside')
    trial.restored(profile, pid)
    room.quiet()
    stream_wire.checked('SetInCharGen 0', 'EnablePlayerControls', 'player.SetGhost 1',
                        'if IsPC1stPerson == 0', 'ToggleFirstPerson 1', 'endif',
                        f'ForceWeather {trial.CLEAR} 1')
    stream_wire.clock_to(13)
    time.sleep(4)
    stream_wire.say('control start', wire.state())
    stream_wire.say('bindings', {expr: wire.script(expr, 3) for expr in
                    ('GetController', 'GetControl 0', 'IsControlDisabled 0', 'IsKeyDisabled (GetControl 0)',
                     'GetPlayerControlsDisabled', 'player.GetRestrained')})
    if wire.order('turn clock', '', 10) != 'turn clock ready':
        raise RuntimeError('Missing private turning adapter')
    # Let the game publish a course heartbeat before arming the timer.
    if not wire.wait('course', 'active', 5):
        raise RuntimeError('The movement clock did not arm')
    film = trial.TIMED_FILM
    scope = nullcontext()
    if film:
        name = 'flat-after' if trial.SMOOTH else 'flat-before'
        scope = flight_film.film(Path(trial.FILM), name, stream_wire, eyes=False, timed=trial.FILM_INPUTS)
    with storage_trace.collect(os.environ.get('FC_HOST_STORAGE') == '1') as host:
        with scope:
            values, sample = maneuver(pid)
            if film:
                trial.FILM_INPUTS['movement'] = sample
    if float(wire.script(f'GetIsCurrentWeather {trial.CLEAR}')) != 1:
        raise RuntimeError('Weather changed during the turn')
    trace = flight_trace.report(wire.WIRE, pid, values, land=bool(trial.SMOOTH) and not trial.TOTALS,
                                dxvk=bool(trial.CHOSEN) and not trial.TOTALS, host=host)
    stream_wire.say('trace', json.dumps(trace, separators=(',', ':')))
    trial.check_shared(traversal=False)
    stream_wire.say('complete')
