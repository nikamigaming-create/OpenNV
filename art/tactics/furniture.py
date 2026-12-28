"""What people of Fallout Tactics live among: drums, crates, tables, stools, pots, beds on the floor, fires, wire and power poles."""
import math

from mathutils import Vector

from landmarks import around, hanging, on_ring
from scenery import coil, model
from shapes import turned


# ---- things that hold something --------------------------------------------------------------------------------------

DRUM = [(0, 1.18), (.05, 1.26), (.16, 1.26), (.2, 1.2), (1.24, 1.2), (1.3, 1.28), (1.42, 1.28), (1.48, 1.2), (2.52, 1.2), (2.58, 1.28), (2.7, 1.28), (2.76, 1.2), (3.74, 1.2), (3.78, 1.27), (3.95, 1.27), (3.96, 1.16), (3.84, 1.15), (3.83, .02)]


def drum(s, foot, paint, bare, turn=None):
    """A drum with two swages and a rim, its bungs in the lid and its paint gone in places."""
    foot, turn = Vector(foot), turn or turned(0)
    s.drum(foot, DRUM, paint, 22, turn)
    for spot, wide in (((.5, .4, 3.83), .2), ((-.5, -.6, 3.83), .12)):
        s.drum(foot + turn @ Vector(spot), [(0, wide), (.09, wide * .9)], bare, 8, turn)
    for _ in range(5):
        angle, high = s.chance.uniform(0, math.tau), s.chance.uniform(.5, 3.4)
        s.box(foot + turn @ Vector(on_ring((0, 0), angle, 1.195, high)), (.05, s.chance.uniform(.3, .6), s.chance.uniform(.2, .5)), bare, turn @ turned(math.degrees(angle)))


@model(('oil_drum_rusty', 'rust', 'rust_dark'), ('oil_drum_ochre', 'drum_ochre', 'rust'), ('oil_drum_pale', 'paint_pale', 'steel_rusty'))
def oil_drum(s, paint, bare):
    """One dented drum: 3, 3 and 4."""
    drum(s, (1.5, 1.5, 0), paint, bare)


@model()
def drums_three(s):
    """A red drum and a rusted one, and a pale one fallen over before them: 6, 7 and 4."""
    drum(s, (2, 5.5, 0), 'rust_red', 'rust_dark')
    drum(s, (4.7, 3.5, 0), 'rust_dark', 'rust')
    drum(s, (.3, 3.5, 1.28), 'paint_pale', 'steel_rusty', turned(-45) @ turned(90, 'Y'))


@model()
def drums_two(s):
    """A bent pale drum, and an ochre one lying beside it in what ran out: 6, 6 and 4."""
    drum(s, (1.6, 4.2, 0), 'paint_pale', 'rust_dark', turned(5, 'X'))
    drum(s, (4.4, 5, 1.28), 'drum_ochre', 'rust', turned(4) @ turned(90, 'X'))
    for _ in range(9):
        size = s.chance.uniform(.25, .6)
        s.stone((s.chance.uniform(3.4, 5.6), s.chance.uniform(.1, .9), .05), (size * 1.4, size, size * .5), 'drum_ochre', .3, 1, foot=0)


@model()
def slat_crate(s):
    """An open crate of thin slats: 3, 3 and 2."""
    for x in (.25, 2.75):
        for y in (.25, 2.75):
            s.box((x, y, 1), (.24, .24, 2), 'wood_grey')
    for z in (.22, 1, 1.78):
        for side in (.12, 2.88):
            s.box((1.5, side, z), (2.96, .1, .38), 'wood_grey', turned(s.chance.uniform(-2, 2), 'Y'))
            s.box((side, 1.5, z), (.1, 2.7, .38), 'wood_grey', turned(s.chance.uniform(-2, 2), 'X'))
    for at in range(5):
        s.box((.4 + at * .55, 1.5, .1), (.45, 2.6, .1), 'wood_grey')


@model(('clay_jar', 4, 1, 'clay_red'), ('clay_jug', 2, .72, 'clay_red'), ('clay_urn', 3, .92, 'clay_pale'))
def clay_pot(s, high, wide, stuff):
    """A pot thrown on a wheel, open above."""
    outside = [(0, .52), (.06, .56), (.24, .84), (.48, 1), (.68, .92), (.82, .62), (.88, .54), (.95, .6), (1, .66)]
    s.drum((1, 1, 0), [(h * high, r * wide) for h, r in outside] + [(high * .985, .56 * wide), (high * .88, .44 * wide), (high * .72, .5 * wide)], stuff, 18)
    s.drum((1, 1, high * .725), [(0, .49 * wide), (.02, .48 * wide)], 'black', 18)


# ---- tables and seats --------------------------------------------------------------------------------------------------

@model(('table_low', 9, 5, 3, 'wood_brown'), ('table_big', 8, 5, 4, 'wood'), ('table_square', 8, 7, 3, 'wood', 'cups'), ('table_work', 8, 4, 4, 'wood_grey', 'bowl'),
       ('table_green', 7, 4, 3, 'wood_olive', 'bowl'), ('table_tin', 5, 3, 3, 'steel_rusty', 'cups'))
