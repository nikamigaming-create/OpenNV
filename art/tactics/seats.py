"""What the people of Fallout Tactics sit and sleep on: office chairs, bunker benches, camp beds and blankets."""
import math

from mathutils import Vector

from landmarks import around, on_ring
from scenery import model
from shapes import turned


def pad(s, middle, size, stuff, turn=None, corner=.55):
    """A cushion: a flat bag with round corners, full in the middle."""
    middle, turn, (wide, deep, high) = Vector(middle), turn or turned(0), size
    count, rings = 24, []

    def ring(share, z):
        out = []
        for a in around(count):
            x, y = math.cos(a), math.sin(a)
            out.append(middle + turn @ Vector((math.copysign(abs(x) ** corner, x) * wide / 2 * share, math.copysign(abs(y) ** corner, y) * deep / 2 * share, z * high / 2)))
        return s.add(out)

    for share, z in ((.55, -1), (.9, -.8), (1, -.1), (.98, .35), (.86, .8), (.5, 1)):
        rings.append(ring(share, z))
    for at, (one, two) in enumerate(zip(rings, rings[1:])):
        for i in range(count):
            t = (i + 1) % count
            s.face((one + i, one + t, two + t, two + i), stuff, [(i * .06, at * .08), (i * .06 + .06, at * .08), (i * .06 + .06, at * .08 + .08), (i * .06, at * .08 + .08)], True)
    s.face([rings[0] + i for i in reversed(range(count))], stuff)
    s.face([rings[-1] + i for i in range(count)], stuff, None, True)


# ---- chairs ---------------------------------------------------------------------------------------------------------------

def star_foot(s, middle, reach, high, metal, castors=True):
    """Five arms on castors, and the post in their middle."""
    x, y = middle
    for angle in around(5, .3):
        s.rod([(x, y, .55), on_ring(middle, angle, reach * .5, .5), on_ring(middle, angle, reach, .28)], [.15, .12, .08], metal, 7)
        if castors:
            tip = Vector(on_ring(middle, angle, reach, .14))
            s.drum(tip - turned(math.degrees(angle)) @ Vector((0, .08, 0)), [(0, .13), (.16, .13)], 'rubber', 10, turned(math.degrees(angle)) @ turned(-90, 'X'))
    s.drum((x, y, .4), [(0, .2), (.5, .2), (.52, .12), (high - .4, .12)], metal, 12)


@model()
def office_armchair(s):
    """An office chair of worn cream leather with looped arms: 3, 3 and 4."""
    s.foot = (1.5, 1.5)
    stuff = 'seat_cream'
    star_foot(s, (1.5, 1.6), 1.35, 1.6, 'steel')
    pad(s, (1.5, 1.4, 1.85), (2.3, 2.3, .55), stuff)
    lean = turned(12, 'X')
    pad(s, (1.5, 2.55, 3.35), (2.1, 2.7, .45), stuff, turned(-90, 'X') @ turned(-12, 'X'), .6)
    for z in (2.7, 3.2, 3.7):
        s.block((1.5, 2.28 + (z - 3.2) * .2, z), (1.7, .1, .08), 'cloth_dark', .03, lean)
    for x in (.3, 2.7):
        s.rod([(x, 2.4, 2), (x, 2.5, 2.9), (x, 1.5, 3), (x, .7, 2.8), (x, .6, 2.2), (x, 1, 1.8)], .13, 'cloth_dark', 8)


@model()
def typist_chair(s):
    """A small chair with a brown seat, a round back on a bent strip and castors: 3, 3 and 4."""
    s.foot = (1.5, 1.5)
    stuff = 'seat_mustard'
    star_foot(s, (1.5, 1.5), 1.2, 1.7, 'steel')
    s.block((1.5, 1.5, 1.72), (1.3, 1.3, .1), 'steel_dark', .03)
    pad(s, (1.5, 1.4, 1.98), (2, 1.9, .42), stuff, None, .7)
    s.rod([(1.5, 1.8, 1.7), (1.5, 2.6, 1.8), (1.5, 2.75, 2.6), (1.5, 2.55, 3.3)], .09, 'steel_dark', 7, True)
    pad(s, (1.5, 2.4, 3.35), (1.9, 1.3, .34), stuff, turned(-90, 'X') @ turned(-6, 'X'), .75)


@model()
def bunker_seat(s):
    """A round seat on a steel drum with a ribbed back on two rods: 2, 3 and 4."""
    s.foot = (1, 1.5)
    bunker_place(s, 1, 'seat_ash', True)


