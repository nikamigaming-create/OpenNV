"""Make a private, elapsed-time TTW video of two-way door transitions."""
import argparse
from bisect import bisect_left
from contextlib import ExitStack
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import measure
import OpenNVGraphics
import video
from video import FRAME, PANEL, X, COLORS, DIM, PAPER, INK, FPS, LINE
import corner_video
import door_walk


def capture(mod, folder, world, first, count, base):
    if (not (measure.LOCAL / 'bench/lane.running/pid').is_file() or folder.parent != measure.LOCAL
            or not folder.name.startswith('opennv-comparison-') or any(folder.iterdir())):
        raise RuntimeError('Use the private queue and an empty temporary folder')
    options = ['--system-pair', '--mod', str(mod), '--rate', '60', '--flights', '1', '--totals',
               '--record-to', str(folder), '--doors', world, '--door-range', str(first), str(count)]
    if base:
        options.append('--ttw-only')
    for case in (['windows', '--stock-game'], ['flat']):
        command, environment, _ = measure.trial(measure.arguments([*case, *options]))
        measure.preflight(environment)
        print('Starting', case[0], 'after preflight', flush=True)
        subprocess.run(command, env=environment, check=True)


def matched(rows, index, direction, expected, base):
    video.validate_clocks(rows)
    comparable = []
    for i, r in enumerate(rows):
        meta = dict(r['route'])
        if (meta.pop('renderer') != expected[i] or meta.pop('smooth') is not bool(i)
                or meta['course'] != door_walk.signature() or meta['index'] != index
                or meta['direction'] != direction or meta['control'] != 'windows' or meta['base'] is not base
                or not meta['inputs'] or meta['size'] != [1280, 720] or meta['inside'] != (meta['world'] == 0)):
            raise ValueError('Mismatched profile or door metadata')
        src = dict(id=meta['source'], arrival=meta['landing'])
        dst = dict(parent=meta['parent'], area=dict(world=meta['world']))
        result = door_walk.validate(src, dst, meta.pop('samples'), r['intervals'])
        if meta.pop('result') != result:
            raise ValueError('Invalid door measurements')
        comparable.append(meta)
    if comparable[0] != comparable[1]:
        raise ValueError('Doors or capture setups disagree')
    return comparable[0]


def reveal(samples, times, ready):
    """Estimate when the destination becomes visible, independently of input.

    Compare the central crop against a median of the final settled view.
    A black frame has normalized error one. Require three consecutive frames
    with error at most 40%, after the engine has reported the destination.
    """
    import numpy as np
    if len(samples) != len(times) or len(times) < 15 or times[-1]-ready < 2:
        raise ValueError('Incomplete post-transition footage')
    reference = np.median(samples[-12:], axis=0)
    if reference.mean() < 12 or reference.std() < 6:
        raise ValueError('Blank or unresolved destination at end of film')
    errors = np.abs(samples-reference).mean(axis=(1, 2)) / reference.mean()
    for i in range(len(samples)-2):
        if times[i] >= ready and max(errors[i:i+3]) <= .4:
            return times[i]
    raise ValueError('No sustained view of the destination')


def visible(path, row):
    import numpy as np
    times = [at-row['start'] for at in row['pictures']]
    result = row['route']['result']
    # The raw clip is one frame per 60 Hz *slot*. Use the game clock to
    # find the first destination slot, then sample just the fade and its
    # reference. No need to scan any approach, load screen or earlier room.
    first = bisect_left(times, result['ready_s'])
    if len(times)-first < 15:
        raise ValueError('Short door fade')
    seek = max(0., (first-.25)/FPS)
    raw = subprocess.check_output(['ffmpeg', '-v', 'error', '-xerror', '-ss', f'{seek:.8f}', '-i', path, '-vf',
                                   'crop=iw*0.75:ih*0.75,scale=96:54:flags=area,format=gray',
                                   '-fps_mode', 'passthrough', '-f', 'rawvideo', '-'], **video.QUIET)
    frames = np.frombuffer(raw, 'uint8').reshape((-1, 54, 96))
    return round(1000 * (reveal(frames, times[first:], result['ready_s']) - result['use_s']), 2)


def read(folder, first, count, expected, base):
    frames, seen, fingerprint = [], set(), None
    for k in range(first, first+count):
        for direction in ('entry', 'return'):
            paths = [folder/f'door{k}-{direction}-{side}.mp4' for side in ('before', 'after')]
            rows = [json.loads(path.with_suffix('.json').read_text()) for path in paths]
            meta = matched(rows, k, direction, expected, base)
            fingerprint = fingerprint or meta['inputs']
            if fingerprint != meta['inputs']:
                raise ValueError('Different game profiles across venues')
            link = (meta['source'], meta['end'])
            if direction == 'entry':
                if link in seen or not meta['start_world']:
                    raise ValueError('Repeated door or missing exterior start')
                seen.add(link)
            elif link[::-1] not in seen or not meta['world']:
                raise ValueError('Did not use the reciprocal door')
            for path, row in zip(paths, rows, strict=True):
                video.check_clip(path, row)
                row['route']['result']['visible_ms'] = visible(path, row)
            stats = [r['route']['result'] for r in rows]
            print('Door comparison', k, direction, meta['place'],
                  [(s['arrival_ms'], s['control_ms'], s['visible_ms'], s['worst']) for s in stats], flush=True)
            frames.append((meta, stats, paths))
    return frames