def plank_table(s, wide, deep, high, stuff, load=None):
    """A table of boards on four legs."""
    boards = round(deep / .85)
    for at in range(boards):
        long = wide - s.chance.uniform(0, .3)
        s.box((wide / 2, (at + .5) * deep / boards, high - .12), (long, deep / boards - .04, .22), stuff, turned(s.chance.uniform(-.4, .4)))
    for x in (.45, wide - .45):
        for y in (.4, deep - .4):
            s.box((x, y, high / 2 - .12), (.42, .42, high - .24), stuff)
        s.box((x, deep / 2, high - .45), (.2, deep - .9, .4), stuff)
    for y in (.4, deep - .4):
        s.box((wide / 2, y, high - .45), (wide - .9, .2, .4), stuff)
    if load == 'bowl':
        s.drum((wide * .68, deep * .5, high), [(0, .2), (.1, .4), (.45, .72), (.5, .66), (.14, .3)], 'leather_dark', 14)
    if load:
        for x, y in ((.3, .4), (.42, .6)):
            s.drum((wide * x, deep * y, high), [(0, .2), (.1, .12), (.2, .12), (.35, .34), (.75, .32), (.76, .24), (.4, .22)], 'leather_dark', 12)


@model()
def bar_table(s):
    """A round table top on a turned leg: 6, 6 and 5."""
    s.drum((3, 3, 4.55), [(0, 2.75), (.08, 2.95), (.28, 2.95), (.32, 2.88)], 'wood_grey', 28)
    s.drum((3, 3, 0), [(0, 1.75), (.12, 1.8), (.3, 1.3), (.6, .5), (1.2, .34), (2, .55), (2.6, .36), (3.8, .3), (4.4, .6), (4.56, .9)], 'steel_rusty', 16)


@model()
def round_stool(s):
    """A round seat on three splayed legs: 2, 2 and 3."""
    s.drum((1, 1, 2.6), [(0, .78), (.06, .86), (.24, .86), (.3, .8)], 'wood', 16)
    for angle in around(3, .4):
        s.rod([on_ring((1, 1), angle, .45, 2.65), on_ring((1, 1), angle, .95)], [.14, .11], 'wood', 6)
    for angle in around(3, .4):
        s.rod([on_ring((1, 1), angle, .72, 1.2), on_ring((1, 1), angle + math.tau / 3, .72, 1.2)], .06, 'wood', 5)


@model()
def block_seat(s):
    """A short bench of one thick board: 3, 1 and 1."""
    s.box((1.5, .5, .82), (3, 1, .3), 'wood_brown')
    for x in (.4, 2.6):
        s.box((x, .5, .34), (.4, .9, .68), 'wood_brown')


@model(('sleeping_mat_a',), ('sleeping_mat_b',))
def sleeping_mat(s):
    """A blanket laid on the ground, rucked and turned up at its head: 10, 4 and 1."""
    phase = s.chance.uniform(0, 6)
    rows = []
    for r in range(8):
        rows.append([(10 * c / 26 + .12 * math.sin(r * 1.3 + phase), 4 * r / 7 + .16 * math.sin(c * .7 + phase),
                      .12 + .1 * abs(math.sin(c * .9 + phase + r * .2)) + (.32 if 17 < c < 23 else 0) * (.6 + .4 * math.sin(r + phase))) for c in range(27)])
    s.sheet(rows, .1, 'cloth_white' if phase > 3 else 'cloth')


# ---- fire, wire and power -----------------------------------------------------------------------------------------------

@model(('fire_ring', 5.6, False), ('fire_ring_pot', 4.6, True))
def fire_ring(s, wide, pot):
    """A ring of rounded stones round embers. One has a kettle over it."""
    middle = (3, 3)
    count = round(wide * 2.9)
    for layer in range(2):
        for angle in around(count, layer * math.pi / count):
            s.stone(on_ring(middle, angle, wide / 2 - .55, .35 + layer * .62), (1.05, 1.15, .82), 'stone_tan', .1, 2, foot=0)
    s.drum((*middle, 0), [(.02, wide / 2 - .9), (.5, wide / 2 - .95)], 'char', 18)
    for _ in range(22):
        size, angle, reach = s.chance.uniform(.3, .6), s.chance.uniform(0, math.tau), s.chance.uniform(0, wide / 2 - 1.2)
        s.stone(on_ring(middle, angle, reach, .55), (size, size, size * .8), 'char' if s.chance.random() < .75 else 'flame_edge', .3, 1)
    if pot:
        for side in (-1, 1):
            s.rod([(3 + side * 1.9, 3, 0), (3 + side * 1.9, 3, 4.6)], .11, 'iron', 6)
        s.rod([(.8, 3, 4.5), (5.2, 3, 4.5)], .1, 'iron', 6)
        s.rod([(3, 3, 4.5), (3, 3, 3.5)], .04, 'iron', 4)
        s.drum((3, 3, 2.1), [(0, .5), (.2, .75), (1, .7), (1.15, .78), (1.3, .72), (1.25, .55)], 'steel_dark', 14)


