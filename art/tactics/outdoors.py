"""What stands out of doors in Fallout Tactics: board and rail fences, stumps, skulls on sticks, totems, wells, graves and signs."""
import math

from mathutils import Vector, noise

from kitchens import AHEAD, skin
from landmarks import around, on_ring
from machines import hose
from scenery import flame, model, strand
from shapes import turned
from shelving import arch


# ---- fences -------------------------------------------------------------------------------------------------------------

BOARD, RAIL = 'plank_brown', 'wood_tarred'


def ragged_board(s, x, wide, foot, head, stuff, y=.5, lean=0.0):
    """An upright board whose top has split."""
    turn = turned(lean, 'Y')
    s.block((x, y, (foot + head) / 2), (wide, .14, head - foot), stuff, .03, turn)
    for at in (-.25, .2):
        tall = s.chance.uniform(.08, .4)
        s.block(Vector((x, y, (foot + head) / 2)) + turn @ Vector((at * wide, 0, (head - foot) / 2 + tall / 2 - .05)), (wide * .36, .12, tall), stuff, .04, turn)


@model(('board_fence', 6, 'whole'), ('board_fence_split', 6, 'split'), ('board_fence_gap', 6, 'gap'), ('board_fence_low', 6, 'low'),
       ('board_fence_short', 4, 'whole'), ('board_fence_short_gap', 4, 'gap'))
def board_fence(s, wide, state):
    """A length of a fence of old boards three metres high, on two rails. Boards of it are split, short or gone: 6 or 4, 1 and 12."""
    s.foot = (wide / 2, .5)
    for z in (2.6, 6.2, 9.8):
        s.block((wide / 2, .7, z), (wide, .2, .5), BOARD, .04, turned(s.chance.uniform(-.8, .8), 'Y'))
        for x in (.4, wide - .4):
            s.drum((x, .4, z), [(0, .06), (.05, .05)], 'rust_dark', 6, AHEAD)
    s.block((.28, .62, 6), (.5, .5, 12), BOARD, .06)
    count = round((wide - .55) / .72)
    for at in range(count):
        x = .56 + (at + .5) * (wide - .56) / count
        share = (at + .5) / count
        foot, head = s.chance.uniform(.05, .35), 11.6 + s.chance.uniform(-.5, .3)
        if state == 'gap' and .45 < share < .75:
            if share < .6:
                ragged_board(s, x, .62, foot, 4.4 + s.chance.uniform(-1, 1), BOARD)
                s.block((x + .1, .5, 10.4), (.6, .14, 2), BOARD, .03, turned(5, 'Y'))
            continue
        if state == 'split' and .3 < share < .6:
            ragged_board(s, x, .6, foot, 5.6 + share * 2, BOARD)
            ragged_board(s, x, .6, 7.6, head - 1.4, BOARD, .5, s.chance.uniform(-3, 3))
            continue
        if state == 'low' and .15 < share < .55:
            head -= 1.6 + s.chance.uniform(0, .8)
        ragged_board(s, x, .66, foot, head, BOARD, .5, s.chance.uniform(-.7, .7))


@model()
def board_fence_post(s):
    """The post of the board fence: 1, 1 and 12."""
    s.foot = (.5, .5)
    s.block((.5, .5, 6), (.62, .62, 12), BOARD, .07)
    for z in (3, 7, 10.6):
        s.block((.5 + s.chance.uniform(-.2, .2), .18, z), (.1, .06, s.chance.uniform(.6, 1.6)), 'wood_dark', .02)


def split_rail(s, start, end, thick=.24):
    """A rail split from a trunk: rough and a little bent."""
    start, end = Vector(start), Vector(end)
    path = [start.lerp(end, i / 5) + Vector((0, s.chance.uniform(-.05, .05), s.chance.uniform(-.07, .07))) for i in range(6)]
    s.rod(path, [thick * s.chance.uniform(.85, 1.1) for _ in path], RAIL, 7, True, .8)


def tarred_post(s, x, high=5.9):
    s.rod([(x, .5, 0), (x + .02, .5, high * .5), (x, .5, high - .12), (x, .5, high)], [.4, .38, .37, .26], RAIL, 9)


