"""Measure native linked doors using the disposable game's own Use and forward bindings."""
from contextlib import nullcontext
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import time

import cell_audit
import flight_film
import flight_trace
import storage_trace
import stream_wire
import wire

PROJECT = Path(__file__).with_name('door-index') / 'DoorIndex.csproj'
say = stream_wire.say
AIM, USE, WAIT, FORWARD, STOP, ARRIVED, BLOCKED = range(7)


class Refused(Exception):
    """A visible divergence, including a lock, a script interruption or an unconfirmed arrival."""


def signature():
    h = hashlib.sha256(Path(__file__).with_name('door_course.hpp').read_bytes())
    h.update(Path(__file__).read_bytes())
    return h.hexdigest()


def plan(graph, world):
    """Count every winning source, including doors which never change areas."""
    roots = [int(k) for k, value in graph['worlds'].items() if value.casefold() == world.casefold()]
    if len(roots) != 1:
        raise ValueError('Missing or ambiguous exterior')
    cells, bases = graph['cells'], graph['doors']
    found, linked, others = set(), [], []
    for pair in graph['pairs']:
        src, dst = pair['source'], pair['other']
        if cells[str(src['parent'])]['world'] != roots[0]:
            continue
        if src['id'] in found:
            raise ValueError('Repeated source door')
        found.add(src['id'])
        if not src['target']:
            others.append(src)
            continue
        if not dst or src['target'] != dst['id'] or dst['target'] != src['id']:
            raise ValueError('Missing reciprocal door')
        for item in (src, dst):
            item['area'] = cells[str(item['parent'])]
            item['type'] = bases[str(item['base'])]
            if not item['arrival'] or not all(math.isfinite(v) for v in item['arrival'] + item['pose']):
                raise ValueError('Missing arrival pose')
        linked.append((src, dst))
    # Visit each distinct destination before its additional physical leaves.
    ranked, seen = [], {}
    for src, dst in linked:
        key = (dst['parent'], dst['id'] if dst['area']['world'] else 0)
        repeated = seen.get(key, 0)
        seen[key] = repeated + 1
        scored = (repeated, src['type']['scripted'], src['id'])
        ranked.append((scored, (src, dst)))
    return [pair for _, pair in sorted(ranked)], others


def prepare(profile):
    local = Path('D:/code/gd/dotnet/dotnet.exe')
    dotnet = os.environ.get('OPENNV_DOTNET') or (local if local.is_file() else shutil.which('dotnet'))
    if not dotnet:
        raise FileNotFoundError('Set OPENNV_DOTNET to the .NET 10 executable')
    world = os.environ['FC_DOOR_WORLD']
    files = cell_audit.sources(profile.parents[2])
    env = dict(os.environ, DOTNET_CLI_TELEMETRY_OPTOUT='1', DOTNET_NOLOGO='1')
    graph = json.loads(subprocess.check_output([dotnet, 'run', '--project', PROJECT, '-c', 'Release',
                                               '--', world, *files], env=env, timeout=120))
    linked, other = plan(graph, world)
    first, count = json.loads(os.environ['FC_DOOR_RANGE'])
    paths = list(enumerate(linked))[first:first+count]
    if not paths:
        raise ValueError('No linked doors in selected range')
    say('door inventory', world, 'linked', len(linked), 'unlinked', len(other), 'selected', len(paths))
    return [p.name for p in files], paths


def in_area(state, door):
    world = door['area']['world']
    field, expected = ('world', world) if world else ('cell', door['parent'])
    return state.get(field, '').startswith(f'form {expected:08X} ')


def check(pid):
    state = wire.state()
    if not state:
        time.sleep(.06)
        state = wire.state()
    if state.get('process') != str(pid):
        raise RuntimeError('Lost private game')
    return state


def reference(files, door):
    owner, number = divmod(door['id'], 1 << 24)
    name = files[owner]
    if '"' in name or '\n' in name:
        raise ValueError('Invalid plugin name')
    return f'GetFormFromMod "{name}" "{number:06X}"'


def setup(files, pid, source, target):
    # The reciprocal XTEL marker is on the walkable side. Only stage while
    # the camera and timer are off. Never use MoveTo to complete a transition.
    x, y, z = source['pose'][:3]
    a, b, c = target['arrival'][:3]
    scale = min(1., 92./max(1., math.hypot(x-a, y-b)))
    dx, dy, dz = (a-x)*scale, (b-y)*scale, c-z+8.
    stream_wire.checked(f'let rFrom := {reference(files, source)}',
                        f'player.MoveTo rFrom {dx:.3f} {dy:.3f} {dz:.3f}', refs='ref rFrom\n')
    until = time.monotonic()+15
    time.sleep(.72)
    while time.monotonic() < until:
        state = check(pid)
        if (in_area(state, source) and state.get('loading') == '0'
                and math.dist(stream_wire.position(state)[:2], (x+dx, y+dy)) <= 180):
            if state.get('any_menu') != '0':
                raise Refused('Menu at start')
            return
        time.sleep(.1)
    raise Refused('Could not stage the approach')


