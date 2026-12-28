"""What stands about in the streets and yards of Fallout Tactics: stalls, a phone box, signs, crates, barriers, tools and play frames."""
import math

from mathutils import Vector

from furniture import drum
from landmarks import around, chain, hanging, lettering, on_ring
from machines import hose
from scenery import model, wheel
from shapes import turned
from wrecks import seat

AHEAD = turned(90, 'X')


@model()
def phone_box(s):
    """A red telephone box without its glass: 4, 4 and 10."""
    red = 'paint_red'
    s.box((2, 2, .15), (4, 4, .3), 'rubble_pale')
    for x in (.3, 3.7):
        for y in (.3, 3.7):
            s.box((x, y, 4.6), (.4, .4, 8.8), red)
    for side, fixed in (('x', .25), ('x', 3.75), ('y', .25), ('y', 3.75)):
        for z in (.7, 2.6, 4.5, 6.4, 8):
            s.box((2, fixed, z) if side == 'x' else (fixed, 2, z), (3.4, .16, .2) if side == 'x' else (.16, 3.4, .2), red)
        s.box((2, fixed, 4.4) if side == 'x' else (fixed, 2, 4.4), (.14, .16, 7.4) if side == 'x' else (.16, .14, 7.4), red)
    s.box((2, 2, 8.7), (4, 4, 1), red)
    s.box((2, 2, 9.5), (4, 4, .7), red, None, .7)
    lettering(s, 'TELEPHONE', (2, -.04, 8.7), .62, 'cloth_white', .06)
    s.box((2, 3.4, 5), (1.4, .4, 2), 'char')
    s.rod([(1.6, 3, 5.4), (1.4, 2.7, 4.2), (1.7, 2.8, 3)], .06, 'rubber', 5)


@model()
def letter_box(s):
    """A round-topped mail box on four feet: 3, 3 and 5."""
    for x in (.6, 2.4):
        for y in (.6, 2.4):
            s.box((x, y, .3), (.4, .4, .6), 'rust')
    s.box((1.5, 1.5, 2.1), (2.6, 2.6, 3), 'paint_pale')
    s.sheet([[(x, 1.5 + math.cos(a) * 1.32, 3.6 + math.sin(a) * 1.3) for a in (math.pi * i / 12 for i in range(13))] for x in (.2, 2.8)], .1, 'paint_pale')
    for x in (.24, 2.76):
        s.drum((x, 1.5, 3.6), [(-.05, 1.25), (.05, 1.25)], 'paint_pale', 20, turned(90, 'Y'))
    s.box((1.5, .25, 3.8), (1.9, .16, .7), 'iron_pale', turned(-22, 'X'))
    s.rod([(.9, .1, 3.7), (2.1, .1, 3.7)], .08, 'iron_pale', 5)
    s.box((1.5, .18, 1.9), (1.4, .06, 1.6), 'iron_pale')


@model()
def thin_sign(s):
    """A bent post with a small bus-stop plate: 2, 1 and 9."""
    s.rod([(.7, .5, 0), (.75, .5, 5), (.7, .5, 9)], .12, 'stone_olive', 6)
    s.box((1.1, .42, 7.8), (1.4, .08, 1.9), 'rust_dark', turned(3, 'Y'))
    s.box((1.1, .36, 8.1), (1, .06, .9), 'stone_olive', turned(3, 'Y'))


@model()
def road_barrier(s):
    """Two rusted crash rails back to back on short posts: 5, 12 and 4."""
    for x in (.6, 4.4):
        for y in (1.2, 10.8):
            s.box((x + (.4 if x < 2 else -.4), y, 1.7), (.6, .6, 3.4), 'rust')
        rail(s, [(x, 0), (x, 12)])


def rail(s, path):
    """A folded crash rail along a line on the ground."""
    fold = ((0, 1.5), (.25, 1.75), (.25, 2.05), (0, 2.25), (0, 2.4), (.25, 2.6), (.25, 2.9), (0, 3.15))
    grid = []
    for at, (x, y) in enumerate(path):
        ahead = Vector((*path[min(at + 1, len(path) - 1)], 0)) - Vector((*path[max(at - 1, 0)], 0))
        out = ahead.normalized().cross(Vector((0, 0, 1)))
        grid.append([Vector((x, y, z)) + out * push for push, z in fold])
    s.sheet(grid, .08, 'wood_brown')
    s.sheet([[p + Vector((0, 0, .01)) for p in row[3:5]] for row in grid], .1, 'rust')


