"""Large wrecks and rough timber of Fallout Tactics: a tanker, a bulldozer, a caravan, a log barrier, bracings, steps and what shops left behind."""
import math

from mathutils import Vector

from furniture import drum
from junk import crate
from landmarks import around, chain, hanging, lettering, on_ring
from machines import ribs
from scenery import model, wheel
from shapes import turned
from snow import snow_heap

AHEAD = turned(90, 'X')
SIDEWAYS = turned(90, 'Y')


# ---- timber --------------------------------------------------------------------------------------------------------

@model(('roof_support', 6.2), ('roof_support_low', 8))
def roof_support(s, drop):
    """A squared post with a long arm that a chain holds up. It stands on its post: 1 and 1, the arm 14 long, 20 high."""
    s.foot = (.5, .5)
    s.box((.5, .5, 10), (1.1, 1.1, 20), 'wood_brown')
    low, high = Vector((.2, .5, 20 - drop)), Vector((-13.6, .5, 20 - drop + .8))
    way = high - low
    s.box((low + high) / 2, (way.length, .7, .9), 'wood', turned(math.degrees(math.atan2(way.z, -way.x)), 'Y'))
    for at in range(9):
        spot = low.lerp(high, .3 + at * .075)
        s.stone(spot - Vector((0, .4, 0)), (.2, .16, .2), 'iron', 0, 1)
    grip = low.lerp(high, .78) + Vector((0, 0, .7))
    s.box(grip, (1.3, .8, .7), 'iron')
    chain(s, hanging((0, .5, 18), grip + Vector((.4, 0, .3)), .5), .16, 'steel_dark')


@model()
def hut_posts(s):
    """Two posts side by side with a block between them: 2, 2 and 10."""
    for y in (.5, 1.5):
        s.box((1, y, 5), (.7, .6, 10), 'wood_orange', turned(s.chance.uniform(-.6, .6), 'X'))
    s.box((1, 1, 5.6), (.5, .6, .7), 'wood_orange')


@model()
def log_on_trestles(s):
    """A thick log across two crossed trestles, chained at one end: 20, 4 and 5."""
    s.rod([(.4, 2, 3.2), (7, 2.1, 3.4), (13, 1.9, 3.3), (19.8, 2, 3.5)], [1.15, 1.1, 1, .92], 'bark', 14)
    s.drum((.36, 2, 3.2), [(-.04, 1.08), (0, 1.08)], 'wood', 14, SIDEWAYS)
    for x in (4, 15.4):
        for side in (-1, 1):
            s.rod([(x + side * .5, 2 - side * 1.7, 0), (x, 2 + side * 1.1, 3.6)], .22, 'wood_grey', 6)
            s.rod([(x - side * 1.3, 2 + side * .7, 0), (x, 2, 2.3)], .17, 'wood_grey', 6)
    for shift in (0, .7):
        chain(s, [(1.4 + shift, 2 + math.sin(a) * 1.3, 3.25 + math.cos(a) * 1.3) for a in around(14) + [math.tau]], .15, 'steel_dark')
    chain(s, [(1.6, .8, 2.8), (1.3, .5, .9), (1, .3, .12), (2.4, -.2, .12), (3.2, .5, .12), (4, 0, .12)], .15, 'steel_dark')


