"""Look for long, broken, one-pixel ridges across smooth reflections.

Report the candidate and its support, never a pass for the whole image.
Use the same line on repeated stationary views. Ship silhouettes, wires,
buoys, sun glitter and the actual horizon require visual inspection.
"""
import argparse
from pathlib import Path

import cv2
import numpy as np


def ridges(luma, *, smooth_only=True):
    if luma.ndim != 2 or min(luma.shape) < 8:
        raise ValueError("Expected a luma plane")
    y = luma.astype(np.float32)
    # Sample one pixel to either side of the ridge, parallel to image Y.
    # Reject sharp monotonic steps and high-contrast edges crossing the line.
    mid = y[1:-1]
    response = mid - (y[:-2] + y[2:]) * .5
    if smooth_only:
        response *= np.abs(y[:-2] - y[2:]) <= 5
    return np.pad(response, ((1, 1), (0, 0)))


def support(residual, slope, intercept, left, right, threshold=6, sign=1):
    """Count supporting columns, allowing one pixel for subpixel phase."""
    if not (residual.ndim == 2 and 0 <= left < right <= residual.shape[1]
            and sign in (-1, 1) and threshold > 0 and np.isfinite([slope, intercept, threshold]).all()):
        raise ValueError("Invalid line sample")
    x = np.arange(left, right)
    centers = np.rint(intercept + slope * x).astype(int)
    if centers.min() < 2 or centers.max() >= len(residual) - 2:
        raise ValueError("Line leaves sample")
    ys = centers + np.array([[-1], [0], [1]])
    values = (sign * residual[ys, x]).max(axis=0)
    marked = values >= threshold
    return dict(columns=len(x), hits=int(marked.sum()), peak=float(values.max()),
                occupied=sum(int(part.any()) for part in np.array_split(marked, 12)))


def candidates(luma):
    """Rank sparse lines in fairly level views. Ignore the outer HUD bands."""
    h, w = luma.shape
    residual = ridges(luma)
    found = []
    for sign in (1, -1):
        mask = (sign * residual >= 6).astype(np.uint8)
        mask[:h // 5] = mask[-h // 8:] = 0
        lines = cv2.HoughLines(mask, 1, np.pi / 1800, max(30, w // 38),
                              min_theta=1.2, max_theta=1.95)
        for rho, theta in (() if lines is None else lines[:80, 0]):
            m, b = map(float, (-1 / np.tan(theta), rho / np.sin(theta)))
            if min(b, b + m * w) < 2 or max(b, b + m * w) >= h - 2:
                continue
            if any(abs(b - c['b']) < 4 and abs(m - c['m']) * w < 8 for c in found):
                continue
            score = support(residual, m, b, 0, w, sign=sign)
            if score['occupied'] >= 5:
                found.append(dict(m=m, b=b, sign=sign, **score))
    return sorted(found, key=lambda c: c['hits'], reverse=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--pattern', default='diagnostic-coastgrid-*.png')
    parser.add_argument('--line', type=float, nargs=2, metavar=('SLOPE', 'INTERCEPT'),
                        help='Repeat a known line in full-resolution pixels and include sharp transitions')
    parser.add_argument('--columns', type=int, nargs=2, metavar=('LEFT', 'END'),
                        help='Half-open column range for --line, e.g. 411 1149')
    args = parser.parse_args()
    if args.columns and not args.line:
        parser.error('--columns requires --line')
    files = sorted(args.folder.glob(args.pattern))
    if not files:
        parser.error('No matching frames')
    for path in files:
        plane = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
        if plane is None:
            raise ValueError(f'Unreadable image {path}')
        if args.line:
            residual = ridges(plane, smooth_only=False)
            bounds = args.columns or (0, plane.shape[1])
            for sign in (1, -1):
                result = support(residual, *args.line, *bounds, sign=sign)
                print(path.stem, 'bright' if sign == 1 else 'dark',
                      '{hits}/{columns} columns, peak {peak:.1f}, {occupied} of 12 sectors'.format(**result))
            continue
        for item in candidates(plane)[:4]:
            print(path.stem, '{sign:+} {m:.4f} x + {b:.1f}   {hits} of {columns} columns, '
                             '{occupied} of 12 sectors'.format(**item))
