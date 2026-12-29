"""The shelves, cupboards, bookcases and desks in the houses of Fallout Tactics, whole and broken."""
import math

from mathutils import Vector

from kitchens import Leaf, bottle, glass
from scenery import model
from shapes import turned

BINDINGS = ('leather', 'leather_dark', 'cloth_red', 'cloth_blue', 'cloth_brown', 'cloth_green', 'book_violet')


def books(s, x0, x1, y, z, most=1.3, share=1.0, deep=1.0):
    """A row of books that lean on one another, with gaps."""
    x = x0
    while x < x1 - .2:
        wide, high = s.chance.uniform(.16, .34), most * s.chance.uniform(.7, 1)
        if s.chance.random() < share:
            tilt = 0 if s.chance.random() < .7 else s.chance.uniform(6, 16)
            s.block((x + wide / 2 + high * math.sin(math.radians(tilt)) / 2, y, z + high / 2), (wide, deep, high), s.chance.choice(BINDINGS), .03, turned(tilt, 'Y'))
            x += tilt * .03
        x += wide + .01


def book_heap(s, spot, count, reach=.8, turn=None):
    """Books that have slid into a heap."""
    spot, turn = Vector(spot), turn or turned(0)
    for at in range(count):
        place = Vector((s.chance.uniform(-reach, reach), s.chance.uniform(-.2, .2), .12 + at * .16))
        s.block(spot + turn @ place, (1.1, .8, .2), s.chance.choice(BINDINGS), .03, turn @ turned(s.chance.uniform(-50, 50)) @ turned(s.chance.uniform(-14, 14), 'X'))


def oddments(s, x0, x1, y, z, count):
    """Cups, tins and bottles on a shelf."""
    for at in range(count):
        x, y_ = x0 + (x1 - x0) * (at + .5) / count, y + s.chance.uniform(-.2, .2)
        kind = s.chance.randrange(3)
        if kind == 0:
            glass(s, (x, y_, z), .4)
        elif kind == 1:
            bottle(s, (x, y_, z), s.chance.choice(('glass_brown', 'glass_green')), .8)
        else:
            s.drum((x, y_, z), [(0, .2), (.03, .22), (.4, .22), (.43, .19)], s.chance.choice(('rust', 'steel_rusty', 'paint_red')), 12)


# ---- open shelves -----------------------------------------------------------------------------------------------------------

def case(s, wide, deep, high, stuff, levels, back=None, wall=.2, foot=0.0):
    """Two sides, a back and shelves at the levels given."""
    for x in (wall / 2, wide - wall / 2):
        s.block((x, deep / 2, (high + foot) / 2), (wall, deep, high - foot), stuff, .04)
        if foot:
            for y in (.16, deep - .16):
                s.block((x, y, foot / 2), (wall + .06, .3, foot), stuff, .04, None)
    if back:
        s.box((wide / 2, deep - .06, (high + foot) / 2), (wide - wall, .1, high - foot), back)
    for z in levels:
        s.block((wide / 2, deep / 2, z), (wide - wall * 2, deep - .12, .16), stuff, .03)


def arch(s, x0, x1, y, foot, rise, thick, stuff, low=.3, torn=None):
    """A board with a round head. Right of the place torn it is broken off."""
    steps, tops = 18, []
    for i in range(steps + 1):
        share = i / steps
        high = low + rise * math.sin(math.pi * share)
        tops.append((x0 + (x1 - x0) * share, s.chance.uniform(.08, .3) if torn and share > torn else high))
    grid = [[(x, y, foot) for x, _ in tops], [(x, y, foot + high) for x, high in tops]]
    s.sheet(grid, thick, stuff)


@model(('shelf_blue_low', 3, 2, 4, 'wood_blue', (.6, 1.7, 2.8)), ('shelf_low', 5, 2, 3, 'wood_brown', (.5, 1.4, 2.4)), ('shelf_olive', 5, 2, 4, 'wood_bronze', (.7, 1.8, 2.9)), ('shelf_olive_stuff', 5, 2, 4, 'wood_bronze', (.7, 1.8, 2.9), True))
def low_shelf(s, wide, deep, high, stuff, levels, stuffed=False):
    """A low open shelf on short feet, its sides rising to rounded ears."""
    s.foot = (wide / 2, deep / 2)
    case(s, wide, deep, high - .3, stuff, levels, stuff, .22, .3)
    for x in (.11, wide - .11):
        s.block((x, deep / 2 + .2, high - .25), (.22, deep - .5, .5), stuff, .16)
        s.block((x, .12, high * .5), (.3, .24, high - .7), stuff, .05)
    s.block((wide / 2, deep - .14, high - .35), (wide, .24, .4), stuff, .08)
    if stuffed:
        for z in levels[:2]:
            oddments(s, .5, wide - .5, deep / 2, z + .08, 4)


