"""The night desk of the hotel. The lobby lies eleven metres down, so reception has moved to the head of the stairs, with the bell, the keys
and the clerk. The stairs still lead to the lobby, and there is still a sign that says so.

Metres. x is east, y is north, the floor is 0; one comes in from the east.
"""
import numpy as np

from kit.building import FOLDER, Build, Skin, turn

WEST, SOUTH, EAST, NORTH, HIGH = -3.6, -3., 3.6, 3., 2.9
WELL_AT = -.6, 1.55, 3.2, 2.85                                # the hole in the floor over the stairs: west, south, east, north
WATER, DEEP = -.95, -4.2                                      # where the sea stands on the stairs, and as far down as they are built
WAY_OUT, ARRIVAL, CLERK_AT = (EAST, -1.5, 0), (2.5, -1.5, .05), (-2.75, -.7, .03)
LAMP, WELL = (-1.75, .35, 1.62), (2.4, 2.2, -.6)
GLOWS = {'lamplight': Skin(f'{FOLDER}lamplight.dds', f'{FOLDER}lamplight_n.dds', shine=.6, gloss=40., glow=(1., .74, .42))}


def door():
    """The rusty leaf that every stair house of the city has, as a thing one can open. Looks to -Y, a finger before the wall."""
    b = Build(191)
    b.box('concrete', (-.64, -.12, 0), (.64, .0, 2.27), .015, .8)
    b.box('rust', (-.51, -.16, .04), (.51, -.11, 2.11), .012, 1.)
    for z in (.30, 1.30): b.box('rust', (-.40, -.175, z), (.40, -.155, z + .62), .012, .85)
    b.rod('steel', [(.36, -.16, .98), (.36, -.23, .98), (.36, -.23, 1.16), (.36, -.16, 1.16)], .012, 8)
    for z in (.32, 1.05, 1.8): b.rod('steel', [(-.52, -.15, z), (-.52, -.15, z + .13)], .018, 8)
    b.solid_box((-.62, -.17, 0), (.62, 0, 2.25))
    return b


def words(b, text, size, at, material, thick, way=0):
    """A word on a wall, round its middle. ``way`` turns it from looking to -Y."""
    from street import lettering
    for _, line in lettering(text, size): b.rod(material, np.c_[line[:, 0], np.full(len(line), -.006), line[:, 1]] @ turn('z', way).T + np.asarray(at), thick, 6)


def shell(b):
    """Walls, floor, ceiling, and the stairs down into the water."""
    x0, y0, x1, y1 = WELL_AT
    for low, high in (((WEST, SOUTH), (EAST, y0)), ((WEST, y0), (x0, NORTH)), ((x1, y0), (EAST, NORTH)), ((x0, y1), (x1, NORTH))): b.box('tiles', (*low, -.25), (*high, 0), .004, .9, solid=True)
    b.box('concrete', (WEST, SOUTH, HIGH), (EAST, NORTH, HIGH + .2), .01, .8, solid=True)
    for low, high in (((WEST - .25, SOUTH - .25), (EAST + .25, SOUTH)), ((WEST - .25, NORTH), (EAST + .25, NORTH + .25)), ((WEST - .25, SOUTH), (WEST, NORTH)), ((EAST, SOUTH), (EAST + .25, NORTH))):
        b.box('pink', (*low, -.02), (*high, HIGH + .02), .004, .95, solid=True)
    for low, high in (((WEST, SOUTH), (EAST, SOUTH + .03)), ((WEST, NORTH - .03), (EAST, NORTH)), ((WEST, SOUTH), (WEST + .03, NORTH)), ((EAST - .03, SOUTH), (EAST, -2.16)), ((EAST - .03, -.84), (EAST, NORTH))):       # the lower wall is green, with a line over it
        b.box('mint', (*low, .12), (*high, 1.05), .004, .85), b.box('leather', (*low, 0), (*high, .12), .008, .9), b.box('yolk', (*low, 1.05), (*high, 1.10), .008, .9)
        b.box('cream', (*low, HIGH - .16), (*high, HIGH), .012, .9), b.box('cream', (*low, HIGH - .26), (*high, HIGH - .21), .008, .85)
    for low, high in (((x0 - .2, y0 - .2), (x1 + .2, y0)), ((x0 - .2, y1), (x1 + .2, y1 + .15)), ((x0 - .2, y0), (x0, y1)), ((x1, y0), (x1 + .2, y1))): b.box('slime' if low[0] >= x1 else 'mint', (*low, DEEP), (*high, -.02), .004, .5, solid=True)
    rise, run = .2, .27
    for n in range(1, 21):
        z, x = -n * rise, x0 + (n - 1) * run
        if x + run > x1: break
        paint, shade = ('slime', .7) if z < WATER + .25 else ('concrete', .9 - .02 * n)
        b.box(paint, (x, y0, z - .3), (x + run + .02, y1, z), .012, shade), b.box('yolk' if z > WATER else 'slime', (x, y0 + .02, z), (x + .04, y1 - .02, z + .006), .002, .8)
    many = int((x1 - x0) / run)
    slope = np.array([(x0, y0, 0), (x1, y0, -many * rise), (x1, y1, -many * rise), (x0, y1, 0)])
    b.solids.append((slope, np.array([(0, 1, 2), (0, 2, 3)])))                 # feet go down it as on a ramp
    b.box('slime', (x0, y0, DEEP), (x1, y1, DEEP + .1), .004, .3)