class Screen(corner_video.Screen):
    def __init__(self, names, total):
        super().__init__(names, [None]*total)

    def page(self, number, segment, takes, moment, duration):
        meta, stats, _ = segment
        incoming = meta['direction'] == 'entry'
        name = self.names[number//2] if self.names else f"Entrance {meta['index']+1}"
        direction = 'Entering' if incoming else 'Returning'
        phase = 'Going inside' if meta['inside'] else 'Back outside' if not meta['start_world'] else 'Exterior gate'
        card = self.image.new('RGB', FRAME, PAPER)
        pen = self.draw.Draw(card)
        pen.text((22, 12), f'TTW    /    NEW VEGAS    /    DOOR  {number//2+1:02}   OF   {self.count:02}',
                 fill=DIM, font=self.tag)
        pen.text((19, 39), name, fill=INK, font=self.title)
        pen.text((972, 37), phase, fill=INK, font=self.title)
        pen.text((1900, 47), f'{max(0,moment):.2f} s after Use' if moment >= 0 else 'Ready to activate',
                 fill=DIM, font=self.label, anchor='ra')
        for i, (take, result, left, colour) in enumerate(zip(takes, stats, X, COLORS, strict=True)):
            pen.rectangle((left, 101, left+5, 134), fill=colour)
            pen.text((left+20, 96), corner_video.TITLES[i], fill=colour, font=self.label)
            pen.text((left+PANEL[0], 101), corner_video.EXTRAS[i], fill=DIM, anchor='ra', font=self.body)
            t = min(take.times[-1], moment+result['use_s'])
            card.paste(self.image.fromarray(take.on_screen(t)), (left, 151))
            ready = result['ready_s']-result['use_s']
            moved = result['moving_s']-result['use_s']
            visible_at = result['visible_ms']/1000
            label = ('Ready' if moment < 0 else 'Waiting for destination' if moment < ready else
                     'Trying forward input' if moment < moved else 'Moving, view still changing' if moment < visible_at
                     else 'Moving with a clear view')
            pen.text((left, 692), label, fill=colour, font=self.label)
            pen.text((left+PANEL[0], 695), direction, fill=DIM, font=self.body, anchor='ra')
            span = PANEL[0]-2
            pen.line((left, 769, left+span, 769), fill=LINE, width=12)
            if moment > 0:
                pen.line((left, 769, left+span*min(moment,moved)/duration, 769), fill=colour, width=12)
            if moment >= ready:
                p = left + span*ready/duration
                pen.line((p, 752, p, 787), fill=INK, width=3)
            if moment >= moved:
                p = left + span*moved/duration
                pen.ellipse((p-10, 759, p+10, 779), fill=INK)
            for dx, caption, when, key in ((0, 'Area loaded', ready, 'arrival_ms'),
                                            (325, 'Moving again', moved, 'control_ms'),
                                            (650, 'View visible', visible_at, 'visible_ms')):
                pen.text((left+dx, 824), caption, fill=DIM, font=self.body)
                reading = f"{result[key]:.0f} ms" if moment >= when else '…'
                pen.text((left+dx-2, 867), reading, fill=colour, font=self.title)
        pen.line((20, 959, 1900, 959), fill=LINE, width=2)
        note = 'Staged at the door before timing' if meta['reset'] else 'Turned back from the actual arrival point'
        pen.text((20, 978), note + '    /    Use through grounded movement    /    Each side keeps its own loading time',
                 fill=INK, font=self.body)
        pen.text((20, 1026), 'The white line marks arrival and the dot marks movement. Visibility compares three '
                 'successive frames with the final view, including the fade.', fill=DIM, font=self.sub)
        return card.tobytes('raw', 'BGRX')

    def totals(self, frames):
        card = self.image.new('RGB', FRAME, PAPER)
        pen = self.draw.Draw(card)
        pen.text((100, 64), 'TALE OF TWO WASTELANDS     /     NEW VEGAS     /     FLAT PC', fill=DIM, font=self.body)
        pen.text((96, 125), 'From pressing Use to moving again', fill=INK, font=self.large)
        pen.text((100, 223), 'Milliseconds per door, including the transition. Lower is better.', fill=DIM, font=self.label)
        for i, colour in enumerate(COLORS):
            x = 100 + i*880
            pen.line((x, 322, x+812, 322), fill=colour, width=5)
            pen.text((x, 342), corner_video.TITLES[i], fill=colour, font=self.title)
            pen.text((x, 407), corner_video.EXTRAS[i], fill=DIM, font=self.body)
            for offset, heading in ((0, 'Door'), (600, 'Entry'), (810, 'Return')):
                pen.text((x+offset, 484), heading, fill=DIM, anchor='ra' if offset else 'la', font=self.body)
            for number in range(self.count):
                y = 538 + 57*number
                pen.line((x, y-10, x+812, y-10), fill=LINE)
                label = self.names[number] if self.names else f"Entrance {frames[2*number][0]['index']+1}"
                pen.text((x, y), label, fill=INK, font=self.body)
                for step, offset in enumerate((600, 810)):
                    value = frames[2*number+step][1][i]['control_ms']
                    pen.text((x+offset, y+3), f'{value:.0f}', fill=colour, anchor='ra', font=self.digit)
        pen.line((100, 909, 1792, 909), fill=LINE)
        pen.text((100, 930), 'Private display, 720p game captures and a 60 FPS limit. Windows uses a D3D9Ex display shim.',
                 fill=INK, font=self.body)
        pen.text((100, 975), 'This includes activation, scripts, loading, the first forward input and a short grounded step.',
                 fill=DIM, font=self.body)
        return card.tobytes('raw', 'BGRX')


def compose(folder, target, first, count, names, expected, base):
    frames = read(folder, first, count, expected, base)
    screen = Screen(names, count)
    pending = folder/'movie.mp4'
    out = video.encoder(FRAME, pending, '-rc', 'vbr', '-cq', '17', '-b:v', '14M', '-maxrate', '19M', '-bufsize', '19M')
    try:
        for number, segment in enumerate(frames):
            with ExitStack() as scope:
                _, stats, paths = segment
                takes = []
                for path in paths:
                    take = video.Take(path, '', panel=PANEL)
                    scope.callback(take.close)
                    takes.append(take)
                longest = max(t.times[-1] - s['use_s'] for t, s in zip(takes, stats, strict=True))
                before = screen.page(number, segment, takes, -.4, longest)
                for _ in range(FPS//2):
                    out.stdin.write(before)
                for frame in range(-24, math.ceil(longest*FPS)):
                    out.stdin.write(screen.page(number, segment, takes, frame/FPS, longest))
                after = screen.page(number, segment, takes, longest, longest)
                for _ in range(FPS):
                    out.stdin.write(after)
        totals = screen.totals(frames)
        for _ in range(FPS*7):
            out.stdin.write(totals)
    finally:
        try:
            out.stdin.close()
            if out.wait(90):
                raise RuntimeError('Encoder failure')
        finally:
            if out.poll() is None:
                out.kill()
                out.wait()
    subprocess.run(['ffmpeg', '-v', 'error', '-xerror', '-ss', '1', '-i', pending,
                    '-frames:v', '1', '-f', 'null', '-'], check=True, **video.QUIET)
    pending.rename(target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mod', type=Path, default=measure.DEFAULT)
    parser.add_argument('--doors', required=True)
    parser.add_argument('--door-range', type=int, nargs=2, required=True, metavar=('FIRST', 'COUNT'))
    parser.add_argument('--name', action='append', help='short caption per door, following the measured itinerary')
    parser.add_argument('--ttw-only', action='store_true')
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--output', type=Path)
    group.add_argument('--capture-to', type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    mod = args.mod.resolve(strict=True)
    first, count = args.door_range
    if (first < 0 or not 1 <= count <= 6 or args.name and
            (len(args.name) != count or any(len(title) > 30 for title in args.name))):
        parser.error('Choose one to six connected entrances with an optional short caption for each')
    if args.capture_to:
        capture(mod, args.capture_to.resolve(strict=True), args.doors, first, count, args.ttw_only)
        return
    system = Path(os.environ['SystemRoot']) / 'SysWOW64/d3d9.dll'
    expected = [OpenNVGraphics.digest(system), OpenNVGraphics.digest(mod / OpenNVGraphics.FLAT)]
    output = args.output.resolve()
    if (expected[0] == expected[1] or output.exists() or output.suffix.lower() != '.mp4'
            or not output.is_relative_to(measure.LOCAL)):
        parser.error('Use different renderers and a fresh private local MP4 name')
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=measure.LOCAL, prefix='opennv-comparison-') as scratch:
        cmd = [Path(os.environ['ProgramFiles']) / 'Git/bin/bash.exe', measure.LANE.as_posix(), '18', '17',
               Path(sys.executable).as_posix(), '-B', '-u', Path(__file__).resolve().as_posix(),
               '--capture-to', Path(scratch).as_posix(), '--mod', mod.as_posix(),
               '--doors', args.doors, '--door-range', str(first), str(count)]
        if args.ttw_only:
            cmd.append('--ttw-only')
        subprocess.run(cmd, cwd=measure.HERE.parents[2], check=True)
        compose(Path(scratch), output, first, count, args.name, expected, args.ttw_only)


if __name__ == '__main__':
    main()
