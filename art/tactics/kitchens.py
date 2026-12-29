"""What the kitchens, bars and bathrooms of Fallout Tactics are fitted with: white goods, freezers, bars, tubs and a sink."""
import math

from mathutils import Vector

from landmarks import around, on_ring
from machines import hose
from scenery import model
from shapes import METRES, turned
from wrecks import put

AHEAD = turned(90, 'X')
ENAMEL, WORN = 'enamel_rusty', 'rust'


class Leaf:
    """A door, lid or drawer in its own frame: X runs from its hinge and Z goes up. A door hung on its right side has its outside along Y."""

    def __init__(self, s, hinge, turn):
        self.s, self.hinge, self.turn = s, Vector(hinge), turn

    def at(self, *spot):
        return self.hinge + self.turn @ Vector(spot)

    def block(self, centre, size, stuff, edge=.05, worn=None):
        self.s.block(self.at(*centre), size, stuff, edge, self.turn, worn)


def rags(s, middle, reach, high, stuffs, count=5):
    """Clothes left in a heap."""
    middle = Vector(middle)
    for at in range(count):
        angle = s.chance.uniform(0, math.tau)
        s.stone(on_ring(middle, angle, reach * .4, middle.z + high * at / count), (reach, reach * .8, high * .7), s.chance.choice(stuffs), .45, 2)


# ---- white goods -------------------------------------------------------------------------------------------------------

def carcase(s, wide, deep, high, paint, worn):
    """The body of a machine: its plinth, its sides worn to rust along the edges and a top that sits on them."""
    s.block((wide / 2, deep / 2, .14), (wide - .2, deep - .2, .28), 'steel_dark', .03)
    s.block((wide / 2, deep / 2, high / 2 + .08), (wide, deep, high - .3), paint, .09, None, worn)
    s.block((wide / 2, deep / 2, high - .1), (wide + .06, deep + .06, .22), paint, .08, None, worn)


def drum_mouth(s, middle, radius, bright):
    """The round mouth of a washing machine with the holed steel drum behind it."""
    middle = Vector(middle)
    s.drum(middle, [(0, radius * 1.24), (.07, radius * 1.24), (.12, radius * 1.1), (.05, radius), (-.02, radius * .98)], bright, 26, AHEAD)
    s.drum(middle + Vector((0, -.02, 0)), [(0, radius * .98), (.02, radius * .97)], 'black', 26, AHEAD)
    for ring in (.45, .75):
        for angle in around(round(ring * 16)):
            s.box(middle + Vector((math.cos(angle) * radius * ring, -.05, math.sin(angle) * radius * ring)), (.05, .02, .05), 'steel')


def knobs(s, x0, x1, y, z, count, stuff='iron_pale'):
    for at in range(count):
        x = x0 + (x1 - x0) * (at + .5) / count
        s.drum((x, y, z), [(0, .15), (.05, .15), (.07, .1), (.18, .09)], stuff, 12, AHEAD)


