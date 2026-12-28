"""Ruined towers of before the war, for the skylines of Los Angeles and San Francisco. All of it is our own design.

    blender -b --python ruins.py -- ruin_tower_art_deco                      builds, saves the .blend and exports the .glb
    blender -b --python ruins.py -- ruin_tower_art_deco renders [front,foot]     the same, then takes pictures

Metres, Z up, the front looks along -Y (which the export turns into +Z), the origin lies on the ground in the middle of the
front edge.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

from ruinkit import (WHOLE, Works, assemble, bar, beam, bent_beam, big_pieces, block, debris, export, fallen_floor, heap, leaning, loft, mast, noise3, pictures,
                     plate, polygon, rebar, shifted, turned, wounds)

ARGUMENTS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
UP = np.array([0., 0, 1])


class Side:
    """One of the four sides of a block: places things along it (u, to the right for whoever faces it), out from its axis (v), and up."""

    def __init__(self, centre, k):
        a = k * math.pi / 2
        self.along = np.array([round(math.cos(a)), round(math.sin(a)), 0.])
        self.out = np.array([round(math.sin(a)), -round(math.cos(a)), 0.])
        self.centre = np.array([*centre, 0.])
        self.k = k

    def at(self, u, v, z=0.):
        return self.centre + self.along * u + self.out * v + UP * z

    def plan(self, points):
        """A ground plan given from left to right along the front of the thing."""
        return [self.at(u, v)[:2] for u, v in points]


def burnt(p, most=.29):
    """Fires took rooms that lie together, on some floors and not on others."""
    p = np.asarray(p, float)
    return noise3(p * (1, 1, 1.5) + 300, 8.5) > most


def window(w, side, u0, u1, z0, z1, v, sound, material='rust_dark', glazed=.12, bars=2):
    """What is left in an opening: nothing, a frame, a bent frame, or a frame with glass in it."""
    luck = w.chance.random()
    if sound > .4 and burnt(side.at((u0 + u1) / 2, v, z1)):
        w.burn(side.at(u0, v, z1), side.at(u1, v, z1), side.out, UP)
        glazed, sound = 0., min(sound, 2.9)
    if sound < .4 or luck < (.55 if sound < 3 else .20):
        return
    wide, high = u1 - u0, z1 - z0
    bent = sound < 3 or luck > .93
    sill = z0 + high * w.chance.choice((.36, .64))

    def give(size=.5):
        return w.chance.normal(0, size) if bent else 0.
    for i in range(1, bars + 1):
        u = u0 + wide * i / (bars + 1)
        if bent and w.chance.random() < .3:
            continue
        if bent:
            foot = side.at(u, v, z0)
            loose = w.chance.random() < .5
            bar(w, [foot, side.at(u + give(.12), v + abs(give(.3)), z0 + high * .5), side.at(u + give(.3), v + abs(give()) * loose, z1 - high * .25 * loose)], .05, material)
        else:
            bar(w, [side.at(u, v, z0), side.at(u, v, z1)], .05, material)
    if not bent or w.chance.random() < .5:
        bar(w, [side.at(u0, v, sill), side.at((u0 + u1) / 2, v + abs(give(.3)), sill + give(.2)), side.at(u1, v, sill)] if bent else [side.at(u0, v, sill), side.at(u1, v, sill)], .05, material)
    if bent:
        return
    for i in range(bars + 1):
        a, b = u0 + wide * i / (bars + 1), u0 + wide * (i + 1) / (bars + 1)
        for low, top in ((z0, sill), (sill, z1)):
            luck = w.chance.random()
            if luck < glazed:
                w.put([side.at(a, v, low), side.at(b, v, low), side.at(b, v, top), side.at(a, v, top)], [(0, 1, 2, 3)], 'glass_dark')
            elif luck < glazed * 2.4:                                         # a corner of the pane still sits in the putty
                c, d = (a, b) if w.chance.random() < .5 else (b, a)
                p = [side.at(c, v, low), side.at(c + (d - c) * w.chance.uniform(.4, 1), v, low), side.at(c + (d - c) * .3, v, low + (top - low) * .35), side.at(c, v, low + (top - low) * w.chance.uniform(.4, .95))]
                w.put(p, [(0, 1, 2, 3)] if c == a else [(3, 2, 1, 0)], 'glass_dark')


def spandrel(w, side, u0, u1, z0, z1, v, field, material, raised=.16, thick=.32, tone=1.):
    """The wall between one window and the next above it: a panel cut like a jewel, or what is left of one."""
    corners = np.array([side.at(u, v, z) for u, z in ((u0, z0), (u1, z0), (u1, z1), (u0, z1))])
    sound = field(corners)
    if sound.max() <= 0:
        return
    if sound.min() <= .3 or raised == 0:
        plate(w, side.at(0, v), side.along, UP, np.linspace(u0, u1, 3), [z0, z1], thick, material, field, (1, 1, 0, 0), .3, .35, tone=tone)
        return
    back = corners - side.out * thick
    points = [*corners, side.at((u0 + u1) / 2, v + raised, (z0 + z1) / 2), *back]
    w.put(points, [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (3, 2, 7, 8), (1, 0, 5, 6), (6, 5, 8, 7)], material, 10, tone)


def core(w, centre, half, levels, field, door=.8, material='stone', back=True):
    """Lift and stair shaft: four walls with a doorway on every floor."""
    for k in range(4):
        side = Side(centre, k)
        long, deep = (half[0], half[1]) if k % 2 == 0 else (half[1], half[0])
        for low, high in zip(levels[:-1], levels[1:]):
            for a, b, foot, rims in ((-long, -door, low, (0, 0, 0, 1)), (door, long, low, (0, 0, 1, 0)), (-door, door, low + 2.3, (1, 0, 0, 0))):
                plate(w, side.at(0, deep), side.along, UP, [a, b], [foot, (foot + high) / 2, high] if a != -door else [foot, high], .24, material, field, rims, .4, .3, tone=.8)


def stairs(w, side, u, v, wide, levels, field):
    """Two flights to a floor, inside the shaft."""
    for low, high in zip(levels[:-1], levels[1:]):
        mid = (low + high) / 2
        if field(side.at(u, v, mid)) < 0:
            continue
        for s, (a, b) in ((-1, (low, mid)), (1, (mid, high))):
            run = 1.9
            x0, x1 = u + s * wide * .02, u + s * wide
            u0, u1 = min(x0, x1), max(x0, x1)
            v0, v1 = (v - run, v + run) if s < 0 else (v + run, v - run)
            rise = np.array([side.at(u0, v0, a), side.at(u1, v0, a), side.at(u1, v1, b), side.at(u0, v1, b)])
            drop = rise - (0, 0, .28)
            top = (0, 1, 2, 3) if s < 0 else (3, 2, 1, 0)
            w.put([*rise, *drop], [top, tuple(i + 4 for i in top)[::-1], (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], 'stone', 10, .8)


def clutter(w, centre, half, inner, levels, field, decks):
    """Cabinets and desks near the wound, and pipes that come out of the ceiling there. Decks are the damage of each floor,
    one for every level but the first, which is the ground where it has none."""
    for low, high, deck, ceiling in zip(levels[:-1], levels[1:], decks[:-1], decks[1:]):
        for _ in range(26):
            p = np.array([centre[0], centre[1], low]) + (*w.chance.uniform(-half + 1.2, half - 1.2, 2), 0)
            if abs(p[0] - centre[0]) < inner[0] + 1 and abs(p[1] - centre[1]) < inner[1] + 1 or not (1.8 < field(p[None])[0] < 5.5 and deck(p[None])[0] > 2.4):
                continue
            size = ((.23, .30, .66), (.75, .38, .37), (.45, .45, .22))[w.chance.integers(3)]
            block(w, p + (0, 0, size[2] if low else .3 + size[2]), size, w.chance.choice(('steel_dark', 'rust_dark')), turned(0, 0, w.chance.uniform(0, 90)), .8)
            if w.chance.random() < .3 and low and ceiling(p[None] + (0, 0, high - low))[0] > 2.4:
                way = np.array([*w.chance.normal(0, 1, 2), 0])
                way /= np.linalg.norm(way)
                top = np.array([p[0], p[1], high - .55])
                bar(w, [top - way * 1.6 + (0, 0, .35), top - way * 1.4, top + way * .9 - (0, 0, .4), top + way * 1.1 - (0, 0, 1.5)], .09, 'rust_dark', 4)


def partitions(w, centre, half, inner, low, high, field, count):
    """Thin walls between rooms, most of them kicked in."""
    for _ in range(count):
        side = Side(centre, int(w.chance.integers(4)))
        long, deep = (half[0], half[1]) if side.k % 2 == 0 else (half[1], half[0])
        near = inner[1] if side.k % 2 == 0 else inner[0]
        u = w.chance.uniform(-long * .8, long * .8)
        hurt = float(w.chance.uniform(-1.2, 1.4))
        here = lambda p, h=hurt: np.minimum(field(p) - 1.5, h + 2.4 * noise3(p, 2.6))
        plate(w, side.at(u, near), side.out, UP, np.linspace(0, deep - near - .5, 3), [low, (low + high) / 2, high], .14, w.chance.choice(('stone_pale', 'stone', 'paint_green')), here, (0, 0, 0, 0), .4, tone=.75)


# ---------------------------------------------------------------------------------------------------------------------
# A stepped tower of the kind that promised a future.
# ---------------------------------------------------------------------------------------------------------------------

def ruin_tower_art_deco(w):
    middle = (0., 14.)
    bites = [((13, 2.5, 48), (12.5, 12, 17)), ((-7, 20, 98), (8, 8, 13)), ((-11, 26, 27), (6, 5, 8)), ((-12.5, 9, 36), (4, 6, 5)),
             ((-7, 4.5, 63), (4, 4, 6)), ((9.5, 20, 69), (5, 6, 6)), ((14, 28.5, 6), (6, 7, 9)), ((5, 2, 22), (2.6, 3, 3.4))]
    field = wounds(bites)
    walls, floors, bones = shifted(field, -1.1), shifted(field, .2), shifted(field, 1.4)
    tiers = [  # half width, storeys, bays
        (14.0, [0, 6.5, 10.5, 14.5], 8), (11.9, [14.5 + 4 * i for i in range(10)], 6),
        (8.8, [50.5 + 4 * i for i in range(8)], 4), (5.9, [78.5 + 4 * i for i in range(6)], 3)]
    for t, (half, levels, bays) in enumerate(tiers):
        decks = [WHOLE if t == 0 else below]
        edge = half - 1.7                                                     # where the corner piers begin
        lines = np.linspace(-edge, edge, bays + 1)
        inner = (3.4, 3.8) if t < 3 else (2.2, 2.4)
        for s, (low, high) in enumerate(zip(levels[:-1], levels[1:])):
            offset = w.chance.uniform(-.7, 1.6)
            here = shifted(floors, offset)
            decks.append(here)
            n = max(3, round(2 * half / 2.7))
            grid = np.linspace(-half + .3, half - .3, n + 1)
            plate(w, (*middle, high), (1, 0, 0), (0, 1, 0), grid, grid, .34, 'stone', here, (1, 1, 1, 1), .5, .8, .5, tone=.85)
            partitions(w, middle, (half, half), inner, low, high - .34, here, 3 if t < 2 else 1)
        plan = [(half * .52 * a, half * .52 * b) for a in (-1, 1) for b in (-1, 1)] + ([(half * .52 * a, 0) for a in (-1, 1)] if t < 2 else [])
        for x, y in plan:
            square = np.array([(-.32, -.32), (.32, -.32), (.32, .32), (-.32, .32)]) + (middle[0] + x, middle[1] + y)
            mast(w, square, levels, 'stone', bones, 1, tone=.8)
        core(w, middle, inner, levels, bones)
        if t < 3:
            stairs(w, Side(middle, 0), -.9, 0, 1.3, levels, bones)
            clutter(w, middle, half, inner, levels, field, decks)
        below = decks[-1]
        for k in range(4):
            deco_side(w, Side(middle, k), t, half, edge, lines, levels, walls, floors)
            # A rounded corner in three steps.
            side = Side(middle, k)
            a = np.radians(np.linspace(0, 90, 4))
            nose = [(half - 1.75, half - 2.0), (half - 1.75, half + .12), *[(half - .85 + .97 * math.sin(q), half - .85 + .97 * math.cos(q)) for q in a], (half - 2.0, half - 1.75)]
            crown = levels[-1] + (2.4 if t else 1.8)
            mast(w, side.plan([nose[0], *nose[1:]]), [*levels, crown], 'stone', bones, 2, top=True, held=shifted(field, -.5))
    deco_fins(w, middle, walls)
    deco_crown(w, middle, bones)
    deco_entrance(w, middle)
    clear = lambda x, y: not (abs(x) < 5.2 and y < 3) and (abs(x) > 14.6 or not .5 < y < 27.6)
    skirt = [((15.6, 1.0), 6.0, 3.0), ((17.0, 7.5), 4.5, 2.2), ((9.5, -2.4), 3.6, 1.6), ((14.5, 27.5), 5.5, 2.8), ((17, 22), 3.2, 1.2),
             ((-15.4, 10), 3.6, 1.5), ((-15.6, 20), 3.0, 1.0), ((-10, 29), 4.6, 2.1), ((-9.5, -.9), 2.8, .9), ((2, 28.8), 3.0, 1.0)]
    for spot, spread, high in skirt:
        heap(w, spot, (spread, spread * w.chance.uniform(.7, 1.)), high, 'stone', w.chance.uniform(0, 6), .62)
    debris(w, skirt, 95, 'stone', clear, 1.3)
    fallen_floor(w, (16.6, .6, .4), 6.5, 5.0, 38, 74)
    fallen_floor(w, (17.6, 9.0, .3), 5.0, 4.2, 24, 100)
    fallen_floor(w, (9.6, -3.6, .2), 4.0, 3.2, 30, 12)
    fallen_floor(w, (17.4, 27.0, .2), 5.0, 4.6, 33, 118)
    big_pieces(w, [('wall', (21.5, -5.6), 24, 2), ('parapet', (7.4, -6.6), -14, 5.), ('beam', (12.4, -4.8), 20, 7.5), ('beam', (20.5, 13.5), 74, 8.), ('beam', (-18.6, 16.5), 96, 7.), ('parapet', (-17.6, 24.5), 78, 4.6)])
    terraces = [((8, 5.5, 14.5), 4), ((-12.6, 14, 14.5), 3), ((9.6, 12, 50.5), 2)]
    for (x, y, z), count in terraces:
        for _ in range(count * 3):
            p = np.array([x, y, z]) + w.chance.normal(0, 1.1, 3) * (1, 1.6, 0)
            if walls(p[None])[0] > 1:
                block(w, p + (0, 0, .15), w.chance.uniform(.2, .7, 3) * (1, 1, .4), 'stone', turned(*w.chance.uniform(-20, 20, 2), w.chance.uniform(0, 90)), .9, .3)
    return [((12, 4, 40), 6.), ((-6, 19, 90), 4.5), ((-6.5, 5, 59), 3.6), ((9, 20, 66), 3.6), ((5, 2, 20), 2.4)]


def deco_side(w, side, t, half, edge, lines, levels, field, floors):
    front = t == 0 and side.k == 0
    pitch = lines[1] - lines[0]
    thick = .52 if t < 3 else .42
    for i, u in enumerate(lines):
        zs = [*levels, levels[-1] + (1.9 if i % 2 else 1.3)]
        if front and abs(u) < 3:
            zs = [z for z in zs if z > 10]
        shape = [(u - thick, half - .5), (u - thick, half), (u - thick * .42, half + .34), (u + thick * .42, half + .34), (u + thick, half), (u + thick, half - .5)]
        mast(w, side.plan(shape), zs, 'stone', field, 1, closed=False, top=True, held=floors)
        if t == 0 and not (front and abs(u) < 4.8):                            # each pier stands on a block of darker stone
            block(w, side.at(u, half + .02, .55), (.72, .44, .85) if side.k % 2 == 0 else (.44, .72, .85), 'stone_dark')
    for a, b in zip(lines[:-1], lines[1:]):
        u0, u1 = a + thick, b - thick
        for s, (low, high) in enumerate(zip(levels[:-1], levels[1:])):
            if front and s < 2 and abs(a + b) < 7:
                continue
            tall = t == 0 and s == 0
            sill, head = low + (.9 if tall else .75), high - .75
            sound = field(side.at((u0 + u1) / 2, half, (low + high) / 2)[None])[0]
            foot = low if s == 0 else low - .75
            if s and floors(side.at((u0 + u1) / 2, half - .5, low)[None])[0] < .4:
                continue
            spandrel(w, side, u0, u1, foot, sill, half - .22, field, 'stone_dark' if s and (s + t) % 4 == 0 else 'stone_pale' if s else 'stone', .18 if s else 0, tone=w.chance.uniform(.55, .95))
            window(w, side, u0, u1, sill, head, half - .36, sound, bars=2 if pitch > 3 else 1)
        # The parapet over the last window.
        spandrel(w, side, u0, u1, levels[-1] - .75, levels[-1] + 1.0, half - .22, field, 'stone', .0, tone=.95)


def deco_fins(w, middle, field):
    """Swept fins: a blade up the middle of every side, and buttresses that carry each step back to the next."""
    for k in range(4):
        side = Side(middle, k)
        for (half, top), low in zip(((11.9, 50.5), (8.8, 78.5), (5.9, 98.5)), (14.5, 50.5, 78.5)):
            tall = top + (5.5 if top < 90 else 7)
            levels = np.r_[np.arange(low, tall - 2.4, 4.), tall - 2.2]
            blade = [(-.42, half - .3), (-.42, half + 1.25), (0, half + 1.6), (.42, half + 1.25), (.42, half - .3)]
            if k in (0, 2) or top != 50.5:
                mast(w, side.plan(blade), levels, 'stone_pale', field, 2, tone=.9, held=field)
                z = levels[-1]
                if field(side.at(0, half, z)[None])[0] > .2:                  # its top is rounded back into the wall
                    rings = []
                    for q in np.radians((0, 25, 50, 75, 90)):
                        back = (1 - math.cos(q)) * 1.7
                        rings.append([side.at(u, max(v - back, half - .35), z + 2.6 * math.sin(q)) for u, v in blade])
                    loft(w, rings, 'stone_pale', False, True, tone=.9)
    for (outer, inner, low, high) in ((13.4, 11.7, 14.5, 25.5), (11.4, 8.6, 50.5, 62.5), (8.3, 5.7, 78.5, 88.5)):
        for k in range(4):
            side = Side(middle, k)
            for s in (-1, 1):
                u = s * (inner - 2.2)
                if field(side.at(u, inner, low + 2)[None])[0] < .5:
                    continue
                curve = [(outer - (outer - inner) * math.sin(q), low + (high - low) * (1 - math.cos(q))) for q in np.radians(np.linspace(0, 90, 7))]
                profile = [(inner - .3, low - .2), (outer, low - .2), *curve, (inner - .3, high)]
                loft(w, [[side.at(u + d, v, z) for v, z in profile] for d in (-.34, .34)], 'stone_pale', tone=.88)


def deco_crown(w, middle, field):
    """An eight-sided lantern with fins, and the stump of a steel spire with its upper half hanging from it."""
    eight = polygon(8, 4.3, math.pi / 8) + middle
    levels = [98.5, 101.6, 104.6, 107.4]
    for z, r in ((101.6, 4.2), (104.6, 3.7), (107.4, 3.2)):
        ring = polygon(8, r, math.pi / 8) + middle
        loft(w, [np.c_[ring, np.full(8, z - .45)], np.c_[(ring - middle) * 1.12 + middle, np.full(8, z - .2)], np.c_[(ring - middle) * 1.12 + middle, np.full(8, z)]], 'stone')
    for k, (x, y) in enumerate(eight):
        way = np.array([x, y]) - middle
        way /= np.linalg.norm(way)
        across = np.array([-way[1], way[0]])
        base = np.array(middle)
        profile = [(3.2, 98.4), (5.3, 98.4), (5.2, 101.5), (4.7, 105.2), (3.8, 108.6), (2.5, 110.8), (2.3, 110.4), (3.0, 107.4)]
        if k in (3, 4):                                                       # two fins went with the corner below them
            profile = [(3.2, 98.4), (5.3, 98.4), (5.2, 100.6), (4.6, 101.9), (4.2, 101.2), (3.2, 102.4)]
        loft(w, [[(*(base + way * r + across * d), z) for r, z in profile] for d in (-.30, .30)], 'stone_pale', tone=.9)
        for low, high, r in zip(levels[:-1], levels[1:], (3.9, 3.5, 3.0)):
            a, b = (np.array(middle) + polygon(8, r, math.pi / 8)[j] for j in (k, (k + 1) % 8))
            for t in (.33, .67):
                p = a + (b - a) * t
                if w.chance.random() < .75:
                    bar(w, [(*p, low), (*p, high - .4)], .08, 'bronze_worn')
    drum = polygon(8, 2.4, math.pi / 8)
    loft(w, [np.c_[drum * s + middle, np.full(8, z)] for s, z in ((1, 107.3), (1, 109.2), (.8, 109.5), (.8, 110.6), (.55, 111.0))], 'stone')
    x, y = middle
    lattice(w, np.array([x, y, 109.3]), np.array([x + .25, y, 118.2]), 1.35, .80, 5, (0, 1.4, .6, 2.4))
    lattice(w, np.array([x + 1.5, y - .3, 117.4]), np.array([x + 6.4, y - 2.2, 104.0]), .72, .12, 8)
    bar(w, [(x + 6.4, y - 2.2, 104.0), (x + 7.0, y - 2.4, 101.8)], .05, 'rust')


def lattice(w, foot, head, wide, narrow, panels, stubs=None, material='rust'):
    """A four-legged mast of angle iron. Stubs are how far each leg stands out over the break."""
    way = (head - foot) / np.linalg.norm(head - foot)
    side = np.cross(way, (0, 1., .1))
    side /= np.linalg.norm(side)
    other = np.cross(way, side)

    def leg(t, i):
        size = wide + (narrow - wide) * t
        a, b = ((-1, -1), (1, -1), (1, 1), (-1, 1))[i % 4]
        return foot + (head - foot) * t + side * a * size + other * b * size
    for i in range(4):
        end = [leg(1, i) + way * stubs[i] + w.chance.normal(0, .15, 3) * stubs[i]] if stubs and stubs[i] else []
        bar(w, [leg(0, i), leg(1, i), *end], .085, material)
        for p in range(panels):
            a, b = p / panels, (p + 1) / panels
            bar(w, [leg(a, i + p % 2), leg(b, i + 1 - p % 2)], .05, material)
            bar(w, [leg(b, i), leg(b, i + 1)], .05, material)


def deco_entrance(w, middle):
    """A door two storeys high in stepped frames, a sun over it, a canopy that hangs by one chain."""
    side = Side(middle, 0)
    v = 14.0
    for wide, high, out, deep in ((4.75, 12.6, .75, 1.0), (4.15, 11.6, .45, 1.0), (3.60, 10.7, .18, 1.0)):
        for s in (-1, 1):
            block(w, side.at(s * (wide - .30), v + out - deep / 2, high / 2 - .15), (.34, deep / 2, high / 2 + .15), 'stone_pale' if out != .45 else 'stone')
        block(w, side.at(0, v + out - deep / 2, high - .5), (wide - .64, deep / 2, .5), 'stone_pale' if out != .45 else 'stone')
    # The sun: rays of stone that open over the transom.
    heart = side.at(0, v - .30, 6.76)
    w.put([side.at(u, v - .42, z) for u, z in ((-3.3, 6.7), (3.3, 6.7), (3.3, 9.8), (-3.3, 9.8))], [(0, 1, 2, 3)], 'stone_dark')
    for i in range(9):
        a = math.radians(10 + 20 * i)
        reach = min(3.2 / max(abs(math.cos(a)), .01), 2.75 / max(math.sin(a), .01), 3.6)
        way, turn = side.along * -math.cos(a) + UP * math.sin(a), side.along * math.sin(a) + UP * math.cos(a)
        tip = [heart + way * reach + turn * d for d in (-.30, 0, .30)]
        root = [heart + way * .75 + turn * d for d in (-.10, 0, .10)]
        p = [root[0], tip[0], tip[2], root[2], root[1] + side.out * .20, tip[1] + side.out * .34]
        w.put(p, [(0, 4, 5, 1), (4, 3, 2, 5), (1, 5, 2)] if np.cross(tip[0] - root[0], root[1] + side.out * .2 - root[0]) @ side.out < 0 else [(0, 1, 5, 4), (4, 5, 2, 3), (1, 2, 5)], 'bronze_worn')
    half = [heart + (side.along * -math.cos(a) + UP * math.sin(a)) * .8 + side.out * .3 for a in np.linspace(0, math.pi, 9)]
    w.put([*half, heart + side.out * .55], [(i + 1, i, 9) for i in range(8)] if np.cross(half[1] - half[0], heart - half[0]) @ side.out < 0 else [(i, i + 1, 9) for i in range(8)], 'bronze_worn', 60)
    # Transom, doors: the left pair shut, one leaf ajar, one gone.
    block(w, side.at(0, v - .35, 6.4), (3.35, .30, .34), 'bronze_worn')
    for i in range(-5, 6):
        if i not in (2, 4):
            bar(w, [side.at(i * .58, v - .34, 3.4), side.at(i * .58, v - .34, 6.1)], .06, 'bronze_worn', 4)
    block(w, side.at(0, v - .35, 3.25), (3.35, .24, .20), 'bronze_worn')
    for u, swing in ((-2.45, 0), (-.85, 0), (.85, 68)):
        door = turned(z=swing)
        hinge = side.at(u + (.75 if swing else 0), v - .38, 1.68)
        middle_ = hinge - (door @ np.array([.75, 0, 0]) if swing else 0)
        block(w, middle_, (.74, .05, 1.42), 'bronze_worn', door)
        for z in (-.75, .15, .95):
            block(w, middle_ + door @ np.array([0, -.07, z]), (.56, .04, .32), 'bronze_worn', door, .8)
    for u in (-3.35, -1.65, 0, 1.65, 3.35):
        block(w, side.at(u, v - .38, 1.6), (.09, .16, 1.62), 'bronze_worn')
    # Steps, the floor behind, and the canopy.
    for i, (out, z) in enumerate(((2.0, .10), (1.5, .24), (1.0, .38))):
        block(w, side.at(0, v + out / 2 - .6, z - .25), (4.6 - .35 * i, out / 2 + .6, .25), 'stone')
    w.put([side.at(-12, v - .6, .3), side.at(12, v - .6, .3), side.at(12, v - 26, .3), side.at(-12, v - 26, .3)], [(0, 1, 2, 3)], 'stone', tone=.7)
    slope = lambda u, d: 4.55 - .05 * d - .13 * max(0, u + 1.5) * d / 3.2 * .8
    top = [[side.at(u, v + .4 + d, slope(u, d)) for u in (-4.0, -1.4, 1.2, 3.9)] for d in (0, 1.7, 3.3)]
    top[2][3] = top[2][3] - side.out * 1.1 - side.along * .5
    points = np.array(top).reshape(-1, 3)
    grid = [(j * 4 + i, (j + 1) * 4 + i, (j + 1) * 4 + i + 1, j * 4 + i + 1) for j in range(2) for i in range(3)]
    rim = [0, 4, 8, 9, 10, 11, 7, 3, 2, 1]
    faces = [q[::-1] for q in grid]
    if np.cross(points[4] - points[0], points[1] - points[0])[2] > 0:
        faces = grid
    low = points - (0, 0, .42)
    ring = [(rim[i], rim[i] + 12, rim[(i + 1) % 10] + 12, rim[(i + 1) % 10]) for i in range(10)]
    w.put([*points, *low], faces + [tuple(i + 12 for i in q[::-1]) for q in faces] + ring, 'bronze_worn', 20)
    bar(w, [side.at(-3.3, v + 3.0, slope(-3.3, 2.6)), side.at(-3.3, v + .1, 8.4)], .05, 'rust')
    bar(w, [side.at(3.3, v + .1, 8.4), side.at(3.15, v + 1.1, 6.6), side.at(3.3, v + 1.0, 5.4)], .05, 'rust')


# ---------------------------------------------------------------------------------------------------------------------
# A tower that was all glass.
# ---------------------------------------------------------------------------------------------------------------------

def ruin_tower_glass(w):
    middle = np.array([0., 17.])
    half = (13., 17.)
    storey, lobby = 3.7, 7.0
    levels = [lobby + storey * i for i in range(23)]
    others = wounds([((-13, 30, 74), (6, 7, 9)), ((-14, 12, 58), (4, 6, 5)), ((4, 35, 40), (5, 3.5, 6)), ((13.5, 26, 24), (3, 4, 4)),
                     ((9.5, 31, 92), (9, 9, 9)), ((-10.5, 5, 91), (7, 7, 7)), ((-13, 22, 86), (5, 5, 4)), ((13, 24, 70), (5, 5, 5)), ((-6, 1, 63), (5, 4, 5))])

    def corner(p):
        """The front right corner, gone from the ninth floor up, and wider with every floor."""
        p = np.asarray(p, float)
        up = np.clip((p[..., 2] - 34.) / 22., 0, 1)
        inside = np.minimum(np.minimum(p[..., 0] - (8.2 - 5.6 * up), (6.0 + 6.2 * up) - p[..., 1]), p[..., 2] - 35.5)
        return -inside + 1.2 * noise3(p, 4.5) + .5 * noise3(p, 1.7)

    def field(p):
        return np.minimum(corner(p), others(p))

    def bones(p):
        """Steel outlives the floors it carried."""
        return np.minimum(corner(p) + 1.1, others(p) + 4.5)

    def skin(p):
        """The curtain wall: gone in the upper half but for a few rags."""
        p = np.asarray(p, float)
        return np.minimum(field(p) - 1.6, (45. + 13. * noise3(p + 31, 13.) + 4. * noise3(p, 4.) - p[..., 2]) * .5)
    lines_x, lines_y = np.array([-12.3, -4.1, 4.1, 12.3]), np.array([.7, 8.85, 17., 25.15, 33.3])
    inner = (4.0, 5.2)
    heart = (0., 19.)
    drum, decks = np.array([-7.6, 27.0]), []
    across, back = [-12.7, -9.8, -7., -4.1, 0, 4.1, 8.2, 12.7], [.3, 4.6, 8.85, 13, 17, 21, 25.15, 29.2, 33.7]
    crushed = 15                                                              # this storey gave way at the back right corner
    hanging = {                                                               # floors that came off their columns at one end
        18: lambda x, y: 3.35 * np.clip((8.85 - y) / 8.2, 0, 1.03), 13: lambda x, y: 3.3 * np.clip((-4.1 - x) / 8.2, 0, 1.03) * np.clip((y - 8.85) / 8.15, 0, 1),
        20: lambda x, y: 3.2 * np.clip((y - 25.15) / 8.15, 0, 1.03) * np.clip((4.1 - x) / 8.2, 0, 1)}

    def settle(p):
        """Everything over the crushed storey leans down to its corner."""
        give = 2.9 * np.clip((p[:, 0] - 4.1) / 8.2, 0, 1.05) * np.clip((p[:, 1] - 8.85) / 8.15, 0, 1) * np.clip((p[:, 2] - levels[crushed]) / storey, 0, 1)
        return p - np.outer(give, UP)
    for s, low in enumerate(levels):
        gives, seed = w.chance.uniform(-1.1, 1.6), w.chance.uniform(0, 90, 3)

        def here(p, gives=gives, seed=seed):
            return field(p) + gives + 2.4 * noise3(np.asarray(p, float) + seed, 4.2)
        if s == len(levels) - 1:                                              # the roof still holds what stands on it
            here = lambda p, h=here: np.maximum.reduce([h(p), 3.4 - np.hypot(p[..., 0] - drum[0], p[..., 1] - drum[1]), np.minimum(5.6 - p[..., 1], .8 - p[..., 0])])
        mark = w.mark()
        plate(w, (0, 0, low), (1, 0, 0), (0, 1, 0), across, back, .22, 'stone', here, (1, 1, 1, 1), .5, .7, .55, tone=.85)
        girders(w, lines_x, lines_y, low - .22, lambda p, h=here: np.maximum(h(p), bones(p) - 1.), s)
        if s in hanging:
            w.bend(mark, lambda p, h=hanging[s]: p - np.outer(h(p[:, 0], p[:, 1]), UP))
            here = lambda p, h=here, fall=hanging[s]: h(p) - 40 * (fall(p[..., 0], p[..., 1]) > .01)
        if s < len(levels) - 1:
            partitions(w, middle, half, inner, low, low + storey - .22, shifted(here, -1.), 3 if low < 50 else 1)
        w.bend(mark, settle)
        decks.append(here)
    mark = w.mark()
    clutter(w, middle, 12.5, inner, levels, field, decks)
    gone = [((-12.3, .7), 18, 1.4), ((-4.1, .7), 18, 1.1), ((-12.3, 17.), 13, 1.2), ((-12.3, 25.15), 13, 1.2), ((-12.3, 33.3), 13, 1.2), ((-4.1, 33.3), 20, 1.2), ((-12.3, 33.3), 20, 1.6),
            ((12.3, 17.), 15.5, 1.75), ((12.3, 25.15), 15.5, 1.75), ((12.3, 33.3), 15.5, 1.75), ((4.1, 33.3), 17, 1.7), ((-12.3, 8.85), 20.5, 1.7)]
    for x in lines_x:
        for y in lines_y:
            if abs(x) < 5 and abs(y - 19) < 5.6:
                continue
            holes = [(lobby + storey * at, size) for spot, at, size in gone if spot == (x, y)]

            def shaft_sound(p, holes=holes):
                return np.minimum.reduce([bones(p), *(np.abs(p[..., 2] - z) - size for z, size in holes)])
            square = np.array([(-.27, -.27), (.27, -.27), (.27, .27), (-.27, .27)]) + (x, y)
            mast(w, square, [z for z in levels if z < 48], 'stone', bones, 1, tone=.85, held=field)
            tall = sorted([z for z in levels if z > 47] + [z + d for z, size in holes for d in (-size - .05, 0, size + .05)])
            tall = [z for i, z in enumerate(tall) if not i or z - tall[i - 1] > .04]
            mast(w, square * 1. - ((square - (x, y)) * .2), tall + ([levels[-1] + 2.2] if w.chance.random() < .7 else []), 'rust_dark', shaft_sound, 0, top=True, held=field)
            mast(w, polygon(8, .52) + (x, y), [-.4, 2.4, 4.8, lobby], 'stone_pale', WHOLE, tone=.9)
    glass_roof(w, levels[-1], decks[-1], drum)
    w.bend(mark, settle)
    for (x, y), at, lean in (((12.3, 33.3), 15, (1.3, .8)), ((12.3, 25.15), 15, (1.6, -.5)), ((-12.3, .7), 17, (-.9, -1.0)), ((-12.3, 25.15), 12, (-1.5, .7)), ((4.1, 33.3), 16, (.6, 1.7))):
        foot = np.array([x, y, lobby + storey * at])                          # columns that buckled and lean out
        bent_beam(w, [foot, foot + (lean[0] * .75, lean[1] * .75, 1.1), foot + (*lean, 2.3), foot + (lean[0] * .8, lean[1] * .8, 3.3)][:3 if at == 15 else 4], .42, .42, 'rust_dark')
    shaft = shifted(wounds([((4.4, 13.6, 66), (2.6, 2.6, 5)), ((0, 19, 97), (4, 4, 5))]), 0)
    core(w, heart, inner, [.3, *levels, levels[-1] + 3.4], shaft)
    stairs(w, Side(heart, 0), -1.6, 0, 1.4, levels, shaft)
    plate(w, (*heart, levels[-1] + 3.4), (1, 0, 0), (0, 1, 0), np.linspace(-4.5, 4.5, 4), np.linspace(-5.7, 5.7, 4), .26, 'stone', shaft, (1, 1, 1, 1), .5, .8, tone=.9)
    for k in range(4):
        curtain(w, Side(middle, k), *(half if k % 2 == 0 else half[::-1]), levels, skin, field)
    glass_lobby(w, middle, half, lobby)
    # Floors that hang by their bars where the corner went.
    for s, y0, turn, long in ((9, 3.2, 74, 3.6), (12, 6.0, 80, 4.4), (15, 9.0, 68, 3.4), (19, 8.0, 77, 4.0)):
        z, x = levels[s], 8.2 - 5.6 * min(1, (levels[s] - 34) / 22)
        a = math.radians(turn)
        seed = w.chance.uniform(0, 90)
        plate(w, (x - .5, y0 - 2.6, z - .02), (0, 1, 0), (-math.cos(a), 0, math.sin(a)), np.linspace(0, 5.2, 4), np.linspace(-long, 0, 3), .22, 'stone',
              lambda p, z=z, long=long, seed=seed: np.minimum(z - p[..., 2] + 1.2, p[..., 2] - z + long * .8) + 1.3 * noise3(p + seed, 2.2), (1, 0, 1, 1), .4, .9)
    clear = lambda x, y: not (abs(x) < 5.4 and y < 6) and (abs(x) > 13.4 or not 1.0 < y < 33)
    skirt = [((13.5, -1.5), 7.5, 4.2), ((18.0, 5.5), 6.0, 3.2), ((8.6, -5.0), 4.2, 1.8), ((16, 13), 3.6, 1.3), ((-15, 12), 3.0, 1.0), ((-14.5, 31), 5.0, 2.0), ((4, 35.4), 4.0, 1.4), ((-10, -1.6), 3.0, .8)]
    for spot, spread, high in skirt:
        heap(w, spot, (spread, spread * w.chance.uniform(.75, 1.)), high, 'stone', w.chance.uniform(0, 6), .62)
    debris(w, skirt, 90, 'stone', clear, 1.4)
    for spot, long, wide, slope, turn in (((14.5, -1, 1.6), 8, 6.5, 36, 58), ((16.6, 1.6, 3.2), 6, 5.0, 14, 30), ((-16.5, 30, .3), 5, 4, 30, 250)):
        fallen_floor(w, spot, long, wide, slope, turn, thick=.24)
    big_pieces(w, [('beam', (6.6, -4.4), -24, 9.), ('beam', (17.5, 11.5), 68, 8.), ('beam', (-18.5, 6.5), 80, 7.5)])
    curtain_sheet(w, (20.5, 1.5, .5), 3, 3, 34, 112)
    curtain_sheet(w, (8.2, -8.6, .1), 2, 2, 12, 20)
    for _ in range(16):                                                       # sheets of the glass wall's own bars among it
        p = np.array([w.chance.normal(14, 4), w.chance.normal(-1, 4), w.chance.uniform(.3, 2.2)])
        if clear(p[0], p[1]):
            m = turned(*w.chance.uniform(-35, 35, 2), w.chance.uniform(0, 180))
            ends = np.array([p - m[:, 0] * 2.2, p, p + m[:, 0] * 1.8 + m[:, 2] * .8])
            ends[:, 2] += max(w.lies(x, y) - z for x, y, z in ends)            # it lies on whatever it touches first
            bar(w, list(ends), .07, 'steel')
    return [((6, 8, 52), 5.), ((-13, 11, 54), 4.), ((-12, 29, 68), 4.), ((4, 34, 36), 3.4)]


def girders(w, xs, ys, z, field, storey, rolled=''):
    """The steel under a floor. A girder that lost its far end bends down. Rolled ones are bare on all sides, and of that steel."""
    spans = [((x, ys[j]), (x, ys[j + 1])) for x in xs for j in range(len(ys) - 1)] + [((xs[i], y), (xs[i + 1], y)) for y in ys for i in range(len(xs) - 1)]
    for a, b in spans:
        a, b = np.array([*a, z]), np.array([*b, z])
        s = field(np.stack([a, a * .65 + b * .35, a * .35 + b * .65, b])) + .6
        if s[0] <= 0 and s[-1] <= 0:
            continue
        if s.min() <= 0:
            if s[0] <= 0:
                a, b, s = b, a, s[::-1]
            reach = .35 if s[1] <= 0 else .7
            b = a + (b - a) * reach
            path = [a, a + (b - a) * .55, b - (0, 0, w.chance.uniform(.2, 1.5))]
        else:
            path = [a, b]
        if rolled:
            bent_beam(w, [p - (0, 0, .23) for p in path], .26, .46, rolled, 0. if len(path) < 3 else 25.)
            continue
        way = (b - a) / np.linalg.norm(b - a)
        side = np.cross(way, UP) * .13
        rings = [[p - side, p + side, p + side - (0, 0, .46), p - side - (0, 0, .46)] for p in path]
        points = np.array(rings).reshape(-1, 3)
        faces = [(i * 4 + k, i * 4 + (k + 1) % 4, i * 4 + 4 + (k + 1) % 4, i * 4 + 4 + k) for i in range(len(path) - 1) for k in (1, 2, 3)]
        if len(path) > 2:
            faces += [(i * 4, i * 4 + 1, i * 4 + 5, i * 4 + 4) for i in range(2)] + [(8, 9, 10, 11)]
        w.put(points, faces, 'rust_dark', 20)


def curtain(w, side, half, v, levels, field, floors):
    """Bars and panels hung before the floors, with the little glass that is left."""
    count = round(2 * half / 2.13)
    lines = np.linspace(-half, half, count + 1)
    for i, u in enumerate(lines):
        zs = np.array(levels)
        sound = field(side.at(u, v)[None] + zs[:, None] * UP)
        run = 0
        while run < len(zs):
            if sound[run] <= 0:
                run += 1
                continue
            end = run
            while end + 1 < len(zs) and sound[end + 1] > 0:
                end += 1
            top = zs[end] + storey_part(w, zs, end)
            foot = zs[run] - (.6 if run == 0 else w.chance.uniform(.4, 2.4))
            path = [side.at(u, v + .12, foot), side.at(u, v + .12, zs[min(end, run + 4)]) if end > run else side.at(u, v + .12, (foot + top) / 2), side.at(u, v + .12, top)]
            if end + 1 < len(zs):                                             # torn off here: the bar curls out into the air
                give = w.chance.normal(0, .5)
                path += [side.at(u + give * .5, v + .12 + w.chance.uniform(.2, .9), top + 1.2), side.at(u + give * 1.6, v + w.chance.uniform(.5, 2.2), top + w.chance.uniform(1.2, 2.6))]
            bar(w, path, .10, 'steel')
            run = end + 1
    for s, low in enumerate(levels[:-1]):
        high = levels[s + 1]
        for a, b in zip(lines[:-1], lines[1:]):
            mid = (a + b) / 2
            sound = field(side.at(mid, v, low + 1.)[None])[0]
            if sound <= 0 or floors(side.at(mid, v - .5, low)[None])[0] < .5:
                continue
            weather = noise3(np.array([side.at(mid, v, low)]) + 57, 7.)[0]
            faded = noise3(np.array([side.at(mid, v, low)]) + 11, 9.)[0] + w.chance.normal(0, .16)
            enamel = 'rust_dark' if faded > .42 else 'tin' if faded > .16 else 'ad_green' if w.chance.random() < .13 else 'olive'
            if w.chance.random() < .74 - .75 * weather:
                slip = w.chance.normal(0, .22) if w.chance.random() < .12 else 0.
                p = [side.at(a + .06, v, low - .62), side.at(b - .06, v, low - .62 + slip), side.at(b - .06, v, low + .72 + slip), side.at(a + .06, v, low + .72)]
                back = [q - side.out * .10 for q in p]
                centre = side.at(mid, v + .10, low + .05 + slip / 2)
                w.put([*p, *back, centre], [(0, 1, 8), (1, 2, 8), (2, 3, 8), (3, 0, 8), (7, 6, 5, 4), (3, 2, 6, 7), (1, 0, 4, 5)], enamel, 6, w.chance.uniform(.5, 1.))
            luck = w.chance.random()
            z0, z1 = low + .76, high - .66
            fire = burnt(side.at(mid, v, high), .42)
            if fire:
                w.burn(side.at(a, v, z1), side.at(b, v, z1), side.out, UP)
            if luck < .72:
                bar(w, [side.at(a, v + .05, z0 + .9), side.at(b, v + .05, z0 + .9 + (w.chance.normal(0, .4) if luck < .08 else 0))], .055, 'steel')
            for z2, z3 in ((z0, z0 + .86), (z0 + .94, z1)):
                pane = w.chance.random() + fire
                if pane < .16:
                    w.put([side.at(a + .05, v, z2), side.at(b - .05, v, z2), side.at(b - .05, v, z3), side.at(a + .05, v, z3)], [(0, 1, 2, 3)], 'glass_dark')
                elif pane < .42 and sound > 1:
                    c, d = (a + .05, b - .05) if pane < .3 else (b - .05, a + .05)
                    p = [side.at(c, v, z2), side.at(c + (d - c) * w.chance.uniform(.4, 1), v, z2), side.at(c + (d - c) * .28, v, z2 + (z3 - z2) * .3), side.at(c, v, z2 + (z3 - z2) * w.chance.uniform(.5, 1))]
                    w.put(p, [(0, 1, 2, 3)] if c < d else [(3, 2, 1, 0)], 'glass_dark')


def curtain_sheet(w, foot, bays, rows, slope, turn):
    """A piece of the glass wall that came down in one: its bars, its panels, and what is left of a pane."""
    foot = np.asarray(foot, float)
    along, across = leaning(slope, turn)
    out = np.cross(along, across)
    for i in range(bays + 1):
        p = foot + along * i * 2.1
        end = rows * 3.7 * w.chance.uniform(.6, 1.)
        bar(w, [p, p + across * end * .6, p + across * end + out * w.chance.uniform(-.2, .7)], .10, 'steel')
    for j in range(rows):
        for i in range(bays):
            if w.chance.random() < .3:
                continue
            p = foot + along * (i * 2.1 + .06) + across * (j * 3.7 + .3)
            q = np.array([p, p + along * 1.98, p + along * 1.98 + across * 1.3, p + across * 1.3])
            w.put([*q, *(q - out * .1), q.mean(0) + out * .1], [(0, 1, 8), (1, 2, 8), (2, 3, 8), (3, 0, 8), (7, 6, 5, 4), (3, 2, 6, 7), (1, 0, 4, 5), (0, 3, 7, 4), (2, 1, 5, 6)], w.chance.choice(('olive', 'tin', 'rust_dark')), 6)
            bar(w, [p + across * 1.4, p + along * 1.98 + across * 1.4], .055, 'steel')


def storey_part(w, zs, end):
    """How far a bar still stands over the last floor that holds it."""
    return w.chance.uniform(.6, 2.6) if end + 1 < len(zs) else 1.1


def glass_roof(w, z, field, drum):
    """What stood on the roof: the lift house, a cooling drum on legs, a sign without its letters."""
    if field(np.array([[*drum, z]]))[0] > 0:
        lean = turned(9, -7)
        rings = [polygon(12, r) for r in (1.9, 2.1, 2.1, 1.7)]
        loft(w, [np.c_[p, np.full(12, h)] @ lean.T + (*drum, z + 2.2) for p, h in zip(rings, (0, .2, 2.7, 3.2))], 'rust', crease=40)
        for k in range(4):
            x, y = polygon(4, 1.7, .78)[k]
            bar(w, [(drum[0] + x, drum[1] + y, z), np.array([x, y, .1]) @ lean.T + (*drum, z + 2.2)], .10, 'rust_dark', 4)
    stands = [x for x in np.linspace(-12.2, 2.4, 6) if field(np.array([[x, 1.0, z], [x, 3.6, z]])).min() > 1.6]
    tips = [np.array([x + w.chance.normal(0, .15), .9 - w.chance.uniform(0, .5), z + 5.4]) for x in stands]
    for x, tip in zip(stands, tips):                                          # the sign along the front edge
        bar(w, [(x, 1.0, z), tip], .10, 'rust', 4)
        bar(w, [(x, 3.6, z), (tip + (x, 1.0, z)) / 2 + (0, 0, .6)], .07, 'rust')
    for t in (.24, .6, .96):                                                  # its rails, which reach out a little over the last post
        rail = [np.array([x, 1.0, z]) * (1 - t) + tip * t for x, tip in zip(stands, tips)]
        if len(rail) > 1:
            bar(w, [rail[0] - (.5, 0, 0), *rail, rail[-1] + (1.6, -.2, -.7 * t)], .07, 'rust')
    lattice(w, np.array([-1.0, 21.5, z + 3.2]), np.array([-2.2, 22.3, z + 9.5]), .55, .30, 5, (.8, 0, .4, 0))
    bar(w, [(-1.8, 22.3, z + 9.5), (-2.6, 22.3, z + 9.6), (-3.6, 22.8, z + 11.0), (-6.2, 23.4, z + 10.2)], .07, 'rust')


def glass_lobby(w, middle, half, high):
    """The ground floor steps back behind round pillars; a pointed canopy and a drum door show the way in."""
    back = (half[0] - 3.2, half[1] - 3.2)
    w.put([(-12.6, .4, .3), (12.6, .4, .3), (12.6, 33.6, .3), (-12.6, 33.6, .3)], [(0, 1, 2, 3)], 'stone', tone=.8)
    for k in range(4):
        side = Side(middle, k)
        long, v = back if k % 2 == 0 else back[::-1]
        out = v + 3.2
        size = 13.0 if k % 2 == 0 else 17.0
        w.put([side.at(-size, out, -.4), side.at(size, out, -.4), side.at(size, out, .3), side.at(-size, out, .3), side.at(-size + .5, out - .5, .3), side.at(size - .5, out - .5, .3)], [(0, 1, 2, 3), (3, 2, 5, 4)], 'stone_dark')
        lines = np.linspace(-long, long, round(2 * long / 2.6) + 1)
        for u in lines:
            if k == 0 and abs(u) < 2.4:
                continue
            bend = w.chance.random() < .2
            bar(w, [side.at(u, v, .3), side.at(u, v + bend * w.chance.uniform(.2, .6), 3.2), side.at(u, v, high - .2)], .10, 'steel', 4)
        for a, b in zip(lines[:-1], lines[1:]):
            if k == 0 and max(abs(a), abs(b)) < 3.0:
                continue
            for z in (.45, 3.3, 5.2):
                if w.chance.random() < .85:
                    bar(w, [side.at(a, v, z), side.at(b, v, z)], .07, 'steel')
            for z0, z1 in ((.5, 3.2), (3.4, 5.1), (5.3, 6.7)):
                luck = w.chance.random()
                if luck < .18:
                    w.put([side.at(a, v - .02, z0), side.at(b, v - .02, z0), side.at(b, v - .02, z1), side.at(a, v - .02, z1)], [(0, 1, 2, 3)], 'glass_dark')
                elif luck < .55:
                    c, d = (a, b) if luck < .36 else (b, a)
                    p = [side.at(c, v - .02, z0), side.at(c + (d - c) * w.chance.uniform(.5, 1), v - .02, z0), side.at(c + (d - c) * .3, v - .02, z0 + (z1 - z0) * .25), side.at(c, v - .02, z0 + (z1 - z0) * w.chance.uniform(.4, .9))]
                    w.put(p, [(0, 1, 2, 3)] if c < d else [(3, 2, 1, 0)], 'glass_dark')
    # The canopy: a wedge that points at the street, carried on two pairs of slanting struts.
    y = 17 - back[1]
    outline = np.array([(-5.6, y + .2), (-6.4, 1.2), (0, -4.6), (6.4, 1.2), (5.6, y + .2)])
    rise = lambda p: 4.5 + .16 * max(0, y - p[1])
    top = np.array([(*p, rise(p) + .24) for p in outline])
    low = np.array([(*(p * (.96, 1.) + (0, .15)), rise(p) - .16) for p in outline])
    loft(w, [low, top], 'stone_pale', crease=10)
    for a, b in ((1, 2), (2, 3)):                                             # a bright metal edge along the point
        p, q = top[a], top[b]
        bar(w, [p + (0, -.02, -.12), q + (0, -.02, -.12)], .17, 'steel', 4)
    for s in (-1, 1):
        for x in (3.2, 5.2):
            bar(w, [(s * 4.2, .9, .2), (s * x, .3, rise((0, .3)) - .1)], .13, 'steel', 6)
        block(w, (s * 4.2, .9, .35), (.4, .4, .2), 'stone_dark')
    for i in range(3):
        block(w, (0, .2 - .45 * (2 - i), .02 + .13 * i - .2), (5.2, .55, .2), 'stone')
    # The drum of the turning door between two pairs of swing doors, and the wall over them.
    drum = polygon(16, 1.35) + (0, y)
    for low_, high_ in ((3.0, 3.5),):
        loft(w, [np.c_[drum, np.full(16, low_)], np.c_[drum, np.full(16, high_)]], 'bronze_worn', crease=40)
    loft(w, [np.c_[drum, np.full(16, .28)], np.c_[drum, np.full(16, .40)]], 'bronze_worn', crease=40)
    for k in (0, 1, 2, 6, 7, 8, 9, 10, 14, 15):
        bar(w, [(*drum[k], .4), (*drum[k], 3.0)], .055, 'bronze_worn')
    for a in (25, 118, 200, 290):
        way = np.array([math.cos(math.radians(a)), math.sin(math.radians(a)), 0]) * 1.2
        c = np.array([0, y, 0])
        for z in (.55, 1.4, 2.85):
            bar(w, [c + (0, 0, z), c + way + (0, 0, z)], .05, 'bronze_worn')
        bar(w, [c + way + (0, 0, .5), c + way + (0, 0, 2.9)], .05, 'bronze_worn')
    bar(w, [(0, y, .3), (0, y, 3.0)], .07, 'bronze_worn', 6)
    block(w, (0, y, 3.75), (3.0, .16, .26), 'bronze_worn')
    for s in (-1, 1):
        block(w, (s * 3.0, y, 2.0), (.14, .18, 1.75), 'bronze_worn')
        swing = turned(z=0 if s < 0 else -56)
        hinge = np.array([s * 2.82, y, 1.75])
        c = hinge - swing @ np.array([s * .68, 0, 0])
        for x in (-.62, .62):
            block(w, c + swing @ np.array([x, 0, 0]), (.06, .05, 1.32), 'bronze_worn', swing)
        for z in (-1.2, -.1, 1.26):
            block(w, c + swing @ np.array([0, 0, z]), (.60, .045, .08), 'bronze_worn', swing)


# ---------------------------------------------------------------------------------------------------------------------
# What the four stone and steel buildings below share.
# ---------------------------------------------------------------------------------------------------------------------

def front(w, side, lines, v, levels, field, floors, thick=.45, proud=.28, bars=2, raised=.14, tall=.9, head=.75, crown=1.1, wall='stone', dark=0, skip=lambda a, b, s: False, blind=lambda a, b, s: False):
    """A stone front between the given lines: piers, a panel under every window, what is left of the windows, a parapet.
    What the door takes is skipped; a blind bay has one tall panel where the others have a window."""
    for i, u in enumerate(lines):
        zs = [z for s, z in enumerate(levels) if not skip(u - .01, u + .01, s - 1)] + ([levels[-1] + crown + .25] if crown else [])
        shape = [(u - thick, v - .5), (u - thick, v), (u - thick * .5, v + proud), (u + thick * .5, v + proud), (u + thick, v), (u + thick, v - .5)]
        mast(w, side.plan(shape), zs, wall, field, 1, closed=False, top=True, held=floors)
    for a, b in zip(lines[:-1], lines[1:]):
        u0, u1 = a + thick, b - thick
        for s, (low, high) in enumerate(zip(levels[:-1], levels[1:])):
            if skip(a, b, s):
                continue
            middle = side.at((u0 + u1) / 2, v, (low + high) / 2)
            sound = field(middle[None])[0]
            foot = low - (head if s else .3)
            if s and floors(side.at((u0 + u1) / 2, v - .5, low)[None])[0] < .4:
                continue
            tone = w.chance.uniform(.7, 1.)
            if blind(a, b, s):
                spandrel(w, side, u0, u1, foot, high - head, v - .2, field, wall, raised, tone=tone)
                continue
            sill = low + (.9 if s else tall)
            spandrel(w, side, u0, u1, foot, sill, v - .2, field, 'stone_dark' if dark and s % dark == dark - 1 else wall, raised if s else 0, tone=tone)
            window(w, side, u0, u1, sill, high - head, v - .34, sound, bars=bars)
        if crown:
            spandrel(w, side, u0, u1, levels[-1] - head, levels[-1] + crown, v - .2, field, wall, 0)


def corners(w, centre, half, levels, field, floors, size=1.3, proud=.3, crown=1.6, wall='stone'):
    """Heavy corner piers with their edge cut off."""
    for k in range(4):
        side = Side(centre, k)
        long, v = half if k % 2 == 0 else half[::-1]
        plan = [(long - size, v - size), (long - size, v + proud), (long - .15, v + proud), (long + proud, v - .15), (long + proud, v - size)]
        mast(w, side.plan(plan), [*levels, levels[-1] + crown], wall, field, 2, top=True, held=floors)


def ledge(w, side, u0, u1, v, z, field, deep=.45, high=.5, wall='stone_pale', step=3.):
    """A band of stone around the building, in lengths, each of which holds or fell."""
    count = max(1, round((u1 - u0) / step))
    for a, b in zip(np.linspace(u0, u1, count + 1)[:-1], np.linspace(u0, u1, count + 1)[1:]):
        if field(side.at((a + b) / 2, v, z)[None])[0] > .9:
            ring = [(v - .3, z - high / 2), (v + deep * .6, z - high / 2), (v + deep, z - high * .1), (v + deep, z + high * .3), (v - .3, z + high / 2)]
            loft(w, [[side.at(u, d, h) for d, h in ring] for u in (a + .02, b - .02)], wall, crease=20)


def doorway(w, v, half, high, floor=.3, leaves=(0, 0, None, 64), door=3.2, frames=((.95, .62), (.45, .34)), canopy=0., x=0.):
    """A way in on the front, whose wall stands at y = v: frames that step inward, a transom with bars, leaves that stand
    shut (0), ajar (their angle) or are gone (None), steps, and if asked for a canopy that has sunk on one side."""
    for n, (grow, out) in enumerate(frames):
        wall, deep = ('stone_pale', 'stone')[n % 2], out + .5
        for s in (-1, 1):
            block(w, (x + s * (half + grow - .24), v - out + deep / 2, (high + grow) / 2 - .15), (.26, deep / 2, (high + grow) / 2 + .15), wall)
        block(w, (x, v - out + deep / 2, high + grow - .24), (half + grow - .5, deep / 2, .26), wall)
    block(w, (x, v + .1, high - .06), (half + .2, .3, .14), 'stone')
    top = floor + door
    block(w, (x, v + .1, top + .16), (half + .1, .20, .18), 'bronze_worn')
    for u in np.linspace(-half, half, round(half * 2 / .6) + 1)[1:-1]:
        if w.chance.random() < .85:
            bar(w, [(x + u, v + .1, top + .3), (x + u, v + .1, high - .15)], .055, 'bronze_worn', 4)
    wide = 2 * half / len(leaves)
    for i, swing in enumerate(leaves):
        u = x - half + wide * i
        block(w, (u, v + .1, floor + door / 2), (.09, .15, door / 2), 'bronze_worn')
        if swing is None:
            continue
        turn = turned(z=-swing if i % 2 == 0 else swing)
        hinge = np.array([u + (0 if i % 2 == 0 else wide), v + .1, floor + door / 2])
        way = turn @ np.array([1. if i % 2 == 0 else -1., 0, 0])
        c = hinge - way * -wide / 2
        block(w, c, (wide / 2 - .05, .05, door / 2 - .05), 'bronze_worn', turn)
        for h in (-.3, .02, .32):
            block(w, c + turn @ np.array([0, -.07, h * door]), (wide / 2 - .2, .04, door * .12), 'bronze_worn', turn, .8)
    block(w, (x + half, v + .1, floor + door / 2), (.09, .15, door / 2), 'bronze_worn')
    for i in range(2):
        block(w, (x, v - .35 * (2 - i) - .1, floor - .15 * (2 - i) - .2), (half + .9, .8, .2), 'stone')
    if canopy:
        y0, y1 = v + .1, v - canopy
        z = high - .9
        edge = [(-half - 1.1, y0, z), (-half - 1.1, y1, z - .1), (half * .2, y1, z - .25), (half + 1.1, y1 + .7, z - 1.0), (half + 1.1, y0, z - .3)]
        p = np.array(edge) + (x, 0, 0)
        loft(w, [p - (0, 0, .34), p], 'bronze_worn', crease=10)
        for u, drop in ((-half - .7, .1), (half * .2, .2)):
            bar(w, [(x + u, y1 + .4, z - drop), (x + u, v - .5, high + .7)], .05, 'rust')


def rubble(w, skirt, count, clear, largest=1.3, tone=.64):
    """Mounds, and what lies strewn over them. Each mound is a place, how wide and how high."""
    for spot, spread, high in skirt:
        heap(w, spot, (spread, spread * w.chance.uniform(.7, 1.)), high, 'stone', w.chance.uniform(0, 6), tone)
    debris(w, skirt, count, 'stone', clear, largest)


# ---------------------------------------------------------------------------------------------------------------------
# A tower that broke over its fourth storey and lies beside its stump.
# ---------------------------------------------------------------------------------------------------------------------

def ruin_tower_fallen(w):
    half, storey = (9., 7.5), 3.9
    levels = np.r_[0, 5.2, 5.2 + storey * np.arange(1, 22)]                   # as it once stood; the stump keeps the first four
    lines_x, lines_y = np.linspace(-7.8, 7.8, 6), np.linspace(-6.3, 6.3, 5)
    inner = (2.6, 2.5)

    def storeys(first, last, field, roof=False):
        """The storeys between two levels, standing upright around the origin."""
        zs = levels[first:last + 1]
        walls, floors, bones = shifted(field, -.5), shifted(field, .3), shifted(field, 1.2)
        for low in zs[0 if first else 1:]:
            here = shifted(floors, w.chance.uniform(-.8, 1.2))
            plate(w, (0, 0, low), (1, 0, 0), (0, 1, 0), np.linspace(-8.7, 8.7, 7), np.linspace(-7.2, 7.2, 6), .3, 'stone', here, (1, 1, 1, 1), .5, .7, 0., tone=.85)
            partitions(w, (0, 0), half, inner, low, low + storey - .3, shifted(floors, -.8), 2)
        core(w, (0, 0), inner, zs, bones)
        for x in (-5., 5.):
            for y in (-4.6, 4.6):
                mast(w, np.array([(-.3, -.3), (.3, -.3), (.3, .3), (-.3, .3)]) + (x, y), zs, 'stone', bones, 1, tone=.8)
        for k in range(4):
            side = Side((0, 0), k)
            lines, v, long = (lines_x, half[1], half[0]) if k % 2 == 0 else (lines_y, half[0], half[1])
            door = (lambda a, b, s: first == 0 and k == 0 and s == 0 and abs(a + b) < 4)
            # The side that looked at its neighbour has no windows but a slit up the middle.
            blind = (lambda a, b, s: k == 1 and (first > 0 or abs(a + b) > 1)) if first < 11 else (lambda a, b, s: k == 1 and abs(a - 1) > 2)
            front(w, side, lines, v, zs, walls, floors, raised=.16, crown=1.1 if roof else 0, skip=door, blind=blind, dark=5)
            for s in range(first, last + 1):
                if s % 4 == 1:
                    ledge(w, side, -long + 1.2, long - 1.2, v + .1, levels[s] - .2, walls, .42, .5)
        corners(w, (0, 0), half, zs, bones, floors, 1.25, crown=1.7 if roof else .3)

    def laid(cut, start, tilt=0., yaw=0., roll=0., sunk=0.):
        """Lays what stands on the cut down along +X: its foot comes to the start, its right side to the ground."""
        r, t, y = math.radians(roll), math.radians(tilt), math.radians(yaw)
        high = half[0] * math.cos(r) + half[1] * abs(math.sin(r)) - sunk
        roll_, tilt_, yaw_ = turned(x=roll), turned(y=tilt), turned(z=yaw)

        def move(p):
            q = np.stack([p[:, 2] - cut, p[:, 1], -p[:, 0]], 1) @ roll_.T + (0, 0, high)
            return q @ tilt_.T @ yaw_.T + start
        return move

    def between(low, high, bites, seed):
        hurt = wounds(bites, 1.1, 3.4)
        return lambda p: np.minimum(hurt(p), np.minimum(np.asarray(p)[..., 2] - low, high - np.asarray(p)[..., 2]) + 1.7 * noise3(np.asarray(p, float) + seed, 3.8))
    stump_x, y = -36.5, 8.0
    mark = w.mark()
    hurt = wounds([((9.5, 0, 17), (6.5, 14, 8.4)), ((-9, 7, 19), (6, 6, 5)), ((2, -8, 19.5), (4, 4, 3.5))], 1.1, 3.4)
    storeys(0, 5, lambda p: np.minimum(hurt(p), 18.6 - np.asarray(p)[..., 2] + 1.6 * noise3(p, 4.)))
    stairs(w, Side((0, 0), 0), -.9, 0, 1.2, levels[:5], shifted(hurt, .5))
    w.put([(-8.7, -7.3, .3), (8.7, -7.3, .3), (8.7, 7.3, .3), (-8.7, 7.3, .3)], [(0, 1, 2, 3)], 'stone', tone=.7)
    doorway(w, -7.5, 1.45, 4.5, .3, (0, 58), 3.0, canopy=2.2)
    w.bend(mark, lambda p: p + (stump_x, y, 0))
    parts = [  # first and last level, what holds, how it lies
        (4, 11, between(18.2, 44.0, [((-9, -7.5, 33), (5, 5, 6)), ((-9, 6, 24), (4.5, 5, 4)), ((9, 0, 46), (6, 12, 5)), ((2, -8.5, 41), (3.4, 3, 5)), ((-2, -8, 23), (3, 2.6, 3))], 5), laid(18.0, (stump_x + 8.2, y, 7.7), 15.5)),
        (11, 16, between(45.0, 65.0, [((-9, 0, 55), (4.5, 6, 6)), ((-6, -8, 47), (5, 4, 4)), ((-9, 8, 65), (6, 5, 5)), ((5, -8.5, 57), (4.5, 3.4, 5.5)), ((9, -7, 46), (4, 4, 4))], 45), laid(44.6, (-1.6, y + .3, 0), -1.5, 4, -4, 1.3)),
        (16, 22, between(66.0, 91.5, [((-9, -6, 74), (4.5, 5, 7)), ((-8, 7, 88), (6, 6, 5)), ((7, -8.5, 80), (4.5, 3.4, 5)), ((4, 8, 70), (5, 4, 5))], 85), laid(65.6, (21.4, y + 1.4, 0), 2.5, 8, 9, 1.2))]
    for first, last, field, move in parts:
        mark = w.mark()
        storeys(first, last, field, last == 22)
        if last == 22:                                                        # the lift house and the stump of a flagpole
            z = levels[-1]
            core(w, (0, 0), (3.2, 3.0), [z, z + 3.6], field)
            plate(w, (0, 0, z + 3.8), (1, 0, 0), (0, 1, 0), np.linspace(-3.7, 3.7, 4), np.linspace(-3.5, 3.5, 4), .26, 'stone', field, (1, 1, 1, 1), .4, .8)
            lattice(w, np.array([0, 0, z + 3.7]), np.array([.2, .1, z + 8.4]), .6, .3, 4, (0, .9, .4, 0))
        w.bend(mark, move)
    clear = lambda x, y: not -29.5 < x < -16.4 and not (stump_x - 4.5 < x < stump_x + 4.5 and y < 3) and not (stump_x - 9 < x < stump_x + 9 and 1 < y < 15) and not (-12 < x < 46 and 2.5 < y < 14.5 and w.chance.random() < .8)
    rubble(w, [((-7.0, 7.5), 5.6, 2.2), ((-3.4, 1.6), 4.4, 2.0), ((-2.8, 14.5), 5, 2.6), ((19.6, 7.5), 5.4, 5.2), ((20.4, .6), 4.6, 2.2), ((19.5, 16.5), 4.4, 1.8), ((46.5, 11), 5, 2.4),
               ((-46.8, 11), 3.6, 1.3), ((-43, 17.4), 4.0, 1.5), ((8, -.6), 4.6, 2.0), ((13.6, -.6), 3.8, 1.6), ((30, -.2), 5.0, 2.2), ((38, .8), 4.0, 1.4), ((9, 17), 5, 2.0), ((34, 21), 5, 2.0), ((-27.4, 17.6), 3.4, 1.4), ((-46.6, 2.4), 3.4, 1.2), ((25.5, 8), 5.5, 4.)], 170, clear)
    big_pieces(w, [('wall', (22.6, -3.6), 12, 3), ('parapet', (-9.6, -2.4), 14, 6.2), ('parapet', (43.5, -1.2), 35, 5.4), ('wall', (-9.6, 21.6), 190, 2), ('beam', (15.4, -1.8), -14, 8.), ('beam', (0.5, -2.6), 24, 7.), ('beam', (-47.5, 3.5), 100, 6.)])
    fallen_floor(w, (16.8, 4.2, .4), 5.5, 5.2, 42, 80)
    return [((-22.5, 8, 2.6), 3.4), ((-30, 1, 12), 3.), ((12, 2, 9), 4.)]


# ---------------------------------------------------------------------------------------------------------------------
# A tower that was never finished.
# ---------------------------------------------------------------------------------------------------------------------

def ruin_tower_frame(w):
    middle = np.array([0., 12.4])
    levels = np.r_[0, 5.0, 5.0 + 3.7 * np.arange(1, 20)]
    lines = np.array([-11.4, -3.8, 3.8, 11.4])
    xs, ys = lines, lines + middle[1]
    hurt = wounds([((-12, 25, 63), (9, 9, 12)), ((13, 1, 44), (6, 7, 8)), ((-13, 3, 27), (5, 5, 5)), ((12, 25, 20), (5, 6, 6))], 1.2, 4.)
    heights = {(-11.4, -11.4): 18.6, (3.8, -11.4): 19.4, (11.4, 11.4): 17.5, (11.4, -11.4): 16.4, (-3.8, 11.4): 18.5}

    def steel(p):
        return hurt(p) + 1.2
    inner = (3.4, 3.4)
    decks = [WHOLE]
    for s, low in enumerate(levels[1:], 1):
        seed, loss = w.chance.uniform(0, 90, 3), w.chance.uniform(-.6, 1.4)
        poured = s <= 8

        def here(p, seed=seed, loss=loss, poured=poured, s=s):
            p = np.asarray(p, float)
            open_ = 60. if poured else (12.6 - s) * 3.2 + 5 * noise3(p + seed, 6.5)   # the last decks were still being laid
            return np.minimum(hurt(p) + loss + 1.6 * noise3(p + seed, 4.), open_)
        if s <= 12:
            grid = np.r_[-12, -9.4, -6.6, -3.8, 0, 3.8, 6.6, 9.4, 12]
            plate(w, (*middle, low), (1, 0, 0), (0, 1, 0), grid, grid, .2 if poured else .07, 'stone' if poured else 'tin', here, (1, 1, 1, 1), .5 if poured else .9, .7 if poured else 0, .5, tone=.9)
            decks.append(here)
        girders(w, xs, ys, low - (.2 if poured else .07), steel, s, '' if poured else 'rust' if s % 3 else 'rust_dark')
        if s > 8:
            joists(w, xs, ys, low - .1, steel, .75 if s <= 13 else .3)
    for x in lines:
        for y in lines:
            top = heights.get((x, y), 19.95)
            zs = [z for z in np.r_[-.4, levels[1:]] if z < 5 + 3.7 * (top - 1) - .3] + [5 + 3.7 * (top - 1) + .5]
            i = np.array([(-.24, -.26), (.24, -.26), (.24, -.19), (.045, -.19), (.045, .19), (.24, .19), (.24, .26), (-.24, .26), (-.24, .19), (-.045, .19), (-.045, -.19), (-.24, -.19)])
            mast(w, i + (x, middle[1] + y), zs, 'rust_dark', shifted(hurt, 2.), 0, top=True, held=shifted(hurt, 2.))
            block(w, (x, middle[1] + y, .1), (.6, .6, .3), 'stone')
    # The core was poured as far as the seventh floor; its bars wait for the next.
    ends = lambda p: np.minimum(hurt(p) + 1.5, 32.4 - np.asarray(p)[..., 2] + 1.2 * noise3(np.asarray(p, float) + 7, 2.4))
    core(w, middle, inner, [.2, *levels[1:10]], ends)
    stairs(w, Side(middle, 0), -.9, 0, 1.3, levels[:13], shifted(hurt, .5))
    for k in range(4):
        side = Side(middle, k)
        for s in range(1, 20):
            if (s + k) % 2 and s > 8 or s in (3, 4) and k in (1, 3):
                low, high = levels[s], levels[s + 1] if s < 19 else levels[s] + 3
                for a, b in ((-3.8, 3.8), (3.8, -3.8)):
                    if min(steel(side.at(a, 11.4, low)[None])[0], steel(side.at(b, 11.4, high)[None])[0]) > 0:
                        bar(w, [side.at(a, 11.4, low), side.at(b, 11.4, high)], .09, 'rust', 4)
    # Two storeys of its stone were up, on the front and round the corners.
    stone = lambda p: np.minimum(hurt(p) + .5, 10.4 - np.asarray(p)[..., 2] - .22 * np.abs(np.asarray(p)[..., 0] + 3) + 2.4 * noise3(np.asarray(p, float) * (1, 1, 0) + 50, 5.))   # the same all the way up, so nothing stands on air
    shut = np.linspace(-11.6, 11.6, 9)
    side = Side(middle, 0)
    front(w, side, shut, 12.1, [0, 5.0, 8.7, 12.4], stone, stone, crown=0, skip=lambda a, b, s: s < 1 and abs(a + b) < 7, proud=.34)
    front(w, Side(middle, 1), shut[:6], 12.1, [0, 5.0, 8.7], stone, stone, crown=0)
    front(w, Side(middle, 3), shut[3:], 12.1, [0, 5.0, 8.7], stone, stone, crown=0)
    doorway(w, .3, 2.5, 4.2, .3, (0, None, None, 40), 3.0, frames=((.62, .75), (.3, .4)))
    w.put([(-11.6, .8, .3), (11.6, .8, .3), (11.6, 24, .3), (-11.6, 24, .3)], [(0, 1, 2, 3)], 'stone', tone=.75)
    hoist(w, middle, levels)
    scaffold(w)
    derrick(w, np.array([-1.5, middle[1] + 2, levels[-1]]))
    fence(w)
    clutter(w, middle, 11.5, inner, levels[1:9], shifted(hurt, 2.), decks[1:9])
    # Girders that were never lifted, on their timbers.
    for i in range(3):
        block(w, (15.4 + i * 2.6, -2.2, .12), (.15, 1.5, .14), 'wood')
    for row in range(3):
        for i in range(4 - row):
            beam(w, (14.2 - row * .2, -3.3 + i * .62 + row * .31, .47 + row * .45), (22.0 + row * .3, -3.3 + i * .62 + row * .31, .47 + row * .45), .30, .46, 'rust')
    clear = lambda x, y: not (abs(x) < 4.6 and y < 6) and not (13 < x < 23 and -5 < y < 0) and (abs(x) > 12.6 or not .4 < y < 24)
    rubble(w, [((-14.5, 25.5), 6, 2.8), ((-16, 18), 3.6, 1.2), ((16.5, 6), 5.0, 2.2), ((15.5, 24.5), 4.2, 1.6), ((-14.2, 2.5), 3.6, 1.4), ((-4, 27), 3, .8)], 70, clear)
    big_pieces(w, [('beam', (13.8, 9.5), 38, 9.), ('beam', (-21, 21), 25, 8.5), ('beam', (-19.5, 27.5), -20, 9.), ('beam', (14.4, 3.2), 10, 7.), ('parapet', (-19.5, 3.4), -28, 4.4)])
    fallen_floor(w, (17.4, 5.0, .6), 5.5, 5, 32, 80, thick=.2)
    fallen_floor(w, (-15.8, 24.4, .8), 6, 5, 36, 236, thick=.2)
    return [((11, 3, 38), 4.), ((-11, 23, 56), 4.5), ((0, 12, 24), 3.5)]


def joists(w, xs, ys, z, field, share):
    """The light steel between two girders, where it had been laid."""
    for x0, x1 in zip(xs[:-1], xs[1:]):
        for y0, y1 in zip(ys[:-1], ys[1:]):
            if w.chance.random() > share:
                continue
            for t in (.33, .67):
                a, b = np.array([x0 + (x1 - x0) * t, y0, z - .08]), np.array([x0 + (x1 - x0) * t, y1, z - .08])
                sound = field(np.stack([a, b]))
                if sound.max() < .3:
                    continue
                if sound.min() < .3:
                    a, b = (a, b) if sound[0] > sound[1] else (b, a)
                    bar(w, [a, a + (b - a) * .4, a + (b - a) * .62 - (0, 0, w.chance.uniform(.8, 2.2))], .12, 'rust', 4)
                else:
                    bar(w, [a, b], .12, 'rust', 4)


def hoist(w, middle, levels):
    """The tower for the lift that brought men and mortar up; its cage stuck half way, its head came down."""
    x, y = 14.0, middle[1] - 1.
    lattice(w, np.array([x, y, -.2]), np.array([x, y, 52.]), 1.05, 1.05, 24, (0, 1.6, .4, 2.4))
    bent = np.array([x + .8, y - .9, 51.6])
    lattice(w, bent, bent + (4.6, -1.6, -8.4), .95, .9, 5, None)
    for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):                         # its legs, folded where they gave way
        foot, over = np.array([x + a * 1.05, y + b * 1.05, 50.6]), bent + (a * .9, b * .9, 0)
        bar(w, [foot, (foot + over) / 2 + (.1, -.1, .8), over + (.2, -.05, .1), over + (.75, -.25, -1.2)], .07, 'rust', 4)
    for s in (2, 4, 6, 8, 10, 12):
        for d in (-1, 1):
            bar(w, [(11.4, y + d * 1., levels[s] - .3), (x - 1., y + d * 1., levels[s] - .3)], .08, 'rust', 4)
    z = 21.4
    block(w, (x, y, z), (.85, .85, .09), 'wood')
    block(w, (x, y, z + 2.3), (.85, .85, .06), 'tin')
    for a in (-.8, .8):
        for b in (-.8, .8):
            bar(w, [(x + a, y + b, z), (x + a, y + b, z + 2.3)], .05, 'steel')
        bar(w, [(x + a, y - .8, z + 1.), (x + a, y + .8, z + 1.)], .04, 'steel')
    for d in (-.25, .25):
        bar(w, [(x + d, y, z + 2.3), (x + d, y, 51.8)], .03, 'steel_dark')


def scaffold(w):
    """Tubes and planks before the left half of the front. The outer end has let go and leans."""
    mark = w.mark()
    xs, zs = np.linspace(-13.2, -5.2, 5), (2.1, 4.2, 6.3, 8.4, 10.5)
    for x in xs:
        for y in (-1.5, -.45):
            bar(w, [(x, y, 0), (x, y, 5.2), (x, y, 11.2 + w.chance.uniform(-1.4, .8))], .05, 'rust_dark')
    for z in zs:
        for y in (-1.5, -.45):
            bar(w, [(xs[0] - .4, y, z), (xs[-1] + .4, y, z)], .045, 'rust_dark')
        for x in xs:
            bar(w, [(x, -1.7, z), (x, -.05, z)], .045, 'rust_dark')
        for a, b in zip(xs[:-1], xs[1:]):
            for y in (-1.25, -.95, -.68):
                if w.chance.random() < .62:
                    slip = w.chance.normal(0, .07)
                    block(w, ((a + b) / 2 + slip, y, z + .07), (1.14, .13, .025), 'wood', turned(z=w.chance.normal(0, 2)), w.chance.uniform(.7, 1.))
    for a, b, z0, z1 in ((0, 1, 0, 4.2), (1, 2, 4.2, 8.4), (3, 4, 0, 4.2), (2, 3, 6.3, 10.5)):
        bar(w, [(xs[a], -1.55, z0), (xs[b], -1.55, z1)], .045, 'rust_dark')

    def lean(p):
        far = np.clip((-9.6 - p[:, 0]) / 3.6, 0, 1.2)
        up = np.clip(p[:, 2] / 11, 0, 1.1)
        return p + np.stack([-far * up * 1.7, -far * up * 1.3, -far * up * .8], 1)
    w.bend(mark, lean)


def derrick(w, foot):
    """The derrick on the topmost floor: a mast on two stiff legs, a boom out over the street, and the last girder in its hook."""
    base = foot + (0, 0, .35)
    for d in (-1.3, -.45, .45, 1.3):
        block(w, foot + (0, d, .1), (4.6, .22, .14), 'wood')
    for d in (-3.4, 0, 3.4):
        beam(w, foot + (d, -4.8, -.02), foot + (d, 4.8, -.02), .3, .4, 'rust_dark')
    for x0, y0 in ((-3.4, 1.3), (3.4, 1.3)):
        pass
    top = base + (0, 0, 10.)
    lattice(w, base, top, .55, .40, 7, None)
    for a, b in ((-7.0, 5.2), (8.6, 4.6)):                                    # stiff legs, footed on the frame
        end = np.array([foot[0] + a, foot[1] + b, foot[2] - .05])
        bar(w, [end, top], .16, 'rust_dark', 4)
        bar(w, [end, base], .12, 'rust_dark', 4)
    tip = base + (-7.6, -15.2, 7.4)
    lattice(w, base + (-.3, -.7, .5), tip, .42, .22, 11, None)
    for d in (-.2, .2):
        bar(w, [top + (d, 0, 0), tip + (d, 0, .1)], .035, 'steel_dark')
    hook = tip - (0, 0, 8.2)
    for d in (-.12, .12):
        bar(w, [tip + (d, 0, 0), hook + (d, 0, .5)], .03, 'steel_dark')
    block(w, hook + (0, 0, .2), (.22, .14, .36), 'rust_dark')
    a, b = hook + (-3.2, .6, -2.5), hook + (3.3, -.7, -1.7)
    beam(w, a, b, .28, .46, 'rust')
    for t in (.22, .78):
        bar(w, [hook, a + (b - a) * t + (0, 0, .2)], .03, 'steel_dark')
    house = foot + (3.6, 1.4, 0)
    drum = polygon(10, .55)
    loft(w, [np.stack([np.full(10, house[0] - 2.2 + x), house[1] - 2.6 + drum[:, 0], house[2] + .85 + drum[:, 1]], 1) for x in (0, 1.3)], 'rust', crease=40)
    for x in (-2.35, -.8):
        block(w, house + (x, -2.6, .5), (.08, .5, .5), 'rust_dark')
    for a, half in (((0, 1.0, 1.1), (1.3, .05, 1.1)), ((-1.3, 0, 1.1), (.05, 1.0, 1.1)), ((1.3, 0, .8), (.05, 1.0, .8))):
        block(w, house + a, half, 'tin')
    block(w, house + (0, -.1, 2.3), (1.6, 1.4, .05), 'tin', turned(9, -6))


def fence(w):
    """The boards that kept people out, and the gate under its blank sign."""
    for x in np.r_[np.arange(-15.2, -4.5, 2.2), np.arange(5.0, 13.2, 2.2)]:
        luck = w.chance.random()
        if luck < .14:
            continue
        lean = w.chance.uniform(-8, 10) if luck < .75 else w.chance.uniform(48, 84)
        turn = turned(lean, 0, w.chance.uniform(-3, 3))
        foot = np.array([x + 1.1, -5.4, 0])
        for i in range(4):
            tall = w.chance.uniform(.95, 1.12) if w.chance.random() < .85 else w.chance.uniform(.4, .8)
            block(w, foot + turn @ np.array([-.8 + i * .53, 0, tall * 1.05 - .05]), (.25, .03, 1.05 * tall), 'wood', turn, w.chance.uniform(.6, 1.))
        for h in (.5, 1.6):
            block(w, foot + turn @ np.array([0, .07, h]), (1.09, .05, .06), 'wood', turn, .8)
    for x in (-3.9, 3.9):
        block(w, (x, -5.4, 2.3), (.16, .16, 2.4), 'wood')
        bar(w, [(x, -5.3, 3.4), (x, -3.6, 0)], .08, 'wood', 4)
    block(w, (0, -5.45, 4.0), (4.0, .06, .62), 'paint_green', turned(0, 2.2, 0))
    for h in (-.62, .62):
        block(w, (0, -5.5, 4.0 + h), (4.1, .09, .07), 'wood', turned(0, 2.2, 0))


# ---------------------------------------------------------------------------------------------------------------------
# A bank that meant to stand for ever.
# ---------------------------------------------------------------------------------------------------------------------

def ruin_bank(w):
    levels = [1.4, 7.4, 11.4, 15.4, 19.4, 23.4, 27.4]
    others = wounds([((-20, 21, 27), (6, 6, 6)), ((-4, 23, 14), (4, 3, 4)), ((-9.5, 2, 30), (3, 3, 3.4)), ((-21, 9, 12), (3, 4, 4))], 1.1, 3.6)

    def wing(p):
        """The right wing came down, but for the corner at its back."""
        p = np.asarray(p, float)
        x, y, z = p[..., 0], p[..., 1], p[..., 2]
        rest = 8.0 + 9.5 * np.exp(-np.maximum(z - 1.4, 0) / 2.6) - .10 * (y - 11) - x + 1.7 * noise3(p, 3.6) + .6 * noise3(p, 1.4)
        shard = np.minimum(4.6 - np.hypot(x - 20, y - 22) + 1.3 * noise3(p + 20, 3.), 17.5 - z)
        return np.maximum(rest, shard)

    def field(p):
        return np.minimum(wing(p), others(p))
    walls, bones = shifted(field, -.3), shifted(field, 1.)
    centre = (0., 11.6)
    # Floors: two side pieces that reach the front, and a middle that leaves the high hall open.
    decks = [lambda p: np.where((np.abs(np.asarray(p)[..., 0]) > 18.6) | (np.asarray(p)[..., 1] < 8.4) | (np.asarray(p)[..., 1] > 20.2), -9., 60.)]
    for s, z in enumerate(levels[1:], 1):
        here = shifted(field, w.chance.uniform(-1., 1.2))
        
        def laid(p, h=here, s=s):
            x, y = np.abs(np.asarray(p)[..., 0]), np.asarray(p)[..., 1]
            return np.where((x < 13) & (y < (15.5 if s == 1 else 8.4 if s < 4 else 0)) | (x > 18.6) | (y < 3.6) | (y > 20.2), -9., h(p))
        decks.append(laid)
        start = 14.5 if s == 1 else 7.4 if s < 4 else 2.6
        for x0, x1, y0 in ((-19.6, -12, 2.6), (-12, 12, start), (12, 19.6, 2.6)):
            plate(w, (0, 0, z), (1, 0, 0), (0, 1, 0), np.linspace(x0, x1, max(3, round((x1 - x0) / 2.7)) + 1), np.linspace(y0, 21.2, max(3, round((21.2 - y0) / 2.7)) + 1), .36, 'stone', here, (1, 1, int(x0 < -15), int(x1 > 15)), .5, .8, .5, tone=.88)
        if s < 6:
            partitions(w, (0, 13.5), (18, 7.5), (3, 2.6), z, levels[s + 1] - .36, shifted(here, -1.), 3)
    core(w, (-14.6, 14.6), (2.4, 2.6), [*levels, 30.2], bones)
    stairs(w, Side((-14.6, 14.6), 0), -.8, 0, 1.1, levels, bones)
    clutter(w, (0, 12), 18, (0, 0), levels, field, decks)
    for x in (-9, -3, 3, 9, 15):
        for y in (9.5, 15.5):
            mast(w, polygon(8, .48) + (x, y), levels, 'stone_pale', bones, 1, tone=.85, held=field)
    w.put([(-19.8, 2.4, 1.4), (19.8, 2.4, 1.4), (19.8, 21.4, 1.4), (-19.8, 21.4, 1.4)], [(0, 1, 2, 3)], 'stone', tone=.8)
    # The four sides. The front stands in two planes: the wings before, the hall wall behind the columns.
    ahead, left, back, right = (Side(centre, k) for k in (0, 3, 2, 1))
    opened = lambda a, b, s: s < 2 and abs(a + b) < 7
    base = [.0, *levels[1:]]
    front(w, ahead, [-18.6, -15.9, -13.2], 9.4, base, walls, field, crown=0, tall=2.6, thick=.55)
    front(w, ahead, [13.2, 15.9, 18.6], 9.4, base, walls, field, crown=0, tall=2.6, thick=.55)
    front(w, ahead, [-11.6, -7.0, -2.4, 2.4, 7.0, 11.6], 4.6, [.8, 7.4, 11.4, 15.4, 19.0], walls, field, crown=0, tall=2.4, thick=.6, bars=3, skip=opened)
    front(w, ahead, np.linspace(-12.2, 12.2, 9), 9.4, [21.6, 23.4, 27.4], walls, field, crown=0, tall=.7, thick=.5)
    for s in (-1, 1):                                                         # the inner cheeks of the two wings
        plate(w, (s * 12.0, 0, 0), (0, -s * -1., 0) if s < 0 else (0, 1., 0), UP, np.linspace(2.4, 7.2, 3), [.8, 7.4, 13.4, 19.4], .5, 'stone', walls, (0, 0, 1, 1), .4, .5, tone=.85) if s > 0 else plate(w, (-12.0, 0, 0), (0, 1., 0), UP, np.linspace(2.4, 7.2, 3), [.8, 7.4, 13.4, 19.4], .5, 'stone', walls, (0, 0, 1, 1), .4, .5, tone=.85)
    front(w, left, np.linspace(-7.6, 7.6, 6), 20, base, walls, field, crown=0, tall=2.6, thick=.5)
    front(w, right, np.linspace(-7.6, 7.6, 6), 20, base, walls, field, crown=0, tall=2.6, thick=.5)
    front(w, back, np.linspace(-18.0, 18.0, 11), 9.6, base, walls, field, crown=0, tall=2.6, thick=.5)
    quoins(w, centre, (20, 9.5), base, walls, field)
    for side, long, v in ((ahead, 20, 9.4), (left, 9.4, 20), (back, 20, 9.6), (right, 9.4, 20)):
        entablature(w, side, long, v, 19.0, 21.6, walls)
        ledge(w, side, -long, long, v + .1, 27.5, walls, .8, .7, step=2.6)
        for u0, u1 in zip(np.linspace(-long, long, round(long / 1.5) + 1)[:-1], np.linspace(-long, long, round(long / 1.5) + 1)[1:]):
            spandrel(w, side, u0 + .02, u1 - .02, 27.8, 29.1, v + .15, walls, 'stone', .1, .5)
        if v < 15:
            ledge(w, side, -long, long, v + .1, 7.2, walls, .3, .4) if side is back else None
    bank_crest(w, walls)
    bank_columns(w)
    doorway(w, 7.0, 2.0, 8.6, 1.4, (0, 38), 5.4, frames=((1.5, 1.1), (.95, .75), (.45, .4)))
    coin = lambda r, y: np.stack([r * np.cos(np.linspace(0, 2 * math.pi, 20, False)), np.full(20, y), 11.9 + r * np.sin(np.linspace(0, 2 * math.pi, 20, False))], 1)
    loft(w, [coin(1.5, 7.0), coin(1.5, 6.1), coin(1.25, 5.95), coin(1.2, 6.15), coin(.45, 6.1), coin(.3, 5.85)], 'bronze_worn', False, crease=30)
    plate(w, (0, 7.1, 0), (1, 0, 0), UP, [-1.95, 0, 1.95], [9.6, 11.0, 12.2], .4, 'stone', WHOLE, (0, 0, 0, 0))
    stair = [(0., -.4)]                                                       # steps the whole width of the columns
    for i in range(6):
        stair += [(.05 + i * .42, i * .233), (.05 + i * .42, (i + 1) * .233)]
    stair += [(5.2, 1.398), (5.2, -.4)]
    loft(w, [[(x, y, z) for y, z in stair] for x in (-12.2, -6, 0, 6, 12.2)], 'stone', crease=10)
    for s in (-1, 1):                                                         # blocks beside them, each with a lamp
        block(w, (s * 12.6, 1.5, .8), (.6, 1.5, 1.2), 'stone_pale')
        if s < 0:
            bar(w, [(s * 12.6, .9, 2.0), (s * 12.6, .9, 4.6)], [.16, .08], 'bronze_worn', 6)
            for a in (0, 2.1, 4.2):
                bar(w, [(s * 12.6, .9, 4.3), (s * 12.6 + .5 * math.cos(a), .9 + .5 * math.sin(a), 4.5), (s * 12.6 + .6 * math.cos(a), .9 + .6 * math.sin(a), 5.0)], .04, 'bronze_worn')
    vault(w, np.array([1.5, 18.6, 1.4]))
    # What the wing came down as: floors one upon another, and the front of it over the pavement.
    clear = lambda x, y: (x > 9.5 or y < -1 or y > 23 or x < -21.5) and not (abs(x) < 6 and y < 8)
    skirt = [((15.0, 11.5), 9.5, 5.6), ((17.0, 3.0), 7.0, 3.6), ((23, 9), 6.0, 2.6), ((16.5, 20), 6.0, 3.6), ((12.5, -2.6), 4.4, 1.6), ((-22.5, 9), 3.0, 1.0), ((-20.6, 23.6), 4.0, 1.5), ((-4, 24), 3.2, 1.0)]
    for spot, spread, high in skirt:
        heap(w, spot, (spread, spread * w.chance.uniform(.8, 1.)), high, 'stone', w.chance.uniform(0, 6), .64)
    for i, (z, lean, turn) in enumerate(((3.0, 15, 4), (4.5, 12, -3), (6.0, 17, 7), (7.6, 9, -6))):
        seed = w.chance.uniform(0, 90, 3)
        a, t = math.radians(lean), math.radians(turn)
        along = np.array([math.cos(a) * math.cos(t), math.cos(a) * math.sin(t), -math.sin(a)])
        origin = np.array([9.6 + i * .5, 12.0, z + 1.6])

        def left_(p, origin=origin, along=along, seed=seed, i=i):
            q = p - origin
            u, v = q @ along, np.abs(q[..., 1] - along[1] * (q @ along))
            return np.minimum(np.minimum(u, 10.5 - i * .9 - u), 8.0 - i * 1.0 - v) + 1.5 * noise3(p + seed, 3.) + .2
        plate(w, origin, along, (-math.sin(t), math.cos(t), 0), np.linspace(-.6, 11, 6), np.linspace(-8.4, 8.4, 8), .34, 'stone', left_, (1, 1, 1, 1), .6, .9, .3)
        for _ in range(4):
            u, v = w.chance.uniform(2, 8), w.chance.uniform(-5, 5)
            p = origin + along * u + (0, v, -.9)
            block(w, p, (.36, .36, .75), 'stone', turned(*w.chance.uniform(-24, 24, 2)), .9, .2)
    debris(w, skirt, 100, 'stone', clear, 1.4)
    for z, long, turn in ((11.4, 5.2, 66), (15.4, 4.4, 74), (19.4, 5.6, 58), (23.4, 3.8, 78)):   # floors that hang where the wing tore off
        a, seed = math.radians(turn), w.chance.uniform(0, 90)
        x = 7.6 + 9.5 * math.exp(-(z - 1.4) / 2.6)
        plate(w, (x, 9.5, z - .02), (math.cos(a), 0, -math.sin(a)), (0, 1, 0), np.linspace(0, long, 4), np.linspace(0, 7.5, 4), .34, 'stone',
              lambda p, z=z, long=long, seed=seed: np.minimum(p[..., 2] - z + long * .75, 60) + 1.4 * noise3(p + seed, 2.4), (1, 1, 0, 1), .5, .9)
    big_pieces(w, [('parapet', (13.5, -4.6), 8, 6.6), ('wall', (18.6, -2.4), 20, 3), ('wall', (25.6, 5.0), 84, 2), ('parapet', (24.4, 17.0), 100, 5.), ('beam', (20.5, 21.5), 30, 8.), ('beam', (21.5, -4.8), 34, 7.)])
    return [((5, 8, 16), 4.5), ((-19, 10, 11), 3.2), ((-15, 3, 13), 3.), ((8, 14, 24), 4.)]


def quoins(w, centre, half, levels, field, floors):
    """Corners of long and short stones laid by turns."""
    for k in range(4):
        side = Side(centre, k)
        long, v = half if k % 2 == 0 else half[::-1]
        mast(w, side.plan([(long - 1.2, v - 1.2), (long - 1.2, v), (long, v), (long, v - 1.2)]), levels, 'stone', field, 2, top=True, held=floors)
        for i, z in enumerate(np.arange(.75, 18.4, 1.25)):
            if field(side.at(long, v, z)[None])[0] > .7:
                a, b = (1.45, .95) if i % 2 else (.95, 1.45)
                c = side.at(long + .12 - a / 2, v + .12 - b / 2, z)
                size = (a / 2, b / 2) if k % 2 == 0 else (b / 2, a / 2)
                block(w, c, (*size, .56), 'stone', None, w.chance.uniform(.8, 1.), .05)


def entablature(w, side, long, v, z0, z1, field):
    """Beam, frieze, teeth and cornice over the columns, in lengths of which some have come down."""
    ring = [(-1.6, z0), (.25, z0), (.25, z0 + .75), (.12, z0 + .8), (.12, z0 + 1.6), (.35, z0 + 1.65), (.35, z0 + 1.95), (1.05, z0 + 2.05), (1.15, z0 + 2.45), (.2, z1), (-1.6, z1)]
    count = round(2 * long / 2.3)
    lines = np.linspace(-long - .25, long + .25, count + 1)
    for a, b in zip(lines[:-1], lines[1:]):
        if field(side.at((a + b) / 2, v, (z0 + z1) / 2)[None])[0] < .9:
            continue
        ends = w.chance.uniform(-.0, .0, 2)
        loft(w, [[side.at(u, v + d, z) for d, z in ring] for u in (a + .015 + ends[0], b - .015 + ends[1])], 'stone_pale', crease=15, tone=w.chance.uniform(.82, 1.))
        for u in np.arange(a + .3, b - .1, .72):
            if w.chance.random() < .93:
                c = side.at(u, v + .55, z0 + 1.82)
                block(w, c, (.17, .24, .15) if side.k % 2 == 0 else (.24, .17, .15), 'stone_pale')


def bank_crest(w, field):
    """The raised middle of the parapet, with a clock that stopped."""
    for x0, x1, high in ((-5.6, -3.4, 30.2), (-3.4, 3.4, 32.0), (3.4, 5.6, 30.2)):
        if field(np.array([[(x0 + x1) / 2, 2.4, 29.]]))[0] > -1:
            ring = [(x0, 1.7), (x1, 1.7), (x1, 3.0), (x0, 3.0)]
            loft(w, [np.c_[ring, np.full(4, z)] for z in (27.6, high - .3)], 'stone', tone=.95)
            wide = [(x0 - .15, 1.45), (x1 + .15, 1.45), (x1 + .15, 3.2), (x0 - .15, 3.2)]
            loft(w, [np.c_[wide, np.full(4, z)] for z in (high - .3, high)], 'stone_pale')
    a = np.linspace(0, 2 * math.pi, 24, False)
    disc = lambda r, y: np.stack([r * np.cos(a), np.full(24, y), 29.8 + r * np.sin(a)], 1)
    loft(w, [disc(1.55, 1.75), disc(1.55, 1.35), disc(1.3, 1.3), disc(1.25, 1.5)], 'bronze_worn', False, crease=30)
    for i in range(12):
        q = math.pi / 6 * i
        block(w, (1.02 * math.sin(q), 1.47, 29.8 + 1.02 * math.cos(q)), (.045, .03, .13), 'stone_dark', turned(y=math.degrees(q)))
    for q, long in ((2.2, .85), (5.3, .6)):
        bar(w, [(0, 1.42, 29.8), (long * math.sin(q), 1.42, 29.8 + long * math.cos(q))], [.06, .03], 'stone_dark', 4)
    bar(w, [(0, 2.4, 31.9), (0, 2.4, 36.4), (.5, 2.2, 38.2)], [.10, .07, .04], 'rust_dark', 5)


def fluted(w, x, y, z0, z1, broken=False, turn=None):
    """A grooved column, a little thinner at its head."""
    a = np.linspace(0, 2 * math.pi, 24, False)
    groove = np.where(np.arange(24) % 2, .90, 1.)
    rings = []
    for t in (0, .35, .7, 1.):
        r = .98 - .17 * t ** 1.6
        rings.append(np.stack([x + r * groove * np.cos(a), y + r * groove * np.sin(a), np.full(24, z0 + (z1 - z0) * t)], 1))
    if broken:
        rings[-1][:, 2] += 1.1 * np.cos(a - .7) + w.chance.uniform(-.3, .3, 24)
    loft(w, rings, 'stone_pale', False, True, crease=12, tone=.95)


def bank_columns(w):
    """Six columns three storeys high. One broke off, one is a stump, and its drums lie on the steps."""
    y = 3.7
    a = np.linspace(0, 2 * math.pi, 16, False)
    round_ = lambda x, r, z: np.stack([x + r * np.cos(a), y + r * np.sin(a), np.full(16, z)], 1)
    for x, top in ((-11., 17.6), (-6.9, 17.6), (-2.75, 17.6), (2.75, 17.6), (6.9, 9.4), (11., 4.2)):
        block(w, (x, y, 1.6), (1.32, 1.32, .26), 'stone_pale')
        loft(w, [round_(x, r, z) for r, z in ((1.28, 1.85), (1.34, 2.05), (1.22, 2.25), (1.05, 2.3), (1.12, 2.5), (1.0, 2.65))], 'stone_pale', False, False, crease=40)
        fluted(w, x, y, 2.6, top, top < 17)
        if top > 17:
            loft(w, [round_(x, r, z) for r, z in ((.86, 17.5), (.92, 17.6), (.84, 17.75), (.9, 18.0), (1.25, 18.55))], 'stone_pale', False, False, crease=40)
            block(w, (x, y, 18.77), (1.34, 1.34, .24), 'stone_pale')
    drums = [((7.6, -1.2, .88), 3.0, 8, 0), ((11.4, -1.6, .85), 2.2, 40, 4), ((4.4, -3.4, .86), 1.7, -30, 0), ((14.6, -5.8, .9), 2.6, 15, 6)]
    groove = np.where(np.arange(24) % 2, .90, 1.)
    b = np.linspace(0, 2 * math.pi, 24, False)
    for at, long, turn, tilt in drums:
        m = turned(y=tilt, z=turn)
        rings = [np.stack([np.full(24, u) + (w.chance.uniform(-.12, .12, 24)), .9 * groove * np.cos(b), .9 * groove * np.sin(b)], 1) @ m.T + at for u in (-long / 2, long / 2)]
        loft(w, rings, 'stone_pale', crease=12)


def vault(w, at):
    """The strong room at the back of the hall, its round door standing open, and nothing in it."""
    a = np.linspace(0, 2 * math.pi, 24, False)
    ring = lambda r, y, c=np.zeros(3), m=np.eye(3): np.stack([r * np.cos(a), np.full(24, y), r * np.sin(a)], 1) @ m.T + at + (0, 0, 2.35) + c
    x0, x1, h = -4.2, 4.2, 5.6
    square = np.array([(1, 0), (1, .27), (1, .58), (1, 1), (.58, 1), (.27, 1), (0, 1), (-.27, 1), (-.58, 1), (-1, 1), (-1, .58), (-1, .27), (-1, 0), (-1, -.27), (-1, -.58), (-1, -1), (-.58, -1), (-.27, -1), (0, -1), (.27, -1), (.58, -1), (1, -1), (1, -.58), (1, -.27)])
    wall = np.stack([square[:, 0] * 4.2, np.zeros(24), np.where(square[:, 1] > 0, square[:, 1] * 3.2, square[:, 1] * 2.35)], 1) + at + (0, 0, 2.35)
    loft(w, [wall + (0, 2.4, 0), wall, ring(2.15, 0)], 'stone', False, False, crease=20)
    loft(w, [ring(2.15, .02), ring(2.15, -.22), ring(1.85, -.22), ring(1.7, .9), ring(1.7, 2.2)], 'steel', False, True, crease=25)
    m = turned(z=-105)
    hinge = np.array([-2.2, -.3, 0])
    off = hinge + m @ np.array([2.0, 0, 0])
    loft(w, [ring(1.6, .55, off, m), ring(1.72, .1, off, m), ring(1.95, .05, off, m), ring(1.95, -.2, off, m), ring(1.1, -.28, off, m)], 'steel', crease=25)
    c = at + (0, 0, 2.35) + off
    for k in range(5):
        q = 2 * math.pi * k / 5
        bar(w, [c + m @ np.array([0, -.5, 0]), c + m @ np.array([.75 * math.cos(q), -.5, .75 * math.sin(q)])], .05, 'bronze_worn', 4)
    bar(w, [c + m @ np.array([0, -.2, 0]), c + m @ np.array([0, -.6, 0])], .12, 'bronze_worn', 6, True)
    bar(w, [c + m @ np.array([.75 * math.cos(q), -.5, .75 * math.sin(q)]) for q in np.linspace(0, 2 * math.pi, 11)], .05, 'bronze_worn', 4)
    for z in (-1.3, 1.3):
        bar(w, [at + (-2.45, -.2, 2.35 + z), c + m @ np.array([-1.7, 0, z])], .16, 'steel_dark', 6, True)


# ---------------------------------------------------------------------------------------------------------------------
# A tower that narrows to a point.
# ---------------------------------------------------------------------------------------------------------------------

def ruin_tower_pyramid(w):
    middle = np.array([0., 15.])
    high, stripped = 140., 93.
    levels = np.r_[0, 9., 9. + 4. * np.arange(1, 22)]
    slim = lambda z: (1.7 + 13.3 * np.clip(1 - z / high, 0, 1) ** 1.12) / 15.   # it is built straight and then drawn together
    others = wounds([((14, 1.5, 58), (9.5, 11, 14)), ((-15, 28, 33), (7, 7, 9)), ((-14, 4, 76), (9, 9, 8)), ((6, 30, 70), (7, 5, 9)), ((-7, 0, 27), (4, 3, 4)), ((12, 24, 92), (12, 12, 8))], 1.4, 4.4)

    def field(p):
        p = np.asarray(p, float)
        return np.minimum(others(p), (stripped + 1 - p[..., 2]) * .9 + 6 * noise3(p + 60, 8.))
    walls, floors = shifted(field, -.9), shifted(others, .4)
    bones = shifted(others, 2.6)
    inner = (4.6, 4.6)
    decks = [WHOLE]
    mark = w.mark()
    for s, z in enumerate(levels[1:], 1):
        gives, seed = w.chance.uniform(-1., 1.6), w.chance.uniform(0, 90, 3)
        here = lambda p, g=gives, q=seed: floors(p) + g + 2.2 * noise3(np.asarray(p, float) + q, 4.6)
        n = 9 if s < 8 else 7 if s < 15 else 5
        plate(w, (*middle, z), (1, 0, 0), (0, 1, 0), np.linspace(-14.6, 14.6, n + 1), np.linspace(-14.6, 14.6, n + 1), .34, 'stone', here, (1, 1, 1, 1), .6, .7, .5, tone=.86)
        decks.append(here)
        if s < 21:
            partitions(w, middle, (14.5, 14.5), inner, z, z + 3.66, shifted(here, -1.), 3 if s < 10 else 1)
    clutter(w, middle, 14, inner, levels[1:14], others, decks[1:14])
    core(w, middle, inner, [.3, *levels[1:], 97.], shifted(others, 1.8))
    stairs(w, Side(middle, 0), -1.4, 0, 1.6, levels[1:14], shifted(others, 1.))
    for x in (-8.6, 8.6):
        for y in (-8.6, 8.6):
            mast(w, np.array([(-.45, -.45), (.45, -.45), (.45, .45), (-.45, .45)]) + middle + (x, y), levels, 'stone', shifted(others, 1.2), 1, tone=.8, held=floors)
    # The front: eight bays that become four half way up, over an open hall on slanting legs.
    fine, coarse = np.linspace(-12.6, 12.6, 9), np.linspace(-12.6, 12.6, 5)
    for k in range(4):
        side = Side(middle, k)
        front(w, side, fine, 14.8, levels[1:12], walls, floors, crown=0, thick=.42, proud=.45, raised=.22, tall=.8, head=.7)
        front(w, side, coarse, 14.8, levels[11:], walls, floors, crown=0, thick=.62, proud=.6, raised=.25, tall=.8, head=.7, bars=3)
        for z, deep in ((9., .9), (49., .8)):
            ledge(w, side, -13.4, 13.4, 14.9, z - .1, walls, deep, .9)
        for u in coarse:                                                      # legs of the hall: they spread toward the ground
            if k == 0 and abs(u) < 1:
                continue
            for d in (-1, 1):
                foot, top = side.at(u + d * 1.5, 15.0), side.at(u + d * .35, 14.7)
                ring = lambda c, z, r: [(*(c[:2] + side.along[:2] * a * r + side.out[:2] * b * r * 1.4), z) for a, b in ((-1, -1), (-1, 1), (1, 1), (1, -1))]
                loft(w, [ring(foot, -.4, .5), ring(top, 9., .38)], 'stone_pale', False, False, crease=20)
        # The four great ribs on the corners go on past the last floor.
        rib = [(13.2, 13.2), (13.2, 14.6), (14.6, 16.1), (16.1, 14.6), (14.6, 13.2)]
        mast(w, side.plan(rib), [-.4, *levels[1:], 97, 101, 105 + 3 * (k % 2)], 'stone_pale', shifted(others, 1.2), 2, top=True, held=floors)
    pyramid_lobby(w, middle)

    def drawn(p):
        z = p[:, 2]
        k = slim(z)[:, None]
        q = p.copy()
        q[:, :2] = middle + (p[:, :2] - middle) * k
        tip = np.clip((z - 128) / 12, 0, 1)                              # its point has bent over
        return q + np.stack([tip * 4.6, -tip * 2.4, -tip * 1.9], 1)
    w.bend(mark, drawn)
    pyramid_steel(w, middle, high, drawn)
    doorway(w, 3.4, 2.2, 6.6, .4, (0, None, 70, 0), 3.2, frames=((1.2, 1.3), (.75, .9), (.35, .45)))
    clear = lambda x, y: not (abs(x) < 6 and y < 6) and (abs(x) > 15.5 or not .5 < y < 29.5)
    rubble(w, [((15.5, -1.5), 7.2, 3.8), ((19, 7), 5.0, 2.4), ((9.5, -4.4), 3.6, 1.4), ((-17, 30), 5.8, 2.8), ((-18.5, 22), 3.6, 1.2), ((-16.5, .5), 4.4, 1.5), ((6, 32.5), 4.2, 1.6), ((18, 27), 3.4, 1.)], 100, clear)
    big_pieces(w, [('wall', (17.4, -5.2), 24, 3), ('parapet', (8.4, -8.0), -12, 6.), ('wall', (-21.5, 26), 262, 2), ('beam', (21.5, 3.5), 62, 9.), ('beam', (-20.5, -2.6), 18, 8.), ('beam', (22.5, 13.), 100, 8.), ('parapet', (-22.4, 6.5), 74, 5.)])
    fallen_floor(w, (18.6, 1.2, .8), 6.5, 5.5, 34, 70)
    return [((9, 7, 50), 5.), ((-7, 21, 30), 4.5), ((-5, 11, 70), 4.), ((-6, 3, 24), 3.)]


def pyramid_lobby(w, middle):
    """The hall under the tower: its floor, and glass set back behind the legs."""
    w.put([(*(middle + p), .4) for p in polygon(4, 21.5, math.pi / 4)], [(0, 1, 2, 3)], 'stone', tone=.85)
    for k in range(4):
        side = Side(middle, k)
        w.put([side.at(-15.2, 15.2, -.4), side.at(15.2, 15.2, -.4), side.at(15.2, 15.2, .4), side.at(-15.2, 15.2, .4)], [(0, 1, 2, 3)], 'stone_dark')
        lines = np.linspace(-11.4, 11.4, 9)
        for u in lines:
            if k == 0 and abs(u) < 3.2:
                continue
            bend = w.chance.random() < .25
            bar(w, [side.at(u, 11.4, .4), side.at(u, 11.4 + bend * w.chance.uniform(.2, .7), 4.2), side.at(u, 11.4, 8.8)], .11, 'steel', 4)
        for a, b in zip(lines[:-1], lines[1:]):
            if k == 0 and max(abs(a), abs(b)) < 3.2:
                continue
            for z in (.5, 3.6, 6.4):
                if w.chance.random() < .85:
                    bar(w, [side.at(a, 11.4, z), side.at(b, 11.4, z)], .08, 'steel')
            for z0, z1 in ((.6, 3.5), (3.7, 6.3), (6.5, 8.6)):
                luck = w.chance.random()
                if luck < .16:
                    w.put([side.at(a, 11.38, z0), side.at(b, 11.38, z0), side.at(b, 11.38, z1), side.at(a, 11.38, z1)], [(0, 1, 2, 3)], 'glass_dark')
                elif luck < .5:
                    c, d = (a, b) if luck < .33 else (b, a)
                    p = [side.at(c, 11.38, z0), side.at(c + (d - c) * w.chance.uniform(.5, 1), 11.38, z0), side.at(c + (d - c) * .3, 11.38, z0 + (z1 - z0) * .25), side.at(c, 11.38, z0 + (z1 - z0) * w.chance.uniform(.4, .9))]
                    w.put(p, [(0, 1, 2, 3)] if c < d else [(3, 2, 1, 0)], 'glass_dark')


def pyramid_steel(w, middle, high, drawn):
    """The top third: the frame alone, with a few sheets of its skin. It is laid out straight like the rest and drawn together."""
    zs = np.array([90., 97., 101.5, 106., 110.5, 115., 119.5, 124., 128.5, 133., 137., 140.])
    rod = lambda points, thick, material, sides=4: bar(w, drawn(np.array(points, float)), thick, material, sides)
    wide = 14.2
    for k in range(4):
        side = Side(middle, k)
        for i, (a, b) in enumerate(zip(zs[:-1], zs[1:])):
            size = 1.15 - .6 * (a - 90) / 50
            p, q, r, t = side.at(wide, wide, a), side.at(wide, wide, b), side.at(-wide, wide, a), side.at(-wide, wide, b)
            rod([p, q], .30 * size, 'rust_dark', 6)
            rod([q, t], .17 * size, 'rust')
            m0, m1 = side.at(0, wide, a), side.at(0, wide, b)
            if a < 126:
                rod([m0, m1], .17 * size, 'rust_dark')
                for s, e in ((p, m1), (r, m1)) if i % 2 else ((m0, q), (m0, t)):
                    if w.chance.random() < .86:
                        rod([s, e], .11 * size, 'rust')
            elif w.chance.random() < .85:
                rod([p, t] if (i + k) % 2 else [r, q], .10 * size, 'rust')
    inner = 4.4
    square = np.array([(-inner, -inner), (inner, -inner), (inner, inner), (-inner, inner)]) + middle
    for low, top in zip(zs[1:8], zs[2:9]):                                    # the stairs' shaft within, tied to the frame
        for i in range(4):
            a, b = square[i], square[(i + 1) % 4]
            rod([(*a, low), (*a, top)], .13, 'rust_dark')
            rod([(*a, low), (*b, top)], .08, 'rust', 3)
            rod([(*a, top), (*b, top)], .10, 'rust')
            corner = middle + (a - middle) / inner * wide
            rod([(*a, top), (*corner, top)], .13, 'rust')
    mark = w.mark()
    for k in range(4):
        side, seed = Side(middle, k), w.chance.uniform(0, 90, 3)
        skin = lambda p, q=seed: noise3(np.asarray(p, float) * (1, 1, 1.7) + q, 12.) * 5 - 1.1 - .05 * (np.asarray(p)[..., 2] - 97)
        plate(w, side.at(0, 14.8), side.along, UP, np.linspace(-13.6, 13.6, 7), np.linspace(93.5, 127, 12), .3, 'tin', skin, (1, 1, 1, 1), 1.6, 0)
    for z in zs[2:9]:
        if w.chance.random() < .7:
            seed = w.chance.uniform(0, 90, 3)
            plate(w, (*middle, z + .15), (1, 0, 0), (0, 1, 0), np.linspace(-14, 14, 6), np.linspace(-14, 14, 6), .1, 'tin', lambda p, q=seed: noise3(p + q, 9.) * 5 - .3, (1, 1, 1, 1), 1., 0)
    w.bend(mark, drawn)
    ring = polygon(8, 1.9)
    head = drawn(np.array([[*middle, 140.]]))[0]
    for h in (-.2, .7):
        bar(w, [head + (x, y, h) for x, y in [*ring, ring[0]]], .10, 'bronze_worn', 4)
    for x, y in ring:
        bar(w, [head + (x, y, -.2), head + (x, y, .7)], .06, 'bronze_worn')
    for x, y in ring[::2]:
        bar(w, [head + (x, y, -.2), head - (0, 0, .2)], .08, 'rust')


# ---------------------------------------------------------------------------------------------------------------------
# A torn piece of a street down town.
# ---------------------------------------------------------------------------------------------------------------------

BURST = np.array([9., -2.2])                                                  # where the water main blew out of the road


def road_edge(p):
    """How far a place lies within the piece of street that is left; its outline is bitten all round."""
    p = np.asarray(p, float)
    q = np.stack([p[..., 0], p[..., 1], np.zeros(p.shape[:-1])], -1)
    keep = 5. * np.exp(-(((p[..., 0] + 19.5) / 5.) ** 2 + ((p[..., 1] - 12.) / 4.) ** 2))      # the walls of the stairs hold their ground
    ends = 39. - np.abs(p[..., 0]) + 11. * noise3(q + 5, 8.) + 2.4 * noise3(q, 2.6)
    sides = 14.8 - np.abs(p[..., 1]) + 7.5 * noise3(q + 77, 9.) + 1.8 * noise3(q + 3, 2.8) + keep
    near = noise3(q + 21, 3.6)                                                # and nothing reaches the rim of the sand's own net
    return np.minimum(np.minimum(ends, 42.5 + 2.4 * near - np.abs(p[..., 0])), np.minimum(sides, 16. + 1.8 * near - np.abs(p[..., 1])))


def lay_of(p):
    """How the ground under a place has moved: down at the outline, up around the burst. The land under it stays as it is."""
    p = np.asarray(p, float)
    sink = np.clip((3.2 - road_edge(p)) / 3.2, 0, 1.4) ** 2 * .75
    r = np.hypot((p[..., 0] - BURST[0]) / 1.3, p[..., 1] - BURST[1])
    q = np.stack([p[..., 0], p[..., 1], np.zeros(p.shape[:-1])], -1)
    return 1.3 * np.exp(-((r - 3.7) / 1.5) ** 2) - sink + .06 * noise3(q + 200, 5.)


def shards(chance, box, count, crowd):
    """Cuts an oblong into irregular pieces, smaller where the crowd function says so: each piece holds what lies nearest its seed."""
    (x0, y0), (x1, y1) = box
    seeds = []
    while len(seeds) < count:
        p = np.array([chance.uniform(x0, x1), chance.uniform(y0, y1)])
        if chance.random() < crowd(p) and all(np.hypot(*(p - q)) > .55 for q in seeds[-60:]):
            seeds.append(p)
    seeds = np.array(seeds)
    for i, p in enumerate(seeds):
        cell = [np.array(q) for q in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
        near = np.argsort(((seeds - p) ** 2).sum(1))[1:26]
        for q in seeds[near]:
            way, middle = q - p, (q + p) / 2
            out = []
            for a, b in zip(cell, cell[1:] + cell[:1]):
                da, db = (a - middle) @ way, (b - middle) @ way
                if da <= 0:
                    out.append(a)
                if (da <= 0) != (db <= 0):
                    out.append(a + (b - a) * da / (da - db))
            cell = out
            if len(cell) < 3:
                break
        if len(cell) >= 3:
            yield p, np.array(cell)


def slab_piece(w, outline, top, deep, material, tone, tilt=(0., 0.)):
    """A flat piece with upright sides and nothing underneath."""
    middle = outline.mean(0)
    n = len(outline)
    z = top + (outline - middle) @ np.asarray(tilt, float)
    p = np.r_[np.c_[outline, z], np.c_[middle + (outline - middle) * .97, z - deep]]
    w.put(p, [tuple(range(n))] + [(i, i + n, (i + 1) % n + n, (i + 1) % n) for i in range(n)], material, 15, tone)


def tilt_at(p):
    e = .35
    return np.array([(lay_of(p + d) - lay_of(p - d)) / (2 * e) for d in (np.array([e, 0]), np.array([0, e]))])


def ruin_street(w):
    kerb, wide = 7.6, 14.9
    burst = lambda p: np.hypot((p[..., 0] - BURST[0]) / 1.3, p[..., 1] - BURST[1])
    # What lies under it all, seen through every crack and in the hole.
    xs, ys = np.linspace(-49, 49, 57), np.linspace(-19, 19, 23)
    grid = np.array([[(x, y) for y in ys] for x in xs])
    z = np.where(road_edge(grid) > -1.5, -.12 + lay_of(grid), -1.)
    z = np.maximum(z, -1.)
    points = np.concatenate([grid, z[..., None]], 2)
    keep = (road_edge(grid) > -2.4) & (burst(grid) > 3.2)
    m = len(ys)
    faces = [(i * m + j, (i + 1) * m + j, (i + 1) * m + j + 1, i * m + j + 1) for i in range(len(xs) - 1) for j in range(m - 1) if keep[i:i + 2, j:j + 2].any()]
    w.put(points.reshape(-1, 3), faces, 'soil', 40, .8)
    # The hole. Its floor lies just over the land, so that no ground has to be dug away for it.
    rings = []
    for far, up in ((.6, .07), (1.6, .09), (2.3, .16), (2.8, .5), (3.3, .92), (4.0, 1.02), (5.0, .62)):
        ring = polygon(26, far) * w.chance.uniform(.93, 1.07, (26, 1)) * (1.3, 1) + BURST
        rings.append(np.c_[ring, up + w.chance.uniform(-.06, .06, 26) * (far > 2)])
    loft(w, rings[::-1], 'soil', False, True, crease=50, tone=.8)
    # The roadway in pieces.
    crowd = lambda p: np.clip(.16 + .9 * np.exp(-((burst(p) - 4.0) / 2.6) ** 2) + .55 * (road_edge(p) < 4) + .5 * max(0, noise3(np.r_[p, 0.], 7.)), 0, 1)
    for p, cell in shards(w.chance, ((-48, -kerb), (48, kerb)), 900, crowd):
        r, left = burst(p), road_edge(p)
        if left < -.4 or r < 2.7 or r < 3.6 and w.chance.random() < .5:
            continue
        middle = cell.mean(0)
        size = np.sqrt(np.abs(np.cross(cell - middle, np.roll(cell, -1, 0) - middle)).sum() / 2)
        cell = middle + (cell - middle) * (1 - min(.12, .05 / max(size, .3)))
        loose = r < 6.5 or left < 2.5
        tilt = tilt_at(middle) + w.chance.normal(0, .06 if loose else .006, 2)
        patch = w.chance.random() < .05
        slab_piece(w, cell, .05 + lay_of(middle) + w.chance.normal(0, .03 if loose else .006), .28, 'stone_dark', 1.1 if patch else w.chance.uniform(.55, .95), tilt)
    # White lines that are nearly gone, and the covers of the drains.
    for x in np.arange(-40, 41, 5.):
        for y in (-4.6, 4.6):
            for part in range(3):
                p = np.array([x + part * .8, y])
                if w.chance.random() < .33 and road_edge(p) > 3.5 and burst(p) > 6:
                    q = np.array([(-.36, -.07), (.36, -.07), (.36, .07), (-.36, .07)]) * w.chance.uniform(.6, 1., (4, 1)) + p
                    w.put(np.c_[q, .062 + lay_of(q)], [(0, 1, 2, 3)], 'stone_pale', tone=.55)
    for x, y in ((-26.5, 3.4), (-7.0, -5.4), (25.5, -3.6), (31., 5.6)):
        ring = polygon(14, .42) + (x, y)
        h = .075 + lay_of(np.array([x, y]))
        loft(w, [np.c_[ring, np.full(14, h - .1)], np.c_[ring, np.full(14, h)], np.c_[polygon(14, .34) + (x, y), np.full(14, h)], np.c_[polygon(14, .32) + (x, y), np.full(14, h - .02)]], 'rust_dark', crease=20)
    tram_rails(w, burst)
    water_main(w)
    for s in (-1, 1):
        pavement(w, s, kerb, wide)
    # Things that stand along the kerb.
    street_lamp(w, (-31.5, 8.9), 180)
    street_lamp(w, (25.0, 9.0), 180)
    street_lamp(w, (-13.0, -8.9), 0, bent=52)
    street_lamp(w, (27.0, -4.4), 171, lying=True)
    stairhead(w, np.array([-19.5, 11.6]))
    for spot, broken in (((-5.5, 8.5), False), ((19.0, -8.6), False), ((-28.5, -8.7), True)):
        hydrant(w, spot, broken)
    for spot, turn, lean, way in (((13.5, 8.7), 20, (4, 7), 30), ((-36.5, -8.8), 0, (-16, 9), -60), ((36.8, 8.9), 75, (24, -14), 10)):
        street_sign(w, spot, turn, lean, way)
    for (x, y), turn in (((-9.4, 9.6), 8), ((4.4, -9.9), 176), ((21.4, 10.4), -20)):
        bench(w, (x, y), turn)
    for at, turn in (((-1.5, 9.3), 10), ((33.2, 9.4), 50)):
        litter_bin(w, at, turn)
    sand(w, kerb)
    spots = [((7, -9.5), 3.4, 1.2), ((-38, 11.5), 3.2, 1.0), ((38, -11), 3.4, 1.1), ((16, 12.6), 2.6, .8), ((-24, -12.8), 2.8, .9)]
    rubble(w, spots, 60, lambda x, y: road_edge(np.array([x, y])) > .8 and not (-24 < x < -15 and y > 8) and not (np.hypot(x - 9, y + 2) < 3), .7)
    big_pieces(w, [('parapet', (8.6, -12.4), 160, 4.), ('beam', (-37, 9.2), -20, 5.5)])
    return []


def tram_rails(w, burst):
    """Two tracks down the middle, let into the road. The burst tore one of them and bent its ends up."""
    for y in (-3.05, -1.6, 1.6, 3.05):
        run = []
        for x in np.arange(-47, 47.1, 1.5):
            p = np.array([x, y])
            sound = road_edge(p)
            torn = burst(p) < 3.3 and y < 0
            if sound > .3 and not torn:
                lift = np.clip((5.2 - burst(p)) / 2, 0, 1) ** 2 * (1.1 if y < 0 else .2)
                run.append((x, y + lift * .5 * (1 if y > -2 else -1), .085 + lay_of(p) + lift))
            if (sound <= .3 or torn or x > 45.6) and run:
                if len(run) > 2:
                    for side in (-1, 1):
                        bar(w, np.array(run) + (0, side * .045, 0), .042, 'steel_dark' if side < 0 else 'rust_dark', 4)
                    bar(w, np.array(run) - (0, 0, .07), .06, 'rust', 4)
                run = []
    for x in np.arange(3.5, 15, .95):                                         # sleepers laid bare around the hole
        if 2.6 < np.hypot((x - BURST[0]) / 1.3, .1) < 4.9:
            p = np.array([x, -2.3])
            block(w, (x, -2.3, lay_of(p) + .02), (.13, 1.25, .1), 'wood', turned(w.chance.normal(0, 5), 0, w.chance.normal(0, 10)), .8)


def water_main(w):
    """The great pipe that burst: one end lies in the ground, the other has been thrown up through the road."""
    a = np.linspace(0, 2 * math.pi, 14, False)

    def pipe(path, radius, ragged):
        path = np.array(path, float)
        way = np.gradient(path, axis=0)
        way /= np.linalg.norm(way, axis=1, keepdims=True)
        side = np.cross(way, (0, 0, 1.))
        side /= np.linalg.norm(side, axis=1, keepdims=True)
        top = np.cross(side, way)
        ring = lambda i, r: path[i] + r * (np.cos(a)[:, None] * side[i] + np.sin(a)[:, None] * top[i])
        tear = way[-1] * w.chance.uniform(-.05, ragged, 14)[:, None]
        outer = [ring(i, radius) for i in range(len(path))]
        outer[-1] = outer[-1] + tear
        inner = [outer[-1] - (outer[-1] - path[-1] - tear) * .12, ring(-2, radius * .88), ring(0, radius * .88)]
        loft(w, [*outer, *inner], 'rust', False, False, crease=35)
        for i in range(1, len(path) - 1):                                     # collars
            loft(w, [ring(i, radius * f) + way[i] * d for f, d in ((1., -.14), (1.18, -.12), (1.18, .12), (1., .14))], 'rust_dark', False, False, crease=25)
    x, y = BURST
    pipe([(x - 6.5, y + .4, -.3), (x - 3.6, y + .3, .1), (x - 2.0, y + .1, .42), (x - 1.2, y, .55)], .5, .5)
    pipe([(x + 5.5, y - .6, -.5), (x + 3.4, y - .4, .55), (x + 1.8, y - .1, 1.5), (x + 1.0, y + .2, 2.05)], .5, .6)
    wet = polygon(12, 1.) * np.array([2.3, 1.5]) * w.chance.uniform(.75, 1.15, (12, 1)) + BURST
    w.put(np.c_[wet, np.full(12, .125)], [tuple(range(12))], 'glass_dark')
    for _ in range(26):                                                       # clods and pieces of road thrown out
        q = w.chance.uniform(0, 2 * math.pi)
        r = w.chance.uniform(1.6, 7.5)
        p = BURST + np.array([1.3 * math.cos(q), math.sin(q)]) * r
        size = w.chance.uniform(.12, .5)
        block(w, (*p, .06 + lay_of(p) + size * .2), (size, size * .8, size * .4), w.chance.choice(('stone_dark', 'soil', 'stone')), turned(*w.chance.uniform(-35, 35, 2), w.chance.uniform(0, 360)), .75, .4)


def pavement(w, s, kerb, wide):
    """Flags behind a kerb; some have sunk, some are gone."""
    x = -47.
    while x < 47:
        long = w.chance.uniform(1.5, 2.1)
        p = np.array([x + long / 2, s * (kerb + .17)])
        if road_edge(p) > .5 and w.chance.random() < .95:
            t = tilt_at(p)
            shift = w.chance.normal(0, .02, 2)
            corners_ = np.array([(-long / 2 + .02, -.17), (long / 2 - .02, -.17), (long / 2 - .02, .17), (-long / 2 + .02, .17)]) + p + shift
            slab_piece(w, corners_, .23 + lay_of(p) + w.chance.normal(0, .01), .45, 'stone', w.chance.uniform(.7, .95), t)
        x += long
    rows = np.linspace(kerb + .36, wide, 5)
    for j, (y0, y1) in enumerate(zip(rows[:-1], rows[1:])):
        x = -47 + (j % 2) * .9
        while x < 47:
            long = 1.8
            p = np.array([x + long / 2, s * (y0 + y1) / 2])
            left = road_edge(p)
            stairs_here = s > 0 and -23.4 < p[0] < -15.6 and j in (1, 2)
            if left > -.2 and not stairs_here and w.chance.random() < (.94 if left > 3 else .7):
                loose = left < 3 or w.chance.random() < .1
                skew = turned(z=w.chance.normal(0, 14 * np.clip((3 - left) / 3, 0, 1)))[:2, :2]
                half = np.array([long / 2 - .02, (y1 - y0) / 2 - .02])
                corners_ = np.array([(-1, -1), (1, -1), (1, 1), (-1, 1)]) * half @ skew.T + p
                pieces = [corners_]
                if w.chance.random() < .16:                                   # cracked across
                    a, b = w.chance.uniform(.25, .75, 2)
                    low, top = corners_[0] + (corners_[1] - corners_[0]) * a, corners_[3] + (corners_[2] - corners_[3]) * b
                    pieces = [np.array([corners_[0], low - (.02, 0), top - (.02, 0), corners_[3]]), np.array([low + (.02, 0), corners_[1], corners_[2], top + (.02, 0)])]
                for q in pieces:
                    slab_piece(w, q, .21 + lay_of(p) + w.chance.normal(0, .035 if loose else .007), .25, 'stone', w.chance.uniform(.42, .72), tilt_at(p) + w.chance.normal(0, .07 if loose else .004, 2))
            x += long


def street_lamp(w, at, turn, bent=0., lying=False):
    """A lamp from before the war: a fluted foot, a slim mast, two swept arms with a lantern each."""
    mark = w.mark()
    ring = lambda r, z, n=10: np.c_[polygon(n, r), np.full(n, z)]
    loft(w, [ring(r, z) for r, z in ((.34, -.35), (.34, .12), (.28, .18), (.24, .75), (.17, .95), (.19, 1.02), (.12, 1.1))], 'bronze_worn', crease=30)
    loft(w, [ring(r, z, 8) for r, z in ((.105, 1.05), (.095, 2.8), (.085, 4.4), (.075, 6.0), (.07, 7.4))], 'rust_dark', crease=40)
    loft(w, [ring(r, z, 8) for r, z in ((.13, 7.3), (.13, 7.5), (.05, 7.9), (.02, 8.4))], 'bronze_worn', crease=35)
    for s in (-1, 1):
        bar(w, [(0, 0, 6.5), (0, s * .5, 7.0), (0, s * 1.1, 7.25), (0, s * 1.7, 7.15)], .045, 'rust_dark', 4)
        bar(w, [(0, 0, 5.9), (0, s * .45, 6.4), (0, s * .55, 6.95)], .03, 'rust_dark')
        lamp = lambda r, z, s=s: np.c_[polygon(8, r) + (0, s * 1.7), np.full(8, z)]
        loft(w, [lamp(r, z) for r, z in ((.05, 7.25), (.30, 7.05), (.33, 6.96), (.28, 6.95))], 'bronze_worn', crease=30)
        if w.chance.random() < .55:
            loft(w, [lamp(r, z) for r, z in ((.26, 6.95), (.24, 6.7), (.12, 6.5))], 'glass_dark', crease=50)
        else:
            for k in range(0, 8, 2):
                x, y = polygon(8, .26)[k]
                bar(w, [(x, y + s * 1.7, 6.95), (x * .5, y * .5 + s * 1.7, 6.5)], .015, 'rust_dark')

    def fold(p):
        if not bent:
            return p
        t = np.clip((p[:, 2] - 2.6) / 1.6, 0, 1)                              # it folds over between two heights
        a = math.radians(bent) * t
        over = p[:, 2] - 2.6
        z = np.where(over > 0, 2.6 + over * np.cos(a * .5 * (1 + t)), p[:, 2])
        x = p[:, 0] + np.where(over > 0, over * np.sin(a * .5 * (1 + t)), 0)
        return np.stack([x, p[:, 1], z], 1)
    base = np.array([*at, .2 + lay_of(np.array(at))])
    m = turned(z=turn) @ (turned(y=88.5) if lying else turned(*w.chance.uniform(-2.5, 2.5, 2)))
    w.bend(mark, lambda p: fold(p) @ m.T + base + ((0, 0, .17) if lying else (0, 0, 0)))


def stairhead(w, at):
    """The way down to the trains: low walls with rails on three sides, a sign between two lamps, and sand up to the third step."""
    x0, x1, y0, y1, top = at[0] - 3.5, at[0] + 3.5, at[1] - 1.55, at[1] + 1.55, .21
    for y in (y0 - .16, y1 + .16):
        block(w, ((x0 + x1) / 2, y, .15), (3.6, .16, .75), 'stone', tone=.95)
        block(w, ((x0 + x1) / 2, y, .94), (3.7, .22, .07), 'stone_pale')
    block(w, (x1 + .1, at[1], .15), (.16, 1.7, .75), 'stone')
    block(w, (x1 + .1, at[1], .94), (.22, 1.9, .07), 'stone_pale')
    for i in range(5):                                                        # the steps go down along +X
        block(w, (x0 + .25 + i * .42, at[1], top - .07 * i - .3), (.22, 1.55, .3), 'stone', tone=.9)
    w.put([(x0 + .5, y0, .04), (x0 + 3.2, y0, .30), (x1, y0, .78), (x1, y1, .60), (x0 + 3.0, y1, .16), (x0 + .9, y1, .04)], [(0, 1, 4, 5), (1, 2, 3, 4)], 'dirt', 60)
    posts = [(x, y) for y in (y0 - .16, y1 + .16) for x in np.linspace(x0 + .1, x1 - .1, 6)] + [(x1 + .1, y) for y in (at[1] - .8, at[1], at[1] + .8)]
    for x, y in posts:
        lean = w.chance.normal(0, .05, 2)
        bar(w, [(x, y, .95), (x + lean[0], y + lean[1], 1.75)], .035, 'bronze_worn', 4)
    for y in (y0 - .16, y1 + .16):
        for h in (1.35, 1.75):
            if y > at[1] or h < 1.5:
                bar(w, [(x0 + .1, y, h), ((x0 + x1) / 2, y + w.chance.normal(0, .06), h - .03), (x1 + .1, y, h)], .035, 'bronze_worn', 4)
            else:                                                             # this rail has sprung loose
                bar(w, [(x1 + .1, y, h), (x0 + 3.4, y, h), (x0 + 2.0, y - .4, h + .25), (x0 + .7, y - 1.0, h - .3)], .035, 'bronze_worn', 4)
    for h in (1.35, 1.75):
        bar(w, [(x1 + .1, y0 - .16, h), (x1 + .1, y1 + .16, h)], .035, 'bronze_worn', 4)
    for y in (y0 - .16, y1 + .16):
        block(w, (x0 - .1, y, .6), (.24, .24, 1.25), 'stone_pale')
        bar(w, [(x0 - .1, y, 1.8), (x0 - .1, y, 3.35)], .06, 'bronze_worn', 6)
        ball = [np.c_[polygon(8, r) + (x0 - .1, y), np.full(8, z)] for r, z in ((.08, 3.3), (.22, 3.42), (.25, 3.58), (.16, 3.76), (.03, 3.82))]
        loft(w, ball, 'glass_dark' if y < at[1] else 'bronze_worn', crease=50)
    block(w, (x0 - .1, at[1], 2.85), (.06, 1.62, .3), 'paint_green', turned(-3, 0, 0))
    for h in (-.32, .32):
        block(w, (x0 - .1, at[1], 2.85 + h), (.09, 1.7, .04), 'bronze_worn', turned(-3, 0, 0))


def hydrant(w, at, broken):
    z = .2 + lay_of(np.array(at))
    ring = lambda r, h: np.c_[polygon(10, r) + at, np.full(10, z + h)]
    if broken:
        loft(w, [ring(r, h) for r, h in ((.2, -.2), (.2, .06), (.13, .08), (.13, .3), (.09, .34), (.09, .1))], 'rust', crease=30)
        m = turned(84, 0, 40)
        lying = [np.c_[polygon(10, r), np.full(10, h)] @ m.T + (at[0] + .8, at[1] + .4, z + .16) for r, h in ((.13, 0), (.13, .38), (.18, .4), (.18, .46), (.12, .6), (.04, .66))]
        loft(w, lying, 'rust', crease=30)
        return
    loft(w, [ring(r, h) for r, h in ((.2, -.2), (.2, .06), (.13, .08), (.13, .62), (.18, .64), (.18, .7), (.14, .8), (.05, .87), (.05, .93))], 'rust', crease=30)
    for q, long in ((0, .26), (math.pi, .26), (-math.pi / 2, .3)):
        way = np.array([math.cos(q), math.sin(q), 0])
        bar(w, [np.array([*at, z + .5]), np.array([*at, z + .5]) + way * long], .07, 'rust', 6, True)


def street_sign(w, at, turn, lean, way):
    """Two name boards crosswise on a post, and a round plate below. The post has been hit."""
    mark = w.mark()
    bar(w, [(0, 0, -.3), (0, 0, 1.2), (.05, .02, 2.2), (.1, 0, 3.2)], .04, 'steel_dark', 6)
    for z, q in ((3.08, 0), (2.88, 88 + way * .3)):
        block(w, (.1, 0, z), (.62, .015, .09), 'paint_green', turned(0, w.chance.uniform(-6, 6), q))
    disc = [np.stack([.31 * np.cos(np.linspace(0, 2 * math.pi, 14, False)), np.full(14, d), 2.3 + .31 * np.sin(np.linspace(0, 2 * math.pi, 14, False))], 1) for d in (-.06, -.04)]
    loft(w, disc, 'tin')
    m = turned(z=turn)
    base = np.array([*at, .2 + lay_of(np.array(at))])

    def struck(p):
        up = np.clip(p[:, 2] - .7, 0, 9)[:, None]
        return (p + up * np.array([math.sin(math.radians(lean[0])), math.sin(math.radians(lean[1])), 0]) * (.6 + .2 * up)) @ m.T + base
    w.bend(mark, struck)


def bench(w, at, turn):
    m, base = turned(z=turn), np.array([*at, .21 + lay_of(np.array(at))])
    for x in (-.8, .8):
        for a, b in (((x, -.2, 0), (x, -.2, .42)), ((x, .25, 0), (x, .32, .85)), ((x, -.24, .42), (x, .28, .42))):
            bar(w, [m @ np.array(a) + base, m @ np.array(b) + base], .035, 'rust_dark', 4)
    for y, z in ((-.16, .45), (.0, .45), (.16, .45), (.27, .62), (.31, .8)):
        if w.chance.random() < .82:
            slope = turned(75 if z > .5 else 0)
            block(w, m @ np.array([w.chance.normal(0, .04), y, z]) + base, (.95, .065, .018), 'wood', m @ slope @ turned(0, w.chance.normal(0, 1.5), 0), .85)


def litter_bin(w, at, turn):
    base = np.array([*at, .21 + lay_of(np.array(at))])
    m = turned(84, 0, turn) if turn > 30 else turned(3, 2, turn)
    rings = [np.c_[polygon(10, r), np.full(10, h)] @ m.T + base + ((0, 0, .3) if turn > 30 else (0, 0, 0)) for r, h in ((.26, 0), (.31, .8), (.33, .82), (.27, .82), (.23, .1))]
    loft(w, rings, 'paint_green', True, True, crease=35)


def sand(w, kerb):
    """The desert takes the street back: tongues of sand run in over road and pavement from both ends, a low bank covers the rest of the outline."""
    xs, ys = np.linspace(-49, 49, 99), np.linspace(-22, 22, 45)
    grid = np.array([[(x, y) for y in ys] for x in xs]) + w.chance.uniform(-.28, .28, (99, 45, 2))
    flat = np.concatenate([grid, np.zeros((99, 45, 1))], 2)
    left, x, y = road_edge(grid), np.abs(grid[..., 0]), np.abs(grid[..., 1])
    street = lay_of(grid) + np.where(y > kerb, .21, .05)
    reach = 29 + 22 * noise3(flat * (.45, 1, 1) + 130, 6.5) + 5 * noise3(flat + 60, 3.)          # long tongues, drawn out by the wind
    tongue = 1.05 * np.clip((x - reach) / 13, 0, 1) ** .85 * (1 + .5 * noise3(flat + 90, 3.4))
    kerbs = .30 * np.exp(-((y - kerb + .6) / .9) ** 2) * np.clip(noise3(flat * (.6, 1, 1) + 12, 6.) * 2.6, 0, 1)
    bank = .62 * np.clip((4.2 - left) / 3.6, 0, 1) ** 1.3 * np.clip(.75 + 1.5 * noise3(flat + 33, 4.), .15, 1.6)
    high = np.maximum(street, 0) + np.maximum(tongue, np.maximum(kerbs, bank)) - .07
    past = np.clip((.6 - left) / 4.4, 0, 1)
    past = past * past * (3 - 2 * past)                                       # beyond the outline it runs out under the land
    z = high * (1 - past) - past
    show = (z > street - .05) & (left > -4.2)
    z = np.where(show, z, np.minimum(z, street - .15))
    m = len(ys)
    faces = [(i * m + j, (i + 1) * m + j, (i + 1) * m + j + 1, i * m + j + 1) for i in range(98) for j in range(m - 1) if show[i:i + 2, j:j + 2].any()]
    w.put(np.concatenate([grid, z[..., None]], 2).reshape(-1, 3), faces, 'dirt', 70)


# ---------------------------------------------------------------------------------------------------------------------
# What is left of a row of small houses with shops.
# ---------------------------------------------------------------------------------------------------------------------

def ruin_low_block(w):
    houses = [  # from, to, storeys once, how high it still stands at the front, its wall, its bays
        (-23., -14.2, 4, 13.6, 'stone', 3), (-14.2, -6.4, 3, 8.2, 'brick', 3), (-6.4, 4.2, 4, 10.6, 'stone_pale', 4), (4.2, 12.4, 3, 5.6, 'brick', 3), (12.4, 23., 4, 14.6, 'stone', 4)]
    deep = 14.5
    dents = wounds([((-9, 0, 11), (4, 5, 4)), ((1.5, -1, 11.5), (4.5, 6, 3.6)), ((8, 6, 9), (6, 9, 5.2)), ((22, 14, 12), (7, 8, 8)), ((-21, 14, 13), (6, 6, 6)), ((-8, 14, 8), (7, 7, 6)), ((3, 15, 8), (8, 6, 5))], 1., 3.)
    for n, (x0, x1, count, stands, wall, bays) in enumerate(houses):
        levels = np.r_[.0, 4.3, 4.3 + 3.5 * np.arange(1, count)]
        seed = w.chance.uniform(0, 90, 3)
        middle, half = np.array([(x0 + x1) / 2, .35 + deep / 2]), np.array([(x1 - x0) / 2, deep / 2])

        def field(p, stands=stands, seed=seed):
            p = np.asarray(p, float)
            top = stands - .34 * np.maximum(p[..., 1] - 2, 0) + 2.2 * noise3((p + seed) * (1, 1, .2), 3.4)
            return np.minimum(dents(p), top - p[..., 2])
        side, rear = Side(middle, 0), Side(middle, 2)
        lines = np.linspace(-half[0] + .55, half[0] - .55, bays + 1)
        front(w, side, lines, half[1], levels[1:], field, shifted(field, .6), wall=wall, crown=.9, thick=.36, proud=.16, raised=.07 if n % 2 else .12, tall=.9)
        front(w, rear, lines, half[1], levels, field, shifted(field, .6), wall='brick', crown=0, thick=.4, proud=.05, raised=0, tall=1.1)
        for s, z in enumerate(levels[1:], 1):
            here = shifted(field, w.chance.uniform(-2.2, -.4))
            grid_x, grid_y = np.linspace(x0 + .15, x1 - .15, 4), np.linspace(.6, deep + .1, 6)
            plate(w, (0, 0, z), (1, 0, 0), (0, 1, 0), grid_x, grid_y, .26, 'stone', here, (1, 1, 0, 0), .5, .8, .5, tone=.85)
            if s == 1:
                partitions(w, middle, half, (.8, .8), .25, z - .26, shifted(field, -.5), 2)
        if n != 1:
            shop_front(w, x0, x1, .35, levels[1], n, field, wall)
        else:
            house_door(w, x0, x1, levels[1], field, wall)
        w.put([(x0, .4, .22), (x1, .4, .22), (x1, deep + .3, .22), (x0, deep + .3, .22)], [(0, 1, 2, 3)], 'stone', tone=.7)
        ledge(w, side, -half[0] + .05, half[0] - .05, half[1] + .1, levels[1] + .02, field, .38, .42, step=2.7)
        if stands > 12:
            ledge(w, side, -half[0] + .05, half[0] - .05, half[1] + .1, levels[-1] + .1, field, .6, .5, step=2.7)
    # The walls between the houses, broken down in steps, with the holes of beams and the ghosts of flues.
    tops = [12.4, 12.8, 11.4, 8.2, 13.8, 14.2]
    w.burnt = [b for b in w.burnt if b[0][2] < 10.5]                          # above the third floor there is nothing left to blacken
    paints = ('stone_pale', 'olive', 'paint_tan', 'stone', 'stone_pale')
    for wall_, (x, top) in enumerate(zip([-23., -14.2, -6.4, 4.2, 12.4, 23.], tops)):
        seed = w.chance.uniform(0, 90, 3)

        def party(p, top=top, seed=seed):
            p = np.asarray(p, float)
            course = np.floor((p[..., 1] + 1.5 * noise3(p * (1, 1, 0) + seed, 4.)) / 1.9)
            return np.minimum(top - .42 * course * 1.9 * .8 - p[..., 2] + 1.3 * noise3(p + seed, 2.8), 60)
        plate(w, (x + .2, 0, 0), (0, 1., 0), UP, np.linspace(.35, deep + .35, 9), [0, 2.2, 4.3, 6., 7.8, 9.6, 11.3, 13., 14.8], .4, 'brick', party, (1, 1, 1, 1), .45, .25, tone=.95)
        for z in (4.1, 7.6, 11.1):
            for y in np.arange(1.6, deep, 1.25):
                if w.chance.random() < .5 and party(np.array([x, y, z])) > .7:
                    for s in (-1, 1):
                        if abs(x + s * .3) < 23.1:
                            out = w.chance.uniform(.1, .9)
                            block(w, (x + s * (.2 + out / 2), y, z), (out / 2, .09, .13), 'wood', None, .7, .15)
        # What the rooms leave behind: plaster in the colour of each floor, and the line where the next floor lay.
        for s, inside in ((-1, wall_ > 0), (1, wall_ < 5)):
            if not inside:
                continue
            for storey, (z0, z1) in enumerate(((.3, 3.95), (4.4, 7.45), (7.95, 10.95), (11.45, 14.2))):
                for y0, y1 in ((.9, 5.1), (5.3, 8.4), (10.0, 14.2)):
                    if w.chance.random() < .16:
                        continue
                    bits, worn = w.chance.uniform(0, 90, 3), w.chance.uniform(-.5, 1.0)
                    coat = lambda p, bits=bits, worn=worn: np.minimum(party(p) - .35, worn + .5 + 2.6 * noise3(np.asarray(p, float) + bits, 2.1))
                    plate(w, (x + (.255 if s > 0 else -.195), 0, 0), (0, 1., 0), UP, np.linspace(y0, y1, 4), np.linspace(z0, z1, 4), .06, paints[(wall_ + (s > 0) + storey * 2) % 5], coat, (1, 1, 1, 1), .3, 0, tone=.85)
        if wall_ in (0, 5):                                                   # the free ends: windows bricked up long ago, iron plates that tie the floors
            out = x + (.2 if wall_ else -.2)
            for y, z in ((3.4, 6.0), (6.2, 6.0), (12.4, 6.0), (3.4, 9.5), (12.0, 2.3)):
                if party(np.array([x, y, z + 1.4])) > .5:
                    block(w, (out, y, z), (.05, .5, .85), 'stone_dark', None, .9)
                    block(w, (out, y, z + 1.0), (.10, .72, .14), 'stone')
                    block(w, (out, y, z - .95), (.14, .66, .09), 'stone')
            for y in np.arange(1.4, 14, 2.1):
                for z in (4.15, 7.65, 11.15):
                    if party(np.array([x, y, z])) > .6:
                        disc = [np.c_[np.full(8, out + (.07 if wall_ else -.07) * k), polygon(8, .2) + (y, z)] for k in (0, 1)]
                        loft(w, disc if wall_ else [q[::-1] for q in disc], 'rust_dark')
        flue = party(np.array([x, 9.2, 6.]))
        if flue > 0:
            mast(w, np.array([(-.42, -.6), (.42, -.6), (.42, .6), (-.42, .6)]) + (x, 9.2), [0, 3., 6., 8.5, 10.8], 'brick', party, 0, top=True)
    free_stair(w, np.array([8.4, 9.6]))
    for foot, long, wide, slope, turn in (((-9.6, 6.0, .3), 6, 5.4, 34, 8), ((1.8, 9.4, .4), 6.4, 5, 40, -174), ((17.6, 10.4, .3), 6, 5.5, 31, 172), ((8.4, 3.2, .2), 5.4, 3.8, 18, 4), ((-18.6, 11.2, .3), 5.4, 4.4, 38, 176)):
        fallen_floor(w, foot, long, wide, slope, turn, thick=.24)
    # An iron bed and a bath on the floors that are left, a stove below.
    for (x, y, z), what in (((-18.5, 3.2, 4.3), 'bed'), ((19.6, 3.4, 7.8), 'bath'), ((16.2, 3.0, 4.3), 'bed'), ((-1.4, 2.8, 4.3), 'bath')):
        furniture(w, np.array([x, y, z]), what)
    clear = lambda x, y: y > 13.6 or y < -.3 and not (-14 < x < -6.6 and y > -2.4) or abs(x) > 23.4 or w.chance.random() < .3 and y > 5
    rubble(w, [((-17, 17.2), 5.2, 2.4), ((-7.5, 17.4), 5.6, 3.2), ((3, 17.8), 5.4, 2.6), ((12, 17.2), 5.2, 3.0), ((21, 17), 4.6, 2.0), ((7.6, -1.2), 3.4, 1.3), ((-3.6, -1.0), 2.4, .7), ((24.6, 9), 3.0, 1.2), ((-24.6, 6), 2.8, 1.0), ((8.6, 6.8), 4.0, 1.4), ((19.5, -.9), 2.2, .6)], 100, clear, 1.)
    big_pieces(w, [('parapet', (4.6, -3.6), 12, 5.2), ('wall', (-3.8, 20.6), 186, 2), ('beam', (10.8, -2.2), 24, 5.5), ('beam', (-15.5, 20.0), 8, 6.5), ('parapet', (14.8, 20.4), 170, 4.6)])
    return [((-10, 3, 6), 2.4), ((18, 9, 6), 3.), ((-1, 4, 5), 2.4)]


def shop_front(w, x0, x1, y, high, n, field, wall):
    """A shop: piers, a low wall, a wide window that is only a frame, a door set back, a board for a name nobody can read, an awning's bones."""
    wide = x1 - x0
    for x in (x0 + .5, x1 - .5):
        block(w, (x, y + .2, high / 2 - .3), (.42, .32, high / 2 + .1), wall, None, .9)
        block(w, (x, y + .1, .3), (.52, .46, .55), 'stone_dark')
    head = high - .95
    slip = w.chance.uniform(-1, 1) * (5 if n == 3 else 1.2)
    block(w, ((x0 + x1) / 2, y - .02, head + .28), (wide / 2 - .9, .14, .36), ('paint_green', 'wood', 'wood', 'tin', 'wood')[n], turned(0, slip, 0), .9)
    block(w, ((x0 + x1) / 2, y + .3, head + .34), (wide / 2 - .6, .16, .62), 'stone', None, .8)
    door = (x0 + x1) / 2 + (-1.6 if n % 2 else 1.4)
    a, b = x0 + .95, x1 - .95
    for u0, u1 in ((a, door - .75), (door + .75, b)):
        block(w, ((u0 + u1) / 2, y + .12, .32), ((u1 - u0) / 2, .16, .42), 'stone_dark' if n % 2 else 'stone', None, .9)
        lines = np.linspace(u0, u1, max(2, round((u1 - u0) / 1.5) + 1))
        for u in lines:
            give = w.chance.normal(0, .16) if w.chance.random() < .35 else 0
            bar(w, [(u, y + .1, .7), (u + give, y + .1 - abs(give), 1.9), (u, y + .1, head)], .045, 'bronze_worn', 4)
        for z in (.76, 2.65):
            bar(w, [(u0, y + .1, z), (u1, y + .1, z)], .04, 'bronze_worn', 4)
        for c, d in zip(lines[:-1], lines[1:]):
            if w.chance.random() < .55:
                p = [(c, y + .1, .78), (c + (d - c) * w.chance.uniform(.4, 1), y + .1, .78), (c + (d - c) * .3, y + .1, 1.2), (c, y + .1, w.chance.uniform(1.3, 2.6))]
                w.put(p, [(0, 1, 2, 3)], 'glass_dark')
            if w.chance.random() < .3:
                w.put([(c, y + .1, 2.7), (d, y + .1, 2.7), (d, y + .1, head), (c, y + .1, head)], [(0, 1, 2, 3)], 'glass_dark')
    for s in (-1, 1):                                                         # the door stands a step back between slanting panes
        block(w, (door + s * .62, y + 1.1, head / 2 + .1), (.06, .09, head / 2 - .1), 'bronze_worn')
        bar(w, [(door + s * .75, y + .1, .7), (door + s * .62, y + 1.05, .7)], .04, 'bronze_worn', 4)
        bar(w, [(door + s * .75, y + .1, 2.65), (door + s * .62, y + 1.05, 2.65)], .04, 'bronze_worn', 4)
    if n != 3:
        turn = turned(z=(-62, 0, 78, 0, -24)[n])
        c = np.array([door - .56, y + 1.1, 1.35]) + turn @ np.array([.55, 0, 0])
        for x in (-.47, .47):
            block(w, c + turn @ np.array([x, 0, 0]), (.08, .03, 1.1), 'wood', turn)
        for z, h in ((-.75, .34), (.98, .1), (.05, .06)):
            block(w, c + turn @ np.array([0, 0, z]), (.42, .025, h), 'wood', turn)
    if n in (0, 4):                                                           # an awning without its cloth
        for x in np.linspace(a + .2, b - .2, 5):
            sag = w.chance.uniform(0, .6) + (1.1 if n == 4 and x > door else 0)
            bar(w, [(x, y - .1, head + .5), (x, y - 1.0, head + .1 - sag * .4), (x, y - 1.7, head - .5 - sag)], .03, 'rust', 3)
        bar(w, [(a + .2, y - 1.7, head - .6), ((a + b) / 2, y - 1.72, head - 1.0), (b - .2, y - 1.7, head - (1.9 if n == 4 else .8))], .035, 'rust', 4)
    # Behind the window: a counter and bare shelves.
    if n != 3:
        block(w, ((x0 + x1) / 2 + .4, y + 5.2, .75), (wide * .28, .35, .54), 'wood', turned(0, 0, w.chance.uniform(-7, 7)), .8)
        for z in (.9, 1.7, 2.5):
            if w.chance.random() < .8:
                block(w, (x0 + .66, y + 4.2, z), (.2, 1.9, .03), 'wood', turned(w.chance.uniform(-6, 6)), .8)
        for d in (2.4, 4.2, 6.):
            block(w, (x0 + .66, y + d, 1.55), (.2, .03, 1.35), 'wood', None, .8)


