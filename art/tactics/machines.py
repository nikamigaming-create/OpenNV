"""The machines of the robots in Fallout Tactics: cold chambers, sensors, tables that thaw sleepers, arms and generators."""
import math

from mathutils import Vector

from landmarks import around, on_ring
from scenery import model
from shapes import turned

GREY, DARK, BROWN, BRIGHT = 'concrete_grey', 'steel_rusty', 'barrel_brown', 'iron_pale'


def hose(s, path, thick, stuff=DARK, rings=0):
    """A pipe that bends softly through its points, with collars on it when asked."""
    path = [Vector(p) for p in path]
    soft = []
    for at in range(len(path) - 1):
        a, b, c, d = path[max(at - 1, 0)], path[at], path[at + 1], path[min(at + 2, len(path) - 1)]
        for step in range(4):
            t = step / 4
            soft.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    soft.append(path[-1])
    s.rod(soft, thick, stuff, 8)
    for at in range(rings):
        i = max(1, round((at + .5) / rings * (len(soft) - 1)))
        way = (soft[i] - soft[i - 1]).normalized() * .12
        s.rod([soft[i] - way, soft[i] + way], thick * 1.35, stuff, 8)


def screen(s, middle, wide, high, turn=None, glow='screen_blue', frame=BRIGHT):
    """A small lit screen in its frame. It looks along -Y."""
    turn = turn or turned(0)
    middle = Vector(middle)
    s.box(middle, (wide, .2, high), frame, turn)
    s.box(middle + turn @ Vector((0, -.1, 0)), (wide * .76, .06, high * .7), glow, turn)


def ribs(s, start, end, count, size, stuff, turn=None):
    start, end = Vector(start), Vector(end)
    for at in range(count):
        s.box(start.lerp(end, at / max(1, count - 1)), size, stuff, turn)


@model()
def cold_chamber(s):
    """An upright cold chamber with a slanting glass lid: 8, 4 and 10."""
    s.box((4, 3.3, 5), (8, 1.3, 10), GREY)
    s.box((4, 2, .4), (7.8, 3.6, .8), DARK)
    for x in (.7, 7.3):
        s.box((x, 1.9, 5), (1.3, 2.4, 9.6), GREY, None, .94)
        s.rod([(x, .6, .8), (x, .6, 7.4), (x, 1.4, 9)], .34, DARK, 8)
        for z in (1.4, 4.2, 7):
            s.drum((x, .6, z), [(0, .46), (.4, .46)], BRIGHT, 10)
    s.box((4, 1.8, 4.2), (5.2, .5, 6.4), 'paint_pale', turned(-10, 'X'))
    s.box((4, 1.35, 7.4), (5, .16, 2.2), 'blue_steel', turned(-32, 'X'))
    s.box((4, 2, 9.2), (6, 2.6, 1), BRIGHT, turned(-14, 'X'))
    ribs(s, (2.2, 1.1, 8.9), (5.8, 1.1, 8.9), 4, (.2, .9, .3), BRIGHT)
    ribs(s, (2, .5, .95), (6, .5, .95), 9, (.16, 1, .3), BRIGHT)
    ribs(s, (1.9, 1.3, 2.2), (6.1, 1.3, 2.2), 6, (.2, .3, 1.6), GREY, turned(-10, 'X'))
    screen(s, (1.4, .55, 5), .9, .7, turned(-20, 'X'))