@model(('washer', 'ajar'), ('washer_open', 'open'), ('dryer', 'wide'), ('dryer_clothes', 'clothes'), ('dryer_askew', 'askew'))
def washer(s, door, paint=ENAMEL, worn=WORN):
    """A washing machine or dryer whose door stands open: 3, 3 and 4. The wide door reaches out beside it."""
    s.foot = (1.5, 1.5)
    carcase(s, 2.9, 2.9, 3.9, paint, worn)
    drum_mouth(s, (1.45, -.02, 1.95), .82, 'iron_pale')
    s.block((1.45, -.03, 3.42), (2.6, .1, .5), paint, .04, None, worn)
    knobs(s, 1.5, 2.6, -.08, 3.42, 3)
    s.box((.75, -.09, 3.42), (.8, .03, .22), 'black')
    if door in ('ajar', 'open'):
        leaf = Leaf(s, (2.45, -.1, 1.95), turned({'ajar': 205, 'open': 278}[door]))
        turn = leaf.turn @ turned(-90, 'X')
        s.drum(leaf.at(.95, 0, 0), [(-.12, .8), (-.06, 1), (.1, 1), (.16, .9), (.16, .66), (.06, .6)], 'iron_pale', 24, turn)
        s.drum(leaf.at(.95, 0, 0), [(-.3, .3), (-.24, .5), (-.1, .64), (.05, .6)], 'glass_dirty', 20, turn)
        leaf.block((1.8, .18, 0), (.14, .14, .5), 'steel_dark')
        if door == 'open':
            rags(s, (1.45, -.16, 1.5), .75, .5, ('cloth_white', 'cloth_blue', 'cloth'), 4)
        return
    hinge, turn = {'wide': ((2.85, -.1, 1.75), turned(-8)), 'clothes': ((2.85, -.08, 1.75), turned(-78)), 'askew': ((2.8, -.15, 1.5), turned(-32) @ turned(24, 'Y'))}[door]
    leaf = Leaf(s, hinge, turn)
    leaf.block((1.2, 0, 0), (2.3, .22, 2.5), paint, .08, worn)
    leaf.block((1.2, -.13, 0), (1.9, .06, 2.1), 'iron_pale')
    s.drum(leaf.at(1.2, -.14, 0), [(0, .72), (.1, .66), (.12, .3)], 'steel', 20, turn @ AHEAD)
    leaf.block((2.1, .16, 0), (.12, .16, .7), 'steel_dark')
    if door == 'clothes':
        rags(s, (1.4, -.2, 1.5), .8, .7, ('cloth_white', 'cloth', 'cloth_white'), 6)
        s.sheet([[(1.05 + c * .22 + .05 * math.sin(r), -.32 - .1 * math.sin(r * .9 + c), 1.5 - r * .2) for c in range(5)] for r in range(7)], .05, 'cloth_white')


@model(('oven', ENAMEL, WORN))
def oven(s, paint, worn):
    """A broad oven with a window in its door, its top gone to rust: 5, 3 and 4."""
    s.foot = (2.5, 1.5)
    carcase(s, 4.9, 2.9, 3.9, paint, worn)
    s.block((2.45, 1.45, 4.02), (4.5, 2.5, .05), worn, .02)
    for x in (1.3, 3.6):
        for y in (.85, 2.1):
            s.drum((x, y, 4.03), [(0, .52), (.04, .52), (.06, .44), (.03, .4)], 'steel_dark', 18)
            for turn in range(3):
                s.drum((x, y, 4.05), [(0, .12 + turn * .1), (.03, .12 + turn * .1), (.03, .08 + turn * .1), (0, .08 + turn * .1)], 'iron', 16)
    s.block((2.45, -.08, 1.75), (4.1, .2, 2.5), paint, .07, None, worn)
    s.block((2.45, -.2, 1.65), (3, .08, 1.5), 'steel_dark', .05)
    s.box((2.45, -.25, 1.65), (2.6, .03, 1.15), 'glass_dirty')
    for x in (1.1, 3.8):
        s.block((x, -.28, 2.72), (.16, .3, .16), 'steel', .03)
    s.rod([(.95, -.42, 2.72), (3.95, -.42, 2.72)], .08, 'steel', 8)
    knobs(s, .5, 4.4, -.04, 3.4, 5, 'steel_dark')