@model(('shelf_stand', False), ('shelf_stand_stuff', True))
def stand_shelf(s, stuffed):
    """A narrow box of two shelves on feet, for beside a bed: 2, 1 and 3."""
    s.foot = (1, .5)
    stuff = 'wood_bronze'
    case(s, 1.9, 1, 2.9, stuff, (.45, 1.6, 2.8), stuff, .18, .3)
    s.block((.95, .5, 2.95), (2.1, 1.15, .16), stuff, .05)
    s.block((.95, .05, .5), (1.9, .12, .4), stuff, .04)
    if stuffed:
        for z in (.53, 1.68):
            oddments(s, .4, 1.5, .5, z, 3)


@model()
def shelf_blue_tall(s):
    """A tall blue rack whose shelves are parted by short boards: 5, 2 and 8."""
    s.foot = (2.5, 1)
    frame, inner = 'wood_blue', 'wood_dark'
    levels = (.7, 2.3, 3.9, 5.3, 6.6)
    case(s, 5, 2, 7.8, frame, levels, frame, .26, .4)
    s.block((2.5, 1, 7.8), (5.1, 2.1, .3), frame, .07, None, 'rust_dark')
    for x, low, high in ((2, 2.3, 3.9), (3.2, 3.9, 5.3), (1.7, 5.3, 6.6)):
        s.block((x, 1, (low + high) / 2), (.14, 1.8, high - low), inner, .03)
    for x in (.13, 4.87):
        s.block((x, .05, 4), (.36, .16, 7.4), 'rust_dark', .04)
    for z in levels:
        s.block((2.5, .05, z), (4.6, .14, .22), 'rust_dark', .04)
    oddments(s, .5, 1.6, 1, 2.4, 2)
    oddments(s, 3.4, 4.6, 1, .8, 3)


@model()
def shelf_arched(s):
    """A dark shelf with a rounded board at its head: 4, 2 and 6."""
    s.foot = (2, 1)
    stuff = 'wood_dark'
    case(s, 4, 2, 5, stuff, (.5, 1.9, 3.3, 4.7), stuff, .26, .2)
    arch(s, 0, 4, 1.85, 4.8, .8, .18, stuff, .4)
    for x in (.13, 3.87):
        s.block((x, 1.2, 5.1), (.26, 1.5, .5), stuff, .16)
        s.block((x, .06, 2.5), (.34, .2, 4.8), stuff, .05)
    oddments(s, .6, 1.8, 1, 3.4, 2)


@model()
def shelf_sloping(s):
    """A low dark shelf with a sloping top, things left lying in it: 5, 2 and 3."""
    s.foot = (2.5, 1)
    stuff = 'wood_dark'
    case(s, 5, 2, 2.2, stuff, (.4, 1.4), 'wood', .26, .2)
    turn = turned(24, 'X')
    s.block((2.5, 1.2, 2.55), (5.1, 1.9, .2), stuff, .05, turn)
    for x in (.14, 4.86):
        s.block((x, 1.4, 2.4), (.28, 1.2, .8), stuff, .1)
    oddments(s, .6, 4.4, .8, 1.5, 4)
    s.stone((1.3, 1, .6), (1.3, 1, .7), 'cloth_red', .4, 2, foot=.48)
    s.block((3.2, .9, .75), (1.4, 1, .5), 'card', .04, turned(12))


@model()
def shelf_on_blocks(s):
    """Planks laid on concrete blocks, four courses of them, with scrap in between: 9, 3 and 7."""
    s.foot = (4.5, 1.5)
    levels = (1.2, 2.9, 4.6, 6.4)
    for row, z in enumerate(levels):
        low = levels[row - 1] + .12 if row else 0
        for x in (1.2, 4.5 + (row % 2) * .5, 7.8):
            for side in (.8, 2.1):
                s.block((x + s.chance.uniform(-.15, .15), side, (low + z) / 2), (1.3, 1, z - low - .02), 'concrete_grey', .06, turned(s.chance.uniform(-6, 6)))
                for hole in (-.3, .3):
                    s.box((x + hole, side - .5, (low + z) / 2), (.34, .08, (z - low) * .5), 'char')
        for at in range(4):
            long = 9.1 - s.chance.uniform(0, .8)
            s.block((4.5 + s.chance.uniform(-.2, .2), .38 + at * .76, z + .08), (long, .7, .16), 'plank_red' if row == 3 else 'wood_red', .03, turned(s.chance.uniform(-1, 1)))
    for low in (0, 1.36, 3.06, 4.76):
        for x in (2.6, 6.4):
            for _ in range(3):
                size = s.chance.uniform(.4, .9)
                s.stone((x + s.chance.uniform(-.6, .6), 1.4 + s.chance.uniform(-.5, .5), low + size * .35), (size, size, size * .8), s.chance.choice(('rust', 'rust_dark', 'steel_rusty')), .4, 1, foot=low)
        s.rod([(2.2, .5, low + .3), (3.2, 1.2, low + .5), (3.6, 2, low + .3)], .1, 'rust', 6)


# ---- cupboards ----------------------------------------------------------------------------------------------------------------

