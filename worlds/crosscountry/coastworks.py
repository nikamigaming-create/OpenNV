"""Working waterfronts. One set of dimensions drives near collision and distant silhouettes.

Local Z is metres above the tide. The pile toes extend below the channel bed.
The front of each structure faces north, towards a southbound pilot.
"""
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class Block:
    paint: str
    x: float
    y: float
    width: float
    depth: float
    low: float
    high: float
    solid: bool
    distant: bool


@dataclass(frozen=True)
class Column:
    paint: str
    x: float
    y: float
    radius: float
    top: float
    low: float
    high: float
    solid: bool


class Works:
    def __init__(self):
        self.blocks = []
        self.columns = []
        self.braces = []

    def box(self, paint, x, y, width, depth, low, high, *, solid=False, distant=True):
        if width <= 0 or depth <= 0 or low >= high:
            raise ValueError('Invalid box dimensions')
        self.blocks.append(Block(paint, x, y, width, depth, low, high, solid, distant))

    def column(self, paint, x, y, radius, low, high, *, top=None, solid=False):
        tip = radius if top is None else top
        if radius <= 0 or tip < 0 or low >= high:
            raise ValueError('Invalid column dimensions')
        self.columns.append(Column(paint, x, y, radius, tip, low, high, solid))

    def brace(self, start, end, radius=.08, paint='steel'):
        self.braces.append((paint, start, end, radius))

    def platform(self, width, depth, deck, material='concrete'):
        self.box(material, 0, 0, width, depth, deck - .8, deck, solid=True)
        for x in (1.1 - width / 2, width / 2 - 1.1):
            for y in (1.1 - depth / 2, depth / 2 - 1.1):
                self.column('concrete', x, y, .62, -16, deck - .75, solid=True)
            self.brace((x, 1.1 - depth / 2, deck - .8), (x, depth / 2 - 1.1, -2), .19, 'rust')

    @property
    def radius(self):
        return max([math.hypot(abs(p.x) + p.width / 2, abs(p.y) + p.depth / 2) for p in self.blocks]
                   + [math.hypot(p.x, p.y) + max(p.radius, p.top) for p in self.columns]
                   + [math.hypot(x, y) + r for _, a, b, r in self.braces for x, y, z in (a, b)])

    def build(self, kit):
        b = kit.Build()
        for p in self.blocks:
            x, y = p.width / 2, p.depth / 2
            b.box(p.paint, (p.x - x, p.y - y, p.low), (p.x + x, p.y + y, p.high), .04, solid=p.solid)
        for p in self.columns:
            profile = [(p.radius, p.low), (p.top, p.high)]
            if p.top:
                profile.append((0, p.high))
            b.turned(p.paint, profile, (p.x, p.y, 0), sides=16)
            if p.solid:
                w = min(p.radius, p.top) / math.sqrt(2)
                b.solid_box((p.x - w, p.y - w, p.low), (p.x + w, p.y + w, p.high))
        for paint, start, end, radius in self.braces:
            b.rod(paint, (start, end), radius, 7)
        return b

    def far(self, drawing):
        from . import distance as ink
        colours = dict(steel=ink.IRON, concrete=ink.CONCRETE, red=ink.BRICK, rust=ink.OXIDE,
                       letters=ink.WHITE, planks=ink.TIMBER, turquoise=ink.PINE, tar=ink.COAL,
                       lamplight=ink.SALT, yolk=ink.DUST, rubber=ink.BARK, hull=ink.STUCCO)
        for p in self.blocks:
            if p.distant:
                drawing.box(p.x * 70, p.y * 70, p.width * 35, p.depth * 35, p.low * 70, p.high * 70,
                            colours[p.paint])
        for p in self.columns:
            drawing.round(p.x * 70, p.y * 70, p.radius * 70, p.radius * 70,
                          p.low * 70, p.high * 70, colours[p.paint], max(.01, p.top / p.radius))


def crane():
    b = Works()
    b.platform(10, 10, 2.3)
    b.column('rust', 0, 0, 3.2, 2.3, 4.5, solid=True)
    b.box('yolk', 0, 0, 5, 5, 4.5, 16.5, solid=True)
    b.box('steel', 0, 0, 9, 7, 16.5, 17.6)
    b.box('rust', 1, 0, 5, 4, 17.6, 20.8)
    b.box('tar', 1, 2, 4.4, .22, 18.7, 20.15)
    b.box('yolk', 4.7, 0, 24, 2.2, 20.8, 22.2)
    b.box('concrete', -5.7, 0, 4, 3.6, 17, 20.8)
    for y in (-.9, .9):
        b.brace((-6, y, 22), (-1, y, 28), .17)
        b.brace((-1, y, 28), (16, y, 22), .16)
        b.brace((-1, y, 28), (2, y, 22), .25, 'yolk')
        for x in (12, 15):
            b.brace((x, y, 21), (x, y, 10), .055, 'tar')
    b.box('red', 13.5, 0, 5.2, 2.6, 7.5, 10)
    for n in range(10):
        b.box('rust', 11.25 + n * .5, 1.3, .11, .15, 7.62, 9.88, distant=False)
    return b


