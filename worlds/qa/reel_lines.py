"""Screen local motion reels for the broken waterline seen from above.

Use source-size luma samples, without blur, downscaling or sharpening.
A line on a building, boat or shoreline can outrank a surface join.
The output is an index to inspect in the original clip, never an assurance
that a stretch of water is free of defects.
"""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np

from .waterline import candidates, ridges, support


def isolated(plane):
    lines = candidates(plane)
    if not lines:
        return []
    raw = ridges(plane)
    h, w = plane.shape
    selected = []
    for item in lines[:20]:
        m, b = item['m'], item['b']
        # The sea is locally smooth. Suppress textures where a parallel
        # line anywhere in the same band would generate a similar count.
        if min(b, b + m * w) < 20 or max(b, b + m * w) >= h - 20:
            continue
        nearby = [support(raw, m, b + dy, 0, w, sign=item['sign'])['hits']
                  for dy in (-13, -7, 7, 13)]
        background = np.median(nearby)
        if (item['hits'] - background < w * .045 or item['hits'] < 3 * background
                or item['occupied'] < 6):
            continue
        selected.append(dict(item, background=float(background)))
    return selected


def sample(path, rate):
    before = path.stat()
    video = cv2.VideoCapture(str(path))
    try:
        fps = video.get(cv2.CAP_PROP_FPS)
        expected = int(video.get(cv2.CAP_PROP_FRAME_COUNT))
        if not video.isOpened() or not 1 <= rate <= fps <= 240 or not 0 < expected <= fps * 1800:
            raise ValueError(f'Unsupported clip {path.name}')
        hits, scans = [], 0
        for index in range(expected):
            if not video.grab():
                raise ValueError(f'Clip ended at {index}/{expected}')
            if index != round(scans * fps / rate):
                continue
            ok, frame = video.retrieve()
            if not ok:
                raise ValueError(f'Decode failed at {index}')
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            scans += 1
            for line in isolated(gray)[:2]:
                hits.append(dict(frame=index, time=round(index / fps, 3), **line))
        if video.grab():
            raise ValueError('Frame count differs from container')
        after = path.stat()
        mark = [before.st_size, before.st_mtime_ns]
        if mark != [after.st_size, after.st_mtime_ns]:
            raise ValueError(f'Clip changed during scan {path.name}')
        return dict(clip=path.name, source=mark, frames=expected, fps=fps, rate=rate,
                    samples=scans, size=list(gray.shape[::-1]), candidates=hits)
    finally:
        video.release()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report', type=Path)
    parser.add_argument('clips', type=Path, nargs='+')
    parser.add_argument('--rate', type=int, default=4)
    args = parser.parse_args()
    if args.report.suffix != '.json':
        parser.error('Expected a JSON destination')
    cv2.setNumThreads(2)
    out = []
    for clip in args.clips:
        row = sample(clip, args.rate)
        print(clip.name, row['samples'], 'samples,', len(row['candidates']), 'line candidates', flush=True)
        out.append(row)
    args.report.write_text(json.dumps(out, separators=(',', ':')), encoding='utf8')