@model()
def cold_locker(s):
    """A smaller cold chamber with a ribbed lid and hoses on its door: 7, 4 and 10."""
    s.box((3.5, 2.6, 4.2), (6.6, 2.6, 8.4), BROWN)
    s.box((3.5, 2.6, .3), (7, 3.4, .6), DARK)
    lid = turned(-38, 'X')
    s.box((3.5, 1.9, 8.4), (5.2, .4, 3.4), 'stone', lid)
    ribs(s, (1.3, 1.7, 8.5), (5.7, 1.7, 8.5), 11, (.14, .3, 3.2), BRIGHT, lid)
    for x in (.5, 6.5):
        s.box((x, 1.9, 8.4), (.7, .8, 3.8), 'copper_worn', lid)
        s.rod([(x, 1, .4), (x, 1, 7)], .3, DARK, 8)
        for z in (1.2, 3.6, 6):
            s.box((x, 1, z), (.8, .8, .5), BRIGHT)
    s.box((3.5, 1.2, 3.8), (4.6, .3, 6), DARK)
    for z in (1.6, 3.6, 5.6):
        s.box((3.5, 1, z), (4.8, .3, .3), BROWN)
    hose(s, [(1.6, .9, 6.4), (3, .6, 5.6), (4.8, .6, 5.8), (5.4, .8, 4.2)], .2)
    hose(s, [(1.6, .9, 1.2), (2.6, .5, 2.6), (4.2, .5, 1.6), (5.6, .8, 2.4)], .2)
    screen(s, (3.4, .8, 3.9), 1, .7)


@model()
def wall_cabinet(s):
    """A tall steel cabinet that stands against a wall, with pipes at its sides: 8, 4 and 11."""
    s.box((4, 2.4, 5.4), (6.6, 2.8, 10.4), DARK)
    s.box((4, 2.2, .7), (8, 3.6, 1.4), BRIGHT, None, .94)
    s.box((4, 2.2, 10.3), (7.8, 3.6, 1.2), BRIGHT, None, .9)
    s.box((4, 1.6, 10.95), (5, 2.2, .14), 'char')
    ribs(s, (1.8, 1.6, 11), (6.2, 1.6, 11), 9, (.16, 2.2, .14), BROWN)
    s.box((4, .9, 5.6), (4.6, .4, 7.6), BROWN)
    for z in (2.6, 4.6, 6.6, 8.6):
        s.box((4, .66, z), (4, .24, 1.3), DARK, None, .94)
        s.box((4, .5, z + .1), (2.8, .16, .24), BRIGHT)
    ribs(s, (3, .55, 5.6), (5, .55, 5.6), 6, (.18, .3, .9), BRIGHT)
    for at, y in enumerate((1.2, 2, 2.8)):
        hose(s, [(.6, y, 9.6), (.25, y, 8.6), (.3, y, 5), (.5, y, 2)], .26, BRIGHT if at % 2 else DARK)
    for z, high in ((2.6, 2.2), (6.4, 2.6)):
        s.rod([(7.5, 1.2, z), (7.5, 1.2, z + high)], .36, 'copper_worn', 10)
        s.rod([(7.5, 1.2, z - .5), (7.5, 1.2, z + high + .5)], .2, BRIGHT, 8)
    s.box((7.4, 1, 1.9), (1.2, 1.4, 1), BRIGHT, turned(20, 'X'))


@model()
def storage_tower(s):
    """A tower of cold shelves under a grille, on a floor plate: 8, 9 and 12."""
    s.box((4, 4.5, .15), (8, 9, .3), DARK)
    s.box((4, 5.2, 5.6), (5.4, 6, 11), BROWN)
    s.box((4, 5.2, 11.3), (5.8, 6.4, .8), BRIGHT, None, .9)
    s.box((4, 5.2, 11.75), (4.2, 4.6, .12), 'char')
    ribs(s, (2.2, 5.2, 11.8), (5.8, 5.2, 11.8), 8, (.16, 4.6, .14), BROWN)
    s.box((4, 1.9, 4.4), (4.4, 1.6, 8.2), 'char')
    for at in range(14):
        s.box((4, 1.7, .8 + at * .58), (4.6, 2, .2), DARK)
    s.stone((4, 1.8, 8.6), (3.4, 2, 2.4), 'brass', 0, 2)
    for x in (1.7, 6.3):
        hose(s, [(x, 1.2, .3), (x, 1.2, 7), (x * .7 + 1.2, 1.2, 9.4), (4, 1.6, 10.4)], .42, DARK, 5)
    for y in (3.6, 5, 6.4):
        hose(s, [(1.1, y, 9.6), (.6, y, 8), (.7, y, 5), (1.2, y, 4)], .26)
        hose(s, [(6.9, y, 9.6), (7.4, y, 8), (7.3, y, 5), (6.8, y, 4)], .26)
    for y in (2.8, 7.4):
        s.box((7.1, y, 1.6), (1.3, 1.1, 2.4), BRIGHT, turned(12, 'Y'))
        s.box((.9, y, 1.6), (1.3, 1.1, 2.4), BRIGHT, turned(-12, 'Y'))
    s.box((6.9, 5, 9.8), (1.4, 2, 2.4), BRIGHT, turned(-24, 'Y'), .8)