def house_door(w, x0, x1, high, field, wall):
    """The one house without a shop: a door over three steps, and two windows beside it."""
    a = np.linspace(x0 + .55, x1 - .55, 4)
    side = Side(((x0 + x1) / 2, 7.6), 0)
    lines = a - (x0 + x1) / 2
    front(w, side, lines, 7.25, [.0, high], lambda p: np.full(np.asarray(p).shape[:-1], 60.), WHOLE, wall=wall, crown=0, thick=.36, proud=.16, tall=1.4, skip=lambda p, q, s: abs(p + q) < .3)
    doorway(w, .5, .62, 2.9, .55, (52,), 2.0, frames=((.42, .34), (.2, .2)), x=(x0 + x1) / 2)
    block(w, ((x0 + x1) / 2, .62, 3.75), (1.2, .2, .5), wall, None, .85)
    for i in range(3):
        block(w, ((x0 + x1) / 2, .0 - .32 * (2 - i), .02 + .17 * i), (1.1, .3, .17), 'stone')


def free_stair(w, at):
    """A stair of three flights that stands though its house is gone: posts, treads, half a banister."""
    x, y = at
    z = .22
    for flight in range(3):
        s = 1 if flight % 2 == 0 else -1
        row = y + (.62 if flight % 2 else -.62)
        start, rise, count = x - s * 1.5, 1.95, 9
        for i in range(count):
            if flight == 2 and i > 5:
                break
            if w.chance.random() < .94:
                block(w, (start + s * (i + .5) * 3. / count, row, z + (i + 1) * rise / count - .04), (.18, .55, .035), 'wood', turned(0, 0, w.chance.normal(0, 1.5)), .85)
        long = 3. if flight < 2 else 1.9
        for d in (-.55, .55):
            a, b = np.array([start, row + d, z - .02]), np.array([start + s * long, row + d, z + rise * long / 3. - .02])
            p = np.array([a, b, b + (0, 0, -.26), a + (0, 0, -.26)])
            w.put(np.r_[p - (0, .03, 0), p + (0, .03, 0)], [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (1, 2, 6, 5), (3, 0, 4, 7)] if s > 0 else [(1, 2, 3, 0), (7, 6, 5, 4), (4, 5, 1, 0), (6, 7, 3, 2), (5, 6, 2, 1), (7, 4, 0, 3)], 'wood', 10, .8)
        outer = row + (.55 if flight % 2 else -.55)
        for i in range(0, count, 2):
            if w.chance.random() < .75 and i * 3. / count < long:
                q = start + s * (i + .5) * 3. / count
                h = z + (i + 1) * rise / count
                bar(w, [(q, outer, h), (q + w.chance.normal(0, .04), outer, h + .85)], .025, 'wood', 4)
        if flight != 1:
            bar(w, [(start, outer, z + .95), (start + s * long * .95, outer, z + rise * long / 3. + .9)], .04, 'wood', 4)
        z += rise
        if flight < 2:
            block(w, (start + s * 3.55, y, z - .05), (.55, 1.2, .06), 'wood', None, .85)
            for d in (-1.1, 1.1):
                bar(w, [(start + s * 4.0, y + d, 0), (start + s * 4.0, y + d, z + .9)], .07, 'wood', 4)
                bar(w, [(start + s * 3.1, y + d, 0), (start + s * 3.1, y + d, z)], .07, 'wood', 4)