def black_shoals():
    b = Works()
    b.column('concrete', 0, 0, 6.8, -16, 2.8, top=5.4, solid=True)
    b.column('red', 0, 0, 4.5, 2.8, 7, top=4, solid=True)
    for section in range(5):
        r, h = 4 - .4 * section, 7 + 6 * section
        b.column('tar' if section % 2 == 0 else 'letters', 0, 0, r, h, h + 6, top=r - .4, solid=True)
        b.box('lamplight', 0, r - .2, .65, .27, h + 2, h + 3.55, distant=False)
    b.column('steel', 0, 0, 2, 37, 37.9, top=3.3)
    b.column('red', 0, 0, 3.3, 37.9, 38.3)
    b.column('lamplight', 0, 0, 1.53, 38.3, 41.5)
    b.column('tar', 0, 0, 2, 41.5, 43.7, top=.23)
    for i in range(12):
        a = i * math.pi / 6
        x, y = math.cos(a), math.sin(a)
        b.brace((x * 1.6, y * 1.6, 38), (x * 1.6, y * 1.6, 41.6))
        b.brace((x * 3, y * 3, 38), (x * 3, y * 3, 39.4), .05)
        b.brace((x * 3, y * 3, 39.4), (3 * math.cos(a + math.pi / 6), 3 * math.sin(a + math.pi / 6), 39.4), .05)
    return b


def trawler():
    b = Works()
    b.box('rust', 0, 0, 7.3, 18, -3, 1.3, solid=True)
    b.box('turquoise', 0, 0, 7.7, 18.6, 1.3, 2.5, solid=True)
    b.box('planks', 0, 0, 7.8, 19, 2.5, 2.8, solid=True)
    b.box('letters', 0, 4, 5.4, 6, 2.8, 6.5, solid=True)
    b.box('tar', 0, 4, 5.6, 6.2, 5, 6.15)
    b.box('red', 0, 4, 6, 6.6, 6.5, 6.85)
    b.column('tar', 0, .2, .53, 2.8, 8.4)
    b.column('rust', 0, -3, .22, 2.8, 13)
    for s in (-1, 1):
        b.brace((s * 2, -4, 3), (s * 11, -6, 10), .18, 'planks')
        b.brace((s * 11, -6, 10), (0, -3, 13), .065)
        for n in range(4):
            y = -8 + n * 4
            b.brace((s * 3.6, y, 2.8), (s * 3.98, y, 1.7), .06)
            b.column('yolk', s * 3.98, y, .33, 1.05, 1.78)

    return b


def salt_works():
    b = Works()
    b.platform(28, 10, 2)
    b.box('rust', 0, 0, 26, 8.2, 2, 7.6, solid=True)
    for n, x in enumerate((-9, -3, 3, 9)):
        b.column('concrete', x, 0, 2.86, 7.6, 21, solid=True)
        b.column('letters', x, 0, 2.9, 16, 18.9)
        b.column('turquoise', x, 0, 3.05, 21, 24, top=.52)
        b.box('tar', x, 4.1, 4.2, .2, 2, 6.1, distant=False)
        if n != 3:
            b.brace((x, 0, 24), (x + 6, 0, 24), .22, 'rust')
    b.box('planks', -9, 0, 4.3, 3.8, 22, 28, solid=True)
    b.box('red', -9, 0, 5, 4.5, 28, 28.7)
    b.box('lamplight', -9, 1.95, 3.5, .17, 26, 27, distant=False)
    b.brace((-8, 1.8, 25), (11, 5.1, 8.2), .45)
    return b


def bridge():
    """One cut-off span of the old trestle, complete with exposed rebar."""
    b = Works()
    for y in (-9, 9):
        b.box('concrete', 0, y, 10, 2.8, 9.2, 10.5)
        for s in (-1, 1):
            b.column('concrete', s * 3.4, y, 1.1, -16, 9.2, solid=True)
            b.column('rust', s * 3.4, y, 1.2, .15, .91)
    b.box('concrete', 0, 0, 11, 26, 11.85, 12.55, solid=True)
    b.box('tar', 0, 0, 10, 26, 12.55, 12.61)
    for s in (-1, 1):
        b.box('rust', 3 * s, 0, .88, 26.3, 10.5, 11.85)
        b.box('concrete', 5.05 * s, 0, .55, 26, 12.53, 13.4, solid=True)
        for n in range(4):
            b.brace((s * (1 + n), 13, 12.2), (s * (1.5 + n), 14 + .3 * n, 11.9 - .2 * n), .055, 'rust')
    for y in range(-10, 11, 5):
        b.box('yolk', 0, y, .2, 2.6, 12.61, 12.64, distant=False)
    b.box('steel', 4.9, -6, .19, .19, 13.35, 18.4)
    b.brace((4.9, -6, 18.4), (2.8, -6, 18.4))
    b.box('lamplight', 2.8, -6, .94, .43, 18, 18.38)
    return b


