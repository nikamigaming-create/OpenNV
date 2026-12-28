"""What stands in the rooms of Fallout Tactics: basins, seats, desks, clocks, beds, screens, pictures and card tables."""
import math

from mathutils import Vector

from furniture import plank_table
from landmarks import around, hanging, on_ring
from machines import hose, ribs, screen
from scenery import model
from shapes import turned
from wrecks import seat

AHEAD = turned(90, 'X')


# ---- washing -------------------------------------------------------------------------------------------------------

def bowl(s, middle, wide, deep, high, stuff='porcelain'):
    """A thick oval basin with its hollow and its tap."""
    middle = Vector(middle)
    share = deep / wide
    half = wide / 2
    s.drum(middle, [(0, half * .4), (high * .5, half * .8), (high * .85, half), (high, half), (high, half * .84), (high * .6, half * .62), (high * .4, half * .2)], stuff, 22, None, share)
    s.drum(middle + Vector((0, 0, high * .41)), [(0, half * .12), (.02, half * .12)], 'black', 8)
    s.rod([middle + Vector((0, deep * .46, high)), middle + Vector((0, deep * .42, high + .4)), middle + Vector((0, deep * .16, high + .4)), middle + Vector((0, deep * .14, high + .2))], .07, 'iron_pale', 6)
    for x in (-.35, .35):
        s.drum(middle + Vector((x, deep * .42, high)), [(0, .08), (.22, .08), (.24, .16), (.3, .16)], 'iron_pale', 8)


@model()
def washbasin(s):
    """A wash basin on a foot: 3, 2 and 4."""
    s.drum((1.5, 1.1, 0), [(0, .55), (.12, .55), (.3, .3), (2, .24), (2.7, .4)], 'porcelain', 14)
    bowl(s, (1.5, 1, 2.6), 2.9, 1.9, .9)
    s.box((1.5, 1.8, 3.6), (2.6, .3, .6), 'porcelain')


@model(('basin_on_pipe', 'porcelain', 'paint_pale'), ('basin_on_pipe_rusty', 'clay_pale', 'rust'))
def basin_on_pipe(s, stuff, pipe):
    """A small basin whose drain bends down to the floor: 2, 2 and 5."""
    bowl(s, (1, 1, 3.5), 1.9, 1.7, .8, stuff)
    hose(s, [(1, 1, 3.7), (1, 1, 2.6), (1.3, 1, 2.3), (1.3, 1, 1.7), (1, 1, 1.4), (.9, 1.2, .6), (.9, 1.2, 0)], .14, pipe)
    s.box((1, 1.8, 4.2), (1.7, .2, .9), stuff)


# ---- seats ---------------------------------------------------------------------------------------------------------

@model(('car_bench_worn', 6, 2, 'seat_grey'), ('car_bench', 7, 2, 'iron_pale'), ('car_bench_long', 11, 3, 'iron_pale'))
def car_bench(s, wide, places, stuff):
    """A bench seat out of a car: 6, 7 or 11 wide, 4 deep and 3 to 4 high."""
    each = wide / places
    for at in range(places):
        seat(s, (each * (at + .5), 1.6, 0), each * .98, stuff)
    s.box((wide / 2, 1.8, .15), (wide * .94, 2.4, .3), 'rust_dark')
    if stuff == 'seat_grey':
        s.box((each * .5, .95, 1.7), (each * .5, .06, 1.2), 'drum_ochre', turned(-10, 'X'))
        s.box((each * .5, .4, .8), (each * .7, .7, .12), 'drum_ochre')


@model()
def plastic_seats(s):
    """Two moulded seats on one bar, as in a bowling alley: 6, 3 and 5."""
    for x in (1.5, 4.5):
        bent = [(.15, 1.95), (.3, 2.1), (.9, 2), (1.7, 2), (2.15, 2.35), (2.4, 3.2), (2.6, 4.2), (2.7, 4.9)]
        grid = [[(x + c * .34, y, z + c * c * .035) for c in range(-3, 4)] for y, z in bent]
        s.sheet(grid, .12, 'paint_pale')
        s.box((x, 1.5, 1), (.6, .6, 1.8), 'rust_dark')
    s.box((3, 1.5, 1.75), (4.6, .5, .3), 'rust_dark')


@model()
def garden_chair(s):
    """A bent steel chair with a plastic seat and arms: 3, 3 and 4."""
    for x in (.4, 2.6):
        s.rod([(x, 2.7, .08), (x, .5, .08), (x, .4, .3), (x, .55, 1.8), (x, 2.3, 1.9), (x, 2.7, 3.9)], .08, 'iron_pale', 7)
        s.rod([(x, 2.5, 2.8), (x, .6, 2.7), (x, .55, 1.9)], .07, 'iron_pale', 6)
        s.box((x, 1.4, 2.85), (.24, 1.5, .12), 'wood')
    s.box((1.5, 1.4, 1.95), (2.2, 1.9, .14), 'cloth_white')
    s.box((1.5, 2.6, 3.4), (2.2, .14, 1), 'cloth_white', turned(-11, 'X'))
    s.rod([(.4, 2.7, .08), (2.6, 2.7, .08)], .08, 'iron_pale', 6)


@model()
def swivel_armchair(s):
    """A high-backed desk chair on five castors: 4, 4 and 6."""
    middle = Vector((2, 1.9, 0))
    for a in around(5, .3):
        s.rod([middle + Vector((0, 0, .6)), on_ring(middle, a, 1.5, .35)], [.18, .12], 'steel_rusty', 6)
        s.stone(on_ring(middle, a, 1.5, .18), (.36, .36, .36), 'rubber', 0, 1)
    s.rod([middle + Vector((0, 0, .5)), middle + Vector((0, 0, 2.1))], .16, 'steel_rusty', 8)
    s.box(middle + Vector((0, -.1, 2.4)), (2.6, 2.6, .6), 'cloth_red', None, .92)
    s.box((2, 3.2, 4.4), (2.5, .5, 3.2), 'cloth_red', turned(-9, 'X'), .84)
    for x in (.55, 3.45):
        s.rod([(x, 2.9, 2.6), (x, 2.8, 3.6), (x, .9, 3.6), (x, .8, 2.5)], .13, 'steel_rusty', 6)
        s.box((x, 1.8, 3.72), (.36, 1.9, .16), 'rubber')