@model(('split_fence_8', 8), ('split_fence_8_sagging', 8, 'sagging'), ('split_fence_8_crossed', 8, 'crossed'), ('split_fence_6', 6), ('split_fence_4', 4), ('split_fence_2', 2))
def split_fence(s, wide, state='whole'):
    """Three tarred rails between two posts. One has slid down, or two are crossed: 8, 6, 4 or 2, 1 and 6."""
    s.foot = (wide / 2, .5)
    first, last = .4, wide - .4
    for x in (first, last):
        tarred_post(s, x)
    if state == 'whole':
        for z in (1.5, 3.2, 4.9):
            split_rail(s, (first, .5, z), (last, .5, z + s.chance.uniform(-.12, .12)))
    else:
        split_rail(s, (first, .5, 1.4), (last, .5, 1.5))
        split_rail(s, (first, .5, 4.9 if state == 'crossed' else 3.9), (last, .5, 5))
        split_rail(s, (first, .36, 4.4), (last, .4, 3.4 if state == 'sagging' else 1.8))
        if state == 'crossed':
            split_rail(s, (first, .62, 1.8), (last, .6, 4.5))


@model()
def tarred_fence_post(s):
    """A single tarred post: 1, 1 and 6."""
    s.foot = (.5, .5)
    tarred_post(s, .5)


@model()
def wire_bale(s):
    """Barbed wire wound round two pairs of stakes: 1, 3 and 4."""
    s.foot = (.5, 1.5)
    for y in (.2, 2.8):
        for x in (.2, .8):
            s.rod([(x, y, 0), (x + s.chance.uniform(-.06, .06), y, 3.8), (x, y, 4.1)], [.12, .11, .04], 'wood_khaki', 7)
    for at in range(20):
        z = .5 + at * .165
        a, b, c, d = ((x, y, z + s.chance.uniform(-.08, .08)) for x, y in ((.06, .08), (.94, .08), (.94, 2.92), (.06, 2.92)))
        for start, end in ((a, d), (b, c)):
            strand(s, start, end, 7, .05)
        s.rod([a, b], .025, 'rust_dark', 4)
        s.rod([d, c], .025, 'rust_dark', 4)


# ---- stumps ----------------------------------------------------------------------------------------------------------------

def trunk(s, middle, levels, stuff, jagged=0.0, wood='wood', lean=(0, 0)):
    """The foot of a trunk with its bark in ridges: pairs of a height and a radius. Its top is sawn, or torn into splinters."""
    count, seed, rings = 32, s.chance.random() * 50, []
    x, y = middle
    for at, (z, radius) in enumerate(levels):
        last = at == len(levels) - 1
        ring = []
        for a in around(count):
            ridge = 1 + .09 * math.sin(a * 9 + seed) + .16 * noise.noise(Vector((math.cos(a) * 2 + seed, math.sin(a) * 2, z * .5)))
            tear = jagged * max(0, noise.noise(Vector((math.cos(a) * 1.4, math.sin(a) * 1.4 + seed, 3))) + .25) + jagged * .3 * (math.sin(a * 13 + seed) > 0) if last else 0
            ring.append((x + lean[0] * z + math.cos(a) * radius * ridge, y + lean[1] * z + math.sin(a) * radius * ridge, z + tear))
        rings.append(s.add(ring))
    skin(s, rings, count, stuff)
    top = levels[-1]
    inner = s.add([(p.x * .8 + (x + lean[0] * top[0]) * .2, p.y * .8 + (y + lean[1] * top[0]) * .2, p.z - (.5 if jagged else .04)) for p in s.points[rings[-1]:rings[-1] + count]])
    skin(s, [rings[-1], inner], count, wood)
    s.face([inner + i for i in range(count)], wood, [(s.points[inner + i].x * .25, s.points[inner + i].y * .25) for i in range(count)])


def roots(s, middle, count, start, reach, thick, stuff, fork=True):
    """Roots that run out over the ground and go under."""
    for angle in around(count, s.chance.uniform(0, 1)):
        far = reach * s.chance.uniform(.65, 1)
        bend = s.chance.uniform(-.5, .5)
        path = [on_ring(middle, angle, start * .7, thick * 2.2), on_ring(middle, angle + bend * .2, start + (far - start) * .35, thick * .9), on_ring(middle, angle + bend * .5, start + (far - start) * .7, thick * .4), on_ring(middle, angle + bend, far, -.06)]
        s.rod(path, [thick * 1.5, thick, thick * .6, thick * .2], stuff, 7)
        if fork:
            for side in (-.35, .35):
                s.rod([path[1], on_ring(middle, angle + side, start + (far - start) * .6, thick * .4), on_ring(middle, angle + side * 1.6, far * .85, -.05)], [thick * .6, thick * .35, thick * .1], stuff, 5)