def drawer(s, middle, size, stuff, knob='brass'):
    """The face of a drawer with a bead round it and two knobs."""
    middle, (wide, high) = Vector(middle), size
    s.block(middle, (wide, .14, high), stuff, .05)
    s.block(middle + Vector((0, -.06, 0)), (wide - .24, .08, high - .24), stuff, .03)
    for x in ((-.28, .28) if wide > 1.6 else (0,)):
        s.stone(middle + Vector((x * wide, -.16, 0)), (.18, .2, .18), knob, 0, 1)


def glazed(leaf, wide, high, stuff, panes=(2, 4), pane=None, outside=1):
    """A door of small panes in its own frame. Without a pane the glass is gone."""
    across, up = panes
    for x in (.12, wide - .12):
        leaf.block((x, 0, high / 2), (.24, .16, high), stuff, .04)
    for z in (.14, high - .14):
        leaf.block((wide / 2, 0, z), (wide, .16, .28), stuff, .04)
    for at in range(1, across):
        leaf.block((wide * at / across, 0, high / 2), (.08, .1, high - .3), stuff, .02)
    for at in range(1, up):
        leaf.block((wide / 2, 0, high * at / up), (wide - .3, .1, .08), stuff, .02)
    if pane:
        leaf.block((wide / 2, .03, high / 2), (wide - .4, .03, high - .4), pane, .01)
    leaf.s.stone(leaf.at(wide - .14, .16 * outside, high * .45), (.18, .18, .18), 'brass', 0, 1)


def panelled(leaf, wide, high, stuff, outside=1):
    """A door with one raised panel."""
    leaf.block((wide / 2, 0, high / 2), (wide, .18, high), stuff, .05)
    leaf.block((wide / 2, .1 * outside, high / 2), (wide - .5, .1, high - .5), stuff, .05)
    leaf.s.stone(leaf.at(wide - .18, .2 * outside, high * .55), (.18, .18, .18), 'brass', 0, 1)


def box_case(s, x0, x1, y0, y1, z0, z1, stuff, inside=None, wall=.2):
    """An open case: sides, back, floor and head."""
    for x in (x0 + wall / 2, x1 - wall / 2):
        s.block((x, (y0 + y1) / 2, (z0 + z1) / 2), (wall, y1 - y0, z1 - z0), stuff, .05)
    s.box(((x0 + x1) / 2, y1 - .08, (z0 + z1) / 2), (x1 - x0 - wall, .14, z1 - z0), stuff)
    if inside:
        s.box(((x0 + x1) / 2, y1 - .17, (z0 + z1) / 2), (x1 - x0 - wall * 2, .04, z1 - z0 - .1), inside)
    for z in (z0 + wall / 2, z1 - wall / 2):
        s.block(((x0 + x1) / 2, (y0 + y1) / 2, z), (x1 - x0, y1 - y0, wall), stuff, .05)


def cornice(s, wide, deep, z, stuff, out=.16):
    """The moulding a cupboard ends in."""
    s.block((wide / 2, deep / 2, z), (wide - .1, deep - .1, .16), stuff, .05)
    s.block((wide / 2, deep / 2 - out / 2, z + .16), (wide + out, deep + out, .18), stuff, .07)
    s.block((wide / 2, deep / 2 - out, z + .33), (wide + out * 2, deep + out * 2, .16), stuff, .05)


@model(('whatnot', False), ('whatnot_broken', True))
def whatnot(s, broken):
    """A stand of shelves on four turned columns over a chest of two drawers: 4, 3 and 8."""
    s.foot = (2, 1.5)
    stuff = 'wood_amber'
    s.block((2, 1.5, .2), (4, 3, .4), stuff, .08)
    s.block((2, 1.55, 1.6), (3.7, 2.7, 2.5), stuff, .06)
    for z in (1.05, 2.15):
        drawer(s, (2, .2, z), (3.2, .95), stuff)
    s.block((2, 1.5, 2.95), (4, 3, .22), stuff, .07)
    for x in (.5, 3.5):
        for y in (.5, 2.5):
            s.drum((x, y, 3), [(0, .22), (.2, .22), (.3, .14), (.7, .2), (1.1, .14), (2, .13), (2.9, .14), (3.3, .2), (3.7, .14), (4.1, .22), (4.3, .22)], stuff, 12)
    for z in (4.5, 5.9):
        if broken and z > 5:
            s.block((1.9, 1.5, 5.4), (3.4, 2.2, .16), stuff, .04, turned(27, 'Y'))
        else:
            s.block((2, 1.5, z), (3.3, 2.3, .16), stuff, .04)
    s.block((2, 1.5, 7.35), (4.2, 3.2, .24), stuff, .06)
    s.block((2, 1.5, 7.62), (4.6, 3.5, .26), stuff, .1, turned(4, 'Y') if broken else None)
    if not broken:
        oddments(s, .9, 3.1, 1.5, 4.58, 3)


