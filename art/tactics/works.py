"""What stands in the works, mills and pump houses of Fallout Tactics: generators, furnaces, tanks, rollers, logs and rods."""
import math

from mathutils import Vector

from landmarks import around, on_ring
from machines import hose, ribs
from scenery import model
from shapes import turned

RUST, BROWN, DARK = 'rust', 'iron_brown', 'rust_dark'
LYING = turned(90, 'Y')
AHEAD = turned(90, 'X')


def flange(s, spot, radius, stuff, turn=None, bolts=8):
    """A bolted ring round a pipe."""
    turn, spot = turn or turned(0), Vector(spot)
    s.drum(spot, [(0, radius), (.3, radius)], stuff, 18, turn)
    for a in around(bolts):
        s.drum(spot + turn @ on_ring((0, 0), a, radius * .86, .3), [(0, .13), (.12, .1)], stuff, 6, turn)


def fan(s, spot, radius, frame, blades='steel_rusty', turn=None):
    """A fan lying in a ring."""
    spot, turn = Vector(spot), turn or turned(0)
    s.drum(spot, [(0, radius), (.5, radius), (.55, radius * .84), (.1, radius * .82)], frame, 24, turn)
    s.drum(spot, [(.05, radius * .82), (.08, radius * .82)], 'black', 20, turn)
    s.drum(spot, [(.1, radius * .2), (.5, radius * .18), (.6, radius * .08)], blades, 10, turn)
    for a in around(5):
        s.box(spot + turn @ on_ring((0, 0), a, radius * .48, .32), (radius * .62, radius * .3, .06), blades, turn @ turned(math.degrees(a)) @ turned(22, 'X'))


def wedge(s, inner, outer, wide, high, low, stuff):
    """A buttress with a flat foot whose crest falls from the inner to the outer end."""
    inner, outer = Vector(inner), Vector(outer)
    side = (outer - inner).cross(Vector((0, 0, 1))).normalized() * wide / 2
    first = s.add([inner - side, inner + side, outer + side, outer - side] + [spot + shift + Vector((0, 0, up)) for spot, shift, up in ((inner, -side * .8, high), (inner, side * .8, high), (outer, side * .8, low), (outer, -side * .8, low))])
    long = (outer - inner).length * .25
    for corners in ((0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0), (4, 7, 6, 5)):
        s.face([first + c for c in corners], stuff, [(0, 0), (0, high * .25), (long, high * .25), (long, 0)])


@model()
def conveyor(s):
    """A piece of a belt of steel slats on a rusted case: 8, 6 and 4."""
    s.box((4, 3, 1.6), (7.8, 5.2, 2.8), RUST)
    for at in range(9):
        s.box((.5 + at * .88, 3, 3.3), (.8, 5.4, .22), 'steel_rusty', turned(s.chance.uniform(-1.5, 1.5), 'Y'))
    for y in (.3, 5.7):
        s.box((4, y, 3.2), (7.9, .3, .6), DARK)
        ribs(s, (.5, y, 3.65), (7.5, y, 3.65), 9, (.3, .3, .34), DARK)
        for x in (1.6, 4, 6.4):
            s.box((x, y, 1.6), (1.5, .3, 1.8), 'rust_bright' if x == 4 else DARK)
            s.box((x + .9, y, 1.5), (.3, .5, 3), DARK)
        s.box((4, y, .25), (8, .5, .5), DARK)
    for x in (.1, 7.9):
        ribs(s, (x, 1, 1.6), (x, 5, 1.6), 4, (.2, .6, 2.4), DARK)


@model()
def wall_generator(s):
    """A great plated block with four ribbed hoses that come down to the floor: 30, 15 and 17."""
    s.box((15, 11, 8), (29, 6, 15.6), 'iron_brown', None, .97)
    s.box((15, 11, 15.4), (28, 5.6, .7), 'steel_rusty')
    s.box((15, 7.9, 4), (28.6, .5, 7.6), DARK)
    for x in (2, 7, 12, 17, 22, 27):
        s.box((x, 7.7, 7.4), (.5, .4, 14.6), DARK)
    for z in (3, 7.6, 12):
        s.box((15, 7.7, z), (28.6, .3, .3), DARK)
    for at in range(8):
        x = 2.4 + at * 3.6
        s.rod([(x, 9.4, 15.6), (x, 9.4, 16.9), (x, 12.6, 16.9), (x, 12.6, 15.6)], .2, DARK, 6)
    for x in (4.6, 11, 17.4, 24):
        path = [(x, 7.6, 11.4), (x, 5.6, 11.4), (x, 4, 10), (x, 3.4, 7), (x, 3.2, 3.4), (x, 3, .4)]
        hose(s, path, 1.2, 'barrel_brown')
        for at in range(24):
            t = at / 23 * 4.6
            i = min(int(t), 4)
            spot = Vector(path[i]).lerp(Vector(path[i + 1]), t - i)
            way = Vector(path[i + 1]) - Vector(path[i])
            s.drum(spot, [(-.13, 1.32), (.13, 1.32)], 'barrel_brown', 16, Vector((0, 0, 1)).rotation_difference(way).to_matrix())
        flange(s, (x, 7.9, 11.4), 1.8, 'paint_pale', AHEAD, 10)
        flange(s, (x, 3, 0), 1.9, 'barrel_brown', None, 10)
    for z in (1.6, 4.4, 6):
        s.rod([(1, 1.6, z), (29, 1.6, z)], .16, DARK, 6)
    for x in (1, 8, 14.4, 21, 29):
        s.rod([(x, 1.6, 0), (x, 1.6, 6)], .18, DARK, 6)
    for x in (6.4, 14.4, 27):
        s.box((x, 7.3, 1.8), (2, .3, 4), 'wood_grey', turned(-14, 'X'))
    for y in (9, 13):
        hose(s, [(29.4, y, 12), (30, y, 10), (30, y, 6), (29.4, y, 3)], .4, DARK)
    s.box((-.4, 9, 4.6), (.3, 3, 2.6), 'iron_brown')
    for y in (8, 10):
        s.rod([(-.4, y, 0), (-.4, y, 3.6)], .14, DARK, 5)