@model()
def command_chair(s):
    """The heavy chair of a vault: 6, 6 and 7."""
    s.drum((3, 3, 0), [(0, 1.3), (.3, 1.3), (.5, .6), (1.6, .5)], 'steel_rusty', 14)
    s.box((3, 2.8, 2), (3.6, 4, .8), 'iron_pale')
    s.box((3, 2.6, 2.5), (3.2, 3.6, .4), 'leather')
    s.box((3, 4.9, 4.5), (3.4, .7, 4.4), 'iron_pale', turned(-10, 'X'))
    s.box((3, 4.5, 4.4), (2.7, .3, 3.8), 'leather', turned(-10, 'X'))
    s.box((3, 5.3, 6.7), (2, .8, .7), 'iron_pale', turned(-10, 'X'))
    for x in (.6, 5.4):
        s.box((x, 2.6, 3.4), (.9, 4.4, .5), 'iron_pale')
        s.box((x, .4, 3.5), (1.1, .8, .7), 'iron_pale')
        s.box((x, 3.6, 2.5), (.5, 1, 1.6), 'steel_rusty')


@model()
def broken_chair(s):
    """A small chair with its back broken: 2, 2 and 3."""
    for x, y, high in ((.3, .3, 1.5), (1.7, .3, 1.5), (.3, 1.7, 3), (1.7, 1.7, 2.3)):
        s.rod([(x, y, 0), (x, y, high)], .09, 'wood_grey', 6)
    s.box((1, 1, 1.5), (1.8, 1.8, .16), 'wood_grey')
    s.rod([(.3, 1.7, 2.9), (.7, 1.75, 3.1), (1.1, 1.75, 2.9)], .1, 'wood_grey', 6)
    for x in (.7, 1.1):
        s.rod([(x, 1.7, 1.5), (x + .05, 1.75, 2.2 + x * .3)], .05, 'wood_grey', 5)
    for y in (.3, 1.7):
        s.rod([(.3, y, .7), (1.7, y, .7)], .05, 'wood_grey', 5)


# ---- desks and shelves ---------------------------------------------------------------------------------------------

def paper(s, x, y, z, count, reach=1):
    for _ in range(count):
        s.box((x + s.chance.uniform(-reach, reach), y + s.chance.uniform(-reach, reach) * .6, z + s.chance.uniform(.01, .05)), (.9, 1.2, .02), 'cloth_white', turned(s.chance.uniform(0, 180)))


@model()
def big_desk(s):
    """A wide desk with a red leather top and drawers on both sides: 12, 8 and 4."""
    s.box((6, 4, 3.7), (11.6, 7.4, .4), 'wood_orange')
    s.box((6, 4, 3.92), (9.8, 5.6, .06), 'leather')
    for x in (1.9, 10.1):
        s.box((x, 4, 1.8), (3, 6.8, 3.4), 'wood_orange')
        s.box((x, 4, .15), (3.5, 7.4, .3), 'wood_orange')
        for z in (.9, 1.8, 2.7):
            s.box((x, 7.44, z), (2.5, .12, .7), 'wood_red')
            s.rod([(x - .3, 7.55, z), (x + .3, 7.55, z)], .06, 'brass', 5)
    s.box((6, .9, 2.4), (6, .3, 2.4), 'wood_orange')
    paper(s, 4.4, 4, 3.96, 4, .9)
    paper(s, 8.6, 4.6, 3.96, 2, .5)
    s.points = [Vector((12 - p.x, 8 - p.y, p.z)) for p in s.points]  # its drawers look along -Y


@model()
def school_desk(s):
    """A slanting desk on iron legs with a shelf beneath: 6, 5 and 4."""
    s.box((3, 2.5, 3.6), (5.8, 4.4, .24), 'wood_grey', turned(5, 'X'))
    s.box((3, 3, 2.9), (4.6, 3, .2), 'wood_grey')
    for x in (.9, 5.1):
        s.rod([(x, 2.6, 3.4), (x, 2.4, 1.6), (x, 2.6, .5)], [.2, .14, .2], 'iron_brown', 6)
        s.rod([(x, .6, .1), (x, 1.6, .4), (x, 2.6, .5), (x, 3.6, .4), (x, 4.5, .1)], .14, 'iron_brown', 6)
        s.rod([(x, .9, 3.3), (x, 1.8, 2.4), (x, 2.4, 1.6)], .1, 'iron_brown', 5)
    s.rod([(.9, 2.6, .6), (5.1, 2.6, .6)], .1, 'iron_brown', 5)


@model()
def trestle_table(s):
    """A few loose boards on two trestles: 8, 4 and 4."""
    for x in (1.3, 6.7):
        for y in (.5, 3.5):
            for side in (-1, 1):
                s.rod([(x, y, 3.5), (x + side * .7, y, 0)], .11, 'wood', 5)
            s.rod([(x - .45, y, 1.3), (x + .45, y, 1.3)], .08, 'wood', 5)
        s.box((x, 2, 3.5), (.3, 3.6, .34), 'wood')
    for y, start, end in ((.4, .2, 7.8), (1.2, 0, 5.6), (2, .4, 8), (2.8, 2.4, 7.8), (3.6, 0, 7.6)):
        s.box(((start + end) / 2, y, 3.78), (end - start, .72, .16), 'wood_orange', turned(s.chance.uniform(-2, 2)))
    s.box((5.4, 2.4, .12), (4, .7, .16), 'wood_orange', turned(28))


