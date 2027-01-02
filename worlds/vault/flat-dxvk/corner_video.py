"""Make a local, silent split-screen comparison of grounded TTW cell crossings."""
import argparse
from bisect import bisect_right
from contextlib import ExitStack
from dataclasses import dataclass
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
from video import COLORS, DIM, FAINT, FPS, FRAME, INK, LINE, PANEL, PAPER, X
import corner_walk as walking
import stream_wire


LEGS = walking.LEGS
CAPTIONS = ('First lap', 'Immediate repeat', 'After save reload')
TITLES = ('Windows D3D9Ex', 'OpenNV DXVK')
EXTRAS = ('No DXVK or Smooth Land', 'With Smooth Land')


@dataclass
class Lap:
    file: Path
    times: list
    samples: list
    result: dict


def verify(row, site, leg, order, signature):
    """Verify the samples independently of the captions or film file names."""
    route, values = row['route'], row['intervals']
    if (route.get('site') != site or route.get('leg') != leg or route.get('course') != signature
            or route.get('reloaded') is not (leg == 'reload') or not route.get('world')
            or not route.get('inputs') or route.get('control') != 'windows' or route.get('size') != [1280, 720]):
        raise ValueError('Unexpected route, settings or reload state')
    samples, result = route['samples'], route['result']
    if (len(samples) + 1 != len(values) or len(values) < 4 or result['cells_seen'] != 4
            or result['changes'] != 4 or result['returned'] is not True
            or result['ground'] < 85 or abs(result['yaw'] - 360) > 15
            or any(result.get(key) != v for key, v in stream_wire.summary(values).items())):
        raise ValueError('Missing movement or inconsistent interval summary')
    tick, cells, events, grid = 0., [], [], {}
    for s, ms in zip(samples, values[:-1], strict=True):
        tick += ms / 1000
        if (len(s) != 7 or not all(math.isfinite(v) for v in s) or abs(s[0]-tick) > .00001
                or not isinstance(s[5], int) or s[5] <= 0):
            raise ValueError('Missing cell or clock disagreement')
        if not cells or cells[-1] != s[5]:
            events.append(tick)
            cells.append(s[5])
        x, y = s[2] - site[0]*walking.CELL, s[3] - site[1]*walking.CELL
        if abs(math.hypot(x, y) - site[2]) > 120:
            raise ValueError('Off course')
        if min(abs(x), abs(y)) > site[2]*.32:
            key = walking.quadrant(s, site)
            if grid.setdefault(s[5], key) != key:
                raise ValueError('Cell maps to multiple quadrants')
    if (len(grid) != 4 or [grid.get(cell) for cell in cells] != walking.cycle(site)
            or result['order'] != cells or order and order != cells or len(result['crossing_s']) != 4
            or any(abs(a-b) > .00006 for a, b in zip(events[1:], result['crossing_s'], strict=True))):
        raise ValueError('Cell order or crossing times disagree')
    return cells


def read(folder, sites, expected):
    signature = walking.signature(sites)
    all_cells, trials, inputs, world = set(), [], None, None
    for index, site in enumerate(sites):
        order, origin = [], None
        for leg in LEGS:
            paths = [folder / f'site{index}-{leg}-{name}.mp4' for name in ('before', 'after')]
            rows = [json.loads(p.with_suffix('.json').read_text()) for p in paths]
            video.validate_clocks(rows)
            pair = []
            for side, (p, r) in enumerate(zip(paths, rows, strict=True)):
                route = r['route']
                order = verify(r, site, leg, order, signature)
                inputs = inputs or route['inputs']
                world = world or route['world']
                if (route.get('smooth') is not bool(side) or route['renderer'] != expected[side]
                        or route['inputs'] != inputs or route['world'] != world):
                    raise ValueError('Unmatched renderers or profiles')
                origin = origin or route['samples'][0]
                first = route['samples'][0]
                if (math.dist(first[2:5], origin[2:5]) > 75
                        or abs(math.remainder(first[1] - origin[1], 360)) > 4):
                    raise ValueError('Different starting positions or headings')
                video.check_clip(p, r)
                pair.append(Lap(p, r['intervals'], route['samples'], route['result']))
            paths_taken = [[s[:5] for s in item.samples] for item in pair]
            print('Same-clock error', index, leg, video.separation(paths_taken, min(sum(l.times) for l in pair)/1000))
            trials.append(pair)
        if all_cells.intersection(order):
            raise ValueError('Locations share a cell')
        all_cells.update(order)
    if not sites or len(all_cells) != len(sites)*4:
        raise ValueError('Missing locations')
    return trials


