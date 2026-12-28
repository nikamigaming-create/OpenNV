"""The walls people of Fallout Tactics built from wrecks and scrap: piled cars, a dozer, a burst tank and ribbed iron."""
import math

from mathutils import Vector

from furniture import oil_drum, slat_crate
from household import finned_car
from landmarks import around, on_ring
from scenery import coil, corrugated, model, wheel
from shapes import Shape, turned
from town import tyre
from wrecks import open_car, put, shell


def girder(s, start, end, wide, stuff='iron_brown'):
    """A beam rolled in the shape of an H."""
    start, end = Vector(start), Vector(end)
    way = end - start
    long, middle = way.length, (start + end) / 2
    turn = Vector((0, 0, 1)).rotation_difference(way).to_matrix()
    for side in (-1, 1):
        s.box(middle + turn @ Vector((side * wide * .42, 0, 0)), (wide * .16, wide, long), stuff, turn)
    s.box(middle, (wide * .8, wide * .16, long), stuff, turn)


def bent_sheet(s, middle, long, deep, rise, stuff, turn=None, holes=()):
    """A panel torn off a car: bowed over its depth and buckled along its length."""
    middle, turn = Vector(middle), turn or turned(0)
    rows, columns = 7, 9
    grid = []
    for r in range(rows):
        across = r / (rows - 1) * 2 - 1
        grid.append([middle + turn @ Vector(((c / (columns - 1) - .5) * long, across * deep / 2, rise * (1 - across * across) + s.chance.uniform(-.09, .09))) for c in range(columns)])
    s.sheet(grid, .09, stuff, holes)


def scraps(s, x0, x1, y0, y1, count):
    """Small torn iron that lies about a wreck."""
    for _ in range(count):
        size = s.chance.uniform(.3, .9)
        s.box((s.chance.uniform(x0, x1), s.chance.uniform(y0, y1), .1), (size * 1.6, size, .08), s.chance.choice(('rust', 'rust_dark', 'rust_red')), turned(s.chance.uniform(0, 180)) @ turned(s.chance.uniform(-14, 14), 'X'))


def crate(s, middle, size, turn, stuff='wood_grey'):
    """A crate of boards with gaps, dark inside."""
    middle, (wide, deep, high) = Vector(middle), size
    s.box(middle, (wide * .84, deep * .84, high * .9), 'char', turn)
    for x in (-1, 1):
        for y in (-1, 1):
            s.box(middle + turn @ Vector((x * wide * .44, y * deep * .44, 0)), (.2, .2, high), stuff, turn)
    boards = max(2, round(high / .5))
    for at in range(boards):
        z = ((at + .5) / boards - .5) * high
        for side in (-1, 1):
            s.box(middle + turn @ Vector((0, side * deep * .5, z)), (wide, .08, high / boards * .74), stuff, turn @ turned(s.chance.uniform(-3, 3), 'Y'))
            s.box(middle + turn @ Vector((side * wide * .5, 0, z)), (.08, deep, high / boards * .74), stuff, turn @ turned(s.chance.uniform(-3, 3), 'X'))
    for at in range(3):
        s.box(middle + turn @ Vector(((at - 1) * wide * .32, 0, high / 2)), (wide * .28, deep, .08), stuff, turn)