def launch():
    """A test article, still captive in the range's steel strongback."""
    b = Works()
    b.platform(20, 18, 4)
    b.box('tar', 2.6, 0, 7.5, 7.5, 4, 6, solid=True)
    for paint, low, high, radius, top in (
            ('rust', 6, 9, 2.8, 1.8), ('letters', 9, 27, 3, 3),
            ('tar', 27, 30, 3, 2.35), ('letters', 30, 42, 2.35, 2.35),
            ('red', 42, 43, 2.35, 2.35), ('letters', 43, 51, 2.35, .12)):
        b.column(paint, 2.6, 0, radius, low, high, top=top, solid=True)
    for x in (-8.5, -4.1):
        for y in (-2, 2):
            b.box('red', x, y, .58, .58, 4, 56, solid=True)
    for i in range(10):
        z = 4.5 + i * 5
        b.box('steel', -6.3, 0, 5.4, 5, z, z + .4)
        for s in (-1, 1):
            b.brace((-8.5, s * 2, z), (-4.1, s * 2, z + 5), .15, 'red')
            b.brace((-8.5, s * 2, z + 5), (-4.1, s * 2, z), .15, 'red')
        if i in (2, 5, 8):
            b.box('yolk', -2, 0, 4.3, 1.5, z, z + .8)
    b.box('red', -6.3, 0, 6, 5.4, 55, 56)
    b.column('steel', -6, 0, .14, 56, 62)
    b.column('lamplight', -6, 0, .31, 62, 62.7)
    return b


def hotel():
    """The top six floors of a flooded art deco beach hotel."""
    b = Works()
    b.box('concrete', 0, 0, 27, 13, -16, 3, solid=True)
    b.box('hull', 0, -1, 24, 11, 3, 22, solid=True)
    b.box('turquoise', 0, -1, 24.5, 11.5, 22, 23)
    b.box('letters', 0, 4.5, 6.1, 4.1, 3, 26, solid=True)
    b.box('turquoise', 0, 6.65, 3.9, .41, 2.9, 27.5)
    for x in (-1, 0, 1):
        b.box('lamplight', x, 6.93, .32, .3, 8, 28.5 - abs(x))
    for level in range(6):
        z = 3 + 3.1 * level
        for s in (-1, 1):
            b.box('tar', s * 7.5, 4.51, 8, .18, z + .84, z + 2.67, distant=False)
            b.box('turquoise', s * 12, -1, .19, 9.5, z + .72, z + 2.3, distant=False)
            b.box('letters', s * 7.74, 5, 9.3, 1.9, z, z + .32)
            for x in range(4, 12, 2):
                b.box('lamplight' if (level * 3 + x + s) % 5 == 1 else 'hull',
                      x * s, 4.61, .24, .22, z + .84, z + 2.67, distant=False)
    b.column('rust', -6, 0, 2.1, 23, 27.7)
    return b


def boathouse():
    b = Works()
    b.platform(14, 10, 1.1, 'planks')
    b.box('turquoise', 0, -1, 9.7, 6.2, 1.1, 4.8, solid=True)
    b.box('letters', 0, 0, 12, 8, 4.8, 5.2)
    b.box('red', 0, -1, 10, 6, 5.2, 6.2)
    for x in (-3.8, -2, 2, 3.8):
        b.box('lamplight', x, 2.14, 1.25, .2, 2.25, 3.85, distant=False)
        b.box('letters', x, 2.21, .1, .3, 2.25, 3.85, distant=False)
    b.box('planks', 0, 2.14, 1.5, .2, 1.1, 3.62)
    for s in (-1, 1):
        b.column('red', 5.5 * s, 3.56, .18, 1.1, 4.8, solid=True)
    b.column('letters', -5.5, 3.56, .12, 5.2, 11.4)
    b.box('yolk', -4.14, 3.56, 2.7, .06, 10.05, 11.4)
    return b


RECIPES = dict(PortCrane=crane, BlackShoals=black_shoals, Trawler=trawler, SaltWorks=salt_works,
               Trestle=bridge, Range=launch, Biscayne=hotel, SouthPier=boathouse)