def summary(trials):
    groups = {}
    for key in (*LEGS, 'all'):
        results = []
        for side in range(2):
            laps = [pair[side] for i, pair in enumerate(trials) if key == 'all' or LEGS[i % len(LEGS)] == key]
            intervals = [v for lap in laps for v in lap.times]
            result = stream_wire.summary(intervals)
            result['metres'] = round(sum(l.result['metres'] for l in laps), 1)
            result['crossings'] = sum(l.result['changes'] for l in laps)
            results.append(result)
        groups[key] = results
    return groups


class Screen:
    def __init__(self, names, sites):
        from PIL import Image, ImageDraw, ImageFont
        self.image, self.draw = Image, ImageDraw
        self.names, self.sites = names, sites
        self.count = len(sites)
        self.large, self.title, self.label, self.tag, self.sub, self.body, self.digit, self.num = [
            ImageFont.truetype(f'C:/Windows/Fonts/{name}.ttf', size) for name, size in (
                ('segoeuib', 58), ('segoeuib', 38), ('seguisb', 29), ('seguisb', 20),
                ('segoeui', 21), ('segoeui', 25), ('consolab', 33), ('consolab', 24))]

    def grid(self, pen, x, site, path, index, events, side):
        colour, half, y = COLORS[side], 94, 804
        x += 96
        factor = half / (site[2]+110.)
        current = min(4, events)
        for i, (cx, cy) in enumerate(walking.cycle(site)[:4]):
            a, b = x + (cx-1)*half, y - cy*half
            fill = (tuple(round(v*.45) for v in colour) if i == current % 4 else
                    tuple(round(v*.19) for v in colour) if i <= current else FAINT)
            pen.rectangle((a+1, b+1, a+half-2, b+half-2), fill)
        trace = [(x + (s[2]-site[0]*4096)*factor, y - (s[3]-site[1]*4096)*factor) for s in path[:index+1]]
        if len(trace) > 1:
            pen.line(trace, fill=colour, width=4)
        a, b = trace[-1]
        yaw = math.radians(path[index][1])
        pen.polygon([(a + r*math.sin(yaw+d), b - r*math.cos(yaw+d))
                     for d, r in ((0, 14), (2.4, 11), (math.pi, 5), (-2.4, 11))], fill=INK, outline=PAPER, width=2)
        cx, cy = walking.cycle(site)[current]
        pen.text((x, y+half+25), f'Cell {site[0]+cx-1}, {site[1]+cy-1}', font=self.num, anchor='mm', fill=INK)

    def frame(self, pair, takes, number, t, length, axis):
        index, leg = divmod(number, len(LEGS))
        location = self.names[index] or f'Mojave grid {self.sites[index][0]}, {self.sites[index][1]}'
        card = self.image.new('RGB', FRAME, PAPER)
        pen = self.draw.Draw(card)
        pen.text((22, 11), f'TTW    /    LOCATION  {index+1:02}   OF   {self.count:02}', fill=DIM, font=self.tag)
        pen.text((19, 36), location, fill=INK, font=self.title)
        for i, start in enumerate((976, 1215, 1534)):
            end = (1197, 1515, 1899)[i]
            pen.line((start, 27, end, 27), fill=INK if i == leg else LINE, width=4)
            pen.text((start, 38), f'{i+1}   {CAPTIONS[i]}', fill=INK if i == leg else DIM, font=self.label)
        for side, (lap, take, left, colour) in enumerate(zip(pair, takes, X, COLORS, strict=True)):
            pen.rectangle((left, 101, left+5, 134), fill=colour)
            pen.text((left+20, 96), TITLES[side], fill=colour, font=self.label)
            pen.text((left+PANEL[0], 101), EXTRAS[side], fill=DIM, anchor='ra', font=self.body)
            clock = min(take.length, t)
            card.paste(self.image.fromarray(take.on_screen(clock)), (left, 151))
            at = max(0, bisect_right(lap.samples, clock, key=lambda s: s[0])-1)
            events = bisect_right(lap.result['crossing_s'], clock)
            self.grid(pen, left, self.sites[index], lap.samples, at, events, side)
            start, end = left+236, left+PANEL[0]
            visited = index*4 + (4 if leg else min(4, events+1))
            n = take.frames_until(clock)
            p99, peak, _ = video.stats(lap.times[:n]) if n else (0., 0., 0)
            for offset, label, value in (
                    (0, 'Cells visited', f'{visited}/{4*self.count}'),
                    (180, 'Crossings', f'{number*4+events}/{12*self.count}'),
                    (355, 'Lap p99', f'{p99:.1f} ms' if n else '—'),
                    (530, 'Longest', f'{peak:.1f} ms' if n else '—')):
                pen.text((start+offset, 697), label, fill=DIM, font=self.sub)
                pen.text((start+offset-2, 727), value, fill=colour, font=self.digit)
            width = end-start
            def xpos(s):
                return start + int(width * s/length)
            def ypos(ms):
                return 919 - int(124*ms/axis)
            for ms in (0, 16.67, 33.33, 50):
                pen.line((start, ypos(ms), end, ypos(ms)), fill=LINE if ms else DIM)
            for j, sec in enumerate(lap.result['crossing_s']):
                x = xpos(sec)
                if sec <= clock:
                    pen.line((x, 788, x, 918), fill=DIM, width=1)
                    pen.text((x, 935), f'{j+1}', anchor='mm', fill=INK, font=self.tag)
            pts = [(xpos(sec), ypos(ms)) for sec, ms in zip(take.done[:n], lap.times[:n], strict=True)]
            if len(pts) > 1:
                pen.line(pts, fill=colour, width=3, joint='curve')
            pen.line((xpos(clock), 788, xpos(clock), 919), fill=INK, width=2)
        pen.line((20, 965, 1900, 965), fill=LINE, width=2)
        pen.text((20, 979), 'Frame time in ms    /    Lines at 16.7, 33.3 and 50    /    Numbers mark cell changes',
                 fill=INK, font=self.body)
        pen.text((20, 1023), 'First person with collision   •   Diagnostic travel and loads between runs omitted   •   720p captures at 60 Hz',
                 fill=DIM, font=self.sub)
        pen.text((1900, 987), f'{min(t,length):05.2f} / {length:05.2f} s', fill=INK, anchor='ra', font=self.digit)
        pen.text((1900, 1025), 'Lap complete' if t >= length else 'Real time', fill=DIM, anchor='ra', font=self.sub)
        return card.tobytes('raw', 'BGRX')

    def card(self, totals, *, intro):
        card = self.image.new('RGB', FRAME, PAPER)
        pen = self.draw.Draw(card)
        pen.text((100, 64), 'TALE OF TWO WASTELANDS     /     FLAT PC     /     MOJAVE', fill=DIM, font=self.body)
        pen.text((96, 116), 'Four cells in one turn' if intro else 'Frame times across all locations',
                 fill=INK, font=self.large)
        caption = (f'{self.count} locations     /     {self.count*4} different cells     /     {self.count*12} crossings per renderer')
        pen.text((100, 216), caption, fill=INK, font=self.title)
        for i, colour in enumerate(COLORS):
            x = 100 + i*880
            pen.line((x, 322, x+812, 322), fill=colour, width=5)
            pen.text((x, 342), TITLES[i], fill=colour, font=self.title)
            pen.text((x, 409), EXTRAS[i], fill=DIM, font=self.label)
        if intro:
            for i, (heading, line) in enumerate(zip(CAPTIONS, (
                    'Arrive by console travel, then run to the start using game controls.',
                    'Run the circle again in the same session, with collision still on.',
                    'Restore a verified save and cosave. The system caches may still be warm.'), strict=True)):
                y = 546 + 106*i
                pen.text((100, y), f'0{i+1}', fill=DIM, font=self.digit)
                pen.text((190, y-3), heading, fill=INK, font=self.label)
                pen.text((590, y+1), line, fill=DIM, font=self.body)
        else:
            for side, colour in enumerate(COLORS):
                x = 100 + side*880
                for j, label in enumerate(('Lap', 'p99', 'Longest', 'Over 50 ms')):
                    pen.text((x + (0, 454, 630, 812)[j], 496), label,
                             anchor='ra' if j else 'la', fill=DIM, font=self.body)
                for j, (key, label) in enumerate(zip((*LEGS, 'all'), (*CAPTIONS, 'All laps'), strict=True)):
                    y = 556 + j*82
                    r = totals[key][side]
                    pen.line((x, y-15, x+812, y-15), fill=LINE)
                    pen.text((x, y), label, font=self.label, fill=colour if j == 3 else INK)
                    for dx, value in ((454, f"{r['p99']:.2f}"), (630, f"{r['worst']:.2f}"), (812, str(r['over50']))):
                        pen.text((x+dx, y+6), value, anchor='ra', font=self.digit, fill=colour if j == 3 else INK)
        pen.line((100, 891, 1792, 891), fill=LINE)
        pen.text((100, 919), 'Same TTW content and weather   •   Private display   •   Windows uses a D3D9Ex display shim',
                 fill=INK, font=self.body)
        pen.text((100, 970), 'Game-loop intervals in milliseconds, including capture cost. Lower is better. Travel and loading are excluded.',
                 fill=DIM, font=self.body)
        return card.tobytes('raw', 'BGRX')