@model()
def standing_turbine(s):
    """A round turbine on six stone buttresses with a fan in its lid: 14, 14 and 9."""
    for a in around(6, .5):
        wedge(s, on_ring((8, 7), a, 1), on_ring((8, 7), a, 6.4), 2, 3.8, 1.5, 'rust_brown')
    s.drum((8, 7, 2.4), [(0, 2.8), (1.6, 2.6), (2.4, 3.8), (3, 4.2), (6, 4.2), (6.3, 3.9)], BROWN, 28)
    s.box((8, 11, 6), (5.4, 2.8, 3.4), BROWN)
    s.box((4, 7, 6), (2.2, 5.4, 3.4), BROWN)
    fan(s, (8, 7, 8.5), 3.2, 'porcelain_grey')
    for y in (5.4, 8.2):
        flange(s, (3, y, 6.2), .8, 'porcelain_grey', turned(-90, 'Y'))
        hose(s, [(3, y, 6.2), (1.8, y - .3, 6.2), (1.2, y - .6, 5), (.7, y - 1, 5.2), (.6, y - 1.2, 3), (.6, y - 1.2, 0)], .5, BROWN)
        flange(s, (.6, y - 1.2, 0), .8, 'porcelain_grey')


def riveted(s, middle, size, stuff, taper=.8):
    s.box(middle, size, stuff, None, taper)
    x, y, z = middle
    wide, deep, high = size
    for side in (-1, 1):
        for at in range(6):
            s.stone((x + (at / 5 - .5) * wide * .92, y + side * deep * .5 * .99, z - high * .44), (.24, .2, .24), stuff, 0, 1)


@model()
def pump_engine(s):
    """Two plated pump cases joined by thick pipes, a fan in each lid: 17, 17 and 6."""
    riveted(s, (10.6, 11, 1.9), (9.6, 9.6, 3.8), BROWN, .74)
    s.drum((10.6, 11, 3.7), [(0, 2.4), (1.6, 2.4), (1.7, 2.9), (2, 2.9)], 'steel_rusty', 22)
    fan(s, (10.6, 11, 5.6), 2.7, 'paint_pale')
    riveted(s, (11.6, 3.4, 1.7), (7, 6, 3.4), BROWN, .74)
    fan(s, (11.6, 3.4, 3.4), 1.9, BROWN)
    s.drum((11.6, .8, 1.5), [(0, 1.3), (.6, 1.3), (.7, .8)], 'paint_pale', 18, AHEAD)
    s.drum((15.6, 7, 3.4), [(-1.4, 1.5), (1.4, 1.5)], 'paint_pale', 16, AHEAD)
    s.box((15.6, 7, 1.4), (2.8, 3.4, 2.8), BROWN)
    for shift in (0, .8):
        hose(s, [(12.8, 12 + shift, 5.6), (15, 12.4 + shift, 5.8), (16.2, 10.6 + shift, 5.4), (15.8, 8.2 + shift * .4, 4.4)], .36, BROWN)
    hose(s, [(8, 12, 5.4), (6, 12.6, 5.2), (4.6, 12.4, 3.6), (4.4, 12, .6)], .4, BROWN)
    hose(s, [(1.6, 13, .9), (1.4, 9, .9), (1.6, 5, .9), (2.4, 2.4, .8), (3.4, 1.4, 0)], .8, BROWN)
    for y in (6.4, 8.4, 10.4):
        hose(s, [(5.8, y, 2.4), (4, y, 2.2), (2.8, y - .4, 1.2), (1.6, y - .6, .9)], .42, BROWN)
    hose(s, [(8.2, 2.4, 1.2), (6.6, 1.6, 1.2), (5.8, .8, .2)], .4, BROWN)
    s.box((6, 9, 2.6), (.4, 6, 1.8), 'paint_pale', turned(-20, 'Y'))


@model()
def spark_battery(s):
    """Four ribbed insulators with ball ends on a block cut by a cross: 7, 7 and 12."""
    s.box((3.5, 3.5, .3), (7, 7, .6), RUST)
    for x in (1.95, 5.05):
        for y in (1.95, 5.05):
            s.box((x, y, 2.9), (2.7, 2.7, 4.8), BROWN)
            s.box((x, y, 5.6), (2.7, 2.7, .8), BROWN, None, .7)
            s.drum((x, y, 5.9), [(0, .9)] + [(h, r) for at in range(8) for h, r in ((.1 + at * .42, 1 - at * .07), (.28 + at * .42, 1 - at * .07), (.3 + at * .42, .62 - at * .05), (.48 + at * .42, .62 - at * .05))], 'porcelain', 16)
            s.rod([(x, y, 9.2), (x, y, 10.8)], .13, DARK, 6)
            s.stone((x, y, 11.3), (1, 1, 1), 'copper_worn', 0, 2)
            for a in around(3):
                s.rod([(x, y, 10), on_ring((x, y), a, .6, 10.6), on_ring((x, y), a, .5, 11.4)], .06, DARK, 4)
    s.drum((3.5, .7, 3), [(0, 1.1), (.3, 1.1), (.4, .8)], 'steel_rusty', 16, AHEAD)
    for turn in (35, -35):
        s.box((3.5, .4, 3), (3.4, .2, .4), 'steel_rusty', turned(turn, 'Y'))