@model()
def road_barrier_end(s):
    """The bend that joins the two rails: 5, 6 and 2, lying as high as the rails do."""
    rail(s, [(.6, 6), (.6, 3)] + [(2.5 - math.cos(a) * 1.9, 3 - math.sin(a) * 2.4) for a in (math.pi * i / 10 for i in range(1, 10))] + [(4.4, 3), (4.4, 6)])
    for x in (1, 4):
        s.box((x, 5, 1.6), (.5, .5, 3.2), 'rust')


@model()
def milk_crate(s):
    """A small wire crate: 2, 2 and 2."""
    for fixed in (.08, 1.92):
        for at in range(6):
            place = .1 + at * .36
            for spot, size in (((place, fixed, 1), (.08, .06, 1.9)), ((fixed, place, 1), (.06, .08, 1.9)), ((1, fixed, place), (1.9, .06, .08)), ((fixed, 1, place), (.06, 1.9, .08))):
                s.box(spot, size, 'rust_dark')
    for at in range(6):
        s.box((.1 + at * .36, 1, .1), (.08, 1.9, .06), 'rust_dark')
        s.box((1, .1 + at * .36, .1), (1.9, .08, .06), 'rust_dark')


@model()
def picnic_table(s):
    """A table with a bench on either side: 8, 6 and 4."""
    for y in (1.7, 2.35, 3, 3.65, 4.3):
        s.box((4, y, 3.7), (7.8, .58, .2), 'wood_red', turned(s.chance.uniform(-.6, .6)))
    for y in (.3, .85, 5.15, 5.7):
        s.box((4, y, 2.1), (7.8, .5, .2), 'wood_red', turned(s.chance.uniform(-.6, .6)))
    for x in (1.4, 6.6):
        for side in (-1, 1):
            s.rod([(x, 3 + side * 1, 3.6), (x, 3 + side * 2, 0)], .14, 'rust', 6)
        s.rod([(x, .4, 1.9), (x, 5.6, 1.9)], .13, 'rust', 6)
        s.box((x, 3, 3.5), (.24, 3.4, .24), 'rust')


@model()
def wooden_pole(s):
    """A squared post: 1, 1 and 14."""
    s.box((.5, .5, 7), (.8, .8, 14), 'wood_grey')
    s.box((.5, .5, 13.9), (.84, .84, .3), 'wood_grey')


@model()
def compressor(s):
    """An air compressor on small wheels: 4, 2 and 3."""
    s.drum((.4, 1, 1.1), [(0, .3), (.1, .55), (.3, .7), (2.7, .7), (2.9, .55), (3, .3)], 'car_blue', 16, turned(90, 'Y'))
    for x in (1, 2.8):
        s.box((x, 1, 1.7), (.4, 1, .4), 'steel_rusty')
    s.box((1.9, 1, 1.9), (2.4, 1.2, .16), 'steel_rusty')
    s.drum((1, 1, 2), [(0, .5), (.8, .5), (.9, .3)], 'iron_pale', 12)
    s.box((2.4, 1, 2.4), (1.3, .9, .9), 'cloth_white', None, .9)
    for y in (.2, 1.8):
        wheel(s, (3.1, y, .45), .45, .24, True, 0)
    s.rod([(.6, 1, 1.6), (.2, 1, 2.2), (.2, 1, 2.8)], .06, 'steel_rusty', 5)


