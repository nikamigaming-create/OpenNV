"""The control desks, computers, screens and machines that stand in the bunkers, plants and robot halls of Fallout Tactics."""
import math

from mathutils import Vector

from kitchens import AHEAD
from landmarks import around, on_ring
from machines import hose
from scenery import model
from shapes import METRES, turned


def slab(s, side, x0, x1, stuff, ends=None):
    """A body with the same outline from end to end. The outline runs round in Y and Z, against the clock seen from -X."""
    one, two = (s.add((x, y, z) for y, z in side) for x in (x0, x1))
    count, run = len(side), 0
    for i in range(count):
        t = (i + 1) % count
        long = (Vector(side[t]) - Vector(side[i])).length * METRES
        s.face((one + t, one + i, two + i, two + t), stuff, [(0, run + long), (0, run), ((x1 - x0) * METRES, run), ((x1 - x0) * METRES, run + long)])
        run += long
    s.face([one + i for i in range(count)], ends or stuff, [(y * METRES, z * METRES) for y, z in side])
    s.face([two + i for i in reversed(range(count))], ends or stuff, [(y * METRES, z * METRES) for y, z in reversed(side)])


class Slope:
    """A sloping panel seen from the front: X runs along it, Y up it and Z out of it."""

    def __init__(self, s, foot, head):
        self.s, foot, head = s, Vector((0, *foot)), Vector((0, *head))
        self.foot, self.long = foot, (head - foot).length
        self.turn = turned(math.degrees(math.atan2(head.z - foot.z, head.y - foot.y)), 'X')

    def at(self, x, up, out=0.0):
        return self.foot + self.turn @ Vector((x, up, out))

    def key(self, x, up, wide, high, stuff, out=.12):
        self.s.block(self.at(x, up, out / 2), (wide, high, out), stuff, .03, self.turn)

    def dial(self, x, up, radius, stuff='steel', face='ad_cream'):
        self.s.drum(self.at(x, up), [(0, radius), (.1, radius), (.12, radius * .84), (.06, radius * .8)], stuff, 16, self.turn)
        self.s.drum(self.at(x, up, .05), [(0, radius * .8), (.02, radius * .8)], face, 16, self.turn)
        self.s.box(self.at(x, up + radius * .3, .09), (.04, radius * .8, .02), 'black', self.turn)

    def glass(self, x, up, wide, high, glow='screen_green', frame='steel_dark'):
        self.s.block(self.at(x, up, .06), (wide, high, .14), frame, .05, self.turn)
        self.s.box(self.at(x, up, .14), (wide * .82, high * .78, .03), glow, self.turn)


# ---- control desks ------------------------------------------------------------------------------------------------------

@model(('control_dials', 'dials'), ('control_plates', 'plates'), ('control_keys', 'keys'), ('control_screen', 'screen'), ('control_box', 'box'))
def control_desk(s, face):
    """A length of a sooty control desk, open at its back: 4, 4 and 5."""
    s.foot = (2, 2)
    paint = 'console_soot'
    if face == 'box':
        slab(s, [(3.9, 0), (3.9, 4.9), (2.5, 5), (1.9, 3.3), (0, 2.7), (0, 0)][::-1], 0, 4, paint)
    else:
        slab(s, [(0, 0), (0, 2.6), (2.1, 3.1), (3.2, 5), (3.95, 4.9), (3.9, 4.75), (3.3, 4.8), (2.25, 2.95), (.2, 2.4), (.2, 0)], 0, 4, paint)
        for x in (.1, 3.9):
            slab(s, [(.2, 0), (.2, 2.4), (2.25, 2.95), (3.3, 4.8), (3.5, 4.75), (2.9, 0)], x - .1, x + .1, 'steel_dark')
    desk = Slope(s, (0, 2.6) if face != 'box' else (0, 2.7), (2.1, 3.1) if face != 'box' else (1.9, 3.3))
    wall = Slope(s, (2.1, 3.1) if face != 'box' else (1.9, 3.3), (3.2, 5) if face != 'box' else (2.5, 5))
    for x in (1.02, 2, 2.98):
        s.box((x, -.01, 1.4), (.04, .03, 2.2), 'black')
    for row in range(3):
        for at in range(4 if face != 'dials' else 3):
            desk.key(.65 + at * .9, .4 + row * .55, .6, .36, 'steel_dark', .1)
    if face == 'dials':
        wall.glass(2.6, 1.55, .9, .7, 'screen_green')
        wall.dial(1.2, 1.4, .36)
        wall.dial(2.7, .6, .34)
        desk.key(3.45, .95, .5, 1.3, 'iron_pale')
    elif face == 'plates':
        for x in (1.1, 2.6):
            for up in (.55, 1.5):
                wall.dial(x, up, .4, 'steel_dark', 'gun_dark')
    elif face == 'keys':
        for x in (.8, 2, 3.2):
            wall.key(x, 1.1, .9, 1.5, 'steel_dark', .06)
    elif face == 'screen':
        wall.glass(2.5, 1.1, 1.7, 1.4, 'screen_grey')
        wall.key(.9, 1.1, .8, 1.4, 'steel_dark', .06)
    else:
        for x in (.8, 1.6):
            for up in (.5, 1.25):
                wall.dial(x, up, .3)
        wall.glass(3, 1.1, 1, 1, 'gun_dark')


