"""The ordinary city between the towers: offices, a warehouse, and lots where only the foundations are left. All of it is our own design.

    blender -b --python city.py -- ruin_offices_corner final renders front,above

Metres, Z up, the front looks along -Y, the origin lies on the ground in the middle of the front edge.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np

import ruins
from ruinkit import (WHOLE, Works, assemble, bar, beam, bent_beam, big_pieces, block, export, fallen_floor, fallen_wall, mast, noise3, pictures, plate, polygon, rebar, shifted, turned, wounds)
from ruins import Side, UP, clutter, core, corners, doorway, front, ledge, partitions, rubble, stairs, window


def broken(w, bites, stands, fall=(0., 0.), ragged=1.6):
    """Damage from holes, under a broken top that comes down along the plan by so many metres a metre."""
    holes = wounds(bites, ragged, 4.5)
    seed = w.chance.uniform(0, 90, 3)

    def field(p):
        p = np.asarray(p, float)
        top = stands + fall[0] * p[..., 0] + fall[1] * p[..., 1] + 2.6 * noise3((p + seed) * (1, 1, .2), 5.)
        return np.minimum(holes(p), top - p[..., 2])
    return field


def offices(w, wide, deep, levels, bays, field, wall, second, crown=1.2, shaft=(0., 3.4), door=0.):
    """An office building: a stone or brick front on every side, floors on columns, a shaft for the lift."""
    centre, half = np.array([0., .35 + deep / 2]), np.array([wide / 2, deep / 2])
    held = shifted(field, -.7)
    for k in range(4):
        side = Side(centre, k)
        long, v = half if k % 2 == 0 else half[::-1]
        lines = np.linspace(-long + 1.3, long - 1.3, bays[k % 2] + 1)
        skip = (lambda a, b, s: abs((a + b) / 2 - door) < 1.6 and s <= 0) if k == 0 else (lambda a, b, s: False)
        front(w, side, lines, v, levels, field, held, wall=wall if k != 2 else second, thick=.42, proud=.2, crown=crown, raised=.1 if k != 2 else 0, skip=skip)
        for z, size in ((levels[1], .42), (levels[-1] + .1, .7)):
            ledge(w, side, -long, long, v + .1, z, field, size, size * .9)
    corners(w, centre, half, levels, field, held, size=1.25, crown=crown + .4, wall=wall)
    xs, ys = np.linspace(-half[0] + .3, half[0] - .3, bays[0] + 1), np.linspace(.65, deep + .05, bays[1] + 1)
    decks = [WHOLE]
    for s, z in enumerate(levels[1:], 1):
        deck = shifted(field, w.chance.uniform(-2.4, -.5))
        decks.append(deck)
        plate(w, (0, 0, z), (1, 0, 0), (0, 1, 0), xs, ys, .30, 'stone', deck, (1, 1, 0, 0), .55, .9, .6, tone=.85)
    plate(w, (0, 0, .3), (1, 0, 0), (0, 1, 0), xs, ys, .45, 'stone_dark', WHOLE, (1, 1, 1, 1))
    for x in xs[1:-1:2]:
        for y in ys[1:-1]:
            if abs(x - shaft[0]) > 3 or abs(y - deep + shaft[1]) > 3.4:
                mast(w, np.array(polygon(4, .42, 45)) + (x, y), levels, 'stone', shifted(field, .5), 1, top=True, held=held)
    lift, room = np.array([shaft[0], deep - shaft[1]]), np.array([2.7, 2.6])
    core(w, lift, room, levels, shifted(field, 1.6))
    stairs(w, Side(lift, 0), 0, 0, 1.2, levels, shifted(field, 1.2))
    for low, high in zip(levels[:-1], levels[1:]):
        partitions(w, centre, half, room, low + .02, high - .3, shifted(field, -.4), 4)
    clutter(w, centre, half, room, levels, field, decks)
    doorway(w, .35, 1.25, 3.2, .3, (38, None), 2.4, frames=((.7, .5), (.3, .25)), x=door)


def storeys(first, step, count):
    return np.r_[0., first + step * np.arange(count)]


def ruin_offices_corner(w):
    """Eight storeys whose eastern corner has come down into the street."""
    levels = storeys(5.0, 3.6, 7)
    field = broken(w, [((14, -2, 24), (11, 12, 13)), ((13, 3, 11), (7, 8, 7)), ((-13, 20, 25), (7, 7, 6)), ((-4, 0, 15), (2.4, 4, 2.6))], 25.5, (-.32, 0))
    offices(w, 27, 19, levels, (7, 5), field, 'stone', 'brick', door=-3.6)
    for foot, long, wide, slope, turn in (((9.6, 3.6, .8), 8, 5.6, 40, 14), ((12.6, 10.8, .8), 7, 6, 33, 96), ((6.4, 6.6, .5), 6, 5, 52, -20)):
        fallen_floor(w, foot, long, wide, slope, turn)
    clear = lambda x, y: abs(x) > 13.8 or not .4 < y < 19 or x > 4
    rubble(w, [((13, -2.4), 7.5, 3.6), ((17, 6), 6.4, 3.0), ((8, 4), 5, 2.4), ((5, -4.6), 4.6, 1.5), ((-12, 22), 5.2, 2.0), ((20, -5), 4.4, 1.2), ((0, 21.6), 4.6, 1.2), ((-15.4, 12), 3.4, .9)], 300, clear, 1.4)
    big_pieces(w, [('wall', (15.5, -7), 20, 3), ('parapet', (6.4, -8.2), 8, 5), ('beam', (19.6, 2), 70, 6), ('parapet', (21, 10), 80, 4.4)])
    return [((8, 4, 9), 3.4), ((-6, 3, 14), 2.8)]


def ruin_offices_slab(w):
    """A long brick block, five storeys once, burnt out and broken in the middle down to its first floor."""
    levels = storeys(4.6, 3.5, 5)
    field = broken(w, [((3, 6, 19), (8.4, 14, 13.6)), ((-20, 0, 21), (7, 9, 8)), ((21, 15, 17), (6, 7, 6)), ((-9, 16, 11), (4, 4, 5))], 20.5, (0, -.12))
    offices(w, 43, 15, levels, (12, 4), field, 'brick', 'brick', 1.0, (-13.4, 3.3), 9.)
    for foot, long, wide, slope, turn in (((1.6, 4, .6), 7, 6.4, 34, 4), ((5.8, 10.6, .6), 7, 6, 38, 178), ((-1.6, 9.4, .4), 6, 4.8, 28, 120)):
        fallen_floor(w, foot, long, wide, slope, turn)
    clear = lambda x, y: not .4 < y < 15 or -6 < x < 11
    rubble(w, [((3, -2.2), 7.2, 3.0), ((2, 7), 6.4, 2.8), ((4, 18), 7, 2.6), ((-19, -1.8), 5, 1.8), ((-23.4, 7), 4, 1.4), ((22, 17.6), 5.4, 2.0), ((-9, 17.6), 4.6, 1.6), ((11, -2.6), 3.8, 1.0)], 320, clear, 1.2)
    big_pieces(w, [('wall', (-3.6, -5.8), 4, 2), ('parapet', (8.4, -5.2), 14, 5), ('beam', (0, -8), 30, 6), ('wall', (6.8, 20.6), 184, 3)])
    return [((-8, 3, 8), 4.2), ((13, 3, 11), 3.6), ((-15, 12, 6), 3.)]


def saw_roof(w, wide, deep, eaves, field):
    """A roof of sheds, each with a slope of tin and an upright of glass, on trusses that have begun to sag."""
    run = wide / 6
    for n in range(6):
        x0 = -wide / 2 + n * run
        for y in np.linspace(.6, deep, 6):
            foot, head = np.array([x0, y, eaves]), np.array([x0, y, eaves + 2.9])
            end = np.array([x0 + run, y, eaves])
            if min(field(np.array([foot, end]))) < .2:
                if max(field(np.array([foot, end]))) > .2:
                    bent_beam(w, [foot, (foot + end) / 2 - (0, 0, 1.4), end - (.6, 0, 4.4)], .2, .28)
                continue
            beam(w, foot, head, .2, .2)
            beam(w, head, end, .2, .26)
            beam(w, foot, end, .2, .2)
            bar(w, [(foot + end) / 2, (head + end) / 2], .06)
            bar(w, [(foot + end) / 2, head], .06)
        slope = np.array([run, 0, -2.9]) / math.hypot(run, 2.9)
        for sheet in range(12):
            y = .6 + (deep - .6) * sheet / 12
            gone = shifted(field, w.chance.uniform(-2.6, .4))
            if w.chance.random() < .22:
                continue
            plate(w, (x0, y, eaves + 3.05 + w.chance.uniform(0, .05)), slope, (0, 1, 0), np.linspace(-.1, math.hypot(run, 2.9) + .1, 4), [0, (deep - .6) / 12 + .06], .03, 'tin', gone, (1, 1, 1, 1), .4, 0, .3, tone=w.chance.uniform(.65, 1.))


def ruin_warehouse(w):
    """A brick warehouse with a saw roof, half of it fallen in, and a dock where the lorries stood."""
    wide, deep, eaves = 44., 26., 7.4
    field = broken(w, [((13, 20, 9), (12, 12, 8)), ((22, 25, 4), (9, 7, 9)), ((-22, 4, 9.5), (4, 5, 4)), ((-3, 26, 8), (5, 4, 5))], 30, ragged=1.2)
    centre, half = np.array([0., .35 + deep / 2]), np.array([wide / 2, deep / 2])
    levels = np.array([0., eaves])
    doors = (-12.6, 0., 12.6)
    for k in range(4):
        side = Side(centre, k)
        long, v = half if k % 2 == 0 else half[::-1]
        lines = np.linspace(-long + .6, long - .6, 14 if k % 2 == 0 else 8)
        skip = (lambda a, b, s: any(abs((a + b) / 2 - d) < 1.8 for d in doors) and s <= 0) if k == 0 else (lambda a, b, s: False)
        front(w, side, lines, v, levels, field, WHOLE, wall='brick', thick=.36, proud=.18, crown=.8, raised=0, tall=2.4, head=1.1, bars=3, skip=skip)
        ledge(w, side, -long, long, v + .08, eaves + .7, field, .3, .3, 'stone')
    corners(w, centre, half, levels, field, WHOLE, size=1., crown=1.1, wall='brick')
    plate(w, (0, 0, 1.05), (1, 0, 0), (0, 1, 0), np.linspace(-half[0] + .3, half[0] - .3, 8), np.linspace(.4, deep + .1, 5), 1.2, 'stone_dark', WHOLE, (1, 1, 1, 1))
    block(w, (0, -1.6, .5), (19, 1.9, .55), 'stone')
    for x in np.arange(-18, 18.1, 2.4):
        if w.chance.random() < .6:
            block(w, (x, -3.55, .62), (.32, .1, .24), 'steel_dark', turned(0, w.chance.uniform(-14, 14), 0))
    for n, d in enumerate(doors):
        beam(w, (d - 1.75, .3, 4.9), (d + 1.75, .3, 4.9), .3, .4)
        hung = (.0, 2.6, 1.2)[n]
        if hung:
            plate(w, (d - 1.5, .1, 4.7 - hung), (1, 0, 0), UP, [0, 1.5, 3.], [0, hung / 2, hung], .06, 'tin', WHOLE, tone=.7)
    for x in np.linspace(-half[0], half[0], 7)[1:-1]:
        for y in (9., 17.6):
            top = eaves if field(np.array([[x, y, eaves]]))[0] > .2 else w.chance.uniform(2.6, 5.)
            beam(w, (x, y, 1.0), (x + w.chance.normal(0, .1), y, top), .3, .3, up=(0, 1, 0))
    saw_roof(w, wide - .8, deep, eaves, field)
    for x, y, turn, count in ((-16, 6, 4, 3), (-11, 12, -8, 2), (-17, 18, 12, 2), (2, 7, 30, 1)):
        for n in range(count):
            block(w, (x + .15 * n, y, 1.65 + 1.22 * n), (.8, .8, .6), 'wood', turned(0, 0, turn + 9 * n), .85, .1)
    clear = lambda x, y: y > 26 or y < -3.8 or x > 5 and y > 9
    rubble(w, [((14, 19), 7.4, 2.8), ((21, 27), 6, 2.4), ((8, 24), 5, 2.0), ((24, 20), 4.4, 1.6), ((-23.4, 3), 3.4, 1.2), ((-3, 28.4), 4, 1.3)], 240, clear, 1.)
    return [((-5, 2, 6), 3.4)]


def stump(w, a, b, high, wall, thick=.38, seed=0.):
    """What is left of a wall between two spots: ragged, and lower towards its ends."""
    a, b = np.array([*a, 0.]), np.array([*b, 0.])
    long = np.linalg.norm(b - a)
    way = (b - a) / long
    away = np.array([way[1], -way[0], 0.])

    def field(p):
        p = np.asarray(p, float)
        return high * (.62 + .5 * noise3(p * (1, 1, .1) + seed, 3.6)) + .5 * noise3(p + seed, 1.3) - p[..., 2]
    count = max(2, round(long / 1.8))
    plate(w, a + away * thick / 2 - (0, 0, .5), way, UP, np.linspace(0, long, count + 1), np.r_[0, np.arange(.9, high + 1.9, .8)], thick, wall, field, (1, 1, 1, 1), .35, .4, tone=w.chance.uniform(.8, 1.))


def lot(w, rooms, floor, chimneys, steps, mounds, wall):
    """The foundations of a building that was cleared by the blast: its rooms on the ground, its chimney, its front steps."""
    x0, x1, y0, y1 = floor
    slab = lambda p: 1.4 + 2.6 * noise3(np.asarray(p, float) + 40, 5.) + np.minimum(1.5, 60.)
    plate(w, (0, 0, .34), (1, 0, 0), (0, 1, 0), np.linspace(x0, x1, 9), np.linspace(y0, y1, 6), .4, 'stone', slab, (1, 1, 1, 1), .5, .5, tone=.8)
    for n, (a, b, high) in enumerate(rooms):
        stump(w, a, b, high, wall[n % len(wall)], seed=n * 7.3)
    for x, y, high in chimneys:
        top = lambda p, high=high: high + .8 * noise3(p, 1.4) - np.asarray(p)[..., 2]
        mast(w, np.array([(-.9, -.55), (.9, -.55), (.9, .55), (-.9, .55)]) + (x, y), np.linspace(0, high * .4, 3), 'brick', top, 0, top=True)
        mast(w, np.array([(-.5, -.42), (.5, -.42), (.5, .42), (-.5, .42)]) + (x, y), np.linspace(high * .4, high, 4), 'brick', top, 0, top=True)
        block(w, (x, y - .58, .75), (.5, .06, .42), 'stone_dark')
    for x, y, count in steps:
        for i in range(count):
            block(w, (x, y - .34 * (count - i), .05 + .16 * i), (1.3, .32, .17), 'stone', None, .9, .05)
    rubble(w, mounds, 190, lambda x, y: True, 1.)


def ruin_lot_row(w):
    """Four narrow houses side by side, of which the chimneys stand."""
    rooms = [((-20, .3), (20, .3), 1.5), ((-20, 13), (20, 13), 1.1)]
    for x, high in ((-20, 2.8), (-10, 1.7), (0, 3.4), (10, 1.3), (20, 2.2)):
        rooms.append(((x, .3), (x, 13), high))
    for x in (-20, -10, 0, 10):
        rooms.append(((x, 6.4), (x + 7, 6.4), .9))
    chimneys = [(-10.9, 9.6, 7.6), (.9, 4.4, 5.2), (10.9, 9.4, 8.4)]
    lot(w, rooms, (-20, 20, .3, 13), chimneys, [(-15, 0, 4), (-5, 0, 4), (5.6, 0, 3), (15, 0, 4)], [((-15, 10), 4.6, 1.3), ((5, 3), 4.4, 1.4), ((16, 9), 4.8, 1.6), ((-4, 14.6), 5, 1.2), ((22, 4), 3.6, .8), ((-22.6, 6), 3.4, .9)], ('brick', 'brick', 'stone'))
    big_pieces(w, [('beam', (-6, 8), 40, 5.), ('beam', (12, 4), -24, 5.4), ('parapet', (3, 15.8), 176, 3.4)])
    return [((1, 5, 2), 2.6)]


def ruin_lot_hall(w):
    """The ground floor of some great hall: the stumps of its columns, a corner that stands, stairs that lead to nothing."""
    rooms = [((-17, .4), (-3.4, .4), 1.6), ((3.4, .4), (17, .4), 1.1), ((-17, .4), (-17, 24), 2.2), ((17, .4), (17, 15), 1.), ((-17, 24), (9, 24), 1.7), ((-9, 24), (-9, 16.4), 1.3), ((-17, 16.4), (-9, 16.4), 2.0)]
    lot(w, rooms, (-17, 17, .4, 24), [], [(0, .2, 5)], [((13, 20), 6.6, 2.6), ((18, 11), 5, 1.7), ((3, 26), 5, 1.3), ((-14, 8), 4, 1.0), ((-19.4, 20), 4.4, 1.4), ((8, 5), 3.6, .8)], ('stone', 'stone_pale'))
    for x in (-10.5, -3.5, 3.5, 10.5):
        for y in (6., 12., 18.):
            high = float(w.chance.choice((.7, 1.4, 2.6, 4.8)))
            top = lambda p, high=high, x=x, y=y: high + .7 * noise3(np.asarray(p) + x + y, 1.) - np.asarray(p)[..., 2]
            mast(w, np.array(polygon(10, .55)) + (x, y), [0, .4, 1.2, 2.4, 3.8, 5.4], 'stone_pale', top, 1, top=True)
    corner = broken(w, [((-9, 24, 13), (4, 4, 5))], 11.6, (-.35, .1), 1.)
    levels = np.array([0., 4.8, 8.6, 12.4])
    for k, lines in ((2, (8.6, 12.4, 16.2)), (3, (-11.2, -7.4, -4.2))):
        side = Side((0, 12.2), k)
        front(w, side, np.array(lines), 12 if k == 2 else 17, levels, corner, WHOLE, wall='stone', crown=1.)
    for i in range(9):
        block(w, (6.8, 13.4 + .36 * i, .45 + .19 * i), (1.5, .2, .11), 'stone')
    fallen_floor(w, (11, 16, 1.0), 7, 5.4, 30, 40)
    fallen_wall(w, (-7, -3.6, .1), 3, 7, 6)
    big_pieces(w, [('parapet', (9, -3.4), 10, 5), ('beam', (-1, 10), 34, 6)])
    return [((-14, 20, 4), 3.)]


SIZES = {'ruin_offices_corner': (30, 22, 30), 'ruin_offices_slab': (46, 18, 22), 'ruin_warehouse': (46, 28, 12), 'ruin_lot_row': (42, 15, 9), 'ruin_lot_hall': (36, 26, 13)}


def views(name):
    wide, deep, high = SIZES[name]
    look, size = (0, deep / 2, high * .35), (1400, 900)
    return {'front': (look, (wide * .55, -wide * 1.25, high * .5), 38, size, -34), 'above': ((0, deep / 2, 0), (-wide * .7, -wide * .9, wide * 1.1), 40, size, -34),
            'back': (look, (-wide * .8, deep + wide, high * .8), 38, size, 215), 'foot': ((2, 0, 4), (-9, -14, 1.7), 22, size, -34)}


def main():
    name = ruins.ARGUMENTS[0]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    w = Works(sum(map(ord, name)))
    fires = globals()[name](w)
    print('PLANNED', name, w.triangles(), flush=True)
    assemble(w, name, fires)
    if 'final' in ruins.ARGUMENTS:
        export(name)
    if 'renders' in ruins.ARGUMENTS:
        pictures(name, views(name), ruins.ARGUMENTS[ruins.ARGUMENTS.index('renders') + 1].split(','))


main()