@model(('stump_torn', 'torn'), ('stump_sawn', 'sawn'))
def small_stump(s, top):
    """The stump of a tree, sawn or snapped, with its roots bare: 3, 3 and 3. The roots reach further."""
    s.foot = (1.5, 1.5)
    if top == 'torn':
        trunk(s, (1.5, 1.5), [(0, 1.25), (.4, 1), (1, .85), (1.6, .8)], 'bark_tan', 1.6, 'wood_brown')
        s.rod([(1.1, 1.8, 1), (.9, 2, 2.4), (1, 2.1, 3)], [.45, .28, .03], 'bark_tan', 7)
        roots(s, (1.5, 1.5), 8, 1, 2.7, .28, 'bark_tan')
    else:
        trunk(s, (1.5, 1.5), [(0, 1.3), (.3, 1.05), (.9, .92), (2, .9)], 'bark_tan', 0, 'wood_brown')
        roots(s, (1.5, 1.5), 7, 1, 2.8, .26, 'bark_tan', False)


@model(('waste_stump_black', 'bark_burnt'), ('waste_stump', 'bark_pale'))
def waste_stump(s, stuff):
    """A tall dead stump whose many roots stand clear of the washed out ground: 5, 5 and 4."""
    s.foot = (2.5, 2.5)
    trunk(s, (2.5, 2.5), [(.4, 1.1), (.9, .9), (1.8, .78), (3, .74), (3.7, .85)], stuff, .25, 'wood_dark' if stuff == 'bark_burnt' else 'wood_brown', (.05, .03))
    roots(s, (2.5, 2.5), 13, .9, 3, .26, stuff)


@model()
def burnt_stump_torn(s):
    """A burnt trunk, snapped off and leaning, half torn out of the ground: 4, 4 and 8."""
    s.foot = (2, 2)
    trunk(s, (1.6, 1.8), [(0, 1.2), (.8, 1), (2.5, .85), (5.2, .8)], 'bark_burnt', 2.6, 'char', (.28, .12))
    roots(s, (1.6, 1.8), 9, .9, 2.9, .28, 'bark_burnt')


# ---- skulls and totems ---------------------------------------------------------------------------------------------------------

@model(('skull_stake_tall', 8.6, 25), ('skull_stake_turned', 7.6, -40), ('skull_stake', 7.4, 5))
def skull_stake(s, high, way):
    """A skull on a stake with a bone and rags tied below it: 1, 1 and 9."""
    s.foot = (.5, .5)
    lean = .03
    s.rod([(.5, .5, 0), (.52, .5, high * .5), (.5 + high * lean, .5, high - .4)], [.17, .15, .11], 'bark_pale', 8)
    top = Vector((.5 + high * lean, .45, high))
    s.skull(top, 1.25, turned(way))
    for at in range(4):
        s.rod([on_ring((.5 + high * lean * .8, .5), a, .19, high - 1.5 - at * .12) for a in around(8)] + [on_ring((.5 + high * lean * .8, .5), 0, .19, high - 1.5 - at * .12)], .045, 'rope', 5)
    s.rod([(.75, .3, high - 1.2), (.72, .25, high - 2.1), (.66, .28, high - 3)], [.12, .07, .11], 'bone', 7)
    s.stone((.45, .25, high - 1.6), (.5, .3, .35), 'ad_orange', .2, 1)
    s.sheet([[(.2 + c * .13, .24 - .04 * math.sin(c + r), high - 1.7 - r * .26) for c in range(4)] for r in range(5)], .04, 'cloth_white')


def carved(s, middle, levels, stuff, relief):
    """A carved pole: a drum whose bands are cut with notches, faces and rings."""
    x, y = middle
    s.drum((x, y, 0), levels, stuff, 18)
    for (z0, r0), (z1, r1) in zip(levels, levels[1:]):
        if z1 - z0 < .7:
            continue
        rows = max(1, round((z1 - z0) / .55))
        for row in range(rows):
            z = z0 + (row + .5) * (z1 - z0) / rows
            radius = r0 + (r1 - r0) * (z - z0) / (z1 - z0)
            count = 7 + row % 2 * 2
            for angle in around(count, row * .4):
                s.block(on_ring((x, y), angle, radius + .01, z), (.08, radius * .55, .2), relief, .04, turned(math.degrees(angle)) @ turned(20 if row % 2 else -20, 'X'))