@model()
def twin_pump(s):
    """Two capped pumps on a long plated bed among pipes and stays: 28, 14 and 11."""
    s.box((14, 7, 1.8), (26, 9.4, 3.6), DARK, None, .92)
    s.box((14, 7, 3.9), (22, 7, 1), BROWN)
    for x in (8, 20):
        s.drum((x, 7, 4), [(0, 3.4), (1, 3), (1.6, 2.2), (5, 2.2), (5.1, 2.5), (5.5, 2.5), (5.6, 2.1), (6.4, 1.9), (6.7, 1)], 'steel_rusty', 24)
        flange(s, (x, 7, 9), 2.6, RUST, None, 12)
        for z in (6, 7.4):
            s.drum((x, 7, z), [(0, 2.3), (.3, 2.3)], 'iron_pale', 24)
    for y in (2, 12):
        s.rod([(2, y, 5.6), (26, y, 5.6)], .7, 'iron_pale', 12)
        for x in (2, 14, 26):
            s.drum((x, y, 4.6), [(0, 1), (2, 1), (2.1, .7), (2.8, .7)], BROWN, 12)
            for side in (-1, 1):
                s.drum((x + side * 2, y, 5.6), [(-.2, .95), (.2, .95)], BROWN, 12, LYING)
        for at in range(9):
            x = 2.2 + at * 2.95
            s.box((x, y + (-1 if y < 7 else 1), 2), (.7, 2.8, .8), RUST, turned(52 if y < 7 else -52, 'X'))
            s.box((x, .5 if y < 7 else 13.5, .5), (.9, 1, 1), RUST)
    for x in (2, 26):
        for y in (2.6, 11.4):
            hose(s, [(x, y, 6.4), (x + (-1 if x < 14 else 1), y, 6), (x + (-1.6 if x < 14 else 1.6), y, 4), (x + (-1.6 if x < 14 else 1.6), y, 0)], .5, BROWN)
        ribs(s, (x, 4, 3), (x, 10, 3), 9, (.3, .2, 2.6), 'steel_rusty')
    for x in (12.6, 14, 15.4):
        s.rod([(x, 3, 4.8), (x, 11, 4.8)], .5, 'iron_pale', 9)


@model()
def power_block(s):
    """Four ribbed towers with copper domes round a grid: 10, 10 and 8."""
    s.box((5, 5, 2.8), (6.6, 6.6, 5.6), 'rust_brown')
    s.box((5, 5, 5.7), (5, 5, .16), 'black')
    for at in range(8):
        s.box((2.7 + at * .66, 5, 5.8), (.16, 5, .16), 'copper_worn')
        s.box((5, 2.7 + at * .66, 5.8), (5, .16, .16), 'copper_worn')
    for x in (1.8, 8.2):
        for y in (1.8, 8.2):
            s.drum((x, y, 0), [(0, 1.7), (1.4, 1.7)] + [(h, r) for at in range(5) for h, r in ((1.5 + at * .7, 1.75), (1.9 + at * .7, 1.75), (2 + at * .7, 1.45), (2.15 + at * .7, 1.45))] + [(5.4, 1.4), (5.6, 1.7), (6.2, 1.7), (7, 1.4), (7.6, .8), (7.8, .3)], 'rust_brown', 20)
            s.drum((x, y, 5.7), [(0, 1.76), (.6, 1.76), (1.3, 1.45), (1.9, .85), (2.1, .2)], 'copper_worn', 20)


@model()
def roller_bed(s):
    """Long dark rollers side by side, held in a high block at either end: 10, 20 and 4."""
    for y in (.7, 19.3):
        s.box((5, y, 2), (10, 1.4, 4), 'steel_dark')
        s.box((5, y, 3.95), (10, 1.6, .16), 'stone_dark')
    for at in range(8):
        s.rod([(.7 + at * 1.23, 1.4, 1.4), (.7 + at * 1.23, 18.6, 1.4)], .58, 'stone_dark', 12)
    s.rod([(5, 1.4, 2.1), (5, 18.6, 2.1)], .3, 'iron', 8)
    s.box((5, 10, .4), (9.8, 18, .5), 'char')


@model()
def roller_flank(s):
    """The open end of the same track: two beams on arches, a shaft across them and its wheel. 10, 12 and 4."""
    for x in (.7, 9.3):
        s.box((x, 6, 2.6), (1.1, 12, 1.1), 'steel_dark')
        s.box((x, 6, 3.2), (1.3, 12, .16), 'stone_dark')
        for y in (.5, 3.4, 6.3, 9.2, 11.6):
            s.box((x, y, 1), (.9, .8, 2.1), 'steel_dark', None, 1.3)
    for x in (.7, 9.3):
        s.box((x, 11.4, 3.1), (1.6, 1.1, 1.9), 'steel_dark')
    s.rod([(.7, 11.2, 3), (9.3, 11.2, 3)], .4, 'iron', 10)
    s.drum((3.4, 8.4, 1.9), [(-.7, 1.5), (-.6, 1.8), (-.3, 1.8), (-.3, 1.4), (.3, 1.4), (.3, 1.8), (.6, 1.8), (.7, 1.5)], 'stone_dark', 20, LYING)
    s.rod([(.7, 8.4, 1.9), (5, 8.4, 1.9)], .4, 'iron', 8)


@model()
def crane_rail(s):
    """A piece of the rail that a crane runs on: 2, 6 and 2."""
    s.box((1, 3, .14), (1.8, 6, .28), 'steel_dark')
    s.box((1, 3, 1.86), (1.8, 6, .28), 'steel_dark')
    s.box((1, 3, 1), (.3, 6, 1.6), 'steel_dark')
    ribs(s, (1, .8, 1), (1, 5.2, 1), 4, (1.3, .14, 1.5), 'stone_dark')