def dish(s, middle, radius, way, stuff, rim):
    """A hollow plate that listens along the way."""
    middle, way = Vector(middle), Vector(way).normalized()
    turn = Vector((0, 0, 1)).rotation_difference(way).to_matrix()
    s.drum(middle, [(-.3, radius * .3), (0, radius * .8), (.22, radius), (.3, radius), (.12, radius * .75), (0, radius * .2)], stuff, 18, turn)
    s.drum(middle, [(.16, radius * 1.03), (.3, radius * 1.05)], rim, 18, turn)


@model(('sensor_dome_grey', DARK, BRIGHT), ('sensor_dome_brown', 'iron_brown', 'copper_worn'))
def sensor_dome(s, stuff, bright):
    """A domed head on a column, with plates that listen all round and thin masts: 8, 8 and 10."""
    s.box((4, 4, .2), (5.6, 5.6, .4), stuff, None, .94)
    s.drum((4, 4, .3), [(0, 2.2), (.4, 1.9), (.8, 1.4), (3.4, 1.3), (3.8, 1.8)], stuff, 12)
    for a in around(4, .4):
        hose(s, [on_ring((4, 4), a, 2.4, .4), on_ring((4, 4), a, 1.7, 1.2), on_ring((4, 4), a + .3, 1.6, 2.8), on_ring((4, 4), a, 1.5, 4)], .22, bright)
    s.drum((4, 4, 4), [(0, 1.7), (.5, 2.5), (1.2, 2.9), (1.9, 2.8), (2.5, 2.3), (2.9, 1.7), (3.1, .9)], bright, 24)
    s.drum((4, 4, 5), [(0, 3), (.34, 3)], stuff, 24)
    s.drum((4, 4, 6.8), [(0, 1.2), (.4, 1.1), (.5, .6)], stuff, 14)
    for a in around(8):
        s.rod([on_ring((4, 4), a, r, z) for r, z in ((2.95, 5.2), (2.8, 6), (2.3, 6.6), (1.4, 7.1))], .13, stuff, 5)
    for a in around(6, .5):
        dish(s, on_ring((4, 4), a, 3.2, 4.4), 1.15, (math.cos(a), math.sin(a), .1), stuff, bright)
        s.rod([on_ring((4, 4), a, 2.6, 6.2), on_ring((4, 4), a, 2.6, 8.4 + s.chance.uniform(-.4, .5))], [.08, .025], stuff, 5)
    s.rod([(4, 4, 7), (4, 4, 10)], [.12, .03], stuff, 6)