def desk(b, chance):
    """A counter with a stone top, the bell, the book, and behind it a board with forty four hooks. One key is missing."""
    west, east, south, north, top = -2.15, -1.45, -2.1, .75, 1.08
    b.box('planks', (west, south, 0), (east, north, top - .06), .015, .9, solid=True), b.box('cream', (west - .06, south - .08, top - .06), (east + .10, north + .08, top), .018, 1., solid=True)
    for y in np.arange(south + .12, north - .4, .56): b.box('leather', (east, y, .16), (east + .025, y + .46, .92), .012, .95), b.box('yolk', (east + .02, y + .05, .84), (east + .03, y + .41, .86), .003)
    words(b, 'NIGHT DESK', .20, (east + .035, (south + north) / 2, .46), 'yolk', .013, 90)
    b.turned('yolk', [(.062, 0), (.066, .008), (.058, .02), (.045, .042), (.02, .056), (.006, .058), (.006, .068), (0, .07)], (-1.62, -1.05, top), sides=22)
    b.box('leather', (-1.98, -.62, top), (-1.60, -.08, top + .035), .008, .9), b.box('bone', (-1.97, -.60, top + .035), (-1.61, -.10, top + .05), .004, 1.)      # the guest book
    for y in np.linspace(-.55, -.15, 9): b.box('rubber', (-1.94, y, top + .05), (-1.94 + chance.uniform(.10, .28), y + .004, top + .0515), .0005)
    b.rod('steel', [(-1.70, -.30, top + .056), (-1.60, -.20, top + .06)], .005, 6)
    b.turned('yolk', [(.10, 0), (.10, .015), (.02, .03), (.014, .30), (0, .30)], (-1.75, .35, top), sides=20), b.turned('mint', [(.17, .27), (.10, .44), (.02, .45)], (-1.75, .35, top), sides=24), b.turned('lamplight', [(0, .22), (.055, .26), (.05, .33), (0, .36)], (-1.75, .35, top), sides=16)
    board, y0, z0 = WEST + .04, -1.75, 1.25
    b.box('planks', (WEST, y0 - .1, z0 - .1), (board, y0 + 2.12, z0 + 1.12), .01, .85)
    for n in range(44):
        y, z = y0 + .1 + (n % 11) * .183, z0 + .93 - (n // 11) * .24
        b.rod('yolk', [(board, y, z), (board + .03, y, z), (board + .035, y, z + .015)], .004, 5)
        if n == 0: continue                                   # eleven oh one is out
        lean = chance.normal(0, 6)
        key = Build(1)
        key.turned('yolk', [(.018, -.003), (.018, .003)], (0, 0, -.02), turn('y', 90), 10), key.rod('yolk', [(0, 0, -.035), (0, 0, -.09)], .004, 5), key.box('yolk', (-.002, 0, -.09), (.002, .016, -.075), .0005), key.box('red', (-.003, -.022, -.165), (.003, .022, -.10), .001, chance.uniform(.8, 1.))
        b.add(key, (board + .03, y, z), turn('x', lean))
    words(b, 'KEYS', .13, (board + .01, y0 + 1.01, z0 + 1.16), 'cream', .010, 90)


def room():
    """Everything that does not move."""
    b, chance = Build(193), np.random.default_rng(193)
    shell(b), desk(b, chance)
    x0, y0, x1, y1 = WELL_AT
    for x in np.linspace(x0 + .5, x1, 4): b.rod('steel', [(x, y0 - .08, 0), (x, y0 - .08, .95)], .022, 9)
    for z in (.5, .95): b.rod('yolk' if z > .9 else 'steel', [(x0 + .5, y0 - .08, z), (x1 + .1, y0 - .08, z)], .024 if z > .9 else .014, 9)
    b.solid_box((x0 + .45, y0 - .12, 0), (x1 + .1, y0 - .04, 1.))
    words(b, 'LOBBY', .34, (.5, NORTH - .035, 1.72), 'red', .026)      # the state of things: an arrow that points down the stairs
    for a in ((1.35, 1.95), (1.35, 1.95)): b.rod('red', [(a[0], NORTH - .04, 1.99), (2.05, NORTH - .04, 1.62)], .022, 7)
    b.rod('red', [(1.78, NORTH - .04, 1.62), (2.05, NORTH - .04, 1.62), (2.0, NORTH - .04, 1.86)], .022, 7)
    b.box('planks', (-.75, SOUTH + .02, .40), (1.45, SOUTH + .52, .47), .012, .95, solid=True)      # where guests wait
    for x in (-.6, 1.3): b.box('planks', (x - .04, SOUTH + .05, 0), (x + .04, SOUTH + .48, .40), .01, .75)
    b.cushion('leather', (-.70, SOUTH + .05, .47), (1.40, SOUTH + .50, .57), 4), b.cushion('leather', (-.70, SOUTH + .035, .62), (1.40, SOUTH + .13, 1.02), 4)
    face = turn('x', 90)                                       # the clock. It has stood at five to checkout for a long time
    b.turned('yolk', [(.24, 0), (.24, .05), (.205, .06)], (.35, SOUTH + .03, 2.05), turn('z', 180) @ face, 32), b.turned('bone', [(0, .045), (.206, .045)][::-1], (.35, SOUTH + .03, 2.05), turn('z', 180) @ face, 32)
    for n in range(12):
        a = n * np.pi / 6
        b.rod('rubber', [(.35 + r * np.sin(a), SOUTH + .08, 2.05 + r * np.cos(a)) for r in (.165, .19)], .004, 5)
    for a, long in ((np.radians(-30), .13), (np.radians(-2.5), .10)): b.rod('rubber', [(.35, SOUTH + .083, 2.05), (.35 - long * np.sin(a), SOUTH + .083, 2.05 + long * np.cos(a))], .006, 5)
    for low, high in (((EAST - .2, SOUTH), (EAST, SOUTH + .2)), ((WEST, NORTH - .2), (WEST + .2, NORTH))): b.box('pink', (*low, 0), (*high, HIGH), .02, .85)
    b.turned('glass', [(0, -.12), (.10, -.10), (.16, -.03), (.17, 0)], (.4, 0, HIGH), sides=20), b.turned('yolk', [(.19, -.02), (.19, 0)], (.4, 0, HIGH), sides=20)
    return b


def belongings():
    """What the guests have left with him, and what he has for the night."""
    return [('suitcase', (1.75, -2.6, 0), 80), ('suitcase', (2.25, -2.55, 0), 100), ('suitcase', (3.05, .9, 0), 0), ('radio', (-1.85, -1.75, 1.08), 100), ('whiskey', (-3.25, .9, 0), 0), ('chair', (-3.0, 1.35, 0), 150),
            ('locker', (-3.2, 2.5, 0), 180), ('nuka machine', (3.1, .1, 0), 270), ('cigarettes', (-1.62, -1.45, 1.08), 40)]


def everything():
    b = room()
    b.add(door(), WAY_OUT, turn('z', -90))
    return b
