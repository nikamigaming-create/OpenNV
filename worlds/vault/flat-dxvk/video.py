"""Capture one matched TTW route per renderer and make a silent, local comparison."""
import argparse
from bisect import bisect_right
import json
import math
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
import tempfile

import measure
import OpenNVGraphics

sys.path.insert(0, str(measure.WIRE))
from flight_film import FPS, QUIET, Take, encoder
import turn_walk

FRAME = (1920, 1080)
PANEL = (928, 522)
X = (20, 972)
PAPER, INK, DIM = (15, 20, 25), (243, 245, 241), (174, 187, 194)
LINE, FAINT = (66, 78, 85), (39, 49, 55)
COLORS = ((252, 180, 99), (96, 223, 190))
NAMES = ('Stock DXVK', 'OpenNV DXVK + Smooth Land')
SYSTEM_NAMES = ('Windows D3D9Ex  /  no DXVK or Smooth Land', NAMES[1])


def matched(rows):
    reference, changed = (dict(r['route']) for r in rows)
    if 'course' in reference:
        if reference['course'] != turn_walk.signature() or 'course' not in changed:
            raise ValueError('Different private input course')
        motions = [r.pop('movement', {}) for r in (reference, changed)]
        for motion, row in zip(motions, rows, strict=True):
            path = motion.get('samples', [])
            if (not path or len(path) != len(row['intervals']) - 1 or
                    any(len(s) != 5 or not all(math.isfinite(v) for v in s) for s in path) or
                    any(b[0] <= a[0] for a, b in zip(path, path[1:]))):
                raise ValueError('Incomplete heading track')
            elapsed = 0.
            for sample, ms in zip(path, row['intervals'][:-1], strict=True):
                elapsed += ms / 1000
                if abs(elapsed - sample[0]) > .00001:
                    raise ValueError('Heading clock mismatch')
            if path[-1][0] < turn_walk.course()[-1][0] - .00001:
                raise ValueError('Incomplete input course')
        a, b = (m['samples'][0] for m in motions)
        if (not motions[0].get('world') or not motions[0].get('cell')
                or any(motions[0][k] != motions[1].get(k) for k in ('world', 'cell'))
                or math.dist(a[2:], b[2:]) > 20 or abs(turn_walk.difference(a[1], b[1])) > 2):
            raise ValueError('Different starting position or facing')
    elif 'movement' in reference or 'movement' in changed:
        raise ValueError('Unlabeled input course')
    if (reference.pop('smooth') is not False or changed.pop('smooth') is not True
            or reference.pop('renderer') == changed.pop('renderer') or reference != changed
            or reference.get('control') not in ('dxvk', 'windows')
            or not reference['inputs'] or reference['size'] != [1280, 720]):
        raise ValueError('Unmatched renderers, settings or route')
    validate_clocks(rows)
    return reference


def validate_clocks(rows):
    for row in rows:
        start, end = row['start'], row['end']
        times, intervals = row['pictures'], row['intervals']
        if (not times or len(intervals) < 3 or not all(math.isfinite(x) and x > 0 for x in (*times, *intervals))
                or not times[0] < start < end < times[-1]
                or any(t <= s for s, t in zip(times, times[1:]))
                or abs((end - start) * 1000 - sum(intervals)) > .25):
            raise ValueError('Incomplete capture or clocks disagree')
        # First tick follows the "start timing" order. The game timestamps each
        # backbuffer inside that tick, after taking its interval and before the
        # following tick. An equal overall count can hide a duplicated picture.
        first = bisect_right(times, start)
        tick = start
        for index, ms in enumerate(intervals):
            tick += ms / 1000
            if (first + index >= len(times) or times[first + index] < tick - .000002
                    or times[first + index - 1] > tick + .000002):
                raise ValueError('Missing or repeated backbuffer')


def stats(values):
    ordered = sorted(values)
    return (ordered[math.ceil(len(ordered) * .99) - 1], ordered[-1], sum(v > 50 for v in ordered))


def separation(paths, seconds):
    """Use the most recent game sample on each side at each output tick. Never realign a path."""
    times = [[s[0] for s in path] for path in paths]
    distance, heading = [], []
    for i in range(math.ceil(seconds * FPS)):
        left, right = [p[max(0, bisect_right(t, i / FPS) - 1)] for p, t in zip(paths, times, strict=True)]
        distance.append(math.dist(left[2:], right[2:]) * turn_walk.stream_wire.METRES)
        heading.append(abs(turn_walk.difference(left[1], right[1])))
    return {unit: dict(median=round(median(data), 4), maximum=round(max(data), 4), last=round(data[-1], 4))
            for unit, data in (('metres', distance), ('degrees', heading))}


def check_clip(path, row):
    probe = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-show_streams', '-of', 'json', path],
                                                **QUIET))
    channel, = probe['streams']
    if (channel['codec_type'] != 'video' or [channel['width'], channel['height']] != row['route']['size']
            or int(channel['nb_frames']) != len(row['pictures'])):
        raise ValueError('Video or frame count mismatch')