def aim(pid, src, other):
    state = check(pid)
    if not in_area(state, src) or state.get('any_menu') != '0':
        raise Refused('No free view in the source area')
    x, y, _ = stream_wire.position(state)
    a, b = src['pose'][:2]
    expected = f"form {src['id']:08X} "
    face = math.degrees(math.atan2(a-x, b-y)) % 360
    normal = (math.degrees(other['arrival'][5])+180) % 360
    # Some meshes have a hinge as the origin. Test the reticle, never
    # trust a yaw computed from the record as evidence that a door was hit.
    for yaw, pitch in ((face, 0), (normal, 0), (face, 14), (face-20, 0), (face+20, 0), (normal, -12)):
        stream_wire.checked(f'player.SetAngle Z {yaw%360:.4f}', f'player.SetAngle X {pitch}')
        hit = wire.script('GetCrosshairRef')
        if hit.startswith(expected):
            return
    raise Refused(f"Could not target {src['type']['name']} at {math.hypot(a-x,b-y):.0f} units")


def validate(src, dst, rows, intervals):
    if not rows or len(rows)+1 != len(intervals):
        raise ValueError('Missing transition samples')
    stages, tick = {}, 0.
    for i, (r, ms) in enumerate(zip(rows, intervals[:-1], strict=True)):
        tick += ms/1000
        if (len(r) != 16 or not all(math.isfinite(v) for v in r) or abs(tick-r[0]) > .000002
                or r[9] not in range(6) or i and (r[9] < rows[i-1][9] or r[10] < rows[i-1][10])):
            raise ValueError('Bad door timing, phase or inputs')
        stages.setdefault(int(r[9]), i)
        if r[9] <= USE and (r[11] != src['id'] or r[10] or r[12]):
            raise ValueError('Wrong focus or premature input')
        if r[9] >= FORWARD:
            world = dst['area']['world']
            expected = (r[14] == world if world else r[13] == dst['parent'])
            if (not r[13] or r[12] or not expected or math.dist(r[2:4], src['arrival'][:2]) > 210
                    or abs(r[4]-src['arrival'][2]) > 145):
                raise ValueError('Unconfirmed destination')
    if any(p not in stages for p in (AIM, USE, FORWARD, STOP, ARRIVED)):
        raise ValueError('Incomplete door traversal')
    pressed, appeared, moved = (rows[stages[p]] for p in (USE, FORWARD, STOP))
    d = math.dist(appeared[2:4], moved[2:4])
    if (not 0 < appeared[10] < moved[10] or int(moved[5]) & 15 != 1 or d < 8 or moved[6] < 0 or moved[7]
            or int(rows[-1][5]) & 15 or rows[-1][7] or rows[-1][6] < 0):
        raise ValueError('No grounded movement on the far side')
    return dict(use_s=pressed[0], ready_s=appeared[0], moving_s=moved[0],
                arrival_ms=round((appeared[0]-pressed[0])*1000, 2),
                control_ms=round((moved[0]-pressed[0])*1000, 2),
                motion=round(d, 2), menu_frames=sum(int(r[12]) for r in rows),
                **stream_wire.summary(intervals[stages[USE]+1:stages[STOP]+1]))


