"""Puts an animal into a pose: bones turn, and legs find the way to where their feet have to be."""
import numpy as np

from .animal import about, times, turned
from .gait import opposite, reach

STILL = (1., 0., 0., 0.)


class Rig:
    """The bones at rest, with everything that does not change from one moment to the next."""
    def __init__(self, bones):
        self.bones = bones
        self.at = {b.name: np.array(b.at, float) for b in bones}
        self.parent = {b.name: b.parent for b in bones}


class Pose:
    def __init__(self, rig):
        self.rig, self.turns, self.shifts = rig, {}, {}

    def turn(self, name, axis, degrees):
        """Turns a bone further, as seen from its parent."""
        self.turns[name] = times(about(axis, degrees), self.turns.get(name, STILL))

    def shift(self, name, way): self.shifts[name] = np.add(self.shifts.get(name, (0., 0, 0)), way)

    def world(self, name):
        """How a bone is turned, and where it begins, seen from the ground."""
        if name is None: return STILL, np.zeros(3)
        rig, parent = self.rig, self.rig.parent[name]
        turn, at = self.world(parent)
        step = rig.at[name] - (rig.at[parent] if parent else 0) + self.shifts.get(name, 0.)
        return times(turn, self.turns.get(name, STILL)), at + turned(turn, step)

    def leg(self, thigh, shin, foot, target, bend, foot_turn=STILL):
        """Brings a foot to a place on the ground. ``foot_turn``: how the foot itself is turned, seen from the ground."""
        rig, above = self.rig, self.world(self.rig.parent[thigh])[0]
        hip = self.world(thigh)[1]
        first, second = reach(hip, target, rig.at[shin] - rig.at[thigh], rig.at[foot] - rig.at[shin], bend)
        self.turns[thigh] = times(opposite(above), first)
        self.turns[shin] = second
        self.turns[foot] = times(opposite(times(first, second)), foot_turn)

    def done(self):
        names = {*self.turns, *self.shifts}
        return {n: (self.turns.get(n, STILL), tuple(self.shifts.get(n, (0., 0., 0.)))) for n in names}


def chain(value, joints, soft):
    """Shares of the bones of a chain. ``value`` grows along it; bone n begins at joints[n]; ``soft``: how far a bend reaches to both sides."""
    from .sculpt import ease
    begun = [np.ones(len(value))] + [ease(value, j - r, j + r) for j, r in zip(joints[1:], np.broadcast_to(soft, len(joints) - 1))]
    return np.stack([a - b for a, b in zip(begun, begun[1:] + [np.zeros(len(value))])], 1)


def wave(t, seconds, times_=1, late=0.): return np.sin(2 * np.pi * (times_ * t / seconds - late))


def pulse(t, *rows):
    """A value that goes softly through (time, value) rows."""
    from .sculpt import ease
    at, value = zip(*rows)
    if t <= at[0]: return value[0]
    for a, b, x, y in zip(at, at[1:], value, value[1:]):
        if t <= b: return x + (y - x) * float(ease(np.float64(t), a, b))
    return value[-1]
