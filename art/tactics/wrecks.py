"""The wrecked cars and the barricades of Fallout Tactics, and what was left in them. A car's nose points along -Y."""
import math

from mathutils import Vector

from furniture import oil_drum, slat_crate
from landmarks import around, on_ring
from scenery import model, wheel
from shapes import Shape, turned


def shell(s, sections, stuff, steps=12):
    """A pressed panel, flat below and round above: a place along Y, the middle across, the foot, half the width and the height."""
    rings = []
    for y, middle, foot, half, high in sections:
        ring = []
        for at in range(steps + 1):
            angle = math.pi * at / steps
            across, up = math.cos(angle), math.sin(angle)
            ring.append((middle + math.copysign(abs(across) ** .65, across) * half, y, foot + up ** .7 * high))
        rings.append(ring)
    s.sheet(rings, .12, stuff)


def put(s, make, given, spot, turn=None, size=1.0):
    """Sets another thing down in this one."""
    other = Shape(int(s.chance.random() * 9999))
    make(other, *given)
    turn = turn or turned(0)
    first = s.add(Vector(spot) + turn @ (p * size) for p in other.points)
    for corners, *rest in other.faces:
        s.faces.append((tuple(first + c for c in corners), *rest))


def seat(s, spot, wide, stuff, turn=None):
    turn = turn or turned(0)
    spot = Vector(spot)
    s.box(spot + turn @ Vector((0, 0, .45)), (wide, 2.3, .8), stuff, turn, .92)
    s.box(spot + turn @ Vector((0, 1.2, 1.6)), (wide, .7, 2.7), stuff, turn @ turned(-10, 'X'), .92)
    for at in range(3):
        s.box(spot + turn @ Vector((wide * (at - 1) * .3, .84, 1.7)), (wide * .26, .16, 2.2), stuff, turn @ turned(-10, 'X'))


@model()
def car_seat(s):
    """A seat torn out of a car: 3, 3 and 3."""
    seat(s, (1.5, 1.2, 0), 2.8, 'seat_grey')


def round_wheel(s, middle, radius, stuff='steel'):
    """A steering wheel on its column."""
    middle, turn = Vector(middle), turned(55, 'X')
    s.rod([middle + turn @ on_ring((0, 0), a, radius) for a in around(18) + [math.tau]], .08, stuff, 5, False)
    for a in around(3):
        s.rod([middle, middle + turn @ on_ring((0, 0), a, radius)], .05, stuff, 4)
    s.rod([middle, middle + Vector((0, -1.2, -.9))], .09, stuff, 5)


