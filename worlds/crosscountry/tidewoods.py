"""Planting surveys for the Atlantic reaches, in metres above the tide.

Trees have a shared trunk, crown and lean for both the physical grove and
the coarse horizon. The wet line in the actual LAND samples decides where
each stand can take root.
"""
from dataclasses import dataclass
import math

import numpy as np

from .atlas import CELL


@dataclass(frozen=True)
class Tree:
    seed: int
    kind: str
    high: float
    foot: float
    lean: float
    span: float

    @property
    def radius(self):
        # Bound trunk bends, moss, foliage cards and wind-broken branches.
        return abs(self.lean) + self.span + 3.6

    def build(self, kit):
        if self.kind == 'snag':
            return kit.growth.snag(self.seed, self.high, self.foot)
        if self.kind == 'palm':
            return self.palm(kit)
        return kit.growth.cypress(self.seed, high=self.high, foot=self.foot, many=10,
                                  bare=.5 if self.kind == 'flat' else .28, reach=(self.span * .53, self.span),
                                  crown=self.kind, lean=(self.lean, .3), sides=14,
                                  moss=2 if self.kind == 'flat' else 0, tuft=1.32, full=.76)

    def palm(self, kit):
        b = kit.Build(self.seed)
        rng = np.random.default_rng(self.seed)
        heights = np.linspace(-1.6, self.high, 24)
        p = np.clip(heights / self.high, 0, 1)
        trunk = np.stack([self.lean * np.sin(p * 1.4), .18 * np.sin(p * 3.1), heights], 1)
        b.rod('bark', trunk, .13 + self.foot * .40 * (1 - p) ** 2, 9)
        for point, radius in zip(trunk[5:-1:2], p[5:-1:2]):
            r = .15 + self.foot * .40 * (1 - radius) ** 2
            b.turned('bark', [(r, 0), (r + .035, .069), (r, .09)], point, sides=9, shade=.85)
        # Follow the curve with short convex pieces, including its foot.
        for i in range(0, 21, 3):
            low, high = trunk[i], trunk[i + 3]
            b.solid_box((*np.minimum(low[:2], high[:2]) - .13, low[2]),
                        (*np.maximum(low[:2], high[:2]) + .13, high[2]))
        top = trunk[-1]
        for i in range(19):
            a = i * 2.4 + rng.normal(0, .13)
            out = np.array((math.cos(a), math.sin(a), 0.))
            across = np.array((-out[1], out[0], 0.))
            reach = self.span * rng.uniform(.61, 1.) * (1 - .45 * (i / 19) ** 2)
            t = np.linspace(0, 1, 11)
            lift = (1.6 + .16 * i) * t - rng.uniform(2.4, 3.4) * t ** 2
            spine = top + np.outer(t * reach, out) + np.outer(lift, (0., 0., 1.))
            b.rod('bark', spine, np.linspace(.036, .012, len(t)), 4)
            # Individually split pinnae on both sides of the spine.
            for side in (-1, 1):
                blades = []
                for k in range(2, len(t)):
                    spread = (.15 + .4 * math.sin(t[k] * math.pi)) * rng.uniform(.7, 1.1)
                    edge = (side * across + out * .51 - (0, 0, .60)) * spread
                    blades.append([spine[k - 1], spine[k - 1] + edge, spine[k] + edge * .82, spine[k]])
                b.faces('duff' if i < 3 else 'moss', blades, .68 + .32 * i / 19, two_sided=True)
        return b

    def far(self, drawing):
        from . import distance as ink
        h, r, bend = self.high * 70, self.foot * 57, self.lean * 70
        root = min(-105, (drawing.terrain.footing(drawing.x, drawing.y) - drawing.z - 24) / drawing.scale)
        drawing.round(0, 0, r, r, root, h, ink.BARK, .35, (bend, 0), 5, False)
        w = self.span * 70
        if self.kind in ('palm', 'snag'):
            for i in range(10 if self.kind == 'palm' else 6):
                a = 2.4 * i
                x, y = w * math.cos(a), w * math.sin(a)
                if self.kind == 'palm':
                    # face takes world coordinates. Transform each blade as
                    # well as the trunk, including yaw, scale and elevation.
                    lift, drop = 10 + i * 7, 109 - i * 14
                    blade = [drawing.point(bend, 0, h),
                             drawing.point(bend + .52*x - .14*y, .52*y + .14*x, h + lift),
                             drawing.point(bend + x, y, h - drop),
                             drawing.point(bend + .52*x + .14*y, .52*y - .14*x, h + lift)]
                    drawing.face(blade, ink.PINE)
                    drawing.face(blade[::-1], ink.PINE)
                else:
                    z = h * (.4 + i * .087)
                    drawing.round(0, 0, 7, 7, z, z + h * .17, ink.BARK, .21, (x, y), 3, False)
            return
        if self.kind == 'cone':
            # Overlapping skirts with uneven branch tips break up the
            # silhouette on the waterline, where the skyline reflects too.
            for i, (at, width) in enumerate(((.33, .96), (.49, 1.), (.65, .78), (.81, .52))):
                z = h * at
                a = i * 1.1 + self.seed
                lower, upper = [], []
                for k in range(9):
                    angle = a + k * math.tau / 9
                    x, y = math.cos(angle), math.sin(angle)
                    span = width*w*(.87 + .18*math.cos(4*angle))
                    lower.append(drawing.point(bend*at + x*span, y*span, z + 47*math.sin(2*angle)))
                    upper.append(drawing.point(bend*(at+.2) + x*span*.19, y*span*.19, z+h*.234))
                drawing.profile(lower, upper, ink.PINE, ink.PINE, True)
                drawing.face(lower[::-1], ink.PINE)
            return
        # Broad crowns split into several lobes to show breaks in the canopy.
        for i in range(5):
            a = self.seed + 2.4*i
            x, y = math.cos(a)*.49*w, math.sin(a)*.49*w
            spread = (.62 + .09*math.sin(i)) * w
            z = h * ((.86 if self.kind == 'flat' else .66) + .039*i)
            drawing.round(bend*.59, 0, r*.26, r*.26, h*.48, z, ink.BARK,
                          .38, (bend*.41 + x, y), 3, False)
            drawing.round(bend+x, y, spread, spread*.9, z-h*.12, z+h*.07, ink.PINE, .66, count=5)