@model()
def log_barrier(s):
    """A long screen of mesh on slanting timber frames between two square towers: 8, 29 and 14."""
    dark = 'wood_brown'
    for y in (1, 28):
        for x in (5.6, 7):
            for shift in (-.6, .6):
                s.box((x, y + shift, 7), (1.2, 1, 14), dark)
        for z in (2, 6, 10):
            s.box((6.3, y, z), (2.9, 2.4, .5), 'iron_brown')
    for z in (3, 7, 11, 12.6):
        s.box((6.6, 14.5, z), (.7, 25.6, .8), dark)
    for at in range(52):
        s.rod([(6.3, 2 + at * .49, 1), (6.3, 2 + at * .49, 12.6)], .04, 'steel_dark', 4)
    for at in range(24):
        s.rod([(6.3, 1.8, 1 + at * .49), (6.3, 27.2, 1 + at * .49)], .04, 'steel_dark', 4)
    s.box((1, 14.5, .4), (.9, 26, .8), dark)
    for at in range(5):
        y = 3 + at * 5.75
        s.box((3.6, y, .4), (7, 1, .8), dark)
        s.rod([(.9, y, .4), (1.4, y, 7), (3.4, y, 11), (6.3, y, 12.4)], .48, dark, 4)
        s.rod([(1, y, 5), (6.2, y, 1)], .3, dark, 4)
        for x, z in ((1.2, .6), (1.4, 7), (3.4, 11)):
            s.box((x, y, z), (1.2, 1.3, 1.1), 'iron_brown')
    for x, z in ((1.4, 7), (3.4, 11)):
        s.rod([(x, 1, z), (x, 28, z)], .42, 'iron_brown', 9)


@model()
def pole_broken(s):
    """A splintered stump with its pole lying before it, the cross arms smashed: 4, 17 and 7."""
    for at in range(9):
        a = at * math.tau / 9
        spot = on_ring((2, 15.6), a, .5)
        s.rod([spot, spot + Vector((0, 0, s.chance.uniform(4.2, 6.8)))], [.34, .08], 'wood_grey', 5)
    s.rod([(2, 14.6, 1.6), (2.1, 9, 1), (1.9, 2.4, .7)], [.62, .55, .48], 'wood_grey', 9)
    for y, z, turn, long in ((1.4, .9, 12, 4), (3, 1, -20, 3.6), (4.2, 1.1, 34, 2.8)):
        s.box((2, y, z), (long, .36, .4), 'wood_grey', turned(turn) @ turned(s.chance.uniform(-16, 16), 'Y'))
        for x in (-1.4, -.5, .5, 1.4):
            spot = Vector((2, y, z + .2)) + turned(turn) @ Vector((x * long / 4, 0, 0))
            s.drum(spot, [(0, .14), (.2, .3), (.4, .3), (.5, .18), (.7, .22)], 'stone_olive', 8)
    for side in (-1, 1):
        s.rod([(2 + side, 2, .8), (2 + side * 2, 5, .1), (2 + side * 1.4, 8, .06), (2 + side * 2.2, 10, .06)], .05, 'rubber', 4)
    for _ in range(26):
        spot = on_ring((2, 15.6), s.chance.uniform(0, 6.3), s.chance.uniform(.7, 1.3))
        s.rod([spot, spot + Vector((s.chance.uniform(-.5, .5), s.chance.uniform(-.5, .5), s.chance.uniform(.8, 2)))], [.05, .01], 'dry_leaf', 3)


@model(('dirt_step_6', 6), ('dirt_step_4', 4), ('dirt_step_2', 2))
def dirt_step(s, wide):
    """A step of trodden earth behind a front of field stones: 2 deep and 4 high."""
    s.box((wide / 2, 1.1, 1.95), (wide, 1.8, 3.9), 'dirt')
    for row in range(5):
        for at in range(int(wide * 1.25)):
            size = s.chance.uniform(.75, 1.1)
            s.stone((.4 + at * .8 + (row % 2) * .3, .35, .4 + row * .78), (size * 1.1, size * .8, size * .85), s.chance.choice(('stone_olive', 'rock_brown', 'stone_tan')), .3, 1)


# ---- wrecks --------------------------------------------------------------------------------------------------------

def bagged(s, spots, stuff='sackcloth'):
    for x, y, z, turn in spots:
        s.bag((x, y, z), 2, 1.1, .6, stuff, turned(turn))


