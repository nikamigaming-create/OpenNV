"""Inventory local game reels without exporting frames, sound or game data.

A complete decode plus quarter-second, low-resolution luma probes can find
interruptions for review. Fades, stills, title cards and loading screens are
ordinary reasons for such intervals. No score implies a finished world.
"""
import argparse
import json
from pathlib import Path
import subprocess

import numpy as np


RATE = 4
WIDTH, HEIGHT = 160, 90


def runs(mask, seconds):
    cuts = np.flatnonzero(np.diff(np.r_[False, mask, False].astype('i1')))
    return [[a / RATE, b / RATE] for a, b in cuts.reshape(-1, 2) if b - a >= RATE * seconds]


def inspect(path):
    info = json.loads(subprocess.check_output(
        ['ffprobe', '-v', 'error', '-show_entries',
         'stream=codec_type,width,height,codec_name,duration,avg_frame_rate:format=duration',
         '-of', 'json', str(path)], timeout=20))
    video = next(v for v in info['streams'] if v['codec_type'] == 'video')
    duration = float(video.get('duration') or info['format']['duration'])
    if not 0 < duration < 3600:
        raise ValueError('Clip outside one-hour inspection limit')
    # Disable audio here, even for clips with a soundtrack.
    options = ['ffmpeg', '-nostdin', '-v', 'error', '-xerror', '-threads', '3', '-i', str(path),
               '-map', '0:v:0', '-an', '-sn', '-dn', '-filter_threads', '1', '-vf',
               f'fps={RATE},scale={WIDTH}:{HEIGHT}:flags=area,format=gray',
               '-frames:v', str(round(duration * RATE) + RATE),
               '-pix_fmt', 'gray', '-f', 'rawvideo', 'pipe:1']
    black, hold, cuts = [], [], []
    prev = None
    with subprocess.Popen(options, stdout=subprocess.PIPE) as reader:
        while True:
            raw = reader.stdout.read(WIDTH * HEIGHT)
            if not raw:
                break
            if len(raw) != WIDTH * HEIGHT:
                raise ValueError('Incomplete luma sample')
            frame = np.frombuffer(raw, 'u1').astype('i2')
            black.append(bool(np.count_nonzero(frame > 13) <= len(frame) * .01))
            diff = np.abs(frame - prev).mean() if prev is not None else None
            hold.append(diff is not None and diff < .45)
            if diff is not None and diff > 35:
                cuts.append((round(float(diff), 1), (len(hold)-1) / RATE))
            prev = frame
        if reader.wait(10) or abs(len(black) / RATE - duration) > .6:
            raise ValueError(f'Only {len(black)} samples for {duration:.2f} seconds')
    return dict(seconds=round(duration, 3), size=[video['width'], video['height']],
                fps=video['avg_frame_rate'], codec=video['codec_name'], samples=len(black),
                dark=runs(black, .5), still=runs(hold, 1.25),
                cuts=[time for score, time in sorted(cuts, reverse=True)[:12]])


def scan(root, to):
    # One file at a time, exceptions reported with the corresponding path.
    if to.suffix != '.json':
        raise ValueError('Expected a JSON output')
    old = json.loads(to.read_text('utf8')) if to.exists() else {}
    clips = sorted(root.rglob('*.mp4'), key=lambda f: ('asterisk' not in f.parts, f.as_posix()))
    out = {}
    for path in clips:
        key = path.relative_to(root).as_posix()
        if path.name.startswith('driver-lens') or path.is_symlink():
            continue
        try:
            mark = [path.stat().st_size, path.stat().st_mtime_ns]
            if old.get(key, {}).get('source') == mark and 'error' not in old[key]:
                out[key] = old[key]
                continue
            measured = inspect(path)
            if mark != [path.stat().st_size, path.stat().st_mtime_ns]:
                raise ValueError('Source changed during scan')
            out[key] = dict(measured, source=mark)
            print(len(out), key, measured['seconds'], len(measured['dark']), len(measured['still']), flush=True)
        except (OSError, StopIteration, ValueError, subprocess.SubprocessError) as exc:
            out[key] = dict(error=str(exc))
            print('REVIEW', key, str(exc), flush=True)
        to.write_text(json.dumps(out, ensure_ascii=False), encoding='utf8')
    to.write_text(json.dumps(out, ensure_ascii=False), encoding='utf8')
    if not out or any('error' in entry for entry in out.values()):
        raise SystemExit('Incomplete reel survey')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('report', type=Path)
    args = parser.parse_args()
    scan(args.root, args.report)
