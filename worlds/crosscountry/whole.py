"""Nothing hollow stands along the road: no burnt-out shells, no rock with its open side showing.

The games keep two kinds of every car. The "hulk" is an empty black shell, the other one has doors, seats and glass. Many of their
rocks have no underside, and their cliffs have no back, because the games press them into a hill. ``seat`` looks at every single
thing that is put down, and gives back what really goes there.
"""
import math
from functools import lru_cache

import numpy as np

from .records import SELF
from .strewn import models, outline, solid_corners, turned

LONG, BIG, SMALL, BUS = (SELF + 0x1161, SELF + 0x1162), (0x9c204, SELF + 0x1163, SELF + 0x1164), (SELF + 0x1165,), (SELF + 0x1166,)
HALVES = 0x225e2, 0x225e4, 0x225e5, 0x400dbae                # of a bus. A whole one is twice as long, so its scene has to ask for it
WHOLE = {0x225e8: LONG, 0x225fe: BIG, 0x16b871: BIG, 0x25fdc: SMALL, 0x77b45: (0x1088f5,), 0xf237d: (0x17150d,),
         0x6014e79: BUS,
         0x469d2: LONG, 0x469d4: BIG, 0x469d5: BIG, 0x469d6: LONG}                          # stacks of shells
# Black rock reads as a hole in the ground. The same shapes stand in the game in dark red, a fixed step further on.
BLACK, TO_RED = range(0x120f30, 0x120f48), 0xed21
OPEN_BACK = .35                                 # a rock whose opening reaches higher than this has no back
SHOWING = .2                                    # of that opening, and it may not stay
HIDDEN, DEEPEST = 7, .42                        # how far an opening goes into the ground, and how much of a rock at most
CLOSED = {0x2: 0x200a53d, 0x7: 0x70019c5}       # a rock that is closed all round, in the colour of each game
RED, GREY = 0x12fc55, 0x11988a


@lru_cache(None)
def opening(base):
    """The edge round the open side of a rock, in points a little apart, and how tall the rock is. None if it is closed."""
    file = models().get(base, '').lower()
    if 'rock' not in file and 'cliff' not in file or 'rubble' in file:
        return None
    corners = solid_corners(models()[base])
    if not len(corners):
        return None
    places, which = np.unique(np.round(corners * 2).astype(int), axis=0, return_inverse=True)
    triangles = which.reshape(-1, 3)
    sides, often = np.unique(np.sort(triangles[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2), axis=1), axis=0, return_counts=True)
    edge = places[sides[often == 1]].mean(1) / 2
    if not len(edge):
        return None
    return edge[::max(1, len(edge) // 150)], float(np.ptp(corners[:, 2])), float(corners[:, 2].min()), float(np.ptp(corners[:, 0]))


def seat(terrain, base, x, y, z, yaw=0, pitch=0, roll=0, scale=1):
    """What is really put down for a thing, and how high: (base, z, scale)."""
    turn = turned(yaw, pitch, roll)
    assert base not in HALVES, f'{base:x}: half a bus'
    if base in WHOLE:
        choice = WHOLE[base]
        new = choice[int(abs(x) * 7 + abs(y) * 13) % len(choice)]
        # Each model has its middle somewhere else, so it goes where the lowest point of the old one was.
        return new, z + scale * float((outline(base) @ turn)[:, 2].min() - (outline(new) @ turn)[:, 2].min()), scale
    if base in BLACK:
        base += TO_RED
    found = opening(base)
    if found is None:
        return base, z, scale
    edge, tall, low, wide = found
    high = edge[:, 2] > low + OPEN_BACK * tall
    if high.mean() > .3:
        back = edge[high] @ turn * scale
        showing = np.mean([z + dz > terrain.ground(x + dx, y + dy) + 30 for dx, dy, dz in back])
        if showing <= SHOWING:
            return base, z, scale
        base = RED if base in range(0x12fc50, 0x12fc70) else CLOSED.get(base >> 24, GREY)
        edge, tall, low, width = opening(base)
        scale = round(min(2.6, .85 * wide * scale / width), 2)
        z = terrain.ground(x, y) - low * scale
    rim = edge @ turn * scale
    down = max(0., *(z + dz - terrain.ground(x + dx, y + dy) + HIDDEN for dx, dy, dz in rim))
    return base, z - min(down, DEEPEST * tall * scale), scale
