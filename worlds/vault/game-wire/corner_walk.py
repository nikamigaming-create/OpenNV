"""Real exterior crossings under the private keyboard and relative mouse. Never set a player pose."""
from contextlib import nullcontext
import hashlib
import json
import math
import os
from pathlib import Path
import time

import flight_film
import flight_trace
import gpu_trace
import room
import storage_trace
import stream_wire
import wire

SCALE = stream_wire.METRES
CELL = 4096
LEGS = ('arrival', 'repeat', 'reload')
MARKER = '_OpenNVPrivateCornerLap'
say = stream_wire.say


class Obstruction(RuntimeError):
    """A rejected, stationary or incomplete approach. No positional recovery."""


def signature(sites):
    value = hashlib.sha256(Path(__file__).with_name('corner_course.hpp').read_bytes())
    value.update(json.dumps(sites, separators=(',', ':')).encode('ascii'))
    return value.hexdigest()


def quadrant(row, site):
    return (int(row[2] >= site[0] * CELL), int(row[3] >= site[1] * CELL))


def cycle(site):
    _, _, _, x, y, turn = site
    order = []
    for _ in range(5):
        order.append((int(x > 0), int(y > 0)))
        x, y = turn * y, -turn * x
    return order


def check(site, rows, intervals, expected_world, *, lap):
    if len(rows) < 4 or len(rows) + 1 != len(intervals):
        raise ValueError('Missing corner samples')
    tick, travel, floor = 0., 0., 0
    changes = []
    grid, ids, seen = {}, {}, []
    prev = None
    x, y, radius, east, north, sign = site
    for frame, (r, ms) in enumerate(zip(rows, intervals[:-1], strict=True)):
        if (len(r) != 16 or not all(math.isfinite(v) for v in r) or
                not r[13].is_integer() or not r[13] or r[14] != expected_world):
            raise ValueError('Missing player cell or changed world')
        tick += ms * .001
        if abs(tick - r[0]) > .000002 or abs(r[12]) > 96 or r[9] not in (int(lap), 2):
            raise ValueError('Unexpected movement timing or phase')
        if prev:
            step = math.dist(r[2:4], prev[2:4])
            if (step > 1.25 * ms + 50 or r[10] < prev[10] or r[11] < prev[11] or
                    abs(r[4] - prev[4]) > 1.25 * ms + 50):
                raise ValueError('Movement jumped or input counters went backwards')
            travel += step
        prev = r
        floor += r[6] >= 0 and not r[7]
        if not lap:
            continue
        dx, dy = r[2] - x * CELL, r[3] - y * CELL
        if abs(math.hypot(dx, dy) - radius) > 120:
            raise ValueError('Player left the corner route')
        parent = int(r[13])
        # Infer the association away from boundaries. Cell changes can
        # follow the player's geometric crossing by one or several frames.
        if min(abs(dx), abs(dy)) >= radius * .32:
            key = quadrant(r, site)
            if grid.setdefault(key, parent) != parent or ids.setdefault(parent, key) != key:
                raise ValueError('A quadrant and game cell did not match')
        if not seen or seen[-1] != parent:
            seen.append(parent)
            changes.append(frame)
    anchor = x * CELL + east * radius / math.sqrt(2), y * CELL + north * radius / math.sqrt(2)
    if (math.dist(rows[-1][2:4], anchor) > 70 or int(rows[-1][5]) & 15 or
            rows[-1][7] or rows[-1][6] < 0 or rows[-1][9] != 2):
        raise ValueError('No grounded stop near the original mark')
    if not lap:
        return {}
    expected = cycle(site)
    if len(grid) != 4 or [ids.get(p) for p in seen] != expected:
        raise ValueError(f'Expected four distinct parent cells in order and a return, got {seen}')
    ratio = travel / (2 * math.pi * radius)
    moving = [r for r in rows if r[9] == 1]
    actual_yaw = sign * sum(math.remainder(b[1] - a[1], 360.) for a, b in zip(rows, rows[1:]))
    if (not .9 <= ratio <= 1.1 or not 348 <= rows[-1][15] <= 372 or not 345 <= actual_yaw <= 375
            or not moving or not rows[-1][10] or not rows[-1][11] or not floor >= len(rows) * .85
            or sum(int(r[5]) & 15 == 1 for r in moving) < .85 * len(moving)):
        raise ValueError(f'Unexpected lap travel {ratio:.3f}, ground {floor}/{len(rows)} or yaw {actual_yaw:.2f}')
    edges = [round(rows[i][0], 4) for i in changes[1:]]
    return dict(cells_seen=len(ids), changes=len(edges), returned=seen[-1] == seen[0],
                order=seen, crossing_s=edges, ground=round(100 * floor/len(rows), 2),
                yaw=round(actual_yaw, 2), metres=round(travel * SCALE, 2), **stream_wire.summary(intervals))