def bunker_place(s, x, stuff, column):
    """One seat with its back."""
    if column:
        s.drum((x, 1.2, 0), [(0, .72), (.12, .72), (.16, .58), (1.5, .52), (1.6, .66), (1.72, .66)], 'steel', 18)
        for angle in around(9):
            s.rod([on_ring((x, 1.2), angle, .58, .2), on_ring((x, 1.2), angle, .53, 1.5)], .05, 'steel_dark', 5)
    pad(s, (x, 1.2, 1.9), (1.95, 1.95, .36), stuff, None, .8)
    for side in (-.4, .4):
        s.rod([(x + side, 1.9, 1.8), (x + side, 2.6, 1.9), (x + side, 2.75, 2.6), (x + side, 2.75, 3.8)], .08, 'steel', 6)
    s.block((x, 2.66, 3.3), (1.6, .2, 1.2), 'steel', .08)
    for at in range(5):
        s.rod([(x - .75, 2.52, 2.85 + at * .23), (x + .75, 2.52, 2.85 + at * .23)], .09, 'steel_dark', 6)


@model()
def bunker_bench(s):
    """Four seats of black leather in a row on three steel drums, a ribbed back behind each: 8, 3 and 4."""
    s.foot = (4, 1.5)
    for at in range(4):
        x = 1 + at * 2
        for side in (-.4, .4):
            s.rod([(x + side, 1.9, 1.7), (x + side, 2.6, 1.8), (x + side, 2.75, 2.6), (x + side, 2.75, 3.8)], .08, 'steel', 6)
        s.block((x, 2.66, 3.3), (1.6, .2, 1.2), 'steel', .08)
        for rib in range(5):
            s.rod([(x - .75, 2.52, 2.85 + rib * .23), (x + .75, 2.52, 2.85 + rib * .23)], .09, 'steel_dark', 6)
        s.block((x, 1.2, 1.88), (1.96, 2, .34), 'leather_dark', .12)
    s.block((4, 1.2, 1.64), (8.1, 2.2, .2), 'steel', .08)
    for x in (1.1, 4, 6.9):
        s.drum((x, 1.2, 0), [(0, .8), (.12, .8), (.16, .66), (1.5, .6), (1.6, .7)], 'steel', 18)
        for angle in around(9):
            s.rod([on_ring((x, 1.2), angle, .66, .2), on_ring((x, 1.2), angle, .61, 1.5)], .05, 'steel_dark', 5)


def tube_chair(s, stuff, high, joint):
    """What the two robot hall chairs share: a crossed foot, a post, a ribbed seat and the bent tubes of the back."""
    metal = 'silver_worn'
    for angle in around(4, math.pi / 4):
        s.rod([(2, 2, .7), on_ring((2, 2), angle, .9, .5), on_ring((2, 2), angle, 1.8, .12)], [.18, .14, .09], metal, 7)
    s.drum((2, 2, .5), [(0, .28), (.4, .24), (.45, .16), (1.7, .16), (1.8, .3), (2, .3)], metal, 14)
    s.drum((2, 2, 1.4), [(0, .3), (.4, .3)], joint, 12)
    for x in (.55, 3.45):
        s.rod([(x, .5, 2.7), (x, 3.2, 2.7), (x, 3.7, 3.2), (x + (2 - x) * .15, 3.9, high)], .13, metal, 8)
        for spot in ((x, .5, 2.7), (x, 3.4, 2.9)):
            s.stone(spot, (.48, .48, .48), joint, 0, 1)
    s.rod([(.55, .5, 2.7), (3.45, .5, 2.7)], .11, metal, 7)
    s.rod([(.8, 3.9, high), (1.4, 3.95, high + .4), (2.6, 3.95, high + .4), (3.2, 3.9, high)], .13, metal, 8)
    for at in range(5):
        s.block((2, .8 + at * .55, 2.82), (2.6, .46, .26), stuff, .1)


@model(('hall_chair', 'iron_pale', 'copper_worn'), ('hall_chair_brown', 'wood_dark', 'copper_worn'))
def hall_chair(s, stuff, joint):
    """A high backed chair of bent silver tube with a slatted seat: 4, 4 and 6."""
    s.foot = (2, 2)
    tube_chair(s, stuff, 5.6, joint)
    for at in range(5):
        s.block((2, 3.62 + at * .05, 3.6 + at * .46), (2.3, .26, .4), stuff, .1, turned(-5, 'X'))