@model()
def car_pile(s):
    """A car on its side with another laid on top, held between four girders: 14, 23 and 24."""
    put(s, finned_car, (), (9.4, .6, 0), turned(-90, 'Y'))
    s.box((2.9, 11.6, 5.4), (.5, 19, 7.6), 'rust_brown')
    for y in (5.2, 17.6):
        s.rod([(2.4, y, 1.4), (2.4, y, 9.8)], .32, 'rust_dark', 8)
        for z in (1.3, 9.8):
            s.drum((2.1, y, z), [(-.7, 1.1), (-.5, 1.3), (.5, 1.3), (.7, 1.1)], 'rust', 14)
    s.rod([(2.3, 3, 5.4), (2.1, 11, 5.8), (2.4, 20, 5.2)], .3, 'steel_rusty', 7)
    put(s, open_car, ('yellow_faded', 'steel_rusty', False, False), (2.6, 0, 12.6), turned(4, 'Y') @ turned(-3, 'X'), .98)
    bent_sheet(s, (7.4, 11, 12.2), 7, 17, 1.2, 'rust_dark', turned(6))
    for x in (1, 12.4):
        for y in (5.6, 17.4):
            girder(s, (x, y, 0), (x + s.chance.uniform(-.3, .3), y + s.chance.uniform(-.4, .4), 23.6), 1.5)
    for x in (.4, 13):
        girder(s, (x, 4, 12), (x, 19, 12.2), 1.1)
    s.drum((9.8, 1.9, 0), [(0, 1.7), (.3, 1.9), (6.4, 1.9), (6.7, 1.6)], 'rust_dark', 18)
    for z in (1, 3.4, 5.8):
        s.drum((9.8, 1.9, z), [(0, 2), (.4, 2)], 'yellow_faded', 18)
    s.rod([(9.8, -.1, .4), (9.8, -.2, 4), (9.8, 0, 7.6)], .26, 'yellow_faded', 7)


@model()
def truck_wall(s):
    """A long-nosed lorry stuck fast, drums on its bed and ribbed iron along its side. Its nose looks along -X: 22, 11 and 12."""
    red = 'rust_red'
    s.box((11.5, 5.5, 2.4), (20, 4.4, .7), 'rust_dark')
    s.sheet([[(x, 5.5 + math.copysign(abs(math.cos(a)) ** .6, math.cos(a)) * half, 2.6 + abs(math.sin(a)) ** .7 * up) for a in (math.pi * i / 12 for i in range(13))]
             for x, half, up in ((.9, 1.5, 1.6), (1.6, 2.3, 2.9), (4, 2.4, 3.4), (7.6, 2.9, 3.8))], .14, 'iron_brown')
    for side in (-1, 1):
        y = 5.5 + side * 3.5
        s.sheet([[(x, y + math.cos(a) * half, foot + math.sin(a) * up) for a in (math.pi * i / 8 for i in range(9))]
                 for x, half, foot, up in ((.6, .7, 1.7, .9), (1.6, 1.2, 1.9, 2.2), (3.6, 1.3, 2, 2.6), (6, 1.2, 1.9, 1.8), (8, .9, 1.6, .7))], .12, 'iron_brown')
        s.drum((.9, 5.5 + side * 2.6, 4), [(0, .5), (.3, .62), (.5, .5)], 'eye_green', 12, turned(-90, 'Y'))
        for x in (3.4, 6.2):
            wheel(s, (x, 5.5 + side * 4.2, 1.7), 1.75, 1.2, True, 0)
        wheel(s, (18.4, 5.5 + side * 4.4, 2), 2.05, 1.4, True, 0)
    s.box((.5, 5.5, 1.9), (.5, 8.6, .7), 'steel_rusty')
    s.rod([(4.4, 5.5, 5.8), (4.4, 5.5, 7.8)], .62, 'rust_dark', 12)
    s.box((9.6, 5.5, 3.6), (4.4, 9, .4), 'rust_dark')
    for spot, paint in (((8.6, 3.2, 3.8), 'rust_red'), ((11, 7.4, 3.8), 'rust'), ((7.4, 7.8, 3.8), 'rust_dark')):
        put(s, oil_drum, (paint, 'rust_dark'), Vector(spot) - Vector((1.5, 1.5, 0)))
    # The cab, open at its sides.
    s.box((17, 5.5, 3.4), (8.6, 10, .5), red)
    s.box((17, 5.5, 11.2), (9.2, 10.4, 1.1), red, None, .9)
    s.box((12.9, 5.5, 5.4), (.35, 10, 3.6), red)
    s.box((21.2, 5.5, 7.2), (.35, 10, 7.2), red)
    for x in (12.9, 17.2, 21.2):
        for y in (.7, 10.3):
            s.box((x, y, 7.4), (.5, .4, 7.4), red)
    for side in (.65, 10.35):
        s.box((19.2, side, 5.2), (3.6, .24, 3.2), red)
        s.box((15, side, 4.8), (4, .24, 2.6), red)
    s.rod([(15, 3.6, 6), (15.6, 3.6, 7.2)], .1, 'steel_dark', 5)
    s.rod([Vector((15.7, 3.6, 7.3)) + turned(60, 'Y') @ on_ring((0, 0), a, .9) for a in around(14) + [math.tau]], .09, 'steel_dark', 5, False)
    corrugated(s, 8, 3.2, 0, [6.8, 7.1, 6.6, 7], 'rust', .35)
    for at in range(6):
        s.box((13.2, .3, .5 + at * .62), (3.8, .5, .14), 'rust')
    s.rod([(5, 9.6, 5.6), (5.4, 9.8, 8.6), (9, 10.2, 9.4), (12.6, 10.2, 10)], .1, 'rust_dark', 5)
    for x in (6.4, 7.8, 9.2, 10.6):
        s.rod([(x, 10, 4.4), (x, 10.1, 8.9)], .08, 'rust_dark', 4)
    girder(s, (12.8, .4, 3.4), (12.6, .5, 10.8), .8)


