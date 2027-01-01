"""Nothing that is not meant to stops a truck: every road is measured against everything that stands beside it.

A road can lie in two ways, and each trip has one of them. What exists only with the other way is no matter.
"""
import math

import numpy as np

from .roadside import tolls
from .strewn import turned
from .switches import parent
from .walkable import look, models, solid

LANE = 215                                      # from the middle of the road: a truck, and room to miss something
STEP_OVER, ROOF = 34, 330                       # what a wheel rolls over, and how high a loaded truck is
EVERY = 64


class Way:
    """One of the ways that a road can lie: its middle and its height at any place."""

    def __init__(self, scene, name, half, **which):
        self.name, self.ys = name, np.arange(-half, half, EVERY, float)
        line = np.array([scene.terrain.route(y, **which) for y in self.ys])
        self.xs, self.zs = line[:, 0], line[:, 1]
        self.lean = np.cos(np.arctan(np.gradient(self.xs, EVERY)))          # a road that runs aslant is measured square to itself

    def hit(self, points):
        """How many of the points a truck would drive into."""
        on = (points[:, 1] > self.ys[0]) & (points[:, 1] < self.ys[-1])
        x, y, z = points[on].T
        off = np.abs(x - np.interp(y, self.ys, self.xs)) * np.interp(y, self.ys, self.lean)
        up = z - np.interp(y, self.ys, self.zs)
        return int(((off < LANE) & (up > STEP_OVER) & (up < ROOF)).sum())


def ways(scene):
    """Each way a road can lie, and what it takes for a thing to be there on a trip along it."""
    r = scene.r
    never = lambda alternate: {parent(r, half, not alternate) for half in (0, 1)}
    yield Way(scene, 'main', r.mouths + 2400), never(False)
    yield Way(scene, 'main, its other way', r.mouths + 2400, alt=True), never(True)
    yield Way(scene, 'low', r.fork - 2400, branch=True), {parent(r, wash, here) for wash in (2, 3) for here in (False, True)}


def blocked(scene):
    """(the road, the thing, its place, how much of it is in the way) for everything that a truck would hit."""
    look({thing[0] for thing, _ in scene.standing_when})
    roads = list(ways(scene))
    for (base, x, y, z, turn, scale), when in scene.standing_when:
        points = solid(base, max(1, math.ceil(scale)))
        if len(points):
            points = points @ turned(*turn) * scale + (x, y, z)
            for way, never in roads:
                if when not in never and (n := way.hit(points)):
                    yield way.name, base, (x, y), n, turn, scale


def check(scene):
    """Stops the build for a thing in the road. The wrecks of a toll are meant to be there, each with a lane beside it."""
    lots = [(p.x, p.y) for p in tolls(scene.terrain)]
    def meant(x, y):
        return any(abs(x - u) < 640 and abs(y - v) < 1900 for u, v in lots)
    wrong = [f'{name} road, tile {y / 1024:.1f}: {models()[base].file} ({base:x}) at {x:.0f}, {y:.0f}, turned {[round(a) for a in turn]}, {n} points'
             for name, base, (x, y), n, turn, _ in sorted(blocked(scene), key=lambda one: (one[0], -one[2][1])) if not meant(x, y)]
    if wrong:
        raise ValueError(f'{scene.r.key}: in the way of a truck\n' + '\n'.join(wrong))
