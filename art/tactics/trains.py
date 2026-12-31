"""The trains of Fallout Tactics. Their near end is at y 0. Rolling stock was painted in sections, so each is built whole and cut."""
import math

from mathutils import Vector

from landmarks import around, chain
from machines import hose, ribs
from scenery import model
from sections import lengthwise, loft, oval, pierced, rag, ragged, recast
from shapes import turned
from works import fan

RUST, DARK, FLAME = 'rust', 'rust_dark', 'rust_bright'


# ---- what every train runs on ----------------------------------------------------------------------------------------

def rail_wheel(s, x, y, radius, stuff, out):
    """A spoked steel wheel at the end of an axle. Its flange is on the inner side."""
    turn, foot = turned(90 * out, 'Y'), Vector((x, y, radius))
    s.drum(foot, [(-.55, radius * .6), (-.55, radius * 1.08), (-.35, radius * 1.08), (-.3, radius), (.3, radius * .97), (.3, radius * .78), (.05, radius * .74), (.05, radius * .3), (.4, radius * .28), (.45, radius * .16)], stuff, 20, turn)


def axle(s, y, wide, middle, radius, stuff):
    s.rod([(middle - wide / 2, y, radius), (middle + wide / 2, y, radius)], radius * .2, stuff, 8)
    for out in (-1, 1):
        rail_wheel(s, middle + out * wide / 2, y, radius, stuff, out)


def bogie(s, y, middle, wide, axles, gap, radius, stuff, high):
    """A truck: wheels between two side frames with springs and boxes. It carries the wagon at this height."""
    long = gap * (axles - 1)
    for at in range(axles):
        axle(s, y + at * gap - long / 2, wide, middle, radius, stuff)
    for out in (-1, 1):
        x = middle + out * (wide / 2 + .75)
        s.box((x, y, radius * 1.45), (.4, long + radius * 1.6, .55), stuff)
        for at in range(axles):
            s.box((x + out * .1, y + at * gap - long / 2, radius), (.55, radius * .9, radius), stuff, None, .8)
            s.drum((x + out * .3, y + at * gap - long / 2, radius), [(0, radius * .32), (.2, radius * .26)], stuff, 10, turned(90 * out, 'Y'))
        for at in range(axles - 1):
            spot = y + (at + .5) * gap - long / 2
            for side in (-.35, .35):
                s.drum((x, spot + side * radius, radius * .55), [(h * .11 * radius, radius * (.2 if h % 2 else .15)) for h in range(8)], stuff, 8)
            s.box((x, spot, radius * .5), (.5, gap * .55, .25), stuff)
    s.box((middle, y, (radius * 1.7 + high) / 2), (wide * .9, 1.6, high - radius * 1.7 + .3), stuff)


def buffer(s, x, y, z, way, stuff, radius=.75):
    turn = turned(-90 * way, 'X')
    s.drum((x, y, z), [(0, radius * .55), (.7, radius * .5), (.7, radius * .32), (1.5, radius * .32), (1.55, radius * .95), (1.75, radius), (1.85, radius * .8)], stuff, 14, turn)


def coupling(s, x, y, z, way, stuff):
    """A hook with a loop of chain that hangs from it."""
    s.box((x, y + way * .5, z), (.4, 1.1, .5), stuff)
    chain(s, [(x, y + way * 1.1, z), (x, y + way * 1.5, z - .9), (x + .1, y + way * 1.2, z - 1.8)], .13, stuff)


def handrail(s, path, high, stuff, every=1, thick=.11):
    """Posts and a rail along the edge of a walkway."""
    path = [Vector(p) for p in path]
    for p in path[::every]:
        s.rod([p, p + Vector((0, 0, high))], thick, stuff, 6)
    s.rod([p + Vector((0, 0, high)) for p in path], thick, stuff, 6)


def louvres(s, x, y, z, long, high, count, stuff, out):
    """Slats across an opening in a side wall."""
    s.box((x - out * .02, y, z), (.12, long, high), 'black')
    for at in range(count):
        s.box((x + out * .08, y, z + (at / (count - 1) - .5) * high * .9), (.3, long, high / count * .45), stuff, turned(-28 * out, 'Y'))
    for end in (-.5, .5):
        s.box((x + out * .1, y + end * long, z), (.3, .25, high + .3), stuff)


# ---- the diesel ------------------------------------------------------------------------------------------------------