@model()
def dozer_wall(s):
    """A bulldozer rusted fast behind its own blade. The blade looks along -X: 19, 12 and 12."""
    s.sheet([[(1.4 + 1.1 * (1 - math.sin(math.pi * h / 9)), y * 1.26 + .6, .3 + h * 1.12) for y in range(9)] for h in range(10)], .3, 'iron_brown')
    for y in (.5, 10.8):
        s.box((1.9, y, 5.6), (1.6, .3, 11), 'rust_dark')
    for z in (2.4, 5.4, 8.4):
        s.box((3, 5.7, z), (.5, 10, .5), 'rust_dark')
    for side in (-1, 1):
        y = 6 + side * 3.8
        loop = [(5 + math.cos(a) * -1.7, 1.9 + math.sin(a) * 1.9) for a in (math.radians(d) for d in range(-90, 91, 30))]
        path = loop + [(15.4 - math.cos(a) * -1.7, 1.9 + math.sin(a) * 1.9) for a in (math.radians(d) for d in range(90, -91, -30))]
        path.append(path[0])
        for (x0, z0), (x1, z1) in zip(path, path[1:]):
            long = math.hypot(x1 - x0, z1 - z0)
            for at in range(max(1, round(long / .8))):
                t = (at + .5) / max(1, round(long / .8))
                s.box((x0 + (x1 - x0) * t, y, z0 + (z1 - z0) * t), (.7, 2, .26), 'rust_dark', turned(-math.degrees(math.atan2(z1 - z0, x1 - x0)), 'Y'))
        for x, radius in ((5, 1.55), (15.4, 1.55), (7.6, .7), (9.4, .7), (11.2, .7), (13, .7)):
            s.drum((x, y + .8, 1.9 if radius > 1 else .95), [(0, radius), (1.6, radius)], 'rust', 14, turned(90, 'X'))
        s.box((10.2, y, 2.1), (8, 1.3, .8), 'iron_brown')
        s.box((10.4, y, 4), (10.8, 2.2, .3), 'iron_brown')
        s.rod([(2.6, y, 2.2), (10, y + side * 1.3, 1.6)], .4, 'iron_brown', 6)
    s.box((9, 6, 5.4), (6.8, 4.2, 4.4), 'iron_brown')
    for at in range(7):
        s.box((6.4 + at * .8, 3.85, 5.6), (.34, .12, 3), 'black')
    s.box((9, 6, 7.8), (7, 4.4, .4), 'rust_dark')
    s.rod([(7.4, 6, 7.8), (7.4, 6, 10)], .34, 'rust', 10)
    s.drum((7.4, 6, 9.8), [(0, .7), (.4, .7), (.6, .4)], 'rust_dark', 12)
    s.box((14, 6, 5), (3.4, 5.4, 1.4), 'rust_dark')
    s.box((15.4, 6, 7), (.6, 5, 3.4), 'iron_brown')
    for x, y in ((12.4, 3.4), (12.4, 8.6), (16.4, 3.4), (16.4, 8.6)):
        girder(s, (x, y, 5), (x + s.chance.uniform(-.4, .4), y, 11.6 if x > 14 else 10.4), .6)
    for at in range(3):
        s.rod([(16.2, 4 + at * 2, 4.2), (18.8, 4 + at * 2, 3.6)], .3, 'rust_dark', 6)
    s.box((18.6, 6, 3.6), (.7, 6, .8), 'iron_brown')
    put(s, oil_drum, ('paint_white', 'rust'), (-.4, 9, 0))
    put(s, oil_drum, ('steel_rusty', 'rust'), (.2, 9, 4))
    put(s, oil_drum, ('rust', 'rust_dark'), (8, .9, 4.1))
    put(s, oil_drum, ('paint_white', 'steel_rusty'), (11.2, 3.4, 6.2), turned(90, 'Y'))