def furniture(w, at, what):
    m = turned(0, 0, w.chance.uniform(-20, 20))
    if what == 'bed':
        for x, high in ((-.95, 1.05), (.95, .7)):
            for y in (-.45, .45):
                bar(w, [m @ np.array([x, y, 0]) + at, m @ np.array([x, y, high]) + at], .025, 'rust_dark', 4)
            for h in (.35, high):
                bar(w, [m @ np.array([x, -.45, h]) + at, m @ np.array([x, .45, h]) + at], .025, 'rust_dark', 4)
        for y in (-.45, -.15, .15, .45):
            bar(w, [m @ np.array([-.95, y, .35]) + at, m @ np.array([0, y, .27]) + at, m @ np.array([.95, y, .35]) + at], .018, 'rust')
        return
    oval = lambda a, b, z: np.c_[polygon(14, 1.) * (a, b), np.full(14, z)] @ m.T + at
    loft(w, [oval(.5, .2, .12), oval(.72, .32, .3), oval(.82, .38, .6), oval(.86, .42, .62), oval(.78, .34, .6), oval(.6, .24, .25)], 'stone_pale', crease=45)
    for x in (-.45, .45):
        for y in (-.2, .2):
            bar(w, [m @ np.array([x, y, 0]) + at, m @ np.array([x, y, .2]) + at], .035, 'rust_dark', 4)


