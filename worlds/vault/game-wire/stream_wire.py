"""Private high-altitude traversal probe. Compares main-loop intervals, not GPU presentation.

Run through private_run in the game queue with the separate 'build.cmd timing' wire.
The player follows a speed trace. This is not a vehicle, walking or collision test.
"""
import json
import math
import os
from pathlib import Path
import time

import room
import wire

PLUGINS, EXTRA_MODS = (), ()
DISPLAY = (1920, 1080)
WISHES = (('bDisable360Controller', 1), ('fDefaultMasterVolume', 0))
WIRE_MOD = Path(__file__).resolve().parent / 'obj/timing'
RENDERER = os.environ.get('FC_TRAVERSAL_XR') == '1'
if RENDERER:
    import rt_trial
    DISPLAY, WISHES = rt_trial.DISPLAY, rt_trial.WISHES
    launch_environment = rt_trial.launch_environment
    report_worker = rt_trial.report_worker
SPEEDS = (105, 560, 1000, 2000, 4000, 8000, 16000)
START, HIGH, SOUTH = (-20000, 62000), 17000, -46000
LOOP = (-20000, 20000)
SECONDS = 9
METRES = .0142875
FLY = 'FCStream/Fly.txt'
SCRIPT = Path(__file__).with_name('fly.txt')
INSTRUMENT = 'timing'                       # or 'hitches', which also notes what the long frames were doing, or 'frames', which notes every frame
COUNTS = '*FCFlyCount', '*FCFlySum', '*FCFlyWorst', '*FCFlyLate', '*FCFlyStuck'
WALL_CLOCK = os.environ.get('FC_ROUTE_CLOCK') == '1'


def wall_script():
    """Same movement function. Only the private pilot's time source and return code differ."""
    text = SCRIPT.read_text('ascii')
    for before, after in (
        ('begin function {}', 'int iMicros\nbegin function {iMicros}\n    SetFunctionValue 1'),
        ('let fNow := GetSecondsPassed',
         'let fNow := iMicros / 1000000.0\n'
         '    player.AuxVarSetFlt "*FCFlyGameSum" (GetSecondsPassed + player.AuxVarGetFlt "*FCFlyGameSum")'),
        ('player.AuxVarSetFlt "*FCFlyY" fY',
         'player.AuxVarSetFlt "*FCFlyY" fY\n    if fY <= -46000\n        SetFunctionValue 2\n    endif')
    ):
        if text.count(before) != 1:
            raise ValueError('Unexpected flight script')
        text = text.replace(before, after)
    return text


def check_clock(simulated, ticks, values):
    # The terminal frame is included in the route timing and carries no
    # further command. The script accumulates single-precision seconds.
    elapsed = sum(values[:-1]) / 1000
    if (len(values) < 3 or ticks != len(values) - 1 or not math.isfinite(simulated)
            or abs(simulated - elapsed) > .0025 + len(values) * .000001):
        raise RuntimeError('Flight script disagreed with the interval clock')


def prepare(root):
    if not (WIRE_MOD / 'NVSE/Plugins/OpenNVWire.dll').is_file():
        raise RuntimeError('Build the timing wire first')
    mod = root / 'stream'
    target = mod / 'NVSE/user_defined_functions' / FLY
    target.parent.mkdir(parents=True)
    target.write_text(SCRIPT.read_text('ascii'), encoding='ascii')
    shine = Path(__file__).with_name('Shine.txt')
    (target.parent / shine.name).write_bytes(shine.read_bytes())
    mods = {'Stream': mod}
    if RENDERER:
        if rt_trial.PHASE != 'probe' or rt_trial.RECORD:
            raise RuntimeError('Traversal cannot be combined with a different renderer trial')
        mods.update(rt_trial.prepare(root))
    return mods


def say(*words):
    print('Fly', *words, flush=True)