@model(('barrow', 'steel_rusty'), ('barrow_wooden', 'wood'))
def barrow(s, stuff):
    """A wheelbarrow with its wheel to the front: 3, 8 and 3."""
    base = [(.6, 2.4, 1.1), (2.4, 2.4, 1.1), (2.4, 5, 1.1), (.6, 5, 1.1)]
    rim = [(.1, 1.6, 2.5), (2.9, 1.6, 2.5), (2.9, 5.6, 2.7), (.1, 5.6, 2.7)]
    for at in range(4):
        s.sheet([[base[at], base[(at + 1) % 4]], [rim[at], rim[(at + 1) % 4]]], .1, stuff)
    s.sheet([[base[0], base[1]], [base[3], base[2]]], .1, stuff)
    for x in (.7, 2.3):
        s.rod([(1.5 + (x - 1.5) * .3, .7, .8), (x, 2.4, 1), (x, 5, 1.2), (x + (x - 1.5) * .3, 7.8, 2.4)], .12, 'wood_grey', 6)
        s.rod([(x, 5, 1.1), (x, 5.2, 0)], .11, 'wood_grey', 6)
    s.rod([(1.5, .8 + math.cos(a) * .7, .75 + math.sin(a) * .7) for a in around(18) + [math.tau]], .11, 'rust', 6, False)
    for a in around(6):
        s.rod([(1.5, .8, .75), (1.5, .8 + math.cos(a) * .7, .75 + math.sin(a) * .7)], .05, 'rust', 4)
    s.rod([(1.1, .8, .75), (1.9, .8, .75)], .1, 'rust', 6)


@model()
def food_cart(s):
    """A red and white cart with an awning and two wheels: 8, 7 and 8."""
    s.box((4.6, 3.6, 2.2), (4.6, 4, 2.8), 'paint_red')
    s.box((4.6, 3.6, 4.4), (4.6, 4, 1.8), 'cloth_white')
    s.sheet([[(2.3 + c * 4.6 / 4, 3.6 + math.cos(a) * 2, 5.2 + math.sin(a) * 1.7) for c in range(5)] for a in (math.pi * i / 10 for i in range(11))], .12, 'cloth_white')
    for x in (2.4, 6.8):
        s.sheet([[(x, 1.7, 5.2), (x, 5.5, 5.2)], [(x, 2.4, 6.6), (x, 4.8, 6.6)], [(x, 3.4, 6.9), (x, 3.8, 6.9)]], .08, 'cloth_white')
    s.sheet([[(c * 2.6 / 5, 1.4 + r * 4.4, 6.4 + math.sin(c * 1.4) * .12 + c * .1) for c in range(6)] for r in range(2)], .06, 'cloth_white')
    for y in (1.5, 5.7):
        s.rod([(.2, y, 6.3), (2.4, y, 5)], .07, 'steel_rusty', 5)
    for y in (1.2, 6):
        wheel(s, (6, y, 1), 1, .4, True, 0)
    s.rod([(2.2, 1.6, 3.6), (.3, 1.6, 3.4), (.3, 5.6, 3.4), (2.2, 5.6, 3.6)], .1, 'rust_red', 6)
    s.rod([(2.4, 3.6, 1), (1, 3.6, .5), (.6, 3.6, 0)], .14, 'rust', 6)
    for x in (3.6, 5.6):
        s.rod([(x + math.cos(a) * .6, 1.56, 4.5 + math.sin(a) * .6) for a in around(14) + [math.tau]], .07, 'char', 5, False)


# ---- the market ----------------------------------------------------------------------------------------------------

def wares(s, x0, x1, y0, y1, z, count, kinds):
    for _ in range(count):
        size = s.chance.uniform(.35, .8)
        s.stone((s.chance.uniform(x0, x1), s.chance.uniform(y0, y1), z + size * .2), (size * s.chance.uniform(1, 1.8), size, size * .7), s.chance.choice(kinds), .25, 1, foot=z)


def hung(s, spot, long, kinds):
    """Something that hangs from a line on a string."""
    x, y, z = spot
    s.rod([(x, y, z), (x, y, z - .3)], .03, 'rope', 4)
    s.rod([(x, y, z - .3), (x + .06, y, z - long * .5), (x, y, z - long)], [.12, .24, .1], s.chance.choice(kinds), 7)


def pots(s, spots):
    for x, y, z, size, stuff in spots:
        s.drum((x, y, z), [(0, .3 * size), (.3 * size, .55 * size), (.7 * size, .5 * size), (.85 * size, .34 * size), (1 * size, .4 * size), (.8 * size, .28 * size)], stuff, 12)


