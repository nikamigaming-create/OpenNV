"""Rock on every steep wall beside a road.

The ground of the engine is a cloth with one picture on it. On a wall that picture is drawn out from top to bottom, so the
games lean pieces of cliff against such a place. Here every wall that a driver can see gets them, in the stone of its land.
"""
import math
import random

import numpy as np

from .countries import blurred
from .passes import ENDS_AT, SPREAD, WING, portals
from .strewn import outline, turned

SHEER = 1.3                                     # a slope from here on, 52 degrees, shows its picture drawn out
SEEN, TALL = 2500, 400                          # how near to a road a wall counts, and how high it is at least
CLEAR = 240                                     # from the middle of a road to the nearest stone
EDGE = 300                                      # as far a piece may reach into a yard or the place of a scene, whose wall it covers
SHOWS = 260                                     # how much of a piece has to stand out above the spot that it is there for
BANK = 1700                                     # how far beside the wings of a tunnel no stone stands
STEP = 128


def walls(surface):
    """Every steep point near a road that belongs to something high, lowest first: x, y, height, the way down and how steep it is."""
    high = surface.heights * 8.
    steep = np.hypot(*np.gradient(high, STEP))
    down_y, down_x = (-slope for slope in np.gradient(blurred(high, 2), STEP))
    top, foot = high.copy(), high.copy()
    for _ in range(4):
        for axis in (0, 1):
            for way in (1, -1):
                top, foot = np.maximum(top, np.roll(top, way, axis)), np.minimum(foot, np.roll(foot, way, axis))
    wanted = (steep > SHEER) & (surface.onroad < SEEN) & (top - foot > TALL) & (np.hypot(down_x, down_y) > .3)
    x, y = np.broadcast_arrays(surface.x0 + STEP * (np.arange(high.shape[1]) - 1)[None, :], surface.axis[:, None])
    for places, mouth, end, _, wide in portals(surface.r):
        back = end * (y - mouth)
        beside = np.min([np.abs(x - place) for place in places], 0)
        # The wall of a tunnel hides what is steep behind it and its wings, and nobody ever sees the far side of the range.
        if wide > 1e6:
            wanted &= ~((back > ENDS_AT - 100) & (beside < SPREAD + 100)) & ~(back > 3600)
            # Beside the wings the bank is soft, and a stone on it would stand half in the air over the heads of those who drive in.
            wanted &= ~((back > -200) & (beside < WING + BANK))
        else:
            wanted &= ~((back > -200) & (back < 5000) & (beside < WING + 2600)) & ~((back > 2300) & (beside < wide))
    found = np.stack([field[wanted] for field in (x, y, high, down_x, down_y, steep)], 1)
    found[:, 3:5] /= np.hypot(found[:, 3], found[:, 4])[:, None]
    return found[np.argsort(found[:, 2], kind='stable')]


class Mason:
    def __init__(self, scene):
        self.scene, self.terrain = scene, scene.terrain
        self.rng = random.Random(scene.r.seed * 6007 + scene.r.number)
        self.small = {land.crag[-1] for land in scene.terrain.country.lands}
        self.laid = scene.cliffs = []           # (x, y, half its width)

    def box(self, piece, size):
        """Half its width, how far its face stands out, its foot and its top."""
        low, high = outline(piece).min(0), outline(piece).max(0)
        return max(-low[0], high[0]) * size, -low[1] * size, low[2] * size, high[2] * size

    def room(self, corners):
        """Whether these points keep off the roads, yards, scenes, signs and everybody who lives here."""
        t, s = self.terrain, self.scene
        return all(t.clearance(x, y) > CLEAR and not t.property(x, y, -EDGE) and s.legible(x, y) and
                   all(math.hypot(x - a, y - b) > room for a, b, room in s.quarters) for x, y in corners)

    def lean(self, x, y, ground, down, steep, piece, size):
        """Leans a piece against the wall with its face down the slope. Gives back how it lies, or nothing where there is no room."""
        half, face, foot, top = self.box(piece, size)
        back = outline(piece)[:, 1].max() * size
        yaw = math.degrees(math.atan2(-down[0], -down[1])) + self.rng.uniform(-13, 13)
        turn = turned(yaw, 0, 0)
        out = min(150, 200 / steep)             # its face stands before the wall, and not so far that the ground there is much lower
        for into in range(0, 500, 100):         # near a road, or where the ground falls away at its sides, it goes deeper into the hill
            cx, cy = x - down[0] * (face - out + into), y - down[1] * (face - out + into)
            # Close enough together that no road fits between two of these points.
            whole = [(cx + a, cy + b) for a, b, _ in np.array([(wide, deep, 0) for wide in np.linspace(-half, half, 12) for deep in np.linspace(-face, back, 9)]) @ turn]
            if not self.room(whole):
                continue
            edge = [(cx + a, cy + b) for a, b, _ in np.array([(half * share, -face, 0) for share in (-.7, -.35, 0, .35, .7)]) @ turn]
            # Its face bends back under it, so the foot goes well into the ground.
            z = min(self.terrain.ground(a, b) for a, b in edge) - (.42 if piece in self.small else .34) * (top - foot) - foot
            if z + top > ground + min(SHOWS, .45 * (top - foot)):
                return cx, cy, z, yaw, turn, half, z + foot, z + top
        return None

    def set(self, piece, size, x, y, z, yaw, half):
        self.scene.stat(piece, x, y, z, yaw % 360, scale=size)
        self.laid.append((x, y, half))

    def face(self):
        """Builds up every wall from its foot: each piece hides what lies behind it, and the next one stands on the first that still shows."""
        open_ = walls(self.terrain)
        bare = 0
        while len(open_):
            x, y, ground, *down, steep = open_[0]
            pieces = self.terrain.country.at(x, y).crag
            near = open_[np.hypot(open_[:, 0] - x, open_[:, 1] - y) < 900]
            rise = near[:, 2].max() - ground
            large = self.rng.choice(pieces[:-1])
            # As large as the wall asks for, and smaller where there is no room for that.
            tries = [(large, self.rng.uniform(1.5, 2.)), (large, self.rng.uniform(.8, 1.)), (pieces[-1], self.rng.uniform(.9, 1.5)), (pieces[-1], .6), (pieces[-1], .4)]
            for piece, size in tries[0 if rise > 1000 else 1 if rise > 450 else 2:]:
                lies = self.lean(x, y, ground, down, steep, piece, size)
                if lies:
                    cx, cy, z, yaw, turn, half, foot, top = lies
                    self.set(piece, size, cx, cy, z, yaw, half)
                    own = np.column_stack([open_[:, 0] - cx, open_[:, 1] - cy, np.zeros(len(open_))]) @ turn.T
                    hidden = (np.abs(own[:, 0]) < .9 * half) & (np.abs(own[:, 1]) < 1500) & (open_[:, 2] < foot + .85 * (top - foot))
                    break
            else:
                hidden = np.hypot(open_[:, 0] - x, open_[:, 1] - y) < 300
                bare += hidden.sum()
            hidden[0] = True
            open_ = open_[~hidden]
        return bare


def build(scene):
    mason = Mason(scene)
    bare = mason.face()
    print('Cliffs', scene.r.key, len(mason.laid), 'pieces,', bare, 'steep points without room for one', flush=True)
