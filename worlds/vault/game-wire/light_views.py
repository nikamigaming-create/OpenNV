"""The same fixed views with rays off and on, in one session of a private game. Pictures stay in the ignored local folder."""
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import time

import cv2

import flight_film
import room
import steady
import stream_wire
import wire

OFF, CONTACT, SHADOWS, SHARE, AGREEMENT, LIGHT, LIGHT_SHARE = -1, 0, 2, 3, 4, 5, 6            # as in rays/exchange.hpp
HEADSET = 'headset'                                      # the simulated headset, with the rays of TTWVR and none of ours
NAMES = {OFF: 'off', CONTACT: 'contact', SHADOWS: 'on', SHARE: 'share', AGREEMENT: 'found',
         LIGHT: 'full', LIGHT_SHARE: 'full-share', HEADSET: 'headset'}
SETTLE = 3.
SOUND = flight_film.EYES and flight_film.EYES.parents[1] / 'build/game-audio.exe'      # our recorder of one program's own sound
TURNS, TURN = 5, .2                                      # pictures, degrees between them


def views(text):
    rows = json.loads(text)
    names = [row['name'] for row in rows]
    if not rows or len(rows) > 24 or len(set(names)) != len(names) or not all(n.replace('-', '').isalnum() for n in names):
        raise ValueError('Expected up to 24 views, each with its own plain name')
    for row in rows:
        if not row['go'].startswith(('coc ', 'cow ')) or not {'yaw'} <= set(row) or not set(row) <= {
                'name', 'go', 'yaw', 'pitch', 'hour', 'at', 'lamp', 'head', 'film', 'who', 'cast', 'door'}:
            raise ValueError(f'Unexpected view {row}')
        if 'film' in row and not (set(row['film']) - {'headset_rate', 'hours', 'ride'} == {'seconds', 'swing', 'nod'} and 2 <= row['film']['seconds'] <= 20
                                  and row['film'].get('headset_rate', 60) in (30, 60) and 0 <= row['film'].get('ride', 0) <= 4000):
            raise ValueError(f'Unexpected film {row}')
        for one in row.get('cast', ()):
            if 'film' not in row or set(one) != {'who', 'from', 'to'} or any(len(one[key]) != 2 for key in ('from', 'to')) or len(row['cast']) > 8:
                raise ValueError(f'Unexpected walker {one}')
        if 'door' in row and ('film' not in row or not row['door'][0].endswith('.esm') or int(row['door'][1], 16) > 0xFFFFFF):
            raise ValueError(f'Unexpected door {row}')
    # The clock only goes forward, so the hours of one place have to rise.
    return rows


# The simulated eye looks through the lens of the flat game, 91 by 60 degrees, so both films lie over each other. TTWVR fills only the
# middle of what it is asked for: ask for a wider eye and film its middle, as tests/picture_scenes.py of the headset kit does.
LENS = 'capture size 1920 1080', 'fov eye l -56.5 56.5 37.5 -37.5', 'fov eye r -56.5 56.5 37.5 -37.5', 'capture lens 45.65 29.92'


SLOWEST = 'slowest'                 # a yaw: look around first and keep the direction that takes longest


def show(mode, head=False):
    if mode != HEADSET:
        (wire.WIRE.parent / 'game/rays.txt').write_text(f'{mode} {int(head)}')
    time.sleep(SETTLE)


def look(row):
    lines = [f'player.SetAngle X {row.get("pitch", 0)}', f'player.SetAngle Z {row["yaw"]}']
    if 'at' in row:
        at = row['at']
        if len(at) == 2:                                 # no height given: from a little above where the player stands
            at = *at, float(wire.script('player.GetPos Z')) + 200
        lines = [f'player.SetPos {axis} {value}' for axis, value in zip('XYZ', at)] + lines
    stream_wire.checked(*lines)