# ---------------------------------------------------------------------------------------------------------------------

HEIGHTS = {'ruin_tower_art_deco': (28, 28, 120), 'ruin_tower_glass': (26, 34, 95), 'ruin_tower_fallen': (90, 16, 24), 'ruin_tower_frame': (24, 24, 86), 'ruin_bank': (40, 22, 32), 'ruin_tower_pyramid': (30, 30, 140), 'ruin_street': (90, 34, 9), 'ruin_low_block': (46, 18, 15)}


def views(name):
    wide, deep, high = HEIGHTS[name]
    m, away = deep / 2, high * 1.55
    if name == 'ruin_tower_fallen':
        return {'front': ((0, m, 6), (0, -112, 14), 42, (1600, 700), -34), 'three': ((0, m, 6), (66, -78, 34), 40, (1500, 900), -34), 'back': ((0, m, 6), (-58, 92, 36), 40, (1500, 900), 215),
                'above': ((0, m, 0), (10, -62, 112), 42, (1500, 900), -34), 'foot': ((-24, 8, 4.0), (-20, -13, 1.7), 20, (1500, 1000), -34), 'camp': ((-28, 8, 3.2), (-13.5, 4.5, 1.7), 18, (1400, 1000), -34),
                'foot_side': ((-36.5, 2, 6), (-43, -16, 1.7), 22, (1200, 1000), -34), 'wound': ((22, 8, 6), (24, -28, 11), 32, (1400, 900), -34), 'far': ((0, m, 10), (270, -420, 60), 85, (1300, 700), -34)}
    if name == 'ruin_street':
        return {'front': ((0, 0, 0), (0, -74, 26), 40, (1700, 700), -34), 'three': ((0, 0, 0), (52, -48, 34), 40, (1500, 900), -34), 'above': ((0, 0, 0), (2, -30, 96), 42, (1600, 900), -34),
                'foot': ((9, -2, .6), (-1, -7.5, 1.8), 22, (1500, 900), -34), 'wound': ((9.5, -2.2, .5), (16, -9, 4.4), 28, (1300, 900), -34), 'lamp': ((23, -4, .5), (17, -12, 3.2), 28, (1300, 900), -34), 'camp': ((-19.5, 11, 1.2), (-27.5, 5, 2.0), 26, (1300, 900), -34),
                'foot_side': ((-10, 0, 1.5), (38, 1.5, 1.9), 26, (1500, 800), -34), 'far': ((0, 0, 0), (130, -200, 60), 60, (1300, 700), -34)}
    if name == 'ruin_low_block':
        return {'front': ((0, m, 5), (0, -46, 7), 38, (1700, 800), -34), 'three': ((0, m, 4), (38, -34, 20), 38, (1500, 900), -34), 'back': ((0, m, 4), (-32, 48, 19), 38, (1500, 900), 215),
                'above': ((0, m, 2), (14, -26, 46), 38, (1500, 1000), -34), 'foot': ((-12, 3, 3.6), (-7, -9, 1.7), 20, (1500, 1000), -34), 'foot_side': ((17, 3, 4.2), (10, -10, 1.7), 20, (1400, 1000), -34),
                'wound': ((8, 9, 3), (8, -7.5, 4.2), 24, (1300, 1000), -34), 'far': ((0, m, 4), (130, -200, 60), 70, (1300, 700), -34)}
    if name == 'ruin_bank':
        return {'front': ((2, m, 14), (2, -78, 12), 42, (1500, 950), -34), 'three': ((3, m, 12), (52, -48, 26), 38, (1500, 1000), -34), 'back': ((0, m, 13), (-48, 66, 24), 40, (1500, 1000), 215),
                'above': ((3, m, 8), (30, -44, 74), 42, (1400, 1000), -34), 'foot': ((0, 6, 8.0), (-7, -14, 1.7), 20, (1400, 1000), -34), 'camp': ((1.2, 17, 3.6), (.2, 9.0, 3.1), 18, (1400, 1000), -34),
                'foot_side': ((14, 6, 8), (27, -17, 1.7), 22, (1300, 1000), -34), 'wound': ((9, 11, 13), (44, -10, 17), 40, (1200, 1000), -34), 'far': ((0, m, 14), (270, -420, 60), 110, (1300, 800), -34)}
    return {
        'front': ((0, m, high * .48), (0, -away, high * .22), 50, (850, 1200), -34),
        'three': ((0, m, high * .47), (away * .72, -away * .70, high * .42), 50, (850, 1200), -34),
        'back': ((0, m, high * .47), (-away * .62, away * .85, high * .40), 50, (850, 1200), 215),
        'above': ((0, m, high * .52), (away * .55, -away * .50, high * 1.45), 50, (1000, 1100), -34),
        'foot': ((0, 0, 6.5), (-7.5, -15, 1.7), 24, (1400, 1000), -34),
        'foot_side': ((wide * .5, 2, 8), (wide * .5 + 13, -13, 1.7), 22, (1300, 1100), -34),
        'wound': ((wide * .3, 6, high * .4), (wide * 1.7, -wide * 1.3, high * .46), 60, (1100, 1100), -34),
        'far': ((0, m, high * .5), (270, -420, 60), 85, (1300, 900), -34)}


def dry_place(name):
    """Tells how high and how dry the room under the first broken part is."""
    mesh = bpy.data.objects[name].data
    tree = BVHTree.FromPolygons([v.co[:] for v in mesh.vertices], [p.vertices[:] for p in mesh.polygons])
    free = [tree.ray_cast((x, y, .02), (0, 0, 1))[3] for x in np.linspace(-26.6, -18.6, 33) for y in np.linspace(2., 14., 25)]
    print('CLEAR 8 m wide, 12 m deep: lowest', round(min(h or 99 for h in free), 2), 'm; open to the sky', sum(h is None for h in free), 'of', len(free))


def main():
    name = ARGUMENTS[0]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    w = Works(sum(map(ord, name)))
    fires = globals()[name](w)
    print('PLANNED', w.triangles(), flush=True)
    assemble(w, name, fires)
    if name == 'ruin_tower_fallen':
        dry_place(name)
    if 'final' in ARGUMENTS:                                                  # a draft is only looked at
        export(name)
    if 'renders' in ARGUMENTS:
        asked = ARGUMENTS[ARGUMENTS.index('renders') + 1:]
        pictures(name, views(name), asked[0].split(',') if asked else None)


if __name__ == '__main__':
    main()