@model()
def tanker(s):
    """The burnt tank of a lorry with an open walk along its top: 10, 42 and 12."""
    skin = 'rust_red'
    side = [(1.2, 2.6), (.5, 4), (.5, 7.6), (1.2, 9.6), (2.6, 10.3), (7.4, 10.3), (8.8, 9.6), (9.5, 7.6), (9.5, 4), (8.8, 2.6)]
    rings = []
    for y, wide in ((0, .5), (.6, .8), (1.8, .95), (3.6, 1), (41, 1), (41.6, .97)):
        rings.append([(5 + (x - 5) * wide, y, 6 + (z - 6) * (wide if y > 40 else .4 + wide * .6)) for x, z in side + side[:1]])
    s.sheet(rings, .12, skin)
    s.box((5, 41.5, 6.3), (8.2, .2, 7), skin)
    s.box((5, .1, 6.2), (4.6, .3, 5.4), skin)
    for x in (2.8, 7.2):
        s.box((x, 21, 10.9), (.24, 37, 1), 'rust')
    for y in (2.6, 39.4):
        s.box((5, y, 10.9), (4.6, .24, 1), 'rust')
    for at in range(6):
        s.drum((5, 6 + at * 6, 10.2), [(0, 1.3), (.3, 1.3), (.4, 1), (.2, .9)], 'rust', 16)
        s.box((5, 9 + at * 5.6, 10.5), (4.4, .3, .3), 'rust_dark')
    for x in (1.4, 8.6):
        s.box((x, 21, 2.3), (.5, 37, .5), 'rust_dark')
        for y in (29.6, 33.4, 37.6):
            if (x, y) == (1.4, 37.6) or x > 5:
                wheel(s, (x, y, 1.7), 1.7, 1.1, True, 0)
            else:
                s.drum((x - .5, y, 1.8), [(0, 1.3), (.1, 1.4), (1, 1.4), (1.1, .8)], 'rust_dark', 16, SIDEWAYS)
        s.box((x, 20, 1.6), (1.4, 7, 1.8), 'rust')
        s.rod([(x, 9.4, 2.4), (x, 9.4, .3)], .24, 'rust_dark', 6)
        s.box((x, 9.4, .15), (1.1, 1.1, .3), 'rust_dark')
    for x in (3.4, 6.6):
        s.rod([(x, 42, 2), (x, 42, 11.6)], .11, 'rust_dark', 5)
    for at in range(9):
        s.rod([(3.4, 42, 2.6 + at), (6.6, 42, 2.6 + at)], .08, 'rust_dark', 5)