@model(('wardrobe', False), ('wardrobe_broken', True))
def wardrobe(s, broken):
    """A broad wardrobe with columns at its corners, a mirror in its door: 6, 3 and 8. Broken, a door leans on it and a drawer lies before it."""
    s.foot = (3, 1.5)
    stuff, dark = 'wood_amber', 'wood_dark'
    s.block((3, 1.6, .3), (6, 3, .6), stuff, .1)
    box_case(s, .2, 5.8, .3, 2.9, .5, 7.3, stuff, dark)
    for x in (.3, 5.7):
        s.drum((x, .4, .6), [(0, .3), (.4, .3), (.5, .2), (1, .24), (5.6, .2), (6.1, .3), (6.6, .3)], stuff, 12)
    if broken:
        s.block((3, 1.6, 7.5), (6, 3, .3), stuff, .08, turned(3, 'Y'))
        s.block((3.2, 1.3, 7.85), (6.3, 3.2, .24), stuff, .08, turned(4) @ turned(-2, 'Y'))
        s.box((3.4, 2.7, 4), (.5, .1, 5.4), 'black')
    else:
        cornice(s, 6, 3.1, 7.4, stuff)
    s.block((3, 1.6, 4.1), (.18, 2.3, 6), stuff, .03)
    for z in (3, 4.7, 6):
        s.block((1.55, 1.7, z), (2.6, 2.1, .14), stuff, .03)
    if broken:
        door = Leaf(s, (-.4, -.1, 0), turned(-20) @ turned(-14, 'X'))
        drawer_at = (4.4, -1.4, .55)
    else:
        door = Leaf(s, (5.5, .1, 1.3), turned(-70))
        drawer_at = (3, .1, .95)
        near = Leaf(s, (.5, .16, 1.3), turned(0))
        glazed(near, 2.4, 5.9, stuff, (2, 5), None, -1)
    door.block((1.25, 0, 2.95), (2.5, .2, 5.9), stuff, .06)
    door.block((1.25, -.12, 2.95), (1.9, .06, 5.1), 'mirror_green' if broken else 'mirror', .02)
    if broken:
        for x in (-1.05, 1.05):
            s.block((drawer_at[0] + x, drawer_at[1], .4), (.14, 1.7, .8), stuff, .03)
        for y in (-.85, .85):
            s.block((drawer_at[0], drawer_at[1] + y, .4), (2.2, .14, .8), stuff, .03)
        s.box((drawer_at[0], drawer_at[1], .08), (2.1, 1.7, .08), dark)
    else:
        drawer(s, (3, .18, .95), (2.4, .6), stuff)
        oddments(s, .8, 2.6, 1.6, 3.1, 3)


@model(('glass_cupboard', False), ('glass_cupboard_broken', True))
def glass_cupboard(s, broken):
    """A tall narrow cupboard with a door of small panes over a chest that spreads to its feet: 5, 2 and 9."""
    s.foot = (2.5, 1)
    stuff = 'wood_khaki'
    rings = [s.add((2.5 + x * w, 1 + y * d, z) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))) for z, w, d in ((.35, 2.5, 1.1), (.8, 2.5, 1.1), (1.6, 2.3, 1), (2.7, 2.1, .95), (2.9, 2.1, .95))]
    for one, two in zip(rings, rings[1:]):
        for i in range(4):
            t = (i + 1) % 4
            s.face((one + i, one + t, two + t, two + i), stuff, [(s.points[c].z * .25, .5 * k) for c, k in ((one + i, 0), (one + t, 1), (two + t, 1), (two + i, 0))])
    s.face([rings[-1] + i for i in range(4)], stuff)
    for x in (.3, 4.7):
        for y in (.2, 1.9):
            s.block((x, y, .2), (.5, .4, .4), stuff, .12)
    for x in (1.4, 3.6):
        drawer(s, (x, -.02, 1.35), (1.8, 1), stuff)
    box_case(s, .5, 4.5, .2, 1.95, 2.9, 8.4, stuff, 'wood_dark')
    cornice(s, 5, 2.1, 8.4, stuff)
    if broken:
        s.block((2.4, 1, 6.6), (3.5, 1.5, .14), stuff, .03, turned(31, 'Y'))
        s.block((2.5, 1, 4.5), (3.6, 1.5, .14), stuff, .03, turned(-10, 'Y'))
        s.block((2.6, 1, 3.4), (3.4, 1.4, .14), stuff, .03, turned(6, 'Y'))
        for x in (.62, 4.38):
            s.block((x, .16, 5.6), (.26, .16, 5.4), stuff, .04)
    else:
        for z in (4.2, 5.5, 6.9):
            s.block((2.5, 1.1, z), (3.6, 1.4, .12), stuff, .03)
            oddments(s, 1, 4, 1.2, z + .06, 3)
        glazed(Leaf(s, (.7, .1, 3.1), turned(-14)), 3.5, 5.1, stuff, (3, 5), None, -1)


