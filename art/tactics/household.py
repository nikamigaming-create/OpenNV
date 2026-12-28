"""Furniture and wrecks of the towns, the bunkers and the sick bays of Fallout Tactics. Fronts look to -Y."""
import math

from mathutils import Vector

from furniture import oil_drum
from landmarks import around, on_ring
from scenery import bough, model, wheel
from shapes import turned
from town import chair
from wrecks import put, shell


# ---- to keep things in -------------------------------------------------------------------------------------------------

@model(('foot_locker', 'lorry_olive'), ('trunk_wood', 'wood'), ('trunk_steel', 'iron_pale'))
def chest(s, stuff):
    """A chest with a rounded lid, bands and a lock: 4, 2 and 2."""
    s.box((2, 1, .65), (3.9, 1.9, 1.2), stuff)
    s.sheet([[(x, 1 - math.cos(a) * .96, 1.3 + math.sin(a) * .5) for a in [math.pi * t / 8 for t in range(9)]] for x in (3.95, .05)], .06, stuff)
    for x in (.12, 3.88):
        s.box((x, 1, 1.45), (.1, 1.8, .4), stuff)
    for x in (.5, 3.5):
        s.box((x, .98, .7), (.24, 2, 1.3), 'steel_dark')
    s.box((2, .02, 1.15), (.5, .12, .5), 'brass')


@model()
def dumpster_upright(s):
    """The big rubbish box stood on its end, its mouth full of boards and pipes: 12, 6 and 11."""
    s.box((6, 3.4, 4), (11.6, 5, 8), 'rust_bright', None, .93)
    for at in range(6):
        s.box((1.2 + at * 1.92, .82, 4), (.3, .3, 7.6), 'rust_dark')
    for y in (.95, 5.7):
        s.box((6, y, 7.8), (11.4, .4, .7), 'rust')
    for at in range(16):
        turn = turned(s.chance.uniform(-25, 25), 'Y') @ turned(s.chance.uniform(-18, 18), 'X')
        spot = Vector((s.chance.uniform(1.5, 10.5), s.chance.uniform(2, 5), 8.6))
        if at % 3:
            s.box(spot, (.7, .2, s.chance.uniform(2.4, 4.4)), 'wood', turn)
        else:
            s.rod([spot + turn @ Vector((0, 0, -1.4)), spot + turn @ Vector((0, 0, 1.9))], .22, 'rust', 8)


@model()
def litter_bin(s):
    """A round street bin with a domed lid and a flap: 3, 3 and 4."""
    s.drum((1.5, 1.5, 0), [(0, 1.15), (.1, 1.25), (2.9, 1.25), (3, 1.3), (3.2, 1.3), (3.6, 1.05), (3.9, .5), (4, .05)], 'iron_pale', 18)
    s.box((1.5, .3, 3.2), (1.2, .2, .7), 'black')
    for z in (.5, 2.6):
        s.drum((1.5, 1.5, z), [(0, 1.24), (.03, 1.3), (.12, 1.3), (.15, 1.24)], 'rust', 18)


@model()
def silo_bin(s):
    """A riveted tank on four legs: 5, 5 and 17."""
    s.drum((2.5, 2.5, 5), [(0, .5), (1.5, 2.1), (1.6, 2.2), (9, 2.2), (9.1, 2.1), (10.2, 1.3), (10.3, .9), (11.5, .9), (11.6, .5)], 'steel_rusty', 20)
    for z in (6.7, 9.6, 13.6):
        s.drum((2.5, 2.5, z), [(0, 2.2), (.04, 2.32), (.26, 2.32), (.3, 2.2)], 'rust', 20)
    for a in around(4):
        s.rod([on_ring((2.5, 2.5), a + .785, 2.3, 0), on_ring((2.5, 2.5), a + .785, 2.1, 7.4)], .25, 'rust', 7)
        s.box(on_ring((2.5, 2.5), a + .785, 2.3, .15), (1.1, 1.1, .3), 'rust_dark')
        s.rod([on_ring((2.5, 2.5), a + .785, 2.25, 2), on_ring((2.5, 2.5), a + 2.356, 2.2, 4.6)], .1, 'rust', 5)


# ---- rooms ---------------------------------------------------------------------------------------------------------------