@model(('fridge_open', ENAMEL, WORN))
def fridge(s, paint, worn, reach=172):
    """A tall refrigerator with its door thrown right back: 4, 4 and 8. The door reaches out beside it."""
    s.foot = (2, 2)
    wide, deep, high, wall = 3, 3.3, 7.9, .26
    s.block((wide / 2, deep / 2, .16), (wide - .2, deep - .3, .32), 'steel_dark', .03)
    s.block((wide / 2, deep - wall / 2, high / 2 + .1), (wide, wall, high - .2), paint, .06, None, worn)
    for x in (wall / 2, wide - wall / 2):
        s.block((x, deep / 2, high / 2 + .1), (wall, deep, high - .2), paint, .08, None, worn)
    for z, thick in ((.4, .4), (high - .15, .32)):
        s.block((wide / 2, deep / 2, z), (wide, deep, thick), paint, .08, None, worn)
    inner = 'porcelain_grey'
    s.box((wide / 2, deep - wall - .04, high / 2), (wide - wall * 2, .06, high - .7), inner)
    for x in (wall + .03, wide - wall - .03):
        s.box((x, deep / 2 + .1, high / 2), (.06, deep - .4, high - .7), inner)
    s.block((wide / 2, 1.8, 6.2), (wide - wall * 2, 2.4, .12), inner, .03)
    s.block((wide / 2, .75, 6.8), (wide - wall * 2 - .1, .08, 1), 'iron_pale', .03)
    for z, tilt in ((4.9, 0), (3.7, 9), (2.5, 0)):
        turn = turned(tilt, 'Y')
        for at in range(9):
            s.rod([Vector((wide / 2, 0, z)) + turn @ Vector((-1.15 + at * .2875, y, 0)) for y in (.5, 2.8)], .03, 'steel', 5)
        for y in (.5, 2.8):
            s.rod([Vector((wide / 2, y, z)) + turn @ Vector((x, 0, 0)) for x in (-1.2, 1.2)], .04, 'steel', 5)
    s.block((wide / 2, 1.6, 1.1), (2.2, 2, .9), 'iron_pale', .06)
    leaf = Leaf(s, (wide - .05, -.1, .7), turned(reach - 180))
    leaf.block((1.5, 0, 3.55), (2.9, .24, 7), paint, .09, worn)
    leaf.block((1.5, -.16, 3.55), (2.5, .12, 6.5), inner, .05)
    for z in (.9, 2.4, 3.9, 5.4):
        leaf.block((1.5, -.42, z), (2.3, .5, .08), inner, .02)
        leaf.block((1.5, -.64, z + .28), (2.3, .06, .28), 'iron_pale', .02)
    leaf.block((2.7, .24, 3.6), (.12, .24, 1.3), 'steel')


@model()
def goods_stack(s):
    """Rusted white goods piled up into a wall: a refrigerator, an oven on it, and washers and dryers beside them: 9, 4 and 12."""
    s.foot = (4.5, 2)
    paint, worn = 'enamel_burnt', 'rust_dark'
    put(s, _bare(fridge), (paint, worn, 160), (.1, .4, 0))
    put(s, _bare(oven), (paint, worn), (-.2, .7, 7.75), turned(5), .92)
    put(s, _bare(washer), ('askew', paint, worn), (5.6, .9, 0), None, 1.02)
    put(s, _bare(washer), ('ajar', paint, worn), (5.4, 1, 3.95), turned(-4))
    put(s, _bare(washer), ('ajar', paint, worn), (5.5, .8, 7.85), turned(3))


def _bare(make):
    """The maker without the spot it stands on, for use inside another thing."""
    def made(s, *given):
        make(s, *given)
        s.foot = None
    return made


