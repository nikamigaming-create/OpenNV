"""The tanks for fuel and water of Fallout Tactics."""
import math

from mathutils import Vector

from landmarks import around
from scenery import model
from sections import loft, ragged
from shapes import turned

PIPE = 'copper_worn'


def drum_lying(s, start, end, radius, stuff, stain, dome=.12, belly=0.0):
    """A closed drum along X with rounded ends. Belly is how much wider its middle is."""
    start, end = Vector(start), Vector(end)
    long = end.x - start.x
    outline = [(dome * long * (1 - math.cos(a)), math.sin(a) * .98 + .02) for a in (0, .35, .7, 1.05, 1.3, math.pi / 2)]
    marks = outline + [(long * t, 1 + belly * (1 - (2 * t - 1) ** 2)) for t in (.25, .4, .5, .6, .75)] + [(long - x, share) for x, share in reversed(outline)]
    rings = [[start + Vector((x, math.cos(a) * radius * share, math.sin(a) * radius * share)) for a in around(32)] for x, share in marks]
    loft(s, rings, stuff, stain=stain)
    return rings


def hoop(s, x, middle, radius, stuff, thick=.1):
    s.rod([Vector((x, middle.y + math.cos(a) * radius, middle.z + math.sin(a) * radius)) for a in around(28) + [math.tau]], thick, stuff, 5)


def lid(s, spot, radius, high, stuff):
    s.drum(spot, [(0, radius * .9), (high * .35, radius * .9), (high * .4, radius), (high * .8, radius), (high, radius * .9)], stuff, 24)


@model(('storage_tank', True), ('storage_tank_drums', False))
def storage_tank(s, cabinets):
    """A great fuel tank that lies in a walled concrete pit, with its pump beside it: 43, 17 and 15."""
    wall, cream = 'concrete_grey', 'tank_cream'
    for x, y, wide, deep in ((24.4, .9, 37.2, 1.1), (24.4, 16.1, 37.2, 1.1), (6.3, 8.5, 1.1, 14.2), (42.5, 8.5, 1.1, 14.2)):
        s.box((x, y, 2.4), (wide, deep, 4.8), wall)
        s.box((x, y, 4.86), (wide + .1, deep + .16, .2), 'concrete_cream')
    s.box((24.4, 8.5, .5), (36, 14.4, 1), 'soil')
    middle = Vector((0, 8.5, 7.1))
    peeled, rusty = ragged(1.5, .16, 3), ragged(1.7, .16, 8)
    # The paint came off where the rain falls on it.
    drum_lying(s, (7.6, *middle.yz), (41.4, *middle.yz), 6.3, cream, ('tank_primer', lambda p: peeled(p) + (p.z - 11) * .09), .05)
    rings = [[Vector((x, middle.y + math.cos(a) * 6.36, middle.z + math.sin(a) * 6.36)) for a in around(32)] for x in (9.6, 15, 20, 25, 30, 35, 39.4)]
    loft(s, rings, 'rust_bright', caps=False, gone=lambda p: -rusty(p) - (p.z - 10) * .05)
    for x in (14, 20.6, 27.2, 33.8):
        hoop(s, x, middle, 6.32, cream, .07)
    for x in (13, 24.5, 36):
        s.box((x, 8.5, 1.4), (1.6, 9, 2.2), wall)
    lid(s, (12, 8.5, 12.9), 2.9, 1.7, cream)
    for y in (8.1, 8.9):
        s.rod([(11, y, 14.4), (11, y, 15), (10.4, y, 15.4), (5.4, y, 15.4), (4.9, y, 14.9), (4.9, y, 6), (4.4, y, 5.6), (2.6, y, 5.6)], .24, PIPE, 8)
    s.box((2.4, 8.5, .15), (4.4, 15.6, .3), wall)
    for y, wide, high in ((5, 6.6, 7.2), (12.6, 5.4, 7.6)) if cabinets else ((5, 6.6, 7.6),):
        s.box((2.3, y, high / 2 + .3), (3.4, wide, high), 'stone_tan')
        s.box((2.3, y, high + .3), (3.7, wide + .3, .3), 'stone_tan')
        for side in (-1, 1):
            s.box((.56, y + side * wide / 4, high / 2 + .2), (.12, wide / 2 - .5, high - 1.6), 'steel_rusty')
            s.box((.46, y + side * .4, high / 2), (.1, .16, .9), 'steel_dark')
    if not cabinets:
        for x, y, stuff in ((2.8, 11.4, 'tank_primer'), (1.6, 14.2, 'rust')):
            s.drum((x, y, .3), [(0, 1.25), (.1, 1.3), (1.4, 1.3), (1.5, 1.38), (1.6, 1.3), (2.9, 1.3), (3, 1.38), (3.1, 1.3), (4.4, 1.3), (4.5, 1.36), (4.4, 1.2)], stuff, 20)
    s.foot = (21.5, 8.5)


