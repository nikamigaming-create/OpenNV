"""What stands about the ruined cities, the factories and the snow of Fallout Tactics."""
import math

from mathutils import Vector

from furniture import oil_drum
from landmarks import around, on_ring, rubble
from scenery import blade, bough, flame, model
from shapes import turned


# ---- rails along an edge: six high, their length along X ------------------------------------------------------------

@model(('rail_iron_6', 6, 3), ('rail_iron_4', 4, None), ('rail_iron_2', 2, None), ('rail_iron_end', 1, .5))
def rail_iron(s, long, post):
    """Three rough rusty rails of a factory gangway. Only some stretches have a post."""
    for z in (1.7, 3.6, 5.6):
        s.rod([(long * t / 8, .5, z + s.chance.uniform(-.06, .06)) for t in range(9)], [s.chance.uniform(.17, .23) for _ in range(9)], 'rust_bright', 7)
    s.box((long / 2, .5, .04), (long, .3, .08), 'rust_dark')
    if post is not None:
        s.rod([(post, .5, 0), (post, .5, 5.9)], .24, 'rust', 8)
        s.box((post, .5, .15), (.9, .9, .3), 'rust')
        for z in (1.7, 3.6, 5.6):
            s.stone((post, .5, z), (.62, .62, .62), 'rust', .08, 1)


@model(('rail_steel_6', 6, True), ('rail_steel_4', 4, False), ('rail_steel_2', 2, False))
def rail_steel(s, long, post):
    """Three bright tubes in a bent rusty holder, as the robots build them."""
    for z in (3.6, 4.5, 5.4):
        s.rod([(0, .6, z), (long, .6, z)], .11, 'steel_rusty', 7)
    s.box((long / 2, .6, .04), (long, .3, .08), 'steel_dark')
    if post:
        s.rod([(5.3, 1.5, 0), (5.2, 1.4, 1.6), (5.3, 1, 2.8)], [.42, .34, .4], 'rust_dark', 8, True, .7)
        s.box((5.3, .85, 4.4), (.7, .5, 3.1), 'steel_rusty', turned(-10, 'X'), .85)
        s.box((5.3, 1.4, .12), (.9, 1, .24), 'rust_dark')


@model(('rail_wood_6', 6), ('rail_wood_4', 4), ('rail_wood_2', 2))
def rail_wood(s, long):
    """A plank on a post with two struts."""
    s.box((long / 2, .5, 3.75), (long, .9, .3), 'wood')
    s.box((long / 2, .5, 3.45), (long, .3, .35), 'wood_dark')
    s.box((long / 2, .5, 1.75), (.6, .6, 3.4), 'wood_dark')
    s.box((long / 2, .5, .15), (1, .9, .3), 'wood_dark')
    for way in (-1, 1):
        s.box((long / 2 + way * .75, .5, 2.8), (.26, .3, 1.9), 'wood_dark', turned(way * 45, 'Y'))


@model()
def rail_wood_post(s):
    s.box((.5, .5, 1.9), (.7, .7, 3.8), 'wood_dark', None, .9)
    s.box((.5, .5, 3.85), (.95, .95, .3), 'wood')


@model()
def rail_plate(s):
    """The raiders' breastwork: an iron plate between two posts under a beam. 6, 2 and 6."""
    s.box((3, 1, 2.6), (5, .2, 4.4), 'lorry_olive')
    for x in (1.6, 2.6, 3.6, 4.4):
        s.box((x, .86, 2.6), (.14, .14, 4.2), 'iron')
    s.rod([(.3, 1, 5.2), (5.7, 1, 5.2)], .3, 'iron', 8)
    s.box((3, 1, .35), (5.4, .8, .7), 'iron')
    for x in (.5, 5.5):
        s.box((x, 1, 2.9), (.9, .9, 5.8), 'steel_dark', None, .92)
        s.box((x, 1, 5.85), (1.1, 1.1, .3), 'iron')


@model()
def rail_plate_post(s):
    s.box((1, 1, 2.9), (1.3, 1.3, 5.8), 'steel_dark', None, .9)
    s.box((1, 1, 5.85), (1.5, 1.5, .3), 'iron')
    s.box((1, 1, .3), (1.7, 1.7, .6), 'iron')


@model()
def rail_bridge(s):
    """The side of a bridge: a crossed frame on a riveted beam. 6, 1 and 6."""
    bridge_beam(s)
    s.box((3, .5, 5.7), (6, .7, .5), 'rust')
    for x in (.8, 5.2):
        s.box((x, .5, 3.4), (.5, .5, 4.4), 'rust')
    for way in (-1, 1):
        s.rod([(3 - way * 2, .5, 1.4), (3 + way * 2, .5, 5.4)], .13, 'rust_dark', 5)