@model()
def littered_desk(s):
    """A long table under boxes, a chair and rubbish: 9, 5 and 4."""
    plank_table(s, 8.6, 4, 2.6, 'wood')
    for x, y, z, size in ((2.2, 2, 2.7, (2.2, 1.8, 1.3)), (4.8, 2.4, 2.7, (1.5, 1.4, .8)), (5, .3, 0, (2.2, 1.5, 1.6))):
        s.box((x, y, z + size[2] / 2), size, 'card', turned(s.chance.uniform(-14, 14)))
        s.box((x, y, z + size[2]), (size[0] * 1.03, .26, .03), 'yellow_faded', turned(s.chance.uniform(-14, 14)))
    s.drum((4.4, 2, 3.7), [(-.6, .5), (.6, .5)], 'leather_dark', 12, AHEAD)
    s.stone((5.6, 1.6, 3), (1.5, 1.2, .9), 'leather', .2, 2)
    paper(s, 7, 2.4, 2.62, 4, .8)
    for x, y in ((.1, .4), (1.7, .4), (.1, 1.8), (1.7, 1.8)):
        s.box((x, y, .9), (.16, .16, 1.8), 'wood_grey')
    s.box((.9, 1.1, 1.8), (1.9, 1.7, .16), 'wood_grey')
    s.box((8.4, 1.2, 1), (.14, 3, 2.4), 'yellow_faded', turned(18) @ turned(24, 'Y'))


@model(('bookcase', 'whole'), ('bookcase_broken', 'broken'))
def bookcase(s, state):
    """A case with a plank back, its shelves empty but for a few books: 7, 2 and 8."""
    s.box((3.5, 1.85, 4), (6.8, .2, 8), 'wood')
    for x in (.15, 6.85):
        s.box((x, 1, 4), (.3, 2, 8), 'wood')
    for z in (.2, 2.1, 4, 5.9, 7.85):
        broken = state == 'broken' and z in (4, 5.9)
        s.box((3.5, 1, z), (6.5, 1.7, .22), 'wood', turned(12, 'Y') if broken else None)
        if z < 7 and not broken:
            x = .5
            while x < 5.8:
                if s.chance.random() < .45:
                    high = s.chance.uniform(1, 1.5)
                    s.box((x, 1, z + .12 + high / 2), (.24, 1.1, high), s.chance.choice(('leather', 'leather_dark', 'cloth_red', 'cloth_blue', 'cloth_brown')), turned(s.chance.uniform(-6, 6), 'Y'))
                x += .28


@model()
def fallen_shelves(s):
    """An open case whose shelves have dropped: 7, 2 and 7."""
    s.box((3.5, 1.85, 3.4), (6.6, .16, 6.8), 'wood_orange')
    for x in (.15, 6.85):
        s.box((x, 1, 3.4), (.3, 2, 6.8), 'wood_orange')
    s.box((3.5, 1, .15), (6.6, 1.9, .3), 'wood_orange')
    s.box((3.5, 1, 6.8), (6.9, 2, .24), 'wood_orange', turned(3, 'Y'))
    s.box((2.6, 1, 2), (4.8, 1.5, .2), 'wood_orange', turned(9, 'Y'))
    s.box((5, 1, 4.3), (3.2, 1.5, .2), 'wood_orange', turned(-42, 'Y'))


@model()
def long_case_clock(s):
    """A tall clock with a pendulum behind a door: 3, 2 and 12."""
    dark = 'wood_dark'
    s.box((1.5, 1, .2), (3, 2, .4), dark)
    s.box((1.5, 1, 1.7), (2.5, 1.7, 2.8), dark)
    s.box((1.5, 1, 3.2), (2.8, 1.9, .3), dark)
    s.box((1.5, 1.1, 5.8), (1.8, 1.4, 5), dark)
    s.box((1.5, .34, 5.8), (1.1, .1, 4), 'black')
    s.rod([(1.5, .3, 7.4), (1.5, .3, 4.9)], .04, 'brass', 5)
    s.drum((1.5, .34, 4.8), [(0, .34), (.08, .34)], 'brass', 14, AHEAD)
    s.box((1.5, 1, 8.5), (2.6, 1.8, .3), dark)
    s.box((1.5, 1, 9.9), (2.2, 1.6, 2.6), dark)
    s.drum((1.5, .24, 9.9), [(0, .85), (.1, .85)], 'cloth_white', 20, AHEAD)
    for a, long in ((1.1, .5), (2.4, .7)):
        s.rod([(1.5, .1, 9.9), (1.5 + math.cos(a) * long, .1, 9.9 + math.sin(a) * long)], .04, 'black', 4)
    s.box((1.5, 1, 11.4), (2.8, 2, .3), dark)
    s.box((1.5, 1, 11.7), (1.8, 1.2, .5), dark, None, .4)


@model()
def drinks_cupboard(s):
    """A dresser with a bowed front below and bottles in an arch above: 6, 3 and 8."""
    s.drum((3, 1.9, 0), [(0, 2.9), (.3, 2.9), (.35, 2.7), (3.2, 2.7), (3.3, 2.95), (3.6, 2.95)], 'wood_orange', 24, None, .62)
    s.box((3, 2.2, 1.8), (5.8, 1.4, 3.6), 'wood_orange')
    for x in (.6, 5.4):
        s.box((x, 2, 5.5), (1.2, 1.8, 4), 'wood_orange')
        s.box((x, 1.06, 5.5), (.8, .1, 3), 'wood_red')
    s.box((3, 2.8, 5.5), (5, .3, 4), 'wood_red')
    s.box((3, 2, 7.5), (6, 1.9, .8), 'wood_orange', None, .92)
    for z in (4.7, 6):
        s.box((3, 2.1, z), (3.8, 1.3, .12), 'wood_orange')
        for x in (1.8, 2.4, 3, 3.6, 4.2):
            if s.chance.random() < .75:
                s.drum((x, 2, z), [(0, .2), (.55, .2), (.75, .08), (1, .08)], s.chance.choice(('cloth_green', 'leather_dark', 'iron_pale', 'copper_worn')), 9)
    for z in (1, 2, 2.9):
        s.rod([(2.7, .1, z), (3.3, .1, z)], .07, 'brass', 5)


# ---- beds ----------------------------------------------------------------------------------------------------------