def open_car(s, paint, bright, front_seats, glass):
    """An open tourer with round wings, its hood gone and its doors off: 9 wide, 23 long and 6 high."""
    s.box((4.5, 11.6, 1), (6.6, 19, .3), 'rust')
    shell(s, [(2.2, 4.5, 1.4, .9, 1.6), (2.7, 4.5, 1.4, 1.6, 2.4), (4, 4.5, 1.4, 2, 2.9), (6.5, 4.5, 1.4, 2.5, 3.2), (9, 4.5, 1.4, 3, 3.4)], paint)
    shell(s, [(15.6, 4.5, 1.2, 3.7, 3), (17.5, 4.5, 1.2, 3.6, 3.1), (19.6, 4.5, 1.2, 3.2, 2.7), (21.4, 4.5, 1.2, 2.5, 1.9), (22.4, 4.5, 1.2, 1.5, .9)], paint)
    for side in (-1, 1):
        x = 4.5 + side * 3.2
        shell(s, [(1.4, x, 1.4, .5, .7), (2, x, 1.2, .95, 1.8), (3.4, x, 1.3, 1.1, 2.4), (5, x, 1.4, 1.1, 2.3), (7, x - side * .1, 1.1, .95, 1.5), (9, x - side * .2, 1, .7, .8)], paint)
        shell(s, [(14.8, x, 1, .9, 1.2), (16.4, x, 1.2, 1.1, 2.2), (18.2, x, 1.2, 1.1, 2.3), (20, x, 1.2, .95, 1.7), (21.6, x - side * .5, 1.2, .6, .8)], paint)
        s.box((4.5 + side * 3.5, 12.2, 1), (.6, 6.6, .7), paint)
        for y in (3.9, 17.8):
            wheel(s, (4.5 + side * 3.3, y, 1.25), 1.25, .8, False, 0)
        s.stone((4.5 + side * 1.9, 1.85, 3), (.95, .8, .95), 'porcelain', 0, 2)
        s.stone((4.5 + side * 2.9, 21.9, 2.2), (.5, .4, .5), 'paint_red', 0, 1)
        s.box((4.5 + side * 3.4, 14.2, 3), (.28, 1.8, 2.8), paint)
    for y, reach, z in ((1.1, 4.3, 1.3), (22.7, 4, 1.4)):
        way = 1 if y < 5 else -1
        s.rod([(4.5 - reach, y + way * 1.6, z), (4.5 - reach * .7, y + way * .3, z), (4.5, y, z), (4.5 + reach * .7, y + way * .3, z), (4.5 + reach, y + way * 1.6, z)], .28, bright, 8)
    for x in (4.1, 4.9):
        for bar in range(4):
            s.box((x + (bar - 1.5) * .17, 2.1, 2.5), (.06, .12, 1.6), 'steel')
    s.box((4.5, 9.4, 3.4), (6.2, .5, 1.7), 'steel_dark')
    for x in (3.6, 4.3, 5):
        s.drum((x, 9.8, 3.6), [(0, .28), (.05, .28)], 'porcelain_grey', 10, turned(-90, 'X'))
    round_wheel(s, (2.8, 11, 3.8), .95)
    if glass:
        s.rod([(1.5, 9.2, 4.2), (1.9, 10, 6), (4.5, 9.8, 6.2), (7.1, 10, 6), (7.5, 9.2, 4.2)], .11, 'steel', 6)
        s.rod([(4.5, 9.2, 4.6), (4.5, 9.8, 6.2)], .08, 'steel', 5)
    else:
        s.sheet([[(1.4 + 6.2 * c / 8, 8.6 + r * .55, 4.6 + .25 * math.sin(c + r) + r * .1) for c in range(9)] for r in range(5)], .1, 'steel')
    seat(s, (4.5, 14.9, 1.3), 5.8, 'leather_dark')
    s.rod([(1.1, 14.6, 4.2), (1.3, 16.8, 4.6), (4.5, 17.8, 4.8), (7.7, 16.8, 4.6), (7.9, 14.6, 4.2)], .34, 'leather_dark', 8)
    if front_seats:
        seat(s, (-1.2, 2.6, 0), 2.6, 'seat_grey', turned(-120))
    for x in (3.9, 5):
        s.rod([(x, 11.6, 1.1), (x, 11.8, 2.6)], .07, 'steel', 5)


@model()
def car_grey(s):
    open_car(s, 'car_grey', 'yellow_faded', True, True)


@model()
def car_blue(s):
    open_car(s, 'car_blue', 'yellow_faded', False, False)