@model(('freezer', 'shut'), ('freezer_open', 'open'), ('freezer_bare', 'gone'))
def freezer(s, lid):
    """A chest freezer: 8, 4 and 4. Its lid is shut, stands open or is gone, and then its white cells show."""
    s.foot = (4, 2)
    paint, inner, wall = 'enamel_grey', 'porcelain', .28
    s.block((4, 2, .15), (7.6, 3.6, .3), 'steel_dark', .03)
    if lid == 'shut':
        s.block((4, 2, 1.95), (7.9, 3.9, 3.4), paint, .1, None, WORN)
        s.box((4, 2, 3.68), (7.8, 3.8, .08), 'black')
        s.block((4, 2, 3.87), (8, 4, .36), paint, .12, None, WORN)
        for x in (1.4, 6.6):
            s.block((x, 3.98, 3.7), (.5, .14, .5), 'steel', .03)
    else:
        for y in (wall / 2 + .05, 3.95 - wall / 2):
            s.block((4, y, 2), (7.9, wall, 3.5), paint, .08, None, WORN)
        for x in (wall / 2 + .05, 7.95 - wall / 2):
            s.block((x, 2, 2), (wall, 3.9, 3.5), paint, .08, None, WORN)
        s.box((4, 2, .9), (7.4, 3.4, .1), inner)
        for y in (.38, 3.62):
            s.box((4, y, 2.3), (7.3, .05, 2.8), inner)
        for x in (.38, 7.62):
            s.box((x, 2, 2.3), (.05, 3.2, 2.8), inner)
        for x in (2.2, 4, 5.8):
            s.block((x, 2, 2.2), (.12, 3.2, 2.6), inner, .03)
        s.block((4, 2, 2.1), (7.2, .12, 2.3), inner, .03)
    if lid == 'open':
        leaf = Leaf(s, (0, 3.95, 3.75), turned(-52, 'X'))
        leaf.block((4, -2, .16), (8, 4, .34), paint, .12, WORN)
        leaf.block((4, -2, -.06), (7.3, 3.3, .12), inner, .05)
    s.block((-.02, 1.7, 1.9), (.1, 1.9, 2), paint, .04, None, WORN)
    s.block((-.12, 2.35, 1.9), (.14, .14, .5), 'steel_dark', .03)
    s.block((1.55, .02, 1.9), (1.3, .1, 1.2), 'steel_dark', .03)
    for at in range(6):
        s.box((1.55, -.05, 1.42 + at * .19), (1.1, .06, .09), 'iron', turned(28, 'X'))
    s.stone((3.4, .02, 2.9), (.14, .1, .14), 'steel', 0, 1)


# ---- bars ---------------------------------------------------------------------------------------------------------------

STONE, PANEL, INSIDE = 'counter_stone', 'bar_wood', 'wood_dark'


def glass(s, spot, tall=.45):
    s.drum(spot, [(0, .11), (.04, .13), (tall, .16), (tall, .13), (.08, .1)], 'glass_dirty', 10)


def bottle(s, spot, stuff='glass_green', tall=1.1):
    s.drum(spot, [(0, .15), (.04, .18), (tall * .58, .18), (tall * .74, .08), (tall * .95, .07), (tall, .09)], stuff, 10)


def till(s, spot, turn=None):
    """An old cash register with its keys and its number board."""
    spot, turn = Vector(spot), turn or turned(0)
    s.block(spot + turn @ Vector((0, 0, .2)), (1.7, 1.6, .4), 'gun_black', .06, turn)
    s.block(spot + turn @ Vector((0, .35, .62)), (1.5, .9, .7), 'gun_black', .12, turn)
    s.block(spot + turn @ Vector((0, .5, 1.05)), (1.2, .4, .4), 'gun_black', .08, turn)
    s.box(spot + turn @ Vector((0, .29, 1.08)), (1, .03, .22), 'ad_cream', turn)
    for row in range(3):
        for at in range(5):
            s.box(spot + turn @ Vector((-.52 + at * .26, -.55 + row * .22, .46 + row * .08)), (.15, .13, .09), 'iron_pale', turn)
    s.rod([spot + turn @ Vector(p) for p in ((.8, .3, .7), (1, .2, .9), (1, 0, 1.2))], .05, 'steel', 6)


def bar_load(s, load, wide):
    top = 5
    if load == 'bottles':
        for x, y, tall in ((1, 3.6, 1.6), (1.5, 4.1, 1.8), (1.9, 3.3, 1.2), (4.7, 4.2, 1.5)):
            bottle(s, (x, y, top), 'glass_brown', tall)
    elif load == 'spilt':
        s.stone((3.4, 2.8, top), (1.7, 1.1, .1), 'yellow_faded', .5, 2, foot=top)
        s.rod([(3, 3.4, top + .14), (3.5, 3.6, top + .14)], .14, 'glass_dirty', 10)
        glass(s, (2.3, 3.6, top))
    elif load == 'till':
        till(s, (3, 3, top))
    elif load == 'glasses':
        for x, y in ((1.7, 2), (2.6, 3.4), (3.9, 3.9), (4.3, 3.6), (4.6, 4.2)):
            glass(s, (x, y, top))
    elif load == 'drinks':
        for x, y in ((2.2, 2.6), (3.2, 3.8), (4.8, 4)):
            glass(s, (x, y, top))
        bottle(s, (3.8, 3.2, top))