@model()
def toilet(s):
    """A cracked bowl with its cistern: 2, 3 and 4."""
    s.drum((1, 1.2, 0), [(0, .6), (.2, .6), (.7, .42), (1.4, .8), (1.75, .95), (1.85, .95), (1.85, .7), (1.2, .4), (1.15, .02)], 'porcelain', 18, squash=1.2)
    s.box((1, 2.55, 2.9), (1.9, .8, 1.7), 'porcelain', None, .96)
    s.box((1, 2.55, 3.85), (2, .9, .2), 'porcelain')
    s.rod([(1.4, 2.1, 3.4), (1.75, 2.05, 3.4)], .06, 'steel', 6)
    for spot in ((.3, .3, .1), (1.7, .5, .1), (1.6, 1.9, .1)):
        s.stone(spot, (.5, .4, .2), 'porcelain', .4, 1)


@model()
def old_couch(s):
    """A stuffed couch with rolled arms and a torn seat: 7, 4 and 4."""
    s.box((3.5, 2, .9), (6.4, 3.2, 1), 'hide')
    s.stone((3.5, 1.7, 1.6), (5.2, 2.8, .9), 'cloth_white', .12, 3)
    s.rod([(.7, 3.3, 2.2), (2, 3.45, 3.2), (3.5, 3.5, 3.5), (5, 3.45, 3.2), (6.3, 3.3, 2.2)], [.5, .55, .6, .55, .5], 'hide', 10)
    s.box((3.5, 3.4, 1.9), (6, .7, 2.4), 'hide')
    for x in (.5, 6.5):
        s.rod([(x, .4, 2), (x, 3.4, 2.3)], .5, 'hide', 10)
        s.box((x, 1.9, 1.1), (.8, 3.1, 1.8), 'hide')
        s.box((x, .5, .2), (.3, .3, .4), 'wood_dark')


@model()
def television(s):
    """A wooden set with a small round-cornered screen: 4, 3 and 3."""
    s.box((2, 1.5, 1.6), (3.8, 2.6, 2.7), 'wood_dark', None, .97)
    s.stone((1.55, .28, 1.75), (2.3, .5, 1.9), 'steel_dark', 0, 3)
    s.box((3.3, .2, 1.7), (.8, .12, 2.1), 'cloth_brown')
    for z in (2.3, 1.7):
        s.drum((3.3, .16, z), [(0, .2), (.14, .16)], 'brass', 10, turned(90, 'X'))
    for x in (.4, 3.6):
        s.box((x, 1.4, .12), (.3, 2.2, .24), 'wood')


@model()
def telephone(s):
    """A black desk telephone, its receiver on the hook: 2, 2 and 2."""
    s.box((1, 1, .45), (1.6, 1.5, .8), 'black', None, .72)
    s.drum((1, .5, .6), [(0, .42), (.1, .42), (.12, .3)], 'ivory_metal', 14, turned(38, 'X'))
    s.rod([(.15, 1.1, 1.2), (.4, 1.1, 1.4), (1.6, 1.1, 1.4), (1.85, 1.1, 1.2)], [.26, .15, .15, .26], 'black', 9)
    for x in (.55, 1.45):
        s.box((x, 1.1, 1.05), (.16, .5, .4), 'black')


@model()
def drinks_machine(s):
    """A round-shouldered red machine with its bottle door: 3, 3 and 6."""
    s.box((1.5, 1.6, 2.7), (2.9, 2.6, 5.2), 'paint_red', None, .98)
    s.sheet([[(1.5 + math.cos(a) * 1.44, y, 5.3 + math.sin(a) * .6) for a in [math.pi * t / 10 for t in range(11)]] for y in (2.88, .32)], .1, 'paint_red')
    s.box((1.5, .35, 5.45), (2.5, .1, .5), 'paint_red')
    s.box((1.1, .24, 3.5), (1.4, .1, 2.6), 'cloth_white')
    s.box((2.4, .24, 3.4), (.5, .12, 2.2), 'steel')
    s.box((1.5, .24, 1.1), (1.6, .14, .8), 'black')
    for x in (.3, 2.7):
        s.box((x, 1.6, .08), (.3, 2.2, .16), 'steel_dark')