@model(('control_seat_rusty', 'control_rust'), ('control_seat_black', 'console_soot'))
def control_pedestal(s, paint):
    """A low control desk seen from behind, its tall back along -Y and a pipe on its end: 4, 4 and 5."""
    s.foot = (2, 2)
    slab(s, [(0, 0), (0, 4.9), (.9, 5), (1.7, 3.1), (3.9, 2.4), (3.9, 0)], .1, 4, paint)
    for x in (1.4, 2.7):
        s.box((x, -.01, 2.5), (.05, .03, 4.6), 'black')
    s.block((2.05, .5, 4.98), (4, .8, .14), paint, .05)
    hose(s, [(.05, .7, 4.2), (-.1, .8, 3.4), (-.12, 1.5, 2.2), (-.1, 2.6, 1.7), (.05, 3.4, 1.7)], .1, 'steel_rusty')
    s.drum((-.02, 2.9, 1.3), [(0, .42), (.12, .4), (.16, .2), (.3, .18)], 'steel_rusty', 14, turned(-90, 'Y'))
    desk = Slope(s, (3.9, 2.4), (1.7, 3.1))
    desk.turn = turned(180) @ turned(17.6, 'X')
    for row in range(3):
        for at in range(4):
            s.block(desk.at(-(.6 + at * .95), .4 + row * .6, .05), (.6, .36, .1), 'steel_dark', .03, desk.turn)


# ---- terminals ------------------------------------------------------------------------------------------------------------

@model(('terminal_lit', True), ('terminal', False))
def terminal(s, lit):
    """A computer on a cabinet with a shelf of keys under a sloping hood: 3, 3 and 6."""
    s.foot = (1.5, 1.5)
    paint = 'steel_blue_grey'
    s.block((1.5, 1.6, .14), (3, 2.8, .28), 'steel_dark', .05)
    s.block((1.5, 1.6, 1.5), (2.7, 2.5, 2.5), paint, .1)
    if lit:
        for row in range(6):
            for at in range(7):
                s.box((.5 + at * .33, .33, .6 + row * .33), (.24, .04, .24), 'iron_pale')
    else:
        s.block((1.5, .34, 1.5), (2.2, .08, 1.9), 'steel_dark', .05)
        for z in (.9, 1.5, 2.1):
            s.box((1.5, .29, z), (1.9, .03, .06), 'black')
    slab(s, [(.05, 2.75), (0, 3.1), (1.2, 3.6), (1.55, 5.6), (2.3, 6), (2.9, 5.2), (2.9, 2.75)], .1, 2.9, paint)
    for x in (.06, 2.94):
        slab(s, [(1, 3.4), (1.35, 5.75), (2.35, 6.1), (3, 5.2), (3, 3)], x - .08, x + .08, 'steel')
    keys = Slope(s, (0, 3.1), (1.2, 3.6))
    for row in range(4):
        for at in range(9):
            keys.key(.42 + at * .27, .2 + row * .27, .2, .19, 'iron_pale' if lit else 'steel', .08)
    face = Slope(s, (1.2, 3.6), (1.55, 5.6))
    for x, wide in ((.62, .7), (1.55, .95), (2.45, .6)):
        face.glass(x, 1.25, wide, 1.1, 'screen_green')
    for x in (.5, 2.5):
        s.drum(face.at(x, .4, .02), [(0, .16), (.1, .15), (.16, .06)], 'lamp_red' if lit else 'gun_dark', 12, face.turn)
    for at in range(5):
        face.key(1 + at * .24, .38, .16, .2, 'steel', .08)