@model(('bar_6', 6), ('bar_6_bottles', 6, 'bottles'), ('bar_6_spilt', 6, 'spilt'), ('bar_6_till', 6, 'till'), ('bar_6_glasses', 6, 'glasses'), ('bar_6_drinks', 6, 'drinks'), ('bar_4', 4), ('bar_1', 1))
def bar(s, wide, load=None):
    """A length of a bar under a stone top: 6, 4 or 1 wide, 5 deep and 5 high. Its shelves look along -Y."""
    s.foot = (wide / 2, 2.5)
    s.block((wide / 2, 2.5, 4.78), (wide, 5, .44), STONE, .08)
    s.box((wide / 2, 4.3, 2.3), (wide, .3, 4.6), PANEL)
    boards = max(1, round(wide / .75))
    for at in range(boards):
        s.block(((at + .5) * wide / boards, 4.5, 2.4), (wide / boards - .03, .14, 4), PANEL, .03)
    s.block((wide / 2, 4.62, .25), (wide, .24, .5), PANEL, .06)
    s.block((wide / 2, 4.6, 4.42), (wide, .3, .28), PANEL, .08)
    s.box((wide / 2, 2.4, .3), (wide, 3.8, .6), PANEL)
    s.block((wide / 2, .5, .62), (wide, .34, .2), PANEL, .06)
    if wide > 1:
        for x in (.2, wide - .2):
            s.block((x, 2.4, 2.5), (.36, 3.9, 4.2), PANEL, .05)
        s.box((wide / 2, 4.1, 2.5), (wide - .4, .1, 4), INSIDE)
        for z in (2, 3.4):
            s.block((wide / 2, 2.5, z), (wide - .7, 3.3, .18), PANEL, .04)
        for x, z in ((wide * .3, 2.1), (wide * .45, 2.1), (wide * .7, .62), (wide * .6, 3.5)):
            bottle(s, (x, 1.8, z), s.chance.choice(('glass_brown', 'glass_green', 'glass_dirty')), 1)
    else:
        s.block((.5, 2.4, 2.5), (1, 3.8, 4.2), PANEL, .05)
    bar_load(s, load, wide)


@model()
def bar_corner(s):
    """The rounded corner of the bar: 5, 5 and 5."""
    s.foot = (2.5, 2.5)
    steps = 14

    def wedge(profile, stuff):
        """A quarter turn about the far corner: pairs of a height and a radius."""
        rings = [s.add((5 - math.cos(a) * r, 5 - math.sin(a) * r, h) for a in (math.pi / 2 * i / steps for i in range(steps + 1))) for h, r in profile]
        run = 0
        for (one, two), ((low, a), (high, b)) in zip(zip(rings, rings[1:]), zip(profile, profile[1:])):
            far = run + (abs(high - low) + abs(a - b)) * METRES
            for i in range(steps):
                s.face((one + i, one + i + 1, two + i + 1, two + i), stuff, [(run, i * .14), (run, i * .14 + .14), (far, i * .14 + .14), (far, i * .14)], True)
            run = far
        for ring, (height, _), up in ((rings[-1], profile[-1], True), (rings[0], profile[0], False)):
            corners = [ring + i for i in range(steps + 1)] + [s.add([(5, 5, height)])]
            s.face(corners if up else corners[::-1], stuff, [((s.points[c].x) * METRES, s.points[c].y * METRES) for c in (corners if up else corners[::-1])])

    wedge([(0, 4.5), (.5, 4.5), (.58, 4.4), (.6, 4.2), (1.7, 4.2), (1.74, 4.4), (1.95, 4.45), (2.1, 4.4), (2.14, 4.2), (3.1, 4.2), (3.14, 4.4), (3.3, 4.45), (3.5, 4.4), (3.54, 4.2), (4.2, 4.2), (4.3, 4.45), (4.56, 4.5)], PANEL)
    wedge([(4.56, 4.7), (4.6, 4.92), (4.68, 5), (4.92, 5), (5, 4.92)], STONE)