def checked(*lines, refs=''):
    result = wire.script(refs + 'begin function {}\n' + '\n'.join(lines) + '\nSetFunctionValue 1\nend', 45)
    if result not in ('1', '1.0'):
        raise RuntimeError(f'Flight setup failed: {result}')


def clock_steps(now, hour):
    """Forward only, two hours at most in one frame. A step back, or a far one, fills the engine's movement store and closes the game."""
    left = (hour - now) % 24
    if not math.isfinite(left) or left > 23.9:             # it is that hour already, give or take a few minutes
        return []
    count = math.ceil(left / 2)
    return [left / count] * count


def clock_to(hour):
    for step in clock_steps(float(wire.script('GameHour')), hour):
        checked(f'set GameHour to GameHour + {step:.5f}')
        time.sleep(.15)                                    # let everybody nearby catch up before the next step
    now = float(wire.script('GameHour'))
    if not abs((now - hour + 12) % 24 - 12) <= .3:
        raise RuntimeError(f'The clock stands at {now}, not at {hour}')


def timing(order, *lines):
    return wire.order(f'{order} {INSTRUMENT}', 'begin function {}\n' + '\n'.join(lines) + '\nSetFunctionValue 1\nend', 10)


def intervals(reply):
    words = reply.split()
    if len(words) < 3 or words[0] != 'intervals' or int(words[1]) != len(words) - 2:
        raise ValueError(f'Incomplete main-loop timing: {reply[:80]}')
    values = list(map(float, words[2:]))
    if any(not math.isfinite(t) or t <= 0 for t in values):
        raise ValueError('Invalid main-loop clock')
    return values


def summary(values):
    ordered = sorted(values)
    n = len(values)
    return dict(frames=n, elapsed_s=round(sum(values) / 1000, 3),
                **{f'p{p}': round(ordered[math.ceil(n * p / 100) - 1], 2) for p in (50, 95, 99)},
                worst=round(ordered[-1], 2), over25=sum(t > 25 for t in values),
                over50=sum(t > 50 for t in values), over100=sum(t > 100 for t in values),
                excess50_ms=round(sum(t - 50 for t in values if t > 50), 2))


def position(state):
    return tuple(float(state[k]) for k in ('x', 'y', 'z'))


def stereo():
    """Check the private simulator's submitted layers. The main loop and headset clocks differ."""
    state = wire.WIRE / 'xr/state.json'
    for _ in range(10):
        try:
            current = json.loads(state.read_bytes())
            break
        except (OSError, ValueError):
            time.sleep(.01)
    else:
        raise RuntimeError('Missing simulator telemetry')
    return checked_stereo(current)


def checked_stereo(current):
    if (not current['sessionRunning'] or current['projectionViews'] != 2 or
            current['errors'] or current['eventsDropped'] or current['captureSeq'] or
            not math.isfinite(current['refreshHz']) or current['refreshHz'] <= 0 or
            not isinstance(current['layeredFrames'], int) or current['layeredFrames'] < 0):
        raise RuntimeError(f'Invalid stereo delivery: {current["projectionViews"]} views, '
                           f'{current["errors"]} errors, {current["eventsDropped"]} dropped events')
    return time.monotonic(), current['layeredFrames'], current['refreshHz']


def check_motion(how, speed, travelled, simulated, ticks, loops, available):
    target = speed * simulated
    if how == 1:
        target = min(available, target)
    if (not math.isfinite(simulated) or simulated <= 0 or ticks < 2 or abs(ticks - loops) > 2 or
            not math.isfinite(travelled) or travelled <= 0 or abs(travelled - target) > max(100, speed * .12)):
        raise RuntimeError(f'Unverified move: {travelled=}, {simulated=}, {ticks=}, {loops=}, {target=}')