@model()
def burnt_army_car(s):
    """A burnt army car with a hatch and two lamps on its roof: 14 wide, 23 long and 11 high."""
    dark, worn = 'burnt_metal', 'steel_rusty'
    s.box((7, 12.4, 2.6), (8.6, 20, .5), worn)
    s.box((7, 16.4, 5), (10.4, 11, 4.4), dark, None, .96)
    s.box((7, 16.4, 7.9), (9.6, 10.4, 1.6), dark, None, .84)
    s.box((7, 6.4, 4.2), (9.4, 8.6, 1.7), dark, turned(6, 'X'))
    for side in (-1, 1):
        s.box((7 + side * 4.5, 6.2, 3.6), (1.5, 9, 2), dark)
        s.rod([(7 + side * 4.2, 2.4, 4.4), (7 + side * 4.2, 10.6, 8)], .12, 'rust', 5)
        for y in (12.8, 17):
            s.box((7 + side * 5.25, y, 5.6), (.2, 3.3, 4.6), dark, turned(side * 4))
            s.box((7 + side * 5.38, y, 6.7), (.12, 2.2, 1.7), 'black')
            for edge in (-1.2, 1.2):
                s.box((7 + side * 5.42, y + edge, 6.7), (.16, .2, 2), worn)
        s.rod([(7 + side * 4.4, 6.6, 3.4), (7 + side * 6, 8.4, 2.4), (7 + side * 6.1, 12, 2.1), (7 + side * 6.1, 19, 2.3), (7 + side * 6, 20.8, 4), (7 + side * 5.8, 21, 7.6)], .45, worn, 9)
        wheel(s, (7 + side * 5.2, 4.2, 2), 2.05, 1.6, True, 0)
        wheel(s, (7 + side * 5.2, 20, 2), 2.05, 1.6, True, 0)
    s.box((7, 1.2, 3.2), (11.4, .5, 2.8), dark)
    s.box((7, 1.7, 2.2), (10.6, 1.2, .5), dark)
    for at in range(8):
        s.box((4 + at * .86, 3.6, 5), (.24, 4, .9), worn, turned(18, 'X'))
    s.box((7, 11, 7.6), (8.4, .3, 1.5), 'black', turned(-24, 'X'))
    s.box((7, 10.8, 8.4), (9, .3, .3), worn)
    s.drum((7, 15.4, 8.7), [(0, 2.3), (.25, 2.3), (.3, 1.9), (.5, 1.8)], worn, 20)
    for z in (9, 10.6):
        s.rod([(2.4, 20.6, z), (11.6, 20.6, z)], .14, worn, 6)
    for at in range(8):
        s.rod([(2.4 + at * 1.15, 20.6, 9 + at % 2 * 1.6), (3.55 + at * 1.15, 20.6, 10.6 - at % 2 * 1.6)], .09, worn, 5)
    for x in (2.8, 11.2):
        s.rod([(x, 20.6, 8.6), (x, 20.6, 11)], .16, worn, 6)
        s.drum((x, 20.9, 11.6), [(0, .4), (.5, .9), (1.3, 1), (1.4, .85)], dark, 14, turned(90, 'X'))
    s.rod([(10.4, 22, 4), (10.4, 22.6, 6), (9.6, 22.4, 7)], .3, 'copper_worn', 8)
    s.box((7, 22.2, 4.6), (7, 1.2, 2.4), dark)


def bags(s, start, end, courses, width=1.7):
    start, end = Vector(start), Vector(end)
    long = (end - start).length
    way = math.degrees(math.atan2(end.y - start.y, end.x - start.x))
    many = max(1, round(long / 2.6))
    for course in range(courses):
        for at in range(many - course % 2 * (many > 1)):
            t = (at + .5 + course % 2 * .5) / many
            s.bag(start.lerp(end, t) + Vector((0, 0, .4 + course * .72)), 2.7, width, .9, 'sackcloth', turned(way + s.chance.uniform(-7, 7)), .05)


@model()
def barricade_small(s):
    """The front half of a car, bags, drums, a crate and ribbed iron piled over it: 13, 16 and 6."""
    half = Shape(5)
    open_car(half, 'car_blue', 'yellow_faded', False, False)
    keep = {i for i, p in enumerate(half.points) if p.y < 14}
    place, first = {}, len(s.points)
    for i in sorted(keep):
        place[i] = len(place)
        p = half.points[i] - Vector((4.5, 7, 0))
        s.points.append(Vector((p.x + 6, p.y + 6.6, p.z)))
    for corners, *rest in half.faces:
        if all(c in keep for c in corners):
            s.faces.append((tuple(first + place[c] for c in corners), *rest))
    seat(s, (4, 13, 1.2), 2.6, 'seat_grey', turned(180))
    put(s, oil_drum, ('paint_pale', 'steel_rusty'), (-.2, 5.2, 0))
    put(s, oil_drum, ('paint_pale', 'steel_rusty'), (10, 9, 0))
    put(s, slat_crate, (), (10.2, 4, 0), turned(8), 1.1)
    bags(s, (.4, 1, 0), (12.4, 1, 0), 3)
    bags(s, (12.2, 2, 0), (12.2, 5.6, 0), 3)
    for spot in ((1.3, 6.6, 4.3), (11.4, 10.4, 4.3), (4.4, 6, 5), (7.2, 5.2, 5.1), (5.6, 3.6, 4.9)):
        s.bag(spot, 2.7, 1.6, .8, 'sackcloth', turned(s.chance.uniform(0, 180)), .15)
    s.sheet([[(5 + c * .24, 1.4 + r * 1, 5.2 + r * .06 + (.08 if c % 2 else -.08)) for c in range(16)] for r in range(5)], .06, 'tin')