@model(('sensor_field_grey', DARK, BRIGHT), ('sensor_field_brown', 'iron_brown', 'copper_worn'))
def sensor_field(s, stuff, bright):
    """A wide low dome in a square pit, with masts round it: 14, 14 and up to 9."""
    for x, y, wide, deep in ((7, .4, 14, .8), (7, 13.6, 14, .8), (.4, 7, .8, 14), (13.6, 7, .8, 14)):
        s.box((x, y, .3), (wide, deep, .6), stuff)
    s.box((7, 7, .06), (13, 13, .12), 'char')
    s.drum((7, 7, .1), [(0, 4.6), (.5, 4.7), (1.2, 4.6), (1.3, 4.2), (2.2, 3.7), (3, 2.7), (3.5, 1.5), (3.6, .8)], bright, 28)
    for a in around(16):
        s.rod([on_ring((7, 7), a, r, z) for r, z in ((4.25, 1.6), (3.8, 2.4), (2.8, 3.2), (1.5, 3.7))], .13, stuff, 4)
    s.drum((7, 7, 3.4), [(0, 1.1), (.4, 1), (.6, .5)], stuff, 14)
    for a in around(4, .5):
        hose(s, [on_ring((7, 7), a, 5.4, .3), on_ring((7, 7), a, 4.6, 2), on_ring((7, 7), a, 2.8, 4), on_ring((7, 7), a, .8, 4.2)], .26, stuff)
    for a in around(4):
        dish(s, on_ring((7, 7), a, 5.2, 1.3), 1.1, (math.cos(a), math.sin(a), .35), stuff, bright)
    for at, a in enumerate(around(8, .39)):
        foot = on_ring((7, 7), a, 6.2 if at % 2 else 5.6)
        s.drum(foot, [(0, .5), (.3, .4), (1.4, .22), (1.5, .12)], stuff, 8)
        s.rod([foot + Vector((0, 0, 1)), foot + Vector((0, 0, 5.2 if at % 2 else 4.4))], [.1, .03], stuff, 5)
    s.rod([(7, 7, 3.6), (7, 7, 6.6)], [.14, .03], stuff, 5)


@model(('sensor_tower_grey', DARK, BRIGHT), ('sensor_tower_brown', 'iron_brown', 'paint_pale'))
def sensor_tower(s, stuff, bright):
    """A heavy many-sided head on a jointed foot, with a barrel before it: 10, 7 and 10."""
    s.box((6, 3.5, .15), (7, 7, .3), stuff)
    s.box((6, 3.5, 1.5), (4.6, 5, 2.6), stuff, None, .82)
    ribs(s, (4.6, 1, 1.4), (7.4, 1, 1.4), 4, (.5, .4, 2), bright)
    s.box((6, 3.5, 3.1), (3, 3.4, .8), bright)
    s.drum((6, 6, 6.2), [(0, 1.8), (.6, 2.6), (4.4, 2.6), (5, 1.8)], stuff, 8, turned(90, 'X'))
    for a in around(8, math.tau / 16):
        s.rod([(6 + math.cos(a) * 2.7, .9, 6.2 + math.sin(a) * 2.7), (6 + math.cos(a) * 2.7, 6.1, 6.2 + math.sin(a) * 2.7)], .2, bright, 5)
    dish(s, (6.4, .8, 6.6), 1.4, (.1, -1, .1), stuff, bright)
    dish(s, (8.6, 3.4, 5.6), 1.2, (1, 0, 0), stuff, bright)
    dish(s, (4.2, 2.4, 7.8), 1.1, (-.8, -.2, .7), stuff, bright)
    s.box((2.9, 3.2, 5.2), (2.6, 2, 1.9), stuff)
    s.drum((1.8, 3.2, 5.2), [(0, 1.1), (.5, 1.1), (.6, .7), (1.6, .7)], bright, 12, turned(-90, 'Y'))
    s.box((6, 3.6, 9), (3.4, 2, .8), stuff)
    s.box((5.2, 2.8, 9.5), (1.4, .9, .5), bright)
    for x, y, high in ((8.4, 5, 10), (9.2, 3, 9.6), (3.2, 5.4, 8.4)):
        s.rod([(x, y, 4), (x, y, high)], [.1, .03], stuff, 5)
        s.drum((x, y, 5.6), [(0, .16), (.8, .24), (.9, .1)], bright, 6)
    hose(s, [(4.4, 1.2, 2.6), (3.4, 1.4, 3.6), (3.4, 2, 4.4)], .2)