def fly(how, speed, x, y, low=0, *, finish_route=False):
    """Capture intervals in memory between the two script orders. Status polling only reads a file. ``low`` follows the ground that far up."""
    begin_y = y if how == 1 else y + 2600
    checked('player.AuxVarSetFlt "*FCFly" 3', f'player.AuxVarSetFlt "*FCFlyX" {x}',
            f'player.AuxVarSetFlt "*FCFlyY" {begin_y}', 'player.AuxVarSetFlt "*FCFlyTurn" 0',
            f'player.AuxVarSetFlt "*FCFlyLow" {low}', f'player.AuxVarSetFlt "*FCFlySpeed" {speed}', f'player.SetPosEx {x} {begin_y} {HIGH}',
            'player.SetAngle Z 180', f'player.SetAngle X {3 if low else 18}')
    time.sleep(5)
    # A request to return from the far endpoint can span several seconds.
    # Require an observed, loaded start before arming the interval clock.
    deadline = time.monotonic() + 20
    while True:
        start = wire.state()
        if (start.get('any_menu') == '0' and start.get('loading') == '0'
                and math.dist(position(start), (x, begin_y, float(start['z']) if low else HIGH)) <= 80):
            break
        if time.monotonic() >= deadline or not wire.alive():
            raise RuntimeError(f'Flight did not settle at origin: {start}')
        time.sleep(.1)
    reset = [f'player.AuxVarSetFlt "{name}" 0' for name in COUNTS]
    if WALL_CLOCK:
        if not finish_route or how != 1:
            raise RuntimeError('The wall clock requires a complete straight flight')
        reset.append('player.AuxVarSetFlt "*FCFlyGameSum" 0')
    if wire.script('player.GetDead') != '0':
        raise RuntimeError('Driver is not alive at the start of the trial')
    if RENDERER:
        begin, layers, refresh = stereo()
    result = timing('start', *reset, f'player.AuxVarSetFlt "*FCFlyY" {y}', f'player.AuxVarSetFlt "*FCFly" {how}')
    if result != 'timing':
        raise RuntimeError(f'Missing timing instrument: {result}')
    progress = heartbeat = time.monotonic()
    furthest = begin_y
    end = heartbeat + (60 if finish_route else SECONDS)
    samples = []
    try:
        while time.monotonic() < end:
            now = wire.state()
            if now.get('frame') and (not samples or now['frame'] != samples[-1]['frame']):
                samples.append(now)
                heartbeat = time.monotonic()
                if WALL_CLOCK:
                    if float(now['y']) < furthest:
                        progress, furthest = heartbeat, float(now['y'])
                    elif heartbeat - progress > 6:
                        break
                if how == 1 and float(now['y']) <= SOUTH:
                    break
            elif WALL_CLOCK and time.monotonic() - heartbeat > 10:
                raise RuntimeError('No flight heartbeat for ten seconds')
            time.sleep(.035)
    finally:
        reply = timing('end', 'player.AuxVarSetFlt "*FCFly" 0')
    if not reply.startswith('intervals '):
        say('timing lost', how, speed, 'last heartbeat', wire.state())
        if WALL_CLOCK and wire.alive():
            say('pilot', {q: wire.script(q, 3) for q in (
                'player.GetDead', 'player.GetAV Health', 'player.AuxVarGetFlt "*FCFlyCount"',
                'player.AuxVarGetFlt "*FCFlyY"', 'player.AuxVarGetFlt "*FCFlySum"')})
    values = intervals(reply)
    if RENDERER:
        finish, submitted, hz = stereo()
        if submitted <= layers or refresh != hz or finish <= begin:
            raise RuntimeError('Stereo submission stopped or changed rate during the trial')
    last = wire.state()
    interrupted = [s for s in samples if s.get('any_menu') != '0' or s.get('loading') != '0']
    live = wire.alive()
    if not samples or not live or interrupted:
        raise RuntimeError(f'Flight interrupted: {len(samples)} samples, live={live}, '
                           f'{len(interrupted)} menu/load states, first {interrupted[:1]}, last {last}')
    if not low and any(abs(float(s['z']) - HIGH) > 100 for s in samples):
        raise RuntimeError(f'Altitude changed during flight: {last}')
    simulated = float(wire.script('player.AuxVarGetFlt "*FCFlySum"'))
    ticks = int(float(wire.script('player.AuxVarGetFlt "*FCFlyCount"')))
    travelled = y - float(last['y']) if how == 1 else 2600 * math.radians(float(wire.script('player.AuxVarGetFlt "*FCFlyTurn"')))
    check_motion(how, speed, travelled, simulated, ticks, len(values), y - SOUTH)
    if finish_route and (how != 1 or abs(travelled - (y - SOUTH)) > 10):
        raise RuntimeError(f'Flight did not reach the end: {travelled} of {y - SOUTH}')
    if how == 2 and any(abs(math.dist(position(s)[:2], (x, y)) - 2600) > 60 for s in samples):
        raise RuntimeError('Player left the test circle')
    row = dict(path='straight' if how == 1 else 'loop', speed=speed, kmh=round(speed * METRES * 3.6, 1),
               metres=round(travelled * METRES, 1), achieved_kmh=round(travelled * METRES * 3600 / sum(values), 1),
               cells_seen=len({s['cell'] for s in samples}), **summary(values))
    if WALL_CLOCK:
        check_clock(simulated, ticks, values)
        game_time = float(wire.script('player.AuxVarGetFlt "*FCFlyGameSum"'))
        if not math.isfinite(game_time) or game_time <= 0:
            raise RuntimeError('No simulated time for the measured route')
        row.update(clock='wall', game_s=game_time, driven_s=simulated)
    if RENDERER:
        row.update(sim_refresh=refresh, layered=submitted - layers,
                   layer_window_s=round(finish - begin, 3), ray_tracing=rt_trial.TRACING)
    say('result', json.dumps(row, separators=(',', ':')))
    return values