@model()
def tank_wall(s):
    """A burst tank on legs, with a rusted cage along its back and wire over it: 25, 10 and 12."""
    turn = turned(90, 'Y')
    s.drum((2.4, 5, 4.4), [(0, 1), (.5, 2.4), (1.2, 3), (20, 3), (20.7, 2.4), (21.2, 1)], 'rust_bright', 26, turn)
    for x in (4, 9.4, 14.8, 20.4):
        s.drum((x, 5, 4.4), [(0, 3.08), (.4, 3.08)], 'rust_dark', 26, turn)
    for _ in range(26):
        angle, x = s.chance.uniform(-2.6, .6), s.chance.uniform(4, 22)
        s.stone((x, 5 + math.sin(angle) * 2.98, 4.4 + math.cos(angle) * 2.98), (s.chance.uniform(.3, 1.3), .4, .5), s.chance.choice(('rust_dark', 'black', 'rust')), .3, 1)
    s.drum((17.6, 5, 7.2), [(0, 1.5), (.3, 1.7), (2.6, 1.7), (2.7, 1.3), (4.4, 1.3), (4.5, 1.5), (4.8, 1.5)], 'rust_dark', 18)
    for x in (4.6, 13, 21):
        for y in (2.4, 7.6):
            s.box((x, y, 1.2), (.7, .5, 2.6), 'rust_dark')
    for x, lean in ((8, .4), (12.4, -.8), (13.4, .7), (20.6, 0), (22.8, .4)):
        s.rod([(x + lean, 1.2, 0), (x + lean * .4, 1.3, 4.4), (x, 2.4, 7.2), (x - .2, 4.2, 7.9)], .22, 'iron_brown', 6)
    corrugated(s, 1.6, 3.4, 0, [6.2, 6.6, 6.4, 6], 'rust_red', .8)
    for z in (1, 4, 7, 8.8):
        s.rod([(.8, 8.6, z), (14, 9, z + .2)], .1, 'rust_dark', 5)
    for at in range(8):
        s.rod([(.8 + at * 1.88, 8.6, 0), (.8 + at * 1.88, 8.8, 9), (1.2 + at * 1.88, 6.6, 8.4)], .1, 'rust_dark', 5)
    coil(s, (1, 7.4, 9.4), (15, 7.2, 9.6), 1.1, 9)
    scraps(s, 4, 22, .6, 9, 14)
    for x in (9.4, 16.6):
        s.stone((x, 1.4, .5), (1.6, 1.4, 1.2), 'concrete_grey', .25, 2, foot=0)
    s.box((14, 1.2, .3), (4.4, .4, .3), 'paint_white', turned(9))


