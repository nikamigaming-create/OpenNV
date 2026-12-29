"""Felled trunks, stacked planks, burnt trees and the coal pit of Fallout Tactics."""
import math

from mathutils import Vector, noise

from landmarks import around, on_ring
from scenery import model
from shapes import turned
from works import log_at

BURNT = 'bark_burnt'


# ---- felled trunks ---------------------------------------------------------------------------------------------------

def trunks(s, long, spots, stuff=('bark_grey', 'bark_grey', 'bark_tan')):
    """Trunks side by side: each has its place across, its height, its thickness and how much of its length it lacks at either end."""
    for at, (x, z, thick, near, far) in enumerate(spots):
        sway = s.chance.uniform(-.25, .25)
        log_at(s, (x - sway, near, z), (x + sway, long - far, z + s.chance.uniform(-.1, .1)), thick, stuff[at % len(stuff)])


@model(('logs_corner_low', 30, ((1.1, 1.1, 1, .4, .6), (3.2, .95, .95, 0, 1), (5.2, .8, .75, 3.6, .4), (1.9, 2.9, .75, .6, 0), (3.5, 2.7, .7, 1.8, .8), (1, 4.2, .6, 1.4, 2), (1.2, 5.7, 1.1, 0, 1.4))),
       ('logs_corner', 29, ((1.2, 1.2, 1.15, .4, .8), (3.4, 1.1, 1.05, 0, .4), (5.3, .8, .7, 1.2, 0), (2, 3, .8, .8, .2), (3.7, 2.8, .85, 0, 1.6), (4.9, 2.2, .7, 2, .6), (1.1, 4.4, .85, .2, 1), (2.5, 4.6, .8, 1.2, .3), (1.2, 6.3, 1, 0, .8), (1, 7.6, .6, .6, .2))))
def logs(s, long, spots):
    """The flank of a great log pile, high along its back: 6 deep."""
    trunks(s, long, spots)


@model()
def logs_middle(s):
    """The middle of a great log pile, with split and rotten trunks on top: 11, 31 and 11."""
    spots = [(x, 1.1, s.chance.uniform(.95, 1.15), s.chance.uniform(0, 1.6), s.chance.uniform(0, 1.6)) for x in (1.2, 3.4, 5.6, 7.8, 9.9)]
    spots += [(x, 3, s.chance.uniform(.8, 1.1), s.chance.uniform(0, 2), s.chance.uniform(0, 2)) for x in (1.6, 3.6, 5.8, 7.9, 9.6)]
    spots += [(x, 4.9, s.chance.uniform(.75, 1.1), s.chance.uniform(0, 2.4), s.chance.uniform(0, 2.4)) for x in (1.8, 3.9, 6, 8.2)]
    spots += [(x, 6.7, s.chance.uniform(.6, 1), s.chance.uniform(0, 3), s.chance.uniform(0, 3)) for x in (2.4, 4.4, 6.6, 8.4)]
    spots += [(3, 8.4, .8, 1.4, 4), (5.4, 8.3, 1.1, 5, 6), (7.4, 8.1, .6, 0, 2), (4, 9.8, .8, 2, .6)]
    trunks(s, 31, spots)
    # One is split open, and bark hangs off another.
    for at in range(7):
        t = at / 6
        s.box((5.4 + s.chance.uniform(-.7, .7), 8 + t * 14, 9.3 + s.chance.uniform(-.2, .3)), (.5, 3.6, .14), 'wood_orange' if at % 3 == 0 else 'bark_pale', turned(s.chance.uniform(-12, 12)) @ turned(s.chance.uniform(-9, 9), 'X'))
    for x, y, z, turn in ((9.9, .2, 1, 6), (3.4, 30.6, 3.4, -8), (1.8, .1, 4.6, 14)):
        for shift in (-.3, .1, .4):
            s.box((x + shift, y, z + shift * .6), (.24, 1.8, .24), 'wood_orange', turned(turn + shift * 30), .3)