@model(('dresser_pale', 'fallen'), ('dresser_pale_shut', 'shut'))
def pale_dresser(s, state):
    """A high pale cupboard of two parts with glazed doors above: 6, 2 and 10. In one, a door has come off and leans before it."""
    s.foot = (3, 1)
    stuff = 'wood_bleached'
    s.block((3, 1, .25), (6.1, 2.2, .5), stuff, .1)
    box_case(s, .1, 5.9, .1, 2, .4, 4.1, stuff, 'wood_dark')
    s.block((3, .95, 4.25), (6.2, 2.3, .26), stuff, .08)
    box_case(s, .3, 5.7, .4, 2, 4.35, 9.4, stuff, 'wood_dark')
    cornice(s, 6, 2.1, 9.4, stuff)
    for z in (5.8, 7.4):
        s.block((3, 1.2, z), (5, 1.3, .14), stuff, .03)
        oddments(s, .8, 5.2, 1.3, z + .07, 4)
    for x, turn in ((.3, 0), (3.05, 0)):
        panelled(Leaf(s, (x, .02, .65), turned(-18 if state == 'shut' and x < 1 else turn)), 2.65, 3.2, stuff, -1)
    glazed(Leaf(s, (.45, .32, 4.6), turned(0)), 2.5, 4.6, stuff, (2, 4), 'glass_dirty', -1)
    if state == 'shut':
        glazed(Leaf(s, (3.05, .32, 4.6), turned(0)), 2.5, 4.6, stuff, (2, 4), 'glass_dirty', -1)
    else:
        glazed(Leaf(s, (4.4, -1.6, .05), turned(8) @ turned(-17, 'X')), 2.5, 4.6, stuff, (2, 4), 'glass_dirty', -1)
        s.block((4.6, -2.9, .1), (2.6, 1.7, .14), stuff, .04, turned(14))


@model(('dresser_bowed', True), ('dresser_bowed_bare', False))
def bowed_dresser(s, laden):
    """A dresser with a bowed chest of drawers, narrow doors above and an arch between them: 6, 2 and 8."""
    s.foot = (3, 1)
    stuff, back = 'wood_amber', 'wood_dark' if laden else 'wood_red'
    count = 14
    for z0, z1, bow in ((0, .4, .75), (.4, 3.1, .62), (3.1, 3.4, .8)):
        edge = [(6 * i / count, .55 - bow * math.sin(math.pi * i / count) ** .8) for i in range(count + 1)] + [(6, 2), (0, 2)]
        low, high = (s.add((x, y, z) for x, y in edge) for z in (z0, z1))
        for i in range(len(edge)):
            t = (i + 1) % len(edge)
            s.face((low + i, low + t, high + t, high + i), stuff, [(i * .1, z0 * .25), (i * .1 + .1, z0 * .25), (i * .1 + .1, z1 * .25), (i * .1, z1 * .25)], i < count)
        s.face([high + i for i in range(len(edge))], stuff, [(x * .25, y * .25) for x, y in edge])
    for z in (.95, 1.75, 2.55):
        for i in range(2, 12):
            x = 6 * (i + .5) / count
            y = .55 - .62 * math.sin(math.pi * (i + .5) / count) ** .8
            s.block((x, y - .02, z), (.44, .1, .66), stuff, .02, turned(-math.degrees(math.atan(.62 * math.cos(math.pi * (i + .5) / count) * math.pi / 6))))
        for x in (2.2, 3.8):
            s.stone((x, -.16, z), (.18, .2, .18), 'brass', 0, 1)
    box_case(s, .3, 5.7, .8, 2, 3.4, 7.3, stuff, back)
    for x in (.85, 5.15):
        s.block((x, .85, 5.35), (1, .3, 3.8), stuff, .05)
        s.block((x, .7, 5.35), (.66, .08, 3), back if not laden else stuff, .03)
    arch(s, 1.35, 4.65, .85, 7.1, .85, .3, stuff)
    s.rod([(1.35 + 3.3 * i / 12, .72, 7.4 + .85 * math.sin(math.pi * i / 12)) for i in range(13)], .1, stuff, 7)
    for x in (.8, 5.2):
        s.block((x, 1.3, 7.45), (1.6, 1.5, .26), stuff, .07)
    for z in (4.6, 5.9):
        s.block((3, 1.4, z), (3.4, 1, .12), stuff, .03)
    if laden:
        oddments(s, 1.6, 4.4, 1.3, 4.67, 5)
        oddments(s, 1.6, 4.4, 1.3, 5.97, 4)
        s.drum((2.6, 1, 3.4), [(0, .3), (.2, .6), (.5, .7), (.52, .62), (.2, .4)], 'cloth_blue', 16)