def mattress(s, x0, x1, y0, y1, z, stuff, high=.8):
    grid = [[(x0 + (x1 - x0) * c / 10, y0 + (y1 - y0) * r / 6, z + high * (1 - (abs(c / 5 - 1) ** 8 + abs(r / 3 - 1) ** 8) / 2) + s.chance.uniform(-.05, .05)) for c in range(11)] for r in range(7)]
    s.sheet(grid, .1, stuff)
    s.box(((x0 + x1) / 2, (y0 + y1) / 2, z + high * .3), (x1 - x0, y1 - y0, high * .6), stuff)


@model()
def plank_bed(s):
    """A plain bed with a high board at its head: 10, 5 and 3."""
    for y in (.2, 4.8):
        s.box((5, y, .9), (9.8, .4, 1.2), 'wood')
    s.box((.2, 2.5, .8), (.4, 5, 1.6), 'wood')
    s.box((9.8, 2.5, 1.4), (.4, 5, 2.8), 'wood')
    mattress(s, .5, 9.5, .5, 4.5, .7, 'cloth_white')
    s.box((8.3, 2.5, 1.7), (1.8, 3, .5), 'cloth_white', turned(4), .85)


@model()
def vault_bed(s):
    """A double bed in a steel tray: 9, 11 and 2."""
    s.box((4.5, 5.5, .8), (9, 11, 1.6), 'iron_pale')
    s.box((4.5, 5.5, 1.62), (8.6, 10.6, .1), 'steel_dark')
    s.box((4.5, 4, 1.75), (8.2, 7.4, .3), 'cloth_brown', None, .98)
    s.box((4.5, 9, 1.75), (8.2, 2.8, .26), 'cloth_yellow', None, .98)
    for x in (2.4, 6.6):
        s.box((x, 9.4, 2), (3, 1.6, .5), 'cloth_yellow', turned(s.chance.uniform(-4, 4)), .8)


@model()
def vault_couch(s):
    """A narrow padded couch in dark wood: 9, 2 and 4."""
    s.box((4.5, 1, 1.6), (8.8, 1.7, 3), 'wood_dark')
    s.box((4.5, 1, .1), (9, 2, .2), 'iron_pale')
    s.rod([(.3, 1, 3.2), (.6, 1, 3.3), (8.4, 1, 3.3), (8.7, 1, 3.2)], [.7, .95, .95, .7], 'cloth_white', 14, True, .6)


@model()
def child_bunk(s):
    """A child's bed on a green box with doors and a ladder: 8, 4 and 5."""
    s.box((4, 2, 2.2), (7.8, 3.8, 4.4), 'paint_green')
    s.box((1.6, .08, 2), (2.2, .1, 3), 'black')
    for x in (3.4, 4.8):
        s.box((x, .06, 2), (1.3, .14, 3), 'wood', turned(-7 if x < 4 else 0))
    mattress(s, .1, 7.9, .1, 3.9, 4.3, 'cloth_white', .5)
    for x, y, stuff in ((2, 2, 'cloth_blue'), (4.6, 1.6, 'wood_grey'), (5.4, 2.8, 'leather')):
        s.stone((x, y, 4.9), (1, .7, .3), stuff, .2, 2)
    for x in (6.2, 7.4):
        s.rod([(x, -.2, 0), (x, 0, 4.8)], .09, 'wood_grey', 5)
    for z in (.7, 1.6, 2.5, 3.4, 4.2):
        s.rod([(6.2, -.15, z), (7.4, -.15, z)], .07, 'wood_grey', 5)


# ---- on walls ------------------------------------------------------------------------------------------------------

def frame(s, wide, high, stuff, inner):
    """A picture frame that hangs on a wall, looking along -Y."""
    s.box((wide / 2, .6, high / 2), (wide * .9, .1, high * .9), inner)
    for x in (.25, wide - .25):
        s.box((x, .5, high / 2), (.5, .4, high), stuff)
    for z in (.25, high - .25):
        s.box((wide / 2, .5, z), (wide, .4, .5), stuff)


def stripes(s, x0, x1, z0, z1, y, wave=0.0):
    """The old flag: thirteen stripes and a dark field, more or less in folds."""
    def at(u, v):
        return Vector((x0 + (x1 - x0) * u, y + math.sin(u * 9 + v) * wave, z0 + (z1 - z0) * v + math.sin(u * 7) * wave * .5))
    for row in range(13):
        s.sheet([[at(c / 10, (row + r) / 13) for c in range(11)] for r in range(2)], .03, 'cloth_red' if row % 2 == 0 else 'cloth_white')
    s.sheet([[at(c / 10, .46 + r * .54) - Vector((0, .05, 0)) for c in range(5)] for r in range(2)], .03, 'cord_blue')
    for row in range(5):
        for column in range(6):
            s.stone(at(.03 + column * .065, .52 + row * .1) - Vector((0, .09, 0)), (.1, .03, .1), 'paint_white', 0, 1)


@model()
def flag_framed(s):
    """A torn flag behind glass: 8, 1 and 6."""
    frame(s, 8, 6, 'wood_orange', 'cloth_white')
    stripes(s, 1.4, 6.6, 1.6, 4.4, .5, .05)


@model()
def flag_hung(s):
    """A flag nailed to a wall: 7, 1 and 4."""
    stripes(s, .1, 6.9, .1, 3.9, .6, .16)


@model()
def flag_on_stand(s):
    """A furled flag on a pole with a round foot: 2, 2 and 9."""
    s.drum((1, 1, 0), [(0, .9), (.2, .9), (.4, .5), (.6, .2)], 'wood_red', 16)
    s.rod([(1, 1, .4), (1, 1, 8.5)], .1, 'wood_orange', 7)
    s.drum((1, 1, 8.5), [(0, .1), (.15, .26), (.4, .2), (.5, .05)], 'brass', 9)
    for at in range(9):
        a = at * .7
        path = [(1 + math.cos(a + z * .3) * (.18 + .3 * z), 1 + math.sin(a + z * .3) * (.18 + .3 * z), 8.1 - z * 4.4) for z in (0, .25, .5, .75, 1)]
        s.rod(path, [.08, .16, .2, .2, .16], ('cloth_red', 'cloth_white', 'cloth_red', 'cloth_white', 'cloth_red', 'cloth_white', 'cloth_red', 'cord_blue', 'cord_blue')[at], 6)
    s.rod(hanging((1.2, .8, 8), (1.3, .7, 3.6), .2), .05, 'cloth_yellow', 5)