# ---- planks ----------------------------------------------------------------------------------------------------------

def plank(s, spot, long, turn=0.0, dip=0.0, roll=0.0, wide=1.3):
    """A grey board, its ends split."""
    turn_, spot = turned(turn) @ turned(dip, 'Y') @ turned(roll, 'X'), Vector(spot)
    stuff = 'plank_grey' if s.chance.random() < .7 else 'wood_grey'
    s.box(spot, (long, wide, .34), stuff, turn_)
    for end in (-1, 1):
        for side in (-.32, .3):
            if s.chance.random() < .6:
                s.box(spot + turn_ @ Vector((end * (long / 2 + .2), side * wide, 0)), (.7, wide * .3, .3), stuff, turn_)


def stack(s, x0, y0, wide, long, layers, slip):
    """Boards laid along Y in layers, none of them in line."""
    many = round(wide / 1.4)
    for layer in range(layers):
        lost = 0 if layer < layers * .6 else s.chance.randint(0, 2)
        for at in range(many - lost):
            short = s.chance.uniform(.75, 1)
            plank(s, (x0 + .7 + at * 1.4 + lost * .5 + s.chance.uniform(-.2, .2), y0 + long / 2 + s.chance.uniform(-slip, slip), .22 + layer * .42), long * short, 90 + s.chance.uniform(-3, 3))


@model()
def plank_heap(s):
    """A stack of old planks that slid, with some thrown against it: 14, 22 and 8."""
    stack(s, 4, 4.6, 6.6, 13, 13, .8)
    for x, y, z, long, turn, dip, roll in ((2.4, 9.6, 1.6, 11, 82, 0, 34), (3.6, 4, 2.6, 8, 40, -26, 10), (1.8, 16, .7, 9, 100, 3, 12), (12.4, 7, 2.4, 9.6, 104, -14, -28), (11.6, 14.6, 1.8, 10.4, 80, 8, -20),
                                           (7.6, 3, 3.2, 8, 16, 30, 0), (6, 18.6, 1.4, 7.4, 60, 12, 0), (10, 19.4, .9, 6.4, 130, 4, 0), (12.8, 20.4, 2.4, 6.4, 96, 62, 0), (3, 20.4, .4, 4.6, 24, 0, 0), (7, 10, 5.9, 9, 100, -8, 6), (6, 13, 6, 8, 62, 5, 0)):
        plank(s, (x, y, z), long, turn, dip, roll)


@model()
def plank_heap_split(s):
    """A stack of planks that broke in the middle: 13, 14 and 8."""
    stack(s, 2.6, 2.2, 8, 10, 11, .9)
    for at in range(12):
        plank(s, (s.chance.uniform(2.4, 10.6), s.chance.uniform(3, 11), 4.8 + at * .16), s.chance.uniform(5, 9), 90 + s.chance.uniform(-34, 34), s.chance.uniform(-13, 13), s.chance.uniform(-14, 14))
    for x, y, long, turn, dip in ((1.2, 10, 6, 74, 10), (11.8, 6, 8, 100, -16), (4, 13, 4, 20, 0), (12.2, 12, 5, 60, 6), (6.6, 1, 6, 12, 14)):
        plank(s, (x, y, .8 + abs(dip) * .06), long, turn, dip)


# ---- the coal pit ----------------------------------------------------------------------------------------------------