@model()
def welding_robot(s):
    """A rusted arm that builds cars, folded on its turntable: 6, 7 and 9."""
    s.drum((3, 4.4, 0), [(0, 2), (.4, 2), (.5, 1.7), (1.2, 1.7), (1.3, 1.3), (1.8, 1.3)], RUST, 18)
    s.box((3, 4.6, 2.6), (2.4, 2.2, 1.8), 'rust_bright', turned(20))
    for x in (2.1, 3.9):
        s.box((x, 5, 4.8), (.5, 1.2, 4.4), RUST, turned(-12, 'X'))
    s.drum((1.6, 5.3, 6.8), [(0, .9), (2.8, .9)], DARK, 12, LYING)
    s.box((3, 3.9, 7.4), (1.6, 4.4, 1.3), 'rust_bright', turned(-14, 'X'))
    s.rod([(3, 1.9, 7.9), (3, .8, 8.2), (3, .2, 8)], [.5, .34, .2], RUST, 7)
    for x in (2.6, 3.4):
        s.box((x, .1, 7.9), (.16, .7, .5), DARK)
    hose(s, [(2.2, 6, 7), (1.2, 6.6, 5), (1.4, 6, 2.6), (2.2, 5.2, 1.4)], .16, DARK)
    hose(s, [(3.8, 2.4, 8), (4.6, 3.6, 8.6), (4.4, 5.4, 7.4)], .14, 'rubber')
    s.box((4.4, 4.2, 2), (1.6, 1.2, 1), DARK, turned(-14, 'Y'))
    s.points = [Vector((6 - p.x, 7.0 - p.y, p.z)) for p in s.points]  # it reaches to the back


@model()
def welding_robot_long(s):
    """The same kind stretched out: 4, 14 and 8."""
    for x in (.8, 3.2):
        s.box((x, 9.4, .5), (1, 6, 1), RUST)
    s.box((2, 9.4, 1.6), (2.8, 3.4, 2), DARK)
    s.drum((.4, 9.4, 2.9), [(0, 1.2), (3.2, 1.2)], RUST, 14, LYING)
    s.box((2, 10.6, 4.8), (1.2, 1.3, 4.6), RUST, turned(-38, 'X'))
    s.drum((.8, 12.2, 6.4), [(0, .9), (2.4, .9)], DARK, 12, LYING)
    s.box((2, 8, 6.9), (1.7, 9, 1.4), 'rust_bright', turned(-3, 'X'))
    s.box((2, 11.8, 7.2), (2.2, 2.6, 1.4), 'stone_olive', turned(-6, 'X'))
    s.rod([(2, 3.6, 7.1), (2, 1.6, 7.2), (2, .6, 6.8)], [.6, .4, .24], RUST, 7)
    for x in (1.5, 2.5):
        s.rod([(2, 1.4, 7.1), (x, .7, 6.4), (x, .2, 5.8)], .14, DARK, 5)
    for shift in (0, .5):
        hose(s, [(1.4, 11 - shift, 7.8), (.6, 9 - shift, 6), (.6, 7 - shift, 4.6), (1.2, 5 - shift, 6.6)], .13, 'rubber')
    s.points = [Vector((4 - p.x, 14 - p.y, p.z)) for p in s.points]  # it reaches to the back


@model(('twin_rail', False), ('twin_rail_driven', True))
def twin_rail(s, driven):
    """Two low striped rails with rollers on their backs: 6, 8 and 2."""
    for x in (.7, 5.3):
        s.box((x, 4, .8), (.7, 8, 1.5), 'char')
        for at in range(8):
            s.box((x - .37, .5 + at, .8), (.05, .34, 1.7), 'yellow_faded', turned(38, 'X'))
            s.rod([(x - .35, .5 + at, 1.7), (x + .35, .5 + at, 1.7)], .28, 'steel_dark', 8)
        s.box((x, 4, .1), (1.2, 8, .16), 'steel_dark')
    if driven:
        s.drum((3, 3.2, 1.1), [(-.9, .6), (.9, .6), (1, .4), (1.6, .3)], 'copper_worn', 12, LYING)
        s.box((3, 3.2, .4), (1.8, 1.4, .7), DARK)


@model()
def roller_table(s):
    """A narrow table of rollers: 3, 6 and 3."""
    for x in (.3, 2.7):
        s.box((x, 3, 2.7), (.24, 6, .6), 'wood_brown')
        for y in (.4, 5.6):
            s.box((x, y, 1.3), (.22, .22, 2.6), DARK)
    for at in range(8):
        s.rod([(.4, .5 + at * .72, 2.75), (2.6, .5 + at * .72, 2.75)], .22, 'copper_worn', 8)


@model()
def roller_curve(s):
    """The same round a corner: 7, 7 and 3."""
    for radius in (2.6, 6.6):
        s.rod([on_ring((7, 7), math.pi + a * math.pi / 20, radius, 2.7) for a in range(11)], .2, 'wood_brown', 5)
        for a in (0, 5, 10):
            foot = on_ring((7, 7), math.pi + a * math.pi / 20, radius)
            s.rod([foot, foot + Vector((0, 0, 2.7))], .14, DARK, 5)
    for at in range(13):
        angle = math.pi + (at + .5) / 13 * math.pi / 2
        s.rod([on_ring((7, 7), angle, 2.7, 2.7), on_ring((7, 7), angle, 6.5, 2.7)], [.16, .26], 'copper_worn', 8)