def hung_skull(s, middle, angle, radius, z, size=.8):
    x, y, _ = on_ring(middle, angle, radius + size * .3)
    s.skull((x, y, z), size, turned(math.degrees(angle) + 90))
    s.rod([on_ring(middle, angle, radius, z + size), (x, y, z + size * .35)], .04, 'rope', 4)


def hide_flag(s, middle, angle, reach, z):
    """A torn hide that hangs from a stick thrust into the pole."""
    tip = Vector(on_ring(middle, angle, reach, z + .5))
    s.rod([on_ring(middle, angle, .4, z), tip], [.12, .07], 'wood_red', 6)
    along = (Vector((*middle, z)) - tip).normalized()
    s.sheet([[tip + along * (c * .25) + Vector((0, 0, -r * .28 - .1 * math.sin(c * 2 + r))) for c in range(5)] for r in range(6)], .05, 'hide')


def cairn(s, middle, count, reach):
    """Red stones heaped round the foot of a pole."""
    for at in range(count):
        size = s.chance.uniform(.7, 1.5)
        s.stone(on_ring(middle, at * 2.4, reach * s.chance.uniform(.45, 1), size * .25), (size * 1.2, size, size * .8), 'rock_red', .3, 2, foot=0)
    for _ in range(6):
        size = s.chance.uniform(.25, .5)
        s.stone(on_ring(middle, s.chance.uniform(0, 7), reach * s.chance.uniform(1.1, 1.6), .1), (size, size, size * .7), 'rock_red', .3, 1, foot=0)


@model(('totem_lamp', 'lamp'), ('totem_hides', 'hides'), ('totem_skull', 'skull'), ('totem_bones_crossed', 'crossed'), ('totem_moss', 'moss'))
def totem(s, kind):
    """The carved poles of the tribes, hung with skulls, hides, bones and lamps: 2 to 4 wide and 14 to 18 high."""
    wide = {'lamp': 2, 'hides': 3, 'skull': 2, 'crossed': 2, 'moss': 4}[kind]
    s.foot = (wide / 2, {'hides': 1.5, 'crossed': 1.5}.get(kind, 1))
    middle = s.foot
    pole, relief = 'wood_totem', 'wood_khaki'
    if kind in ('lamp', 'moss'):
        levels = [(0, 1.05), (.3, 1.1), (3, .95), (3.3, .72), (4.6, .8), (6, 1), (6.4, .7), (8.6, .78), (10.6, 1), (11, .7), (13.4, .82), (14, .95), (14.8, .8), (15.2, .5)]
        if kind == 'moss':
            levels = [(z * 1.17, r * 1.12) for z, r in levels]
        carved(s, middle, levels, pole, relief)
    else:
        carved(s, middle, [(0, 1.05), (.3, 1.12), (2.6, 1), (2.9, 1.1), (5, .98), (5.4, 1.05), (6.8, .98), (7.2, .6), (8.6, .72), (10, 1), (10.4, 1.1), (11.6, .9), (12, .7)], pole, relief)
    if kind == 'lamp':
        for angle, z in ((3.6, 12.2), (.2, 14.4), (5.6, 7.4)):
            hung_skull(s, middle, angle, .85, z, .95)
        s.stone((*middle, 15.2), (.9, .9, .5), 'bone', .1, 1)
        flame(s, (*middle, 15.3), 1.2, .34)
        for turn in range(3):
            s.rod([on_ring(middle, a * .7 + turn * 2.1, 1.02 + .1 * math.sin(a), 11.4 - a * .75) for a in (i * .5 for i in range(10))], .09, 'rope', 6)
        s.stone(on_ring(middle, 4.5, .9, 9.6), (.9, .7, 1.4), 'black', .1, 1)
    elif kind == 'moss':
        s.stone((*middle, .8), (4, 3.6, 2.6), 'moss_dark', .35, 3, foot=0)
        for z in (3, 7.2, 12.6, 16.6):
            for angle in around(4, z):
                s.stone(on_ring(middle, angle, .8, z + s.chance.uniform(-.8, .8)), (1.1, 1.1, 2), 'moss_dark', .4, 1)
        for z in (5.6, 13.6):
            for angle in around(7, z):
                x, y, _ = on_ring(middle, angle, 1.12)
                s.rod([(x, y, z - 1.7), (x, y, z), (x, y, z + 1.7)], [.2, .11, .2], 'bone', 7)
                for end in (-1.75, 1.75):
                    for side in (-.12, .12):
                        s.stone((x + side, y, z + end), (.34, .34, .3), 'bone', .1, 1)
            for turn in range(4):
                s.rod([on_ring(middle, a, 1.3, z - .5 + turn * .34) for a in around(12)] + [on_ring(middle, 0, 1.3, z - .5 + turn * .34)], .08, 'rope', 5)
    else:
        cairn(s, middle, 9 if kind != 'hides' else 14, 1.9 if kind != 'hides' else 2.6)
        for angle, z in ((3.5, 10.4), (4.9, 9.4), (5.9, 10.8)) if kind != 'crossed' else ((3.4, 9.8), (4.4, 10.6), (5.3, 9.8), (6, 11), (.6, 10)):
            hung_skull(s, middle, angle, 1, z, .85)
        if kind == 'crossed':
            for angle, tilt in ((3.7, 40), (5.7, -40), (4.7, 90)):
                spot = Vector(on_ring(middle, angle, .5, 11.6))
                way = turned(tilt, 'Y') @ Vector((0, 0, 1.7))
                s.rod([spot - way, spot, spot + way], [.2, .11, .2], 'wood_red', 7)
        else:
            for angle in (3.1, 6.1):
                hide_flag(s, middle, angle, 2.1, 10.6)
            s.rod([on_ring(middle, 3.8, 2, 11.7), (*middle, 11), on_ring(middle, .6, 2, 11.9)], .12, 'wood_red', 6)
        if kind == 'hides':
            s.stone((*middle, 13), (2, 1.9, 2.1), 'bone', .12, 3)
            for x in (-.42, .42):
                s.stone((middle[0] + x, middle[1] - .85, 13), (.5, .4, .55), 'black', .1, 1)
            s.box((middle[0], middle[1] - .86, 12.35), (.9, .2, .16), 'black')
        else:
            s.rod([(*middle, 12), (*middle, 12.8)], .22, 'bone', 7)
            s.skull((*middle, 13.5), 1.5, turned(-12))