@model()
def hall_recliner(s):
    """A chair of silver tube with green pads for head, back, seat and legs: 4, 5 and 7."""
    s.foot = (2, 2.5)
    tube_chair(s, 'seat_ash', 6, 'copper_worn')
    pad(s, (2, 1.9, 3.05), (2.5, 2.4, .5), 'pad_green')
    pad(s, (2, 3.55, 4.3), (2.4, 2, .45), 'pad_green', turned(-90, 'X') @ turned(-8, 'X'))
    pad(s, (2, 3.75, 6.1), (1.7, 1.3, .45), 'pad_green', turned(-90, 'X') @ turned(-4, 'X'))
    pad(s, (2, -.1, 2.2), (2, 1.7, .4), 'pad_green', turned(48, 'X'))
    for x in (1.1, 2.9):
        s.rod([(x, .5, 2.6), (x, -.7, 1.4)], .1, 'silver_worn', 7)


@model()
def captains_chair(s):
    """A wooden armchair with a round rail for its back on turned sticks: 3, 3 and 4."""
    s.foot = (1.5, 1.5)
    stuff = 'wood_amber'
    s.block((1.5, 1.4, 1.75), (2.5, 2.4, .26), stuff, .12)
    for x, y in ((.5, .4), (2.5, .4), (.55, 2.4), (2.45, 2.4)):
        out = (x - 1.5) * .12, (y - 1.4) * .12
        s.rod([(x, y, 1.7), (x + out[0] * .5, y + out[1] * .5, .9), (x + out[0], y + out[1], 0)], [.11, .16, .1], stuff, 8)
    for x in (.5, 2.5):
        s.rod([(x, .4, .7), (x, 2.45, .7)], .07, stuff, 6)
    s.rod([(.5, 1.4, .7), (2.5, 1.4, .7)], .07, stuff, 6)
    rail = [(1.5 + math.cos(a) * 1.25, 1.4 + math.sin(a) * 1.25, 3) for a in (math.radians(d) for d in range(-25, 206, 15))]
    s.rod([(.27, .5, 2.95)] + rail[::-1] + [(2.73, .5, 2.95)], .13, stuff, 8)
    for at, (x, y, z) in enumerate(rail):
        if at % 2 and at != 7:
            s.rod([(x, y, z), (1.5 + (x - 1.5) * .86, 1.4 + (y - 1.4) * .86, 1.85)], .07, stuff, 6)
    s.block((1.5, 2.64, 3.32), (1.8, .2, .66), stuff, .08)


@model()
def bench_broken(s):
    """A plank bench snapped in two, one half standing up on its end: 9, 2 and 4."""
    s.foot = (4.5, 1)
    stuff = 'wood_amber'
    low = turned(-5, 'Y')
    for y in (.5, 1.5):
        s.block((3, y, 1.35), (6, .92, .2), stuff, .04, low)
        s.block((7.05, y, 2.8), (.2, .92, 3.5), stuff, .04, turned(38, 'Y'))
    for y in (.25, 1.75):
        s.block((1.7, y + (y - 1) * .2, .6), (.3, .24, 1.3), stuff, .04, turned((1 - y) * 18, 'X'))
    s.block((1.7, 1, .5), (.24, 1.7, .22), stuff, .04)
    s.block((3.4, 1, .85), (3.6, .3, .2), stuff, .04, low)
    s.block((7.5, 1, 2.95), (.24, 1.7, .3), stuff, .04, turned(38, 'Y'))
    for y in (.4, .9, 1.4):
        s.rod([(8.05, y, 4.05), (8.35, y + .1, 4.5)], [.1, .02], stuff, 4)
    # It is built the way its one picture shows it, which looks another way than those of the others.
    s.points = [turned(-90) @ (p - Vector((*s.foot, 0))) for p in s.points]
    s.foot = (0, 0)


# ---- beds ------------------------------------------------------------------------------------------------------------------------

def hide_bed(s, long, deep, high, frame, cloth, thick=.13):
    """Cloth stretched on poles and tied to them all round, sagging between."""
    for y in (.2, deep - .2):
        s.rod([(0, y, high), (long, y, high)], thick, frame, 7)
    for x in (.12, long - .12):
        s.rod([(x, .1, high), (x, deep - .1, high)], thick, frame, 7)
    across, along = 11, 41
    grid = []
    for r in range(across):
        side = r / (across - 1) * 2 - 1
        row = []
        for c in range(along):
            x = c / (along - 1)
            edge = max(0, abs(side) - .72) / .28
            scallop = .2 * edge * (1 - abs(math.cos(x * math.pi * 6)))
            sag = .42 * (1 - side * side) * (.6 + .4 * math.sin(x * math.pi)) + .05 * math.sin(x * 21 + r)
            row.append((.2 + x * (long - .4), deep / 2 + side * (deep / 2 - .3 - scallop), high + .02 - sag))
        grid.append(row)
    s.sheet(grid, .08, cloth)
    for at in range(7):
        x = .3 + at * (long - .6) / 6
        for y in (.2, deep - .2):
            s.rod([(x - .08, y, high - .16), (x, y + .2 * (1 if y < 1 else -1), high + .03), (x + .08, y, high + .16), (x, y - .16 * (1 if y < 1 else -1), high)], .05, 'rope', 5)