@model()
def bottle_crate(s):
    """A crate with a few old bottles left in it: 2, 3 and 2."""
    for x in (.1, 1.9):
        s.box((x, 1.5, .55), (.14, 3, 1.1), 'wood_grey')
    for y in (.08, 2.92):
        s.box((1, y, .55), (1.8, .14, 1.1), 'wood_grey')
    s.box((1, 1.5, .08), (1.8, 2.8, .14), 'wood_brown')
    s.box((1, 1.5, .5), (.08, 2.8, .7), 'wood_brown')
    for x in (.35, .75, 1.25, 1.65):
        for y in (.5, 1, 1.5, 2, 2.5):
            if s.chance.random() < .62:
                s.drum((x, y, .15), [(0, .17), (.7, .17), (1, .08), (1.35, .07), (1.4, .09)], 'char' if s.chance.random() < .7 else 'yellow_faded', 8)


@model(('pallet', 0), ('pallet_broken_a', 2), ('pallet_broken_b', 3))
def pallet(s, broken):
    """A flat pallet of boards, some of them broken: 6, 6 and 1."""
    for y in (.3, 3, 5.7):
        s.box((3, y, .4), (6, .5, .5), 'wood_brown')
        s.box((3, y, .08), (6, .7, .14), 'wood_grey')
    gone = s.chance.sample(range(1, 7), broken)
    for at in range(8):
        x = .38 + at * .75
        if at not in gone:
            s.box((x, 3, .74), (.66, 6, .16), 'wood_grey', turned(s.chance.uniform(-1, 1)))
            continue
        cut = s.chance.uniform(1.2, 3)
        s.box((x, cut / 2, .74), (.66, cut, .16), 'wood_grey', turned(s.chance.uniform(-4, 4)))
        s.box((x, 6 - cut / 3, .74), (.66, cut * .66, .16), 'wood_grey', turned(s.chance.uniform(-6, 6)))


@model()
def tank_rack(s):
    """Six riveted tanks lying in a frame between two great bent pipes: 30, 15 and 11."""
    for x in (8.4, 14.6, 20.8):
        for z in (2.6, 7):
            s.drum((x, 13.8, z), [(0, 1), (.4, 1.7), (.9, 2.1), (11.6, 2.1), (12.2, 1.6), (12.6, .6)], 'steel_rusty', 20, AHEAD)
            for y in (3.4, 7, 11):
                s.drum((x, y, z), [(-.2, 2.2), (.2, 2.2)], BROWN, 20, AHEAD)
            s.rod([(x + math.cos(a) * .7, .9, z + math.sin(a) * .7) for a in around(12) + [math.tau]], .1, BROWN, 5, False)
            s.rod([(x, .9, z), (x, 2, z)], .16, BROWN, 6)
    for x in (5.6, 23.6):
        for y in (2, 13):
            s.box((x, y, 5), (.7, .7, 10), DARK)
    for y in (2, 13):
        s.box((14.6, y, 9.8), (18.6, .6, .7), DARK)
    for x in (5.6, 11.6, 17.6, 23.6):
        s.box((x, 7.5, 9.8), (.6, 11, .6), DARK)
    for at in range(3):
        left = 5.6 + at * 6
        for step in range(12):
            s.rod([(left + step * .5, 2.2, 10.1), (left + 6 - .01 * step, 2.2 + (12 - step) * .9, 10.1)], .05, 'steel_rusty', 3, False)
            s.rod([(left + 6 - step * .5, 2.2, 10.1), (left, 2.2 + (12 - step) * .9, 10.1)], .05, 'steel_rusty', 3, False)
    for x, way in ((3.2, -1), (26, 1)):
        s.box((x, 6, 3.4), (3.6, 6, 5.4), BROWN, None, .8)
        hose(s, [(x, 5, 4.4), (x + way * 1.6, 4.6, 4.2), (x + way * 2.4, 4, 2.6), (x + way * 2.4, 3.6, .3)], 1.5, 'steel_rusty')
        flange(s, (x + way * 2.4, 3.6, 0), 2, BROWN, None, 10)
        hose(s, [(x, 9, 5.6), (x, 1.4, 5.2), (x, 1, 2), (x, 1.2, 0)], .4, 'steel_rusty')


@model()
def boiler_box(s):
    """A square boiler with a gauge board and a bent pipe: 8, 8 and 7."""
    s.box((4, 4.4, 2.8), (6.4, 6.4, 5.6), 'steel_rusty', None, .96)
    s.box((4, 7.4, 6), (5, .4, 2), 'rust_dark')
    for x in (2.6, 4, 5.4):
        s.drum((x, 7.2, 6.2), [(0, .5), (.14, .5)], 'porcelain_grey', 12, AHEAD)
    s.drum((7.2, 5.4, 3.4), [(0, 1.6), (.7, 1.8), (.8, 1)], DARK, 16, LYING)
    for y in (2, 3.4):
        hose(s, [(7, y, 3.4), (7.8, y - .4, 3.4), (7.9, y - .8, 2), (7.9, y - .8, 0)], .34, RUST)
    for x in (1.6, 3, 4.6):
        hose(s, [(x, 7, 5.8), (x - .6, 3, 5.9), (x - .8, .9, 4.6), (x - .4, .7, 1.2)], .1, 'paint_pale')
    s.box((4, 1.1, 1.8), (3, .14, 2.2), DARK)


