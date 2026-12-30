"""Measure short-lived contrast reversals on tracked scene features.

A grid over screen space, not a claim about world position or rendering cause.
Use unmodified native captures. No frame, crop or derived image is saved. A
sum of many untrackable samples is not a pass. Noise, swaying plants, specular
reflections, illumination changes and video compression can all contribute.
"""
from dataclasses import dataclass
from pathlib import Path
import argparse
import json

import cv2
import numpy as np


@dataclass(frozen=True)
class Layout:
    cols: int = 12
    rows: int = 8
    step: int = 16

    def probes(self, size):
        h, w = size
        if self.step < 1 or self.cols > w or self.rows > h or min(self.cols, self.rows) < 1:
            raise ValueError('Invalid grid')
        y, x = np.mgrid[self.step//2:h:self.step, self.step//2:w:self.step]
        cell = x * self.cols // w + (y * self.rows // h) * self.cols
        return np.column_stack((x.ravel(), y.ravel())).astype('f4'), cell.ravel()

    def histogram(self, bins, keep):
        return np.bincount(bins[keep], minlength=self.cols * self.rows)


def track(source, target, probes):
    # Let a 21-pixel neighbourhood determine the local motion. A single
    # V-shaped flash must not move a feature to a new cell to hide itself.
    config = dict(winSize=(21, 21), maxLevel=3,
                  criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 15, .025))
    there, found, _ = cv2.calcOpticalFlowPyrLK(source, target, probes, None, **config)
    back, known, _ = cv2.calcOpticalFlowPyrLK(target, source, there, None, **config)
    h, w = target.shape
    inside = ((there > 3) & (there < (w-4, h-4))).all(axis=1)
    keep = found[:, 0].astype(bool) & known[:, 0].astype(bool) & inside
    keep &= np.square(probes - back).sum(axis=1) < .75 ** 2
    return there, keep


def reversals(before, middle, after):
    # A-B-A dark/light flashes. Moving steadily from shadow to light is not
    # a reversal. Use signed values, including the 0 and 255 endpoints.
    centre = np.asarray(middle, 'f4')
    a, b = centre - before, centre - after
    return np.where(a * b > 0, np.minimum(np.abs(a), np.abs(b)), 0.)


def sample(frame, xy):
    return cv2.remap(frame, xy.reshape(-1, 1, 2), None, cv2.INTER_LINEAR)[:, 0]


class Motion:
    def __init__(self, size, grid=Layout()):
        self.size, self.grid = size, grid
        self.xy, self.bins = grid.probes(size)
        self.total = grid.histogram(self.bins, np.ones(len(self.xy), bool))

    def triple(self, a, b, c):
        if any(frame.shape != self.size or frame.dtype != np.uint8 for frame in (a, b, c)):
            raise ValueError('Expected three frames of the same size in 8-bit luma')
        if np.array_equal(a, b) or np.array_equal(b, c):
            return None  # a repeated video frame gives no evidence
        # Track contrast relative to the neighbourhood. A glint or a
        # whole patch lighting up can otherwise drop its own tracks.
        # Measure the reversal itself on the untouched luma below.
        def features(v):
            return cv2.addWeighted(v, 1., cv2.GaussianBlur(v, (21, 21), 4.), -1., 128.)
        centre = features(b)
        p, left = track(centre, features(a), self.xy)
        q, right = track(centre, features(c), self.xy)
        # Reject conflicting directions at depth discontinuities. Permit
        # acceleration and some uneven cadence between frames.
        d, e = self.xy - p, q - self.xy
        steady = np.linalg.norm(d-e, axis=1) < 1.5 + .48 * np.linalg.norm(d+e, axis=1)
        good = left & right & steady
        # A common footprint at corresponding coordinates in each frame.
        # Also report an unfiltered sensor for very fine aliasing.
        raw = reversals(sample(a, p), sample(b, self.xy), sample(c, q))
        blurred = [cv2.GaussianBlur(v, (5, 5), .90) for v in (a, b, c)]
        low = reversals(*(sample(v, pts) for v, pts in zip(blurred, (p, self.xy, q))))
        moving = good & (np.square(d+e).sum(axis=1) > 1.)
        return np.stack([self.total, *(self.grid.histogram(self.bins, mask) for mask in
                         (good, moving, moving & (raw > 12), moving & (low > 10),
                          moving & (raw > 24), good & ~moving & (raw > 12)))])


FIELDS = ('sampled', 'tracked', 'moving', 'reversal12', 'broad10', 'reversal24', 'still12')


def grid_video(path, *, grid=Layout(), stride=3, duration=180):
    """Bound the decode and keep only per-second counts at each screen tile."""
    if stride < 1 or not 0 < duration <= 1800:
        raise ValueError('Invalid analysis limit')
    path = Path(path)
    origin = path.stat()
    cap = cv2.VideoCapture(str(path))
    try:
        fps = cap.get(cv2.CAP_PROP_FPS)
        if not cap.isOpened() or not 1 <= fps <= 240:
            raise ValueError(f'Cannot read frame rate for {path}')
        limit = int(duration * fps)
        report, dropped, triples, frames = {}, 0, 0, 0
        a = b = None
        for index in range(limit):
            ok, frame = cap.read()
            if not ok:
                break
            frames += 1
            c = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            if a is None and b is None:
                analysis = Motion(c.shape, grid)
            if a is not None and (index-2) % stride == 0:
                hits = analysis.triple(a, b, c)
                if hits is None:
                    dropped += 1
                else:
                    sec = int((index-1) / fps)
                    if sec not in report:
                        report[sec] = np.zeros_like(hits)
                    report[sec] += hits
                    triples += 1
            a, b = b, c
        if not report:
            raise ValueError('No moving or distinct triples in this clip')
        expected = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if expected > 0 and frames < min(limit, expected):
            raise ValueError(f'Video ended early at {frames} of {expected} frames')
        final = path.stat()
        signature = [origin.st_size, origin.st_mtime_ns]
        if signature != [final.st_size, final.st_mtime_ns]:
            raise ValueError(f'Clip changed during measurement: {path.name}')
        return dict(clip=path.name, source=signature, fps=fps, frames=frames, size=analysis.size[::-1],
                    cols=grid.cols, rows=grid.rows, step=grid.step, stride=stride, triples=triples,
                    repeats=dropped, fields=FIELDS, seconds={s: n.tolist() for s, n in report.items()})
    finally:
        cap.release()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('clip', type=Path)
    parser.add_argument('report', type=Path)
    parser.add_argument('--stride', type=int, default=3)
    parser.add_argument('--seconds', type=float, default=180)
    args = parser.parse_args()
    if args.report.suffix.lower() != '.json':
        parser.error('Expected a JSON destination')
    cv2.setNumThreads(4)
    measured = grid_video(args.clip, stride=args.stride, duration=args.seconds)
    args.report.write_text(json.dumps(measured, separators=(',', ':')), encoding='utf8')
    print(measured['clip'], measured['triples'], 'triples,', measured['repeats'], 'repeat triples')