@model()
def fuel_tank_shot(s):
    """A rusty fuel tank full of bullet holes, whose pipes also carry it: 15, 7 and 8."""
    middle = Vector((0, 3.5, 4.3))
    drum_lying(s, (.6, *middle.yz), (14.4, *middle.yz), 2.75, 'rust', ('silver_worn', ragged(1.5, .1, 6)), .09)
    for x in (3, 7.2, 8.6, 12.4):
        hoop(s, x, middle, 2.8, 'rust_dark', .09)
    for at in range(8):
        hoop(s, 7.3 + at * .17, middle, 2.77, 'silver_worn', .05)
    for x in (3.4, 11.8):
        lid(s, (x, 3.5, 6.8), 1.15, .8, 'rust')
    # Bent pipes run over its ends and down to the ground.
    for x, reach in ((1.3, 3.1), (2.2, 3.2), (13, 3.2), (13.7, 3)):
        for side in (-1, 1):
            s.rod([(x + (3.4 - x if x < 7 else 11.8 - x) * .5, 3.5 + side * .3, 7.4), (x, 3.5 + side * 1.2, 7.7), (x, 3.5 + side * 2.4, 6.9), (x, 3.5 + side * reach, 5), (x, 3.5 + side * reach, .1)], .14, PIPE, 7)
            s.drum((x, 3.5 + side * reach, 0), [(0, .26), (.35, .26)], 'steel_rusty', 8)
    for x in (6, 9.4):
        for side in (-1, 1):
            s.rod([(x, 3.5 + side * 2.5, 5.6), (x, 3.5 + side * 3.1, 5), (x, 3.5 + side * 3.1, .1)], .12, PIPE, 6)
    for at in range(46):
        a, x = s.chance.uniform(0, math.pi * 1.2) - .3, s.chance.uniform(2, 13)
        out = Vector((0, math.cos(a), math.sin(a)))
        spot, side, size = Vector((x, *middle.yz)) + out * 2.8, Vector((0, -out.z, out.y)), s.chance.uniform(.08, .17)
        s.face([s.add([spot + Vector((1, 0, 0)) * math.cos(b) * size + side * math.sin(b) * size]) for b in around(7)], 'black')
    s.foot = (7.5, 3.5)


def tap(s, spot, turn):
    """A tap with an upright handle. It points along +X before it is turned."""
    spot = Vector(spot)
    s.rod([spot + turn @ Vector(p) for p in ((0, 0, 0), (.7, 0, 0), (1, 0, -.12), (1.1, 0, -.5))], [.12, .12, .13, .15], 'steel', 8)
    s.box(spot + turn @ Vector((.55, 0, .5)), (.16, .16, .9), 'wood_dark', turn)


@model()
def water_barrel(s):
    """An upright steel barrel on four wooden feet, with a tap: 2, 2 and 4."""
    for x in (.4, 1.6):
        for y in (.4, 1.6):
            s.box((x, y, .35), (.3, .3, .7), 'wood_dark')
    loft(s, [[(1 + math.cos(a) * r, 1 + math.sin(a) * r, z) for a in around(24)] for z, r in ((.6, .92), (.7, .98), (2, .98), (3.6, .98), (3.8, .98), (3.84, .9), (3.76, .88))], 'tin_grey')
    for z in (1.6, 2.7):
        s.drum((1, 1, z), [(-.05, .97), (0, 1.02), (.05, .97)], 'steel_dark', 24)
    s.drum((1.3, 1.2, 3.76), [(0, .16), (.08, .16)], 'steel_dark', 10)
    tap(s, (1.9, 1, 1.3), turned(0))
    s.foot = (1, 1)


@model()
def water_cask(s):
    """A steel cask on its side, on two cradles, with a tap at its flank: 5, 3 and 3."""
    worn = ragged(.9, .1, 4)
    drum_lying(s, (.2, 1.5, 1.9), (4.8, 1.5, 1.9), .98, 'tin_grey', ('rust_bright', lambda p: worn(p) + abs(p.x - 2.5) * .3 - .62), .02, .2)
    for x in (1.4, 3.6):
        hoop(s, x, Vector((0, 1.5, 1.9)), 1.13, 'steel_dark', .05)
        s.box((x, 1.5, .4), (.36, 1.7, .8), 'wood_dark')
    tap(s, (3.4, .5, 1.5), turned(-90))
    s.foot = (2.5, 1.5)