def visits(selection):
    blocks = [(how, speed, origin) for how, origin in ((1, START), (2, LOOP)) for speed in SPEEDS[:-1]]
    # Leave the stress run until the end so a timeout there cannot erase the controls.
    blocks.extend([(2, SPEEDS[-1], LOOP), (1, SPEEDS[-1], START)])
    if selection == 'all':
        return blocks
    if selection == 'control':
        return [test for test in blocks if test[0] == 2]
    if selection == 'stress':
        return blocks[-1:]
    raise ValueError(f'Unknown traversal selection: {selection}')


def settle(profile):
    """Wait until the simulated headset and its renderer are ready."""
    if profile.name != 'ttw':
        raise RuntimeError('Expected a private TTW simulation')
    rt_trial.settled_title(wire.WIRE.parent)
    if rt_trial.TRACING:
        rt_trial.wait_for_renderer(wire.WIRE.parent, wire.WIRE.parent / 'renderer' / rt_trial.renderer.INI)
    say('simulator', rt_trial.snapshot(wire.WIRE.parent))


def run(profile):
    blocks = visits(os.environ.get('FC_TRAVERSAL', 'all'))
    if RENDERER:
        settle(profile)
    room.enter('Goodsprings')
    checked('SetInCharGen 0', 'ToggleFirstPerson 1', 'player.SetGhost 1',
            'DisablePlayerControls 1 1 1 1 1 1 1', f'let rFly := CompileScript "{FLY}"',
            'SetGameMainLoopCallback rFly 1 1 1', refs='ref rFly\n')
    clock_to(13)
    say('profile', profile.name, DISPLAY, 'scripted positions, tcl, ghost, tgm off')
    if 'done:' not in wire.order('console', 'tcl', 5):
        raise RuntimeError('Could not enable flight')
    try:
        for how, speed, origin in blocks:
            say('begin', how, speed)
            fly(how, speed, *origin)
    finally:
        if wire.alive():
            checked('player.AuxVarSetFlt "*FCFly" 0')
            wire.order('console', 'tcl', 5)
    say('complete', len(blocks))