# ---- wells ------------------------------------------------------------------------------------------------------------------------

def stone_ring(s, middle, radius, courses, high, stuff, thick=.8):
    """A round wall of rough blocks laid in courses."""
    count = round(radius * 4.4)
    s.drum((*middle, 0), [(0, radius - .1), (courses * high, radius - .1), (courses * high, radius - thick + .1), (.3, radius - thick + .1)], 'mortar', 30)
    for course in range(courses):
        for at, angle in enumerate(around(count, course % 2 * math.pi / count)):
            long = math.tau * (radius - thick / 2) / count - .07
            s.block(on_ring(middle, angle, radius - thick / 2 + s.chance.uniform(-.04, .04), (course + .5) * high), (thick, long * s.chance.uniform(.92, 1.02), high - .08), stuff, .12, turned(math.degrees(angle) + s.chance.uniform(-2, 2)))


@model()
def village_well(s):
    """A round stone well with a pail in it, and a great wooden wheel on a beam beside it: 9, 7 and 8."""
    s.foot = (4.5, 3.5)
    middle = (4, 3.4)
    stone_ring(s, middle, 3.3, 3, 1.1, 'stone_tan')
    for angle in around(13):
        s.block(on_ring(middle, angle, 2.95, 3.5), (1.2, 1.44, .44), 'stone_tan', .12, turned(math.degrees(angle)))
    s.drum((*middle, 1.2), [(0, 2.5), (.02, 2.45)], 'black', 26)
    wood = 'wood_khaki'
    for y in (5.7, 6.5):
        s.block((7.7, y, 3.9), (.55, .4, 7.8), wood, .08)
    s.block((7.7, 6.1, 7.6), (.5, 1.2, .4), wood, .06)
    s.block((5.4, 6.1, 6.5), (6, .4, .6), wood, .08, turned(6, 'Y'))
    s.rod([(7.6, 6.1, 3), (5.4, 6.1, 6.4)], .18, wood, 7)
    hub = Vector((3.4, 5.6, 6.2))
    for back in (-.12, .12):
        s.rod([hub + Vector((math.cos(a) * 1.75, back, math.sin(a) * 1.75)) for a in around(24)] + [hub + Vector((1.75, back, 0))], .16, wood, 7)
    for angle in around(6):
        s.rod([hub, hub + Vector((math.cos(angle) * 1.7, 0, math.sin(angle) * 1.7))], .11, wood, 6)
    s.drum(hub + Vector((0, .35, 0)), [(0, .3), (.7, .3)], 'iron', 12, AHEAD)
    s.drum((8.1, 5.3, 3.8), [(0, .42), (.2, .42), (.3, .2)], 'iron', 14, AHEAD)
    s.rod([(3.4, 3.8, 6.1), (3.4, 3.7, 3.4)], .05, 'rope', 5)
    s.drum((3.4, 3.7, 2.2), [(0, .42), (.1, .46), (1, .6), (1.02, .52), (.15, .4)], 'steel_rusty', 16)
    s.rod([(2.85, 3.7, 3.1), (3.1, 3.7, 3.5), (3.7, 3.7, 3.5), (3.95, 3.7, 3.1)], .05, 'iron', 5)