def company(row):
    """Somebody of the game's own stands a few steps before the camera, half turned to it."""
    placed = room.do(f'let rBase := GetFormFromMod "FalloutNV.esm" "{int(row["who"], 16):X}"', 'let rWho := player.PlaceAtMe rBase 1 170 0',
                     f'rWho.SetAngle Z {(row["yaw"] + 130) % 360}', 'rWho.SetRestrained 1', refs='ref rBase\nref rWho\n')
    if placed not in ('1', '1.0'):
        raise RuntimeError(f'Nobody came: {placed}')
    time.sleep(2)


MARKER, TRAVEL = '34', '17BA1E'                           # the game's own invisible marker, and its errand: walk to your marker
CAST_TRIAL = os.environ.get('FC_CAST_TRIAL', '')
if CAST_TRIAL not in ('', 'markers', 'still', 'away'):
    raise ValueError(f'Unknown FC_CAST_TRIAL: {CAST_TRIAL!r}')


def enter(row):
    """People of the game's own walk across the film. Their places count in steps to the right of the camera and ahead of it."""
    here = [float(wire.script(f'player.GetPos {axis}')) for axis in 'XYZ']
    turn = math.radians(row['yaw'])
    def spot(right, ahead):
        return (here[0] + right * math.cos(turn) + ahead * math.sin(turn), here[1] - right * math.sin(turn) + ahead * math.cos(turn), here[2] + 60)
    print('Camera', *(round(v) for v in here), flush=True)
    for i, one in enumerate(row['cast']):
        facing = math.degrees(math.atan2(one['to'][0] - one['from'][0], one['to'][1] - one['from'][1])) + row['yaw']
        # Only the markers are moved, and a picture before anybody steps out of one. Somebody moved while their body still loads can close the game.
        lines = [f'let rBase := GetFormFromMod "FalloutNV.esm" "{MARKER}"']
        for k, name in ((2 * i, 'from'), (2 * i + 1, 'to')):          # such a list only grows by its next place
            lines += ['let rOne := player.PlaceAtMe rBase 1 0 0', *(f'rOne.SetPos {axis} {value:.1f}' for axis, value in zip('XYZ', spot(*one[name]))),
                      f'player.AuxVarSetRef "*FCCast" rOne {k}']
        stream_wire.checked(*lines, refs='ref rBase\nref rOne\n')
        time.sleep(.1)
        if CAST_TRIAL == 'markers':
            continue
        stream_wire.checked(f'let rGoal := player.AuxVarGetRef "*FCCast" {2 * i + 1}', f'let rFrom := player.AuxVarGetRef "*FCCast" {2 * i}',
                            f'let rBase := GetFormFromMod "FalloutNV.esm" "{int(one["who"], 16):X}"', 'let rWho := rFrom.PlaceAtMe rBase 1 0 0',
                            f'rWho.SetAngle Z {facing % 360:.1f}', 'rWho.SetGhost 1', 'rWho.SetRestrained 1', 'rWho.SetLinkedReference rGoal',
                            f'player.AuxVarSetRef "*FCCast" rWho {2 * i}', refs='ref rBase\nref rGoal\nref rFrom\nref rWho\n')
        stands = [float(wire.script(f'(player.AuxVarGetRef "*FCCast" {2 * i}).GetPos {axis}')) for axis in 'XYZ']
        print('Walker', *map(round, stands), 'wants', *map(round, spot(*one['from'])), flush=True)
        if math.dist(stands[:2], spot(*one['from'])[:2]) > 60:
            raise RuntimeError(f'Somebody in {row["name"]} stands in the wrong place')


def walk(row):
    """Everybody sets off at once, when the camera runs."""
    if CAST_TRIAL == 'markers':
        return
    lines = []
    refs = 'ref rWho\n'
    if CAST_TRIAL != 'still':
        lines.append(f'let rPack := GetFormFromMod "FalloutNV.esm" "{TRAVEL}"')
        refs += 'ref rPack\n'
    for i in range(len(row['cast'])):
        lines += [f'let rWho := player.AuxVarGetRef "*FCCast" {2 * i}', 'rWho.SetRestrained 0']
        if CAST_TRIAL != 'still':
            lines += ['rWho.AddScriptPackage rPack', 'rWho.EvaluatePackage']
    stream_wire.checked(*lines, refs=refs)