TREES = dict(EstuaryFir=Tree(33, 'cone', 18, .88, .3, 3.6),
             WindFir=Tree(52, 'cone', 12, .83, -1.6, 3.4),
             SaltSnag=Tree(817, 'snag', 6.5, .88, 0, 2.3),
             MarshDome=Tree(98, 'flat', 14, 1.12, .55, 3.9),
             MarshTree=Tree(406, 'loose', 9, .96, .32, 2.7),
             RoyalPalm=Tree(554, 'palm', 12, .53, 1.8, 3.4),
             BeachPalm=Tree(124, 'palm', 7, .47, -2.1, 3.1))

# Rows, favoured bank, distance between stands (cells), group size, mixture,
# and the part of the slope to seek, in game units above the tide.
SURVEY = (
    (3, 19, -1, .73, 5, ('EstuaryFir', 'EstuaryFir', 'WindFir'), 420),
    (8, 21, 1, 1.47, 4, ('WindFir', 'SaltSnag'), 93),
    (21, 32, -1, 2.6, 3, ('SaltSnag',), 13),
    (35, 47, 1, 1.45, 3, ('WindFir', 'SaltSnag'), 42),
    (43, 54, -1, 1.24, 4, ('SaltSnag', 'MarshTree'), 24),
    (51, 76, -1, .55, 6, ('MarshDome', 'MarshTree', 'MarshTree', 'SaltSnag'), 14),
    (53, 77, 1, 1.12, 5, ('MarshTree', 'SaltSnag'), 34),
    (78, 94, -1, .84, 5, ('MarshTree', 'MarshDome'), 112),
    (103, 116, -1, 1.32, 4, ('MarshDome', 'BeachPalm', 'SaltSnag'), 42),
    (109, 128, 1, 1.19, 4, ('RoyalPalm', 'BeachPalm'), 22),
    (119, 151, -1, .81, 5, ('RoyalPalm', 'BeachPalm', 'BeachPalm'), 22),
    (132, 151, 1, 1.34, 3, ('BeachPalm', 'SaltSnag'), 24),
)


def stands(coast, objects):
    from .seaway import BEAM, CHANNEL, SEA, WAYPOINTS, channel
    trunks = []
    for start, end, side, step, count, names, high in SURVEY:
        rng = np.random.default_rng(1977 * start + side)
        for anchor in np.arange(start, end, step):
            row = anchor + rng.uniform(-.28, .28)
            if min(abs(row - waypoint) for _, waypoint, _ in WAYPOINTS) < 1.1:
                continue
            for i in range(count):
                d = (row + rng.uniform(-.28, .28)) * CELL
                y = coast.north - d
                name = names[rng.integers(len(names))]
                scale = rng.uniform(.72, 1.38)
                reach = TREES[name].radius * 70 * scale
                limit = coast.width * CELL - reach - 128
                centre = float(channel(d))
                # Seek the first dry step in from open water.
                for off in range(2112, 8300, 128):
                    x = centre + side * off
                    if abs(x) >= limit:
                        break
                    if coast.ground(x, y) < SEA + high:
                        continue
                    x += side * rng.uniform(82, 1470)
                    if abs(x) >= limit or off - 1.202 * reach <= CHANNEL + BEAM:
                        break
                    z = coast.ground(x, y)
                    if z < SEA + 8 or any(abs(coast.ground(x + a, y + b) - z) > 80 * scale
                                          for a, b in ((64, 0), (-64, 0), (0, 64), (0, -64))):
                        break
                    if any((x - px) ** 2 + (y - py) ** 2 < 239 ** 2 for px, py in trunks):
                        break
                    trunks.append((x, y))
                    yield objects[name], x, y, z - 6, rng.uniform(0, 360), scale
                    break