@model()
def boarded_well(s):
    """A low well of stones closed with a lid of planks: 7, 7 and 4."""
    s.foot = (3.5, 3.5)
    middle = (3.5, 3.5)
    stone_ring(s, middle, 3.3, 3, 1.1, 'stone_olive')
    for angle in around(14):
        s.stone(on_ring(middle, angle, 3, 3.4), (1.2, 1.3, .7), 'stone_tan', .15, 2)
    for at in range(8):
        y = .55 + at * .84
        half = math.sqrt(max(.4, 3.2 ** 2 - (y - 3.5) ** 2)) + s.chance.uniform(-.1, .25)
        s.block((3.5, y, 3.86), (half * 2, .78, .2), 'plank_brown', .04, turned(s.chance.uniform(-1.5, 1.5)))
    for x in (2, 5):
        s.block((x, 3.5, 4.04), (.5, 5.2, .16), 'plank_brown', .04)


# ---- graves --------------------------------------------------------------------------------------------------------------------------

GRAVE = 'stone_grave'


def moss(s, x0, x1, y, z, count):
    """Moss that hangs from the arms of a cross."""
    for at in range(count):
        x, long = x0 + (x1 - x0) * (at + .5) / count, s.chance.uniform(.3, 1)
        s.rod([(x, y, z), (x + s.chance.uniform(-.06, .06), y - .02, z - long * .6), (x, y, z - long)], [.05, .06, .01], 'moss_dark', 5)


def cross(s, foot, high, arms, wide, thick=.55, ring=False):
    """A stone cross whose arms end in broader feet."""
    middle = foot + high * .66
    s.block((2, .5, foot + high / 2), (wide, thick, high), GRAVE, .09)
    s.block((2, .5, middle), (arms, thick, wide), GRAVE, .09)
    for x in (2 - arms / 2, 2 + arms / 2):
        s.block((x, .5, middle), (.24, thick + .06, wide * 1.4), GRAVE, .07)
    s.block((2, .5, foot + high), (wide * 1.4, thick + .06, .24), GRAVE, .07)
    if ring:
        s.rod([(2 + math.cos(a) * arms * .36, .5, middle + math.sin(a) * arms * .36) for a in around(28)] + [(2 + arms * .36, .5, middle)], .17, GRAVE, 8)
        s.drum((2, .24, middle), [(0, .34), (.1, .3)], GRAVE, 14, AHEAD)
    moss(s, 2 - arms / 2, 2 + arms / 2, .24, middle - wide / 2, 11)


def slab(s, wide, high, base):
    """A grave stone with a round head and lines cut into it."""
    arch(s, 2 - wide / 2, 2 + wide / 2, .5, base, .9, .6, GRAVE, high - 1)
    arch(s, 2 - wide / 2 + .3, 2 + wide / 2 - .3, .19, base + .4, .7, .06, 'stone', high - 1.7)
    for at in range(4):
        long = wide * s.chance.uniform(.35, .55)
        s.box((2, .15, base + 1.1 + at * .5), (long, .04, .1), 'stone_dark')
    if base:
        s.block((2, .5, base / 2), (wide + .7, 1.1, base), GRAVE, .1)