@model()
def bulldozer(s):
    """A dead bulldozer used as a post, with bags, crates and drums about it: 19, 24 and 14."""
    body, dark = 'rust', 'rust_dark'
    for x in (6, 15):
        path = [(8, 1), (16.5, 1), (18.6, 2.4), (18.4, 4.2), (16.6, 5), (8, 5), (6.2, 4), (6.2, 2)]
        for at, (y, z) in enumerate(path):
            nxt = path[(at + 1) % len(path)]
            for part in range(3):
                spot = Vector((x, y, z)).lerp(Vector((x, *nxt)), part / 3)
                s.box(spot, (2.4, 1.2, .5), dark, turned(math.degrees(math.atan2(nxt[1] - z, nxt[0] - y)), 'X'))
        for y in (8.6, 11, 13.4, 16):
            s.drum((x - .8, y, 2.4), [(0, 1.2), (1.6, 1.2)], body, 14, SIDEWAYS)
        s.box((x, 12.4, 3), (1.4, 8.6, 1.4), body)
    s.box((10.5, 9.4, 6.2), (5, 6.4, 5.6), body, None, .95)
    s.box((10.5, 6.1, 6), (4.6, .3, 5), 'char')
    ribs(s, (8.7, 5.9, 6), (12.3, 5.9, 6), 9, (.14, .2, 4.8), 'steel_rusty')
    s.box((10.5, 15.4, 5.6), (6.6, 5.6, 3), body)
    s.box((10.5, 17.6, 8.6), (6.4, 1.6, 4), body)
    for x in (8, 13):
        s.rod([(x, 9, 9), (x, 9, 13.8)], .34, dark, 8)
    s.sheet([[(8 + c * 5 / 14, 10 + r * 4, 11 - r * 1.6 + (.12 if c % 2 else -.12)) for c in range(15)] for r in range(2)], .06, 'steel_rusty')
    curve = [(3.6, .3), (2.9, 1.6), (2.8, 3.2), (3.2, 4.8), (3.9, 5.8)]
    s.sheet([[(x, y, z) for x in (.6, 5, 10, 15, 18.6)] for y, z in curve], .3, 'steel_rusty')
    for x in (4.4, 16.6):
        s.rod([(x, 12, 2.6), (x, 3.4, 1.6)], .5, body, 6)
        s.rod([(x, 7.6, 5.6), (x, 3.6, 3.6)], .3, dark, 7)
    s.rod([(15.4, 6.6, 5), (14.6, 7, 12.6)], .4, body, 6)
    bagged(s, ((10, 8.4, 9.2, 10), (11.4, 10.4, 9.3, 70), (9, 15.4, 7.4, 30), (12, 14.6, 7.4, -20), (10.4, 17.6, 10.9, 4), (6, 12, 5.6, 80)))
    for x, y, turn in ((2.4, 9.4, 12), (1.8, 13, -20), (3.6, 7.8, 40)):
        crate(s, (x, y, 1), (2.8, 2.6, 2), turned(turn))
    drum(s, (2.4, 5.4, 0), 'paint_pale', 'steel', turned(6))
    drum(s, (1.4, 17, 1.2), 'paint_pale', 'steel', turned(24) @ AHEAD)
    for _ in range(7):
        s.box((s.chance.uniform(.4, 4), s.chance.uniform(5, 19), .15), (1.1, .5, .3), 'cloth_white', turned(s.chance.uniform(0, 180)))
    s.points = [Vector((p.x, p.y * 1.36, p.z)) for p in s.points]


@model()
def caravan(s):
    """A rounded caravan in blue and rust, dug in behind crates: 14, 24 and 13."""
    outline = [(2.6, 1.6), (2.4, 6), (3.4, 9.2), (6, 11.4), (10, 12.2), (14, 11.4), (17.6, 9), (20, 5.8), (20.8, 1.6)]
    for x in (3.2, 11.4):
        s.sheet([[(x, y, 1.4) for y, _ in outline], [(x, y, z) for y, z in outline]], .14, 'car_blue')
    s.sheet([[(x, y, z) for y, z in outline] for x in (3, 3.4, 7.3, 11.2, 11.6)], .16, 'car_blue')
    for y, z in ((5, 9.9), (12, 11.95), (17.4, 9.2)):
        s.rod([(2.9, y, z), (11.7, y, z + .1)], .1, 'steel_rusty', 5)
    s.box((3.06, 17, 5.2), (.2, 2.6, 6.8), 'rust')
    s.box((2.96, 17, 7), (.14, 1.7, 1.7), 'char')
    s.box((3.02, 10, 7.2), (.14, 4.6, 2.2), 'char')
    for y in (8, 10, 12):
        s.box((2.96, y, 7.2), (.14, .16, 2.4), 'steel')
    s.box((7.3, 2.36, 6.2), (5, .3, 2.2), 'char', turned(-9, 'X'))
    s.rod([(2.9, 12 + math.cos(a) * 2, 1.4 + math.sin(a) * 2) for a in (math.pi * i / 10 for i in range(11))], .22, 'steel_rusty', 6)
    wheel(s, (3.5, 12, 1.4), 1.5, .9, True, 0)
    for x, y, z, size in ((6, 9, 11.8, .5), (9, 14.6, 11, .7), (3, 6, 3.4, .6), (3, 14.4, 4, .8), (3, 19, 3, .5)):
        s.stone((x, y, z), (size * 2.4, size * 3, size * 1.2) if z > 10 else (.2, size * 3, size * 3), 'rust', .3, 2)
    spots = [(1.4, 4 + at * 2.9, 1) for at in range(6)] + [(3 + at * 2.9, 1.4, 1) for at in range(4)] + [(12.8, 4.4 + at * 3.4, 1) for at in range(5)] + [(6, 22.4, 1), (9.4, 22.6, 1)]
    for x, y, z in spots:
        crate(s, (x, y, z), (2.4, 2.4, 2), turned(s.chance.uniform(-24, 24)))
    crate(s, (7.4, 12, 12.4), (2.4, 2, 1.4), turned(16))
    bagged(s, ((1.6, 9.8, 2.4, 60), (6, 1.6, 2.4, 10), (12.6, 10, 2.4, 80)))