def diesel(s):
    """A road engine with a cab near its front and five fans on its long hood: 13 wide, 72 long, 18 high."""
    body, trim = 'train_ochre', 'car_blue'
    s.box((6.5, 36, 5.4), (9.4, 68, 1.3), RUST)
    s.box((6.5, 36, 6.25), (12.4, 67, .4), body)
    for out in (-1, 1):
        s.box((6.5 + out * 6.1, 36, 5.9), (.3, 67, .9), trim)
    for y in (12.5, 59.5):
        bogie(s, y, 6.5, 7.6, 3, 5.4, 2.1, FLAME, 4.8)
    # The fuel tank with its rounded flanks, and air bottles over it.
    loft(s, [oval(y, (6.5, 3.1), 5.2, 2.1, 16, .6) for y in (26, 26.6, 45.4, 46)], FLAME, False)
    for out in (-1, 1):
        s.drum((6.5 + out * 5, 28, 5), [(0, .3), (.3, .62), (15.7, .62), (16, .3)], RUST, 12, turned(-90, 'X'))
        ribs(s, (6.5 + out * 5.25, 28, 3), (6.5 + out * 5.25, 44, 3), 5, (.2, .3, 3), RUST)
    # The long hood, its corners cut off, with doors all along.
    def hood(y, half, top, cut=1.1):
        return [(6.5 - half, y, 6.4), (6.5 + half, y, 6.4), (6.5 + half, y, top - cut), (6.5 + half - cut, y, top), (6.5 - half + cut, y, top), (6.5 - half, y, top - cut)]
    skin = lambda ring, point: trim if (ring * 7 + point * 3) % 5 == 0 else body
    bare = (trim, ragged(5, .2, 5))
    loft(s, [hood(y, 3.9, 16.9) for y in range(21, 49, 3)], body, False, stain=bare)
    loft(s, [hood(y, 4.4, 17.6) for y in range(48, 67, 3)] + [hood(67.5, 4.4, 17.6), hood(68.6, 3.7, 16.9)], body, False, stain=bare)
    for out in (-1, 1):
        for at in range(9):
            y = 23 + at * 2.8
            s.box((6.5 + out * 3.94, y, 10.8), (.16, 2.45, 7.2), skin(at, out), turned(s.chance.uniform(-.8, .8)))
            s.box((6.5 + out * 4.05, y + .9, 10.8), (.14, .16, .8), DARK)
        for at in range(6):
            s.box((6.5 + out * 4.42, 50 + at * 3, 9.4), (.14, 2.7, 5), skin(at + 1, 1))
        # The grids of the radiators, open wire before the dark.
        for y in (52.5, 58.5, 64.3):
            s.box((6.5 + out * 4.38, y, 14.3), (.1, 5, 3), 'black')
            for at in range(8):
                s.box((6.5 + out * 4.48, y - 2.3 + at * .66, 14.3), (.12, .16, 3), FLAME)
            for at in range(5):
                s.box((6.5 + out * 4.52, y, 13 + at * .66), (.12, 5, .16), FLAME)
        louvres(s, 6.5 + out * 3.95, 25.5, 15, 7, 1.4, 5, RUST, out)
    for y, radius in ((64.6, 2.3), (59.2, 2.3), (53.8, 2.3), (44.6, 2.2), (38.6, 2.2)):
        fan(s, (6.5, y, 17.5 if y > 48 else 16.8), radius, RUST, FLAME)
        for a in around(3):
            s.drum((6.5, y, (17.5 if y > 48 else 16.8) + .55), [(0, radius * .3 * (1 + a / 2.4)), (.08, radius * .3 * (1 + a / 2.4)), (.08, radius * .3 * (1 + a / 2.4) - .1), (0, radius * .3 * (1 + a / 2.4) - .1)], RUST, 20)
        for a in around(6):
            s.box((6.5 + math.cos(a) * radius * .5, y + math.sin(a) * radius * .5, (17.5 if y > 48 else 16.8) + .62), (radius, .1, .08), RUST, turned(math.degrees(a)))
    s.box((6.5, 32.5, 17.1), (2.6, 2.4, .5), RUST)
    ribs(s, (5.5, 32.5, 17.4), (7.5, 32.5, 17.4), 5, (.16, 2.2, .2), DARK)
    for x, y in ((5, 28.6), (8.2, 35.6), (4.6, 41.5), (8.5, 49), (6.5, 24.5)):
        s.box((x, y, 17), (.9, .8, .5), DARK if x < 6 else trim)
    # The cab. Its walls have real windows.
    left, right, front, back, floor, eaves = 1.6, 11.4, 12.4, 21, 6.4, 15.4
    for x, along in ((left, (0, -1, 0)), (right, (0, 1, 0))):
        start = back if x == left else front
        pierced(s, (x, start, floor), along, (0, 0, 1), back - front, eaves - floor, .3, [(1.2, 3.9, 5.4, 8), (4.7, 7.4, 5.4, 8)], trim)
        for y in ((front + 5.9, front + 2.5) if x == left else (front + 2.5, front + 6.1)):
            s.box((x, y, floor + 6.7), (.2, .14, 2.6), RUST)
    pierced(s, (left, front, floor), (1, 0, 0), (0, 0, 1), right - left, eaves - floor, .3, [(.8, 3, 5.6, 8.2), (6.8, 9, 5.6, 8.2), (3.6, 6.2, 6.9, 8.4)], trim)
    pierced(s, (left, back, floor), (1, 0, 0), (0, 0, 1), right - left, eaves - floor, .3, [(.4, 1.6, 5.4, 8)], body)
    loft(s, [[(left - .2, y, eaves), (right + .2, y, eaves), (right - 1.6, y, eaves + 1.9), (left + 1.6, y, eaves + 1.9)] for y in (front - .9, 17, back + .1)], body, False)
    s.box((6.5, 17.5, 10), (5, 4, 6), DARK)
    s.box((3.4, 16.4, 9.4), (1.7, 1.7, .5), 'leather_dark')
    s.box((3.4, 17.3, 10.6), (1.7, .4, 2.4), 'leather_dark')
    # A horn and a lamp on the roof.
    for x in (5.6, 6.3, 7.2):
        s.drum((x, 16.6, 17.9), [(0, .15), (.9, .18), (1.7, .5)], RUST, 10, turned(90, 'X'))
    s.box((6.4, 16.5, 17.6), (2.6, .4, .5), RUST)
    # The short nose with its two headlights.
    loft(s, [hood(4.6, 2.9, 11.9, .9), hood(5.6, 3.6, 12.8), hood(12.4, 3.6, 13.1)], lambda ring, point: trim if ring else body, False)
    s.box((6.5, 4.5, 11), (2.4, .3, 1.2), DARK)
    for x in (5.9, 7.1):
        s.drum((x, 4.4, 11), [(0, .42), (.2, .46), (.25, .3)], 'porcelain_grey', 12, turned(90, 'X'))
    s.box((10.9, 9.4, 7.7), (1.8, 4, 2.2), trim)
    s.box((2.1, 9.4, 7.7), (1.8, 4, 2.2), body)
    # Steps, couplings and rails at both ends.
    for y, way in ((2.6, -1), (69.4, 1)):
        s.box((6.5, y + way * .2, 4.6), (12, .5, 2.6), RUST)
        s.box((6.5, y + way * 1.2, 3.8), (1.4, 2, 1.1), DARK)
        for out in (-1, 1):
            x = 6.5 + out * 5.3
            for step in range(3):
                s.box((x, y - way * .2, 1.4 + step * 1.6), (1.7, 1.5, .2), trim)
            for side in (-.8, .8):
                s.box((x, y - way * .2 + side, 3.4), (1.7, .12, 4.6), RUST)
            s.rod([(x + out * .7, y - way * .9, 3), (x + out * .7, y - way * .9, 9.6), (x + out * .7, y + way * .5, 9.8), (x + out * .7, y + way * .8, 3)], .12, RUST, 6)
        handrail(s, [(2.6, y + way * .4, 6.4), (5, y + way * .4, 6.4), (8, y + way * .4, 6.4), (10.4, y + way * .4, 6.4)], 3.2, RUST)
        ribs(s, (3, y + way * .5, 3.4), (10, y + way * .5, 3.4), 4, (.3, .3, 1.2), DARK)
    for out in (-1, 1):
        x = 6.5 + out * 6
        handrail(s, [(x, y + s.chance.uniform(-.2, .2), 6.4) for y in range(23, 68, 5)], 3.1, trim if out < 0 else RUST)
        handrail(s, [(x, 5.4, 6.4), (x, 8.6, 6.4), (x, 11.6, 6.4)], 3.1, RUST)