@model()
def half_car_wall(s):
    """A car cut through and stood before a torn sheet: 12, 8 and 12."""
    corrugated(s, .3, 11.4, 0, [8.6, 9.4, 8.2, 10, 9.6, 11.4, 10.2, 12], 'steel_rusty', 7.4, None, {(r, c) for r in range(4, 8) for c in range(66) if s.chance.random() < .13})
    for x in (.5, 9.2, 11.6):
        s.box((x, 7, 5.6), (.4, .4, 11.2), 'rust_dark')
    bent_sheet(s, (8.4, 3.6, 5.4), 6, 6.8, 2.4, 'rust_bright', turned(8), {(1, 2), (2, 2), (4, 6)})
    bent_sheet(s, (2.8, 4.2, 6.2), 5.6, 5, 1.2, 'rust_bright', turned(-14))
    for at in range(16):
        x = .5 + at * .33
        s.box((x, .9 + (at % 3) * .12, 3 + s.chance.uniform(-.2, .3)), (.3, .16, 6), 'rust_brown', turned(s.chance.uniform(-5, 5), 'Y'))
    for at in range(10):
        s.box((.35 + (at % 2) * .12, 1.4 + at * .5, 3), (.16, .44, 6), 'rust_brown', turned(s.chance.uniform(-5, 5), 'X'))
    put(s, oil_drum, ('rust_red', 'rust_dark'), (4.8, .1, 0))
    s.box((8.8, .5, 1.6), (3.4, .16, 3.2), 'paint_tan', turned(6) @ turned(-8, 'X'))
    s.box((9.6, 4, 2.4), (4.4, 5, .5), 'rust_dark')
    wheel(s, (11, 1.8, 2.4), 1.6, .9, False, 0)
    s.rod([(1.2, .6, 6.2), (.6, 1.6, 7.4), (1.2, 3, 7.6)], .34, 'rust_dark', 7)
    scraps(s, 1, 11, .4, 7, 10)


@model()
def frame_wall(s):
    """The bare frame of a lorry with drums, bonnets and a rail piled along it: 24, 7 and 10."""
    for y in (2.6, 4.8):
        s.box((12, y, 4.4), (22, .4, .9), 'rust_brown', turned(-7, 'Y'))
    for x in (3, 7, 11, 15, 19):
        s.box((x, 3.7, 3.3 + x * .115), (.5, 2.4, .5), 'rust_brown')
    for spot, paint in (((2.6, 1.6, 0), 'rust'), ((9.4, 2, 0), 'rust_dark'), ((16.6, 1.8, 0), 'rust'), ((5.6, 5, 4), 'rust_red'), ((14.4, 5, 5.6), 'steel_rusty'), ((1.6, 5, 0), 'steel_rusty')):
        put(s, oil_drum, (paint, 'rust_dark'), Vector(spot) - Vector((1.5, 1.5, 0)))
    bent_sheet(s, (6, 1.8, 1.2), 4.6, 4.4, 1.6, 'rust_bright', turned(28, 'X'))
    bent_sheet(s, (12.6, 1.8, 1.6), 5, 4.4, 1.9, 'rust_bright', turned(26, 'X'), {(2, 3), (3, 6)})
    s.box((11.6, 5, 7.4), (3.4, 2.2, 3.4), 'rust_red', turned(4, 'Y'), .92)
    s.box((2.2, 3, 5), (2.2, 1.6, 2.2), 'rust_brown', turned(18))
    s.box((2, 2.2, 5.1), (.9, .1, .9), 'paint_red', turned(18))
    for at in range(9):
        s.rod([(1.4 + at * .7, s.chance.uniform(2, 5), 3.2 + s.chance.uniform(0, 1)), (2 + at * .7, s.chance.uniform(2, 5), 4.6)], .22, 'rust_dark', 6)
    s.rod([(6.4, 1.4, 4.6), (18, 1.4, 8)], .13, 'rust_dark', 5)
    s.rod([(6.4, 1.4, 3.2), (18, 1.4, 6.4)], .13, 'rust_dark', 5)
    for at in range(11):
        s.rod([(6.6 + at * 1.12, 1.4, 3.2 + at * .32), (6.6 + at * 1.12, 1.4, 4.6 + at * .33)], .08, 'rust_dark', 4)
    s.rod([(17, 5.4, 9), (20, 3.6, 7.2), (22, 2.2, 3.4), (22.6, 1.6, .6)], .85, 'steel_rusty', 10)
    for z in (8, 9.6):
        s.rod([(16.4, 6.4, z), (22.8, 6.4, z), (23.4, 4.4, z)], .11, 'rust', 5)
    for x in (16.6, 18.6, 20.6, 22.6):
        s.rod([(x, 6.4, 5.4), (x, 6.4, 9.8)], .11, 'rust', 5)
    for x, y in ((3.4, 5.6), (20.6, 4.4)):
        tyre(s, (x, y, 1.5), 1.6, 1, turned(80, 'X'))
    scraps(s, 2, 23, .4, 6.6, 16)


