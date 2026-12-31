"""The same fixed views with rays off and on, in one session of a private game. Pictures stay in the ignored local folder."""
import json
import os
from pathlib import Path
import time

import cv2

import room
import steady
import stream_wire
import wire

OFF, CONTACT, SHADOWS, SHARE, AGREEMENT, LIGHT, LIGHT_SHARE = -1, 0, 2, 3, 4, 5, 6            # as in rays/exchange.hpp
NAMES = {OFF: 'off', CONTACT: 'contact', SHADOWS: 'on', SHARE: 'share', AGREEMENT: 'found',
         LIGHT: 'full', LIGHT_SHARE: 'full-share'}
SETTLE = 3.
TURNS, TURN = 5, .2                                      # pictures, degrees between them


def views(text):
    rows = json.loads(text)
    names = [row['name'] for row in rows]
    if not rows or len(rows) > 24 or len(set(names)) != len(names) or not all(n.replace('-', '').isalnum() for n in names):
        raise ValueError('Expected up to 24 views, each with its own plain name')
    for row in rows:
        if not row['go'].startswith(('coc ', 'cow ')) or not {'yaw'} <= set(row) or not set(row) <= {
                'name', 'go', 'yaw', 'pitch', 'hour', 'at', 'lamp'}:
            raise ValueError(f'Unexpected view {row}')
    # The clock only goes forward, so the hours of one place have to rise.
    return rows


def show(mode):
    (wire.WIRE.parent / 'game/rays.txt').write_text(str(mode))
    time.sleep(SETTLE)


def look(row):
    lines = [f'player.SetAngle X {row.get("pitch", 0)}', f'player.SetAngle Z {row["yaw"]}']
    if 'at' in row:
        lines = [f'player.SetPos {axis} {value}' for axis, value in zip('XYZ', row['at'])] + lines
    stream_wire.checked(*lines)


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


def run(pid, trial):
    folder = Path(os.environ['FC_LIGHT_VIEWS']).resolve(strict=True)
    rows = views(Path(os.environ['FC_LIGHT_PLAN']).read_text(encoding='utf-8'))
    modes = [int(m) for m in os.environ.get('FC_LIGHT_MODES', '-1 2 3 4').split()]
    stream_wire.checked('SetInCharGen 0', 'player.SetGhost 1', 'if IsPC1stPerson == 0', 'ToggleFirstPerson 1', 'endif',
                        'DisablePlayerControls 1 1 1 1 1 1 1')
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
            show(mode)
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