@model()
def thaw_bed(s):
    """A closed bed on splayed feet in which sleepers thaw: 12, 6 and 5."""
    s.box((6, 3, 2.1), (9.6, 4.2, 1.2), BROWN)
    s.box((6, 3, 3.3), (9.2, 3.6, 1.8), GREY, None, .78)
    for x in (2.8, 5, 7.2, 9.4):
        s.box((x, 3, 3.4), (.18, 3.6, 1.9), 'hull', None, .8)
    for x in (1, 11):
        for y in (.9, 5.1):
            s.box((x, y, 3.6), (1, .8, 1.1), DARK)
            s.rod([(x, y, 2.6), (x + (.7 if x > 6 else -.7), y + (.5 if y > 3 else -.5), .2)], .2, BRIGHT, 6)
            s.box((x + (.7 if x > 6 else -.7), y + (.5 if y > 3 else -.5), .12), (.9, .6, .2), BRIGHT)
        s.box((x, 3, 2.4), (.5, 4.2, .7), DARK)
    for y in (.7, 5.3):
        for at, z in enumerate((1.8, 2.3)):
            s.rod([(1.4, y, z), (10.6, y, z)], .2, 'copper_worn' if at else DARK, 8)
        ribs(s, (4.8, y, 2.1), (6.2, y, 2.1), 4, (.2, .5, 1), BRIGHT)
        s.box((8, y, 2.2), (1.6, .6, .9), 'iron_brown')
    for y in (2, 3, 4):
        hose(s, [(1.6, y, 3.6), (.7, y, 3.8), (.5, y, 2.8), (1.2, y, 2)], .22, BRIGHT)
    s.stone((.8, 3, 3.3), (.9, 1.2, 1.2), DARK, 0, 2)


@model(('thaw_table', 10, True), ('thaw_table_short', 8, False))
def thaw_table(s, long, grille):
    """A tray on a jointed lift with a machine at its head: 10 or 8, 4 and 7."""
    head = long - 2.4
    s.box((head, 2, .3), (3.4, 3.6, .6), DARK)
    for x in (head - 1.7, head + 1.7):
        for y in (.4, 3.6):
            s.box((x, y, .3), (.6, .6, .6), BRIGHT)
    s.drum((head, 2, .6), [(0, 1.2), (.4, 1.2), (.6, .7), (1.2, .7)], BRIGHT, 12)
    for y in (.8, 3.2):
        s.rod([(head - 1.3, y, .8), (head + 1.2, y, 3.8)], .2, BRIGHT, 6)
        s.rod([(head + 1.3, y, .8), (head - 1.2, y, 3.8)], .2, DARK, 6)
    s.box((head, 2, 4.1), (3.8, 3.6, .7), BROWN)
    s.box((head + .3, 2, 5.5), (3.4, 3.4, 2.2), BROWN, None, .86)
    ribs(s, (head - .8, .3, 5), (head + 1.4, .3, 5), 4, (.4, .5, 1.6), BRIGHT)
    if grille:
        s.box((head + .3, 2, 6.65), (2.2, 2.2, .14), 'char')
        ribs(s, (head - .6, 2, 6.7), (head + 1.2, 2, 6.7), 7, (.12, 2.2, .14), BRIGHT)
    else:
        s.drum((head + .3, 2, 6.55), [(0, 1.3), (.2, 1.3), (.25, 1.1)], DARK, 18)
    for y in (.5, 3.5):
        s.rod([(head + 1.8, y, 5), (head + 2.1, y, 7)], .22, BRIGHT, 6)
    tray = head - 1.6
    s.box((tray / 2, 2, 4.2), (tray, 2.8, .24), GREY)
    for y in (.6, 3.4):
        s.rod([(.2, y, 4.4), (tray, y, 4.5)], .22, DARK, 7)
    s.rod([(.2, .6, 4.4), (.2, 3.4, 4.4)], .22, DARK, 7)
    screen(s, (.15, 2, 3.8), 1.2, .6, turned(-90))
    for y in (1.2, 2, 2.8):
        hose(s, [(tray * .4, y, 4), (tray * .5, y, 2.4), (head - 1.2, y, 1)], .16)