@model()
def plate_wall(s):
    """Two tall plates with half a car and drums heaped before them: 12, 9 and 12."""
    s.box((7.4, 6.6, 5.9), (8.8, .5, 11.8), 'rust_red', turned(1, 'Y'))
    s.box((7.4, 6.4, 11.7), (9, 1.3, .5), 'rust_bright', turned(1, 'Y'))
    for x in (3.2, 11.6):
        s.box((x, 6.2, 5.9), (.4, 1.2, 11.8), 'rust')
    s.box((.8, 5.4, 4.6), (.5, 6.4, 9.2), 'steel_rusty', turned(-4))
    for _ in range(22):
        s.stone((.48, s.chance.uniform(2.6, 8.2), s.chance.uniform(.6, 8.8)), (.2, s.chance.uniform(.2, .8), s.chance.uniform(.2, .8)), s.chance.choice(('rust', 'rust_dark')), .3, 1)
    for x, y, z, paint in ((3, 1.8, 0, 'rust_dark'), (3, 1.9, 4, 'rust'), (2.6, 7.4, 6.2, 'rust_dark')):
        put(s, oil_drum, (paint, 'rust_dark'), (x - 1.5, y - 1.5, z))
    bent_sheet(s, (8, 3.6, 5.6), 5.2, 4.6, 1.2, 'rust_bright', turned(12))
    for at in range(15):
        s.box((5.6 + at * .33, 1.4 + (at % 3) * .12, 2.9 + s.chance.uniform(-.2, .3)), (.3, .16, 5.8), 'rust_brown', turned(s.chance.uniform(-5, 5), 'Y'))
    s.drum((10.8, 3, 4.6), [(0, .9), (.6, 1), (.9, .7)], 'rust', 14, turned(70, 'X'))
    put(s, slat_crate, (), (9.4, 1.2, 0), turned(-8))
    for at in range(4):
        s.rod([(10, 2 + at * .4, 1.6 + at * .16), (12, .4 + at * .35, 1.2 + at * .1)], .09, 'paint_white' if at % 2 else 'wood_grey', 5)
    scraps(s, 2, 11, .4, 6, 10)