@model()
def terminal_tripod(s):
    """A sloping panel of green screens on a sheaf of black hoses over a cross foot: 4, 4 and 6."""
    s.foot = (2, 2)
    dark = 'steel_dark'
    for angle in around(4, .4):
        s.rod([(2, 2, .35), on_ring((2, 2), angle, 1.9, .14)], [.2, .13], dark, 6)
        s.drum(on_ring((2, 2), angle, 1.9), [(0, .24), (.08, .22), (.12, .1)], dark, 10)
    s.drum((2, 2, .1), [(0, .9), (.2, .85), (.35, .5)], dark, 18)
    for at, angle in enumerate(around(11)):
        hose(s, [on_ring((2, 2), angle, 1.05, .1), on_ring((2, 2), angle + .2, .72, 1.4), on_ring((2, 2), angle + .35, .4, 2.6), on_ring((2, 2.1), angle + .4, .42, 3.6)], .13, 'rubber', 2 if at % 3 == 0 else 0)
    slab(s, [(.75, 3), (.6, 3.15), (2, 5.9), (2.5, 6), (2.9, 5.2), (1.9, 3.1)], .2, 3.8, 'steel_blue_grey')
    face = Slope(s, (.6, 3.15), (2, 5.9))
    s.block(face.at(2, 1.55, .03), (3.7, 3.1, .1), 'steel', .05, face.turn)
    for x, wide in ((.75, .7), (1.9, 1.2), (3.1, .7)):
        face.glass(x, 1.9, wide, 1.5 if wide > 1 else 1, 'screen_green')
    for row in range(2):
        for at in range(10):
            face.key(.55 + at * .32, .4 + row * .32, .22, .2, 'iron_pale', .08)
    s.drum((.2, 1.9, 4.4), [(0, .7), (.2, .7), (.32, .55), (.2, .45), (.24, .1)], dark, 18, turned(-90, 'Y'))


# ---- screens ----------------------------------------------------------------------------------------------------------------

def caged_screen(s, middle, size, metal, joint, face='gun_dark', turn=None):
    """A thick screen in a frame of bars whose corners are capped."""
    middle, turn, (wide, deep, high) = Vector(middle), turn or turned(0), size
    s.block(middle, (wide * .8, deep * .8, high * .8), metal, .16, turn)
    for x in (-1, 1):
        for z in (-1, 1):
            s.rod([middle + turn @ Vector((x * wide * .42, y * deep * .42, z * high * .42)) for y in (-1, 1)], .11, metal, 7)
            for y in (-1, 1):
                s.stone(middle + turn @ Vector((x * wide * .43, y * deep * .43, z * high * .43)), (.36, .36, .36), joint, 0, 1)
        for y in (-1, 1):
            s.rod([middle + turn @ Vector((x * wide * .42, y * deep * .42, z * high * .42)) for z in (-1, 1)], .09, metal, 7)
    for y in (-1, 1):
        for z in (-1, 1):
            s.rod([middle + turn @ Vector((x * wide * .42, y * deep * .42, z * high * .42)) for x in (-1, 1)], .09, metal, 7)
    s.block(middle + turn @ Vector((0, -deep * .4, 0)), (wide * .74, .16, high * .7), metal, .06, turn)
    s.block(middle + turn @ Vector((0, -deep * .42, 0)), (wide * .6, .16, high * .56), face, .07, turn)


@model(('hall_monitor_copper', 'copper_worn'), ('hall_monitor_steel', 'steel'))
def hall_monitor(s, joint):
    """A small screen in a cage of silver bars with vents above: 3, 3 and 3."""
    s.foot = (1.5, 1.5)
    caged_screen(s, (1.5, 1.5, 1.4), (2.8, 2.7, 2.6), 'silver_worn', joint)
    for at in range(4):
        s.box((.9 + at * .4, 1.7, 2.55), (.16, 1.2, .16), 'steel_dark')


@model()
def bench_monitor(s):
    """A small tilted screen on a bracket with pipes over it: 3, 2 and 2."""
    s.foot = (1.5, 1)
    turn = turned(-14, 'X')
    caged_screen(s, (1.6, .9, 1.05), (2, 1.5, 1.6), 'iron_pale', 'steel', 'gun_dark', turn)
    s.block((1.5, 1.1, .1), (1.6, 1.3, .2), 'steel_dark', .04)
    s.rod([(.5, 1.6, 1.7), (1.4, 1.5, 1.95)], .2, 'copper_worn', 9)
    s.drum((.55, 1.2, .9), [(0, .4), (.24, .4), (.3, .28)], 'iron_pale', 12, turned(-90, 'Y'))
    hose(s, [(.5, 1.6, 1.7), (.15, 1.5, 1.2), (.4, 1.4, .5)], .1, 'steel_dark')