@model(('chemical_vat', False), ('chemical_vat_burst', True))
def chemical_vat(s, burst):
    """A tall steel vessel in a stand, with coiled pipes: 9, 7 and 20."""
    spot = Vector((5, 3.6, 0))
    walls = [(3.4, .9), (4.4, 1), (4.6, 1.6), (6.4, 2.7), (6.6, 2.9), (6.9, 2.9), (13, 2.9), (13.1, 3.05), (13.6, 3.05), (13.7, 2.9), (15, 2.9)]
    if burst:
        s.drum(spot, walls, 'steel_dark', 26)
        grid = [[spot + on_ring((0, 0), math.tau * c / 26, 2.9 - .12 * r * (c % 5 == 0), 15 + r * (.75 + .35 * math.sin(c * 1.9) + .25 * math.sin(c * .7))) for c in range(27)] for r in range(5)]
        s.sheet(grid, .12, 'steel_dark', {(r, c) for r in (2, 3) for c in range(26) if s.chance.random() < .22})
        s.rod([spot + Vector((1.4, .6, 14)), spot + Vector((1.9, 1, 19.6))], .13, 'copper_worn', 5)
    else:
        s.drum(spot, walls + [(18.6, 2.9), (18.7, 3.05), (19.2, 3.05), (19.4, 2.9), (19.5, .3)], 'steel', 26)
        s.drum(spot + Vector((1, 1, 19.5)), [(0, .5), (.4, .5), (.5, .2)], RUST, 10)
        s.drum(spot + Vector((0, 0, 19.44)), [(0, 2.7), (.05, 2.7)], 'paint_white', 24)
    for x, y in ((1, .9), (1, 6.3), (8.6, .9), (8.6, 6.3)):
        s.box((x, y, 4.6), (.9, .7, 9), 'iron_pale')
        s.box((x, y, .12), (1.4, 1.2, .24), 'iron_pale')
        for z in (7, 7.8, 8.6):
            s.stone((x, y - .36, z), (.22, .16, .22), DARK, 0, 1)
        s.box((x + (.8 if x < 5 else -.8), y, 7.6), (1.8, .4, .5), 'iron_pale')
    for a in around(9):
        s.rod([on_ring(spot, a, 1.4, 3.6), on_ring(spot, a, 1.9, 1.8), on_ring(spot, a, 1.9, 0)], .1, 'steel_rusty', 5)
    s.rod([on_ring(spot, a, 1.9, 1.7) for a in around(18) + [math.tau]], .12, 'steel_rusty', 5, False)
    for at, (x, z) in enumerate(((-1.1, 10.4), (.6, 9.8), (1.1, 7.6), (-.2, 7.2))):
        s.rod([(spot.x + x + math.cos(a) * .7, .62, z + math.sin(a) * .7) for a in around(14) + [math.tau]], .12, 'porcelain', 5, False)
    for x in (-.6, -.2):
        hose(s, [(x + 1, 6.6, 9), (x + .6, 5.6, 8.8), (x + .7, 4.6, 5), (x + .9, 3.4, 1), (3, 3, .4)], .13, 'cloth_red')


@model(('great_furnace', 26, 8), ('great_furnace_wide', 25, 13))
def great_furnace(s, long, deep):
    """A long riveted oven, round above, with bent pipes at its ends: 26, 8 and 10, or 25 and 13."""
    middle, half = deep / 2, deep / 2 - .6
    s.box((long / 2, middle, .7), (long - 7, deep, 1.4), DARK)
    rings = [[(x, middle + math.cos(a) * half * r, 1.2 + math.sin(a) * 6 * r) for a in (math.pi * i / 14 for i in range(15))] for x, r in ((4.4, .86), (5, 1), (long - 5, 1), (long - 4.4, .86))]
    s.sheet(rings, .3, RUST)
    for x in (4.5, long - 4.5):
        s.box((x, middle, 3.4), (.4, deep - 2, 4.6), DARK, None, .9)
    for at in range(8):
        x = 5.4 + at * (long - 10.8) / 7
        s.rod([(x, middle + math.cos(a) * (half + .15), 1.2 + math.sin(a) * 6.15) for a in (math.pi * i / 14 for i in range(15))], .22, DARK, 5)
        s.drum((x + .9, middle - half * .8, 4.6), [(0, .7), (.3, .7), (.4, .4)], 'rust_bright', 12, turned(52, 'X'))
    s.box((long * .55, .7, 3), (4, .3, 2.6), 'black', turned(-16, 'X'))
    ribs(s, (long * .55 - 1.8, .6, 3), (long * .55 + 1.8, .6, 3), 8, (.16, .3, 2.6), 'steel_rusty', turned(-16, 'X'))
    s.box((long * .55, middle + .6, 7.8), (9, 1.8, 1), 'steel_rusty')
    s.box((long - 6, middle + .8, 8.2), (2.2, 2.2, 3.6), DARK)
    for x, way in ((3.2, -1), (long - 3.2, 1)):
        hose(s, [(x + way * -1.2, middle, 3.2), (x + way * .6, middle, 3.2), (x + way * 1.3, middle, 2), (x + way * 1.4, middle, .2)], 1.8, 'steel_rusty')
        flange(s, (x + way * 1.4, middle, 0), 2.1, RUST, None, 10)
    s.drum((2.8, deep - 1.6, 0), [(0, 1), (4.6, 1), (4.7, 1.5), (5.4, 1.5)], DARK, 14)
    fan(s, (2.8, deep - 1.6, 5.4), 1.4, RUST)
    for at in range(16):
        s.rod([(6 + at * .8, 2, 7.1), (6 + at * .8, 2.4, 7.9)], .1, DARK, 4)