@model()
def lab_table(s):
    """A long steel table on two trestles: 8, 4 and 3."""
    s.box((4, 2, 2.85), (8, 4, .26), 'steel_rusty')
    for x in (1.1, 6.9):
        for way in (-1, 1):
            s.rod([(x, 2 + way * 1.7, 0), (x, 2 + way * .5, 2.8)], .13, 'steel_dark', 6)
        s.rod([(x, .4, .15), (x, 3.6, .15)], .12, 'steel_dark', 6)
    s.rod([(1.1, 2, 1.2), (6.9, 2, 1.2)], .1, 'steel_dark', 6)


@model()
def work_table(s):
    """A bench of planks with a vice and a drawer: 8, 4 and 3."""
    for at in range(4):
        s.box((4, .5 + at, 2.8), (8, .94, .3), 'wood')
    for x in (.5, 7.5):
        for y in (.5, 3.5):
            s.box((x, y, 1.3), (.45, .45, 2.6), 'wood_dark')
    s.box((4, 2, .8), (7, 3, .2), 'wood')
    s.box((2, .2, 2.4), (1.8, .3, .5), 'wood_dark')
    s.box((6.6, .5, 3.3), (.6, .9, .7), 'steel_dark')
    s.rod([(6.6, -.3, 3.2), (6.6, .4, 3.2)], .1, 'steel', 6)


@model()
def wide_cabinet(s):
    """A tall cupboard with two doors: 6, 3 and 9."""
    s.box((3, 1.6, 4.5), (5.8, 2.6, 8.8), 'wood_dark')
    s.box((3, 1.5, 8.9), (6, 3, .3), 'wood')
    for x in (1.6, 4.4):
        s.box((x, .22, 4.5), (2.6, .16, 8), 'wood')
        for z in (2.5, 6.4):
            s.box((x, .12, z), (1.9, .1, 3), 'wood_dark')
        s.stone((3 + (x - 3) * .16, .08, 4.5), (.24, .24, .24), 'brass', 0, 1)


# ---- sick bays -----------------------------------------------------------------------------------------------------------

@model()
def drip_stand(s):
    """A drip on wheels with its bag and a small pump: 2, 1 and 5."""
    s.rod([(1, .5, .2), (1, .5, 4.9)], .07, 'steel', 7)
    for a in around(4):
        s.rod([(1, .5, .3), on_ring((1, .5), a + .6, .75, .1)], .06, 'steel', 5)
    s.rod([(.4, .5, 4.7), (1, .5, 4.95), (1.6, .5, 4.7)], .05, 'steel', 5)
    s.box((1.45, .45, 4), (.55, .24, 1), 'cloth_white', None, .85)
    s.box((1, .35, 2.7), (.8, .5, .9), 'paint_green')
    s.rod([(1.45, .4, 3.5), (1.6, .3, 2.6), (1.2, .25, 1.6), (1.5, .3, .8)], .03, 'cloth_white', 4)


@model()
def wheeled_bed(s):
    """A sick bed on wheels with its head raised: 11, 5 and 4."""
    s.box((5, 2.5, 2), (8.6, 4, .2), 'steel')
    s.box((3.7, 2.5, 2.35), (6.6, 3.8, .55), 'cloth_white', None, .95)
    s.box((8.7, 2.5, 3), (3.6, 3.8, .55), 'cloth_white', turned(-28, 'Y'), .95)
    s.stone((9.3, 2.5, 3.6), (1.4, 2.6, .7), 'cloth_white', .06, 3)
    for y in (.4, 4.6):
        s.rod([(1, y, 2.2), (1, y, 3), (6.4, y, 3), (6.4, y, 2.2)], .09, 'steel', 6)
    for x in (1.2, 8.8):
        for y in (.7, 4.3):
            s.rod([(x, y, .4), (x, y, 2)], .11, 'steel', 6)
            s.drum((x, y + .12, .32), [(0, .32), (.24, .32)], 'rubber', 12, turned(90, 'X'))


@model(('extinguisher', False), ('extinguisher_cart', True))
def extinguisher(s, cart):
    """A red bottle with a hose. The big one lies in a barrow."""
    wide, high = (1.1, 3.6) if cart else (.42, 2.6)
    s.drum((1.5, 1.5, .3), [(0, wide * .9), (.1, wide), (high * .8, wide), (high * .95, wide * .6), (high, wide * .3), (high + .4, wide * .3)], 'paint_red', 16)
    s.rod([(1.5, 1.5 - wide * .3, high + .5), (1.5 - wide, 1.5 - wide * .8, high * .8), (1.5 - wide, 1.5 - wide * .9, .9)], .09, 'rubber', 6)
    s.box((1.5, 1.5, high + .75), (wide * .9, .16, .16), 'steel_dark')
    if cart:
        for x in (.2, 2.8):
            wheel(s, (x, 1.8, .7), .7, .3, True, 0)
            s.rod([(x + (.3 if x < 1 else -.3), 2.7, .4), (x + (.3 if x < 1 else -.3), 2.8, 5)], .1, 'steel_dark', 6)
        s.rod([(.5, 2.8, 4.9), (2.5, 2.8, 4.9)], .1, 'steel_dark', 6)


