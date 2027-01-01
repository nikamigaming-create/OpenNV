"""The same fixed views with rays off and on, in one session of a private game. Pictures stay in the ignored local folder."""
import json
import os
from pathlib import Path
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
                'name', 'go', 'yaw', 'pitch', 'hour', 'at', 'lamp', 'head', 'film'}:
            raise ValueError(f'Unexpected view {row}')
        if 'film' in row and not (set(row['film']) == {'seconds', 'swing', 'nod'} and 2 <= row['film']['seconds'] <= 20):
            raise ValueError(f'Unexpected film {row}')
    # The clock only goes forward, so the hours of one place have to rise.
    return rows


# The simulated eye looks through the lens of the flat game, 91 by 60 degrees, so both films lie over each other. TTWVR fills only the
# middle of what it is asked for: ask for a wider eye and film its middle, as tests/picture_scenes.py of the headset kit does.
LENS = 'capture size 1920 1080', 'fov eye l -56.5 56.5 37.5 -37.5', 'fov eye r -56.5 56.5 37.5 -37.5', 'capture lens 45.65 29.92'


def show(mode, head=False):
    if mode != HEADSET:
        (wire.WIRE.parent / 'game/rays.txt').write_text(f'{mode} {int(head)}')
    time.sleep(SETTLE)


def look(row):
    lines = [f'player.SetAngle X {row.get("pitch", 0)}', f'player.SetAngle Z {row["yaw"]}']
    if 'at' in row:
        lines = [f'player.SetPos {axis} {value}' for axis, value in zip('XYZ', row['at'])] + lines
    stream_wire.checked(*lines)
    if stream_wire.RENDERER and wire.headset(f'head pose 0 1.55 0 0 {-row.get("pitch", 0)} 0') is not True:
        raise RuntimeError('The headset does not turn')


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


def turned(row, folder):
    """A slow turn on the spot, a fifth of a degree at a time: the shade alone, and the picture without rays to compare."""
    result = {}
    for mode in (OFF, SHARE):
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


def nodding(row, seconds):
    """In the headset the head looks up and down, not the player: the same slow nod as in Shine.txt, from one end to the other."""
    plan, half, side = row['film'], 180 / 65, 1
    down, end = row.get('pitch', 0), time.monotonic() + seconds
    lasts = half / 2
    while (left := end - time.monotonic()) > 0:
        if wire.headset(f'head to 0 1.55 0 0 {-(down + side * plan["nod"])} 0 {round(lasts * 1000)}') is not True:
            raise RuntimeError('The headset does not nod')
        time.sleep(max(0, min(left, lasts) - .03))
        lasts, side = half, -side


def filmed(row, mode, folder, pid):
    """One film with the game's own sound, the view swinging the same way picture by picture. Says how long its pictures took."""
    show(mode, row.get('head', False))
    plan, clip = row['film'], folder / f'{row["name"]}-{NAMES[mode]}.mp4'
    over, packets = clip.with_suffix('.over'), clip.with_suffix('.packets')
    ears = subprocess.Popen([str(SOUND), str(pid), str(packets), str(plan['seconds'] + 9), str(over)], stdout=subprocess.PIPE,
                            env=dict(os.environ, FC_AUDIO_FLOAT='1'), **flight_film.QUIET)
    try:
        if ears.stdout.readline().strip() != b'ready':
            raise RuntimeError('Nothing listens to the game')
        time.sleep(.4)
        camera = flight_film.EyeCamera(clip, LENS) if mode == HEADSET else flight_film.FlatCamera(clip)
        try:
            stream_wire.checked(*(f'player.AuxVarSetFlt "*FC{key}" {value}' for key, value in (
                ('ShineYaw', row['yaw']), ('SweepYaw', plan['swing']), ('ShineDown', row.get('pitch', 0)), ('SweepDown', plan['nod']), ('ShineAt', 0))))
            began = time.perf_counter()
            if mode == HEADSET:
                nodding(row, plan['seconds'])
            else:
                time.sleep(plan['seconds'])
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


def run(pid, trial):
    folder = Path(os.environ['FC_LIGHT_VIEWS']).resolve(strict=True)
    rows = views(Path(os.environ['FC_LIGHT_PLAN']).read_text(encoding='utf-8'))
    modes = [int(m) for m in os.environ.get('FC_LIGHT_MODES', '-1 2 3 4').split()]
    if trial.RENDERER:
        if any('film' not in row for row in rows):
            raise ValueError('The headset only takes films')
        modes = [HEADSET]
        if wire.headset(*LENS) is not True:
            raise RuntimeError('The headset refused the lens')
    stream_wire.checked('SetInCharGen 0', 'player.SetGhost 1', 'if IsPC1stPerson == 0', 'ToggleFirstPerson 1', 'endif',
                        'DisablePlayerControls 1 1 1 1 1 1 1')
    if any('film' in row for row in rows):
        stream_wire.checked('player.AuxVarSetFlt "*FCShineAt" -1', f'player.AuxVarSetFlt "*FCShineReal" {int(trial.RENDERER)}', 'let rShine := CompileScript "FCStream/Shine.txt"',
                            'SetGameMainLoopCallback rShine 1 1 1', refs='ref rShine\n')
    if any('film' in row for row in rows):
        wire.order('console', 'tm')                     # no help boxes over a film
    wire.order('console', 'tcai')                       # a cave's own creatures may walk by, but nobody fights
    here = None
    for row in rows:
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
        # The Pip-Boy light. With rays on it becomes a beam.
        stream_wire.checked(f'TogglePipBoyLight {int(row.get("lamp", False))}')
        look(row)
        for mode in modes:
            if 'film' in row:
                trial.say('light film', row['name'], NAMES[mode], json.dumps(filmed(row, mode, folder, pid)))
                look(row)
                continue
            show(mode, row.get('head', False))
            seen = len(renderer_log())
            result = paced()
            result.update(card(renderer_log()[seen:]))
            if int(wire.state()['process']) != pid:
                raise RuntimeError('Lost the private game')
            target = folder / f'{row["name"]}-{NAMES[mode]}.png'
            if wire.sight(target) is not True:
                raise RuntimeError('No picture of ' + row['name'])
            trial.say('light view', row['name'], NAMES[mode], json.dumps(result))
        if SHARE in modes:
            trial.say('light turn', row['name'], json.dumps(turned(row, folder)))
        trial.say('stood', row['name'], wire.state().get('cell'), stream_wire.position(wire.state()))
    trial.check_shared(traversal=False)
    trial.say('complete')