@model()
def bridge_beam(s):
    s.box((3, .5, .7), (6, .3, 1.1), 'rust')
    for z in (.1, 1.3):
        s.box((3, .5, z), (6, .8, .2), 'rust')
    for at in range(5):
        s.stone((.8 + at * 1.1, .3, .7), (.22, .16, .22), 'rust_dark', 0, 1)


@model()
def guard_rail(s):
    """A stretch of road barrier on its rusted foot: 6, 2 and 5."""
    s.sheet([[(6 * t / 6, 1 + bend, z) for t in range(7)] for z, bend in ((3, .1), (3.4, -.25), (3.8, .05), (4.2, -.25), (4.7, .1))], .12, 'rust_bright')
    s.box((3, 1.4, 2), (.8, .6, 4), 'rust', None, .8)
    s.box((3, 1.3, .2), (1.6, 1.4, .4), 'rust')


# ---- what fell from the houses ---------------------------------------------------------------------------------------

@model(('small_rubble_pale', 6, 6, 2.6, 'rubble_pale'), ('small_rubble_grey', 4, 3, 2, 'concrete_grey'), ('small_rubble_ochre', 4, 3, 2, 'yellow_faded'))
def small_rubble(s, long, deep, high, stuff):
    rubble(s, long, deep, high, stuff, 2)


def bars(s, spot, count, reach):
    """Reinforcing iron standing out of broken concrete."""
    for _ in range(count):
        way = Vector((s.chance.uniform(-1, 1), s.chance.uniform(-1, 1), s.chance.uniform(.1, .9))).normalized()
        bend = way * .6 + Vector((0, 0, s.chance.uniform(-.5, .4)))
        spot_ = Vector(spot) + Vector((s.chance.uniform(-1, 1), s.chance.uniform(-1, 1), 0))
        s.rod([spot_, spot_ + way * reach * .5, spot_ + way * reach * .5 + bend * reach * .5], .06, 'iron', 4)


@model(('rubble_slabs', 'rubble_pale', 'slabs'), ('rubble_girders', 'rubble_pale', 'girders'), ('rubble_boards', 'concrete_grey', 'boards'), ('rubble_ochre', 'yellow_faded', 'boards'), ('rubble_walls', 'rubble_pale', 'walls'))
def rubble_pile(s, stuff, kind):
    """The rest of a house: 14, 9 and 6, more where pieces of it still stand."""
    rubble(s, 14, 9, 3.4, stuff, 1.1)
    for at in range(9 if kind == 'slabs' else 5):
        turn = turned(s.chance.uniform(0, 180)) @ turned(s.chance.uniform(-38, 38), 'X') @ turned(s.chance.uniform(-20, 20), 'Y')
        s.box((s.chance.uniform(3, 11), s.chance.uniform(2.4, 6.6), s.chance.uniform(2.2, 3.8)), (s.chance.uniform(2, 4), s.chance.uniform(1.6, 3), .55), stuff if at % 3 else 'concrete_grey', turn, .9)
    bars(s, (4.5, 4.5, 3), 6, 4)
    bars(s, (10, 4.5, 2.6), 6, 4)
    if kind == 'girders':
        for x, lean, high in ((5, 6, 6.4), (8, -8, 7), (10.6, 14, 5.6)):
            turn = turned(s.chance.uniform(-30, 30)) @ turned(lean, 'Y')
            for y in (-.45, .45):
                s.box(Vector((x, 5, high / 2)) + turn @ Vector((0, y, 0)), (.9, .16, high), 'rust_dark', turn)
            s.box((x, 5, high / 2), (.16, .8, high), 'rust_dark', turn)
    if kind == 'boards':
        for at in range(6):
            s.box((3.4 + at * 1.5, s.chance.uniform(3, 6), 3.4), (.8, .22, s.chance.uniform(4, 6)), 'wood', turned(s.chance.uniform(0, 180)) @ turned(s.chance.uniform(-34, 34), 'X'))
    if kind == 'walls':
        for x, y, wide, high in ((5, 5.6, 2, 9.4), (7.4, 6, 1.6, 11), (9.6, 5.4, 2.4, 8)):
            s.box((x, y, high / 2), (wide, .8, high), 'stone_pale', turned(s.chance.uniform(-5, 5), 'Y'), .86)
        for x in (3.6, 6.2, 8.6):
            s.box((x, 4.4, 4), (.4, .5, 8), 'rust_dark', turned(s.chance.uniform(-6, 6), 'Y'))