lengthwise(diesel, (), 13, [('diesel_front', 0, 22), ('diesel_middle', 22, 50), ('diesel_back', 50, 72)])


# ---- the tank wagon --------------------------------------------------------------------------------------------------

def lie(s, high):
    """Lays what stands on its side: its wheels look along -X and its roof along +X."""
    recast(s, lambda p: (p.z, p.y, high - p.x))


def tank_wagon(s, fallen):
    """A long tank on two trucks with a hatch and ladders at its middle: 10 wide, 48 long, 14 high."""
    red = FLAME
    for x in (3.4, 6.6):
        s.box((x, 24, 4.4), (.5, 45, 1), RUST)
    for y in (1.6, 8, 16, 24, 32, 40, 46.4):
        s.box((5, y, 4.4), (7.6 if y in (1.6, 46.4) else 5.4, .5, 1.1), RUST)
    for y in (4, 44):
        s.box((5, y, 5), (8, 6, .2), RUST)
        for at in range(6):
            s.box((1.6 + at * 1.35, y, 5.15), (1.1, 5.8, .12), 'rust_red')
    for y in (8, 40):
        bogie(s, y, 5, 6, 2, 5, 1.6, RUST, 4.2)
    profile = [(5.2, .3), (5.35, 1.6), (5.9, 2.9), (6.9, 3.8), (8.4, 4.25)]
    loft(s, [oval(y, (5, 9.2), r, r, 28) for y, r in profile] + [oval(y, (5, 9.2), 4.3, 4.3, 28) for y in (13, 18, 23.5, 24.5, 30, 35)] + [oval(48 - y, (5, 9.2), r, r, 28) for y, r in reversed(profile)],
         red, stain=(RUST, ragged(6, .18, 3)))
    for y in (8.6, 16, 24, 32, 39.4):
        s.drum((5, y - .12, 9.2), [(0, 4.3), (0, 4.42), (.24, 4.42), (.24, 4.3)], RUST, 28, turned(-90, 'X'))
    for out in (-1, 1):
        s.box((5 + out * 4.15, 24, 7.9), (.3, 31, .3), RUST)
        for y in (9, 19, 29, 39):
            s.box((5 + out * 2.6, y, 5.6), (.5, 2, 1.8), RUST, turned(-32 * out, 'Y'))
        # A ladder and the rail round the hatch.
        for y in (22.9, 25.1):
            s.rod([(5 + out * 4.7, y, 3.6), (5 + out * 4.8, y, 9.4), (5 + out * 3.6, y, 13), (5 + out * 2.2, y, 13.9)], .1, RUST, 6)
        for z in range(8):
            s.rod([(5 + out * 4.75, 22.9, 4 + z * .8), (5 + out * 4.75, 25.1, 4 + z * .8)], .07, RUST, 5)
        s.box((5 + out * 1.5, 24, 13.75), (1.2, 7, .14), 'rust_red')
    s.drum((5, 24, 13.2), [(0, 1.1), (.6, 1.1), (.65, 1.25), (.9, 1.2), (1.1, .5)], RUST, 16)
    for x in (3.2, 6.8):
        s.rod([(x, 20.8, 13.6), (x, 20.8, 14.6), (x, 27.2, 14.6), (x, 27.2, 13.6)], .08, RUST, 6)
    # A brake cylinder and a drain under the belly.
    s.drum((5, 20, 3.6), [(0, .7), (.2, .9), (3, .9), (3.2, .6)], DARK, 12, turned(-90, 'X'))
    hose(s, [(5, 24, 5.2), (5, 24, 3.2), (6.4, 25, 2.6), (8.4, 25, 2.8)], .35, DARK, 3)
    for y, way in ((1.4, -1), (46.6, 1)):
        for x in (1.9, 8.1):
            buffer(s, x, y, 4.3, way, RUST)
        coupling(s, 5, y, 4.1, way, DARK)
        for x in (1.3, 8.7):
            s.rod([(x, y, 5), (x, y, 7.6), (x, y - way * 1.6, 7.6), (x, y - way * 1.6, 5)], .09, RUST, 6)
    if fallen:
        lie(s, 10)