@model()
def coal_pit(s):
    """A long bin of pierced bricks full of coal: 14, 24 and 2."""
    def course(x0, y0, x1, y1, z, shift):
        way = Vector((x1 - x0, y1 - y0, 0))
        many = round(way.length / 1.6)
        turn = turned(math.degrees(math.atan2(way.y, way.x)))
        for at in range(many):
            spot = Vector((x0, y0, z)) + way * (at + .5) / many
            s.box(spot, (1.52, .94, .92), 'clay_dark', turn @ turned(s.chance.uniform(-1.5, 1.5)))
            if z > 1:
                for hole in (-.42, .02, .46):
                    s.box(spot + turn @ Vector((hole, 0, .47)), (.26, .4, .03), 'black', turn)
    for row, inset in enumerate((.5, 1.5)):
        for z in (.48, 1.44):
            course(inset, 0 if row else 1, inset, 24 if row else 23, z, row)
            course(14 - inset, 0 if row else 1, 14 - inset, 24 if row else 23, z, row)
            course(2, inset, 12, inset, z, row)
            course(2, 24 - inset, 12, 24 - inset, z, row)
    grid = [[(2 + 10 * c / 16, 2 + 20 * r / 30, 1.2 + noise.noise(Vector((c * .4, r * .32, 0))) * .7 + noise.noise(Vector((c, r, 4))) * .4) for c in range(17)] for r in range(31)]
    s.sheet(grid, .1, 'coal')
    for _ in range(150):
        x, y, size = s.chance.uniform(2.4, 11.6), s.chance.uniform(2.4, 21.6), s.chance.uniform(.4, 1.1)
        s.stone((x, y, 1.35 + noise.noise(Vector((x * .64, y * .48, 0))) * .7), (size, size * .9, size * .7), 'coal', .5, 1)


# ---- trees that burnt ------------------------------------------------------------------------------------------------

def burnt_bough(s, start, end, thick, twigs=4, bend=.4):
    start, end = Vector(start), Vector(end)
    path = [start.lerp(end, t / 5) + Vector([s.chance.uniform(-bend, bend) if 0 < t < 5 else 0 for _ in range(3)]) for t in range(6)]
    s.rod(path, [thick * (1 - t * .13) for t in range(6)], BURNT, 8)
    way = (end - start).normalized()
    for _ in range(twigs):
        root = path[s.chance.randint(1, 5)]
        out = (Vector([s.chance.uniform(-1, 1) for _ in range(3)]) + way * .7).normalized() * (end - start).length * s.chance.uniform(.14, .3)
        s.rod([root, root + out * .6, root + out + Vector((0, 0, .2))], [thick * .34, thick * .2, .03], BURNT, 5)


def stump(s, x, y, high, thick, splintered=True):
    """A trunk that snapped off, with splinters round its break."""
    s.rod([(x + noise.noise(Vector((t * .7, x, y))) * .5 * (t > 0), y + noise.noise(Vector((t * .7, y, x))) * .5 * (t > 0), high * t / 6 - .3 * (t == 0)) for t in range(7)], [thick * (1.16 - t * .04 if t else 1.4) for t in range(7)], BURNT, 11)
    if splintered:
        for a in around(9):
            spot = on_ring((x, y), a, thick * .7, high + .2)
            s.rod([spot, spot + Vector((math.cos(a) * .15, math.sin(a) * .15, s.chance.uniform(.7, 1.7)))], [thick * .26, .03], BURNT, 5)


@model()
def burnt_tree_broken(s):
    """A thick burnt tree whose crown leans off its own stump: 18, 10 and 10."""
    stump(s, 13.6, 4.8, 6, 1.6)
    burnt_bough(s, (13, 4.8, 6.4), (3.4, 4.6, .9), 1.35, 6, .25)
    s.foot = (9, 5)


@model(('burnt_tree_felled', (15.6, 4, 8.6), (15, 5.8, .7), (.6, 7.4, .5)), ('burnt_tree_snapped', (14.2, 5.4, 9.4), (12.4, 4.4, .6), (.2, 2.2, .4)))
def burnt_tree_down(s, trunk, thick_end, thin_end):
    """What stands of a burnt tree, and what lies beside it: 18, 10 and 10."""
    x, y, high = trunk
    stump(s, x, y, high, .85, False)
    for a in (.4, 2.6, 4.6):
        burnt_bough(s, (x, y, high - .3), (x + math.cos(a) * 2.6, y + math.sin(a) * 2.6, high + 1.8), .24, 2, .2)
    burnt_bough(s, thick_end, thin_end, .62, 9, .2)
    s.foot = (9, 5)