@model()
def wall_map(s):
    """A framed map of a coast: 6, 1 and 8."""
    frame(s, 6, 8, 'wood_red', 'cloth_white')
    s.sheet([[(.6 + c * (.6 + .16 * math.sin(r * 1.7)), .5, .6 + r * .97) for c in range(3)] for r in range(8)], .02, 'cloth_blue')
    for _ in range(26):
        x, z = s.chance.uniform(2.2, 5.2), s.chance.uniform(.8, 7)
        s.rod([(x, .5, z), (x + s.chance.uniform(-1, 1) * .5, .5, z + s.chance.uniform(.2, .9)), (x + s.chance.uniform(-1, 1) * .5, .5, z + 1)], .03, s.chance.choice(('cloth_green', 'leather', 'dry_leaf')), 4)


@model()
def eagle_picture(s):
    """A painting of an eagle over a plain: 8, 1 and 6."""
    frame(s, 8, 6, 'wood_red', 'dry_leaf')
    s.box((4, .52, 4.2), (6.8, .06, 2.4), 'paint_pale')
    eagle(s, (4.2, .46, 3), .42, 'leather_dark', 'cloth_white')


def eagle(s, middle, size, stuff, head):
    middle = Vector(middle)
    for side in (-1, 1):
        crest = [(.3, 1), (1.4, 2.1), (2.6, 2.5), (3.8, 2.2), (4.9, 1.2)]
        s.sheet([[middle + Vector((side * x, 0, z)) * size for x, z in crest], [middle + Vector((side * x * .9, .06, z - drop)) * size for (x, z), drop in zip(crest, (1.6, 1.9, 1.7, 1.4, .7))]], .08 * size, stuff)
        for at in range(7):
            x, z = 1 + at * .58, .7 + math.sin(at * .5) * .5
            s.rod([middle + Vector((side * x, 0, z)) * size, middle + Vector((side * (x + .5), 0, z - 1.8 + at * .16)) * size], [.3 * size, .12 * size], stuff, 5, True, .4)
    s.stone(middle, Vector((1.5, .5, 3)) * size, stuff, .05, 2)
    for at in range(5):
        s.rod([middle - Vector((0, 0, size)), middle + Vector(((at - 2) * .5, 0, -3)) * size], [.3 * size, .16 * size], stuff, 5, True, .4)
    s.stone(middle + Vector((-.2, 0, 1.9)) * size, Vector((1, .5, 1)) * size, head, .05, 2)
    s.rod([middle + Vector((-.6, 0, 1.9)) * size, middle + Vector((-1.2, 0, 1.6)) * size], [.2 * size, .05 * size], 'brass', 5)


@model()
def state_seal(s):
    """A round blue seal with an eagle: 7, 1 and 7."""
    s.drum((3.5, .9, 3.5), [(0, 3.4), (.3, 3.4)], 'cord_blue', 32, AHEAD)
    s.rod([(3.5 + math.cos(a) * 3.35, .55, 3.5 + math.sin(a) * 3.35) for a in around(32) + [math.tau]], .16, 'cloth_white', 6, False)
    for a in around(26):
        if abs(math.sin(a)) > .2:
            s.box((3.5 + math.cos(a) * 2.8, .56, 3.5 + math.sin(a) * 2.8), (.3, .06, .4), 'cloth_white', turned(90 - math.degrees(a), 'Y'))
    eagle(s, (3.5, .5, 3.4), .52, 'cloth_white', 'cloth_white')


# ---- play ----------------------------------------------------------------------------------------------------------

def cards(s, middle, reach, high, count):
    for a in around(count):
        spot = on_ring(middle, a, reach, high)
        for at in range(2):
            s.box(spot + Vector((at * .2, at * .1, .01 + at * .01)), (.36, .5, .02), 'cloth_white', turned(math.degrees(a) + at * 14 + 90))
        for at in range(3):
            s.drum(on_ring(middle, a + .35, reach * .86, high) + Vector((at * .24, 0, 0)), [(0, .13), (.06 + at * .06, .13)], ('cloth_red', 'cord_blue', 'char')[at], 8)


@model()
def poker_table(s):
    """A round table of green felt with four stools: 9, 9 and 5."""
    s.drum((4.5, 4.5, 4), [(0, 2.6), (.4, 3.4), (.7, 3.5), (.8, 3.3), (.75, 3)], 'wood_orange', 30)
    s.drum((4.5, 4.5, 4.72), [(0, 3), (.05, 3)], 'felt', 30)
    s.drum((4.5, 4.5, 0), [(0, 1.7), (.2, 1.6), (.4, .6), (2, .4), (3.4, .5), (4, 1.3)], 'wood', 16)
    cards(s, (4.5, 4.5), 2.2, 4.77, 5)
    for a in around(4, .8):
        foot = on_ring((4.5, 4.5), a, 3.9)
        s.drum(foot + Vector((0, 0, 2.8)), [(0, .7), (.3, .75), (.4, .65)], 'leather', 14)
        for b in around(4):
            s.rod([foot + on_ring((0, 0), b, .45, 2.8), foot + on_ring((0, 0), b, .75, 0)], .07, 'wood_dark', 5)
        s.rod([foot + on_ring((0, 0), b, .62, 1.1) for b in around(12) + [math.tau]], .05, 'brass_dark', 4, False)