def compose(folder, output, sites, names, expected):
    trials = read(folder, sites, expected)
    totals = summary(trials)
    print('Film metrics', json.dumps(totals, separators=(',', ':')), flush=True)
    screen = Screen(names, sites)
    pending = folder / 'movie.mp4'
    axis = max(52, math.ceil(max(v for pair in trials for lap in pair for v in lap.times)))
    out = video.encoder(FRAME, pending, '-rc', 'vbr', '-cq', '17', '-b:v', '14M', '-maxrate', '19M', '-bufsize', '19M')

    def hold(picture, frames):
        for _ in range(frames):
            out.stdin.write(picture)

    try:
        hold(screen.card(totals, intro=True), FPS*6)
        for number, pair in enumerate(trials):
            with ExitStack() as scope:
                takes = []
                for lap in pair:
                    take = video.Take(lap.file, '', panel=PANEL)
                    scope.callback(take.close)
                    takes.append(take)
                length = max(take.length for take in takes)
                for i in range(math.ceil(length*FPS)):
                    out.stdin.write(screen.frame(pair, takes, number, i/FPS, length, axis))
                hold(screen.frame(pair, takes, number, length, length, axis), FPS//2)
            print('Composed lap', number+1, '/', len(trials), flush=True)
        hold(screen.card(totals, intro=False), FPS*8)
    finally:
        try:
            out.stdin.close()
            if out.wait(90):
                raise RuntimeError('Encoder failure')
        finally:
            if out.poll() is None:
                out.kill()
                out.wait()
    subprocess.run(['ffmpeg', '-v', 'error', '-xerror', '-i', pending, '-f', 'null', '-'], check=True, **video.QUIET)
    pending.rename(output)


def capture(mod, folder, sites):
    if (not (measure.LOCAL / 'bench/lane.running/pid').is_file() or folder.parent != measure.LOCAL
            or not folder.name.startswith('opennv-comparison-') or any(folder.iterdir())):
        raise RuntimeError('Use the private queue and an empty temporary folder')
    common = ['--system-pair', '--mod', str(mod), '--rate', '60', '--flights', '1', '--totals', '--record-to', str(folder)]
    for site in sites:
        common += ['--corner', *map(str, site)]
    for case in (['windows', '--stock-game'], ['flat']):
        command, environment, _ = measure.trial(measure.arguments([*case, *common]))
        measure.preflight(environment)
        print('Starting', case[0], 'after preflight', flush=True)
        subprocess.run(command, env=environment, check=True)
        if sum(f.stat().st_size for f in folder.iterdir()) > 460 << 20:
            raise ValueError('Comparison exceeds its scratch budget')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mod', type=Path, default=measure.DEFAULT)
    parser.add_argument('--corner', nargs=6, type=int, action='append', required=True,
                        metavar=('X', 'Y', 'RADIUS', 'EAST', 'NORTH', 'DIRECTION'))
    parser.add_argument('--near', action='append', help='optional location captions, in route order')
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--output', type=Path)
    group.add_argument('--capture-to', type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    sites, mod = args.corner, args.mod.resolve(strict=True)
    if (len(sites) > 4 or any(s[2] > 540 for s in sites)
            or args.near and (len(args.near) != len(sites) or any(len(n) > 36 for n in args.near))):
        parser.error('Use one to four short loops, radii up to 540, with one short name each or none')
    if args.capture_to:
        capture(mod, args.capture_to.resolve(strict=True), sites)
        return
    system = Path(os.environ['SystemRoot']) / 'SysWOW64/d3d9.dll'
    expected = [OpenNVGraphics.digest(system), OpenNVGraphics.digest(mod / OpenNVGraphics.FLAT)]
    output = args.output.resolve()
    if (expected[0] == expected[1] or output.exists() or output.suffix.lower() != '.mp4'
            or not output.is_relative_to(measure.LOCAL)):
        parser.error('Use different renderers and a fresh private local MP4 name')
    output.parent.mkdir(parents=True, exist_ok=True)
    names = ['Near ' + n for n in args.near] if args.near else [None]*len(sites)
    with tempfile.TemporaryDirectory(dir=measure.LOCAL, prefix='opennv-comparison-') as scratch:
        cmd = [Path(os.environ['ProgramFiles']) / 'Git/bin/bash.exe', measure.LANE.as_posix(), '18', '17',
               Path(sys.executable).as_posix(), '-B', '-u', Path(__file__).resolve().as_posix(),
               '--capture-to', Path(scratch).as_posix(), '--mod', mod.as_posix()]
        for site in sites:
            cmd += ['--corner', *map(str, site)]
        subprocess.run(cmd, cwd=measure.HERE.parents[2], check=True)
        compose(Path(scratch), output, sites, names, expected)


if __name__ == '__main__':
    main()
