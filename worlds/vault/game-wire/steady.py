"""Does the traced shade stay put while the camera turns? Lays the next picture back over the last one and measures what is left.

Turning on the spot moves every pixel by a known rule, near or far, so whatever still differs is shimmer, a sampling step
or something that really moved. The lens is not guessed: the one that fits the pictures best is used."""
import math

import numpy as np


def turn(size, focal, yaw, pitch=0.):
    """Where a pixel of the later picture comes from in the earlier one, for a camera turned right by yaw degrees and looking down by pitch."""
    width, height = size
    lens = np.array([[focal, 0, width / 2], [0, focal, height / 2], [0, 0, 1.]])
    a, b = math.radians(yaw), math.radians(pitch)
    tilt = np.array([[1, 0, 0], [0, math.cos(b), -math.sin(b)], [0, math.sin(b), math.cos(b)]])
    spin = np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])
    return lens @ tilt @ spin @ tilt.T @ np.linalg.inv(lens)


def difference(before, after, focal, yaw, pitch=0.):
    """Per pixel, in steps of 255, over the middle that both pictures show."""
    import cv2
    height, width = before.shape[:2]
    back = cv2.warpPerspective(after, turn((width, height), focal, yaw, pitch), (width, height), flags=cv2.INTER_LINEAR)
    edge = int(abs(math.tan(math.radians(yaw))) * focal * 1.5) + height // 16
    return np.abs(back.astype(np.int16) - before)[edge:-edge, edge:-edge].max(axis=2)


def lens(before, after, yaw, pitch=0.):
    import cv2
    width = before.shape[1]
    small = [cv2.resize(p, None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA) for p in (before, after)]
    tried = {f: float(difference(*small, f * width / 4, yaw, pitch).mean()) for f in np.arange(.35, 1.4, .01)}
    return min(tried, key=tried.get) * width


def report(pictures, yaw, focal, pitch=0.):
    """The share of pixels that changed by more than a visible step between two neighbours, the worst pair of the turn."""
    rows = [difference(a, b, focal, yaw, pitch) for a, b in zip(pictures, pictures[1:])]
    return dict(mean=round(max(float(r.mean()) for r in rows), 3),
                over8_pct=round(max(float((r > 8).mean()) for r in rows) * 100, 3),
                over32_pct=round(max(float((r > 32).mean()) for r in rows) * 100, 3))