@model()
def camp_bed(s):
    """A canvas camp bed on hoops of rusty pipe, the head of it padded: 11, 4 and 2."""
    s.foot = (5.5, 2)
    hide_bed(s, 11, 4, 1.8, 'wood_khaki', 'canvas_pale')
    for x in (1.2, 5.5, 9.8):
        s.rod([(x, .3, 1.7), (x - .15, .35, .1), (x - .15, 3.65, .1), (x, 3.7, 1.7)], .1, 'rust', 7)
    pad(s, (9.8, 2, 1.75), (1.9, 3.2, .5), 'canvas_pale')
    s.sheet([[(.6 + c * .35, .7 + r * .52, 1.72 - .3 * (1 - (r / 2.5 - 1) ** 2) + .1 * abs(math.sin(c * 1.1 + r * .8))) for c in range(12)] for r in range(6)], .1, 'cloth')


@model(('hide_bed_yellow', 'cloth_yellowed', 'canvas_olive'), ('hide_bed_white', 'cloth_white', 'canvas_olive'), ('hide_bed_green', 'cloth_green', 'canvas_olive', 'straw'), ('hide_bed_cream', 'seat_cream', 'canvas_olive', None, 26))
def pole_bed(s, pillow, second, litter=None, skew=8):
    """A bed of cloth laced between poles on six short legs, with a pillow at either end: 10, 4 and 2."""
    s.foot = (5, 2)
    hide_bed(s, 10, 4, 1.75, 'wood_khaki', 'sackcloth')
    for x in (.3, 5, 9.7):
        for y in (.25, 3.75):
            s.rod([(x, y, 1.9), (x, y, 0)], .13, 'wood_khaki', 7)
    pad(s, (8.6, 2.1, 1.72), (1.7, 3, .6), pillow, turned(skew))
    pad(s, (1.3, 2, 1.65), (1.5, 2.6, .45), second, turned(-6))
    if litter:
        for _ in range(16):
            x, y = s.chance.uniform(5.4, 7.6), s.chance.uniform(1, 3)
            s.box((x, y, 1.55), (.5, .06, .05), litter, turned(s.chance.uniform(0, 180)))


@model(('bedroll_turned', 'turned'), ('bedroll', 'flat'), ('bedroll_rucked', 'rucked'))
def bedroll(s, state):
    """A stained sleeping bag on the ground, half its cover thrown back: 3, 8 and 1."""
    s.foot = (1.5, 4)
    phase = s.chance.uniform(0, 6)

    def cover(y0, y1, wide, lift, stuff, skew=0.0):
        rows, columns = 20, 9
        grid = []
        for r in range(rows + 1):
            share = r / rows
            row = []
            for c in range(columns + 1):
                side = c / columns * 2 - 1
                puff = max(0, 1 - side ** 4) * max(0, 1 - (share * 2 - 1) ** 8)
                fold = .1 * math.sin(share * 13 + phase + side) + .07 * math.sin(share * 29 + side * 4)
                row.append((1.5 + side * wide / 2 * (1 + .05 * math.sin(share * 9 + phase)) + skew * share, y0 + (y1 - y0) * share + .12 * math.sin(side * 3 + phase), .05 + lift * puff + fold * puff))
            grid.append(row)
        s.sheet(grid, .1, stuff)

    cover(.1, 7.9, 2.9, .4, 'cloth_stained')
    if state == 'turned':
        cover(.2, 3.8, 2.8, .75, 'cloth_grey', .3)
        cover(3.2, 5, 3.1, .95, 'cloth_yellowed', -.4)
    elif state == 'flat':
        cover(.2, 5, 2.7, .68, 'cloth_grey', -.3)
        cover(4.4, 7, 2.2, .62, 'cloth_yellowed', .5)
    else:
        cover(.3, 2.8, 2.7, .8, 'cloth_yellowed', .4)
        cover(2.6, 5.2, 3, 1.05, 'cloth_grey', -.5)
        cover(5, 7.6, 2.6, .8, 'cloth_dark', .3)