def lashed_pole(s, start, end, thick=.17):
    start, end = Vector(start), Vector(end)
    s.rod([start, start.lerp(end, .5) + Vector((s.chance.uniform(-.06, .06), s.chance.uniform(-.06, .06), 0)), end], thick, 'wood_red', 6)


@model()
def market_stall(s):
    """A stall under a cloth, with food on its boards and more on strings: 9, 6 and 10."""
    for x in (.4, 8.6):
        for y, high in ((.4, 8.6), (5.6, 9.8)):
            lashed_pole(s, (x, y, 0), (x, y, high))
    for y, z in ((.4, 8.5), (5.6, 9.7)):
        lashed_pole(s, (0, y, z), (9, y, z), .13)
    s.sheet([[(.2 + c * 8.6 / 8, .2 + r * 5.6 / 5, 8.7 + r * .24 - .24 * math.sin(math.pi * c / 8) * math.sin(math.pi * r / 5)) for c in range(9)] for r in range(6)], .06, 'sackcloth')
    for at in range(6):
        s.box((4.5, .8 + at * .8, 3.7), (8.8, .74, .16), 'wood', turned(s.chance.uniform(-1, 1)))
    for y in (.6, 5.2):
        lashed_pole(s, (.4, y, 3.5), (8.6, y, 3.5), .13)
        for x in (.4, 8.6):
            lashed_pole(s, (x, y, 1.4), (4.5, y, 3.4), .1)
    wares(s, .8, 8.2, .9, 4.6, 3.8, 34, ('drum_ochre', 'leather', 'wood_orange', 'flesh', 'cloth_white', 'clay_red'))
    pots(s, ((1.4, 1.2, 3.8, 1.1, 'clay_red'), (3.6, 1, 3.8, .9, 'wood_orange'), (5, 1.3, 3.8, 1, 'clay_red'), (7.6, 4, 3.8, 1.2, 'clay_pale')))
    for at in range(11):
        hung(s, (.9 + at * .72, .5, 8.3), s.chance.uniform(1.2, 2.4), ('leather', 'flesh', 'dry_leaf', 'cloth_brown'))


@model()
def meat_stall(s):
    """A butcher's table with sausages and joints on a rail over it: 9, 5 and 11."""
    for x in (.6, 8.4):
        for y in (.5, 3.4):
            lashed_pole(s, (x, y, 0), (x, y, 4), .28)
        lashed_pole(s, (x, 4.5, 0), (x, 4.5, 10.8), .22)
        lashed_pole(s, (x, 4.5, 8), (x, 1, 4.2), .11)
    lashed_pole(s, (0, 4.5, 10.2), (9, 4.5, 10.2), .16)
    for at in range(5):
        s.box((4.5, .5 + at * .8, 4.1), (8.8, .74, .2), 'wood_red')
    wares(s, .8, 8.2, .6, 3.6, 4.2, 40, ('flesh', 'cloth_red', 'clay_red', 'fat'))
    for x, y in ((2, 1.2), (4.4, 2.4), (7, 1.4)):
        s.drum((x, y, 4.2), [(0, .6), (.2, .85), (.26, .8), (.12, .5)], 'wood_brown', 14)
    for at in range(12):
        hung(s, (.9 + at * .65, 4.5, 10.1), s.chance.uniform(1.4, 2.6), ('flesh', 'cloth_red', 'fat'))
    s.sheet([[(2.4 + c * .9, .3 + math.sin(c) * .08, 1.9 + r * .7) for c in range(6)] for r in range(4)], .05, 'cloth_white')
    lettering(s, 'BEST MEAT', (4.6, .14, 3), .9, 'cloth_red', .05)
    s.drum((2.8, 2, 0), [(0, 1), (.8, 1.4), (.9, 1.3), (.3, .8)], 'wood_brown', 16)
    wares(s, 2.2, 3.4, 1.4, 2.6, .4, 8, ('flesh', 'fat'))


