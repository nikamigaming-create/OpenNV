"""Measures whether the feet of a movement stand still on the ground, before the game ever sees it."""
import numpy as np

from .animal import times, turned

IDENTITY = (1, 0, 0, 0), (0, 0, 0)


def places(motion, bones, t):
    """Where every bone is in the world at a time, with the animal's own way added."""
    rest, turn, at = {b.name: np.array(b.at, float) for b in bones}, {}, {}
    pose = motion.pose(t)
    for b in bones:
        own, shift = pose.get(b.name, IDENTITY)
        if b.parent is None:
            turn[b.name], at[b.name] = own, np.multiply(motion.speed, t)
            continue
        turn[b.name] = times(turn[b.parent], own)
        at[b.name] = at[b.parent] + turned(turn[b.parent], rest[b.name] - rest[b.parent] + np.array(shift))
    return at


def sliding(motion, bones, feet, sole):
    """For each foot: the share of the time it is on the ground, and its fastest slide there in units a second."""
    moments = np.linspace(0, motion.seconds, 121)
    walked = [places(motion, bones, t) for t in moments]
    found = {}
    for foot in feet:
        way = np.array([w[foot] for w in walked])
        speed = np.linalg.norm(np.diff(way, axis=0), axis=1) / moments[1]
        low = way[:, 2] < sole + .05
        # The moments in which it comes down or leaves are half in the air, and do not count.
        down = low[1:] & low[:-1] & np.r_[low[-2], low[:-2]] & np.r_[low[2:], low[1]]
        found[foot] = round(float(down.mean()), 2), round(float(speed[down].max(initial=0)), 2)
    return found