def state(pid, world=None):
    row = wire.state()
    if not row:
        time.sleep(.035)
        row = wire.state()
    if (row.get('process') != str(pid) or row.get('any_menu') != '0' or row.get('loading') != '0'
            or not row.get('world', '').startswith('form ') or not row.get('cell', '').startswith('form ')
            or world is not None and row['world'] != world):
        raise RuntimeError('Lost the exterior, player or session')
    return row


def drive(pid, site, lap, movie, storage):
    first = state(pid)
    command = ' '.join(map(str, [*site, int(lap)]))
    if wire.order('corner clock', command, 10) != 'corner clock ready' or not wire.wait('course', 'active', 5):
        raise RuntimeError('Could not arm corner inputs')
    with (storage_trace.collect(storage) as host,
          gpu_trace.collect(pid, lap and os.environ.get('FC_GPU_ENGINE') == '1') as gpu, movie):
        if stream_wire.timing('start') != 'timing':
            raise RuntimeError('Missing movement timing')
        try:
            until = time.monotonic() + (31 if lap else 42)
            while time.monotonic() < until:
                if state(pid, first['world']).get('course') in ('done', 'failed'):
                    break
                time.sleep(.05)
            else:
                raise RuntimeError('Movement deadline expired')
        finally:
            reply = stream_wire.timing('end')
        rows = [list(map(float, l.split())) for l in (wire.WIRE / 'movement.txt').read_text().splitlines()]
        say('corner movement', site, 'lap' if lap else 'approach', len(rows),
            'start', rows[0][:5] if rows else None, 'end', rows[-1] if rows else None)
        if not reply.startswith('intervals '):
            raise Obstruction(f'Blocked, lost input or failed to reach the corner ({reply[:90]})')
        values = stream_wire.intervals(reply)
        result = check(site, rows, values, int(first['world'].split()[1], 16), lap=lap)
        if lap and (movie_info := getattr(movie, 'metadata', None)):
            movie_info.update(samples=[[round(v, 6) for v in r[:5]] + [int(r[13]), round(r[15], 3)] for r in rows],
                              result=result)
    return result, rows, values, host, gpu