@model(('grave_ring_cross', 'ring'), ('grave_slab_lamp', 'lamp'), ('grave_slab_low', 'low'), ('grave_cross', 'cross'), ('grave_cross_based', 'based'), ('grave_cross_stepped', 'stepped'), ('grave_slab', 'slab'))
def grave_stone(s, form):
    """A grave stone: a slab with a round head or a cross hung with moss: 4, 1 and 6."""
    s.foot = (2, .5)
    if form == 'ring':
        s.block((2, .5, .3), (1.7, 1.1, .6), GRAVE, .1)
        cross(s, .6, 5, 2.9, .7, .5, True)
    elif form in ('lamp', 'low', 'slab'):
        slab(s, *{'lamp': (2.9, 4.4, 0), 'low': (2.6, 3.4, .5), 'slab': (2.7, 4.5, 0)}[form])
        if form == 'lamp':
            s.drum((2.3, -.4, 0), [(0, .28), (.1, .4), (.5, .46), (.8, .3), (.95, .34), (.9, .22)], 'clay_red', 16)
            flame(s, (2.3, -.4, .85), .8, .22)
    elif form == 'cross':
        cross(s, 0, 4.8, 2.6, .7)
        s.block((2, .5, .25), (1.3, .9, .5), GRAVE, .1)
    else:
        steps = 1 if form == 'based' else 3
        for at in range(steps):
            s.block((2, .5, .25 + at * .4), (2.8 - at * .55, 2 - at * .4, .5), GRAVE, .09)
        cross(s, steps * .4, 5.4 - steps * .2, 2.7, .74)


@model()
def grave_obelisk(s):
    """A tapering stone on two steps, with a cross on its head: 3, 3 and 7."""
    s.foot = (1.5, 1.5)
    stuff = 'stone_olive'
    s.block((1.5, 1.5, .25), (3, 3, .5), stuff, .1)
    s.block((1.5, 1.5, .7), (2.4, 2.4, .5), stuff, .12)
    s.box((1.5, 1.5, 2.9), (1.9, 1.9, 4), stuff, None, .72)
    s.box((1.5, 1.5, 5.2), (1.4, 1.4, .7), stuff, None, .2)
    s.block((1.5, 1.5, 6.3), (.2, .2, 1.7), 'copper_worn', .05)
    s.block((1.5, 1.5, 6.5), (1.1, .2, .2), 'copper_worn', .05)
    s.block((1.5, .6, 2.5), (1, .1, 1.4), 'stone', .04, turned(-4, 'X'))


@model()
def grave_urn(s):
    """A dark square pillar with a roof of its own and an urn on it: 3, 3 and 5."""
    s.foot = (1.5, 1.5)
    stuff = 'stone_dark'
    for z, wide, high in ((.2, 3, .4), (.55, 2.5, .35), (2, 1.9, 2.7), (3.4, 2.5, .3)):
        s.block((1.5, 1.5, z), (wide, wide, high), stuff, .08)
    s.box((1.5, 1.5, 3.85), (2.3, 2.3, .6), stuff, None, .35)
    s.drum((1.5, 1.5, 4.1), [(0, .3), (.12, .16), (.3, .4), (.6, .46), (.85, .3), (.95, .08)], stuff, 16)
    for turn in range(4):
        way = turned(turn * 90)
        s.block(Vector((1.5, 1.5, 2)) + way @ Vector((0, -.96, 0)), (1.3, .08, 1.9), 'stone_grave', .03, way)


# ---- signs and street things ------------------------------------------------------------------------------------------------------------

@model()
def street_board(s):
    """A framed board on two plate feet, its poster peeling and worn: 5, 1 and 7."""
    s.foot = (2.5, .5)
    paint = 'paint_verdigris'
    for x in (.3, 4.7):
        s.block((x, .5, 3.6), (.3, .3, 7), paint, .07, None, 'rust')
        s.block((x, .5, .1), (.8, 2.2, .16), paint, .04, None, 'rust')
        s.block((x, .5, .45), (.36, 1, .6), paint, .1, None, 'rust')
    for z in (1.6, 6.95):
        s.block((2.5, .5, z), (4.7, .3, .3), paint, .07, None, 'rust')
    s.block((2.5, .5, 4.3), (4.3, .14, 5.2), paint, .03)
    for side in (-1, 1):
        for _ in range(16):
            x, z = s.chance.uniform(.9, 4.1), s.chance.uniform(2.2, 6.4)
            s.box((x, .5 + side * .08, z), (s.chance.uniform(.3, 1.1), .02, s.chance.uniform(.3, 1.2)), s.chance.choice(('ad_cream', 'ad_grey', 'steel_dark', 'ad_cream')), turned(s.chance.uniform(-8, 8), 'Y'))