@model()
def dud_bomb(s):
    """The tail of a great bomb sticking out of blown earth: 10, 10 and 6."""
    snow_heap(s, 10, 10, 1.7, 'dirt')
    turn = turned(24) @ turned(-40, 'X')
    for at in range(4):
        way = turn @ turned(at * 90, 'Z')
        s.box(Vector((5, 5, 3)) + way @ Vector((1.5, 0, 0)), (2.6, .24, 4), 'drum_ochre', way, .8)
    s.drum(Vector((5, 5, 3)) + turn @ Vector((0, 0, -2.6)), [(0, 1.5), (2, 1.3), (4, .8), (4.6, .7)], 'rust_bright', 14, turn)
    s.drum(Vector((5, 5, 3)) + turn @ Vector((0, 0, 1.4)), [(0, 1.7), (1.2, 1.7), (1.2, 1.5), (0, 1.5)], 'drum_ochre', 16, turn)


# ---- shops and signs -----------------------------------------------------------------------------------------------

@model()
def news_stand(s):
    """A plank stand under a holed roof, its papers fallen out of the rack: 16, 8 and 11."""
    dull = 'wood_grey'
    for at in range(17):
        s.box((1 + at * .88, 7.2, 4.2), (.84, .2, 8.4), dull, turned(s.chance.uniform(-1, 1), 'Y'))
    for x in (1, 15):
        for at in range(6 if x < 5 else 3):
            s.box((x, 7 - at * 1.04, 4.2), (.2, 1, 8.4), dull)
    for x in (1, 15):
        s.box((x, 1, 4.1), (.5, .5, 8.2), dull)
    for at in range(19):
        x = .5 + at * .84
        if at in (8, 9):
            s.box((x, 1.6, 8.5), (.8, 3, .16), 'wood_red', turned(-10, 'X'))
            s.box((x, 6.6, 9.4), (.8, 2.4, .16), 'wood_red', turned(10, 'X'))
        else:
            s.box((x, 4, 8.9), (.8, 8.2, .16), 'wood_red', turned(10, 'X') @ turned(s.chance.uniform(-2, 2), 'Y'))
    s.box((4.4, 1.6, 1.1), (6.4, .2, 2), dull)
    for row in range(3):
        s.box((4.4, 2.2 + row * .9, 1.6 + row * 1.1), (6.2, .9, .16), dull, turned(28, 'X'))
        for at in range(5):
            if s.chance.random() < .75:
                s.box((2.2 + at * 1.1, 2 + row * .9, 2.1 + row * 1.1), (.8, .16, 1.1), s.chance.choice(('cloth_white', 'concrete_grey')), turned(-24, 'X') @ turned(s.chance.uniform(-6, 6), 'Y'))
    s.box((7, 1.8, 2.6), (.4, .3, 6), dull, turned(38, 'Y'))
    for x, y, high in ((9.6, 3, 6), (13, 4, 9), (11.4, 1.6, 3)):
        for at in range(high):
            s.box((x, y, .1 + at * .16), (1.2, .9, .14), 'cloth_white', turned(s.chance.uniform(-9, 9)))
    for x, turn in ((10.4, 20), (12.2, -34)):
        s.box((x, 2.4, 1.4), (.4, .2, 3.4), dull, turned(turn, 'Y'))