@model()
def burnt_tree_forked(s):
    """A bare burnt trunk with two forked boughs on the ground: 18, 10 and 10."""
    stump(s, 10.8, 7.7, 10, .75, False)
    burnt_bough(s, (12.6, 7.4, .5), (9.6, 11, .5), .5, 1, .1)
    burnt_bough(s, (9.4, 4.6, .6), (1.6, 1.4, .5), .5, 3, .25)
    burnt_bough(s, (9.4, 4.6, .6), (7.4, 9.4, .5), .5, 2, .25)
    s.foot = (9, 5)


@model()
def burnt_willow_felled(s):
    """A burnt willow that came down in a fan of thin boughs: 18, 10 and 10."""
    stump(s, 10.4, 4.2, 9, .55, False)
    for at in range(10):
        burnt_bough(s, (16, 4.8, .5), (4.4 + s.chance.uniform(-2, 3), 1 + at * .95, .4 + s.chance.uniform(0, 1.2)), .24, 3, .35)
    s.foot = (9, 5)


@model()
def burnt_tree_bare(s):
    """A burnt tree that lost everything but short stubs: 24 high."""
    s.rod([(noise.noise(Vector((t * .5, 1, 0))) * .5 * (t > 0), noise.noise(Vector((t * .5, 9, 0))) * .5 * (t > 0), 25.4 * t / 9 - .4 * (t == 0)) for t in range(10)], [.95 * (1 - t * .098) for t in range(10)], BURNT, 10)
    for at in range(18):
        t, a = .22 + at * .042, at * 2.4
        reach = 3.4 * (1.05 - t) + .8
        burnt_bough(s, (0, 0, 25 * t), (math.cos(a) * reach, math.sin(a) * reach, 25 * t + reach * .5), .22 * (1.2 - t), 2, .2)
    s.foot = (0, 0)


@model()
def burnt_tree_open(s):
    """A burnt tree with its three great boughs spread: 18 high."""
    s.rod([(noise.noise(Vector((t * .6, 4, 0))) * .4 * (t > 0), noise.noise(Vector((t * .6, 6, 0))) * .4 * (t > 0), 9.4 * t / 6 - .4 * (t == 0)) for t in range(7)], [1.05, .95, .9, .86, .84, .84, .8], BURNT, 11)
    for a, reach, high in ((.3, 4, 15.4), (2.5, 4.6, 15), (4.5, 3.6, 16)):
        elbow = Vector((math.cos(a) * reach * .6, math.sin(a) * reach * .6, 11.4))
        burnt_bough(s, (0, 0, 9), elbow, .52, 0, .15)
        for shift in (-.5, .5):
            burnt_bough(s, elbow, (math.cos(a + shift) * reach * 1.2, math.sin(a + shift) * reach * 1.2, high), .32, 4, .25)
    s.foot = (0, 0)


@model()
def old_tree_roots(s):
    """The roots of the great old tree, spread bare over the ground: 22, 22 and 3."""
    middle = Vector((11, 11, 0))

    def root(start, angle, long, thick, forks):
        path = [start]
        for at in range(5):
            angle += s.chance.uniform(-.3, .3)
            step = path[-1] + Vector((math.cos(angle), math.sin(angle), 0)) * long / 5
            step.z = max(thick * .3, start.z * (1 - (at + 1) / 4)) + s.chance.uniform(0, .25)
            path.append(step)
        s.rod(path, [thick * (1 - at * .15) for at in range(6)], 'bark_grey', 9, False)
        for fork in range(forks):
            root(path[2 + fork % 4], angle + (.75 if fork % 2 else -.75) + s.chance.uniform(-.2, .2), long * s.chance.uniform(.42, .62), thick * .5, forks - 2)

    for a in around(9):
        root(middle + on_ring((0, 0), a, 1.4, 2.1), a, s.chance.uniform(6.4, 8.4), .95, 4)
    s.foot = (11, 11)