def compose(folder, output, expected=None):
    from PIL import Image, ImageDraw, ImageFont
    paths = [folder / ('flat-' + side + '.mp4') for side in ('before', 'after')]
    rows = [json.loads(p.with_suffix('.json').read_text()) for p in paths]
    info = matched(rows)
    turns = turn_walk.course() if 'course' in info else []
    headings = []
    if turns:
        paths_taken = [row['route']['movement']['samples'] for row in rows]
        print('Path separation', separation(paths_taken, turns[-1][0]), flush=True)
        for path in paths_taken:
            headings.append(([p[0] for p in path], [p[1] % 360 for p in path]))
    names = SYSTEM_NAMES if info.get('control') == 'windows' else NAMES
    if expected and [r['route']['renderer'] for r in rows] != expected:
        raise ValueError('The rendered videos differ from the requested binaries')
    if expected:
        system = Path(os.environ['SystemRoot']) / 'SysWOW64/d3d9.dll'
        if (names == SYSTEM_NAMES) != (expected[0] == OpenNVGraphics.digest(system)):
            raise ValueError('Control label and Windows runtime fingerprint disagree')
    for path, row in zip(paths, rows, strict=True):
        check_clip(path, row)

    def font(name, size):
        return ImageFont.truetype('C:/Windows/Fonts/' + name + '.ttf', size)

    title, label = font('segoeuib', 38), font('seguisb', 30)
    text, fine = font('segoeui', 25), font('segoeui', 21)
    mono, number = font('consolab', 24), font('consolab', 37)
    takes = []
    pending = output.with_suffix('.part.mp4')
    if output.exists() or pending.exists():
        raise FileExistsError('Choose a new local output')
    try:
        for path in paths:
            takes.append(Take(path, '', panel=PANEL))
        length = max(t.length for t in takes)
        longest = max(max(t.took) for t in takes)
        # Select the longest frame on either side. Both panels keep a single
        # clock and graph scale even if the modification performed worse.
        peak = max(takes, key=lambda t: max(t.took)).worst()
        cap = max(75, 25 * math.ceil(longest / 25))
        base = Image.new('RGB', FRAME, PAPER)
        d = ImageDraw.Draw(base)
        d.text((20, 12), 'Mojave on foot' if turns else 'Mojave crossing', font=title, fill=INK)
        if not turns:
            terrain = 'Terrain following' if info['low'] else 'High flight'
            d.text((379, 26), f"TTW   /   {terrain}   /   {info['metres'] / 1000:.2f} km   /   {info['kmh']:.1f} km/h",
                   font=text, fill=DIM)
        d.line((20, 78, 1900, 78), fill=LINE, width=2)
        left, top, wide, tall = 95, 827, 824, 163
        graphs = []
        for x, name, color, take in zip(X, names, COLORS, takes, strict=True):
            d.rounded_rectangle((x, 101, x + 11, 131), 4, fill=color)
            d.text((x + 25, 92), name, font=label, fill=INK)
            for shift, tag in ((0, '99th percentile'), (306, 'Longest frame'), (627, 'Frames over 50 ms')):
                d.text((x + shift, 686), tag, font=text, fill=DIM)
            d.text((x, 784), 'Frame time  /  ms', font=fine, fill=INK)
            d.text((x + left + wide, 784), 'Lower is smoother', font=fine, fill=DIM, anchor='ra')
            for tick in (0, 50, cap):
                y = top + tall - round(tick * tall / cap)
                d.text((x + left - 18, y), str(tick), font=mono, fill=DIM, anchor='rm')
                d.line((x + left, y, x + left + wide, y), fill=LINE if tick == 50 else FAINT, width=2)
            chart = base.crop((x + left, top, x + left + wide + 1, top + tall + 1))
            chart_draw = ImageDraw.Draw(chart)
            for when, ms in zip(take.done, take.took, strict=True):
                at = round(wide * when / length)
                chart_draw.line((at, tall, at, tall - round(tall * ms / cap)), width=2, fill=color)
            graphs.append(chart)
        d.line((20, 1019, 1900, 1019), fill=LINE, width=2)
        caption = ('Same control sequence   /   Collision on   /   720p per source   /   60 FPS target' if turns else
                   'Same load order and weather   /   720p per source   /   60 FPS cap   /   Scripted movement')
        d.text((20, 1033), caption, font=fine, fill=DIM)
        note = ('Private 9Ex display on the left   /   Capture cost included' if names == SYSTEM_NAMES
                else 'Recorded game-loop timings include capture cost')
        d.text((1900, 1033), note, font=fine, fill=DIM, anchor='ra')

        def page(moment, phase):
            video = base.copy()
            draw = ImageDraw.Draw(video)
            if turns:
                action = next((leg[3] for leg in turns if moment < leg[0]), 'Stopped')
                draw.text((379, 26), 'TTW   /   ' + action, font=text, fill=INK)
                for x, color, (times, angles) in zip(X, COLORS, headings, strict=True):
                    angle = angles[max(0, bisect_right(times, moment) - 1)]
                    theta = math.radians(angle)
                    cx, cy = x + PANEL[0] - 23, 115
                    draw.text((cx - 35, cy), f'Heading {round(angle) % 360:03d}°',
                              font=mono, fill=color, anchor='rm')
                    draw.ellipse((cx - 19, cy - 19, cx + 19, cy + 19), outline=LINE, width=2)
                    draw.polygon([(cx + r * math.sin(theta + a), cy - r * math.cos(theta + a))
                                  for a, r in ((0., 16), (2.4, 11), (math.pi, 5), (-2.4, 11))], fill=color)
            draw.text((1570, 29), phase, font=mono, fill=INK, anchor='ra')
            draw.text((1900, 29), f'{moment:05.2f} s  /  {length:.2f} s', font=mono, fill=DIM, anchor='ra')
            for x, color, take, graph in zip(X, COLORS, takes, graphs, strict=True):
                frame = take.on_screen(min(moment, take.length))
                video.paste(Image.fromarray(frame), (x, 150))
                visible = take.frames_until(moment)
                if visible:
                    tail, maximum, stalls = stats(take.took[:visible])
                    values = (f'{tail:.1f} ms', f'{maximum:.1f} ms', str(stalls))
                else:
                    values = ('—',) * 3
                for shift, value in zip((0, 306, 627), values, strict=True):
                    draw.text((x + shift, 727), value, font=number, fill=color)
                elapsed = min(wide, int(moment * wide / length))
                video.paste(graph.crop((0, 0, elapsed + 1, tall + 1)), (x + left, top))
                draw.line((x + left + elapsed, top - 2, x + left + elapsed, top + tall + 3), fill=INK, width=2)
            return video.tobytes('raw', 'BGRX')

        out = encoder(FRAME, pending, '-rc', 'vbr', '-cq', '17', '-b:v', '0', '-maxrate', '32M', '-bufsize', '48M')
        try:
            for i in range(math.ceil(length * FPS)):
                out.stdin.write(page(i / FPS, 'REAL TIME'))
            last = page(length, 'FULL RUN')
            for _ in range(FPS * 2):
                out.stdin.write(last)
            for take in takes:
                take.close()
                take.rewind()
            window = min(length, 1.4 + longest / 1000)
            begin = min(length - window, max(0., peak - .65))
            for i in range(math.floor(window * FPS * 4)):
                out.stdin.write(page(begin + i / (4 * FPS), 'REPLAY   0.25x'))
            for _ in range(FPS * 3):
                out.stdin.write(last)
        finally:
            out.stdin.close()
            try:
                if out.wait(90):
                    raise RuntimeError('Video encoder failed')
            except subprocess.TimeoutExpired:
                out.kill()
                out.wait()
                raise
        pending.replace(output)
        for name, take in zip(names, takes, strict=True):
            print(name, 'frames', len(take.took), 'median', round(median(take.took), 2), 'p99, max, over 50', stats(take.took))
    finally:
        for take in takes:
            if take.pipe.poll() is None:
                take.close()
        pending.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    control = parser.add_mutually_exclusive_group(required=True)
    control.add_argument('--reference', type=Path)
    control.add_argument('--no-dxvk', action='store_true', help='use Windows D3D9Ex and no Smooth Land for the control')
    parser.add_argument('--mod', type=Path, default=measure.DEFAULT)
    route = parser.add_mutually_exclusive_group()
    route.add_argument('--ground', action='store_true')
    route.add_argument('--turns', action='store_true', help='use grounded movement, strafing, stops and turns')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    reference = (Path(os.environ['SystemRoot']) / 'SysWOW64/d3d9.dll' if args.no_dxvk
                 else args.reference.resolve(strict=True))
    mod = args.mod.resolve(strict=True)
    expected = [OpenNVGraphics.digest(reference), OpenNVGraphics.digest(mod / OpenNVGraphics.FLAT)]
    if expected[0] == expected[1] or args.output.exists() or args.output.suffix.lower() != '.mp4':
        parser.error('Use two different renderers and a new local MP4 output')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=measure.LOCAL, prefix='opennv-comparison-') as scratch:
        common = [sys.executable, '-B', '-u', measure.HERE / 'measure.py', '--mod', mod, '--rate', '60',
                  '--flights', '1', '--totals', '--record-to', scratch]
        if args.ground:
            common.append('--ground')
        if args.turns:
            common.append('--turns')
        if args.no_dxvk:
            common.append('--system-pair')
        first = ['windows'] if args.no_dxvk else ['reference', '--reference', reference]
        for case in ([*first, '--stock-game'], ['flat']):
            subprocess.run([*common, *case], check=True)
        compose(Path(scratch), args.output, expected)


if __name__ == '__main__':
    main()