@model()
def street_arrow(s):
    """A bent sign plate on a thin pole: 2, 1 and 9."""
    s.foot = (1, .5)
    s.rod([(1, .5, 0), (1.03, .5, 4.5), (1, .5, 9)], .12, 'paint_verdigris', 9)
    s.drum((1, .5, 0), [(0, .4), (.08, .38), (.14, .2)], 'steel_dark', 12)
    grid = [[(-.4 + c * .35, .36 - .5 * (c / 8 - .4) ** 2 * 1.6, 7.2 + r * .4 + .2 * math.sin(c * .5)) for c in range(9)] for r in range(4)]
    s.sheet(grid, .06, 'ad_cream')
    for r, z in ((0, 7.5), (1, 7.9), (2, 8.2)):
        s.box((.9 + r * .1, .27, z), (1.4 - r * .3, .04, .12), 'steel_dark', turned(-3, 'Y'))
    for z in (7.4, 8.3):
        s.block((1, .42, z), (.36, .3, .12), 'steel', .03)


@model()
def air_pump(s):
    """A tall rusty pillar for air and water, its hose hung on its side: 2, 3 and 9."""
    s.foot = (1, 1.5)
    paint, worn = 'cabinet_rusty', 'rust'
    s.block((1, 1.5, .12), (1.5, 1.7, .24), worn, .05)
    s.box((1, 1.5, 3.3), (1.3, 1.3, 6.2), worn, turned(180, 'X'), .66)
    s.block((1, 1.45, 7.2), (1.8, 2.3, 1.9), paint, .16, None, worn)
    s.block((1, 1.45, 8.35), (1.5, 2, .5), paint, .2, None, worn)
    s.drum((1, 1.4, 8.6), [(0, .4), (.16, .34), (.26, .1)], worn, 14)
    s.block((1, .26, 7.3), (1.3, .14, 1), 'steel_dark', .05)
    s.drum((1, .2, 7.35), [(0, .42), (.08, .4), (.05, .34)], 'ad_cream', 16, AHEAD)
    hose(s, [(1.9, 1.2, 6.9), (2.2, 1, 5.4), (2.15, .8, 3.2), (2.3, 1.1, 2.4), (2.4, 1.5, 3.4), (2.2, 1.7, 5.2), (1.9, 1.7, 5.9)], .11, 'rubber')
    s.rod([(1.7, 1.7, 6), (2.1, 1.7, 5.9)], .12, 'steel', 7)
    s.rod([(1.9, 1.7, 5.9), (2, 1.7, 5.1), (2.1, 1.5, 4.8)], [.12, .1, .06], 'brass', 7)


@model()
def fire_plug(s):
    """A street hydrant with three mouths and a domed cap: 2, 1 and 4."""
    s.foot = (1, .5)
    red = 'hydrant_red'
    s.drum((1, .5, 0), [(0, .62), (.16, .62), (.2, .46), (.5, .42), (2.3, .42), (2.36, .58), (2.55, .58), (2.6, .5), (2.9, .46), (3.15, .34), (3.3, .16), (3.5, .16), (3.52, .1)], red, 20)
    for angle in around(8):
        s.drum(on_ring((1, .5), angle, .53, .16), [(0, .07), (.08, .06)], 'rust', 6)
        s.drum(on_ring((1, .5), angle, .51, 2.55), [(0, .06), (.08, .05)], 'rust', 6)
    for turn, wide, reach in ((turned(90, 'Y'), .22, .72), (turned(-90, 'Y'), .22, .72), (AHEAD, .3, .74)):
        s.drum((1, .5, 1.8), [(0, wide), (reach - .2, wide), (reach - .18, wide + .1), (reach, wide + .1), (reach + .03, .12), (reach + .14, .1)], red, 14, turn)


@model()
def jointed_lamp(s):
    """A reading lamp on two sprung arms: 1, 3 and 2."""
    s.foot = (.5, 1.5)
    s.drum((.5, 2.4, 0), [(0, .45), (.1, .45), (.16, .3), (.2, .08)], 'paint_verdigris', 18)
    knee, head = Vector((.5, 2.8, 1.35)), Vector((.5, 1, 1.95))
    for x in (-.06, .06):
        off = Vector((x, 0, 0))
        s.rod([Vector((.5, 2.4, .2)) + off, knee + off], .035, 'paint_verdigris', 6)
        s.rod([knee + off, head + off], .035, 'paint_verdigris', 6)
    for spot in (knee, head):
        s.stone(spot, (.2, .16, .16), 'steel_dark', 0, 1)
    s.drum(head, [(0, .1), (.12, .16), (.3, .2), (.6, .44), (.58, .4), (.3, .16)], 'paint_verdigris', 18, turned(150, 'X'))