@model()
def barricade_large(s):
    """A rusted saloon walled in with drums, a shelf, chairs, bags, doors and pipe: 13, 32 and 8."""
    red = 'rust_bright'
    shell(s, [(5, 7, 1, 1.6, 1.2), (6, 7, 1, 3, 2.4), (9, 7, 1, 3.6, 3), (13, 7, 1, 3.8, 3.3), (20, 7, 1, 3.8, 3.4), (24, 7, 1, 3.5, 3), (26, 7, 1, 2.6, 1.8)], red, 16)
    shell(s, [(11.4, 7, 4, 2.8, .4), (13, 7, 4, 2.9, 2.2), (16, 7, 4, 2.9, 2.9), (19, 7, 4, 2.8, 2.6), (22, 7, 4, 2.4, .5)], red, 16)
    for side in (-1, 1):
        shell(s, [(5.4, 7 + side * 3, 1, .7, 1.2), (7, 7 + side * 3.2, 1, 1, 2.4), (9.6, 7 + side * 3.2, 1, .9, 2), (12, 7 + side * 3.2, 1, .6, 1)], red)
        shell(s, [(18.6, 7 + side * 3.2, 1, .7, 1), (21, 7 + side * 3.2, 1, 1, 2.3), (24, 7 + side * 3, 1, .8, 1.6), (25.6, 7 + side * 2.6, 1, .4, .8)], red)
        for y in (8.4, 21.6):
            wheel(s, (7 + side * 3.6, y, 1.2), 1.2, .8, False, 0)
        for y in (13.6, 17):
            s.box((7 + side * 2.82, y, 5.4), (.24, 2.3, 1.3), 'black')
    s.box((7, 12.1, 5.4), (4.2, .2, 1.4), 'black', turned(38, 'X'))
    s.rod([(3.6, 5.2, 1.6), (7, 4.3, 1.6), (10.4, 5.2, 1.6)], .26, 'yellow_faded', 7)
    put(s, oil_drum, ('rust', 'rust_dark'), (2.4, 27.4, 1.2), None, 1.35)
    put(s, oil_drum, ('car_blue', 'rust_dark'), (2.6, 23.4, .6), None, 1.35)
    s.box((4.2, 27.4, 6.8), (5.6, .9, .2), 'wood', turned(-58))
    for z in (.3, 2.6, 4.9, 7.2):
        s.box((9.4, 29, z), (1.7, 7, .24), 'wood')
    for y in (25.4, 32.4):
        s.box((9.4, y, 3.7), (1.7, .24, 7.4), 'wood')
    s.box((10.2, 29, 3.7), (.14, 7, 7.4), 'wood')
    bags(s, (.6, 25, 0), (.6, 31.6, 0), 2)
    bags(s, (.9, 1.4, 0), (.9, 9, 0), 3)
    for spot in ((4.4, 21.6, 4.6), (5, 19.6, 5), (4.2, 8.4, 4), (6, 6.6, 3.7), (5.2, 10, 4.3)):
        s.bag(spot, 2.8, 1.6, .8, 'sackcloth', turned(s.chance.uniform(50, 130)), .15)
    for y, lean in ((24, 0), (20.6, 28), (16, 84), (13, 60)):
        chair(s, (1.6, y, 0), turned(s.chance.uniform(0, 180)) @ turned(lean, 'X'))
    s.sheet([[(5.2 + c * .23, 8 + r, 4.5 + r * .28 + (.08 if c % 2 else -.08)) for c in range(16)] for r in range(5)], .06, 'tin')
    s.box((3, 6.6, 2.2), (.25, 6, 4.2), 'wood_grey', turned(4) @ turned(-14, 'Y'))
    s.box((2.7, 5.2, 2.6), (.1, 1.3, 2.4), 'cloth_white', turned(4) @ turned(-14, 'Y'))
    s.box((2.7, 7.8, 2.4), (.1, 1.3, 2), 'cloth_white', turned(4) @ turned(-14, 'Y'))
    s.drum((9.6, 3.8, 1.5), [(0, 1.5), (.1, 1.55), (4.4, 1.55), (4.5, 1.4), (4.4, 1.2), (.4, 1.2)], 'paint_pale', 20, turned(90, 'X'))
    s.box((12, 2.4, 1.8), (.5, 3.4, 3.4), 'concrete_grey', turned(12))
    s.box((10.8, 5.4, 3.4), (.5, 9, .5), 'wood', turned(-8) @ turned(-34, 'X'))
    s.box((11.4, 5.6, 3.4), (.4, 8.6, .5), 'wood', turned(-4) @ turned(-36, 'X'))
    s.box((7.4, 16.6, 7.1), (5, .8, .5), 'wood', turned(70))