@model()
def arc_generator(s):
    """A sloped generator with an arc between two posts on its crest: 11, 8 and 6."""
    s.box((5.5, 4, .25), (11, 8, .5), GREY, None, .95)
    s.box((5.5, 5.2, 2.2), (8, 3.6, 3.6), GREY, None, .7)
    s.box((5.5, 3.4, 1.8), (6, 3.6, 3), DARK, turned(-34, 'X'))
    for x in (1.6, 9.4):
        s.box((x, 5, 2.4), (1.6, 3.6, 4), GREY, None, .7)
        s.box((x, 5, 4.7), (.9, 1.6, .9), DARK)
        s.rod([(x, 5, 5), (x + (.9 if x < 5 else -.9), 5, 5.2)], .3, BRIGHT, 8)
    for x in (3.4, 7.2):
        for shift in (0, .5):
            hose(s, [(x + shift, 1, .6), (x + shift, 2.2, 1.8), (x + shift, 3.4, 3.4), (x + shift, 4.8, 4.2)], .26, DARK)
    ribs(s, (4.6, 3.2, 3.4), (6.4, 3.2, 3.4), 5, (.2, 1.6, .24), BRIGHT, turned(-34, 'X'))
    for strand in range(3):
        s.rod([(2.7 + at * .8, 5 + s.chance.uniform(-.25, .25), 5.2 + s.chance.uniform(-.3, .5)) for at in range(8)], .05, 'spark', 4, False)
    hose(s, [(1.6, 6.4, 4.8), (.6, 6.8, 4), (.4, 6.4, 1.6), (1, 5.4, .5)], .24, 'copper_worn')
    hose(s, [(9.4, 6.4, 5), (10.2, 6.8, 5.6), (10.5, 6.8, 4), (10.4, 6.4, .5)], .24, DARK)


@model()
def turbine_generator(s):
    """A long bright shaft in a bed of machinery, with a brass wheel case at one end: 11, 22 and 6."""
    s.box((5.5, 10.4, .9), (8.6, 19.6, 1.8), DARK)
    s.box((5.5, 1.4, 1.2), (9.4, 2.8, 2.4), DARK, None, .86)
    for x in (3, 5.5, 8):
        s.box((x, .1, 1.2), (1.8, .2, 1.4), 'black')
    turn = turned(90, 'X')
    s.drum((5.5, 19, 3.6), [(0, 1.2), (.4, 1.6), (2, 1.6), (2.2, 2), (6, 2), (6.1, 2.2), (8.4, 2.2), (8.5, 2), (12, 2), (12.4, 1.5), (14, 1.5), (14.3, 1), (16, 1), (16.2, .6), (17, .6)], 'steel', 26, turn)
    s.drum((5.5, 12.9, 3.6), [(0, 2.26), (2.3, 2.26)], 'copper_worn', 26, turn)
    s.box((5.5, 19.6, 3.4), (9, 2, 5.4), 'brass', None, .8)
    s.box((5.5, 18.5, 3.4), (7.4, .3, 4.4), 'brass_dark', None, .8)
    for x in (1.2, 9.8):
        for at in range(16):
            s.box((x, 2.6 + at, 2), (1.6, .34, 1.2), BRIGHT if at % 4 else DARK)
        s.rod([(x, 2, 2.7), (x, 18, 2.7)], .34, DARK, 8)
        hose(s, [(x, 4, .8), (x * 1.06 - .3, 7, .5), (x, 10, .9), (x * 1.06 - .3, 14, .5), (x, 18, 1)], .3, DARK, 6)
        for y in (6, 11, 16):
            s.drum((x, y, 2.6), [(0, .5), (.6, .5), (.7, .3)], BRIGHT, 10)
    screen(s, (.5, 14.6, 2.6), .9, .7, turned(-90))
    hose(s, [(9.6, 20.6, 3), (10.6, 20.8, 2), (10.4, 19.6, .6)], .4)
    hose(s, [(1.4, 20.6, 3), (.4, 20.8, 2), (.6, 19.6, .6)], .4)


