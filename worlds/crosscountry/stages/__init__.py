"""The scenes along the road, written by hand, stretch by stretch.

A stretch has its own module here with a list of spots. Each spot is one scene: where it is, how much ground it takes, what it
does to the land, and the function that puts its pieces there. The land keeps the ground free, so that nothing else grows, lies
or burns on it.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from importlib import import_module
from typing import Callable

import numpy as np

from ..landforms import fade

UNIT = 1024
MODULES = 'sandy', 'colorado', 'desert', 'plains', 'ozarks', 'rivers', 'coal', 'fringe'
CLEAR = 620                                     # from the middle of a road to where a scene may begin
GIVE = 5200                                     # how far a scene may be moved to find the ground it needs


@dataclass(frozen=True)
class Spot:
    """One scene. Seen by somebody who goes north (+Y, toward Vegas) on the road: ``off`` is to the right of its middle."""
    name: str
    make: Callable
    along: float                                # where along the stretch, in tiles of 1024 from its middle
    off: float                                  # units from the middle of the road. 0 is a scene over the road itself
    room: float = 1200                          # the ground it takes, as a radius
    lay: str = 'as it is'                       # or 'level', 'mound', 'pit'
    lift: float = 0                             # how high above the road a level or a mound is, how deep a pit
    low: bool = False                           # beside the low road, not the main one


class Stage:
    """The ground of one scene, and the way its pieces get there."""

    def __init__(self, scene, spot, x, y, turn):
        self.scene, self.spot, self.x, self.y, self.turn = scene, spot, x, y, turn
        self.terrain, self.r = scene.terrain, scene.r

    def at(self, right, ahead):
        """A spot of the scene in the world. ``right`` and ``ahead`` are seen from its middle, along the road."""
        a = math.radians(self.turn)
        return self.x + right * math.cos(a) + ahead * math.sin(a), self.y - right * math.sin(a) + ahead * math.cos(a)

    def put(self, base, right=0, ahead=0, lift=0, turn=0, scale=1, pitch=0, roll=0, *, level=None, **more):
        """One piece of a game. It stands on the ground under it, or ``lift`` above ``level`` if that is given."""
        x, y = self.at(right, ahead)
        z = self.terrain.ground(x, y) if level is None else level
        self.scene.stat(base, x, y, z + lift, (self.turn + turn) % 360, scale=scale, pitch=pitch, roll=roll, **more)
        return x, y, z + lift

    def rooted(self, base, right=0, ahead=0, radius=300, lift=0, turn=0, scale=1, **more):
        """A wide piece on uneven ground: down to the lowest ground round its foot, so that no edge of it hangs in the air."""
        x, y = self.at(right, ahead)
        low = min(self.terrain.ground(x + radius * math.cos(k * math.pi / 6), y + radius * math.sin(k * math.pi / 6)) for k in range(12))
        return self.put(base, right, ahead, lift, turn, scale, level=min(low, self.terrain.ground(x, y)), **more)


def spots(r):
    try:
        return import_module('.' + MODULES[r.number - 1], __name__).SPOTS
    except ModuleNotFoundError as missing:
        if missing.name != f'{__name__}.{MODULES[r.number - 1]}':
            raise
        return ()


def claim(surface, x, y, wanted):
    """Finds every one of the ``wanted`` scenes its ground, keeps it, and shapes it. To be asked before anything else takes free ground."""
    surface.stages = []
    free = np.minimum(np.minimum(surface.onroad, surface.parcel), surface.lots)
    for spot in wanted:
        turn = surface.heading(spot.along * UNIT, spot.low)
        for further in range(0, GIVE, 128):
            off = spot.off + math.copysign(further, spot.off) if spot.off else 0
            px, py = surface.beside(spot.along * UNIT, off, branch=spot.low)
            if not spot.off:
                break
            inside = surface.x0 + spot.room < px < surface.x0 + 128 * (free.shape[1] - 3) - spot.room
            if inside and surface.at(surface.onroad, px, py) > spot.room + CLEAR and min(surface.at(surface.parcel, px, py), surface.at(surface.lots, px, py)) > spot.room + 200:
                break
        else:
            raise ValueError(f'{surface.r.key}: no ground for {spot.name} near tile {spot.along}')
        surface.stages.append((spot, px, py, turn))
        if spot.off:
            np.minimum(surface.lots, np.hypot(x - px, y - py) - spot.room, out=surface.lots)


def shape(surface, x, y, bed):
    """Lays the ground of each scene as its spot says. No road, yard or street changes its height."""
    clear = fade((surface.onroad - 420) / 620) * fade((surface.parcel + 60) / 500)
    for spot, px, py, _ in surface.stages:
        if spot.lay == 'as it is':
            continue
        away = np.hypot(x - px, y - py)
        near = away < spot.room * 2.6
        road = surface.route(py, spot.low)[1]
        inside = fade((spot.room * 1.9 - away[near]) / (spot.room * .85)) * clear[near]
        target = {'level': road - 20 + spot.lift,
                  'mound': road - 20 + spot.lift * fade((spot.room * 1.5 - away[near]) / spot.room),
                  'pit': road - 20 - spot.lift * fade((spot.room * 1.1 - away[near]) / (spot.room * .7))}[spot.lay]
        bed[near] += (target - bed[near]) * inside


def build(scene):
    for spot, x, y, turn in scene.terrain.stages:
        spot.make(Stage(scene, spot, x, y, turn))