@model()
def arm_monitor(s):
    """A small screen that hangs from the wall on a jointed arm: 3, 4 and 5."""
    s.foot = (1.5, 2)
    s.drum((1.5, 3.95, 4.3), [(0, .7), (.2, .7), (.3, .5), (.8, .42), (.9, .3)], 'copper_worn', 16, AHEAD)
    s.block((1.5, 2.6, 4.3), (.9, 1.2, .8), 'iron_pale', .1)
    s.rod([(1.5, 2.2, 4.2), (1.5, 1.7, 3.2), (1.5, 1.5, 2.6)], .16, 'steel', 8)
    for spot in ((1.5, 2.1, 4), (1.5, 1.5, 2.7)):
        s.drum(Vector(spot) - Vector((.35, 0, 0)), [(0, .28), (.7, .28)], 'copper_worn', 12, turned(90, 'Y'))
    caged_screen(s, (1.5, 1.2, 1.6), (2.5, 1.7, 2), 'iron_pale', 'steel', 'screen_grey', turned(-16, 'X'))
    for at in range(5):
        s.box((.8 + at * .35, .35, 1.42), (.05, .06, 1.1), 'steel_dark', turned(-16, 'X'))
    s.block((1.5, 1.3, .35), (.8, .7, .5), 'steel', .08)


@model(('light_board_worn', 'concrete_grey'), ('light_board', 'steel_dark'), ('light_board_pale', 'concrete_grey', 'iron_pale'))
def light_board(s, stuff, sill=None):
    """A square pillar whose front is a field of red lamps: 2, 2 and 12."""
    s.foot = (1, 1)
    s.block((1, 1, 6), (2, 2, 12), stuff, .08)
    s.block((1, .1, 6.1), (1.6, .3, 10.6), 'steel_dark', .04)
    if sill:
        s.block((1, .06, .5), (1.9, .3, .8), sill, .05)
    s.box((1, -.06, 6.1), (1.36, .04, 10.2), 'black')
    for row in range(26):
        for at in range(4):
            if s.chance.random() < .95:
                s.box((.5 + at * .333, -.09, 1.2 + row * .392), (.27, .04, .29), 'lamp_red')


# ---- computers --------------------------------------------------------------------------------------------------------------

@model(('tape_tower_dark', 'steel_dark', 'gun_dark'), ('tape_tower', 'steel_blue_grey', 'steel_dark'))
def tape_tower(s, paint, inner):
    """A narrow computer with two reels of tape over panels and slots: 4, 2 and 11."""
    s.foot = (2, 1)
    s.block((2, 1.05, 5.5), (3.9, 1.8, 11), paint, .12)
    s.block((1.9, .14, 7.9), (3, .14, 5.2), inner, .06)
    for x, z in ((1.9, 9.1), (1.9, 6.7)):
        s.drum((x, .1, z), [(0, 1.16), (.08, 1.16), (.12, 1.02), (.06, .98), (.06, .5), (.18, .46), (.2, .2)], 'steel', 28, AHEAD)
        for angle in around(3, z):
            s.box((x + math.cos(angle) * .72, .02, z + math.sin(angle) * .72), (.42, .05, .24), 'black', turned(-math.degrees(angle), 'Y'))
    s.block((2.75, .06, 3.9), (1.7, .24, 3.4), 'steel', .07)
    s.block((2.75, -.06, 4), (1.2, .08, 2.6), inner, .04)
    for at in range(7):
        s.box((2.75, -.11, 2.95 + at * .34), (.9, .05, .14), 'iron_pale')
    s.block((1, .08, 3.6), (1.3, .22, 2.8), 'steel', .07)
    s.box((1, -.04, 4.3), (.8, .04, .9), inner)
    s.block((1, .06, 1.2), (1.3, .2, 1.4), 'steel', .06)
    s.box((1, -.05, 1.2), (.9, .04, .9), 'black')
    for at in range(3):
        s.rod([(2.2 + at * .52, .05, .3), (2.2 + at * .52, .05, 2)], .2, 'steel', 8)
    for x in (.3, 3.7):
        for z in (.3, 10.7):
            s.drum((x, .16, z), [(0, .09), (.04, .07)], 'iron_pale', 8, AHEAD)