@model()
def small_furnace(s):
    """A sloped oven with a perforated lid and a fat elbow behind it: 12, 12 and 6."""
    s.box((7, 5.6, 2.4), (9, 9, 4.6), RUST, None, .8)
    s.box((7, 5.6, 5), (5.6, 5.6, .3), DARK)
    for x in range(6):
        for y in range(6):
            s.stone((4.9 + x * .84, 3.5 + y * .84, 5.16), (.4, .4, .1), 'black', 0, 1)
    ribs(s, (3.4, 1.2, 2.4), (10.6, 1.2, 2.4), 11, (.3, .4, 4), DARK, turned(-11, 'X'))
    hose(s, [(5, 9.6, 3.4), (3.4, 10.6, 3.6), (1.8, 10.4, 2.4), (1.6, 10, .2)], 1.4, 'steel_rusty')
    flange(s, (1.6, 10, 0), 1.7, RUST)
    s.drum((1.8, 4, 0), [(0, .9), (2.8, .9), (2.9, 1.5), (3.6, 1.5)], DARK, 14)
    fan(s, (1.8, 4, 3.6), 1.4, RUST)
    s.box((7.6, 9.6, 5.2), (5, 1, 1), 'steel_rusty')
    for x in (2.8, 11.6):
        hose(s, [(x, 2.6, 3), (x + (.5 if x > 6 else -.5), 1.4, 2.8), (x + (.4 if x > 6 else -.4), 1, .1)], .26, DARK)


@model(('log_long', 24, .95), ('log_thin', 17, .7), ('log_short', 4, .8))
def log(s, long, thick):
    """One felled trunk with its bark on and a torn end."""
    log_at(s, (1, 0, thick), (1, long, thick), thick)


def log_at(s, start, end, thick, stuff='bark_grey'):
    start, end = Vector(start), Vector(end)
    path = [start.lerp(end, at / 8) + Vector((s.chance.uniform(-.12, .12), 0, s.chance.uniform(-.06, .06))) for at in range(9)]
    s.rod(path, [thick * s.chance.uniform(.88, 1.03) for _ in path], stuff, 11)
    way = (end - start).normalized()
    turn = Vector((0, 0, 1)).rotation_difference(way).to_matrix()
    s.drum(path[-1], [(-.02, thick * .84), (.05, thick * .8)], 'wood_orange', 11, turn)
    s.drum(path[0], [(-.05, thick * .8), (.02, thick * .84)], 'wood_orange', 11, turn)
    for _ in range(int((end - start).length / 5)):
        root = start.lerp(end, s.chance.uniform(.1, .9))
        a = s.chance.uniform(0, math.tau)
        out = turn @ Vector((math.cos(a), math.sin(a), 0))
        s.rod([root + out * thick * .8, root + out * thick * 1.3 + way * .2], [thick * .26, thick * .16], stuff, 6)


@model()
def log_pile(s):
    """Felled trunks heaped up: 11, 19 and 7."""
    for layer, xs in enumerate(((1.6, 4, 6.4, 8.8), (2.8, 5.2, 7.6), (4, 6.4))):
        for x in xs:
            shift = s.chance.uniform(0, 1.6)
            log_at(s, (x + s.chance.uniform(-.3, .3), shift, 1.1 + layer * 1.95), (x + s.chance.uniform(-.3, .3), 19 - s.chance.uniform(0, 1.6), 1.1 + layer * 1.95), s.chance.uniform(1, 1.2))
    log_at(s, (.4, 2, .6), (.9, 9, .6), .6)
    log_at(s, (10.4, .6, .8), (10, 8, .8), .8)


@model(('steel_rods', 20), ('steel_rods_long', 30))
def steel_rods(s, long):
    """A bundle of rods tied three times with wire: 4 wide and high."""
    for ring, count in enumerate((1, 6, 12, 18)):
        for a in around(count, ring * .2):
            x, z = 2 + math.cos(a) * ring * .55, 2 + math.sin(a) * ring * .55
            s.rod([(x, s.chance.uniform(0, .35), z), (x + s.chance.uniform(-.06, .06), long - s.chance.uniform(0, .35), z)], .25, 'rust_brown' if at_odd(ring, a) else 'steel_dark', 6)
    for y in (long * .12, long * .5, long * .88):
        s.rod([(2 + math.cos(a) * 1.98, y, 2 + math.sin(a) * 1.98) for a in around(20) + [math.tau]], .14, RUST, 5, False)


def at_odd(ring, angle):
    return (ring + round(angle * 3)) % 3 == 0


@model(('steel_slabs', 20), ('steel_slabs_long', 30), ('steel_slabs_short', 10))
def steel_slabs(s, long):
    """Two flat billets, one on the other: 4 wide and 2 high."""
    for z in (.5, 1.5):
        s.box((2 + s.chance.uniform(-.1, .1), long / 2, z), (3.8, long - .2, .94), 'rust_brown', turned(s.chance.uniform(-.4, .4)))


@model(('vat_crane', 6, 4), ('vat_crane_narrow', 4, 4), ('vat_crane_leg', 1, 4))
def vat_crane(s, wide, deep):
    """A truss on heavy shoes that carries the vats of a steel mill: 6 high."""
    for y in (.3, deep - .3):
        for x in {.35, wide - .35}:
            s.box((x, y, 3), (.5, .5, 6), RUST)
        if wide > 1:
            for z in (.9, 3.4, 5.7):
                s.box((wide / 2, y, z), (wide, .34, .4), RUST)
            s.rod([(.4, y, 1), (wide - .4, y, 3.4)], .16, DARK, 5)
            s.rod([(.4, y, 5.6), (wide - .4, y, 3.4)], .16, DARK, 5)
    for x in {.35, wide - .35}:
        for z in (3.4, 5.7):
            s.box((x, deep / 2, z), (.34, deep, .4), RUST)
        s.rod([(x, .4, 3.4), (x, deep - .4, 5.6)], .16, DARK, 5)
        s.box((x, deep / 2, 1.2), (.7, deep * .86, 2.2), 'steel_dark')
        s.stone((x - .3, deep / 2, 1.4), (.3, .9, .9), DARK, 0, 1)
    s.box((wide / 2, deep / 2, .25), (wide, deep * .6, .5), 'steel_dark')