@model()
def blackjack_table(s):
    """Half a round table of green felt with a rack of chips: 8, 5 and 5."""
    def half(radius, z):
        return [(4 + math.cos(a) * radius, 4.6 - math.sin(a) * radius * 1.12, z) for a in (math.pi * i / 16 for i in range(17))]
    for high, stuff, radius in ((4.3, 'wood_orange', 3.95), (4.62, 'felt', 3.5)):
        rim = half(radius, high)
        s.sheet([rim, [(p[0], 4.6, high) for p in rim]], .34 if stuff != 'felt' else .06, stuff)
    s.rod(half(3.85, 4.6), .24, 'leather', 8)
    s.box((4, 4.3, 4.7), (2.4, .7, .24), 'wood_dark')
    for at in range(8):
        s.rod([(3 + at * .28, 4.05, 4.86), (3 + at * .28, 4.55, 4.86)], .12, ('cloth_red', 'cloth_white', 'cord_blue', 'felt')[at % 4], 8)
    for at in range(5):
        a = math.pi * (at + .5) / 5
        s.box((4 + math.cos(a) * 2.5, 4.6 - math.sin(a) * 2.7, 4.68), (.36, .5, .02), 'cloth_white', turned(90 - math.degrees(a)))
    for x in (2.2, 5.8):
        s.box((x, 3.2, 2.2), (.6, 1.4, 4.2), 'wood')
        s.box((x, 3.2, .2), (.8, 2.8, .4), 'wood')
    s.box((4, 3.2, 1.4), (3.4, .4, .5), 'wood')


# ---- the vault and the bunkers -------------------------------------------------------------------------------------

@model()
def wall_console(s):
    """A pale pillar with switches, a hood above and a sloping desk below: 6, 4 and 12."""
    pale = 'paint_pale'
    s.box((3, 3.4, 6), (4.4, 1.2, 11.6), pale)
    s.box((3, 2.2, 11.2), (6, 3.6, 1.4), pale)
    s.box((3, 2.3, .5), (4.6, 3.2, 1), pale)
    s.box((3, 1.9, 1.8), (4.4, 2.4, 1), pale, turned(38, 'X'))
    s.box((3, 1.3, 1.9), (3.2, 1.6, .16), 'porcelain_grey', turned(38, 'X'))
    s.box((3, 2.74, 6.4), (2.8, .14, 4), 'concrete_grey')
    for z in range(6):
        for x in range(4):
            if s.chance.random() < .7:
                s.box((2 + x * .66, 2.64, 4.8 + z * .62), (.34, .14, .3), s.chance.choice(('steel_dark', 'porcelain_grey', 'char')))
    for x in (.9, 5.1):
        s.box((x, 2.9, 6), (.3, .5, 9), 'porcelain_grey')


@model()
def ceiling_screens(s):
    """Three heavy monitors on short arms along a wall: 10, 4 and 3."""
    s.box((5, 3.7, 1.8), (9.8, .5, 1.2), 'iron_pale')
    for x, turn in ((1.6, 16), (5, 0), (8.4, -16)):
        s.rod([(x, 3.6, 2.2), (x, 2.6, 2.6)], .24, 'steel_rusty', 7)
        s.box((x, 1.9, 1.4), (2.5, 2, 2), 'iron_pale', turned(turn) @ turned(12, 'X'), .92)
        s.box(Vector((x, 1.9, 1.4)) + turned(turn) @ turned(12, 'X') @ Vector((0, -1.02, 0)), (1.9, .08, 1.4), 'black', turned(turn) @ turned(12, 'X'))
        s.box((x, 2.4, 2.5), (.5, 1.6, .24), 'steel_rusty', turned(turn + 24))


@model()
def wall_screens(s):
    """Four dark screens in a rack with speakers above: 7, 2 and 8."""
    s.box((3.5, 1.7, 3.2), (6.4, .5, 6), 'iron_pale')
    s.box((3.5, 1.2, .2), (7, 1.6, .4), 'paint_pale')
    for x in (1.9, 5.1):
        for z in (1.8, 4.4):
            s.box((x, 1.2, z), (2.9, 1, 2.4), 'iron_pale', turned(6, 'X'))
            s.box((x, .66, z), (2.2, .08, 1.8), 'black', turned(6, 'X'))
        s.box((x, 1.3, 6.8), (2.2, 1.2, 1.4), 'steel_rusty', turned(18, 'X'))
        ribs(s, (x, .7, 6.4), (x, .7, 7.2), 5, (1.8, .14, .08), 'iron_pale', turned(18, 'X'))
    s.rod([(3.5, 1.2, 5.6), (3.4, .8, 7), (3.8, .7, 7.9)], .2, 'paint_pale', 7)


@model()
def air_duct(s):
    """A round grille in a wall: 4, 1 and 4."""
    s.drum((2, .95, 2), [(0, 1.95), (.5, 1.9), (.7, 1.7), (.7, 1.4), (.3, 1.4)], 'porcelain_grey', 26, AHEAD)
    s.drum((2, .72, 2), [(0, 1.45), (.02, 1.45)], 'black', 24, AHEAD)
    for at in range(7):
        z = -1.2 + at * .4
        s.box((2, .5, 2 + z), (2 * math.sqrt(max(.1, 1.45 ** 2 - z * z)), .3, .06), 'porcelain_grey', turned(34, 'X'))
    for a in around(4, .8):
        s.drum((2 + math.cos(a) * 1.75, .3, 2 + math.sin(a) * 1.75), [(0, .14), (.1, .1)], 'iron_pale', 6, AHEAD)


@model()
def hanging_computer(s):
    """A slanted blue screen and a row of red lamps on three pipes: 6, 2 and 10."""
    for x in (2.2, 3, 3.8):
        s.rod([(x, 1.7, 0), (x, 1.7, 6)], .2, 'paint_pale', 8)
    s.box((3, 1.1, 7.3), (5.6, 1.6, 4.2), 'hull', turned(8, 'X'), .94)
    s.box((3, .22, 7.2), (4.6, .1, 3.2), 'black', turned(8, 'X'))
    s.box((3, .17, 7.2), (4.2, .08, 2.8), 'screen_blue', turned(8, 'X'))
    for at in range(3):
        s.box((1.6 + at * 1.4, 1.2, 9.5), (.8, 1, .24), 'paint_pale')
    s.box((3, 1, 3.2), (5.6, 1.2, 1.3), 'hull', turned(24, 'X'))
    s.box((3, .44, 3.3), (4.8, .1, .8), 'black', turned(24, 'X'))
    for at in range(9):
        s.box((1 + at * .5, .38, 3.32), (.22, .08, .34), 'lamp_red' if at % 3 else 'char', turned(24, 'X'))