@model()
def cola_plate(s):
    """A framed tin plate for a drink: 8, 1 and 7."""
    s.box((4, .6, 3.5), (7.4, .16, 6.4), 'paint_red')
    for z in (.2, 6.8):
        s.box((4, .5, z), (8, .4, .4), 'rust')
    for x in (.2, 7.8):
        s.box((x, .5, 3.5), (.4, .4, 7), 'rust')
    lettering(s, 'NUKA', (4, .48, 4.8), 2.1, 'cloth_white', .06)
    lettering(s, 'COLA', (4, .48, 2.2), 2.1, 'cloth_white', .06)


@model()
def subway_post(s):
    """A thin iron post in a thicker foot: 1, 1 and 12."""
    s.drum((.5, .5, 0), [(0, .45), (5, .45), (5.2, .34), (11.6, .34), (11.7, .42), (12, .3)], 'rust', 12)


@model()
def subway_sign(s):
    """A round sign with two wings: 11, 1 and 2."""
    s.sheet([[(x, .5, 1 + side * high) for x, high in ((0, .04), (1.6, .4), (4, .74), (5.5, .8), (7, .74), (9.4, .4), (11, .04))] for side in (-1, 1)], .24, 'rust_brown')
    s.drum((5.5, .75, 1), [(0, 1), (.5, 1), (.6, .8)], 'rust', 20, AHEAD)
    lettering(s, 'SUBWAY', (5.5, .1, 1), .42, 'cloth_white', .05)


@model()
def small_sign(s):
    """A holed plate on a short post: 2, 1 and 5."""
    s.rod([(1, .6, 0), (1.05, .6, 4.8)], .13, 'iron_pale', 6)
    s.box((1, .4, 3.7), (1.5, .1, 2), 'cloth_white', turned(5, 'Y'))
    for x, z in ((.8, 4.2), (1.3, 3.4), (.9, 3)):
        s.stone((x, .34, z), (.28, .06, .28), 'rust_dark', .1, 1)


@model()
def coffee_machine(s):
    """A steel machine for coffee: 2, 3 and 2."""
    s.box((1, 1.5, .1), (1.9, 2.9, .2), 'steel_rusty')
    s.box((1, 2.2, 1.1), (1.8, 1.4, 1.8), 'steel')
    s.box((1, 1.1, 1.7), (1.8, 1, .6), 'steel')
    for x in (.5, 1.5):
        s.drum((x, .9, 1), [(0, .22), (.4, .26)], 'iron_pale', 10)
        s.rod([(x, .7, 1.2), (x, 0, 1.1)], .07, 'rubber', 5)
        s.stone((x, .56, 1.7), (.22, .1, .22), 'brass_dark', 0, 1)


@model()
def balance_scale(s):
    """A dark scale with a tray and its weights box: 3, 6 and 1."""
    s.box((1.5, 1.4, .5), (2.4, 2.4, 1), 'barrel_brown')
    s.box((1.5, 4.6, .3), (2.4, 2.4, .5), 'barrel_brown')
    s.drum((1.5, 4.6, .6), [(0, .8), (.2, 1.1), (.3, 1.1), (.1, .7)], 'steel_rusty', 16)
    s.rod([(1.5, 2.4, .8), (1.5, 3.8, .9)], .16, 'rubber', 6)
    s.box((1.5, .5, 1), (1.4, .4, .2), 'steel_dark')


@model()
def radio_box(s):
    """A square wooden set: 2, 1 and 2."""
    s.box((1, .6, 1), (1.7, .8, 1.7), 'wood_brown')
    s.drum((1, .2, 1.2), [(0, .5), (.05, .5)], 'leather_dark', 16, AHEAD)
    for x in (.5, 1.5):
        s.drum((x, .2, .4), [(0, .14), (.12, .12)], 'brass_dark', 8, AHEAD)