def trip(profile, pid, trial, number, site, scout):
    x, y, radius, east, north, direction = site
    spawn = f'cow WastelandNV {x - (east < 0)} {y - (north < 0)}'
    stream_wire.checked('player.SetGhost 1')
    if 'done:' not in wire.order('console', spawn, 60):
        raise RuntimeError('Could not set up the diagnostic area')
    time.sleep(4)
    room.quiet()
    stream_wire.checked('SetInCharGen 0', 'EnablePlayerControls', 'player.SetGhost 1',
                        'if IsPC1stPerson == 0', 'ToggleFirstPerson 1', 'endif',
                        f'ForceWeather {trial.CLEAR} 1')
    stream_wire.clock_to(13)
    time.sleep(3)
    say('corner setup', site, spawn, stream_wire.position(state(pid)))
    drive(pid, site, False, nullcontext(), False)
    stem = f'CornerStart{number}'
    pair = [profile / 'saves' / (stem + suffix) for suffix in ('.fos', '.nvse')]
    if not scout:
        # A stationary actor in the starting cell is not evidence of a load.
        # Store a unique marker in this temporary JIP cosave, then change it
        # before asking the game to reload the pair.
        marker = 100 + number
        stream_wire.checked(f'player.AuxVarSetFlt "{MARKER}" {marker}')
        if any(p.exists() for p in pair) or 'done:' not in wire.order('console', 'save ' + stem, 35):
            raise RuntimeError('Missing fresh corner save')
        time.sleep(2)
        hashes = [hashlib.sha256(p.read_bytes()).hexdigest() for p in pair]
    initial, restored = None, False
    for lap in LEGS[:1] if scout else LEGS:
        if lap == 'reload':
            if hashes != [hashlib.sha256(p.read_bytes()).hexdigest() for p in pair]:
                raise ValueError('The corner save or cosave changed')
            stream_wire.checked(f'player.AuxVarSetFlt "{MARKER}" 15')
            query = f'player.AuxVarGetFlt "{MARKER}"'
            if float(wire.script(query)) != 15:
                raise RuntimeError('Could not change the temporary reload marker')
            old = state(pid)
            before = time.monotonic()
            if 'done:' not in wire.order('console', 'load ' + stem, 45):
                raise RuntimeError('Reload refused')
            time.sleep(3)
            if not wire.up(60) or not wire.wait('loading', '0', 45):
                raise RuntimeError('Reload did not finish')
            after = state(pid, old['world'])
            if (after['cell'] != old['cell'] or int(after['frame']) <= int(old['frame'])
                    or float(wire.script(query)) != marker):
                raise RuntimeError('Unexpected area or stalled game after reload')
            restored = True
            say('corner reload', number, 'marker', marker, 'verified after', round(time.monotonic()-before, 3))
        if float(wire.script(f'GetIsCurrentWeather {trial.CLEAR}')) != 1:
            raise RuntimeError('Unexpected corner weather')
        label = f"site{number}-{lap}-" + ('after' if trial.SMOOTH else 'before')
        movie = nullcontext()
        if trial.TIMED_FILM:
            meta = dict(trial.FILM_INPUTS, site=site, leg=lap, reloaded=restored, world=state(pid)['world'])
            movie = flight_film.film(Path(trial.FILM), label, stream_wire, eyes=False, timed=meta)
            movie.metadata = meta
        result, rows, values, host, gpu = drive(pid, site, True, movie, os.environ.get('FC_HOST_STORAGE') == '1')
        trace = flight_trace.report(wire.WIRE, pid, values, land=bool(trial.SMOOTH) and not trial.TOTALS,
                                    dxvk=bool(trial.CHOSEN) and not trial.TOTALS, host=host, gpu=gpu)
        if not trial.TIMED_FILM and trace.get('frames'):
            slowest = sorted(trace['frames'], key=lambda item: item['ms'], reverse=True)[:8]
            say('corner stalls', json.dumps(dict(site=site, lap=lap, frames=slowest), separators=(',', ':')))
        if not initial:
            initial = result['order'], rows[0][2:5]
        if initial[0] != result['order'] or math.dist(initial[1], rows[0][2:5]) > 75:
            raise ValueError('The active cells or lap origin changed')
        row = dict(site=site, lap=lap, **result, read_ops=trace['read_ops'], read_bytes=trace['read_bytes'],
                   cpu_ms=trace['cpu_ms'], host=trace.get('host'), gpu=trace.get('gpu'), waits=len(trace['cell_waits']))
        say('corner result', json.dumps(row, separators=(',', ':')))
    return set(initial[0])


def run(profile, pid, trial):
    sites = json.loads(os.environ['FC_CORNER_SITES'])
    scout = os.environ.get('FC_SCOUT') == '1' or getattr(trial, 'UHD_REEL', False)
    if not 1 <= len(sites) <= 5 or scout and trial.FILM and not getattr(trial, 'UHD_REEL', False):
        raise RuntimeError('Unexpected corner request')
    all_cells, refused = set(), []
    for number, site in enumerate(sites):
        if len(site) != 6 or any(type(i) is not int for i in site):
            raise ValueError('Invalid corner request')
        try:
            cells = trip(profile, pid, trial, number, site, scout)
        except (Obstruction, ValueError) as error:
            if not scout:
                raise
            say('corner rejected', site, str(error))
            refused.append(number)
            continue
        if all_cells & cells:
            raise ValueError('Sites overlap')
        all_cells.update(cells)
    trial.check_shared(traversal=False)
    if refused:
        raise RuntimeError(f'Rejected scouting locations {refused}')
    say('corner verified', len(sites), 'sites', len(all_cells), 'different cells')
    say('complete')