# ---- under the snow ----------------------------------------------------------------------------------------------------

@model(('snow_tree_1', 24, 'spire'), ('snow_tree_2', 23, 'spire'), ('snow_tree_4', 24, 'fork'), ('snow_tree_5', 23, 'fork'), ('snow_tree_6', 19, 'stout'), ('fat_tree', 18, 'stout', 'bark_tan'))
def snow_tree(s, height, form, bark='bark_frost'):
    """A bare tree, most of them white with frost and in a small drift."""
    trunk = height * (.42 if form == 'fork' else .97)
    thick = {'spire': .62, 'fork': .55, 'stout': 1.3}[form]
    s.rod([(math.sin(t * 1.1) * .14, math.cos(t * .8) * .12, trunk * t / 9 - .4 * (t == 0)) for t in range(10)], [thick * (1 - t / 9 * (.4 if form == 'fork' else .9)) for t in range(10)], bark, 9, False)
    boughs = {'spire': 22, 'fork': 4, 'stout': 7}[form]
    for at in range(boughs):
        angle, share = at * 2.4 + s.chance.uniform(-.3, .3), .28 + .66 * at / boughs
        if form == 'fork':
            bough(s, (0, 0, trunk - .2 - at * .3), Vector((math.cos(angle), math.sin(angle), 1.3)), height * s.chance.uniform(.5, .66), .3, 2, bark, 3, sides=6)
        else:
            bough(s, (0, 0, height * share), Vector((math.cos(angle), math.sin(angle), .25 + share * .5)), height * (.4 - share * .28), .2 * (1.1 - share) + .05, 2 if form == 'spire' else 1, bark, 3)
    if bark == 'bark_frost':
        s.stone((0, 0, 0), (3.4, 3, 1.1), 'snow', .25, 3, foot=0)


# ---- streets -----------------------------------------------------------------------------------------------------------

@model()
def street_light(s):
    """A tapering steel mast with its lamp on a bent arm: 6 wide and 15 high."""
    s.foot = (5.4, .5)
    s.drum((5.4, .5, 0), [(0, .55), (.3, .55), (.4, .36), (11, .22), (11.1, .18)], 'steel_rusty', 12)
    s.rod([(5.4, .5, 10.8), (5.3, .5, 13), (4.6, .5, 14.4), (3.2, .5, 14.7), (1.8, .5, 14.4)], [.18, .17, .16, .15, .14], 'steel_rusty', 9)
    s.stone((1, .5, 14.2), (2.2, 1, .7), 'iron_pale', 0, 3)
    s.stone((.9, .5, 13.95), (1.5, .7, .5), 'lamp_lit', 0, 2)


@model()
def traffic_light(s):
    s.drum((.5, .6, 0), [(0, .4), (.2, .4), (.3, .14), (10.8, .12)], 'steel_dark', 10)
    s.box((.5, .35, 9.2), (.85, .7, 2.6), 'steel_dark')
    for z, stuff in ((10, 'paint_red'), (9.2, 'yellow_faded'), (8.4, 'paint_green')):
        s.stone((.5, -.02, z), (.5, .2, .5), stuff, 0, 2)
        s.sheet([[(.5 + math.cos(a) * .32, y, z + math.sin(a) * .32) for a in [math.pi * t / 8 for t in range(9)]] for y in (.02, -.4)], .04, 'steel_dark')


@model()
def short_fence(s):
    """A low yard fence of thin wire between pale pipes: 8, 1 and 5."""
    for x, high in ((.2, 5), (7.8, 5)):
        s.rod([(x, .5, 0), (x, .5, high)], .19, 'yellow_faded', 8)
    for z in (.7, 4.5):
        s.rod([(.2, .5, z), (7.8, .5, z)], .15, 'yellow_faded', 7)
    for at in range(-4, 9):
        for way in (-1, 1):
            low, high = .75, 4.45
            foot, head = at * .95, at * .95 + (high - low)
            a, b = max(foot, .3), min(head, 7.7)
            if a < b:
                line = [Vector((x if way > 0 else 8 - x, .5, low + x - foot)) for x in (a, b)]
                s.rod(line, .035, 'rust_dark', 3, False)


