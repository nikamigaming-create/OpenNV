"""Ways to set a piece down so that its own shape stands or lies on the ground, whatever its model calls its middle."""
import math

import numpy as np

from ..strewn import outline, resting, turned


def down(stage, base, right=0, ahead=0, turn=0, *, over=0, scale=1, sunk=.03, slope=0, axis=(0, 1, 0), lean=(0, 0), **more):
    """Sets a piece on the ground.

    ``over``: how far it rolled over its own ``axis``. ``slope``: it lies with the slope, measured over so many units.
    ``lean``: pitch and roll of something that stands askew. ``sunk``: the part of its height that is in the ground.
    """
    x, y = stage.at(right, ahead)
    yaw, (pitch, roll) = stage.turn + turn, lean
    if over or slope:
        yaw, pitch, roll = resting(stage.terrain, x, y, yaw, max(slope, 128), axis, over)
    points = outline(base) @ turned(yaw, pitch, roll) * scale
    height = np.ptp(points[:, 2])
    foot = points[points[:, 2] <= points[:, 2].min() + max(4, .03 * height)]
    z = min(stage.terrain.ground(x + dx, y + dy) - dz for dx, dy, dz in foot)      # no corner hangs
    stage.scene.stat(base, x, y, z - sunk * min(height, 420), yaw % 360, scale=scale, pitch=pitch, roll=roll, **more)


def row(stage, base, count, start, step, turn=0, **more):
    """The same piece several times, in a straight line."""
    for n in range(count):
        down(stage, base, start[0] + n * step[0], start[1] + n * step[1], turn, **more)


STILL = 0x20000000                              # the game leaves it as it was put, and does not let it drop when somebody comes near


def loose(stage, item, right, ahead, lift, turn=0):
    """A thing that one can pick up, exactly where somebody set it down."""
    stage.put(item, right, ahead, lift, turn, flags=STILL)


def bones(stage, right, ahead, turn=0, woman=False):
    """Somebody who has lain there since: on the back, feet to the front (+Y)."""
    down(stage, 0x16192d if woman else 0x16192c, right, ahead, turn, over=88, axis=(1, 0, 0), sunk=.05, flags=STILL)


def toward(right, ahead, to_right, to_ahead):
    """The turn that brings the front (+Y) of a piece at one spot round to another spot."""
    return math.degrees(math.atan2(to_right - right, to_ahead - ahead))
