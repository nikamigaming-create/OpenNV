"""The game's own occlusion planes, inside the hills.

What stands behind a hill is not drawn by the game if a plane stands inside that hill: Bethesda did the same in the Mojave.
A plane never shows above the ground, so nothing that somebody can see goes missing.
"""
import math

import numpy as np

from .records import P, sub

PLANE = 0x17
STEP = 128                                      # the posts of the land
BELOW = 72                                      # how far under the crest its upper edge stays
AROUND = 24                                     # posts to either side that make up the ground a hill stands on
LEAST, MOST = 640, 16                           # how high a hill has to be to be worth it, and how many to a stretch: the Mojave has forty in all
APART = 3600


def shape(wide, tall, x, y, z, yaw):
    """What the game keeps with a plane: half its size, where it stands, and its turn as an axis and an angle."""
    turn = (math.radians(yaw) + math.pi) % (2 * math.pi) - math.pi
    return (sub('XPRM', P('<7fI', wide, 1, tall, .1, .1, .1, .1, 3)) +
            sub('XOCP', P('<9f', wide, tall, x, y, z, 0, 0, -1. if turn < 0 else 1., abs(turn))) +
            sub('XMBO', P('<3f', wide, 0, tall)))


def _least(values, count):
    """The least of every ``count`` neighbours along the second axis."""
    return np.lib.stride_tricks.sliding_window_view(values, count, axis=1).min(2)


def ridges(high):
    """(use, across, along, count, top, foot) of the walls that stand wholly inside the land, for walls along the second axis."""
    rows, columns = high.shape
    for count in (17, 33, 65):
        if columns < count:
            continue
        # Three rows, so that the plane is inside the hill and not in its skin.
        thick = np.minimum(high, np.minimum(np.roll(high, 1, 0), np.roll(high, -1, 0)))
        top = _least(thick, count) - BELOW
        ground = np.lib.stride_tricks.sliding_window_view(high, count, axis=1).mean(2)
        for v in range(AROUND + 1, rows - AROUND - 1):
            foot = np.maximum(ground[v - AROUND:v - AROUND // 2].mean(0), ground[v + AROUND // 2:v + AROUND].mean(0))
            tall = top[v] - foot
            u = int(np.argmax(tall))
            if tall[u] >= LEAST:
                yield float(tall[u]) * count, v, u, count, float(top[v, u]), float(foot[u])


def planes(t):
    """(half width, half height, x, y, z, yaw) for the best hills of a stretch, none close to another."""
    high = t.heights.astype(float) * 8
    for rim in (high[0], high[-1], high[:, 0], high[:, -1]):
        rim[:] = high.min()                     # past the last square there is no land to hide a plane in
    found = [(*one, 0) for one in ridges(high)] + [(*one, 90) for one in ridges(high.T)]
    taken = []
    for use, across, along, count, top, foot, yaw in sorted(found, reverse=True):
        middle = along + (count - 1) / 2
        u, v = (middle, across) if yaw == 0 else (across, middle)
        x, y = t.x0 + (u - 1) * STEP, t.y0 + (v - 1) * STEP
        half = (count - 1) / 2 * STEP
        if any(math.hypot(x - a, y - b) < APART + min(half, wide) / 2 for wide, _, a, b, _, _ in taken):
            continue
        low = foot - 700                        # it reaches under the lowest ground beside it
        taken.append((half, (top - low) / 2, x, y, (top + low) / 2, yaw))
        if len(taken) == MOST:
            break
    return taken


def build(scene):
    found = planes(scene.terrain)
    for wide, tall, x, y, z, yaw in found:
        scene.stat(PLANE, x, y, z, yaw, extra=shape(wide, tall, x, y, z, yaw))
    print('Hidden behind hills', scene.r.key, len(found), 'planes', flush=True)