lengthwise(tank_wagon, (False,), 10, [('tank_wagon_front', 0, 24), ('tank_wagon_back', 24, 48)])
lengthwise(tank_wagon, (True,), 14, [('tank_wagon_fallen_front', 0, 24), ('tank_wagon_fallen_back', 24, 48)])


# ---- the electric engine ---------------------------------------------------------------------------------------------

def bow(s, y, z, stuff, bent=0.0):
    """The folded arms on the roof that take the current from the wire."""
    for x in (4, 11):
        s.rod([(x, y - 3, z), (x + bent, y + 2.6, z + 1.5), (x + bent * 2, y - 2.4, z + 2.4)], .16, stuff, 6)
        s.box((x, y - 3, z - .2), (.7, .8, .6), stuff)
    for shift in (-2.4, -1.4):
        s.rod([(1.9, y + shift, z + 1.9), (3, y + shift, z + 2.5), (12, y + shift, z + 2.6), (13.1, y + shift, z + 2)], .15, stuff, 6)
    s.rod([(4, y + 2.6, z + 1.5), (11, y + 2.6, z + 1.5)], .13, stuff, 6)


def electric(s, fallen):
    """A square-nosed electric engine, the same at both ends, with bows on its roof: 15 wide, 73 long, 19 high."""
    low, eaves, top = 5, 14.6, 16.6
    # Side walls with narrow openings high up, and doors by the cabs.
    slots = [(at, at + 4.4, 7, 7.9) for at in (13, 18.4, 23.8, 32, 37.4, 45, 50.4, 55.8)]
    doors = [(6.6, 9.2, .8, 8.6), (63.8, 66.4, .8, 8.6)]
    for x, way in ((1, -1), (14, 1)):
        pierced(s, (x, 3 if way > 0 else 70, low), (0, way, 0), (0, 0, 1), 67, eaves - low, .4, [(a - 3 + 0, b - 3, c, d) for a, b, c, d in slots + doors], FLAME)
        for a, b, _, _ in slots:
            s.box((x - way * .5, (a + b) / 2, low + 7.4), (.1, b - a + .4, 1.3), 'black')
            s.box((x + way * .22, (a + b) / 2, low + 8.1), (.25, b - a + .6, .3), RUST)
        for a, b, _, _ in doors:
            s.box((x - way * .3, (a + b) / 2, low + 4.6), (.2, b - a, 7.8), DARK)
            s.box((x - way * .15, (a + b) / 2, low + 6.4), (.2, 1.7, 2.6), 'black')
            for y in (a - .4, b + .4):
                s.rod([(x + way * .5, y, low - .5), (x + way * .5, y, low + 7)], .1, 'iron_pale', 6)
        s.box((x + way * .15, 36.5, low + 6.2), (.3, 52, .22), RUST)
        for y in range(12, 63, 5):
            s.box((x + way * .2, y + .6, low + 2.8), (.22, .25, 5.6), FLAME)
    # The roof is round at its shoulders and carries long raised plates.
    def vault(y, sink=0.0, narrow=0.0):
        return [(7.5 + math.copysign(abs(math.cos(a)) ** .55, math.cos(a)) * (6.9 - narrow), y, eaves - .1 + math.sin(a) ** .8 * (top - eaves - sink) if 0 < a < math.pi else eaves - .1) for a in (math.pi * i / 12 for i in range(13))]
    loft(s, [vault(1.6, .8, 1), vault(3)] + [vault(y) for y in range(6, 68, 3)] + [vault(70), vault(71.4, .8, 1)], FLAME, stain=(RUST, ragged(7, .1, 2)))
    for y, long in ((29, 13), (44, 13)):
        s.box((7.5, y, top + .25), (8.4, long, .5), RUST)
        s.box((7.5, y, top + .55), (7.8, long - .5, .12), 'container_blue' if y == 99 else RUST)
    for y in (15.5, 57.5):
        s.box((7.5, y, top + .1), (7, 6, .5), DARK)
        ribs(s, (7.5, y - 2.4, top + .5), (7.5, y + 2.4, top + .5), 6, (6, .4, .4), FLAME)
        bow(s, y - 1 if y < 36 else y + 3, top + .9, DARK, .3 if y < 36 else -.4)
    for x, y in ((11, 8), (4, 65)):
        s.drum((x, y, top - .3), [(0, .8), (.8, .8), (.9, 1.1), (1.3, .7)], DARK, 12)
    # Both faces: a lamp, three windows and a door between them.
    for y, way in ((2, -1), (71, 1)):
        for at in range(5):
            a = [(-6.6, 1), (-4.7, 0), (-1.5, -.55), (1.5, -.55), (4.7, 0), (6.6, 1)]
            (x0, d0), (x1, d1) = a[at], a[at + 1]
            start, end = Vector((7.5 + x0, y - way * d0, low)), Vector((7.5 + x1, y - way * d1, low))
            wide, turn = (end - start).length, turned(math.degrees(math.atan2(end.y - start.y, end.x - start.x)))
            middle = (start + end) / 2
            for z0, z1 in ((0, 5.6), (8.6, 9.6)):
                s.box(middle + Vector((0, 0, (z0 + z1) / 2)), (wide + .1, .4, z1 - z0), FLAME, turn)
            for side in (-1, 1):
                s.box(middle + turn @ Vector((side * (wide / 2 - .2), 0, 7.1)), (.45, .4, 3), FLAME, turn)
            s.box(middle + turn @ Vector((0, -way * .3, 7.1)), (wide - .6, .08, 2.8), 'black', turn)
        s.box((7.5, y + way * .75, low + 3), (2.6, .2, 5.4), DARK)
        s.drum((7.5, y + way * .7, low + 3.6), [(0, 1.25), (.5, 1.25), (.6, 1), (.3, .9)], FLAME, 18, turned(-90 * way, 'X'))
        s.drum((7.5, y + way * .7, low + 3.6), [(0, .95), (.35, .9)], 'porcelain_grey', 14, turned(-90 * way, 'X'))
        s.box((7.5, y - way * .2, 4), (13, 1, 2), DARK)
        for x in (2.4, 12.6):
            buffer(s, x, y + way * .3, 4.1, way, DARK, .95)
        coupling(s, 7.5, y + way * .3, 3.6, way, DARK)
        hose(s, [(5, y + way * .5, 3.6), (5.2, y + way * 1.4, 2), (6.4, y + way * 1.7, 1.2), (6.8, y + way * 1, 2)], .18, 'rubber')
        s.box((7.5, y + way * .5, 1.5), (11, .3, 1), DARK, turned(12 * way, 'X'))
        for x in (1.6, 13.4):
            s.rod([(x, y + way * .8, low), (x, y + way * .9, low + 6)], .1, 'iron_pale', 6)
    # The running gear: two long trucks and boxes between them.
    s.box((7.5, 36.5, 4.6), (12, 66, .9), DARK)
    for y in (15, 58):
        bogie(s, y, 7.5, 8.8, 3, 6, 2.2, FLAME, 4.6)
    for y in (30, 36.5, 43):
        s.box((7.5, y, 2.9), (11.4, 4.6, 3), DARK)
        for x in (1.7, 13.3):
            ribs(s, (x, y - 1.8, 2.9), (x, y + 1.8, 2.9), 5, (.2, .3, 2.6), FLAME)
    if fallen:
        # It broke its bows when it fell and lies a little flattened.
        lie(s, 15)
        recast(s, lambda p: (p.x * .95, p.y, p.z * .87))