@model(('press_cupboard', True), ('press_cupboard_back', False))
def press_cupboard(s, broken):
    """A cupboard on turned feet with an arched head. Broken, its head is torn, its shelves have dropped and a door lies before it: 5, 2 and 7."""
    s.foot = (2.5, 1)
    stuff = 'wood_brown'
    for x in (.35, 4.65):
        for y in (.3, 1.7):
            s.drum((x, y, 0), [(0, .12), (.15, .2), (.35, .22), (.5, .12), (.7, .2), (.8, .2)], stuff, 10)
    box_case(s, .1, 4.9, .1, 1.95, .75, 5.9, stuff, 'wood_dark')
    s.block((2.5, 1, 3.4), (4.6, 1.7, .16), stuff, .03, turned(-7, 'Y') if broken else None)
    s.block((2.5, 1, 4.7), (4.6, 1.7, .16), stuff, .03, turned(12, 'Y') if broken else None)
    arch(s, .1, 4.9, 1.85, 5.9, .9, .2, stuff, .3, .62 if broken else None)
    if broken:
        panelled(Leaf(s, (.25, .02, .95), turned(0)), 2.2, 4.7, stuff, -1)
        s.block((3.8, -1.2, .95), (2, .16, 2.1), stuff, .04, turned(10) @ turned(-52, 'X'))
    else:
        for x in (.25, 2.55):
            panelled(Leaf(s, (x, .02, .95), turned(0)), 2.2, 4.7, stuff, -1)


@model(('armoire', 7, 3, 8, 'wood_amber'), ('small_cabinet', 4, 2, 7, 'wood_dark'), ('cupboard_smashed', 5, 2, 9, 'wood_red'))
def cabinet(s, wide, deep, high, stuff):
    """A closed cupboard of two storeys: an amber armoire, a small dark one, or one of red wood with its doors stove in."""
    s.foot = (wide / 2, deep / 2)
    smashed = stuff == 'wood_red'
    s.block((wide / 2, deep / 2, .25), (wide, deep, .5), stuff, .1)
    middle = high * (.08 if wide > 6 else .4)
    if middle > 1:
        s.block((wide / 2, deep / 2, middle / 2 + .3), (wide - .2, deep - .2, middle - .3), stuff, .08)
        s.block((wide / 2, deep / 2, middle + .2), (wide, deep, .2), stuff, .07)
        for x in (wide * .29, wide * .71):
            if smashed:
                s.box((x, .06, middle / 2 + .3), (wide * .3, .1, middle * .55), 'black')
                s.block((x, -.02, middle / 2 + .1), (.3, .1, middle * .6), stuff, .03, turned(s.chance.uniform(-20, 20), 'Y'))
            else:
                drawer(s, (x, .06, middle / 2 + .3), (wide * .4, middle * .5), stuff)
    low = middle + .3
    box_case(s, .15, wide - .15, .15, deep - .05, low, high - .4, stuff, 'wood_dark')
    half = wide / 2 - .3
    for side, x in enumerate((.28, wide / 2 + .02)):
        leaf = Leaf(s, (x, .12, low + .15), turned(0))
        if smashed:
            leaf.block((half * .3, 0, (high - low) * .42), (half * .5, .14, (high - low) * .8), stuff, .04)
            leaf.block((half * .8, 0, (high - low) * .3), (half * .3, .14, (high - low) * .5), stuff, .04, None)
        elif wide < 5:
            glazed(leaf, half, high - low - .8, stuff, (2, 3), 'glass_dirty', -1)
        else:
            panelled(leaf, half, high - low - .8, stuff, -1)
    if wide > 6:
        arch(s, 0, wide, .1, high - .5, .5, .3, stuff, .5)
    cornice(s, wide, deep, high - .45, stuff, .12)


# ---- bookcases ------------------------------------------------------------------------------------------------------------------

@model(('bookcase_wide', 'one'), ('bookcase_wide_vee', 'vee'), ('bookcase_wide_books', 'whole'))
def wide_bookcase(s, state):
    """A long bookcase of amber wood, whole, with a dropped shelf, or folded into a V: 11, 2 and 8."""
    s.foot = (5.5, 1)
    stuff = 'wood_amber'
    if state == 'vee':
        # Its head has gone and its two upper shelves lean together in the middle.
        for x, high in ((.15, 7.4), (10.85, 7.9)):
            s.block((x, 1, high / 2), (.3, 2, high), stuff, .05)
        s.box((5.5, 1.92, 2.6), (10.7, .12, 5.2), stuff)
        s.block((5.5, 1, .2), (10.6, 1.9, .3), stuff, .04)
        for x, tilt in ((2.9, 33), (8, -33)):
            s.block((x, 1, 3.1), (6, 1.8, .2), stuff, .04, turned(tilt, 'Y'))
        s.box((2.6, 1.9, 5.8), (5, .1, 2.6), stuff, turned(16, 'Y'))
        s.box((8.6, 1.9, 6.2), (4.6, .1, 2.8), stuff, turned(-14, 'Y'))
        book_heap(s, (5.4, .9, 2), 7, 1.1)
        book_heap(s, (9.4, .8, .4), 4, .7)
        return
    case(s, 11, 2, 7.8, stuff, (.3, 7.7), stuff, .3)
    s.block((5.5, .1, .3), (10.9, .2, .6), stuff, .05)
    s.block((5.5, 1, 5.7), (10.4, 1.8, .2), stuff, .04)
    if state == 'whole':
        for z in (2.2, 4):
            s.block((5.5, 1, z), (10.4, 1.8, .2), stuff, .04)
        books(s, 1.5, 5.4, 1, 5.8, 1.5)
        books(s, 7, 8.6, 1, 5.8, 1.4)
        books(s, 6, 9.8, 1, 4.1, 1.3, .8)
        books(s, 6.6, 9.4, 1, 2.3, 1.3, .8)
    else:
        for z, tilt in ((3.2, 11), (2, -13)):
            s.block((5.4, 1, z), (10.2, 1.8, .2), stuff, .04, turned(tilt, 'Y'))
        books(s, 6.4, 9.6, 1, 5.8, 1.6, .7)
        book_heap(s, (8.4, .9, 2.4), 8, 1.4)


