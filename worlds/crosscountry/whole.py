"""Nothing hollow stands along the road: no burnt-out shells, no rock with its open side showing.

The games keep two kinds of every car. The "hulk" is an empty black shell, the other one has doors, seats and glass. Many of their
rocks have no underside, and their cliffs have no back, because the games press them into a hill. ``seat`` looks at every single
thing that is put down, and gives back what really goes there.
"""
import math
import re
from functools import lru_cache

import numpy as np

from .lining import LINED
from .records import SELF
from .strewn import models, outline, resting, solid_corners, turned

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
BURIED = .85                                    # how much of a round rock may go into a slope
ROUND = {0x2: 0x200a549, 0x7: 0x70019b7}        # a rock that is open at its very foot only, in the colour of each game
RED, GREY = 0x12fc64, 0x11987b
# What was built on its own feet stands straight, or it lies there. In between it looks like a mistake, whatever the story is.
STANDS = re.compile(r'tower|home|house|church|lodge|pylon|flagpole|streetlight|trafficlight|windmill|dish|silo|chimney|building|bld|sign|billboard|'
                    r'utilitypole|ladderstack|storagetank|boxcarwall|excavator|conveyorbelt|blastconveyordoor|burnedbuilding')
RIDES = re.compile(r'^(car|truck|bus|lorry|trailer|boxcar|nvtrainengine|monorail|vertibird|biplane|mobilehome|nv_mccomplane|dlc04fighterjet|dlcpittcart)')
ASKEW, LIES = 3, 60                             # degrees from upright: so much nobody sees, and from here on it has fallen over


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


def sinking(terrain, rim, x, y, z):
    """How far a rock has to go down before the ground covers all of its open edge."""
    return max(0., *(z + dz - terrain.ground(x + dx, y + dy) + HIDDEN for dx, dy, dz in rim))


@lru_cache(None)
def named(base, kind):
    return bool(kind.search(models().get(base, '').lower().rsplit('\\', 1)[-1]))


def upright(terrain, base, x, y, z, yaw, pitch, roll, scale):
    """(z, yaw, pitch, roll) of a thing that would stand askew. What was built gets up, and its feet go as deep as the lowest ground
    under them. What has wheels stands on all of them, with the slope."""
    lean = math.degrees(math.acos(max(-1, min(1, math.cos(math.radians(pitch)) * math.cos(math.radians(roll))))))
    built = named(base, STANDS)
    if not ASKEW < lean < LIES or not built and not named(base, RIDES):
        return z, yaw, pitch, roll
    old = outline(base) @ turned(yaw, pitch, roll) * scale
    bottom = z + old[:, 2].min()
    if built:
        turn = yaw, 0, 0
    elif bottom < terrain.ground(x, y) + 150:
        turn = resting(terrain, x, y, yaw, 200)
    else:                                       # it hangs on something, or stands on a ramp
        return z, yaw, pitch, roll
    points = outline(base) @ turned(*turn) * scale
    foot = points[points[:, 2] < points[:, 2].min() + max(40, .05 * np.ptp(points[:, 2]))]
    if bottom > max(terrain.ground(x + dx, y + dy) for dx, dy, _ in foot) + 150:
        return bottom - points[:, 2].min(), *turn
    return min(terrain.ground(x + dx, y + dy) - dz for dx, dy, dz in foot) - 6, *turn


def seat(terrain, base, x, y, z, yaw=0, pitch=0, roll=0, scale=1):
    """What is really put down for a thing, and how high: (base, z, scale). Where there is a copy with a back, that one stands there."""
    base, z, scale = _seat(terrain, base, x, y, z, yaw, pitch, roll, scale)
    return LINED.get(base, base), z, scale


def _seat(terrain, base, x, y, z, yaw, pitch, roll, scale):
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
    else:
        down = sinking(terrain, edge @ turn * scale, x, y, z)
        if down <= DEEPEST * tall * scale:
            return base, z - down, scale
    base = RED if base in range(0x12fc50, 0x12fc70) else ROUND.get(base >> 24, GREY)
    edge, tall, low, width = opening(base)
    scale = round(min(2.6, .85 * wide * scale / width), 2)
    z = terrain.ground(x, y) - low * scale
    return base, z - min(sinking(terrain, edge @ turn * scale, x, y, z), BURIED * tall * scale), scale