lengthwise(electric, (False,), 15, [('electric_front', 0, 25), ('electric_middle', 25, 48)])
lengthwise(electric, (True,), 18, [('electric_fallen_front', 0, 25), ('electric_fallen_middle', 25, 48), ('electric_fallen_back', 48, 73)])


# ---- the streamlined engine ------------------------------------------------------------------------------------------

def streamlined(s):
    """A smooth cream engine with a cab in its middle and a round nose at both ends, on its side: 17, 83 and 11."""
    cream = 'train_cream'
    def ring(y, half, top, square=.62, foot=4.6):
        return [(5.5 + math.copysign(abs(math.cos(a)) ** square, math.cos(a)) * half, y, foot + (math.sin(a) ** square if 0 < a < math.pi else 0) * (top - foot)) for a in (math.pi * i / 16 for i in range(17))]
    nose = [(1.2, 1.6, 9), (1.6, 3, 11), (2.6, 4, 12.4), (4.6, 4.6, 13.2), (8, 4.9, 13.6)]
    front = [ring(y, h, t) for y, h, t in nose] + [ring(y, 5, 13.8) for y in (14, 20, 26)]
    middle = [ring(26.2, 5.1, 15), ring(27.6, 5.4, 16.6)] + [ring(y, 5.4, 16.8) for y in (33, 38, 45, 50)] + [ring(55.4, 5.4, 16.6), ring(56.8, 5.1, 15)]
    rest = [[(x, 83 - y, z) for x, y, z in r] for r in reversed(front)]
    loft(s, front + middle + rest, cream, stain=(RUST, ragged(6, .3, 4)))
    for way, at in ((1, lambda y: y), (-1, lambda y: 83 - y)):
        # Ridges on the hood, a grille, and the headlight behind its bars.
        for x in (2.6, 8.4):
            s.rod([(x, at(5), 13.1), (x, at(9), 13.9), (x, at(17), 14.2), (x, at(25.6), 14.4)], [.2, .5, .6, .5], cream, 8)
        for step in range(9):
            s.box((5.5, at(10 + step * .9), 13.95), (3.6, .3, .2), 'iron_brown')
        s.box((5.5, at(9), 13.85), (3.8, .2, .3), RUST)
        for x in (4.2, 6.8):
            s.drum((x, at(1.7), 9.6), [(0, .8), (.4, .85), (.45, .65), (.2, .6)], RUST, 14, turned(90 * way, 'X'))
        s.box((5.5, at(1.35), 7), (4.4, .5, 1.6), 'black')
        for step in range(6):
            s.box((3.6 + step * .76, at(1.05), 7), (.2, .3, 1.7), RUST)
        # The windows of the cab look out over the hood.
        for x in (3, 8):
            s.box((x, at(26.6), 15.1), (2.2, .4, 1.5), 'black', turned(-24 * way, 'X'))
            s.box((x, at(26.45), 14.3), (2.5, .4, .2), RUST)
        for out in (-1, 1):
            x = 5.5 + out * 5.35
            s.box((x, at(30.6), 13.2), (.3, 2.6, 1.9), 'black')
            for y in (29.2, 30.6, 32):
                s.box((x + out * .1, at(y), 13.2), (.24, .2, 2.1), RUST)
            s.box((x, at(34.6), 10.4), (.2, 2.4, 7), 'iron_brown')
            s.box((x + out * .06, at(34.6), 10.4), (.2, 2, 6.6), cream)
            for y in (33, 36.2):
                s.rod([(x + out * .3, at(y), 6), (x + out * .3, at(y), 13)], .1, RUST, 6)
            for z in range(5):
                s.box((5.5 + out * 5.1, at(37.6), 5.2 + z * 1.3), (.5, 1.1, .2), RUST)
        for x in (1.6, 9.4):
            s.box((x, at(1.4), 5), (1.6, .8, 1.4), RUST)
        coupling(s, 5.5, at(.8), 4, -way, DARK)
    for out in (-1, 1):
        s.box((5.5 + out * 5.05, 41.5, 8.2), (.25, 74, .3), RUST)
        s.box((5.5 + out * 5.05, 41.5, 5), (.3, 72, .9), RUST)
    # Everything it runs on: many wheels, springs and beams, rusted through.
    for y in (6.5, 41.5, 76.5):
        axle(s, y, 7, 5.5, 1.8, FLAME)
    for y in (14, 20.5, 27, 56, 62.5, 69):
        axle(s, y, 7, 5.5, 2.5, FLAME)
    for out in (-1, 1):
        x = 5.5 + out * 4.3
        for start, end in ((4, 38.5), (44.5, 79)):
            s.box((x, (start + end) / 2, 3.4), (.5, end - start, .9), RUST)
            for at in range(9):
                y = start + 1.4 + at * (end - start - 2.8) / 8
                s.stone((x + out * .2, y, 2.6), (1.2, 2.2, 1.8), FLAME, .35, 1)
                s.drum((x + out * .1, y + 1.6, 2), [(h * .3, .45 if h % 2 else .32) for h in range(6)], RUST, 8)
        s.box((x, 41.5, 3), (1.4, 5, 2.4), DARK)
    s.box((5.5, 41.5, 4.4), (8.6, 76, .9), DARK)
    lie(s, 11)


