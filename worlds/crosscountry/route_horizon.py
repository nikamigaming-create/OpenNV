"""Far shapes for the small-scale features of the through route.

Paving uses the same pivot, grade samples and sockets as the near mesh.
Every instance belongs to the exterior cell that streams its near object.
"""
from dataclasses import dataclass
import math

from . import seaway
from .atlas import ARC, GRADE, PATCHED, RAMP, WHOLE
from .distance import BARK, COAL, CONCRETE, GLASS, IRON, OXIDE, PINE, ROAD, TIMBER, WHITE


def cross_sections(base):
    """Pairs of left and right kerb points, in local space."""
    if base == ARC:
        # The origin of the 30 degree bend is the centre of the circle.
        # A chord through the pivot would run across the desert.
        for i in range(9):
            a = math.pi * i / 48
            x, y = -math.sin(a), -math.cos(a)
            yield (x * 1760, y * 1760, 0), (x * 2336, y * 2336, 0)
    else:
        rows = [(-1536 + 128 * i, z) for i, z in enumerate(GRADE)] if base == RAMP else [(-512, 0), (512, 0)]
        for x, z in rows:
            yield (x, -288, z), (x, 288, z)


@dataclass(frozen=True)
class Pavement:
    base: int

    def far(self, drawing):
        # Draw the crown and two worn shoulders. Edge skirts meet the
        # underlying relief even where the terrain mesh has decimated a ramp.
        before = None
        for left, right in cross_sections(self.base):
            row = []
            for t, rise in ((0, -52), (0, 0), (.083, 4), (.917, 4), (1, 0), (1, -52)):
                x, y, z = [a + (b - a) * t for a, b in zip(left, right)]
                row.append(drawing.point(x, y, z + rise))
            if before:
                for j, shade in enumerate((COAL, IRON, ROAD, IRON, COAL)):
                    drawing.face([before[j], row[j], row[j+1], before[j+1]], shade)
            before = row


# Width, depth and height above the footing in game units. The common NV
# plants are much smaller than the tall pines in the regional tree table.
SCRUB = {
    0x11650c: (64, 58, 124),
    0xe8b32: (43, 47, 95),
    0xec8d3: (81, 79, 110),
    0xec8d2: (122, 114, 157),
    0xe8aa1: (77, 74, 147),
    0xe8a9b: (66, 72, 166),
    0x155ad: (21, 25, 215),
}


@dataclass(frozen=True)
class Shrub:
    base: int

    def far(self, d):
        x, y, h = SCRUB[self.base]
        if self.base == 0x155ad:
            d.round(0, 0, 8, 7, -12, h, BARK, .24, (12, -3), 4)
            for sign in (-1, 1):
                d.round(0, 0, 5, 5, .53*h, .89*h, BARK, .22, (sign*x, sign*y), 3)
        elif self.base in (0xe8b32, 0xe8aa1, 0xe8a9b):
            d.round(0, 0, 7, 7, -8, h, BARK, .4, (4, 5), 4)
            for i in range(5):
                a = math.tau * i / 5
                d.round(0, 0, x*.27, y*.26, h*.22, h*(.67 + .085*(i % 3)),
                        PINE, .1, (math.cos(a)*x, math.sin(a)*y), 3, False)
        else:
            d.round(0, 0, .28*x, .27*y, -14, .48*h, BARK, .6, count=4)
            for i in range(3):
                a = i * math.tau / 3
                d.round(0, 0, x*.39, y*.4, .13*h, h*(.69+.14*i), PINE,
                        .76, (.61*x*math.cos(a), .61*y*math.sin(a)), 5)


@dataclass(frozen=True)
class Waymark:
    name: str

    def far(self, d):
        name = self.name
        if name in ('RedNun', 'GreenCan'):
            paint = OXIDE if name == 'RedNun' else PINE
            d.round(0, 0, 32, 32, -23, 28, paint, count=7)
            d.round(0, 0, 24, 24, 28, 68, paint, count=7)
            d.round(0, 0, 23, 23, 58, 78, WHITE, count=7)
            d.round(0, 0, 22, 22, 78, 133, paint, .16 if name == 'RedNun' else .98, count=7)
            d.round(0, 0, 6, 6, 133, 146, WHITE, count=4)
        elif name == 'Pier':
            d.box(0, 0, 350, 105, 0, 32, TIMBER)
            for x in (-329, -10, 329):
                for side in (-1, 1):
                    d.round(x, side*99, 10, 10, -770, 68, BARK, count=4)
        elif name == 'Light':
            d.round(0, 0, 280, 280, -910, 154, CONCRETE, .85, count=12)
            for i in range(6):
                r = (3.15 - .26*i)*70
                d.round(0, 0, r, r, 140+210*i, 350+210*i,
                        OXIDE if i % 2 else WHITE, (r-18.2)/r, count=12)
            d.round(0, 0, 178, 178, 1400, 1465, IRON, count=12)
            d.round(0, 0, 94, 94, 1465, 1626, GLASS, count=10)
            d.round(0, 0, 116, 116, 1626, 1753, OXIDE, .08, count=10)
        elif name == 'Gangway':
            run = seaway.GANGWAY_END - seaway.GANGWAY_START
            rise = seaway.GANGWAY_TOP - seaway.GANGWAY_FOOT
            for centre, width, lo, hi, paint in ((0, 140, -15, 0, TIMBER),
                                                 (-131, 5, 56, 65, IRON), (131, 5, 56, 65, IRON)):
                def ring(z):
                    return [d.point(centre + x*width, y*run/2, z+y*rise/2)
                            for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                d.profile(ring(lo), ring(hi), paint, paint)
        elif name == 'GuardRail':
            d.box(0, 0, 8, 124, 15, 53, IRON)
            d.box(0, 0, 11, 7, -53, 44, CONCRETE)
        else:
            for side in (-1, 1):
                d.box(side*92, 3, 6, 6, -50, 232, IRON)
            d.box(0, -4, 129, 3, 103, 233, PINE if name.startswith('Gate') else GLASS)
            d.box(0, -8, 102, 1, 157, 170, WHITE)


def structures(objects):
    result = {i: Pavement(i) for i in (ARC, WHOLE, PATCHED, RAMP)}
    result.update({i: Shrub(i) for i in SCRUB})
    result[0x23829] = Waymark('GuardRail')
    for name, base in objects.items():
        if name in ('Gangway', 'GreenCan', 'RedNun', 'Light', 'Pier') or name.startswith(('Gate', 'Next', 'Chart')):
            result[base] = Waymark(name)
    return result