@model()
def hide_stall(s):
    """Hides on a line over a mat with pots and cloth: 13, 6 and 10."""
    for x in (1, 12):
        lashed_pole(s, (x, 4.6, 0), (x, 4.6, 9.8), .2)
        for y in (2.4, 6):
            lashed_pole(s, (x, y, 0), (x, 4.6, 4.6), .13)
    s.rod(hanging((1, 4.6, 9.4), (12, 4.6, 9.4), .3), .06, 'rope', 5)
    for at, (stuff, wide, long) in enumerate((('leather', 1.5, 3.6), ('hide', 1.2, 2.8), ('cloth_yellow', 2.6, 4), ('leather_dark', .9, 3.2), ('cloth_brown', 1, 3.8), ('leaf_olive', .8, 3), ('hide', 2, 2.2))):
        x = 1.6 + at * 1.5
        grid = [[(x + (c / 4 - .5) * wide * (1 - .2 * math.sin(r * 1.9 + at)), 4.6 + math.sin(c * 1.6 + r) * .09, 9.1 - r / 5 * long * (.86 + .14 * math.cos(c * 2.2 + at))) for c in range(5)] for r in range(6)]
        s.sheet(grid, .05, stuff)
    for x, y, wide, deep, stuff in ((3, 2, 5, 3.4, 'clay_red'), (8.6, 2, 5.6, 3.4, 'sackcloth')):
        s.sheet([[(x + (c / 6 - .5) * wide, y + (r / 4 - .5) * deep, .08 + s.chance.uniform(0, .1)) for c in range(7)] for r in range(5)], .06, stuff)
    for at in range(6):
        s.bag((6.4 + at * .8, 1.4 + (at % 3) * .6, .4), 1.8, .8, .6, s.chance.choice(('cloth_yellow', 'cloth_white', 'leather')), turned(s.chance.uniform(0, 90)))
    pots(s, ((8.4, 3.4, .1, 1.6, 'clay_red'), (9.8, 3.6, .1, 1.9, 'wood_orange'), (11, 3, .1, 1.3, 'clay_red'), (9, 2.2, .1, 1, 'clay_pale')))
    s.drum((9.8, 2.2, .1), [(0, .8), (.4, 1.3), (.5, 1.2), (.2, .7)], 'wood_red', 16)


# ---- lights, signs and roofs ---------------------------------------------------------------------------------------

@model()
def bulb_strip(s):
    """A strip of bulbs that runs up a casino wall: 1, 1 and 12."""
    s.box((.5, .8, 6), (.7, .3, 12), 'steel_rusty')
    for at in range(24):
        for x in (.32, .68):
            s.stone((x, .56, .25 + at * .5), (.26, .3, .26), 'lamp_lit' if s.chance.random() < .7 else 'porcelain_grey', 0, 1)


@model()
def workers_billboard(s):
    """A faded board that tells people to work together: 16, 1 and 10."""
    s.box((8, .6, 5), (15.6, .2, 9.6), 'drum_ochre')
    for z in (.2, 9.8):
        s.box((8, .5, z), (16, .4, .4), 'wood_grey')
    for x in (.2, 15.8):
        s.box((x, .5, 5), (.4, .4, 10), 'wood_grey')
    lettering(s, 'MEN WORKING', (8, .46, 8.3), 1.9, 'cloth_white', .05)
    lettering(s, 'TOGETHER!', (8, .46, 1.6), 2.2, 'cloth_white', .05)
    for x, size in ((3.4, 1), (8, 1.16), (12.6, 1)):
        s.box((x, .47, 4.2), (3.4 * size, .06, 2.4 * size), 'char', None)
        s.stone((x, .46, 6 * size ** .3), (1.7 * size, .1, 2 * size), 'cloth_dark', .05, 2)
        s.box((x, .42, 6.9 * size ** .4), (2 * size, .06, .5), 'char')
    for _ in range(26):
        s.box((s.chance.uniform(.6, 15.4), .45, s.chance.uniform(.6, 9.4)), (s.chance.uniform(.2, 1.1), .05, s.chance.uniform(.2, .8)), s.chance.choice(('drum_ochre', 'rust_dark')), turned(s.chance.uniform(0, 90), 'Y'))


