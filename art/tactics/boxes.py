"""Boxes, crates, baskets and litter of Fallout Tactics."""
import math

from mathutils import Vector

from kitchens import AHEAD, Leaf
from landmarks import around, on_ring
from scenery import model
from shapes import turned

CARD, TAPE = 'card', 'cloth_yellowed'
SHEET = [(0, 0), (.6, 0), (.6, .6), (0, .6)]


def quarters(s, corners, middle, stuff=CARD):
    """A sheet of card that gives in its middle, its grain running on across the whole of it."""
    first = s.add([*corners, middle])
    for a, b in ((0, 1), (1, 2), (2, 3), (3, 0)):
        s.face((first + a, first + b, first + 4), stuff, [SHEET[a], SHEET[b], (.3, .3)])


def carton(s, middle, size, turn=None, state='shut', crushed=0.0):
    """A cardboard box that stands on its middle: shut and taped, with its flaps up, or stove in."""
    middle, turn, (wide, deep, high) = Vector(middle), turn or turned(0), size
    base = Leaf(s, middle, turn)
    sag = lambda: s.chance.uniform(-crushed, crushed)
    low = [base.at(x * wide / 2, y * deep / 2, 0) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    top = [base.at(x * wide / 2 + sag(), y * deep / 2 + sag(), high - abs(sag()) * 1.4) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for i in range(4):
        t = (i + 1) % 4
        wall = [low[i], low[t], top[t], top[i]]
        out = (low[i] + low[t]) / 2 - middle
        bulge = sum(wall, Vector()) / 4 + out * crushed * .15
        quarters(s, wall, bulge)
        # The inside of the wall, for the open ones.
        quarters(s, wall[::-1], bulge - out.normalized() * .03, 'cloth_brown')
    s.face([s.add([p + Vector((0, 0, .03))]) for p in low], CARD, SHEET)
    if state == 'shut':
        quarters(s, top, sum(top, Vector()) / 4 + Vector((0, 0, crushed * .3)))
        lift = Vector((0, 0, .05))
        ends = [(top[0] + top[3]) / 2, (top[1] + top[2]) / 2]
        way = (ends[1] - ends[0]).normalized()
        s.block((ends[0] + ends[1]) / 2 + lift, ((ends[1] - ends[0]).length + .04, .24, .05), TAPE, .01, turned(math.degrees(math.atan2(way.y, way.x))) @ turned(-math.degrees(math.asin(way.z)), 'Y'))
        for end, out in zip(ends, (-1, 1)):
            s.block(end + way * out * .02 - Vector((0, 0, .25)), (.04, .24, .5), TAPE, .01, turned(math.degrees(math.atan2(way.y, way.x))))
        return
    s.box(middle + Vector((0, 0, high * .3)), (wide * .8, deep * .8, .05), 'char', turn)
    for i, lean in zip(range(4), (118, 35, 150, 70) if state == 'open' else (20, 140, 60, 165)):
        t = (i + 1) % 4
        along = (top[t] - top[i])
        out = Vector((along.y, -along.x, 0)).normalized()
        reach = (deep if i % 2 == 0 else wide) * .46
        edge = out * math.sin(math.radians(lean)) * reach + Vector((0, 0, math.cos(math.radians(lean)) * reach))
        first = s.add([top[i], top[t], top[t] + edge - along * .04, top[i] + edge + along * .04])
        s.face((first, first + 1, first + 2, first + 3), CARD, [(0, 0), (.5, 0), (.5, .3), (0, .3)])
        s.face((first + 3, first + 2, first + 1, first), CARD, [(0, .3), (.5, .3), (.5, 0), (0, 0)])


@model(('carton_shut', 'shut', .04), ('carton_dented', 'shut', .16), ('carton_open', 'open', .06), ('carton_crushed', 'torn', .3))
def one_carton(s, state, crushed):
    """A cardboard box: 3, 3 and 2.4."""
    s.foot = (1.5, 1.5)
    carton(s, (1.5, 1.5, 0), (2.5, 2.5, 2.2), turned(s.chance.uniform(-4, 4)), state, crushed)


def slatted(s, middle, size, turn=None):
    """An open frame of laths, as fruit is carried in."""
    middle, turn, (wide, deep, high) = Vector(middle), turn or turned(0), size
    frame = Leaf(s, middle, turn)
    stuff = 'plank_grey'
    for x in (-1, 1):
        for y in (-1, 1):
            frame.block((x * wide * .46, y * deep * .46, high / 2), (.24, .24, high), stuff)
    for z in (.2, high - .2):
        for side in (-1, 1):
            frame.block((0, side * deep * .48, z), (wide, .12, .36), stuff)
            frame.block((side * wide * .48, 0, z), (.12, deep, .36), stuff)
    for side in (-1, 1):
        s.block(frame.at(0, side * deep * .47, high / 2), (math.hypot(wide, high) * .92, .1, .28), stuff, .04, turn @ turned(-math.degrees(math.atan2(high, wide)), 'Y'))
        s.block(frame.at(side * wide * .47, 0, high / 2), (.1, math.hypot(deep, high) * .92, .28), stuff, .04, turn @ turned(math.degrees(math.atan2(high, deep)), 'X'))
    for at in range(4):
        frame.block((-wide * .36 + at * wide * .24, 0, .1), (wide * .2, deep * .94, .1), stuff)


@model()
def boxes_long(s):
    """Cartons and open crates piled along a wall, higher at one end: 11, 6 and 4."""
    s.foot = (5.5, 3)
    slatted(s, (1.7, 3.4, 0), (3, 3, 2))
    slatted(s, (5.2, 4.4, 0), (3, 2.8, 2.4))
    slatted(s, (5, 4.6, 2.4), (2.8, 2.6, 2), turned(-9))
    slatted(s, (9.2, 4.2, 0), (3, 3, 2.3), turned(3))
    carton(s, (9.2, 4.2, 2.35), (2.6, 2.6, 2.3), turned(8), 'shut', .12)
    carton(s, (2, 1.2, 0), (2.3, 2.2, 2), turned(-12), 'torn', .25)
    carton(s, (4.6, 1.8, 0), (2.4, 2.4, 2.1), turned(6), 'shut', .15)
    carton(s, (4.8, 2.2, 2.15), (2.3, 2.2, 2), turned(19), 'shut', .12)
    carton(s, (7.2, 1.7, 0), (2.4, 2.3, 2), turned(-7), 'open', .1)
    carton(s, (9.6, 1.4, 0), (2.2, 2.2, 1.9), turned(15), 'shut', .18)
    carton(s, (1.9, 3.4, 2.02), (2.1, 2, 1.6), turned(28), 'open', .2)


@model()
def boxes_short(s):
    """Cartons on and before open crates: 6, 6 and 4."""
    s.foot = (3, 3)
    slatted(s, (1.7, 4.4, 0), (2.9, 2.8, 2.2), turned(-4))
    slatted(s, (4.3, 4.5, 0), (2.8, 2.7, 2.2), turned(5))
    slatted(s, (3.9, 4.6, 2.2), (2.7, 2.5, 2), turned(12))
    carton(s, (1.5, 4.3, 2.22), (2.2, 2.2, 1.8), turned(-14), 'torn', .2)
    carton(s, (1.6, 1.7, 0), (2.4, 2.3, 2), turned(9), 'open', .14)
    carton(s, (4.4, 2, 0), (2.4, 2.4, 2.1), turned(-16), 'shut', .16)
    carton(s, (4.1, 2.2, 2.15), (2.2, 2.1, 1.9), turned(24), 'shut', .12)
    carton(s, (2.9, .8, 0), (1.9, 1.5, 1.2), turned(33), 'torn', .3)


# ---- the Brotherhood's crates -------------------------------------------------------------------------------------------------------

def sword_and_wings(s, middle, size, turn):
    """The mark of the Brotherhood: a sword before a ring of cogs and a wing."""
    mark = Leaf(s, middle, turn)
    gold = 'sign_yellow'
    for angle in (math.radians(d) for d in range(150, 391, 20)):
        s.block(mark.at(math.cos(angle) * size * .38, 0, math.sin(angle) * size * .38 - size * .05), (size * .17, .05, size * .09), gold, .01, turn @ turned(90 - math.degrees(angle), 'Y'))
    mark.block((0, -.02, size * .06), (size * .1, .06, size * .8), gold, .02)
    mark.block((0, -.02, size * .3), (size * .34, .06, size * .07), gold, .02)
    for at in range(3):
        mark.block((-size * .1, -.03, size * (.12 - at * .12)), (size * (.34 - at * .07), .05, size * .07), gold, .02)


@model(('steel_crate_marked', 'marked'), ('steel_crate_ribbed', 'ribbed'), ('steel_crate_slatted', 'slatted'))
def steel_crate(s, kind):
    """One of the Brotherhood's steel boxes: with corner guards and their mark, with ribs, or of laths in a frame: 4, 4 and 4."""
    s.foot = (2, 2)
    if kind == 'slatted':
        frame = 'steel_rusty'
        s.box((2, 2, 2), (3.5, 3.5, 3.6), 'char')
        for x in (.2, 3.8):
            for y in (.2, 3.8):
                s.block((x, y, 2), (.4, .4, 4), frame, .06)
        for z in (.2, 3.8):
            for side in (.2, 3.8):
                s.block((2, side, z), (3.8, .4, .4), frame, .06)
                s.block((side, 2, z), (.4, 3.8, .4), frame, .06)
        for at in range(11):
            z = .54 + at * .29
            s.block((3.86, 2, z), (.14, 3.4, .24), 'straw', .04)
            s.block((2, 3.86, z), (3.4, .14, .24), 'straw', .04)
            s.block((2, .14, z), (3.4, .14, .24), 'straw', .04)
            s.block((2, .54 + at * .29, 3.88), (3.4, .24, .14), 'straw', .04)
        s.block((.12, 2, 2), (.14, 3.5, 3.5), frame, .04)
        sword_and_wings(s, (.02, 2, 2), 2.2, turned(-90))
        return
    paint, guard = 'crate_steel', 'steel'
    s.block((2, 2, 1.85), (3.7, 3.7, 3.5), paint, .3)
    s.block((2, 2, 3.7), (3.9, 3.9, .4), paint, .14)
    s.block((2, 2, .15), (3.4, 3.4, .3), 'steel_dark', .04)
    if kind == 'marked':
        for x in (.25, 3.75):
            for y in (.25, 3.75):
                for z in (.6, 1.45, 2.3, 3.1):
                    s.block((x, y, z), (.62, .62, .56), guard, .07)
        for y in (1.1, 2.9):
            s.rod([(1.3, y, 3.9), (1.3, y, 4.12), (2.7, y, 4.12), (2.7, y, 3.9)], .08, 'steel_dark', 6)
        sword_and_wings(s, (2, .1, 1.9), 1.8, turned(0))
        s.block((.08, 2, 2.6), (.16, .5, .6), guard, .05)
    else:
        for x in (.18, 3.82):
            for y in (.18, 3.82):
                s.block((x, y, 1.9), (.4, .4, 3.6), guard, .08)
        for at in range(5):
            at_ = .9 + at * .55
            for y in (.14, 3.86):
                s.block((at_, y, 1.9), (.24, .2, 2.4), guard, .08)
            for x in (.14, 3.86):
                s.block((x, at_, 1.9), (.2, .24, 2.4), guard, .08)
            s.block((at_, 2, 3.94), (.24, 2.6, .16), guard, .06)


@model()
def cask_lying(s):
    """A battered blue drum on its side: 3, 4 and 3."""
    s.foot = (1.5, 2)
    ring = [(0, 1.1), (.04, 1.26), (.2, 1.26), (.24, 1.18), (1.2, 1.16), (1.26, 1.26), (1.42, 1.26), (1.48, 1.14), (2.4, 1.17), (2.46, 1.26), (2.62, 1.26), (2.68, 1.18), (3.56, 1.2), (3.6, 1.26), (3.76, 1.26), (3.78, 1.12), (3.66, 1.1)]
    s.drum((1.5, 3.9, 1.26), ring, 'drum_blue', 22, AHEAD @ turned(9))
    for at in range(9):
        angle, y = s.chance.uniform(0, math.tau), s.chance.uniform(.4, 3.5)
        turn = turned(-math.degrees(angle), 'Y')
        s.block(Vector((1.5, y, 1.26)) + turn @ Vector((1.18, 0, 0)), (.06, s.chance.uniform(.4, .9), s.chance.uniform(.3, .6)), 'rust', .02, turn)
    s.drum((1.9, .22, 1.7), [(0, .2), (.12, .18)], 'rust', 10, AHEAD)


# ---- baskets and bowls ----------------------------------------------------------------------------------------------------------------

@model(('basket_small', .85, .55, 2, True), ('basket_boat', 1.1, .6, 2, False, .62), ('basket_deep', 1.45, 1.35, 4, False))
def basket(s, radius, high, courses, laden, squash=1.0):
    """A woven basket: a small one with something red in it, a low long one, or a deep one with a rolled rim."""
    s.foot = (math.ceil(radius * 2) / 2, math.ceil(radius * 2 * squash) / 2)
    x, y = s.foot
    stuff = 'wicker'
    s.drum((x, y, 0), [(0, radius * .6), (.05, radius * .66), (high * .5, radius * .88), (high, radius), (high, radius * .94), (high * .5, radius * .82), (.12, radius * .58)], 'wicker_dark', 26, None, squash)
    stakes = round(radius * 18)
    rows = courses * 4
    for row in range(rows):
        share = (row + .5) / rows
        wide = radius * (.68 + .32 * share ** .7)
        ring = [(x + math.cos(a) * (wide + (.05 if (i + row) % 2 else -.02)), y + math.sin(a) * (wide + (.05 if (i + row) % 2 else -.02)) * squash, high * share) for i, a in enumerate(around(stakes))]
        s.rod(ring + ring[:1], high / rows * .55, stuff, 5, False)
    for turn in (0, 1):
        s.rod([(x + math.cos(a) * radius * 1.02, y + math.sin(a) * radius * 1.02 * squash, high + .05 * math.sin(a * 12 + turn * math.pi)) for a in around(48)] + [(x + radius * 1.02, y, high + .05 * math.sin(turn * math.pi))], .09, stuff, 5, False)
    if laden:
        for angle in around(4):
            s.stone(on_ring((x, y), angle, radius * .35, high * .6), (.5, .45, .4), 'cloth_red', .1, 2)


@model()
def grinding_bowl(s):
    """A shallow clay bowl with a white pestle standing in it: 2, 2 and 1."""
    s.foot = (1, 1)
    s.drum((1, 1, 0), [(0, .5), (.08, .55), (.2, .8), (.36, .98), (.42, .98), (.4, .88), (.24, .66), (.14, .3)], 'clay_pale', 26)
    s.rod([(1, 1, .18), (1.18, 1.1, .55), (1.32, 1.18, .95)], [.17, .1, .12], 'porcelain', 9)
    s.stone((.8, .9, .2), (.5, .4, .12), 'straw', .4, 1, foot=.14)


# ---- litter ----------------------------------------------------------------------------------------------------------------------------------

@model(('rubble_bits_a', 13), ('rubble_bits_b', 11), ('rubble_bits_c', 8), ('rubble_bits_d', 14), ('rubble_bits_e', 10), ('rubble_bits_f', 15))
def rubble_bits(s, count):
    """A few broken stones on the ground: 2, 2 and 1."""
    s.foot = (1, 1)
    way = s.chance.uniform(0, math.pi)
    for _ in range(count):
        far, off, size = s.chance.gauss(0, .5), s.chance.gauss(0, .24), s.chance.uniform(.16, .5)
        x, y = 1 + math.cos(way) * far - math.sin(way) * off, 1 + math.sin(way) * far + math.cos(way) * off
        if s.chance.random() < .4:
            s.block((x, y, size * .3), (size, size * .8, size * .6), 'rubble_pale', size * .16, turned(s.chance.uniform(0, 90)) @ turned(s.chance.uniform(-25, 25), 'X'))
        else:
            s.stone((x, y, size * .25), (size, size * .9, size * .7), 'rubble_pale', .3, 1, foot=0)


@model(('bones_heap_skull', True), ('bones_heap', False))
def bones_heap(s, skull):
    """Bones that lie as they fell, a skull among them in one: 3, 2 and 1."""
    s.foot = (1.5, 1)
    for _ in range(9):
        x, y, way, long = s.chance.uniform(.6, 2.4), s.chance.uniform(.4, 1.6), s.chance.uniform(0, math.tau), s.chance.uniform(.7, 1.3)
        ends = [Vector((x + math.cos(way) * long * k, y + math.sin(way) * long * k, s.chance.uniform(.08, .4))) for k in (-.5, .5)]
        s.rod([ends[0], (ends[0] + ends[1]) / 2 + Vector((0, 0, .04)), ends[1]], [.08, .05, .08], 'bone', 6)
        for end in ends:
            for side in (-.06, .06):
                s.stone(end + Vector((-math.sin(way) * side, math.cos(way) * side, 0)), (.16, .16, .15), 'bone', .1, 1, foot=0)
    for at in range(5):
        s.rod([(1.5 + at * .16, .9, .1), (1.42 + at * .16, 1.15, .42), (1.5 + at * .16, 1.45, .36), (1.6 + at * .16, 1.6, .12)], .035, 'bone', 5)
    if skull:
        s.skull((.95, .7, .36), .75, turned(28) @ turned(12, 'X'))