lengthwise(streamlined, (), 17, [('streamlined_front', 0, 26), ('streamlined_middle', 26, 57), ('streamlined_back', 57, 83)])


# ---- carriages -------------------------------------------------------------------------------------------------------

def carriage(s, long, stuff, fallen):
    """A round-roofed coach eaten through by rust, its windows nailed up with boards. 12 wide and 18 high."""
    windows = [(y, y + 4, 5.6, 10) for y in range(9, int(long) - 12, 7)]
    doors = [(2.4, 5.4, .6, 9.6), (long - 5.4, long - 2.4, .6, 9.6)]
    low, eaves = 4.4, 14.6
    for x, way in ((.6, -1), (11.4, 1)):
        holes = [(a, b, c, d) if way > 0 else (long - b, long - a, c, d) for a, b, c, d in windows + doors]
        pierced(s, (x, 0 if way > 0 else long, low), (0, way, 0), (0, 0, 1), long, eaves - low, .3, holes, stuff)
        for a, b, c, d in windows:
            for edge in (c, d):
                s.box((x + way * .16, (a + b) / 2, low + edge), (.2, b - a + .7, .3), stuff)
            for y in (a, b):
                s.box((x + way * .16, y, low + (c + d) / 2), (.2, .3, d - c), stuff)
            if fallen:
                if s.chance.random() < .5:
                    s.box((x - way * .1, a + 1, low + 6.8), (.1, 1.6, 1.2), 'iron_pale', turned(s.chance.uniform(-9, 9), 'X'))
                continue
            for at in range(6):
                if s.chance.random() < .85:
                    s.box((x - way * .25, a + .35 + at * .66, low + (c + d) / 2), (.16, .6, d - c + .5), 'wood_grey', turned(s.chance.uniform(-2, 2), 'X'))
        for at in range(int(long / 4)):
            s.box((x + way * .2, at * 4 + 2, low + .5), (.16, 3.7, .9), stuff)
        s.box((x, long / 2, low - .8), (.3, long * .42, 1.5), stuff)
    # The roof is one sheet with holes that rust ate into it.
    steps, along = 18, int(long * 1.1)
    rag(s, [[(6 - math.cos(math.pi * c / steps) * 5.9, r * long / along, eaves - .2 + math.sin(math.pi * c / steps) ** .75 * 3.4) for c in range(steps + 1)] for r in range(along + 1)], stuff, ragged(2.2, .5 if fallen else .42, 6), .16)
    for y in range(4, int(long), 8):
        s.rod([(6 - math.cos(math.pi * c / 8) * 5.7, y, eaves - .4 + math.sin(math.pi * c / 8) ** .75 * 3.3) for c in range(9)], .16, stuff, 5)
        s.drum((6, y + 2, 17.6), [(0, .5), (.4, .5), (.45, .75), (.6, .3)], stuff, 10)
    # The boards of its floor, and the ends with an open door.
    for at in range(9):
        s.box((1.3 + at * 1.18, long / 2, low + .2), (1.1, long - .6, .25), 'wood_dark' if fallen else 'wood_grey')
    for y, way in ((.3, -1), (long - .3, 1)):
        pierced(s, (.6, y, low), (1, 0, 0), (0, 0, 1), 10.8, eaves - low + .4, .3, [(4, 6.8, .4, 8.4)], stuff)
        half = [(6 - math.cos(math.pi * c / 12) * 5.7, y, eaves + .1 + math.sin(math.pi * c / 12) ** .75 * 3) for c in range(13)]
        first = s.add(half)
        s.face([first + c for c in range(13)], stuff)
        s.face([first + c for c in reversed(range(13))], stuff)
        for x in (3.6, 8.4):
            s.box((x, y + way * .5, 9), (.4, .9, 8.8), stuff)
        for x in (2.2, 9.8):
            buffer(s, x, y, 4, way, DARK if not fallen else stuff)
        coupling(s, 6, y, 3.8, way, DARK if not fallen else stuff)
    s.box((6, long / 2, 4), (8, long - 1, .7), stuff)
    for y in (9.5, long - 9.5):
        bogie(s, y, 6, 6.4, 2, 6.4, 1.75, DARK if not fallen else stuff, 4)
    s.box((3.4, long / 2, 2.8), (2.6, 3.4, 2), stuff)
    for y in (long * .4, long * .6):
        s.rod([(8, long * .28, 3.6), (8, y, 2.2), (8, long * .72, 3.6)], .14, stuff, 6)
    if fallen:
        # It lies with its wheels to the back.
        recast(s, lambda p: (p.y, 18 - p.z, 12 - p.x))