def door(row, wide):
    """A door of the place itself, by its file and number there."""
    plugin, number = row['door']
    stream_wire.checked(f'let rDoor := GetFormFromMod "{plugin}" "{number}"', f'rDoor.SetOpenState {int(wide)}', refs='ref rDoor\n')


def action(row):
    """The sun and the people set off together as the film begins, in flat and in the headset."""
    stream_wire.checked(f'set TimeScale to {pace(row):.1f}')
    if 'door' in row:
        door(row, True)
    if 'cast' in row:
        walk(row)


def leave(row):
    """Out of sight for the next film of the same place. Before another place they just stay: the game puts away whoever it leaves behind,
    and somebody switched off right before a door has closed it."""
    if CAST_TRIAL == 'markers':
        return
    for i in range(len(row['cast'])):
        stream_wire.checked(f'let rOne := player.AuxVarGetRef "*FCCast" {2 * i}', 'if rOne', 'rOne.Disable', 'endif', refs='ref rOne\n')


def pace(row):
    """How fast the sun goes over the sky in a film. Play has 30."""
    plan = row.get('film', {})
    return plan['hours'] * 3600 / plan['seconds'] if 'hours' in plan else 30


def slowest(row):
    """The direction of eight in which the pictures take longest here."""
    took = {}
    for yaw in range(0, 360, 45):
        look({**row, 'yaw': yaw})
        time.sleep(.3)
        took[yaw] = paced(.6)['p50']
    return max(took, key=took.get), took


def renderer_log():
    files = list((wire.WIRE.parent / 'checks').glob('*d3d9.log'))
    return files[0].read_text(errors='replace') if len(files) == 1 else ''