@model()
def wall_speaker(s):
    """A loudspeaker that narrows downwards: 4, 2 and 3."""
    s.box((2, 1.1, 1.6), (2.4, 1.6, 2.6), 'steel_rusty', None, 1.5)
    s.box((2, .24, 1.6), (1.8, .1, 1.8), 'black', turned(-9, 'X'), 1.4)
    ribs(s, (2, .2, .9), (2, .1, 2.3), 6, (2.2, .1, .07), 'iron_pale')
    for x in (.7, 3.3):
        s.rod([(x + .2, .2, .5), (x, .1, 2.7)], .1, 'iron_pale', 5)


@model(('great_screen',))
def great_screen(s):
    """A dark screen as wide as a wall in a rounded frame: 12, 1 and 10."""
    s.box((6, .6, 5.1), (11.2, .3, 9.2), 'char')
    corners = [(.7, .4), (.3, 1), (.3, 9.2), (.8, 9.8), (11.2, 9.8), (11.7, 9.2), (11.7, 1), (11.3, .4), (.7, .4)]
    s.rod([(x, .5, z) for x, z in corners], .3, 'steel_dark', 8, False)
    s.box((6, .25, .8), (5.4, .5, .7), 'steel_rusty')
    ribs(s, (4.4, 0, .8), (7.6, 0, .8), 8, (.24, .14, .3), 'iron_pale')
    s.box((6, .4, 9.6), (1, .4, .4), 'rust_dark')


@model()
def hall_guard(s):
    """A machine that watches a hall: a green screen on a sprung neck over a grille: 6, 6 and 9."""
    s.box((3, 3, .2), (5.8, 5.8, .4), 'steel_rusty')
    for at in range(7):
        s.box((.6 + at * .8, 3, .42), (.1, 5.6, .08), 'char')
        s.box((3, .6 + at * .8, .42), (5.6, .1, .08), 'char')
    s.drum((3, 3.2, .4), [(0, 1.2), (.8, 1), (1, .6)], 'iron_pale', 14)
    for at in range(9):
        s.drum((3, 3.2, 1.4 + at * .44), [(0, .62), (.24, .62), (.26, .44), (.42, .44)], 'steel_rusty', 12)
    s.box((3, 3, 5.8), (1.4, 1.6, 1), 'iron_pale')
    screen(s, (3, 2.3, 7.4), 2.8, 2.4, turned(-12, 'X'), 'screen_green')
    s.box((3, 2.9, 7.4), (2.4, 1, 2), 'iron_pale', turned(-12, 'X'))
    s.box((1.2, 2, 1.2), (1, 1, 1.6), 'cord_blue', turned(16))
    s.box((4.8, 2, 1.1), (1.1, 1.3, 1.4), 'iron_pale', turned(-20), .7)
    for x, y in ((.4, .4), (5.6, .4), (.4, 5.6), (5.6, 5.6)):
        s.rod([(x, y, .4), (x, y, 5)], [.09, .04], 'iron_pale', 5)
        s.stone((x, y, .5), (.4, .4, .4), 'iron_pale', 0, 1)
    for side in (-1, 1):
        s.rod(hanging((3 + side * .7, 3, 6), (3 + side * 1.4, 2.6, 1.6), .4), .05, 'cloth_white', 4)


@model()
def fuel_pump(s):
    """A squat pump on four feet with its nozzle on a hose: 7, 4 and 9."""
    for x in (2.6, 6.2):
        for y in (.7, 3.3):
            s.rod([(4.4, 2, 1.6), (x, y, .9), (x + (.4 if x > 4 else -.4), y, 0)], [.5, .34, .24], 'iron_pale', 7)
    s.stone((4.4, 2, 1.4), (3, 2.8, 2), 'steel', 0, 3)
    s.box((4.4, 2, 4), (2.8, 2.4, 4), 'paint_tan', None, .92)
    for x, z in ((3.6, 3), (5, 3.8), (4.2, 5)):
        s.box((x, .76, z), (1, .2, 1), 'wood_brown')
    s.box((4.4, 2, 7.4), (3.8, 3.4, 2.4), 'iron_pale', None, .86)
    for x in (3.4, 5.2):
        s.drum((x, 2, 8.6), [(0, .4), (.24, .4)], 'copper_worn', 10)
    s.box((4.6, .4, 7), (1.6, .5, .6), 'wood_brown')
    hose(s, [(2.6, 2, 7.8), (1.4, 2, 7.4), (1.2, 2, 6), (.6, 2, 4.8)], .2, 'hull')
    s.rod([(.6, 2, 5.4), (.4, 2, 4), (.6, 2, 2)], .3, 'brass_dark', 8)
    for z in (2.6, 3.3, 4):
        s.stone((.28, 1.7, z), (.2, .2, .2), 'lamp_lit', 0, 1)