@model()
def cars_on_end_wall(s):
    """Three cars crushed together, two stood on end and one below them, braced with beams: 20, 8 and 12."""
    dull = 'steel_rusty'
    shell_along = [(0, 4, .3, 2.4, 1.2), (1, 4, .3, 3.5, 2.2), (6, 4, .4, 3.8, 2.8), (13, 4, .4, 3.8, 2.8), (18.6, 4, .3, 3.5, 2.2), (19.8, 4, .3, 2.4, 1.2)]
    lying = Shape(7)
    shell(lying, shell_along, dull, 14)
    first = s.add(Vector((p.y, 8 - p.x, p.z)) for p in lying.points)
    s.faces += [(tuple(first + c for c in corners), stuff, uv, smooth) for corners, stuff, uv, smooth in lying.faces]
    s.rod([(.2, 1.4, .8), (0, 4, .8), (.2, 6.6, .8)], .42, 'yellow_faded', 8)
    for x, tall, lean in ((3.6, 9.2, 5), (15.4, 11.8, -4)):
        turn = turned(lean, 'Y')
        s.box((x, 4.2, tall / 2), (4.4, 5.6, tall - 1), dull, turn, .86)
        for y in (1.5, 6.9):
            s.rod([(x - 1.9, y, 1), (x - 2.1, y, tall * .5), (x - 1.2, y, tall - .5), (x + 1, y, tall - .3), (x + 1.9, y, tall * .7)], .85, dull, 9)
        for z in (.34, .62):
            s.stone((x - 2.4, 2.4, tall * z), (.8, .9, .9), 'eye_green', 0, 2)
        for at in range(9):
            s.box((x + 2.25, 2.2 + at * .48, tall * .55), (.12, .2, tall * .5), 'rust_dark', turn)
    s.box((9.4, 4.6, 4.8), (7, 4.4, .4), 'rust_bright', turned(-5, 'Y'))
    s.box((9.4, 6.8, 6.6), (8, .4, 5), 'rust_brown')
    s.stone((3.6, 4, 9.3), (2, 2, .8), 'copper_bright', .1, 2)
    s.stone((14.4, 4, 11.7), (2, 2, .8), 'copper_bright', .1, 2)
    corrugated(s, 5.6, 7, 6, [9.4, 9.8, 9.6, 10], 'rust_dark', 6.4)
    for start, end in (((5.4, 2.8, 8.4), (6.6, -.2, 0)), ((9.4, 3, 9), (13, -.2, 0))):
        girder(s, start, end, 1, 'yellow_faded')


# ---- the scrap that rails off the walks above a town of junk ---------------------------------------------------------------

def rags_of_iron(s, long, foot, tops, y=.55):
    """Ribbed sheets side by side in turn a little before and behind each other."""
    at, x = 0, 0
    while x < long - .3:
        wide = min(long - x, s.chance.uniform(1.5, 2.3))
        top = tops[at % len(tops)]
        corrugated(s, x, wide + .2, foot + s.chance.uniform(-.2, .3), [top + s.chance.uniform(-.25, .25) for _ in range(3)], ('yellow_faded', 'rust', 'steel_rusty')[(at + int(foot)) % 3], y + (at % 2) * .16)
        x, at = x + wide, at + 1


@model(('walk_rail_6', 6), ('walk_rail_4', 4))
def walk_rail(s, long):
    """Ribbed iron wired to a pole, a crate and scrap behind it: 6 or 4 long, 2 deep and 6 high."""
    s.rod([(0, .5, 5.2), (long, .4, 5.7)], .17, 'rust_red', 7)
    rags_of_iron(s, long, 1, (4.9, 5.3, 4.6))
    for x in (.3, long - .3):
        s.rod([(x, .9, 0), (x, .7, 5.4)], .14, 'rust_dark', 6)
    crate(s, (long * .55, 1.3, .8), (1.5, 1.2, 1.6), turned(7))
    for at in range(4):
        angle = at * 1.9
        s.rod([(.5, .8, .4), (.7 + math.cos(angle) * .5, 1.2, .5 + math.sin(angle) * .4), (.9, 1.2, 1.2)], .1, 'rust_red', 5)