def tyre(s, spot, radius, wide, turn=None, tread=False):
    turn = turn or turned(0)
    spot = Vector(spot)
    s.drum(spot - turn @ Vector((0, 0, wide / 2)), [(.1, radius * .6), (0, radius * .8), (wide * .15, radius), (wide * .85, radius), (wide, radius * .8), (wide - .1, radius * .6), (wide * .5, radius * .52), (.1, radius * .6)], 'rubber_rusty', 22, turn)
    for a in around(20 if tread else 0):
        s.box(spot + turn @ on_ring((0, 0), a, radius), (.3, .5, wide * .8), 'rubber_rusty', turn @ turned(math.degrees(a)))


@model()
def tyre_stack_pair(s):
    """Two stacks of tyres side by side: 8, 6 and 6."""
    for x, y in ((2.1, 3), (5.9, 3)):
        for at in range(5):
            tyre(s, (x + s.chance.uniform(-.2, .2), y + s.chance.uniform(-.2, .2), .6 + at * 1.12), 1.95, 1.1)


@model()
def tyre_stack_leaning(s):
    """A tall stack, a low one and two tyres leaning on them: 7, 7 and 7."""
    for at in range(6):
        tyre(s, (2.3 + s.chance.uniform(-.2, .2), 4.8, .6 + at * 1.12), 1.9, 1.1)
    for at in range(2):
        tyre(s, (2.2, 1.9, .6 + at * 1.12), 1.8, 1.1)
    for x in (4.8, 6):
        tyre(s, (x, 4, 1.9), 1.85, 1, turned(12) @ turned(72, 'Y'))


@model()
def tyre_heap(s):
    """Tyres thrown on a heap with a tractor tyre on top: 11, 10 and 6."""
    for x, y, z, lean in ((2.2, 3, .6, 0), (5.4, 2.2, .6, 0), (8.8, 3, .6, 0), (2.4, 7, .6, 0), (6, 7.6, .6, 0), (9, 6.8, .6, 0), (3.6, 4.6, 1.7, 8), (7.4, 4.8, 1.7, -8)):
        tyre(s, (x, y, z), 2, 1.1, turned(lean, 'X'))
    tyre(s, (5.6, 5, 3.9), 2.9, 1.7, turned(34, 'X') @ turned(-12, 'Y'), True)


@model()
def tyre_big(s):
    """Two tractor tyres and a small one standing up: 14, 6 and 8."""
    tyre(s, (3.8, 3.4, 3.7), 3.8, 2.4, turned(16) @ turned(84, 'X'), True)
    tyre(s, (9.6, 3.6, 3.2), 3.3, 2.2, turned(-14) @ turned(82, 'X'), True)
    tyre(s, (9, 1.3, 1.9), 1.95, 1.3, turned(8) @ turned(78, 'X'))


@model()
def burning_drum(s):
    """An oil drum with holes punched in it and a fire inside: 2, 2 and 4, its flames higher."""
    oil_drum(s, 'rust', 'rust_dark')
    s.drum((1.3, 1.3, 3.5), [(0, .02), (.05, .95), (.3, 1), (.55, .02)], 'char', 14)
    for a in around(7):
        for z in (1, 1.8):
            s.stone(on_ring((1.3, 1.3), a + z, 1.16, z), (.4, .4, .5), 'flame_edge', .2, 1)
    flame(s, (1.3, 1.3, 3.8), 2, .9)


@model(('potted_scrub_a',), ('potted_scrub_b',))
def round_shrub(s):
    """A tuft of narrow green leaves that hang over all around: 2, 2 and 3."""
    for _ in range(60):
        angle, out = s.chance.uniform(0, math.tau), s.chance.uniform(.1, .5)
        blade(s, (math.cos(angle) * out, math.sin(angle) * out, 0), s.chance.uniform(1.3, 2.8), 'leaf')


# ---- to sit on and to keep things in -----------------------------------------------------------------------------------

@model(('chair_plain', False), ('chair_padded', True))
def chair(s, padded):
    """A wooden chair whose back is at +Y: 2.4, 2.4 and 5."""
    for x in (.3, 2.1):
        s.box((x, .3, 1.15), (.22, .22, 2.3), 'wood')
        s.box((x, 2.1, 2.5), (.22, .22, 5), 'wood', turned(-3, 'X'))
        s.box((x, 1.2, .9), (.14, 1.7, .16), 'wood')
    s.box((1.2, 1.2, 2.35), (2.2, 2.2, .2), 'wood')
    if padded:
        s.box((1.2, 1.15, 2.6), (1.9, 1.9, .36), 'leather', None, .9)
        s.box((1.2, 2.05, 4), (1.7, .26, 1.5), 'leather', turned(-3, 'X'), .94)
    else:
        for z in (3.4, 4.1, 4.75):
            s.box((1.2, 2.15, z), (1.7, .14, .38), 'wood', turned(-3, 'X'))


