"""Camera for the real map play in the private simulator only."""
from contextlib import ExitStack
import json
import math
import mmap
import os
import struct
import time

from eye_check import lens, sim
from locker import require
import machine_wire as desk
from studio_take import record
import wire


FRAME = struct.Struct('<i7f')


def commands(sample):
    _, at, x, y, z, yaw, pitch, width = sample
    if (not all(math.isfinite(f) for f in sample) or not 0 <= at <= 115.2
            or max(abs(x), abs(y), abs(z)) > 600 or not 4 <= width <= 90
            or abs(yaw) > 185 or abs(pitch) > 95):
        raise ValueError('Bad table camera')
    # North from stand 801, measured in units relative to stage 932.
    # The flat director stores horizontal 4:3 angles. Preserve vertical FOV.
    h = 4 / 3 * math.tan(math.radians(width / 2))
    v = h * 9 / 16
    a, b, c, d = [math.degrees(math.atan(t)) for t in (1.42*h, 1.05*v, h, v)]
    return (f'spectator pose {x/70:.6f} {z/70-.23:.6f} {-(344+y)/70:.6f} {yaw:.5f} {pitch:.5f} 0\n'
            f'fov eye l -{a:.6f} {a:.6f} {b:.6f} -{b:.6f}\n'
            f'fov eye r -{a:.6f} {a:.6f} {b:.6f} -{b:.6f}\n'
            f'capture lens {c:.6f} {d:.6f}\n')


def stream(rt):
    from map_focus import _simulator
    _simulator(wire)
    pid = int(wire.state()['process'])
    xr = wire.WIRE / 'xr'
    log = wire.WIRE.parent / 'game/OpenNVStage.log'
    start = time.monotonic()
    # Never create a named mapping ahead of the game.
    while not (log.is_file() and 'Everybody is dressed.' in log.read_text(errors='replace')):
        if time.monotonic() - start > 14 or not wire.alive():
            print('Stage request', desk.value('*FCMapState'), desk.value('*FCPlaying'), flush=True)
            raise RuntimeError('No dressed opening on the map')
        time.sleep(.035)
    count = 0
    last = -1.
    first = None
    tick = 0
    limit = rt['startQpcSeconds'] + 137.
    with mmap.mmap(-1, FRAME.size, tagname=f'Local\\FCStageView{pid}', access=mmap.ACCESS_READ) as view:
        while time.perf_counter() < limit:
            time.sleep(.007)
            row = FRAME.unpack(view[:])
            serial, t = row[:2]
            if not serial or serial % 2 or serial != struct.unpack_from('<i', view)[0]:
                continue
            if t < 0:
                raise RuntimeError('Lost camera before end of the play')
            if t <= last or time.monotonic() < tick:
                continue
            packet = commands(row)
            tmp = xr / 'stage-camera.tmp'
            try:
                tmp.write_text(packet, encoding='ascii')
                os.replace(tmp, xr / 'command.txt')
            except PermissionError:
                continue
            tick = time.monotonic() + .016
            if first is None:
                first = t
            if int(t / 10) != int(last / 10) or count == 0:
                print('Table camera', count, round(t, 3), round(time.perf_counter()-rt['startQpcSeconds'],3), flush=True)
            count += 1
            last = t
            if t > 114.42:
                break
    time.sleep(.04)
    final = json.loads((xr / 'state.json').read_bytes())
    print('Table camera run', first, last, count, final.get('lastCmdError'), flush=True)
    if first is None or first > .6 or last < 114.3 or count < 2200 or final.get('lastCmdError'):
        raise RuntimeError(f'Incomplete stream at {first} to {last} in {count} updates')


def atlas():
    from ignition_wire import sign_in
    require(wire.wait('cell', '000800 kind 57', 64), True, 'table at New')
    require(wire.wait('loading', '0', 14), True, 'table visible')
    sim('hand l grip pose -.33 .70 -.09 12 -53 6',
        'hand r grip pose .33 .70 -.09 -12 -53 -6',
        'spectator pose 0 2.14 .16 0 -18 0')
    lens(19)
    require(wire.wait('any_menu', '0', 12), True, 'map settled')
    time.sleep(1.25)
    print('Table entry', wire.state(), desk.value('*FCMapState'), flush=True)
    with ExitStack() as reviews:
        with record('Atlas', 140, keep=True, review=reviews) as rt:
            try:
                stream(rt)
            except RuntimeError as problem:
                # Keep the available footage for independent frame review.
                # A partial stream can never establish the whole move.
                print('Table camera incomplete', problem, flush=True)
        sim('spectator off', 'head pose 0 1.45 0 0 0 0')
        require(wire.wait('cell', '000A00 kind 57', 15), True, 'the miniature becomes the cab')
        require(wire.wait('loading', '0', 12), True, 'windshield visible')
        require(desk.value('*FCTruckMatch'), '1', 'same surviving rig')
        sim('spectator off', 'head pose 0 1.39 -.06 0 -3 0')
        lens(18)
        with record('LastRig', 18, keep=True, review=reviews):
            desk.until('player.AuxVarGetFlt "*FCRoadLoop"', '1', 4)
            sim('head to .03 1.42 -.15 -2 -3 0 6400')
            time.sleep(6.7)
            require(desk.value('*FCTruckMatch'), '1', 'driving after the war')
            require(desk.value('*FCFirstSync'), '3', 'road clock')
        require(wire.wait('cell', '000800 kind 57', 12), True, 'return to the desk')
        require(wire.wait('loading', '0', 10), True, 'desk ready')
        if os.environ.get('FC_RT_PHASE') == 'highway':
            sign_in()
        require(desk.exits(), ['1']*3, 'all exits held')
        require(desk.card_count(), '0', 'no card yet')
        require(desk.value('*FCLMode'), '1', 'mandatory issue')