def boards_behind_glass(s, x0, x1, z0, z1, y):
    """Rows of memory boards with their valves, dark between them."""
    s.box(((x0 + x1) / 2, y + .3, (z0 + z1) / 2), (x1 - x0, .1, z1 - z0), 'gun_dark')
    rows = round((z1 - z0) / .3)
    for row in range(rows):
        z = z0 + (row + .5) * (z1 - z0) / rows
        if s.chance.random() < .8:
            s.box((x0 + (x1 - x0) * .3, y + .18, z), ((x1 - x0) * .42, .2, .14), s.chance.choice(('ad_cream', 'copper_worn', 'steel')))
        if s.chance.random() < .7:
            s.box((x0 + (x1 - x0) * .76, y + .18, z), ((x1 - x0) * .3, .2, .1), s.chance.choice(('ad_cream', 'flare_red', 'steel')))


@model(('great_computer_pump', 1), ('great_computer_pipes', 2), ('great_computer_dish', 3))
def great_computer(s, kind):
    """A tall blue computer trimmed with copper, its boards behind glass: 5, 4 and 11."""
    s.foot = (2.5, 2)
    paint, trim, metal = 'teal_enamel', 'copper_bright', 'silver_worn'
    x0 = 0 if kind == 3 else 1.3
    wide, middle = 5 - x0, (5 + x0) / 2
    s.block((middle, 2, .5), (wide, 4, 1), metal, .14)
    s.block((middle, 2.1, 5), (wide - .3, 3.5, 8.6), paint, .12)
    s.block((middle, 2, 9.4), (wide, 4, 1.2), paint, .3)
    for z in (.95, 8.75):
        for y in (.08, 3.92):
            s.rod([(x0 + .1, y, z), (4.95, y, z)], .13, trim, 8)
        for x in (x0 + .05, 4.98):
            s.rod([(x, .1, z), (x, 3.9, z)], .13, trim, 8)
    s.block((middle, .2, 4.9), (wide - .5, .3, 7.2), metal, .08)
    half = (wide - 1.1) / 2
    for x in (x0 + .42, middle + .13):
        s.box((x + half / 2, .06, 4.9), (half, .08, 6.6), 'black')
        boards_behind_glass(s, x + .06, x + half - .06, 1.8, 8, -.2)
    if kind == 3:
        for at in range(4):
            s.block((.75 + at * 1.17, -.04, .55), (.9, .24, .6), 'ad_cream', .06)
    # Its top: a dish, valves, or a dish beside valves.
    if kind != 2:
        s.drum((middle + .2, 2, 9.95), [(0, 1.7), (.15, 1.75), (.3, 1.5), (.5, 1.3), (.62, .9), (.8, .8), (.85, .3), (1.05, .25)], 'iron_pale', 28)
        for angle in around(12):
            s.box(on_ring((middle + .2, 2), angle, 1.42, 10.4), (.3, .14, .1), 'steel_dark', turned(math.degrees(angle)))
        s.drum((middle + .2, 2, 10.75), [(0, .3), (.2, .28), (.26, .12)], trim, 12)
    if kind != 3:
        reach = [(x, 3.3) for x in (.4, 1, 1.6, 2.2)] if kind == 1 else [(x, y) for x in (1.9, 2.8, 3.7, 4.5) for y in (1.3,)]
        for x, y in reach:
            s.drum((x, y, 9.9), [(0, .3), (.12, .34), (.7, .34), (.8, .2), (.95, .16)], metal, 12)
            s.drum((x, y, 10.1), [(0, .38), (.12, .38)], trim, 12)
        s.rod([(x0 + .1, 3.3 if kind == 1 else 2.6, 10.3), (4.8 if kind == 2 else 2.4, 3.3 if kind == 1 else 2.6, 10.3)], .36, trim, 12)
    if kind == 1:
        # A pump stands at its end in a blue sump.
        s.block((.75, 1.6, 1), (1.5, 3, 2), paint, .25)
        s.drum((.75, 1.4, 1.9), [(0, .62), (1.6, .62), (1.7, .72), (2, .72), (2.1, .5), (2.5, .34), (3.1, .34), (3.2, .5), (3.5, .45), (3.6, .1)], metal, 18)
        for angle in around(8):
            s.rod([on_ring((.75, 1.4), angle, .68, 1.9), on_ring((.75, 1.4), angle, .68, 3.6)], .07, 'steel_dark', 5)
        s.drum((.75, 1.4, 4.6), [(0, .42), (.2, .46), (.4, .42)], trim, 16)
        s.block((.95, 1.4, 6.9), (.9, 1.5, 1.4), 'iron_pale', .1)
        s.block((.75, 1.8, 8.9), (1.5, 2.8, 1.5), paint, .2)
        hose(s, [(.75, 1.4, 5.4), (.75, 1.4, 6.2)], .16, trim)
    if kind == 2:
        s.block((.8, 1.8, 1.2), (1.6, 3.4, 2.4), paint, .25)
        for y in (.7, 1.45, 2.2, 2.95):
            hose(s, [(.6, y, 2.2), (.55, y, 5), (.55, y, 8), (.8, y, 9.4), (1.6, y, 9.6)], .3, metal, 7)
        hose(s, [(1.2, -.1, 9.9), (1.1, -.2, 6), (1.2, -.2, 2.4), (1.9, -.35, 1.2), (3.2, -.4, .9), (4.6, -.35, .9)], .3, trim, 3)
        for x in (2.4, 3.4, 4.4):
            s.drum((x, -.2, .9), [(0, .42), (.5, .42), (.6, .26), (.8, .22)], metal, 14, AHEAD)