@model(('glass_bookcase', 'whole'), ('glass_bookcase_dropped', 'dropped'), ('glass_bookcase_fallen', 'fallen'))
def glass_bookcase(s, state):
    """A long grey bookcase with glass in its ends: whole, with its shelves dropped, or with its head fallen in: 11, 2 and 8."""
    s.foot = (5.5, 1)
    stuff = 'wood_khaki'
    s.block((5.5, 1, .45), (11, 2, .9), stuff, .1)
    s.block((5.5, 1, .95), (11.2, 2.1, .16), stuff, .05)
    high = 7.2 if state != 'fallen' else 5.6

    def end(x, turn=None, long=high):
        frame = Leaf(s, (x, 0, .95), turn or turned(0))
        for y in (.2, 1.8):
            frame.block((0, y, (long - .95) / 2), (.4, .4, long - .95), stuff, .06)
        for z in (.2, long - 1.15):
            frame.block((0, 1, z), (.36, 1.4, .4), stuff, .05)
        frame.block((0, 1, (long - .95) / 2), (.05, 1.3, long - 1.6), 'glass_dirty', .01)

    end(.25)
    if state == 'fallen':
        end(10.2, turned(7, 'Y'), 8.6)
        s.block((5, 1, 5.9), (9.8, 2, .4), stuff, .1, turned(3, 'Y'))
        for z, tilt, x in ((2.7, -30, 5), (3.6, 30, 4.4)):
            s.block((x, 1.1, z), (6.6, 1.5, .18), stuff, .04, turned(tilt, 'Y'))
        book_heap(s, (6.6, .9, 3.6), 5, .8)
        return
    end(10.75)
    s.block((5.5, 1, 7.4), (11.2, 2.1, .5), stuff, .14)
    s.box((5.5, 1.9, 4), (10.4, .08, 6), 'wood_dark')
    if state == 'whole':
        for z in (2.6, 4.1, 5.7):
            s.block((5.5, 1.05, z), (10.2, 1.6, .16), stuff, .04)
        books(s, 2, 4.2, 1.1, 2.7, 1.2, .8)
        books(s, 2.6, 3.8, 1.1, 4.2, 1.2, .8)
        books(s, 7.6, 9, 1.1, 5.8, 1.2, .8)
    else:
        s.block((5.5, 1.05, 5.7), (10.2, 1.6, .16), stuff, .04, turned(2, 'Y'))
        for z, tilt in ((3, -21), (3.6, -17)):
            s.block((5.8, 1.05, z), (9.6, 1.6, .16), stuff, .04, turned(tilt, 'Y'))
        books(s, 6.6, 9.4, 1.1, 5.7, 1.2, .8)
        book_heap(s, (2.8, .9, 1.1), 7, 1.2)


@model(('bookcase_square', 'whole'), ('bookcase_square_dropped', 'dropped'), ('bookcase_square_fallen', 'fallen'))
def square_bookcase(s, state):
    """A square bookcase of orange wood: 7, 2 and 7."""
    s.foot = (3.5, 1)
    stuff = 'wood_orange'
    case(s, 7, 2, 6.8, stuff, (.25,), stuff, .28)
    s.block((3.5, .1, .25), (6.9, .2, .5), stuff, .05)
    s.block((3.5, 1, 6.85), (7.1, 2.1, .24), stuff, .06, turned(3, 'Y') if state == 'fallen' else None)
    if state == 'whole':
        for z in (2.4, 4.5):
            s.block((3.5, 1, z), (6.4, 1.8, .18), stuff, .04)
        books(s, .8, 2, 1, 2.5, 1.2)
        books(s, 2.6, 4.2, 1, 4.6, 1.5, .8)
        books(s, 5, 6, 1, 4.6, 1.2)
        s.block((3.4, .8, .75), (1.8, 1, .5), 'paint_green', .05, turned(6))
    elif state == 'dropped':
        s.block((3.5, 1, 2.4), (6.4, 1.8, .18), stuff, .04)
        s.block((3.5, 1, 4.9), (6.4, 1.8, .18), stuff, .04, turned(-9, 'Y'))
        books(s, 2, 4, 1, 4.7, 1.4, .9)
        books(s, .6, 1.8, 1, .35, 1.3)
        book_heap(s, (5.6, .9, 5.4), 3, .5)
    else:
        s.block((2.4, 1, 4.2), (4.2, 1.8, .18), stuff, .04)
        for x, z, tilt in ((4.6, 5, -40), (3.6, 2, -36)):
            s.block((x, 1, z), (6 if z < 4 else 4, 1.8, .18), stuff, .04, turned(tilt, 'Y'))
        books(s, 2.6, 4, 1, 4.3, 1.2)
        book_heap(s, (5.2, .9, .5), 5, .8)
        book_heap(s, (1.4, .9, .4), 4, .5)