@model(('till_desk_long', 'long'), ('till_desk_corner', 'corner'), ('till_desk_end', 'end'))
def till_desk(s, form):
    """A shop's counter of battered red wood with open shelves behind and a till on it: 12, or 15 with its wing, or the wing alone."""
    wide, deep, start = {'long': (12, 4, 0), 'corner': (15, 7, 3), 'end': (4, 6, 0)}[form]
    s.foot = (wide / 2, deep / 2)
    red, side = 'wood_red', 'wood_worn'
    if form == 'end':
        s.block((2, 3, 2.78), (4, 6, .3), red, .06)
        s.block((2, 3, 1.35), (3.7, 5.7, 2.6), side, .05)
        for at in range(5):
            s.block((.12, .8 + at * 1.1, 1.35), (.1, 1, 2.4), side, .03)
            s.block((3.88, .8 + at * 1.1, 1.35), (.1, 1, 2.4), side, .03)
        return
    y0 = deep - 4
    s.block((wide / 2, y0 + 2, 2.78), (wide, 4, .3), red, .06)
    s.box((wide / 2, deep - .3, 1.35), (wide - .2, .3, 2.6), side)
    s.box(((wide + start) / 2, y0 + 2, .15), (wide - start - .2, 3.6, .3), side)
    bays = round((wide - start) / 3)
    for at in range(bays + 1):
        s.block((start + .2 + at * (wide - start - .4) / bays, y0 + 2, 1.4), (.26, 3.7, 2.5), side, .04)
    for at in range(bays):
        if at % 2 == 0:
            s.block((start + .2 + (at + .5) * (wide - start - .4) / bays, y0 + 2.1, 1.45), ((wide - start) / bays - .3, 3.3, .16), side, .03, turned(s.chance.uniform(-3, 3), 'Y'))
    if form == 'corner':
        s.block((2, 2, 2.78), (4, 4.4, .3), red, .06)
        s.block((2, 1.8, 1.35), (3.7, 3.4, 2.6), side, .05)
        s.block((2, 5, 1.35), (3.7, 3.4, 2.6), side, .05)
    till(s, (wide * .55, y0 + 2.1, 2.93))


# ---- bathrooms ----------------------------------------------------------------------------------------------------------

def long_ring(s, middle, wide, long, high, steps=9):
    """The corners of a ring with two straight sides and round ends. It is long along Y."""
    straight, radius = (long - wide) / 2, wide / 2
    out = [(math.cos(a) * radius, math.sin(a) * radius + straight) for a in (math.pi * i / steps for i in range(steps + 1))]
    out += [(math.cos(a) * radius, math.sin(a) * radius - straight) for a in (math.pi + math.pi * i / steps for i in range(steps + 1))]
    return s.add((middle[0] + x, middle[1] + y, high) for x, y in out), len(out)


def skin(s, rings, count, stuff, smooth=True):
    """Joins rings of the same count from below to above, or from outside to inside."""
    for at, (one, two) in enumerate(zip(rings, rings[1:])):
        for i in range(count):
            t = (i + 1) % count
            s.face((one + i, one + t, two + t, two + i), stuff, [(i * .12, at * .15), (i * .12 + .12, at * .15), (i * .12 + .12, at * .15 + .15), (i * .12, at * .15 + .15)], smooth)


def puddle(s, middle, wide, long, stuff='slime'):
    """What has run over the floor, with a ragged edge."""
    count, first = 40, None
    seed = s.chance.random() * 9
    points = [(middle[0] + math.cos(a) * wide / 2 * k, middle[1] + math.sin(a) * long / 2 * k, .04) for a in around(count) for k in [1 + .16 * math.sin(a * 5 + seed) + .1 * math.sin(a * 11 + seed * 2)]]
    first = s.add(points)
    s.face(range(first, first + count), stuff, [(x * METRES, y * METRES) for x, y, _ in points])