@model(('hall_computer', 'copper_worn'), ('hall_computer_steel', 'steel'))
def hall_computer(s, joint):
    """A tapering box of vents with a gridded window at its front: 2, 5 and 3."""
    s.foot = (1, 2.5)
    metal = 'silver_worn'
    top, low = (.35, 1.65, 1.1, 3.9), (0, 2, 0, 5)

    def spot(x, y, z):
        """A place on the tapering body, with X and Y from 0 to 1."""
        k = z / 2.8
        x0, x1, y0, y1 = (a + (b - a) * k for a, b in zip(low, top))
        return x0 + (x1 - x0) * x, y0 + (y1 - y0) * y, z

    corners = [(0, 0), (1, 0), (1, 1), (0, 1)]
    rings = [s.add(spot(x, y, z) for x, y in corners) for z in (.15, 2.7)]
    for i in range(4):
        t = (i + 1) % 4
        s.face((rings[0] + i, rings[0] + t, rings[1] + t, rings[1] + i), 'steel_dark', [(0, 0), (.8, 0), (.8, .6), (0, .6)])
    s.face([rings[1] + i for i in range(4)], 'steel_dark')
    s.face([rings[0] + i for i in reversed(range(4))], 'steel_dark')
    for i, (x, y) in enumerate(corners):
        s.rod([spot(x, y, .1), spot(x, y, 2.75)], .12, metal, 7)
        s.stone(spot(x, y, .16), (.42, .42, .32), joint, 0, 1, foot=0)
        for z in (.2, 2.7):
            s.rod([spot(x, y, z), spot(*corners[(i + 1) % 4], z)], .1, metal, 7)
    for at in range(5):
        y = .14 + at * .18
        s.block((1, spot(0, y, 2.8)[1], 2.86), (1.15, .3, .2), 'iron_pale', .05)
    for side in (0, 1):
        for at in range(8):
            s.rod([spot(side, .1 + at * .115, .6), spot(side, .1 + at * .115, 2.2)], .07, 'iron_pale', 5)
    for x in (.26, .5, .74):
        s.rod([spot(x, -.004, .5), spot(x, -.004, 2.3)], .05, 'iron_pale', 5)
    for z in (.5, 1.1, 1.7, 2.3):
        s.rod([spot(.12, -.004, z), spot(.88, -.004, z)], .05, 'iron_pale', 5)


@model()
def hall_projector(s):
    """A ribbed machine with one great lens on copper feet: 3, 4 and 3."""
    s.foot = (1.5, 2)
    s.block((1.5, 2.3, 1.7), (2, 2.6, 2.2), 'silver_worn', .2)
    for at in range(6):
        s.block((1.5, 1.2 + at * .46, 1.75), (2.5, .16, 2.6), 'iron_pale', .06)
    s.drum((1.5, 1, 1.6), [(0, .95), (.25, .95), (.4, .8), (.3, .7)], 'iron_pale', 20, AHEAD)
    s.stone((1.5, .75, 1.6), (1.3, .7, 1.3), 'glass_dirty', 0, 2)
    for x in (.5, 2.5):
        for y in (.9, 3.5):
            s.rod([(x, y, .9), (x + (x - 1.5) * .3, y, .4), (x + (x - 1.5) * .35, y, .1)], [.18, .2, .3], 'copper_worn', 8)
    hose(s, [(1, 3.6, 2.8), (1.2, 2.4, 3.2), (1.8, 1.4, 3)], .12, 'copper_worn', 3)