@model(('bookstand', 'whole'), ('bookstand_dropped', 'dropped'), ('bookstand_bare', 'bare'))
def bookstand(s, state):
    """Open shelves between two boards cut into waves, without a back: 8, 1 and 8."""
    s.foot = (4, .5)
    stuff = 'wood_brown'
    for x, share in ((.12, .74 if state != 'whole' else .96), (7.88, 1)):
        parts = 26
        grid = []
        for i in range(parts + 1):
            z = 7.9 * share * i / parts
            bulge = .16 * math.cos(z * math.pi / .95)
            grid.append([(x, .16 - bulge, z), (x, .5, z), (x, .84 + bulge, z)])
        s.sheet(grid, .22, stuff)
    levels = {'whole': (.4, 2, 3.7, 5.4, 7.2), 'dropped': (.4, 2, 3.7), 'bare': (.4, 2)}[state]
    for z in levels:
        s.block((4, .5, z), (7.6, .96, .18), stuff, .04)
    s.block((4, .92, 1.2), (.3, .12, 1.4), stuff, .03)
    if state != 'whole':
        s.block((4, .5, 6.6), (8.6, .9, .18), stuff, .04, turned(-34, 'Y'))
        s.rod([(.5, .5, 5.1), (1.4, .4, 5.5), (1.7, .5, 5.3)], .2, 'cloth_blue', 7)
    if state == 'dropped':
        s.block((6, .5, 5.5), (3.8, .9, .18), stuff, .04, turned(5, 'Y'))
        books(s, 5, 7, .5, 5.5, 1.3)
    elif state == 'bare':
        s.block((4.5, .5, 4.2), (8, .9, .18), stuff, .04, turned(-52, 'Y'))
        book_heap(s, (5.6, .5, 2.2), 9, 1.1)
    if state != 'bare':
        for z, x0, x1 in ((2.1, 1.6, 3.4), (3.8, 4.4, 6.2), (3.8, 1.4, 2.4), (.5, 5, 6.6)):
            books(s, x0, x1, .5, z, 1.2, .9)
        if state == 'whole':
            books(s, 3.6, 5.4, .5, 5.5, 1.3)
            books(s, .6, 1.8, .5, 7.3, .9)


# ---- desks ------------------------------------------------------------------------------------------------------------------------

@model()
def old_desk(s):
    """A great wooden desk on two chests of drawers, its leather top worn: 7, 4 and 4."""
    s.foot = (3.5, 2)
    stuff = 'wood_khaki'
    s.block((3.5, 2, 3.78), (7.1, 4.1, .3), stuff, .09)
    s.box((3.5, 2, 3.94), (6.3, 3.3, .03), 'leather_olive')
    s.block((3.5, 2, 3.45), (6.8, 3.8, .4), stuff, .05)
    for x in (1.1, 5.9):
        s.block((x, 2, .2), (2.2, 3.9, .4), stuff, .09)
        s.block((x, 2, 1.85), (2, 3.7, 3), stuff, .05)
        for z in (.85, 1.8, 2.75):
            drawer(s, (x, .12, z), (1.7, .82), stuff)
    drawer(s, (3.5, .1, 3.42), (2.5, .5), stuff)
    s.box((3.5, 3.6, 2), (2.8, .14, 2.9), stuff)


@model()
def night_stand(s):
    """A squat olive cupboard on clawed feet, its door ajar under a drawer: 5, 4 and 6."""
    s.foot = (2.5, 2)
    stuff = 'wood_khaki'
    for x in (.6, 4.4):
        for y in (.5, 3.5):
            s.stone((x, y, .4), (1, 1, .9), stuff, .12, 2, foot=0)
            s.block((x, y, .85), (.8, .8, .5), stuff, .14)
    box_case(s, .3, 4.7, .3, 3.8, .9, 4, stuff, 'wood_dark')
    s.block((2.5, 2.05, 4.7), (4.5, 3.6, 1.4), stuff, .07)
    drawer(s, (2.5, .22, 4.7), (3.9, 1.1), stuff)
    s.block((2.5, 2, 5.55), (5, 4, .34), stuff, .12)
    s.block((2.5, 2, 5.8), (4.6, 3.6, .16), stuff, .06)
    panelled(Leaf(s, (4.45, .3, 1.15), turned(180 + 24)), 3.9, 2.6, stuff)
    for x in (.4, 4.6):
        s.drum((x, .35, 1), [(0, .2), (.3, .2), (.4, .13), (2.4, .13), (2.6, .2), (2.9, .2)], stuff, 10)