@model()
def roof_sign(s):
    """Upright planks held by two chains that are pinned to a roof: 5, 5 and 7."""
    for x, high, wide in ((.5, 5.6, .7), (1.7, 6.8, 1.5), (3.1, 6.4, .9), (4.2, 5.8, .8)):
        s.box((x, 4.4, high / 2), (wide, .4, high), 'wood_grey', turned(s.chance.uniform(-1.5, 1.5), 'Y'))
    s.box((2.4, 4.7, 4.4), (4.4, .3, .6), 'wood_grey')
    for x in (1.4, 3.8):
        chain(s, [(x, 4.1, 5.6), (x + .3, .6, .3)], .13, 'steel_dark')
        s.box((x + .3, .5, .12), (1, .8, .24), 'rust_dark')


@model()
def board_cap(s):
    """A short squared beam over a cell door: 6, 2 and 1."""
    s.box((3, 1, .5), (6, 1.4, .9), 'stone_olive')


@model()
def raised_corner(s):
    """A low table of boards at the corner of a roof, with ribbed iron slanting under it: 6, 6 and 2."""
    for at in range(7):
        s.box((.45 + at * .85, 3, 1.5), (.82, 6, .2), 'wood_red')
    for x in (.4, 5.6):
        for y in (.4, 5.6):
            s.box((x, y, .7), (.7, .7, 1.4), 'wood_red')
    roof_ribs(s, 0)


def roof_ribs(s, lift):
    s.sheet([[(c * 6 / 24, r, lift + 1.3 - (r / 6) ** 1.6 * 1.3 + (.09 if c % 2 else -.09)) for c in range(25)] for r in range(7)][::-1], .06, 'yellow_faded')


@model()
def ribbed_edge(s):
    """The bent ribbed iron at the edge of a roof: 6, 6 and 1."""
    s.sheet([[(c * 6 / 24, 6 - r, 1.3 - (r / 6) ** 1.8 * 1.3 + (.1 if c % 2 else -.1)) for c in range(25)] for r in range(7)], .06, 'yellow_faded')


@model()
def dug_wall(s):
    """Earth and broken stone laid bare beside a stair: 6, 1 and 6."""
    s.box((3, .8, 3), (6, .3, 6), 'soil')
    for x in range(7):
        for z in range(7):
            size = s.chance.uniform(.7, 1.4)
            s.stone((x * .9 + s.chance.uniform(0, .6), .7, z * .86 + s.chance.uniform(0, .5)), (size * 1.2, size * .7, size), s.chance.choice(('soil', 'rock_brown', 'dirt')), .4, 1)


# ---- sport, play and farm ------------------------------------------------------------------------------------------

@model()
def bar_bench(s):
    """A black bench under a bar with weights: 7, 10 and 7."""
    s.box((3.5, 4.4, 2.6), (2, 7, .5), 'rubber')
    for y in (1.6, 7.6):
        s.rod([(3.5, y, 2.4), (3.5, y, .3)], .18, 'char', 6)
    s.rod([(2, 1.2, .2), (5, 1.2, .2)], .2, 'char', 6)
    for x in (1.9, 5.1):
        s.rod([(x, 7.8, 0), (x, 7.8, 6.6)], .17, 'steel_dark', 6)
        s.rod([(x, 7.8, 4.8), (x, 7.4, 5), (x, 7.4, 5.4)], .1, 'steel_dark', 5)
        s.box((x, 8.8, .15), (.5, 2.4, .3), 'steel_dark')
        for z in range(6):
            s.stone((x, 7.6, 2 + z * .75), (.2, .2, .2), 'iron_pale', 0, 1)
    s.rod([(-.4, 7.3, 5.1), (7.4, 7.3, 5.1)], .08, 'iron_pale', 6)
    for x in (.6, 6.2):
        s.drum((x, 7.3, 5.1), [(0, .8), (.24, .8), (.26, .5), (.44, .5)], 'brass_dark', 16, turned(90, 'Y'))
    s.box((.7, 9, 1.5), (1.4, 1.2, .3), 'wood_grey')