def through(pid, trial, number, direction, src, dst, reset):
    aim(pid, src, dst)
    trial_name = 'after' if trial.SMOOTH else 'before'
    meta = dict(trial.FILM_INPUTS, index=number, direction=direction, source=src['id'], end=dst['id'],
                reset=reset, inside=not dst['area']['world'], landing=src['arrival'],
                parent=dst['parent'], world=dst['area']['world'], start_world=src['area']['world'],
                place=dst['area']['name'] or src['type']['name'])
    if trial.TIMED_FILM:
        folder = Path(trial.FILM)
        if sum(p.stat().st_size for p in folder.iterdir()) > 430 << 20:
            raise RuntimeError('Door comparison scratch budget reached')
    spec = ' '.join(map(str, (src['id'], dst['parent'], dst['area']['world'], *src['arrival'][:3])))
    if wire.order('door clock', spec, 5) != 'door clock ready' or not wire.wait('course', 'active', 4):
        raise Refused('Use binding unavailable')
    movie = nullcontext()
    if trial.TIMED_FILM:
        movie = flight_film.film(folder, f'door{number}-{direction}-{trial_name}', stream_wire, eyes=False, timed=meta)
    with storage_trace.collect(os.environ.get('FC_HOST_STORAGE') == '1') as host, movie:
        if stream_wire.timing('start') != 'timing':
            raise RuntimeError('Door clock unavailable')
        try:
            end = time.monotonic()+36
            while check(pid).get('course') not in ('failed', 'done'):
                if time.monotonic() > end:
                    raise RuntimeError('Door deadline exceeded')
                time.sleep(.04)
        finally:
            reply = stream_wire.timing('end')
        rows = [list(map(float, r.split())) for r in (wire.WIRE/'movement.txt').read_text().splitlines()]
        if not reply.startswith('intervals '):
            phases = sorted({int(r[9]) for r in rows})
            tail = rows[-1] if rows else []
            raise Refused(f'Door interrupted after {phases} with {tail}')
        values = stream_wire.intervals(reply)
        result = validate(src, dst, rows, values)
        meta.update(result=result, samples=rows)
        if trial.TIMED_FILM:
            # An actor can already walk while the in-game fade is opaque.
            # Keep the camera running until well after the input clock stops.
            time.sleep(3.8)
            if not in_area(check(pid), dst):
                raise RuntimeError('Left the destination during the reveal')
    trace = flight_trace.report(wire.WIRE, pid, values, land=False, dxvk=False, host=host)
    result.update(index=number, direction=direction, source=src['id'], dest=dst['id'], reset=reset,
                  name=dst['area']['name'] or src['type']['name'], read_ops=trace['read_ops'],
                  read_bytes=trace['read_bytes'], host=trace.get('host'), cpu_ms=trace['cpu_ms'])
    say('door result', json.dumps(result, separators=(',', ':')))
    if os.environ.get('FC_DOOR_WHY'):
        # Private places in the running game. They stay in the ignored local folder until the cause is named.
        shutil.copyfile(wire.WIRE/'hitches.txt', Path(os.environ['FC_DOOR_WHY'], f'{trial_name}-{number}-{direction}.txt'))
    if os.environ.get('FC_DOOR_VIEWS'):
        from PIL import Image, ImageStat
        folder = Path(os.environ['FC_DOOR_VIEWS']).resolve(strict=True)
        if (folder.parent != wire.WIRE.parents[1] / 'dxvk' or not folder.name.startswith('views-')
                or len(trial.DOOR_PLAN[1]) != 1 or trial.FILM or trial.DISPLAY != (3840, 2160)):
            raise RuntimeError('Expected one private 4K verification')
        dest = folder / (direction + '.png')
        if dest.exists():
            raise FileExistsError(dest)
        # Look only after the clock stops. Never count this run as a pure
        # performance test or infer game state from a screenshot.
        ok = False
        try:
            time.sleep(1.5)
            view = check(pid)
            if not in_area(view, dst) or view['any_menu'] != '0' or wire.sight(dest) is not True:
                raise RuntimeError('No live destination view')
            with Image.open(dest) as image:
                if image.size != trial.DISPLAY or max(ImageStat.Stat(image).stddev) < 9:
                    raise ValueError('Incorrect size or blank destination view')
            say('door view', direction, trial.DISPLAY)
            ok = True
        finally:
            if not ok:
                dest.unlink(missing_ok=True)
            (wire.WIRE / 'sight.bmp').unlink(missing_ok=True)


def run(profile, pid, trial):
    files, routes = trial.DOOR_PLAN
    stream_wire.checked('SetInCharGen 0', 'EnablePlayerControls', 'player.SetGhost 1',
                        'if IsPC1stPerson == 0', 'ToggleFirstPerson 1', 'endif',
                        f'ForceWeather {trial.CLEAR} 1')
    stream_wire.clock_to(13)
    if os.environ.get('FC_DOOR_WHY'):
        stream_wire.INSTRUMENT = 'hitches'                 # also notes where the long frames stand. Slower, so never a measured run
    one_way = set(json.loads(os.environ.get('FC_DOOR_ONE_WAY', '[]')))
    asked = 2*len(routes) - len(one_way & {number for number, _ in routes})
    crossed, refused = 0, []
    for number, (src, dst) in routes:
        say('door start', number, src['type']['name'], dst['area']['name'], src['id'], dst['id'])
        leg = 'entry'
        try:
            setup(files, pid, src, dst)
            through(pid, trial, number, leg, src, dst, True)
            crossed += 1
            if number in one_way:
                say('door one way', number)
                continue
            leg = 'return'
            # Use the actual arrival. If the door is out of reach, allow an
            # explicitly marked setup in that same area before the return.
            reset = False
            try:
                aim(pid, dst, src)
            except Refused:
                setup(files, pid, dst, src)
                reset = True
            through(pid, trial, number, leg, dst, src, reset)
            crossed += 1
        except Refused as error:
            say('door rejected', number, leg, str(error))
            refused.append((number, leg))
            if trial.TIMED_FILM:
                raise
            if check(pid).get('any_menu') != '0':
                say('door interruption', 'menu or scripted conversation')
                break
    trial.check_shared(traversal=False)
    say('door total', crossed, 'verified of', asked, 'requested legs', refused)
    if refused or crossed != asked:
        raise RuntimeError('Incomplete door test')
    say('complete')