@model()
def radio_arched(s):
    """A wooden set with a round top: 2, 1 and 2."""
    arch = [(1 + math.cos(a) * .8, 1 + math.sin(a) * .9) for a in (math.pi * i / 12 for i in range(13))]
    s.sheet([[(x, y, z) for x, z in [(1.8, .1)] + arch + [(.2, .1)]] for y in (.2, 1)], .1, 'wood_orange')
    for y in (.24, .96):
        s.box((1, y, .56), (1.6, .06, 1), 'wood_orange')
        s.drum((1, y + .03, 1), [(0, .8), (.06, .8)], 'wood_orange', 20, AHEAD)
    s.drum((1, .2, 1.1), [(0, .44), (.04, .44)], 'leather_dark', 16, AHEAD)
    for x in (.6, 1, 1.4):
        s.drum((x, .2, .35), [(0, .1), (.1, .1)], 'brass_dark', 8, AHEAD)


@model()
def toaster(s):
    """A bright toaster: 1, 1 and 1."""
    s.box((.5, .5, .5), (.9, .6, .7), 'steel', None, .9)
    for y in (.38, .62):
        s.box((.5, y, .86), (.66, .09, .03), 'black')
    s.box((.98, .5, .6), (.1, .2, .1), 'rubber')
    s.box((.5, .5, .08), (.9, .6, .14), 'rubber')


@model()
def instrument_heap(s):
    """A drum, a cymbal, a squeeze-box and broken strings in one heap: 8, 8 and 2."""
    s.drum((4.6, 5.8, 1.2), [(-.9, 1.3), (-.8, 1.4), (.8, 1.4), (.9, 1.3)], 'car_blue', 20, turned(30) @ turned(70, 'X'))
    s.drum((4.6, 5.8, 1.2), [(-.92, 1.25), (-.9, 1.25)], 'cloth_white', 20, turned(30) @ turned(70, 'X'))
    s.drum((3.4, 3.6, .7), [(0, 1.7), (.1, 1), (.3, .3)], 'brass', 20, turned(14, 'X'))
    s.box((5.6, 1.7, .7), (1, 1.7, 1.2), 'paint_red', turned(28))
    s.box((6.9, 2.4, .7), (1, 1.7, 1.2), 'paint_red', turned(28))
    ribs(s, (5.9, 1.9, .7), (6.6, 2.2, .7), 5, (.1, 1.6, 1.1), 'cloth_white', turned(28))
    for x, y, turn in ((2, 1.8, 40), (1.6, 4.6, 110)):
        s.stone((x, y, .3), (1.8, 1.3, .5), 'wood_orange', .05, 2)
        s.box(Vector((x, y, .5)) + turned(turn) @ Vector((1.6, 0, 0)), (2.4, .24, .2), 'wood_dark', turned(turn))
    for _ in range(7):
        x, y = s.chance.uniform(1, 7), s.chance.uniform(1, 7)
        s.rod([(x, y, .4), (x + .6, y + .5, 1.6), (x + 1.2, y + .2, .3)], .025, 'steel', 3)


@model()
def pin_setter(s):
    """The end of a bowling lane: a black box with the rack hanging over its pins: 10, 6 and 4."""
    s.box((5, 5.9, 2), (10, .2, 4), 'black')
    for x in (.1, 9.9):
        s.box((x, 3, 2), (.2, 6, 4), 'black')
    s.box((5, 3, .1), (9.8, 6, .2), 'wood_orange')
    for x in (.4, 1, 9, 9.6):
        s.box((x, .2, 2), (.4, .5, 4), 'wood_orange')
    s.box((5, .1, .7), (8, .16, 1.2), 'cloth_white')
    lettering(s, 'SUPER BOWL', (5, 0, .7), .8, 'cloth_red', .05)
    s.sheet([[(5 + side * wide, y, 3.4) for side in (-1, 0, 1)] for y, wide in ((1.4, .5), (5, 2.6))], .3, 'steel_rusty')
    for row in range(4):
        for at in range(row + 1):
            x, y = 5 + (at - row / 2) * 1.1, 1.8 + row * .9
            s.drum((x, y, .2), [(0, .18), (.5, .3), (1, .18), (1.3, .12), (1.5, .17), (1.7, .06)], 'cloth_white', 10)
            s.drum((x, y, 3.56), [(0, .3), (.02, .3)], 'black', 10)
    s.rod([(5, 3.6, 3.5), (5.6, 4, 4.4)], .12, 'steel_rusty', 6)
    s.points = [Vector((10 - p.x, 6 - p.y, p.z)) for p in s.points]  # it was only ever painted from behind its front