@model()
def walk_rail_drum(s):
    """A drum with a coil of scrap on its lid: 2, 2 and 6."""
    put(s, oil_drum, ('car_blue', 'rust_red'), (-.1, -.1, 0), None, .73)
    s.box((1, 1, 3.2), (1.2, .9, .7), 'steel_rusty', turned(20) @ turned(14, 'X'))
    for at in range(7):
        angle = at * 2.4
        s.rod([(1, 1, 3.4), on_ring((1, 1), angle, .8, 4 + at * .12), on_ring((1, 1), angle + .9, .9, 4.8), on_ring((1, 1), angle + 1.7, .4, 5.4)], .11, 'rust_red', 5)


@model()
def walk_rail_pole(s):
    """The end of the pole on which the sheets hang: 1, 2 and 6."""
    s.rod([(.4, .5, 5.3), (1, .5, 5.7)], .17, 'rust_red', 7)
    s.rod([(.5, .7, 0), (.5, .6, 5.6)], .14, 'rust_dark', 6)


@model(('walk_side_6', 6), ('walk_side_4', 4))
def walk_side(s, long):
    """What a raised walk stands on: drums, crates and ribbed iron up to 12. It is 6 or 4 long and 2 deep."""
    for at in range(int(long / 2)):
        x = 1 + at * 2
        put(s, oil_drum, (('paint_red', 'steel_rusty', 'rust')[at % 3], 'rust_dark'), (x - 1.05, -.05, 0), None, .7)
        crate(s, (x, 1.05, 4.5), (1.7, 1.6, 3.1), turned(s.chance.uniform(-5, 5)))
        put(s, oil_drum, (('steel_rusty', 'car_blue', 'rust')[at % 3], 'rust_dark'), (x - 1.05, -.05, 6.2), None, .7)
        crate(s, (x, 1.05, 10.4), (1.7, 1.6, 2.8), turned(s.chance.uniform(-5, 5)))
    corrugated(s, 1.2, long - 1.3, .3, [4, 4.3, 4, 4.6], 'rust', .12)
    corrugated(s, .2, long * .55, 4, [8.2, 8, 8.5], 'rust_red', .2)
    corrugated(s, long * .5, long * .46, 7.2, [11.6, 11.4, 11.9], 'yellow_faded', .16)


@model()
def walk_side_post(s):
    """A post under a raised walk with scrap plates nailed on: 2, 2 and 12."""
    s.rod([(1, 1, 0), (1.1, 1, 6), (1, 1, 12)], .55, 'stone_olive', 8)
    for at in range(12):
        s.box((1 + s.chance.uniform(-.2, .2), .45 + (at % 2) * 1.1, 1 + at * .82), (1.5, .16, 1.2), 'stone_olive', turned(s.chance.uniform(-30, 30)) @ turned(s.chance.uniform(-35, 35), 'X'))
    for side in (-1, 1):
        s.rod([(1, 1, 11.6), (1 + side * .7, .8, 11.8), (1 + side * .95, .7, 11), (1 + side * .8, .7, 10.2)], [.3, .34, .26, .06], 'stone_olive', 7)


@model(('scrap_wall_6', 6), ('scrap_wall_4', 4))
def scrap_wall(s, long):
    """A breast-high wall of crates and torn iron: 2 deep and 6 high."""
    for at in range(max(1, int(long / 2))):
        x = 1 + at * 2
        crate(s, (x, 1, 1), (1.6, 1.4, 1.9), turned(s.chance.uniform(-9, 9)))
        crate(s, (x + .1, 1.1, 2.6), (1.6, 1.1, 1.1), turned(s.chance.uniform(-16, 16)), 'wood_brown' if at % 2 else 'wood_grey')
    for x in (.2, long - .2):
        s.rod([(x, 1.4, 0), (x, 1.3, 5.7)], .13, 'rust_dark', 6)
    rags_of_iron(s, long, 2.6, (4.6, 5.8, 5.2), 1.3)