lengthwise(carriage, (60, FLAME, False), 12, [('carriage_front', 0, 30), ('carriage_back', 30, 60)])
lengthwise(carriage, (64, 'train_bronze', True), 18, [('carriage_fallen_right', 0, 30), ('carriage_fallen_left', 30, 64)], 0)


def goods_van(s):
    """A closed van on its side, its doors gone and its panels eaten through: 19, 69 and 16."""
    skin, long = 'rust_brown', 69
    side = [(4, 9, .6, 11), (60, 65, .6, 11)] + [(y, y + 6, 6.6, 11.4) for y in (18, 27, 36, 45)]
    for x, way in ((.8, -1), (15.2, 1)):
        # The flank it lies on kept its panels.
        holes = [(a, b, c, d) if way > 0 else (long - b, long - a, c, d) for a, b, c, d in side] if way < 0 else []
        pierced(s, (x, 0 if way > 0 else long, 4.6), (0, way, 0), (0, 0, 1), long, 12, .3, holes, skin)
        for y in range(0, 70, 9):
            s.box((x + way * .25, min(y + .2, long - .2), 10.6), (.4, .4, 12.2), DARK)
    for a, b, c, d in side[2:]:
        # What is left of the torn sheet hangs in the openings.
        centre = Vector((.8, (a + b) / 2, 4.6 + (c + d) / 2))
        burst = ragged(1.4, 0, a)
        rag(s, [[(.8, b - (b - a) * k / 14, 4.6 + c + (d - c) * r / 12) for k in range(15)] for r in range(13)], skin, lambda p: .78 - max(abs(p.y - centre.y) / (b - a), abs(p.z - centre.z) / (d - c)) * 2 + burst(p) * .7)
    for a, b, *_ in side[:2]:
        for y in (a - .3, b + .3):
            s.box((.7, y, 10.4), (.8, .7, 12), 'wood_dark')
    ridge = [(-7.4, 0), (-7.2, 1.2), (-4, 2), (0, 2.4), (4, 2), (7.2, 1.2), (7.4, 0)]
    rag(s, [[(8 + x, y, 16.5 + z) for x, z in ridge] for y in range(0, 70)], 'rust_red', ragged(3, .38, 8), .16)
    for y in range(0, 70, 9):
        s.rod([(8 + x, min(y + .2, 68.8), 16.6 + z) for x, z in ridge], .2, DARK, 5)
    for y, way in ((.2, -1), (68.8, 1)):
        pierced(s, (.8, y, 4.6), (1, 0, 0), (0, 0, 1), 14.4, 12.2, .3, [(2, 5.4, 6, 9), (9.4, 12.6, 6, 9)], 'rust_red')
        for z in (6.6, 9.6, 14.6):
            s.box((8, y + way * .2, z), (14, .3, .7), 'wood_dark')
        for x in (3, 13):
            buffer(s, x, y, 4.2, way, DARK, .9)
        coupling(s, 8, y, 4, way, DARK)
    s.box((8, long / 2, 4.3), (14.4, long - .4, .5), skin)
    for x in (4, 12):
        s.box((x, long / 2, 3.7), (.6, long - 1, .9), DARK)
    for y in (12, 57):
        bogie(s, y, 8, 7.6, 2, 7, 1.9, DARK, 4)
    s.drum((5, 31, 3), [(0, .8), (.2, 1), (4.8, 1), (5, .7)], DARK, 12, turned(-90, 'X'))
    recast(s, lambda p: (p.z, p.y, 16 - p.x))


lengthwise(goods_van, (), 19, [('goods_van_front', 0, 23), ('goods_van_middle', 23, 46), ('goods_van_back', 46, 69)])


# ---- the trains of the steelworks ------------------------------------------------------------------------------------

WORN = 'steel_dark'


@model()
def coke_wagon(s):
    """An open wagon of boards and iron that carried coke: 8, 32 and 10."""
    for x in (.5, 7.5):
        for z in range(4):
            s.box((x, 16, 5 + z * 1.18), (.35, 29, 1.12), 'iron')
        for y in range(2, 32, 4):
            s.box((x + (.25 if x > 4 else -.25), y, 6.8), (.3, .5, 5.2), WORN)
    for y in (1.6, 30.4):
        for z in range(4):
            s.box((4, y, 5 + z * 1.18), (7.2, .35, 1.12), 'iron')
        for z in range(3):
            s.box((4, y + (.25 if y > 9 else -.25), 5.6 + z * 1.4), (7.4, .3, .4), WORN)
    for at in range(13):
        s.box((4, 2.7 + at * 2.2, 4.4), (6.8, 2.1, .25), 'wood_dark')
    for y in (9, 16, 23):
        s.box((4, y, 4.7), (6.9, .3, .3), WORN)
    for x in (2.6, 5.4):
        s.box((x, 16, 3.7), (.5, 29, .9), WORN)
    for y in (6, 26):
        bogie(s, y, 4, 4.6, 2, 4, 1.35, WORN, 3.6)
    for y, way in ((1.6, -1), (30.4, 1)):
        s.box((4, y, 3.7), (7.4, .5, 1), WORN)
        for x in (1.4, 6.6):
            buffer(s, x, y, 3.7, way, WORN, .6)
        coupling(s, 4, y, 3.6, way, WORN)
    s.drum((7.9, 27, 6.5), [(0, .9), (.12, .9)], WORN, 16, turned(90, 'Y'))