@model()
def exercise_cycle(s):
    """A standing cycle with a small screen: 2, 5 and 6."""
    s.box((1, 2.4, 1.6), (.7, 2.4, 2.2), 'steel_rusty', None, .8)
    s.drum((1.4, 2, 1.4), [(-.8, .8), (0, .8)], 'steel_rusty', 16, turned(90, 'Y'))
    for y in (.4, 4.6):
        s.rod([(.1, y, .2), (1.9, y, .2)], .19, 'char', 8)
    s.rod([(1, .4, .3), (1, 4.6, .3)], .15, 'steel_dark', 6)
    s.rod([(1, 3.2, 2.4), (1, 3.7, 3.8)], .13, 'iron_pale', 6)
    s.bag((1, 3.8, 3.9), 1, 1.2, .4, 'rubber', turned(90))
    s.rod([(1, 1.8, 2.6), (1, 1, 5)], .12, 'iron_pale', 6)
    s.rod([(.3, 1.6, 4.9), (.2, .9, 5), (1, .8, 4.9), (1.8, .9, 5), (1.7, 1.6, 4.9)], .1, 'char', 6)
    s.box((1, .8, 5.5), (.9, .2, .8), 'iron_pale', turned(28, 'X'))
    for side, z in ((-1, .9), (1, 1.9)):
        s.rod([(1, 2, 1.4), (1 + side * .5, 2, z)], .07, 'iron_pale', 5)
        s.box((1 + side * .75, 2, z), (.4, .7, .14), 'rubber')


@model(('weight_rack', 8, 3), ('weight_rack_small', 4, 2))
def weight_rack(s, wide, bars):
    """Bars and weights on a stand of thin tube: 8 or 4 wide, 2 to 3 deep and 5 high."""
    for x in (wide * .3, wide * .7):
        s.rod([(x, .3, 0), (x, 1.5, 4.8), (x, 2.7, 0)], .1, 'steel_rusty', 6)
        s.rod([(x, .3, .1), (x, 2.7, .1)], .1, 'steel_rusty', 6)
    for at in range(bars):
        z, y = 1.2 + at * 1.5, .6 + at * .35
        s.rod([(.1, y, z), (wide - .1, y, z)], .06, 'iron_pale', 6)
        for x in (.5, .9, wide - .9, wide - .5):
            s.drum((x, y, z), [(0, .55), (.2, .55)], s.chance.choice(('brass_dark', 'char', 'cord_blue')), 14, turned(90, 'Y'))
    for x in (wide * .36, wide * .5, wide * .64):
        s.stone((x, 1.5, 3.4), (.7, .7, .7), 'brass_dark', 0, 2)
        s.rod([(x, 1.5, 3.4), (x, 1.5, 4.7)], .05, 'steel_rusty', 4)


@model()
def horse_plough(s):
    """A wooden beam with one wheel, two handles and a share: 4, 12 and 3."""
    s.rod([(2, 1.6, 1.6), (2, 6, 1.8), (2, 9, 1.6)], .24, 'wood_grey', 6)
    for x in (1.2, 2.8):
        s.rod([(2, 7.6, 1.2), (x, 10, 2.2), (x + (x - 2) * .5, 11.8, 2.9)], .13, 'wood_grey', 6)
    s.rod([(1.4, 10, 2.2), (2.6, 10, 2.2)], .09, 'wood_grey', 5)
    s.rod([(2, 1.7 + math.cos(a) * 1.5, 1.5 + math.sin(a) * 1.5) for a in around(24) + [math.tau]], .12, 'rust', 6, False)
    for a in around(8):
        s.rod([(2, 1.7, 1.5), (2, 1.7 + math.cos(a) * 1.5, 1.5 + math.sin(a) * 1.5)], .06, 'rust', 4)
    s.box((2, 7, .8), (.14, 1.8, 1.6), 'rust', turned(-24, 'X'))
    s.box((2.2, 6.3, .3), (.9, 1.2, .1), 'rust', turned(24, 'Y'))


@model()
def broken_tool(s):
    """The bent end of a farm tool: 3, 4 and 1."""
    s.rod([(1.4, 3.9, .15), (1.5, 1.6, .3)], .11, 'wood_grey', 6)
    s.rod([(.4, .8, .1), (.8, 1.5, .3), (1.5, 1.7, .35), (2.2, 1.5, .3), (2.7, .8, .1)], .1, 'rust', 6)
    s.rod([(1.5, 1.7, .3), (1.5, .4, .1)], .1, 'rust', 6)