@model(('wire_coil_a',), ('wire_coil_b',))
def wire_coil(s):
    """A run of barbed wire pulled out over the ground: 12, 3 and 4."""
    coil(s, (.6, 1.5, 1.62), (11.4, 1.5, 1.62), 1.6, 10, 12)


def yoke(s, high):
    """The bent cross arm of a power pole with its insulators."""
    middle = Vector((3.4, .5, high))
    arm = [middle + Vector((x, 0, z)) for x, z in ((-3.4, -1.6), (-1.8, -.4), (0, 0), (1.8, -.4), (3.4, -1.6))]
    s.rod(arm, .13, 'steel', 6)
    for x in (-1.7, 1.7):
        s.rod([middle + Vector((0, 0, -4)), middle + Vector((x, 0, -.4))], .1, 'steel', 5)
        s.rod([middle + Vector((0, 0, -4.4)), middle + Vector((x * .7, 0, -4.9)), middle + Vector((x * .7, 0, -5.6))], .07, 'steel', 5)
    for end in (arm[0], arm[2], arm[4]):
        s.drum(end - Vector((0, 0, 1.2)), [(0, .1), (.15, .24), (.3, .12), (.45, .24), (.6, .12), (.75, .24), (.9, .1), (1.2, .06)], 'porcelain_grey', 9)
    return arm


@model(('power_pole', False), ('power_pole_torn', True))
def power_pole(s, torn):
    """A tapered pole of dark timber under a bent steel arm: 26 high. A torn one trails its wires."""
    s.rod([(3.4, .5, 0), (3.4, .5, 22.6)], [.62, .36], 'wood_dark', 10)
    arm = yoke(s, 26)
    s.box((3.4, -.1, 9), (.5, .1, .4), 'sign_yellow')
    if torn:
        for end, foot in ((arm[0], (-.6, -1.6, 0)), (arm[2], (4.6, -1.2, 5)), (arm[4], (8.2, 1.6, 0))):
            start = end - Vector((0, 0, 1.2))
            path = [start, start + Vector((.4, .2, -4)), start.lerp(Vector(foot), .55), start.lerp(Vector(foot), .8) + Vector((.3, -.2, 0)), Vector(foot)]
            s.rod(path, .05, 'black', 4)
            if foot[2] == 0:
                s.rod([foot, Vector(foot) + Vector((1.5, -.6, .05)), Vector(foot) + Vector((3, .2, .05))], .05, 'black', 4)


@model()
def power_pole_fallen(s):
    """A power pole that lies on the ground, held up a little by its arm: 24, 4 and 10."""
    power_pole(s, False)
    for at, point in enumerate(s.points):
        s.points[at] = turned(-86, 'Y') @ Vector((point.x - 3.4, point.y, point.z))
    turn = turned(70, 'X')
    s.points = [turn @ p for p in s.points]
    low = min(p.z for p in s.points)
    s.points = [p - Vector((0, 0, low)) for p in s.points]
    end = min(s.points, key=lambda p: p.x)
    s.rod([(end.x + 2, 0, .06), (end.x + .5, 1.6, .06), (end.x + 1.8, 2.6, .06), (end.x + 3, 1.4, .06)], .05, 'black', 4)


@model()
def power_pole_old(s):
    """A rough old pole, its short cross arms broken and hung with insulators, dry grass at its foot: 20 high."""
    s.rod([(2, 1.2, 0), (2.06, 1.2, 10), (2, 1.2, 20)], [.62, .55, .48], 'wood_grey', 9)
    for z, lean, wide in ((18, 5, 3.6), (16.2, -8, 4), (14.8, 14, 2.6)):
        turn = turned(lean, 'Y')
        s.box((2, .55, z), (wide, .34, .5), 'wood_grey', turn)
        s.box((2, 1.85, z), (wide * .8, .3, .45), 'wood_grey', turn)
        for x in (-wide * .42, wide * .42):
            s.drum(Vector((2, .5, z)) + turn @ Vector((x, 0, .2)), [(0, .1), (.2, .32), (.4, .36), (.6, .2)], 'porcelain', 9)
    s.drum((3.2, .2, 15), [(0, .5), (.12, .85), (.5, .85), (.62, .5)], 'porcelain_grey', 12, turned(80, 'X'))
    s.rod(hanging((3.4, .5, 17.8), (2.4, .4, 14.8), .8), .05, 'black', 4)
    for _ in range(26):
        angle = s.chance.uniform(0, math.tau)
        foot = on_ring((2, 1.2), angle, s.chance.uniform(.5, 1.3))
        s.rod([foot, foot + Vector((math.cos(angle) * .3, math.sin(angle) * .3, s.chance.uniform(.7, 1.6)))], [.05, .01], 'dry_leaf', 3)