def chair(s, spot, turn):
    """A plain wooden chair, thrown down as it fell."""
    spot = Vector(spot) + Vector((0, 0, 1.3))
    for x in (-.7, .7):
        s.box(spot + turn @ Vector((x, .7, .5)), (.2, .2, 3.6), 'wood_grey', turn)
        s.box(spot + turn @ Vector((x, -.7, -.4)), (.2, .2, 1.8), 'wood_grey', turn)
    s.box(spot + turn @ Vector((0, 0, .5)), (1.7, 1.7, .18), 'wood_grey', turn)
    for z in (1.3, 2):
        s.box(spot + turn @ Vector((0, .7, z)), (1.4, .12, .42), 'wood_grey', turn)


# ---- small things ------------------------------------------------------------------------------------------------------

@model()
def small_radio(s):
    """A portable set in a brown case: 3, 1 and 2."""
    s.box((1.5, .5, .85), (2.9, .9, 1.7), 'leather_dark', None, .97)
    s.box((.95, .03, .85), (1.3, .06, 1.2), 'cloth_brown')
    s.box((2.2, .03, 1.15), (.9, .06, .5), 'steel')
    for x in (1.95, 2.45):
        s.drum((x, .06, .5), [(0, .17), (.12, .15)], 'steel_dark', 10, turned(90, 'X'))
    s.rod([(.4, .5, 1.7), (.6, .5, 1.95), (2.4, .5, 1.95), (2.6, .5, 1.7)], .07, 'steel', 5)


@model()
def record_player(s):
    """A record player with its lid up: 2, 2 and 2."""
    s.box((1, .9, .4), (1.9, 1.7, .75), 'ivory_metal')
    s.box((1, 1.78, 1.4), (1.9, .22, 1.4), 'ivory_metal', turned(-12, 'X'))
    s.box((1, 1.64, 1.4), (1.6, .06, 1.1), 'paint_red', turned(-12, 'X'))
    s.drum((.85, .9, .78), [(0, .68), (.05, .68)], 'black', 20)
    s.drum((.85, .9, .83), [(0, .22), (.02, .2)], 'cloth_green', 12)
    s.rod([(1.7, 1.45, .85), (1.72, 1, .95), (1.35, .7, .88)], .05, 'steel', 5)


def fiddle(s, scale, belly, back, hole):
    """A stringed body lying on its back, its neck along +X."""
    outline = [(0, .55), (.5, .95), (1.1, .92), (1.55, .66), (2.1, .78), (2.55, .55), (2.7, .2)]
    for z, stuff, size in ((0, back, .97), (.42, belly, 1)):
        ring = [(x, y * size) for x, y in outline] + [(x, -y * size) for x, y in reversed(outline)]
        first = s.add(((x * scale, y * scale, (z + (.05 if stuff == belly else 0)) * scale) for x, y in ring))
        n = len(ring)
        s.face([first + i for i in (range(n) if z else reversed(range(n)))][::-1], stuff, [(x * scale * .25, y * scale * .25) for x, y in (ring if z else ring[::-1])][::-1])
        if z:
            for i in range(n):
                j = (i + 1) % n
                s.face((first + j, first - n + j, first - n + i, first + i), back)
    s.drum((1.75 * scale, 0, .48 * scale), [(0, hole * scale), (.02, hole * scale)], 'black', 12)
    s.box((3.9 * scale, 0, .5 * scale), (2.8 * scale, .24 * scale, .16 * scale), 'wood_dark')
    s.box((5.5 * scale, 0, .5 * scale), (.6 * scale, .42 * scale, .14 * scale), back)
    s.box((.8 * scale, 0, .52 * scale), (.12 * scale, .6 * scale, .1 * scale), 'wood_dark')
    for y in (-.08, 0, .08):
        s.rod([(.8 * scale, y * scale, .58 * scale), (5.4 * scale, y * scale, .6 * scale)], .008 * scale, 'steel', 3)


@model()
def guitar(s):
    fiddle(s, 1, 'wood_orange', 'wood_red', .24)


@model()
def violin(s):
    """A violin with its bow across it."""
    fiddle(s, .62, 'wood_red', 'wood_red', .05)
    s.rod([(.3, -.7, .5), (3.3, .8, .55)], .035, 'wood_dark', 4)
    s.rod([(.4, -.76, .44), (3.3, .72, .5)], .015, 'bone', 3)