def arm(s, foot, reach):
    """A jointed arm that turns on its foot and hangs its hand along -Y."""
    foot = Vector(foot)
    s.drum(foot, [(0, 1.3), (.5, 1.3), (.7, .9), (1.4, .9), (1.5, 1.05), (1.8, 1.05), (1.9, .7), (3.4, .6)], DARK, 12)
    for z in (.9, 1.3):
        s.drum(foot + Vector((0, 0, z)), [(0, 1), (.2, 1)], 'copper', 12)
    top = foot + Vector((0, 0, 4.4))
    s.box(top, (1.6, 1.8, 1.6), BROWN, turned(-18, 'X'), .8)
    s.box(top + Vector((0, .2, 1)), (1.2, 1.3, .5), 'copper_worn', turned(-28, 'X'))
    s.drum(top + Vector((-1, -.8, .2)), [(0, .55), (2, .55)], BRIGHT, 12, turned(90, 'Y'))
    elbow, hand = top + Vector((0, -1.2, .4)), top + Vector((0, -reach, -3.4))
    way = (hand - elbow).normalized()
    for x in (-.42, .42):
        s.rod([elbow + Vector((x, 0, 0)), hand + Vector((x * .5, 0, 0)) - way * .6], [.42, .26], BRIGHT, 7)
    s.rod([elbow, hand - way * .3], [.3, .2], BROWN, 6)
    s.drum(hand + Vector((0, 0, -.6)), [(0, .1), (.5, .3), (.9, .36)], DARK, 8)
    for a in around(3):
        s.rod([hand + Vector((0, 0, -.4)), hand + on_ring((0, 0), a, .3, -.8), hand + on_ring((0, 0), a, .12, -1.3)], .07, DARK, 4)


@model()
def robot_arm(s):
    """An arm on a floor rail: 4, 10 and 9."""
    s.box((2, 7, .2), (3, 5.6, .4), DARK)
    for x in (.8, 3.2):
        s.rod([(x, 3.6, .5), (x, 9.8, .5)], .18, 'copper_worn', 6)
    hose(s, [(.5, 7, .5), (.4, 9, .8), (2, 9.8, .9), (3.4, 9, .8), (3.5, 7, .5)], .22, DARK)
    arm(s, (2, 7, .4), 5.4)


@model()
def robot_arm_feet(s):
    """An arm on a sloped base with four clawed feet: 7, 11 and 9."""
    s.box((3.5, 7.4, 1.5), (5, 5, 2.6), 'iron_brown', None, .6)
    s.box((3.5, 4.8, 1.5), (3.6, .3, 2.2), GREY, turned(-24, 'X'))
    for x in (.7, 6.3):
        for y in (4.7, 10.1):
            s.stone((x, y, .8), (1.2, 1.2, 1.3), BRIGHT, 0, 2)
            for a in around(3, .5):
                s.rod([(x, y, .7), on_ring((x, y), a, .8, .5), on_ring((x, y), a, 1, 0)], [.24, .2, .05], BRIGHT, 5)
            hose(s, [(x, y, 1.2), (3.5 + (x - 3.5) * .6, 7.4 + (y - 7.4) * .6, 2.6), (3.5, 7.4, 3)], .2)
    arm(s, (3.5, 7.4, 2.4), 6.2)


@model()
def sick_bed_monitor(s):
    """A tilted panel with a lit screen on a leaning stand: 5, 3 and 9."""
    s.box((2.5, 1.6, .2), (2.6, 2.6, .4), DARK)
    s.box((2.5, 1.7, 1.8), (1.4, 1, 3), BROWN, turned(8, 'X'))
    s.box((2.5, 1.5, 1.2), (1.8, 1.3, .5), BRIGHT)
    tilt = turned(-24, 'X')
    s.box((2.5, 1.6, 5.6), (3.4, 1, 4.6), DARK, tilt, .92)
    screen(s, (2.5, .95, 6.1), 2, 1.5, tilt, 'screen_green')
    ribs(s, (1.6, .4, 4.6), (3.4, .4, 4.6), 5, (.2, .2, .4), BRIGHT, tilt)
    s.rod([(.6, .6, 4), (.5, 1.8, 6.4), (.8, 2.4, 8.2), (2.5, 2.6, 8.8), (4.2, 2.4, 8.2), (4.5, 1.8, 6.4), (4.4, .6, 4), (2.5, .2, 3.6), (.6, .6, 4)], .26, BRIGHT, 8, False)