# ---- cars ----------------------------------------------------------------------------------------------------------------

def finned_car(s):
    """A long rusted saloon with straight wings and bright bumpers. Its nose points to -Y: 11, 22 and 6."""
    red = 'rust_bright'
    s.box((5.5, 11, 1.2), (8.6, 19, .5), 'rust_dark')
    shell(s, [(1.1, 5.5, 1.3, 3.9, 1.4), (1.6, 5.5, 1.2, 4.3, 1.9), (8, 5.5, 1.2, 4.6, 2.2), (15, 5.5, 1.2, 4.6, 2.2), (20.6, 5.5, 1.3, 4.3, 1.8), (21.2, 5.5, 1.4, 4, 1.3)], red, 14)
    shell(s, [(7.4, 5.5, 3.1, 3.9, .3), (9.4, 5.5, 3.1, 3.6, 2.3), (13, 5.5, 3.1, 3.6, 2.5), (15, 5.5, 3.1, 3.7, 2), (16.8, 5.5, 3.1, 3.9, .3)], red, 14)
    for side in (-1, 1):
        x = 5.5 + side * 3.9
        s.box((x, 4.4, 3), (.9, 6.4, .5), red)
        s.box((x, 18.4, 3.25), (.7, 5, .9), red, turned(3, 'X'), .8)
        s.box((5.5 + side * 3.5, 12.1, 4.4), (.24, 4.8, 1.2), 'black')
        s.box((5.5 + side * 4.55, 11, 2.3), (.12, 17, .18), 'yellow_faded')
        s.stone((x, 1.2, 2.5), (.95, .7, .95), 'porcelain', 0, 2)
        s.stone((x, 21.2, 3), (.5, .4, .8), 'paint_red', 0, 1)
        for y in (4.8, 17):
            wheel(s, (5.5 + side * 4, y, 1.2), 1.2, .9, False, 0)
    s.box((5.5, 8.4, 4.4), (6, .16, 1.5), 'black', turned(-46, 'X'))
    s.box((5.5, 15.9, 4.4), (6, .16, 1.4), 'black', turned(46, 'X'))
    for y, way in ((.7, 1), (21.6, -1)):
        s.rod([(.8, y + way * 1.2, 1.4), (1.6, y, 1.4), (9.4, y, 1.4), (10.2, y + way * 1.2, 1.4)], .42, 'iron_pale', 9)
        for x in (3.4, 7.6):
            s.stone((x, y - way * .2, 1.7), (.7, .6, 1), 'iron_pale', 0, 2)
    for at in range(9):
        s.box((2.6 + at * .72, .95, 2.2), (.12, .2, .9), 'steel')


@model()
def saloon(s):
    finned_car(s)


@model()
def saloon_over(s):
    """The same lying on its roof."""
    put(s, finned_car, (), (0, 22, 5.6), turned(180, 'X'))
    for y in (5, 17):
        s.rod([(1.5, y, 4.4), (9.5, y, 4.4)], .3, 'rust_dark', 8)
    s.rod([(5.5, 4, 4.7), (5.8, 11, 4.8), (5.2, 17, 4.6)], .34, 'steel_rusty', 8)


@model()
def saloon_side(s):
    """The same lying on its side, its floor to the front."""
    put(s, finned_car, (), (6, 0, 0), turned(-90, 'Y'))
    for y in (4.8, 17):
        s.rod([(4.7, y, 1.5), (4.7, y, 9.5)], .3, 'rust_dark', 8)