@model()
def stool_tall(s):
    s.drum((1, 1, 3.6), [(0, .8), (.08, .9), (.3, .9), (.36, .8)], 'wood', 14)
    for a in around(4):
        s.rod([on_ring((1, 1), a, .92, 0), on_ring((1, 1), a, .55, 3.6)], .11, 'wood_dark', 6)
    for z in (1.1, 2.2):
        s.rod([on_ring((1, 1), a, .92 - z * .1, z) for a in around(16) + [math.tau]], .06, 'steel', 5, False)


@model(('shelf_steel', 'iron_pale', False), ('shelf_wood', 'wood', True))
def shelves(s, stuff, backed):
    """Open shelves with some tins left: 11, 2 and 8."""
    for x in (.2, 10.8):
        for y in ([1] if backed else [.2, 1.8]):
            s.box((x, y, 4), (.24, 1.9 if backed else .24, 8), stuff)
    for z in (.5, 2.8, 5.1, 7.4):
        s.box((5.5, 1, z), (10.8, 1.9, .2), stuff)
        for _ in range(4 if z < 7 else 1):
            s.drum((s.chance.uniform(1, 10), s.chance.uniform(.6, 1.3), z + .1), [(0, .32), (.8, .32), (.82, .28)], s.chance.choice(('tin', 'rust', 'olive')), 9)
    if backed:
        s.box((5.5, 1.9, 4), (10.8, .12, 8), stuff)


@model()
def park_bench(s):
    """A bench of slats on iron legs: 8, 3 and 4. Its back is at +Y."""
    for at in range(4):
        s.box((4, .4 + at * .5, 1.75), (8, .4, .16), 'wood')
    for at in range(3):
        s.box((4, 2.3 + at * .16, 2.4 + at * .62), (8, .14, .44), 'wood', turned(-14, 'X'))
    for x in (.9, 7.1):
        s.rod([(x, .3, 0), (x, .4, 1.6), (x, 2, 1.6), (x, 2.7, 4)], .12, 'iron', 6)
        s.rod([(x, 2.6, 0), (x, 2, 1.6)], .12, 'iron', 6)


@model()
def office_desk(s):
    """A heavy desk with a panel in front and drawers behind: 6, 3 and 3."""
    s.box((3, 1.5, 2.85), (6, 3, .3), 'wood')
    s.box((3, .35, 1.4), (5.6, .16, 2.6), 'wood')
    for x in (1, 5):
        s.box((x, 1.6, 1.4), (1.6, 2.5, 2.7), 'wood')
        for z in (.7, 1.55, 2.3):
            s.box((x, 2.88, z), (1.4, .1, .7), 'wood_dark')
            s.box((x, 2.96, z), (.4, .1, .1), 'steel')


@model()
def dumpster(s):
    """A big rubbish box with ribbed sides and a sloping lid: 13, 10 and 6."""
    s.box((6.5, 5, 2.4), (12.6, 9.6, 4.4), 'rust')
    s.box((6.5, 5, 4.5), (13, 10, .4), 'rust_bright')
    for at in range(7):
        x = .9 + at * 1.87
        for y in (.1, 9.9):
            s.box((x, y, 2.3), (.35, .3, 4), 'rust_dark')
        s.box((x, 5, 5.35), (.3, 9.4, .24), 'rust_dark', turned(7, 'X'))
    s.box((6.5, 5, 5.1), (12.8, 9.6, .3), 'rust_bright', turned(7, 'X'))


@model()
def gas_tank(s):
    s.drum((1.5, 1.5, 0), [(0, 1.4), (.3, 1.45), (.5, 1.35), (5, 1.35), (5.7, 1.1), (6.2, .6), (6.3, .35), (6.9, .35), (6.95, .2)], 'rust_dark', 18)


@model()
def round_cask(s):
    """A pale drum that bulges in its middle: 2.4, 2.4 and 5."""
    s.drum((1.2, 1.2, 0), [(0, .8), (.05, .9), (1.4, 1.15), (2.5, 1.2), (3.6, 1.15), (4.9, .9), (4.95, .8)], 'iron_pale', 18)
    for z in (1.4, 3.6):
        s.drum((1.2, 1.2, z), [(0, 1.15), (.03, 1.21), (.12, 1.21), (.15, 1.15)], 'steel_dark', 18)
