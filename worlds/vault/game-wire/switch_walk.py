"""Bounded, in-game controls on the disposable switch character. No desktop input."""
import math
import time

import stream_wire
import wire


def read_int(expr):
    value = float(wire.script('player.' + expr, 3))
    if not math.isfinite(value) or not value.is_integer():
        raise ValueError(f'No integer observation for {expr}')
    return int(value)


def pose(pid, world):
    row = wire.state()
    if (not wire.alive() or row.get('process') != str(pid) or row.get('loading') != '0'
            or row.get('any_menu') != '0' or not world.startswith('form ') or row.get('world') != world
            or not row.get('cell', '').startswith('form ')):
        raise RuntimeError('Lost the loaded exterior or the original private game')
    xyz = stream_wire.position(row)
    if not all(math.isfinite(v) for v in xyz):
        raise ValueError('Invalid player position')
    return int(row['frame']), row['cell'], xyz


def supported():
    material = read_int('GetGroundMaterial')
    if read_int('GetDead') or read_int('IsInAir') or material < 0:
        raise RuntimeError(f'No live player on a known supporting surface, material {material}')
    return material


def control(verb, code):
    if verb not in ('Hold', 'Release') or code not in (0, 1):
        raise ValueError('Unexpected walk control')
    if stream_wire.RENDERER:
        # This lives under the current disposable wire, never the real headset.
        y = 0 if verb == 'Release' else (1 if code == 0 else -1)
        if wire.headset(f'stick l 0 {y}') is not True:
            raise RuntimeError('Simulated headset did not acknowledge the movement control')
        return
    result = wire.script(f'begin function {{}}\n{verb}Control {code}\nSetFunctionValue 1\nend', 3)
    if result not in ('1', '1.0'):
        raise RuntimeError(f'No response to {verb}Control {code}')


def validate(code, rows, flags, released, previous):
    if len(rows) < 5 or any(a[0] >= b[0] for a, b in zip(rows, rows[1:])):
        raise RuntimeError('Movement requires distinct, ordered observations')
    _, _, start = rows[0]
    _, _, end = rows[-2]
    delta = end[0] - start[0], end[1] - start[1]
    distance = math.hypot(*delta)
    drift = math.dist(end, rows[-1][2])
    if not 0 <= flags or not 0 <= released or (flags & 15) != 1 << code or (released & 15):
        raise RuntimeError(f'Unexpected movement flags with control {code}: held {flags}, released {released}')
    # The heartbeat rounds coordinates to four significant digits. Require
    # progress at several different ticks and settling within that precision.
    if (not math.isfinite(distance + drift) or distance < 80 or drift > 20 or
            sum(math.dist(a[2][:2], b[2][:2]) > 12 for a, b in zip(rows, rows[1:-1])) < 3):
        raise RuntimeError(f'Blocked or still moving, control {code}, travel {distance:.1f}, drift {drift:.1f}')
    if previous and sum(a * b for a, b in zip(delta, previous)) >= 0:
        raise RuntimeError('Backward input did not reverse the observed displacement')
    return delta


def segment(pid, world, code, previous):
    floor = supported()
    rows = [pose(pid, world)]
    if read_int('GetActorMovementFlags') & 15:
        raise RuntimeError('The player was already moving')
    try:
        control('Hold', code)
        started = time.monotonic()
        time.sleep(.38)
        flags = read_int('GetActorMovementFlags')
        moving = supported()
        while time.monotonic() - started < 1.65:
            row = pose(pid, world)
            if row[0] != rows[-1][0]:
                rows.append(row)
            time.sleep(.06)
    finally:
        # The private wire directory is unique to this game. Do not send a
        # command to a replacement process or use a desktop key as fallback.
        if wire.state().get('process') == str(pid):
            control('Release', code)
    time.sleep(.8)
    released = read_int('GetActorMovementFlags')
    rows.append(pose(pid, world))
    time.sleep(.6)
    rows.append(pose(pid, world))
    end = supported()
    stream_wire.say('ground movement', 'control', code, 'observations', len(rows),
                    'cells', len({r[1] for r in rows}), 'materials', (floor, moving, end),
                    'flags', (flags, released), 'start', rows[0][2], 'end', rows[-1][2])
    return validate(code, rows, flags, released, previous)


def run(pid, leg):
    world = wire.state().get('world', '')
    if stream_wire.RENDERER:
        _, before, hz = stream_wire.stereo()
    else:
        state = wire.state()
        if state.get('course') != 'idle' or 'installed=1 guard=1 notified=1' not in state.get('keyboard', ''):
            raise RuntimeError('Expected neutral private input devices after the save')
    first = segment(pid, world, 0, None)
    second = segment(pid, world, 1, first)
    if stream_wire.RENDERER:
        _, after, current = stream_wire.stereo()
        if after <= before or hz != current:
            raise RuntimeError('No stable stereo submissions while moving')
    stream_wire.say('walk', leg, 'metres forward and back',
                    *(round(math.hypot(*v) * stream_wire.METRES, 2) for v in (first, second)))