def card(text):
    """What the pass cost on the graphics card, whole and its waiting, building and tracing parts, from the lines of one view."""
    rows = [line.split('gpu_ms ')[1].split() for line in text.splitlines() if 'd3d9.rays gpu_ms ' in line]
    if not rows:
        return {}
    middle = lambda values: round(sorted(values)[len(values) // 2], 2)
    result = dict(samples=len(rows), card_ms=middle([float(r[4]) for r in rows]), card_worst_ms=round(max(float(r[4]) for r in rows), 2))
    for name in ('mesh', 'queries'):
        result[name + '_ms'] = middle([float(r[r.index(name) + 1]) for r in rows])
    if 'agreed' in rows[-1]:
        result['found'] = rows[-1][rows[-1].index('agreed') + 1]
    return result


def paced(seconds=4.):
    if stream_wire.timing('start') != 'timing':
        raise RuntimeError('No frame clock')
    time.sleep(seconds)
    return stream_wire.summary(stream_wire.intervals(stream_wire.timing('end')))


def turned(row, folder, shade):
    """A slow turn on the spot, a fifth of a degree at a time: the shade alone, and the picture without rays to compare."""
    result = {}
    for mode in (OFF, shade):
        show(mode)
        pictures = []
        for step in range(TURNS):
            look({**row, 'yaw': row['yaw'] + step * TURN})
            time.sleep(.4)
            shot = folder / 'turn.png'
            try:
                if wire.sight(shot) is not True:
                    raise RuntimeError('No picture while turning')
                pictures.append(cv2.imread(str(shot)))
            finally:
                shot.unlink(missing_ok=True)
        if mode == OFF:
            focal = steady.lens(pictures[0], pictures[-1], TURN * (TURNS - 1), row.get('pitch', 0))
        result[NAMES[mode]] = steady.report(pictures, TURN, focal, row.get('pitch', 0))
    look(row)
    return dict(result, lens=round(focal / pictures[0].shape[1], 2))


def head(yaw, down, over=50):
    """Turn the simulated head within some milliseconds, in place of any turn that still runs. Its signs are the opposite of the game's."""
    if wire.headset(f'head to 0 1.55 0 {-yaw:.3f} {-down:.3f} 0 {over}') is not True:
        raise RuntimeError('The headset does not turn')


def heading():
    return float(wire.script('player.GetAngle Z'))


def apart(a, b):
    return (a - b + 180) % 360 - 180


def face():
    """Which way the headset looks when its head is straight. While the player may move, TTWVR turns the player with the head; an angle set by a script is undone."""
    stream_wire.checked('EnablePlayerControls 1 1 1 1 1 1 1')
    seen = []
    for yaw in (0, 30, 0):
        head(yaw, 0)
        time.sleep(1)
        seen.append(heading())
    print('Headset straight, thirty to the right, straight:', *seen, flush=True)
    if abs(apart(seen[1], seen[2]) - 30) > 2:
        raise RuntimeError('The view does not follow the head')
    return seen[2]


SWEEP = 180 / 40                                         # seconds from one side to the other, as in Shine.txt
PAUSE = 150               # milliseconds that spoil a film


def swinging(row, straight):
    """The swing of Shine.txt with the head instead of the player. It starts at one side, half a sweep early. The film begins as the middle passes."""
    plan, middle, down = row['film'], apart(row['yaw'], straight), row.get('pitch', 0)
    side = -1
    head(middle - plan['swing'], down - plan['nod'])
    time.sleep(.4)
    for sweep in range(math.ceil(plan['seconds'] / SWEEP + .5)):
        side = -side
        if sweep:
            time.sleep(max(0, due - time.perf_counter()))
        else:
            due = time.perf_counter()
        head(middle + side * plan['swing'], down + side * plan['nod'], round(SWEEP * 1000))
        due += SWEEP
        if not sweep:
            began = due - SWEEP / 2
            time.sleep(max(0, began - time.perf_counter()))
            action(row)
    time.sleep(max(0, began + plan['seconds'] - time.perf_counter()))
    return began


def filmed(row, mode, folder, pid, straight=0):
    """One film with the game's own sound, the view swinging the same way picture by picture. Says how long its pictures took."""
    show(mode, row.get('head', False))
    start = [f'{value:.1f}' for value in stream_wire.position(wire.state())] if row['film'].get('ride') else None
    plan, clip = row['film'], folder / f'{row["name"]}-{NAMES[mode]}.mp4'
    over, packets = clip.with_suffix('.over'), clip.with_suffix('.packets')
    ears = subprocess.Popen([str(SOUND), str(pid), str(packets), str(plan['seconds'] + 9), str(over)], stdout=subprocess.PIPE,
                            env=dict(os.environ, FC_AUDIO_FLOAT='1'), **flight_film.QUIET)
    try:
        if ears.stdout.readline().strip() != b'ready':
            raise RuntimeError('Nothing listens to the game')
        time.sleep(.4)
        camera = flight_film.EyeCamera(clip, LENS, ('libx264', '--threads', '8'), plan.get('headset_rate', flight_film.FPS)) if mode == HEADSET else flight_film.FlatCamera(clip)
        try:
            stream_wire.checked(*(f'player.AuxVarSetFlt "*FC{key}" {value}' for key, value in (
                ('ShineRide', plan.get('ride', 0)), ('RideUp', 60), ('RideX', start[0] if start else 0), ('RideY', start[1] if start else 0), ('ShineYaw', row['yaw']), ('SweepYaw', plan['swing']), ('ShineDown', row.get('pitch', 0)), ('SweepDown', plan['nod']), ('ShineAt', -1 if mode == HEADSET else 0))))
            if mode == HEADSET:
                began = swinging(row, straight)
            else:
                began = time.perf_counter()
                action(row)
                time.sleep(max(0, began + plan['seconds'] - time.perf_counter()))
        finally:
            stamps = camera.end()
            stream_wire.checked('player.AuxVarSetFlt "*FCShineAt" -1')
    finally:
        over.touch()
        ears.wait(20)
        over.unlink(missing_ok=True)
    from game_sound import mux
    try:
        mux(clip, dict(fps=flight_film.FPS, encodedFrames=len(stamps),
                       frames=[dict(sourceQpc=at, qpcFrequency=1, frame=i) for i, at in enumerate(stamps)]))
    except RuntimeError as reason:
        packets.unlink()
        print('A silent film:', reason, flush=True)
    took = [(b - a) * 1000 for a, b in zip(stamps, stamps[1:])]
    return dict(pictures=len(stamps), starts=round(began - stamps[0], 3), worst=round(max(took), 1), late=sum(t > 25 for t in took))


def taken(row, mode, folder, pid, straight, stay=False):
    """The film, begun again when a busy computer lost pictures of it or held it up. Every spoilt one is told."""
    for left in (2, 1, 0):
        try:
            if 'door' in row:
                door(row, False)
                time.sleep(1.5)
            if 'cast' in row:
                enter(row)
                time.sleep(1)                           # they land on their feet before anybody looks
            try:
                result = filmed(row, mode, folder, pid, straight)
            finally:
                stream_wire.checked('set TimeScale to 30')
                if 'cast' in row and CAST_TRIAL != 'markers':
                    say = [wire.script(f'(player.AuxVarGetRef "*FCCast" {2 * i}).GetDistance (player.AuxVarGetRef "*FCCast" {2 * i + 1})') for i in range(len(row['cast']))]
                    print('Left to walk', row['name'], *say, flush=True)
            if not left or result['worst'] < PAUSE or mode == HEADSET:
                if 'cast' in row and not stay:
                    leave(row)
                return result
            reason = f'a pause of {result["worst"]} ms'
        except RuntimeError as problem:
            if not left or not any(words in str(problem) for words in ('ring pictures', 'keep up')):
                raise
            reason = str(problem)
        print('Film again', row['name'], NAMES[mode], reason, flush=True)
        if 'cast' in row:
            leave(row)
        for spoilt in folder.glob(f'{row["name"]}-{NAMES[mode]}.*'):
            spoilt.unlink()
        look(row)


def traced():
    """TTWVR may lose its rays at any moment and go on without them, with one line in its log. A film of that is no film of its light."""
    import rt_trial
    from check_take import check_lighting
    root = wire.WIRE.parent
    check_lighting((root / 'renderer' / rt_trial.renderer.INI).read_text(encoding='cp1252'),
                   (root / 'organizer/native/FalloutNV/TTWVR.log').read_text(errors='replace'))


def run(pid, trial):
    trial.say('FC_CAST_TRIAL', repr(CAST_TRIAL))
    folder = Path(os.environ['FC_LIGHT_VIEWS']).resolve(strict=True)
    rows = views(Path(os.environ['FC_LIGHT_PLAN']).read_text(encoding='utf-8'))
    modes = [int(m) for m in os.environ.get('FC_LIGHT_MODES', '-1 2 3 4').split()]
    if trial.RENDERER:
        if any('film' not in row for row in rows):
            raise ValueError('The headset only takes films')
        modes = [HEADSET]
        if wire.headset(*LENS) is not True:
            raise RuntimeError('The headset refused the lens')
        time.sleep(6)                                   # a new size of the picture is when they get lost
        traced()
    stream_wire.checked('SetInCharGen 0', 'player.SetGhost 1', 'if IsPC1stPerson == 0', 'ToggleFirstPerson 1', 'endif',
                        'DisablePlayerControls 1 1 1 1 1 1 1')
    if any('film' in row for row in rows):
        stream_wire.checked('player.AuxVarSetFlt "*FCShineAt" -1', 'let rShine := CompileScript "FCStream/Shine.txt"',
                            'SetGameMainLoopCallback rShine 1 1 1', refs='ref rShine\n')
    if any('film' in row for row in rows):
        wire.order('console', 'tm')                     # no help boxes over a film
    wire.order('console', 'tcai')                       # a cave's own creatures may walk by, but nobody fights
    here = None
    for index, row in enumerate(rows):
        last = index+1 == len(rows) or rows[index+1]['go'] != row['go']
        if row['go'] != here:
            before = wire.state().get('cell')
            trial.say('go', row['name'], wire.order('console', row['go'], 60))
            time.sleep(1)
            if not wire.wait('loading', '0', 60):
                raise RuntimeError('Never loaded ' + row['go'])
            time.sleep(3)
            # An unknown place leaves the player where they were, without a word.
            if here and wire.state().get('cell') == before:
                raise RuntimeError('Never arrived in ' + row['name'])
            room.quiet()
            here = row['go']
        if 'hour' in row:
            stream_wire.clock_to(row['hour'])
            stream_wire.checked(f'ForceWeather {trial.CLEAR} 1')
        if row['yaw'] == SLOWEST:
            worst, took = slowest(row)
            row = {**row, 'yaw': worst}
            trial.say('light slowest', row['name'], json.dumps(took))
        # The Pip-Boy light. With rays on it becomes a beam.
        stream_wire.checked(f'TogglePipBoyLight {int(row.get("lamp", False))}')
        look(row)
        if 'who' in row:
            company(row)
        straight = face() if trial.RENDERER else 0
        if trial.RENDERER:
            head(apart(row['yaw'], straight), row.get('pitch', 0))
        for mode in modes:
            if 'film' in row:
                trial.say('light film', row['name'], NAMES[mode], json.dumps(taken(row, mode, folder, pid, straight, last and mode == modes[-1])))
                if mode == HEADSET:
                    traced()
                look(row)
                continue
            show(mode, row.get('head', False))
            for _ in range(4):                              # a quest may open its box at any moment, and then the game stands still
                room.quiet()
                seen = len(renderer_log())
                result = paced()
                if wire.state().get('any_menu') == '0':
                    break
            else:
                raise RuntimeError('A box stays open in ' + row['name'])
            result.update(card(renderer_log()[seen:]))
            if int(wire.state()['process']) != pid:
                raise RuntimeError('Lost the private game')
            if os.environ.get('FC_LIGHT_WHY'):
                stream_wire.INSTRUMENT = 'frames'               # after the measured seconds: it costs some speed
                try:
                    noted = paced()
                finally:
                    stream_wire.INSTRUMENT = 'timing'
                # Private places in the running game. They stay in the ignored local folder until the cause is named.
                shutil.copyfile(wire.WIRE / 'hitches.txt', Path(os.environ['FC_LIGHT_WHY'], f'{row["name"]}-{NAMES[mode]}.txt'))
                trial.say('light why', row['name'], NAMES[mode], json.dumps(noted))
            target = folder / f'{row["name"]}-{NAMES[mode]}.png'
            if wire.sight(target) is not True:
                raise RuntimeError('No picture of ' + row['name'])
            trial.say('light view', row['name'], NAMES[mode], json.dumps(result))
        for mode in (SHARE, LIGHT_SHARE):
            if mode in modes:
                trial.say('light turn', row['name'], NAMES[mode], json.dumps(turned(row, folder, mode)))
        trial.measure(pid, row['name'])
        trial.say('stood', row['name'], wire.state().get('cell'), stream_wire.position(wire.state()))
        if CAST_TRIAL == 'away' and modes and row.get('cast') and last and index + 1 < len(rows):
            leave(row)
            time.sleep(1.5)                              # let several pictures pass before the door
    trial.check_shared(traversal=False)
    trial.say('complete')