@model(('tub',), ('tub_full', True), ('tub_shower', True, True))
def tub(s, full=False, shower=False):
    """An iron bath on clawed feet with its taps at the front end: 4, 10 and 3. Full, it has run over; one has a shower on a bent pipe."""
    s.foot = (2, 5)
    middle = (2, 5.2)
    outside = [(.7, 1.5, 6), (.85, 2.3, 7.2), (1.4, 3, 8.3), (2.3, 3.4, 8.9), (2.75, 3.5, 9)]
    rim = [(2.78, 3.75, 9.25), (2.9, 3.85, 9.35), (3.02, 3.75, 9.25), (3, 3.4, 8.9)]
    inside = [(2.6, 3.2, 8.7), (1.6, 2.8, 8), (1.1, 2.1, 7)]
    rings = [long_ring(s, middle, wide, long, z) for z, wide, long in outside + rim + inside]
    skin(s, [r for r, _ in rings], rings[0][1], 'bath_iron')
    first, count = rings[0]
    s.face([first + i for i in reversed(range(count))], 'bath_iron')
    first, count = rings[-1]
    s.face([first + i for i in range(count)], 'bath_iron')
    for x in (.9, 3.1):
        for y in (2.4, 8):
            out = 1 if x > 2 else -1
            s.rod([(x - out * .2, y, 1.1), (x + out * .25, y, .8), (x + out * .2, y, .35), (x + out * .45, y, .12)], [.24, .2, .13, .2], 'rust', 7)
    if full:
        first, count = long_ring(s, middle, 3.3, 8.8, 2.62)
        s.face([first + i for i in range(count)], 'slime', [(s.points[first + i].x * METRES, s.points[first + i].y * METRES) for i in range(count)])
        puddle(s, (2, 4.6), 5.6, 10.5)
    for x in (1.5, 2.5):
        hose(s, [(x, .3, 0), (x, .25, 2.2), (x, .3, 3.3), (x, .75, 3.5), (x, 1, 3.2)], .12, 'rust')
        s.drum((x, .3, 3.4), [(0, .1), (.2, .1), (.22, .2), (.3, .2)], 'copper_worn', 8)
        s.drum((x, .3, 0), [(0, .3), (.08, .28), (.14, .14)], 'rust', 10)
    if shower:
        hose(s, [(4.2, 9.4, 0), (4.3, 9.4, 2), (3.9, 9.7, 3.6), (4.3, 9.5, 5), (4.2, 9.4, 8), (3.7, 9, 8.6), (2.9, 8.2, 8.5)], .11, 'rust')
        s.drum((2.8, 8.1, 8.2), [(0, .55), (.1, .55), (.3, .2), (.4, .12)], 'rust', 14)
        s.rod([(4.3, 9.4, 3.4), (3.6, 9.2, 3), (3.9, 9, 2.2), (3.4, 8.9, 1.9)], .08, 'rust', 6)