@model(('floor_fan', False), ('floor_fan_broken', True))
def floor_fan(s, broken):
    """A fan under a grille in a floor: 6, 6 and 1."""
    fan(s, (3, 3, 0), 2.95, RUST, DARK)
    for ring in (.8, 1.5, 2.2):
        s.rod([on_ring((3, 3), a, ring, .72) for a in around(24)[:14 if broken else 24] + ([] if broken else [math.tau])], .07, RUST, 4, False)
    for a in around(12)[::2 if broken else 1]:
        s.rod([on_ring((3, 3), a, .2, .72), on_ring((3, 3), a, 2.6, .72)], .07, RUST, 4, False)


@model()
def press_foot(s):
    """The long rusted foot of a press, round at its end: 3, 12 and 4."""
    side = [(0, 0), (.2, 1.2), (1, 2.6), (2.4, 3.6), (4, 4), (12, 4)]
    grid = [[(x, y, z) for y, z in side] for x in (.1, 2.9)]
    s.sheet(grid, .2, RUST)
    for x in (.15, 2.85):
        for (y0, z0), (y1, z1) in zip(side, side[1:]):
            first = s.add([(x, y0, 0), (x, y1, 0), (x, y1, z1), (x, y0, z0)])
            s.face(range(first, first + 4) if x > 1 else reversed(range(first, first + 4)), RUST, [(y0 * .25, 0), (y1 * .25, 0), (y1 * .25, z1 * .25), (y0 * .25, z0 * .25)])
    s.box((1.5, 11.9, 2), (2.8, .2, 4), RUST)


@model(('chute', False), ('chute_on_frame', True))
def chute(s, frame):
    """A slanting steel trough: 6, 4 and 4."""
    tilt = turned(-24, 'Y')
    s.box((3, 2, 2.2), (6.2, 2, .2), 'steel_dark', tilt)
    for y, lean in ((.7, 48), (3.3, -48)):
        s.box((3, y, 2.7), (6.2, 1.5, .2), 'steel_dark', tilt @ turned(-lean, 'X'))
    if frame:
        for x, high in ((.5, 1), (5.5, 3)):
            for y in (.4, 3.6):
                s.rod([(x, y, 0), (x, y, high)], .16, DARK, 6)
            s.rod([(x, .4, .3), (x, 3.6, .3)], .14, DARK, 6)
        for y in (.4, 3.6):
            s.rod([(.5, y, .3), (5.5, y, 2.4)], .13, DARK, 5)


@model()
def pipe_junction(s):
    """A great tee of stone pipe with bolted rings at its three ends: 18, 16 and 9."""
    pale, ring = 'stone_tan', 'paint_pale'

    def hollow(foot, long, turn):
        s.drum(foot, [(.02, 3), (0, 4), (long, 4), (long - .02, 3), (long - 2.6, 2.95), (long - 2.62, .05)], pale, 30, turn)

    hollow((9, 11, 4.4), 9, LYING)
    hollow((9, 11, 4.4), 9, turned(-90, 'Y'))
    hollow((9, 11, 4.4), 10.6, AHEAD)
    for spot, turn in (((18, 11, 4.4), LYING), ((0, 11, 4.4), turned(-90, 'Y')), ((9, .4, 4.4), AHEAD)):
        spot = Vector(spot)
        s.drum(spot, [(-1.7, 4.05), (-1.6, 4.4), (-.1, 4.4), (0, 4.3), (.02, 3.1), (-.6, 2.9)], ring, 30, turn)
        s.drum(spot, [(-2.4, 2.9), (-2.35, 2.9)], 'rust_red', 24, turn)
        for a in around(16):
            s.stone(spot + turn @ on_ring((0, 0), a, 4.4, -.85), (.6, .6, .6), pale, 0, 1)
    s.box((5.2, 5.2, 1.4), (3, 3, 2.8), pale, turned(45), .3)
    s.box((12.8, 5.2, 1.4), (3, 3, 2.8), pale, turned(45), .3)


@model()
def oil_store(s):
    """A great painted oil tank in a walled basin: 22, 22 and 19."""
    for x, y, wide, deep in ((11, .6, 22, 1.2), (11, 21.4, 22, 1.2), (.6, 11, 1.2, 22), (21.4, 11, 1.2, 22)):
        s.box((x, y, 2.4), (wide, deep, 4.8), 'concrete_grey')
    s.box((11, 11, .1), (20, 20, .2), 'char')
    s.drum((11, 11, .2), [(0, 7.4), (.1, 7.5), (13.4, 7.5), (13.5, 7.4), (14.8, 6.6), (15.8, 5), (16.4, 2.6), (16.6, .4)], 'paint_white', 40)
    for z in (4.6, 9.2, 13.3):
        s.drum((11, 11, z), [(0, 7.6), (.3, 7.6)], RUST, 40)
    for _ in range(70):
        a, z = s.chance.uniform(0, math.tau), 13 * s.chance.random() ** 1.6 + .6
        s.box(on_ring((11, 11), a, 7.5, z), (.09, s.chance.uniform(.6, 2.2), s.chance.uniform(.5, 1.8)), s.chance.choice((RUST, 'rust_bright', 'steel_rusty')), turned(math.degrees(a)))
    s.drum((11, 11, 16.6), [(0, 1.5), (.7, 1.5), (.8, 1.8), (1.2, 1.8)], BROWN, 18)
    hose(s, [(11, 10, 17.4), (7.6, 6.6, 17.2), (5.2, 4.2, 15.6), (4.6, 3.6, 12), (4.6, 3.6, .4)], .42, 'stone_tan')
    s.rod([(18.2, 13, 13), (20.4, 14, 13.4), (20.4, 14, 9), (21.6, 14.4, 9.4)], .24, 'stone_tan', 6)
    for y in (12.6, 14):
        s.rod([(18.8, y, .2), (18.6, y, 6)], .3, 'stone_tan', 7)
