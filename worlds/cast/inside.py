"""What lies inside a head: eyes, teeth, gums and tongue, sorted out of the sculpt's loose things and painted."""
from dataclasses import replace

import numpy as np

from .chart import Chart, dots, hollows, noise
from .expressions import rolling
from .piece import joined, smooth

EYE_SIDE, MOUTH_SIDE = 512, 1024
IRIS, PUPIL = .0060, .0023                      # metres from the middle


def middle(piece):
    return (piece.points.min(0) + piece.points.max(0)) / 2


def sorted_out(things):
    """The loose things by name: ``left`` and ``right`` eye, ``upper`` and ``lower`` teeth, ``gums`` and ``tongue``."""
    sizes = [np.ptp(t.points, 0) for t in things]
    eyes = sorted((t for t in things if middle(t)[2] > 1.685), key=lambda t: middle(t)[0])
    flesh = sorted((t for t, s in zip(things, sizes) if middle(t)[2] < 1.685 and s[0] > .02), key=lambda t: np.ptp(t.points[:, 0]))
    line = np.mean([middle(t)[2] for t in flesh[1:]])
    teeth = [t for t, s in zip(things, sizes) if middle(t)[2] < 1.685 and s[0] < .02]
    return {'left': eyes[0], 'right': eyes[1], 'tongue': flesh[0], 'gums': joined(flesh[1:]),
            'upper': joined([t for t in teeth if middle(t)[2] > line]), 'lower': joined([t for t in teeth if middle(t)[2] < line])}


def eyeball(eye):
    """An eye whose picture is laid on it from the front."""
    at, half = middle(eye), np.ptp(eye.points[:, 0]) / 2
    around = eye.points - at
    ahead = np.maximum(around[:, 1], 0) / half
    flat = around[:, [0, 2]] / half * (1 - .12 * ahead)[:, None]
    return replace(rolling(eye, at), uv=.5 + flat * .49), half


def eye_picture(half, colour, seed):
    """White, veins, iris and pupil, with the shade of the lid from above."""
    side = np.arange(EYE_SIDE)
    x, y = np.meshgrid((side + .5) / EYE_SIDE - .5, .5 - (side + .5) / EYE_SIDE)
    x, y = x / .49 * half, y / .49 * half
    far, turn = np.hypot(x, y).ravel(), np.arctan2(y, x).ravel()
    flat = np.c_[x.ravel(), y.ravel(), np.zeros(x.size)]
    white = np.tile([.74, .70, .64], (x.size, 1)) * (1 + .03 * noise(flat, .003, seed))[:, None]
    bent = flat + np.c_[noise(flat, .0014, seed + 1), noise(flat, .0014, seed + 2), 0 * far] * .0008
    veins = smooth(1 - np.abs(noise(np.c_[turn * .9, far * 60, 0 * far] + bent * 90, .5, seed + 3)) / .07) * smooth((far - .0062) / .003)
    white += (np.array([.56, .16, .13]) - white) * (.55 * veins)[:, None]
    white += (np.array([.62, .36, .30]) - white) * (.7 * smooth((far - .0085) / .003))[:, None]
    ray = noise(np.c_[np.cos(turn) * 9, np.sin(turn) * 9, far * 260], 1, seed + 4) * .5 + noise(np.c_[np.cos(turn) * 22, np.sin(turn) * 22, far * 90], 1, seed + 5) * .5
    iris = np.asarray(colour) * (1 + .55 * ray)[:, None]
    iris += (np.array([.50, .40, .24]) - iris) * (.45 * np.exp(-((far - .0029) / .0009) ** 2))[:, None]
    iris *= (1 - .75 * smooth((far - IRIS * .82) / (IRIS * .18)))[:, None]
    out = white + (iris - white) * smooth((IRIS * 1.05 - far) / .0005)[:, None]
    out *= (1 - .97 * smooth((PUPIL - far) / .0003))[:, None]
    lid = 1 - .55 * smooth((y.ravel() - .0015) / .0045)
    return np.clip(out * lid[:, None], 0, 1).reshape(EYE_SIDE, EYE_SIDE, 3)


def level(shape):
    """Bumps of a surface without any, a little wet."""
    return np.dstack([np.full((*shape[:2], 2), .5), np.ones(shape[:2]), np.full(shape[:2], .35)])


def flesh_picture(piece, colour, wet, seed):
    chart = Chart(piece.shaded(), MOUTH_SIDE)
    grain = noise(chart.place, .0018, seed) * .5 + noise(chart.place, .005, seed + 1) * .5
    back = smooth((.118 - chart.place[:, 1]) / .045)
    painted = np.asarray(colour) * ((1 + .22 * grain) * (1 - .72 * back))[:, None]
    bumps = chart.bumps(grain * .00012)
    return np.clip(chart.picture(painted), 0, 1), np.dstack([bumps, np.full((MOUTH_SIDE,) * 2, wet)])


def teeth_picture(teeth, colour, up, seed):
    """Old teeth: yellow at the neck, brown between, a little clear at the edge. ``up``: 1 if they hang from above."""
    chart = Chart(teeth.shaded(), MOUTH_SIDE)
    height = chart.place[:, 2] * up
    neck = smooth((height - np.percentile(height, 45)) / np.ptp(np.percentile(height, [5, 95])) / .5)
    gap = chart.spread(np.clip(hollows(teeth.shaded(), 4) / .0008, -1, 1))
    painted = np.asarray(colour) * (1 + .06 * noise(chart.place, .002, seed))[:, None]
    painted += (np.array([.50, .34, .17]) - painted) * (.65 * neck)[:, None]
    painted += (np.array([.24, .13, .07]) - painted) * (.6 * dots(chart.place, .006, seed + 1, .16))[:, None]
    painted *= ((1 - .5 * np.clip(gap, 0, 1)) * (1 - .65 * smooth((.105 - chart.place[:, 1]) / .03)))[:, None]
    return np.clip(chart.picture(painted), 0, 1), np.dstack([chart.bumps(neck * 0), np.full((MOUTH_SIDE,) * 2, .4)])