@model()
def saloon_side_drums(s):
    """The same on its side with drums piled behind it, as a wall across the street."""
    put(s, finned_car, (), (6, 0, 0), turned(-90, 'Y'))
    for at, y in enumerate((2.4, 6.4, 10.2, 14, 18)):
        put(s, oil_drum, (('rust', 'paint_pale', 'drum_ochre')[at % 3], 'rust_dark'), (6.6, y, 0))
        if at % 2:
            put(s, oil_drum, (('paint_pale', 'rust')[at % 3 % 2], 'rust_dark'), (6.8, y - 1.6, 4))
    s.sheet([[(1.2 + r * 1.1, 8 + c * .3, 9.7 + (.09 if c % 2 else -.09)) for c in range(19)] for r in range(6)], .06, 'tin')


# ---- trees ---------------------------------------------------------------------------------------------------------------

@model()
def old_tree(s):
    """A thick dead trunk that twists, with a few crooked arms: 16 high."""
    trunk = [Vector(p) for p in ((.6, 0, -.3), (.8, 0, 2), (.2, .2, 4.4), (-.7, .1, 7), (-.4, -.2, 9.6), (.3, 0, 11.8), (.2, .1, 13.6))]
    s.rod(trunk, [2.2, 1.5, 1.35, 1.2, 1, .8, .42], 'bark_grey', 11, False)
    for a in around(6):
        s.rod([on_ring((.6, 0), a, .8, 1.2), on_ring((.6, 0), a, 2, .35), on_ring((.6, 0), a + .2, 3.2, -.1)], [.6, .4, .12], 'bark_grey', 6, False)
    for at, side, reach in ((3, -1, 4.6), (4, 1, 4), (5, -1, 2.6), (6, 1, 2.8), (6, -1, 2.4)):
        bough(s, trunk[at], Vector((side, s.chance.uniform(-.5, .5), .5)), reach, .5, 1, 'bark_grey', 3, sides=7)


@model()
def tree_in_bench(s):
    """A young tree in a wooden tub with a bench around it: 9, 9 and 14."""
    middle = (4.5, 4.5)
    s.drum((*middle, 0), [(0, 1.5), (2.6, 1.7), (2.7, 1.5), (2.4, 1.4), (2.4, .02)], 'wood_dark', 6)
    s.drum((*middle, 2.3), [(0, .02), (.05, 1.4), (.15, .02)], 'soil', 10)
    for a in around(6):
        spot, turn = on_ring(middle, a, 3.2, 1.6), turned(math.degrees(a) + 90)
        for row in (-.5, 0, .5):
            s.box(spot + turn @ Vector((0, row, 0)), (3.4 - row * .9, .42, .16), 'wood', turn)
        s.box(on_ring(middle, a + math.pi / 6, 3.4, .75), (.3, .3, 1.5), 'wood_dark')
    s.rod([(4.5, 4.5, 2.2), (4.6, 4.5, 6), (4.4, 4.6, 10.6)], [.28, .2, .08], 'bark_tan', 7, False)
    for at in range(9):
        a = at * 2.4
        bough(s, (4.5, 4.5, 6.4 + at * .45), Vector((math.cos(a), math.sin(a), .7)), 3.6 - at * .2, .11, 1, 'bark_tan', 4, 5, 'leaf_olive')


@model()
def chair_swivel(s):
    """A steel chair with arms on a foot of five: 3, 3 and 6."""
    for a in around(5):
        s.rod([(1.5, 1.5, .5), on_ring((1.5, 1.5), a, 1.3, .15)], .12, 'steel_dark', 6)
    s.rod([(1.5, 1.5, .4), (1.5, 1.5, 2.2)], .16, 'steel', 8)
    s.box((1.5, 1.4, 2.5), (2.2, 2.1, .4), 'leather', None, .92)
    s.box((1.5, 2.5, 4.4), (2, .4, 2.6), 'leather', turned(-8, 'X'), .9)
    for x in (.35, 2.65):
        s.rod([(x, 2.3, 2.5), (x, 2.2, 3.5), (x, .7, 3.5), (x, .8, 2.5)], .1, 'steel_dark', 6)


@model()
def chair_fallen(s):
    """A wooden chair lying on its back: 2.4, 5 and 2.4."""
    put(s, chair, (False,), (0, 5, 0), turned(8) @ turned(90, 'X'))


@model()
def hut_bench(s):
    """A thick plank on two slabs: 7, 2 and 3."""
    s.box((3.5, 1, 2.7), (7, 1.9, .4), 'wood_orange')
    for x in (1.2, 5.8):
        s.box((x, 1, 1.25), (.5, 1.6, 2.5), 'wood_orange', turned(6 if x < 3 else -6, 'Y'))