# ---- desks --------------------------------------------------------------------------------------------------------------------

@model()
def drafting_desk(s):
    """A sloping steel table with a long bank of keys at its back, on two arched feet: 8, 5 and 5."""
    s.foot = (4, 2.5)
    metal = 'silver_worn'
    for x in (1.3, 6.7):
        s.rod([(x, .1, .15), (x, .8, .9), (x, 2.5, 1.5), (x, 4.2, .9), (x, 4.9, .15)], [.16, .2, .26, .2, .16], metal, 8)
        s.rod([(x, 2.5, 1.4), (x, 2.4, 3)], .24, 'copper_worn', 9)
        for y in (.1, 4.9):
            s.stone((x, y, .16), (.44, .5, .32), 'copper_worn', 0, 1, foot=0)
    s.rod([(1.3, 2.5, 1.5), (6.7, 2.5, 1.5)], .13, metal, 7)
    slab(s, [(.2, 2.8), (.1, 3), (3.4, 3.5), (3.6, 4), (4.6, 4.7), (4.8, 4.5), (4.6, 3.2)], .4, 7.6, 'iron_pale')
    for y, z in ((.15, 2.9), (4.75, 4.6)):
        s.rod([(.1, y, z), (7.9, y, z)], .15, metal, 8)
        for x in (.1, 7.9):
            s.stone((x, y, z), (.5, .5, .5), 'copper_worn', 0, 1)
    for x in (.2, 7.8):
        s.rod([(x, .15, 2.9), (x, 3.4, 3.5), (x, 4.75, 4.6)], .12, metal, 7)
    keys = Slope(s, (3.6, 4), (4.6, 4.7))
    for row in range(3):
        for at in range(18):
            keys.key(.8 + at * .37, .22 + row * .36, .28, .26, 'steel_dark', .1)
    keys.glass(3.2, 1.05, 1.6, .5, 'screen_grey')


@model()
def vault_counter(s):
    """A plain closed desk of white slabs: 5, 9 and 4."""
    s.foot = (2.5, 4.5)
    pale, seam = 'marble_white', 'iron_pale'
    s.block((2.5, 4.5, .15), (4.7, 8.7, .3), seam, .04)
    s.block((2.5, 4.5, 1.2), (5, 9, 1.8), pale, .06)
    s.block((2.5, 4.5, 2.15), (4.86, 8.86, .14), seam, .03)
    s.block((2.5, 4.5, 2.9), (5, 9, 1.4), pale, .06)
    for y in (2.2, 6.8):
        s.block((2.5, y, 3.75), (5.1, 4.5 if y < 4 else 4.5, .3), pale, .06)
    s.box((2.5, 4.5, 3.8), (5, .1, .24), seam)
    for y in (3, 6):
        s.box((2.5, y, 1.9), (5.04, .06, 3.2), seam)


@model()
def war_table(s):
    """A great black table in an iron frame, its corners shod with copper and lamps in its end: 12, 24 and 4."""
    s.foot = (6, 12)
    s.block((6, 12, .12), (12, 24, .24), 'steel_rusty', .06)

    def ring(inset, high):
        return s.add((x, y, high) for x, y in ((inset, inset), (12 - inset, inset), (12 - inset, 24 - inset), (inset, 24 - inset)))

    rings = [ring(1.2, .2), ring(1.7, 3.1)]
    for i in range(4):
        t = (i + 1) % 4
        long = (10 if i % 2 == 0 else 22) * METRES
        s.face((rings[0] + i, rings[0] + t, rings[1] + t, rings[1] + i), 'gun_dark', [(0, 0), (long, 0), (long, .7), (0, .7)])
    for x in (1.35, 10.65):
        s.block((x, 12, 3.4), (1, 21.4, .7), 'steel_rusty', .16)
    for y in (1.35, 22.65):
        s.block((6, y, 3.4), (10.3, 1, .7), 'steel_rusty', .16)
    s.box((6, 12, 3.3), (8.8, 20.8, .4), 'console_soot')
    for x in (1.35, 10.65):
        for y in (1.35, 22.65):
            s.block((x, y, 2.05), (1.5, 1.5, 3.9), 'copper_worn', .16)
    for side in (-1, 1):
        for at in range(7):
            y = 4 + at * 2.7
            s.block((6 + side * 4.75, y, 1.6), (.3, 1.6, 2), 'steel_dark', .08, turned(side * 10, 'Y'))
            for z in (1, 1.6, 2.2):
                s.box((6 + side * (4.95 - z * .12), y, z), (.2, 1, .2), 'black', turned(side * 10, 'Y'))
    for y, way in ((1.35, AHEAD), (22.65, turned(-90, 'X'))):
        for x in (4.4, 6, 7.6):
            for z in (1.1, 2.3):
                s.drum((x, y, z), [(0, .5), (.12, .48), (.16, .34)], 'steel_dark', 16, way)
                s.drum((x, y, z), [(.12, .3), (.2, .26), (.26, .1)], 'screen_teal', 12, way)