@model()
def wide_rake(s):
    """A wide wooden rake on the ground: 4, 10 and 1."""
    s.rod([(2, 1.6, .5), (2, 9.8, .3)], .14, 'wood_grey', 6)
    s.box((2, .8, .5), (3.8, .3, .3), 'wood_red')
    for at in range(10):
        s.rod([(.3 + at * .38, .8, .4), (.3 + at * .38, .6, 0)], .06, 'wood_grey', 4)
    for side in (-1, 1):
        s.rod([(2, 4, .4), (2 + side * 1.4, .9, .5)], .09, 'wood_grey', 5)


def rung_frame(s, path, rungs):
    """Two bent tubes a stride apart with rungs between them."""
    path = [Vector(p) for p in path]
    for shift in (0, 3.6):
        s.rod([p + Vector((0, shift, 0)) for p in path], .1, 'rust', 6)
    lengths = [(b - a).length for a, b in zip(path, path[1:])]
    for at in range(rungs):
        t = (at + .5) / rungs * sum(lengths)
        for a, b, long in zip(path, path[1:], lengths):
            if t <= long:
                spot = a.lerp(b, t / long)
                s.rod([spot, spot + Vector((0, 1.8, -.06)), spot + Vector((0, 3.6, 0))], .08, 'rust', 5)
                break
            t -= long


@model()
def climbing_frame_top(s):
    """The upper part of a climbing frame: 12, 4 and 2."""
    rung_frame(s, [(.1, .2, 0), (.3, .2, 1.1), (1.2, .2, 1.7), (10.8, .2, 1.7), (11.7, .2, 1.1), (11.9, .2, 0)], 11)


@model()
def climbing_frame_side(s):
    """The ladder at the end of a climbing frame: 1, 4 and 8."""
    rung_frame(s, [(.5, .2, 0), (.5, .2, 8)], 6)


@model()
def manhole(s):
    """A cast lid in the street: 4, 4 and a hand high."""
    s.drum((2, 2, 0), [(0, 1.95), (.14, 1.95), (.16, 1.75), (.12, 1.7), (.12, 1.65), (.18, 1.62)], 'concrete_grey', 28)
    for x in range(-3, 4):
        for y in range(-3, 4):
            if math.hypot(x, y) < 3.4:
                s.box((2 + x * .44, 2 + y * .44, .2), (.28, .28, .06), 'concrete_grey')


@model()
def roadside_heap(s):
    """A wrecked fridge, car seats, a drum and boxes thrown together: 9, 10 and 5."""
    s.box((4.4, 6.4, 1.4), (4.4, 2.8, 2.6), 'drum_ochre', turned(-14))
    s.box((4, 8, 3.4), (4.6, .5, 2.4), 'yellow_faded', turned(-14) @ turned(-30, 'X'))
    s.box((4, 7.7, 3.4), (3.8, .2, 1.8), 'cloth_green', turned(-14) @ turned(-30, 'X'))
    drum(s, (1.4, 8.6, 1.2), 'rust', 'rust_dark', turned(40) @ turned(90, 'Y'))
    for spot, turn in (((2, 2.4, 0), 40), ((6.8, 6.2, 0), -28), ((5, 3, .3), 160)):
        seat(s, spot, 2.4, 'seat_grey', turned(turn))
    for spot, size in (((7, 3.2, .7), (2, 1.8, 1.4)), ((7.4, 5, .6), (1.6, 1.4, 1.2))):
        s.box(spot, size, 'card', turned(s.chance.uniform(-20, 20)))
    s.box((8, 1.2, .2), (2, 1.2, .24), 'cloth_white', turned(16))
    s.rod([(1, 5, .5), (3, 5.2, .4)], .2, 'rust_dark', 6)
    for y in (4.7, 5.8):
        s.drum((1.6, y, .6), [(0, .6), (.2, .6)], 'rubber', 12, AHEAD)
    hose(s, [(4, 1.2, .2), (6, .8, .2), (6.6, 2, .2)], .1, 'rubber')