@model()
def ladle_wagon(s):
    """The sagging frame that carried a ladle of steel between two trucks: 12, 40 and 5."""
    line = [(1, 3.6), (9.5, 3.6), (12, 3), (15, 1.5), (20, 1), (25, 1.5), (28, 3), (30.5, 3.6), (39, 3.6)]
    for x in (1.2, 10.8):
        loft(s, [[(x - .35, y, z - .9), (x + .35, y, z - .9), (x + .35, y, z + (1.3 if 9 < y < 31 else .9)), (x - .35, y, z + (1.3 if 9 < y < 31 else .9))] for y, z in line], WORN, False)
        for start, end in zip(line, line[1:]):
            s.rod([(x, start[0], start[1] + (1.35 if 9 < start[0] < 31 else .95)), (x, end[0], end[1] + (1.35 if 9 < end[0] < 31 else .95))], .3, 'iron', 6)
    for y in (1, 9.6, 30.4, 39):
        s.box((6, y, 3.6), (10, .7, 1.7), WORN)
    for y in (5.2, 34.8):
        for x in (2.4, 6, 9.6):
            s.box((x, y, 4.1), (1.3, 8, .25), 'iron')
        s.box((6, y, 4.1), (8.8, 1.4, .3), 'iron')
        bogie(s, y, 6, 6, 2, 4.4, 1.3, WORN, 3.4)
    for y in (12.5, 27.5):
        for start, end in (((1.4, y - 2, 3), (10.6, y + 2, 3)), ((10.6, y - 2, 3), (1.4, y + 2, 3))):
            s.rod([start, end], .22, WORN, 6)
    for y, way in ((.8, -1), (39.2, 1)):
        for x in (2.2, 9.8):
            buffer(s, x, y, 3.7, way, WORN, .8)
        coupling(s, 6, y, 3.4, way, WORN)


@model()
def ladle(s):
    """A great iron pot for molten steel, hung between two ribbed weights, with the wheel that tips it: 12, 20 and 8."""
    s.drum((6, 10, 0), [(0, 3.6), (.5, 4.1), (1.6, 4), (1.7, 4.3), (2, 4.3), (2.2, 4.7), (4.6, 4.9), (4.7, 5.2), (5.2, 5.2), (5.4, 4.7), (6.9, 4.6), (7, 4.9), (7.8, 4.9), (8, 4.5), (7.6, 4), (4, 3.7), (2.4, 2.4)], WORN, 30)
    s.drum((6, 10, 2.3), [(0, 2.5), (.1, 2.5)], 'char', 20)
    for way in (-1, 1):
        y = 10 + way * 7.2
        loft(s, [oval(y + d, (6, 3.9), h, v, 16, .6) for d, h, v in ((-2.6, 4.9, 1.5), (-2.2, 5.4, 1.8), (2.2, 5.4, 1.8), (2.6, 4.9, 1.5))], WORN, False)
        s.box((6, y, 5.6), (9.4, 3.4, .4), 'iron')
        s.box((6, y, 2.4), (10.2, 4.4, .4), 'iron')
        for x in (3, 9):
            s.box((x, y + way * 2.6, 3.9), (3.4, .3, 1.5), 'black')
            s.box((x, y + way * 2.7, 3.9), (3.8, .2, .3), 'iron')
        s.box((6, 10 + way * 4.7, 4), (3, 2, 2.2), WORN)
    # The hand wheel.
    turn = turned(90, 'X')
    spot = Vector((9.4, .1, 3.2))
    s.rod([spot + turn @ Vector((math.cos(a) * 1.4, math.sin(a) * 1.4, 0)) for a in around(17)] + [spot + turn @ Vector((1.4, 0, 0))], .14, 'iron', 6)
    for a in around(6):
        s.rod([spot, spot + turn @ Vector((math.cos(a) * 1.75, math.sin(a) * 1.75, 0))], .1, 'iron', 5)
    s.rod([spot, spot + Vector((0, 2.4, 0))], .28, 'iron', 8)


@model()
def flat_wagon(s):
    """A low flat wagon with a bed of chequered iron: 8, 16 and 3."""
    s.box((4, 8, 2.6), (7.6, 14.6, .3), 'iron_brown')
    for at in range(11):
        for across in range(5):
            s.box((1.1 + across * 1.45, 1.6 + at * 1.28, 2.78), (.9, .12, .06), 'iron', turned(45 if (at + across) % 2 else -45))
    for x in (.35, 7.65):
        s.box((x, 8, 2.5), (.3, 14.8, .8), WORN)
    for y in (.8, 15.2):
        s.box((4, y, 2.4), (7.6, .4, .8), WORN)
    for y in (2.6, 4.8, 11.2, 13.4):
        axle(s, y, 6, 4, .9, WORN)
        for x in (1.6, 6.4):
            s.box((x, y, 1.8), (.4, .8, 1), WORN)
    for y, way in ((.6, -1), (15.4, 1)):
        s.rod([(3.3, y, 2.2), (3.2, y + way * .8, 2.2), (4.8, y + way * .8, 2.2), (4.7, y, 2.2)], .15, WORN, 6)