# ---- machines ------------------------------------------------------------------------------------------------------------------

@model(('small_generator_lit', True), ('small_generator', False))
def small_generator(s, runs):
    """An engine in a cage of red pipe with four white cylinders and a belt wheel: 4, 4 and 4."""
    s.foot = (2, 2)
    red = 'rust_red'
    corners = [(.25, .25), (3.75, .25), (3.75, 3.75), (.25, 3.75)]
    for z in (.2, 1.1, 2):
        s.rod([(*c, z) for c in corners] + [(*corners[0], z)], .1, red, 7)
    for c in corners:
        s.rod([(*c, 0), (*c, 2.1)], .12, red, 7)
    for x in (.25, 3.75):
        hose(s, [(x, .25, 2), (x, .5, 3.6), (x, 2, 3.95), (x, 3.5, 3.6), (x, 3.75, 2)], .11, red)
    for y in (1.3, 2.7):
        s.block((2, y, .3), (3.5, .3, .2), 'steel_dark', .04)
    s.block((1.7, 2.1, 1.3), (1.8, 1.9, 1.7), 'steel_rusty', .15)
    s.drum((1.2, 1.2, 1.1), [(0, .55), (.5, .55), (.6, .3)], 'brass', 14, AHEAD)
    for at in range(4):
        s.drum((.75 + at * .55, 2.5, 2.1), [(0, .24), (.08, .28), (.25, .28), (.3, .24), (.4, .28), (.55, .28), (.6, .24), (.7, .28), (.85, .28), (1, .12)], 'porcelain', 14)
    s.drum((3.2, 1.8, 1.7), [(-.25, 1.05), (-.2, 1.15), (.2, 1.15), (.25, 1.05), (.14, .85), (.14, .3), (.3, .26)], 'steel_dark', 26, turned(90, 'Y'))
    s.drum((2.9, 1.8, 1.7), [(0, .5), (.3, .5)], 'iron_pale', 16, turned(90, 'Y'))
    hose(s, [(1.6, 1.2, .8), (2.4, .8, .7), (2.6, 1.2, 1.4)], .09, 'copper_worn')
    hose(s, [(.8, 3, 1.6), (.5, 3.2, 1), (1, 3.3, .5)], .12, 'rubber')
    if runs:
        for x, stuff in ((1.9, 'lamp_red'), (2.25, 'lamp_lit')):
            s.stone((x, 1.12, 1.9), (.22, .2, .22), stuff, 0, 1)
    s.block((2.1, 1.16, 1.7), (.9, .14, .8), 'steel', .05)


@model()
def fuse_cabinet(s):
    """A great rusted steel cabinet with two doors on a plinth: 6, 4 and 8."""
    s.foot = (3, 2)
    paint, worn = 'cabinet_rusty', 'rust'
    s.block((3, 2, .45), (6, 4, .9), worn, .12)
    s.block((3, 2, 4.3), (5.6, 3.6, 7), paint, .1, None, worn)
    s.block((3, 2, 7.8), (5.9, 3.9, .34), worn, .1)
    for x in (1.62, 4.38):
        s.block((x, .16, 4.2), (2.66, .14, 6.4), paint, .06, None, worn)
        for z in (1.8, 6.6):
            s.rod([(x + (x - 3) * .92, .08, z - .35), (x + (x - 3) * .92, .08, z + .35)], .09, 'steel_dark', 7)
    for z in (2, 2.4, 2.8):
        for x in (1.62, 4.38):
            s.box((x, .07, z), (1.4, .06, .12), 'black')
    s.block((3.25, .02, 4.3), (.16, .22, 1), 'steel_dark', .04)
    s.block((2.75, .02, 4.3), (.16, .22, 1), 'steel_dark', .04)