@model()
def cabinet_fallen(s):
    """A carved cabinet on its back, its front broken in: 6, 3 and 3."""
    s.box((3, 1.5, 1.5), (5.4, 2.6, 2), 'wood_red')
    for x in (.4, 5.6):
        s.box((x, 1.5, 1.5), (.3, 3, 2.4), 'wood_red')
    for at in range(5):
        for y in (.7, 1.5, 2.3):
            s.box((1 + at, y, 2.6), (.74, .6, .12), 'wood_dark', turned(s.chance.uniform(-20, 20)))
    for y in (.3, 2.7):
        s.box((3, y, 2.6), (5.6, .24, .24), 'wood_orange')
    for x, y in ((.4, .3), (5.6, .3), (.4, 2.7), (5.6, 2.7)):
        s.rod([(x, y, .5), (x + (x - 3) * .1, y, 0)], .14, 'wood_dark', 5)


@model()
def log_skid(s):
    """Two split logs on cross bars, to drag loads on: 6, 7 and 1."""
    for x in (1.2, 3, 4.8):
        s.rod([(x, 0, .6), (x + .1, 3.5, .7), (x, 7, .6)], [.42, .48, .4], 'wood_red', 8)
    for y in (1.4, 5.4):
        s.box((3, y, .25), (5.2, .5, .4), 'wood_grey')


@model()
def lifting_jack(s):
    """A toothed post on a cross of beams with its long handle: 6, 5 and 7."""
    s.box((2.4, 2.5, .4), (4.8, .8, .8), 'wood')
    s.box((2.4, 2.5, .4), (.8, 4.6, .8), 'wood')
    s.box((2.4, 2.5, 3.4), (.9, .9, 6), 'wood')
    for at in range(12):
        s.box((2.4, 2, 1.2 + at * .4), (.6, .2, .16), 'iron_pale')
    s.sheet([[(2.9, 1.4, .3), (2.9, 3.6, .3)], [(4.6, 1.8, .2), (4.6, 3.2, .2)]], .2, 'steel_rusty')
    s.rod([(4.4, 2.5, .5), (5.2, 2.5, 3), (5.4, 2.5, 5.6)], .12, 'iron_brown', 6)
    s.rod([(5.4, 2.5 + math.sin(a) * .5, 6.2 + math.cos(a) * .6) for a in around(10) + [math.tau]], .1, 'iron_brown', 5, False)


@model()
def hide_pole(s):
    """A post with three arms hung with strips of hide: 5, 5 and 7."""
    s.rod([(2.5, 2.5, 0), (2.5, 2.5, 7)], .13, 'iron_pale', 7)
    s.stone((2.5, 2.5, 7), (.4, .4, .5), 'bone', .1, 1)
    for a in around(3, .5):
        end = on_ring((2.5, 2.5), a, 2.5, 6.4)
        s.rod([(2.5, 2.5, 5.9), end], .12, 'wood_grey', 6)
        for share in (.4, .62, .84):
            spot = Vector((2.5, 2.5, 5.9)).lerp(end, share)
            side = Vector((math.cos(a), math.sin(a), 0)) * .24
            s.sheet([[spot - side, spot + side], [spot - side * 1.2 - Vector((0, 0, .8)), spot + side - Vector((0, 0, .9))], [spot - side * .3 - Vector((0, 0, s.chance.uniform(1.2, 1.9))), spot + side * .4 - Vector((0, 0, 1.5))]], .04, 'hide')