@model()
def garage_servant(s):
    """A thin machine that hands out tools: 3, 3 and 11."""
    for x in (.6, 2.4):
        s.box((x, 1.5, .5), (.6, 2.6, 1), 'iron_brown')
        s.drum((x - .3, .6, .5), [(0, .5), (.6, .5)], 'steel_rusty', 10, turned(90, 'Y'))
    s.drum((1.5, 1.5, .8), [(0, .7), (.6, .9), (1.4, .8), (1.8, .5), (2.2, .5)], 'steel_rusty', 14)
    s.box((1.5, 1.5, 3.4), (1.6, 1.4, 1), 'iron_pale')
    s.box((1.5, .3, 3.9), (1.8, 1.2, .2), 'steel_rusty')
    s.box((1.5, 1.6, 6), (2.2, 1.9, 3.8), 'paint_tan', None, .86)
    for z in (5, 6.6):
        s.box((2.1, .72, z), (.4, .1, .6), 'lamp_red')
    s.box((.9, .74, 5.8), (.8, .1, 1.8), 'char')
    s.rod([(1.5, 1.6, 7.8), (1.5, 1.6, 9.4)], .24, 'steel_rusty', 8)
    for side in (-1, 1):
        hose(s, [(1.5 + side * .3, 1.6, 8), (1.5 + side * 1.1, 1.4, 8.6), (1.5 + side * .9, 1.3, 9.6), (1.5, 1.4, 9.8)], .11, 'iron_pale')
        s.rod([(1.5, 1.5, 9.6), (1.5 + side * 1.2, 1.4, 10.6)], .1, 'iron_pale', 5)
    s.box((1.5, 1.4, 10.7), (2.8, .5, .5), 'brass_dark')


@model()
def surgeon_machine(s):
    """A yellow-green medical robot with thin arms: 4, 4 and 10."""
    green = 'leaf_olive'
    for a in around(4, .7):
        s.rod([(2, 2, 2), on_ring((2, 2), a, 1.2, 1.2), on_ring((2, 2), a, 1.8, 0)], [.24, .18, .08], green, 6)
    s.drum((2, 2, 1.8), [(0, .5), (.4, 1.1), (1.6, 1.2), (2, .8)], 'steel_dark', 14)
    s.box((2, 2, 4.6), (2, 1.6, 1.8), green, None, .8)
    s.rod([(2, 2, 5.4), (2, 2.2, 6.6), (2, 1.8, 7.6)], .34, 'steel_dark', 8)
    s.box((2, 1.8, 7.2), (2.2, 1.5, 1.6), green, turned(8, 'X'), .82)
    s.stone((2, 1.5, 8.7), (1.3, 1.5, 1.3), green, .06, 2)
    s.box((2, .8, 8.7), (.9, .2, .3), 'lamp_red')
    for side in (-1, 1):
        s.rod([(2 + side, 1.8, 7.6), (2 + side * 1.7, 1.4, 6), (2 + side * 1.3, .4, 4.6), (2 + side * 1.2, .1, 3.6)], [.24, .2, .15, .05], green, 7)
        s.rod([(2 + side * .8, 1.9, 8.2), (2 + side * 1.8, 1.7, 9.2), (2 + side * 1.4, .6, 9.8)], [.16, .13, .05], 'steel_dark', 6)
        s.stone((2 + side * 1.7, 1.4, 6), (.5, .5, .5), 'steel_dark', 0, 1)
        s.stone((2 + side * 1.3, .4, 4.6), (.4, .4, .4), 'lamp_red', 0, 1)
    ribs(s, (1.3, 1.1, 4.4), (2.7, 1.1, 4.4), 4, (.16, .2, 1), 'steel_dark')


@model()
def tiled_spa(s):
    """A sunken bath in a tiled edge with a bench and a hand rail: 8, 12 and 2."""
    s.box((4, 6, .2), (8, 12, .4), 'paint_pale')
    for x in range(8):
        for y in range(12):
            if x in (0, 7) or y in (0, 11):
                s.box((x + .5, y + .5, .42), (.92, .92, .06), 'porcelain' if (x + y) % 2 else 'cloth_blue')
    s.box((4, 4, .44), (5.6, 5.6, .1), 'clay_pale')
    s.box((4, 4, .5), (4, 4, .06), 'blue_steel')
    for x, y, wide, deep in ((4, 1.6, 5.4, .8), (4, 6.4, 5.4, .8), (1.7, 4, .8, 5.6), (6.3, 4, .8, 5.6)):
        s.box((x, y, .7), (wide, deep, .5), 'clay_pale')
    s.box((4, 8.6, .9), (5.8, 2.4, 1), 'clay_pale', None, .94)
    s.box((4, 10.6, 1.1), (6.2, .9, 1.4), 'clay_pale')
    for x in (1.8, 2.6, 5.6):
        s.drum((x, 10.6, 1.8), [(0, .2), (.4, .2), (.6, .08)], 'cord_blue', 8)
    s.rod([(7.4, 11, .4), (7.4, 11, 2), (7.4, 1.4, 2), (6.6, .7, 2), (5.4, .7, 2), (5.4, .7, .4)], .14, 'porcelain', 7)
    for y in (7.6, 4.4):
        s.rod([(7.4, y, .4), (7.4, y, 2)], .11, 'porcelain', 6)


@model()
def test_bench_wreck(s):
    """A torn-out computer housing with its reels hanging off: 10, 6 and 6."""
    s.box((6, 3.2, 1.9), (5, 4.4, 3.8), 'barrel_brown', turned(4))
    s.box((6, 3, 4), (4.8, 3.6, 1.4), 'barrel_brown', turned(4) @ turned(24, 'X'), .9)
    s.box((6, 1.1, 2), (3.4, .3, 2.4), 'char', turned(4))
    ribs(s, (4.6, .95, 1.2), (7.4, 1.1, 1.2), 7, (.16, .2, 1.6), 'steel_rusty')
    for x, y, z, stuff in ((2.4, 2, 2.6, 'rust_red'), (1.4, 3.4, 1.4, 'steel_rusty'), (8.8, 2, 1.6, 'steel_rusty')):
        s.drum((x, y, z), [(0, 1.3), (.24, 1.3), (.26, .5), (.8, .5), (.82, 1.3), (1, 1.3)], stuff, 18, turned(s.chance.uniform(50, 110), 'X'))
    s.box((3, 2.6, .5), (3.4, 3, .2), 'barrel_brown', turned(-12) @ turned(9, 'Y'))
    hose(s, [(8.4, 3, 2.4), (9.4, 2, 1), (9.6, 1, .2), (8.4, .6, .2)], .2, 'rubber')
    s.rod([(6, 4, 4.4), (6.2, 4, 5.6)], .3, 'steel_rusty', 8)
    s.box((6.2, 4, 5.7), (1.1, .5, .6), 'steel_rusty', turned(18))
