"""The structures visible from the grade, the tracks and the air.

One model per local industry. All dimensions in metres from its foundation.
The same coordinates produce the near model, collision and distant outline.
"""
from dataclasses import dataclass
from functools import lru_cache
import math

import numpy as np

from .coastworks import Works


class Mill(Works):
    def far(self, drawing):
        """Keep the structural steel that carries roofs, buckets and vanes."""
        from . import distance as ink
        super().far(drawing)
        metal = dict(steel=ink.IRON, rust=ink.OXIDE, yolk=ink.DUST, red=ink.BRICK,
                     concrete=ink.CONCRETE, letters=ink.WHITE, tar=ink.COAL, planks=ink.TIMBER)
        for paint, a, b, radius in self.braces:
            if radius < .16:
                continue
            axis = np.subtract(b, a, dtype=float)
            axis /= np.linalg.norm(axis)
            side = np.cross(axis, [0, 0, 1] if abs(axis[2]) < .9 else [0, 1, 0])
            side /= np.linalg.norm(side)
            up = np.cross(axis, side)
            section = [(i * side + j * up) * radius for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            rings = [[drawing.point(*((end + offset) * 70)) for offset in section] for end in (a, b)]
            drawing.profile(*rings, metal[paint], top=metal[paint])

    def stack(self, x, y, height, radius, paint='rust'):
        self.column(paint, x, y, radius, -.6, height, top=radius * .72, solid=True)
        self.column('tar', x, y, radius * .64, height, height + .04)
        for dz in (.2, 1.4):
            self.column('letters', x, y, radius * .86, height - dz - .55, height - dz)

    def hall(self, x, y, width, depth, top, paint='rust', bays=5):
        self.box('concrete', x, y, width + .6, depth + .6, -1.2, .6, solid=True)
        self.box(paint, x, y, width, depth, .6, top, solid=True)
        self.box('tar', x, y, width + .85, depth + .85, top, top + .34, solid=True)
        for sign in (1, -1):
            for i in range(bays):
                at = x + width * ((i + .5) / bays - .5)
                front = y + sign * depth / 2
                self.box('steel', at, front, width / bays * .79, .19, top - 2.2, top - .6, distant=False)
                self.box('turquoise' if i % 3 else 'tar', at, front + sign * .09,
                         width / bays * .71, .08, top - 2, top - .83, distant=False)
                self.box('rust', at, front + sign * .15, .12, .1, top - 2, top - .83, distant=False)

    def lattice(self, width, high, stages, paint='steel'):
        for x in (-width, width):
            for y in (-width, width):
                self.column(paint, x, y, .4, -.8, high, solid=True)
                for n in range(stages):
                    z, h = high * n / stages, high * (n + 1) / stages
                    self.brace((x, y, z), ((-x, y, h) if x == y else (x, -y, h)), .17, paint)
                    self.brace((x, y, h), ((-x, y, h) if x == y else (x, -y, h)), .2, paint)


def cable_head():
    """Black Cable quarry. A half-loaded bucket hangs over the ore bins."""
    b = Mill()
    b.lattice(2.4, 27, 4, 'rust')
    b.box('yolk', 0, 0, 7, 6.2, 25.3, 27.6)
    b.box('steel', .3, 0, 10, 3, 27.6, 28.1)
    b.box('tar', -3.5, 0, 2.1, 2.8, 28, 29.4)
    for side in (-1, 1):
        b.brace((-5, side, 28.1), (14.5, side, 15.1), .35, 'steel')
        b.brace((3, side, 28.1), (14.5, side, 15.1), .22, 'yolk')
        b.brace((11, side, 17.5), (11, side, 9), .09, 'tar')
    b.box('yolk', 11, 0, 3.1, 2.9, 7.6, 9.4)
    b.box('tar', 11, 0, 2.7, 2.6, 9.4, 9.7)
    b.hall(-7, 0, 7, 10, 6, 'steel', 3)
    for y in (-3.5, 0, 3.5):
        b.column('rust', 7, y, 1.65, -.4, 4.5, solid=True)
        b.column('tar', 7, y, 1.49, 4.5, 5, top=.1)
    return b


def water_tower():
    """Reservoir town. The dry tank has a striped shell and a spindly catwalk."""
    b = Mill()
    b.lattice(3, 19, 3)
    b.column('concrete', 0, 0, 1, -1, 19, solid=True)
    b.column('rust', 0, 0, 2.8, 16, 19, top=5.5)
    b.column('steel', 0, 0, 6.25, 18.9, 19.35)
    b.column('red', 0, 0, 5.5, 19.34, 22)
    b.column('letters', 0, 0, 5.5, 22, 24.7)
    b.column('red', 0, 0, 5.5, 24.7, 26)
    b.column('rust', 0, 0, 5.85, 26, 28, top=.37)
    b.column('tar', 0, 0, .42, 28, 28.7)
    for x in (-.47, .47):
        b.column('steel', x, 3.3, .06, 0, 19.2)
    for i in range(40):
        b.brace((-.47, 3.3, .42 + i * .46), (.47, 3.3, .42 + i * .46), .05)
    return b


def radio():
    """Relay Mesa. The dish points up and across the cut."""
    b = Mill()
    b.hall(0, -2, 12, 8, 4.5, 'concrete')
    b.column('concrete', 0, -2, 2.65, 4.5, 11, top=1.72)
    for x in (-1.6, 1.6):
        b.brace((x, -2, 10), (x, -1, 16), .62, 'yolk')
    centre = np.array([0., -1., 16.])
    up = np.array([0., -.6, .8])
    normal = np.array([0., .8, .6])
    focus = centre + normal * 9
    b.brace(centre, focus, .29, 'rust')
    b.box('red', *focus[:2], 1.6, 1.4, focus[2] - .7, focus[2] + .7)
    for r in (2, 5, 8, 10):
        rim = [centre + up * r * math.sin(i * math.pi / 8)
               + [r * math.cos(i * math.pi / 8), 0, 0] + normal * (.03 * r * r) for i in range(16)]
        for i, a in enumerate(rim):
            b.brace(a, rim[i - 1], .23 if r == 10 else .13, 'letters')
            if r == 10:
                b.brace(centre, a, .18, 'concrete')
                if not i % 4:
                    b.brace(a, focus, .09, 'steel')
    return b


def elevator():
    """High Plains grain elevator, paired batteries with one missing roof."""
    b = Mill()
    b.box('concrete', 0, 0, 21, 11, -1, .9, solid=True)
    for x in (-7.5, -2.5, 2.5, 7.5):
        for y in (-2.5, 2.5):
            b.column('concrete', x, y, 2.47, .85, 20, solid=True)
            broken = y > 0 and x == 7.5
            b.column('tar' if broken else 'rust', x, y, 2.53, 20, 20.1 if broken else 21.8, top=2.4 if broken else .42)
    b.box('steel', 0, 0, 20, 2.4, 20.2, 22.4)
    b.box('concrete', -5.3, -.3, 5.9, 6, 20.4, 30)
    b.box('red', -5.3, -.3, 6.4, 6.5, 30, 31.1)
    for i in range(4):
        b.box('turquoise', -7.4 + 1.39 * i, 2.71, 1, .2, 26.5, 28.4, distant=False)
    for x in (-9, 9):
        b.brace((x, -5.7, 0), (x, -5.7, 22), .21, 'rust')
    return b

def lookout():
    """A timber fire watch with braces, window bands and an open balcony."""
    b = Mill()
    b.lattice(2.55, 15, 3, 'planks')
    b.box('planks', 0, 0, 9.3, 8, 14.9, 15.26, solid=True)
    b.box('planks', 0, 0, 6, 5, 15.26, 16.4)
    b.box('turquoise', 0, 0, 6, 5, 16.4, 18.1)
    for x in (-3, -1, 1, 3):
        for y in (-2.5, 2.5):
            b.box('letters', x, y, .2, .2, 16.36, 18.1, distant=False)
    b.box('rust', 0, 0, 7.4, 6.4, 18.1, 18.6)
    b.column('steel', 2.5, -.9, .07, 18.6, 22.4)
    for y in (-3.85, 3.85):
        b.brace((-4.4, y, 16.32), (4.4, y, 16.32), .08)
        for x in (-4.4, -2.2, 0, 2.2, 4.4):
            b.brace((x, y, 15.26), (x, y, 16.38), .06)
    for z in range(0, 15, 5):
        sign = 1 if z % 2 else -1
        for x in (-.8, .8):
            b.brace((x, sign * 2.55, z), (x, -sign * 2.55, z + 5), .17, 'planks')
        for i in range(15):
            b.box('planks', 0, sign * (2.55 - .34 * i), 1.79, .4,
                  z + .18 + i / 3, z + .28 + i / 3, distant=False)
    return b


def levee_gates():
    """Flood control. One hanging gate, its neighbour in the raised position."""
    b = Mill()
    for x in (-11, 0, 11):
        b.box('concrete', x, 0, 2.6, 6, -2, 23, solid=True)
        b.box('red', x, 0, 3.2, 6.6, 22, 24)
    for x, height in ((-5.5, .1), (5.5, 9)):
        b.box('turquoise', x, 0, 8.4, 1.2, height, height + 9.5, solid=True)
        for dx in (-3.5, 3.5):
            b.brace((x + dx, 0, height + 9.5), (x + dx, 0, 22), .19)
        for i in range(5):
            b.box('rust', x, 0, 8.6, 1.7, height + 1 + i * 1.8, height + 1.31 + i * 1.8)
    b.box('steel', 0, 0, 25, 4, 20.5, 21.5)
    b.box('letters', -5, 0, 7, 3.8, 21.5, 25.4)
    b.box('tar', -5, 0, 7.3, 4.1, 25.4, 25.7)
    b.box('turquoise', -5, 1.92, 6.3, .15, 22.8, 24.7, distant=False)
    return b


def coke_ovens():
    """Workers clocked out for the last time at the twin battery."""
    b = Mill()
    b.hall(-2, 1, 19, 10, 9, 'red', 6)
    b.stack(10, -2.7, 42, 1.8, 'red')
    b.stack(10, 2.7, 31, 1.6, 'red')
    for x in (-9.5, -6.5, -3.5, -.5, 2.5, 5.5):
        b.box('tar', x, 6, 2.24, .6, .3, 4.9, solid=True)
        b.box('rust', x, 6.3, 2.08, .3, .6, 1.6, distant=False)
        b.column('rust', x, .8, .57, 9.34, 12)
    b.brace((-10.1, .8, 12), (10, .8, 12), .6, 'steel')
    b.brace((10, -2.7, 12), (10, 2.7, 12), .69, 'steel')
    return b


def apartments():
    """A roof tank above the open corner of a sheared-off housing block."""
    b = Mill()
    for x, width, levels in ((-5, 10, 9), (2.5, 5, 7), (7, 4, 3)):
        top = levels * 3.4
        b.box('concrete', x, -2, width, 7, -1, top, solid=True)
        for i in range(levels):
            z = i * 3.4
            b.box('concrete', x, .1, width, 11.8, z - .16, z + .1, solid=True)
            for offset in (-width / 2 + .25, width / 2 - .25):
                if i == levels - 1 and x > 0 and offset > 0:
                    continue
                b.box('concrete', x + offset, 4.7, .5, .7, z + .1, z + 3.28, solid=True)
            if (levels + i) % 4:
                b.box('red', x, 4.82, width, .4, z + .1, z + 1.2, solid=True)
            b.box('tar', x, 1.52, width * .78, .07, z + .1, z + 2.6, distant=False)
            b.box('turquoise', x, -5.51, width * .72, .14, z + 1.3, z + 2.74, distant=False)
        b.box('tar', x, 0, width + .18, 12, top - .15, top + .23, solid=True)
    b.column('rust', -6, -1.9, 2.3, 30.7, 35.5)
    b.column('tar', -6, -1.9, 2.6, 35.5, 36.8, top=.3)
    for x in (3.6, 5.3, 7.8):
        b.brace((x, 4, 10.4), (x + .4, 5.1, 13.5), .06, 'rust')
    return b


def wind_pump():
    """A twelve-vane prairie rotor with three vanes torn off."""
    b = Mill()
    b.lattice(1.35, 13, 4)
    b.brace((0, 0, 13), (0, -6, 14), .28)
    b.box('red', 0, -5, .26, 3.7, 12, 15.8)
    b.box('rust', 0, 0, 1.6, 4.8, 12.6, 14.2)
    for i in range(12):
        theta = i * math.pi / 6 + .22
        s, c = math.sin(theta), math.cos(theta)
        b.brace((0, 2.3, 13.4), (5.3 * c, 2.3, 13.4 + 5.3 * s), .095)
        if i in (0, 3, 4):
            continue
        for j in (-1, 0, 1):
            b.brace((2.8 * c, 2.3, 13.4 + 2.8 * s),
                    (5.3 * c + s * .46 * j, 2.3 + .06 * j, 13.4 + 5.3 * s - c * .46 * j),
                    .26, 'letters' if i % 2 else 'rust')
    return b


def depot():
    b = Mill()
    b.hall(-3, -1.5, 14, 7, 4.5, 'planks', 5)
    b.hall(7, -1.5, 6, 7, 7.8, 'red', 2)
    b.box('concrete', 0, 4.2, 23, 4.8, -.5, .37, solid=True)
    b.box('turquoise', -1, 4, 21, 5.2, 3.9, 4.3)
    for x in (-10, -6, -2, 2, 6):
        b.column('steel', x, 5.8, .19, .37, 3.9, solid=True)
    for x in (-6, 2):
        b.box('tar', x, 2.1, 1.6, .19, .37, 2.67, distant=False)
    return b


RECIPES = dict(QuarryCable=cable_head, PaintedTank=water_tower, RelayDish=radio, GrainBins=elevator,
               FireWatch=lookout, LeveeGates=levee_gates, LastShift=coke_ovens, RoofTank=apartments,
               WindPump=wind_pump, MailDepot=depot)

# Position along each survey in thousandths. The road and railway wind
# independently. W is outside the road, R is beyond the tracks and M looks
# both ways from inside the fork. Each turn faces the approaching traffic.
SITES = (
    (('MailDepot', 57, 'W', 147), ('QuarryCable', 155, 'W', 201), ('QuarryCable', 174, 'R', 137),
     ('PaintedTank', 393, 'M', 162), ('QuarryCable', 538, 'M', 15), ('WindPump', 742, 'W', 148),
     ('MailDepot', 875, 'R', 73)),
    (('PaintedTank', 85, 'W', 0), ('WindPump', 127, 'M', 72), ('LeveeGates', 323, 'R', 130),
     ('LeveeGates', 476, 'W', 85), ('MailDepot', 643, 'M', 152), ('PaintedTank', 659, 'M', 90),
     ('WindPump', 869, 'W', 30)),
    (('RelayDish', 97, 'M', 19), ('RelayDish', 110, 'R', -25), ('RelayDish', 126, 'M', 19),
     ('MailDepot', 356, 'R', 90), ('PaintedTank', 373, 'R', 20), ('RelayDish', 538, 'W', 55),
     ('WindPump', 712, 'M', 106), ('RelayDish', 905, 'R', 170)),
    (('WindPump', 51, 'W', 48), ('WindPump', 66, 'M', 51), ('WindPump', 81, 'R', 48),
     ('GrainBins', 241, 'M', 137), ('MailDepot', 259, 'R', 90), ('GrainBins', 421, 'W', 95),
     ('GrainBins', 438, 'W', 94), ('GrainBins', 454, 'W', 94), ('PaintedTank', 472, 'W', 25),
     ('WindPump', 635, 'M', 38), ('WindPump', 691, 'R', 36), ('GrainBins', 849, 'R', 174)),
    (('FireWatch', 72, 'R', 149), ('MailDepot', 205, 'W', 33), ('FireWatch', 310, 'M', 251),
     ('FireWatch', 483, 'W', 119), ('LeveeGates', 642, 'M', 41),
     ('MailDepot', 767, 'R', 83), ('FireWatch', 807, 'R', 106), ('FireWatch', 917, 'W', 206)),
    (('PaintedTank', 87, 'M', 170), ('LeveeGates', 242, 'M', 19), ('LeveeGates', 357, 'W', 56),
     ('LeveeGates', 480, 'R', 0), ('LeveeGates', 501, 'R', 18), ('MailDepot', 623, 'M', 270),
     ('GrainBins', 657, 'R', 160), ('LastShift', 808, 'W', 60), ('PaintedTank', 843, 'W', 120)),
    (('LastShift', 96, 'M', 122), ('QuarryCable', 118, 'R', 46), ('QuarryCable', 277, 'W', 82),
     ('FireWatch', 462, 'R', 183), ('LastShift', 565, 'M', 75), ('LastShift', 585, 'M', 75),
     ('LastShift', 604, 'M', 75), ('QuarryCable', 723, 'W', 119), ('MailDepot', 841, 'R', 75)),
    (('PaintedTank', 73, 'M', 52), ('RoofTank', 175, 'R', 92), ('RoofTank', 196, 'R', 70),
     ('RoofTank', 242, 'W', 190), ('RelayDish', 361, 'W', 155), ('MailDepot', 450, 'M', 82),
     ('RoofTank', 662, 'M', 143), ('RoofTank', 692, 'M', 61), ('RoofTank', 783, 'W', 124),
     ('LastShift', 845, 'W', 110), ('MailDepot', 918, 'R', 73)),
)


@dataclass(frozen=True)
class Site:
    name: str
    x: int
    y: int
    z: int
    yaw: int
    radius: int

    def place(self, objects, offset=0):
        return objects[self.name], self.x, self.y + offset, self.z, self.yaw, 1


@lru_cache
def radius(name):
    return math.ceil(RECIPES[name]().radius * 70)


def grade(t):
    """Reserve a level footing away from both drive envelopes and the seams."""
    out = []
    grid = np.arange(t.heights.shape[1]) * 128 + t.x0 - 128
    keep = ((abs(grid[None, :] - t.main[:, None]) <= 470)
            | (abs(grid[None, :] - t.rail_x[:, None]) <= 235)
            | (np.abs(t.axis[:, None]) >= t.r.bound - 1024))
    if t.r.bridge:
        keep |= np.abs(t.axis[:, None] - t.r.bridge) < 4096
    for name, along, side, turn in SITES[t.r.number - 1]:
        size = radius(name)
        pad = size + 192
        y = round(t.r.bound * (1 - along * .002) / 128) * 128
        rows = np.abs(t.axis - y) <= pad + 192
        # Leave space for the truck on either edge of its lane, the sign and
        # foundations, and the complete train, including the long overhangs.
        road, track = t.main[rows], t.rail_x[rows]
        if side == 'W':
            x = math.floor((road.min() - 935 - pad) / 128) * 128
        elif side == 'M':
            x = round((road.max() + track.min() + 480) / 256) * 128
            if x - pad < road.max() + 600 or x + pad > track.min() - 340:
                raise ValueError(f'{t.r.name} {name} {along} needs more space between lanes')
        else:
            x = math.ceil((track.max() + 605 + pad) / 128) * 128
        if abs(x) + pad >= 12288 or abs(y) + pad + 2048 >= t.r.bound:
            raise ValueError(f'{t.r.name} {name} {along} outside the survey')
        if t.r.bridge and abs(y - t.r.bridge) < 4900 + pad:
            raise ValueError(f'{t.r.name} {name} {along} inside a river bed')
        if any(math.hypot(x - p.x, y - p.y) < pad + p.radius + 400 for p in out):
            raise ValueError(f'Overlapping foundations near {t.r.name} {along}')
        # VHGT stores signed byte differences. Bound the cut by two cones
        # with a common flat top. The distance in grid steps changes by at
        # most one per edge, so clamping cannot introduce a larger jump.
        window = np.s_[np.searchsorted(t.axis, y - pad - 6144):np.searchsorted(t.axis, y + pad + 6144)]
        h = t.heights[window]
        fixed = keep[window].copy()
        fixed[[0, -1]] = True
        distances = np.hypot(grid[None, :] - x, t.axis[window, None] - y)
        steps = np.ceil(np.maximum(0, distances - pad) / 128).astype(np.int32)
        wanted = int(np.rint(np.median(h[distances <= size])))
        for slope in (10, 16, 24, 36, 54, 80, 112, 127):
            allowance = steps * slope
            low = int(np.max((h - allowance)[fixed]))
            high = int(np.min((h + allowance)[fixed]))
            if low <= high:
                floor = min(high, max(low, wanted))
                h[:] = np.clip(h, floor - allowance, floor + allowance)
                keep[window] |= steps == 0
                break
        else:
            raise ValueError(f'No safe foundation near {t.r.name} {along}')
        out.append(Site(name, x, y, 8 * floor, turn, size))
    t.normals = t.make_normals()
    return tuple(out)


def reserved(sites, x, y, margin):
    return any(abs(y - p.y) < p.radius + margin and math.hypot(x - p.x, y - p.y) < p.radius + margin
               for p in sites)