@model(('corner_bath',), ('corner_bath_full', True))
def corner_bath(s, full=False):
    """A stone bath built into a corner, round toward the room: 9, 9 and 3. Full, it has run over its front."""
    s.foot = (4.5, 4.5)
    count, middle, stuff = 48, Vector((5, 5)), 'bath_stone'

    def reach(angle):
        """How far the outer edge lies from the middle: two walls and the quarter turn between them."""
        way, low = Vector((math.cos(angle), math.sin(angle))), 0
        high = 12
        for _ in range(24):
            half = (low + high) / 2
            p = middle + way * half
            inside = p.x <= 9 and p.y <= 9 and (Vector((9, 9)) - p).length <= 9
            low, high = (half, high) if inside else (low, half)
        return low

    def basin(angle):
        """The hollow, with a seat left standing in the corner."""
        return min(3.3, reach(angle) - .55) - 1.1 * max(0, math.cos(angle - math.pi / 4)) ** 6

    ring = lambda far, high: s.add((middle.x + math.cos(a) * far(a), middle.y + math.sin(a) * far(a), high) for a in around(count))
    rings = [ring(reach, 0), ring(reach, 2.75), ring(lambda a: reach(a) - .12, 2.95), ring(lambda a: basin(a) + .25, 3), ring(basin, 2.9), ring(lambda a: basin(a) * .92, 1.6), ring(lambda a: basin(a) * .75, .8)]
    skin(s, rings, count, stuff, False)
    s.face([rings[-1] + i for i in range(count)], stuff)
    for x, y in ((7.6, 6.2), (6.2, 7.6)):
        s.drum((x, y, 3), [(0, .22), (.1, .2), (.3, .09), (.34, .2), (.42, .2)], 'copper_worn', 10)
    s.rod([(7.4, 7.4, 3), (7.4, 7.4, 3.5), (6.8, 6.8, 3.6), (6.6, 6.6, 3.4)], .11, 'copper_worn', 7)
    if full:
        water = ring(lambda a: basin(a) * .98, 2.55)
        s.face([water + i for i in range(count)], 'slime', [(s.points[water + i].x * METRES, s.points[water + i].y * METRES) for i in range(count)])
        for angle in (3.5, 3.72, 3.95, 4.12, 4.4):
            edge, long = middle + Vector((math.cos(angle), math.sin(angle))) * reach(angle), s.chance.uniform(1.4, 3)
            s.block((*edge, 3.02 - long / 2), (.1, s.chance.uniform(.35, .9), long), 'slime', .04, turned(math.degrees(angle)))
        puddle(s, (3.2, 3.2), 8, 8)


@model()
def kitchen_sink(s):
    """A sink let into a stained work top on drawers and one leg, with cups by it: 5, 4 and 4."""
    s.foot = (2.5, 2)
    top = 3.9
    for x, wide in ((.55, 1.1), (4.3, 1.4)):
        s.block((x, 2, top), (wide, 4, .22), 'counter_stained', .05)
    for y, deep in ((.35, .7), (3.6, .8)):
        s.block((2.35, y, top), (2.6, deep, .22), 'counter_stained', .05)
    s.drum((2.35, 1.95, 3), [(0, .35), (.1, .8), (.5, 1.15), (.92, 1.28), (1.02, 1.5), (1.04, 1.42), (.95, 1.2), (.5, 1.02), (.14, .7), (.1, .2)], 'steel', 26)
    s.drum((2.35, 1.95, 3.12), [(0, .16), (.02, .15)], 'black', 10)
    s.rod([(2.35, 3.5, 4), (2.35, 3.5, 4.8), (2.35, 3.2, 5), (2.35, 2.6, 4.9), (2.35, 2.5, 4.7)], .1, 'steel', 8)
    for x in (1.8, 2.9):
        s.drum((x, 3.5, 4), [(0, .1), (.22, .1), (.24, .2), (.32, .2)], 'steel', 9)
    hose(s, [(2.35, 1.95, 3), (2.35, 1.95, 2), (2.1, 1.95, 1.6), (1.8, 1.95, 1.9), (1.7, 2.4, 2.2), (1.7, 3.4, 2.2), (1.7, 3.7, 1)], .14, 'steel')
    s.block((4.25, 2, 1.95), (1.4, 3.7, 3.7), 'counter_stained', .06)
    for z in (.9, 2, 3.1):
        s.block((4.25, .1, z), (1.24, .1, .95), 'counter_stained', .04)
        s.rod([(4, .02, z), (4, -.1, z), (4.5, -.1, z), (4.5, .02, z)], .04, 'steel', 5)
    for x, y in ((.3, .35), (.3, 3.6)):
        s.block((x, y, 1.9), (.26, .26, 3.8), 'plank_grey', .04)
    glass(s, (3.9, 3.2, 4.01), .6)
    s.drum((.9, 1.1, 4.01), [(0, .3), (.06, .5), (.1, .55), (.08, .4)], 'cloth_blue', 16)
    s.stone((1.1, 2.9, 4.05), (.9, .6, .2), 'cloth_blue', .5, 2, foot=4.01)
