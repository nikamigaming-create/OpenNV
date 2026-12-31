"""The single things people put up in Fallout Tactics: shrines, a graveyard, a mine, pump houses, hooks and signs."""
import math

import bpy
from mathutils import Vector

from scenery import model
from shapes import turned


def around(count, start=0.0):
    return [start + math.tau * at / count for at in range(count)]


def on_ring(middle, angle, reach, high=0.0):
    return Vector((middle[0] + math.cos(angle) * reach, middle[1] + math.sin(angle) * reach, high))


def branch(s, start, end, thick, stuff='bark', spurs=3):
    """A crooked dead branch with short broken spurs."""
    start, end = Vector(start), Vector(end)
    path = [start.lerp(end, at / 5) + Vector([s.chance.uniform(-.16, .16) if 0 < at < 5 else 0 for _ in range(3)]) for at in range(6)]
    s.rod(path, [thick * (1 - at * .09) for at in range(6)], stuff, 6)
    for _ in range(spurs):
        root = path[s.chance.randint(1, 5)]
        tip = root + Vector((s.chance.uniform(-1, 1), s.chance.uniform(-1, 1), s.chance.uniform(.1, .9))) * 1.1
        s.rod([root, root.lerp(tip, .5) + Vector((0, 0, .08)), tip], [thick * .5, thick * .35, thick * .12], stuff, 5)


def lettering(s, text, middle, high, stuff, deep=.1):
    """Raised letters that look along -Y."""
    curve = bpy.data.curves.new('letters', 'FONT')
    curve.body, curve.size, curve.align_x, curve.align_y, curve.extrude = text, high, 'CENTER', 'CENTER', deep / 2
    curve.resolution_u = 2
    thing = bpy.data.objects.new('letters', curve)
    bpy.context.collection.objects.link(thing)
    mesh = thing.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    first = s.add(Vector(middle) + Vector((v.co.x, -v.co.z, v.co.y)) for v in mesh.vertices)
    for face in mesh.polygons:
        s.face([first + corner for corner in face.vertices], stuff)
    bpy.data.objects.remove(thing)


def chain(s, path, thick, stuff='iron'):
    """Links along a line, every second one turned by a quarter."""
    path = [Vector(point) for point in path]
    for one, two in zip(path, path[1:]):
        links = max(1, round((two - one).length / (thick * 5)))
        for at in range(links):
            a, b = one.lerp(two, at / links), one.lerp(two, (at + 1.25) / links)
            way = (b - a).normalized()
            side = way.cross(Vector((0, 0, 1)) if abs(way.z) < .9 else Vector((1, 0, 0))).normalized()
            side = way.cross(side) if at % 2 else side
            for edge in (-1, 1):
                s.rod([a, a.lerp(b, .5) + side * thick * 1.1 * edge, b], thick * .5, stuff, 4)


def hanging(start, end, sag, steps=8):
    start, end = Vector(start), Vector(end)
    return [start.lerp(end, t / steps) - Vector((0, 0, sag * 4 * t / steps * (1 - t / steps))) for t in range(steps + 1)]


# ---- heaps ---------------------------------------------------------------------------------------------------------

@model(('red_rubble_a', 6, 4, 4, 'rock_red'), ('red_rubble_b', 16, 5, 3.4, 'rock_red'), ('red_rubble_c', 13, 7, 4.4, 'rock_red'), ('cave_fall_a', 6, 4, 3.6, 'stone_cave'), ('cave_fall_b', 16, 5, 5, 'stone_cave'))
def rubble(s, long, deep, high, stuff, clods=5):
    """Clods and stones slid down from a wall. The heaps in caves have broken timber in them."""
    middle = Vector((long / 2, deep / 2, 0))
    s.stone((long / 2, deep / 2, 0), (long * .78, deep * .82, high * 1.35), stuff, .5, 3, foot=0)
    for _ in range(int(long * deep * clods)):
        share, angle = s.chance.random() ** .6, s.chance.uniform(0, math.tau)
        size = s.chance.uniform(.35, 1)
        spot = middle + Vector((math.cos(angle) * share * long * .47, math.sin(angle) * share * deep * .46, max(size * .2, high * .82 * (1 - share ** 1.4))))
        s.stone(spot, (size * 1.2, size, size * .85), stuff if s.chance.random() < .8 else 'soil', .35, 1, foot=0)
    if stuff == 'stone_cave':
        for at in range(3 if long < 10 else 8):
            spot = (s.chance.uniform(long * .15, long * .85), s.chance.uniform(.8, deep - .8), s.chance.uniform(high * .4, high * .8))
            s.box(spot, (s.chance.uniform(3, 5), .6, .4), 'wood_grey', turned(s.chance.uniform(0, 180)) @ turned(s.chance.uniform(-35, 35), 'Y'))


@model()
def open_grave(s):
    """A grave dug out and left open: 6 wide and 12 long. The hole is a dark floor within a rim, since the land is not cut."""
    s.box((3, 6, .04), (3.6, 9, .06), 'char')
    for at in range(46):
        t = at / 46 * 4
        side, along = int(t), t % 1
        x, y = [(1 + 4 * along, 1.2), (5, 1.2 + 9.6 * along), (5 - 4 * along, 10.8), (1, 10.8 - 9.6 * along)][side]
        size = s.chance.uniform(.9, 1.5)
        s.stone((x, y, .1), (size * (1.1 if side % 2 == 0 else .9), size, .75), 'stone_tan' if at % 4 else 'soil', .3, 1, foot=0)


@model()
def bomb_hole(s):
    """Ground torn open by a bomb that lies in it still, among boards thrown on end: 10, 10 and 4."""
    s.drum((5, 5, 0), [(.02, 2.6), (.06, 2.5)], 'char', 20)
    for angle in around(34):
        size = s.chance.uniform(.5, 1.5)
        s.stone(on_ring((5, 5), angle, s.chance.uniform(2.3, 4.2), size * .1), (size * 1.3, size, size * .6), 'stone_tan', .3, 1, foot=0)
    for at in range(13):
        angle = at * 2.4
        foot = on_ring((5, 5), angle, s.chance.uniform(.3, 1.9))
        s.box(foot + Vector((0, 0, 1.5)), (.62, .16, s.chance.uniform(2.6, 4.4)), 'wood_grey', turned(math.degrees(angle)) @ turned(s.chance.uniform(5, 45), 'Y'))
    s.drum((5.4, 4.2, .9), [(0, .1), (.6, .5), (2.2, .55), (3, .3), (3.1, .55), (3.6, .55)], 'olive', 12, turned(205, 'X'))


# ---- the graveyard -------------------------------------------------------------------------------------------------

def blocks(s, x0, x1, z0, z1, y, chance):
    """Dressed stones that show where the facing has come off."""
    row, z = 0, z0
    while z < z1 - .4:
        x = x0 + (row % 2) * .8
        while x < x1 - .5:
            if s.chance.random() < chance:
                s.box((min(x + .78, x1 - .5), y - s.chance.uniform(.1, .4), z + .55), (1.5, 1, 1.05), 'stone_pale', turned(s.chance.uniform(-2, 2)), .95)
            x += 1.6
        z, row = z + 1.12, row + 1


def column(s, x, y, high, broken=False):
    profile = [(0, 1.25), (2.6, 1.25), (2.7, 1.4), (3, 1.4), (3.1, 1)]
    profile += [(high, .95), (high + .1, .3)] if broken else [(high - 2, .92), (high - 1.7, 1.15), (high - .6, 1.4), (high - .5, 1.55), (high, 1.5)]
    s.drum((x, y, 0), profile, 'stone_olive', 16)
    if not broken:
        for side in (-1, 1):
            s.rod([(x + side * 1.35, y - 1.2, high - 1.3), (x + side * 1.35, y + 1.2, high - 1.3)], .55, 'stone_olive', 10)


@model()
def crypt_wall(s):
    """A long wall of a crypt with half columns, broken down at one end: 24, 3 and 14."""
    heads = [6, 5.4, 7.2, 7, 8.4, 9.6] + [13.4] * 18
    for at, head in enumerate(heads):
        s.box((at + .5, 1.9, head / 2), (1, 1.5, head), 'stone_olive')
    s.box((14.8, 1.9, 13.5), (18.4, 2.1, .8), 'stone_pale')
    s.box((12, 1.55, .9), (24, 1.9, 1.8), 'stone_olive')
    blocks(s, 1, 9, 1.8, 7, 1.2, .85)
    blocks(s, 13, 21, 2.4, 8, 1.2, .5)
    column(s, 1.3, 1.6, 5.4, True)
    s.rod([(1.3, 1.6, 5), (1.35, 1.6, 8)], .2, 'rust_dark', 6)
    column(s, 11, 1.5, 13.6)
    column(s, 22.6, 1.5, 13.6)


@model()
def crypt_front(s):
    """The front of a crypt with a barred door, steps and a gable in relief: 19, 4 and 14."""
    for x0, x1 in ((0, 6.2), (11.4, 19)):
        for at in range(int(x1 - x0)):
            width = (x1 - x0) / int(x1 - x0)
            x = x0 + (at + .5) * width
            gone = x > 12.4 and x < 15.6
            if gone:
                s.box((x, 2.8, 1.8), (width, 1.4, 3.6), 'stone_olive')
                s.box((x, 2.8, 11.2), (width, 1.4, 5.6), 'stone_olive')
            else:
                s.box((x, 2.8, 7), (width, 1.4, 14), 'stone_olive')
    s.box((8.8, 2.8, 11.6), (5.4, 1.4, 4.8), 'stone_olive')
    for z, high in ((13.7, .6), (12.9, .25)):
        s.box((9.5, 2.5, z), (19, 2.1 if high > .5 else 1.7, high), 'stone_pale')
    for side in (-1, 1):
        s.box((9.5 + side * 9.2, 2.3, 7), (.6, 1.9, 13.6), 'stone_pale')
        s.box((8.8 + side * 2.1, 2.05, 10.4), (4.6, .5, .5), 'stone_pale', turned(side * 24, 'Y'))
        column(s, 8.8 + side * 3.1, 1.9, 9.2)
    for at in range(46):
        x, z = s.chance.uniform(1.2, 17.8), s.chance.uniform(9.9, 12.5)
        if abs(x - 8.8) > 4.2 or z > 11.6:
            turn = s.chance.uniform(0, math.tau)
            s.rod([(x + math.cos(turn + a * .9) * (.2 + a * .1), 2.06, z + math.sin(turn + a * .9) * (.2 + a * .1)) for a in range(6)], .1, 'stone_pale', 4)
    for at in range(6):
        s.rod([(7 + at * .72, 2.7, .9), (7 + at * .72, 2.7, 9.2)], .12, 'rust_dark', 6)
    for z in (2.2, 7.6):
        s.box((8.8, 2.7, z), (4.4, .3, .3), 'rust_dark')
    s.box((7.2, 2.4, 5.2), (.8, .4, 1.4), 'rust_dark')
    s.box((8.8, .9, .4), (6, 1.8, .8), 'stone_pale')
    s.box((8.8, 1.4, 1.1), (5, 1.2, .7), 'stone_pale')
    blocks(s, .6, 5.4, 2, 8.6, 2.1, .8)
    blocks(s, 13, 18.4, 1.4, 6.4, 2.1, .65)
    for _ in range(12):
        size = s.chance.uniform(.3, .8)
        s.stone((s.chance.uniform(5, 13), s.chance.uniform(-.2, .9), size * .2), (size, size, size * .7), 'stone_pale', .2, 1, foot=0)


@model()
def crypt_roof(s):
    """The low gabled roof of a crypt, one end of it broken away: 24, 24 and 8."""
    ridge = 7.6
    for side in (-1, 1):
        for at in range(12):
            for row in range(8):
                worn = at < 4 and s.chance.random() < (4 - at) * .22 + (.25 if row > 5 else 0)
                if worn:
                    continue
                low, high = row / 8, (row + 1) / 8
                ends = [Vector((at * 2 + dx, 12 + side * 12 * (1 - t), ridge * t)) for dx, t in ((0, low), (2, low), (2, high), (0, high))]
                centre = sum(ends, Vector()) / 4
                s.box(centre, (2, math.hypot(1.5, ridge / 8) + .02, .5), 'stone_olive' if (at + row) % 5 else 'stone_tan', turned(-side * math.degrees(math.atan2(ridge, 12)), 'X'))
        for at in range(5):
            s.rod([(s.chance.uniform(.4, 6), 12 + side * (12 - at * 2), ridge * at / 6), (s.chance.uniform(2, 9), 12 + side * (12 - at * 2), ridge * at / 6)], .16, 'rust_dark', 5)
    s.rod([(4, 12, ridge + .2), (24, 12, ridge + .2)], .5, 'stone_pale', 8)
    first = s.add([(23.4, .8, 0), (23.4, 23.2, 0), (23.4, 12, ridge - .2)])
    s.face((first, first + 1, first + 2), 'stone_olive', [(0, 0), (5.6, 0), (2.8, 1.8)])
    for side in (-1, 1):
        s.box((23.7, 12 + side * 6, ridge / 2 + .1), (.7, 14.2, .7), 'stone_pale', turned(-side * math.degrees(math.atan2(ridge, 12)), 'X'))
    for at in range(30):
        y = s.chance.uniform(4, 20)
        z = s.chance.uniform(.6, max(.7, ridge * (1 - abs(y - 12) / 12) - 1))
        turn = s.chance.uniform(0, math.tau)
        s.rod([(23.5, y + math.cos(turn + a) * (.2 + a * .1), z + math.sin(turn + a) * (.2 + a * .1)) for a in range(6)], .11, 'stone_pale', 4)
    s.points = [turned(-90) @ p for p in s.points]


@model()
def cemetery_sign(s):
    """The wrought iron sign over the graveyard gate: 24 wide, 12 high. It hangs between two posts, so its foot is empty."""
    s.box((12, .5, 4.2), (24, .5, .5), 'rust_dark')
    s.box((12, .5, 5), (20, .3, .3), 'rust_dark')
    for at in range(150):
        x = s.chance.uniform(1.6, 22.4)
        top = 5 + 5.4 * (1 - abs(x - 12) / 11) ** .8
        z = s.chance.uniform(5, max(5.2, top))
        turn, way = s.chance.uniform(0, math.tau), s.chance.choice((-1, 1))
        s.rod([(x + math.cos(turn + way * a * .95) * (.75 - a * .1), .5, z + math.sin(turn + way * a * .95) * (.75 - a * .1)) for a in range(7)], .1, 'rust_dark', 4)
    for x, high in ((12, 12), (6, 8.6), (18, 8.6)):
        s.rod([(x, .5, 5), (x, .5, high)], .16, 'rust_dark', 6)
        for side in (-1, 1):
            s.rod([(x, .5, high - .9), (x + side * .5, .5, high - .6), (x + side * .35, .5, high - .1)], .13, 'rust_dark', 5)
    for x in (2.4, 7, 12, 16, 21):
        s.rod([(x, .5, 4), (x, .5, 2.8)], .09, 'rust_dark', 4)
    lettering(s, 'MARDIN CEMETERY', (12, .5, 1.7), 2.7, 'rust_dark', .3)


def limb(s, joints, thick, stuff):
    """An arm or a leg through its joints, thinner at each."""
    s.rod(joints, thick, stuff, 9)
    for at, joint in enumerate(joints[1:-1], 1):
        s.stone(joint, (thick[at] * 2.05,) * 3, stuff, .04, 2)


@model()
def stone_crucifix(s):
    """A man on a cross, cut in stone: 6, 1 and 11."""
    stone = 'stone_olive'
    s.box((3, .8, 5.5), (.62, .5, 11), stone)
    s.box((3, .8, 8.9), (6, .5, .62), stone)
    s.rod([(3, .35, 7), (3.02, .18, 6.2), (3, .3, 5), (3, .3, 4.4)], [.5, .62, .42, .5], stone, 12, True, .7)
    s.stone((3.12, .1, 7.75), (.66, .72, .86), stone, .06, 3)
    s.rod([(3, .35, 7), (3.08, .2, 7.5)], .2, stone, 8)
    for side in (-1, 1):
        limb(s, [(3 + side * .45, .35, 6.9), (3 + side * 1.4, .35, 7.75), (3 + side * 2.6, .5, 8.9)], [.24, .17, .12], stone)
        s.stone((3 + side * 2.65, .45, 8.95), (.3, .24, .36), stone, .1, 1)
        limb(s, [(3 + side * .24, .3, 4.4), (3 + side * .2 + .12, -.12, 2.7), (3 + side * .07, .35, 1)], [.34, .24, .15], stone)
    s.box((3.02, .1, .8), (.44, .7, .22), stone, turned(35, 'X'))
    folds = [[(3 + math.cos(a) * (.55 + r * .05 + .05 * math.sin(a * 7)), .3 + math.sin(a) * (.42 + .05 * math.sin(a * 7)), 4.8 - r * .3) for a in around(28) + [math.tau]] for r in range(5)]
    s.sheet(folds, .07, stone)


@model()
def stone_mother(s):
    """A veiled woman with a child on her arm, cut in mossy stone on an eight-sided foot: 3, 3 and 11."""
    stone = 'stone_olive'
    s.drum((1.5, 1.5, 0), [(0, 1.55), (.7, 1.5), (.8, 1.3), (1.1, 1.25)], stone, 8, turned(22.5))
    heights = [1.1, 1.6, 2.6, 3.8, 5, 6.2, 7.2, 8, 8.6, 8.9]
    widths = [1.12, 1.02, .94, .92, .94, 1.02, 1.12, 1.08, .7, .42]
    robe = []
    for z, wide in zip(heights, widths):
        deep = .14 * max(0, 1 - z / 9)
        robe.append([(1.5 + math.cos(a) * (wide + deep * math.sin(a * 9 + z * .25)), 1.5 + math.sin(a) * (wide * .8 + deep * math.sin(a * 9 + z * .25)), z) for a in around(54) + [math.tau]])
    s.sheet(robe[::-1], .1, stone)
    veil = [[(1.5 + math.cos(a) * w * 1.02, 1.62 + math.sin(a) * w * .9, z + .05 * math.sin(a * 6)) for a in [math.radians(-40 + 260 * t / 26) for t in range(27)]] for z, w in ((10.75, .1), (10.6, .42), (10.2, .6), (9.6, .66), (9, .8), (8.2, 1.18), (7, 1.26), (5.6, 1.22), (4.4, 1.12))]
    s.sheet(veil, .12, stone)
    s.stone((1.42, 1.3, 9.9), (.8, .86, 1.1), stone, .05, 3)
    s.rod([(1.45, 1.45, 8.7), (1.43, 1.35, 9.5)], .28, stone, 9)
    s.stone((2, .75, 7.6), (.85, .85, 1.5), stone, .08, 3)
    s.stone((1.98, .62, 8.7), (.62, .62, .7), stone, .05, 3)
    limb(s, [(.55, 1.3, 8), (.5, .7, 6.8), (1.6, .35, 6.9)], [.34, .28, .18], stone)
    limb(s, [(2.45, 1.3, 8), (2.75, .8, 6.8), (1.9, .3, 6.8)], [.34, .3, .2], stone)
    for x in (1.75, 2.2):
        s.rod([(x, .6, 7), (x + .05, .25, 6.4), (x, .3, 5.8)], [.2, .16, .12], stone, 7)


# ---- the raiders' and the tribes' own --------------------------------------------------------------------------------

@model(('plank_shrine', 18), ('plank_shrine_short', 12))
def plank_shrine(s, high):
    """An idol of pipes on a skirt of boards, stuck with blades and set with skulls: 7 across."""
    middle, waist = (3.5, 3.5), high * .28
    for ring in range(4):
        for angle in around(15 - ring * 2, ring * .2):
            low, reach = waist * ring / 4, 3 - ring * .5
            s.box(on_ring(middle, angle, reach - .2, low + waist / 8), (.14, 1.05, waist / 4 + .25), 'wood_grey' if s.chance.random() < .7 else 'wood', turned(math.degrees(angle)) @ turned(-18, 'Y'))
    s.drum((*middle, 0), [(0, 2.7), (waist, 1.1)], 'wood_grey', 14)
    for at in range(3):
        s.rod([on_ring(middle, angle, 1.5, waist + at * .22) for angle in around(12) + [math.tau]], .12, 'rope', 5, False)
    for angle in around(4, .4):
        s.box(on_ring(middle, angle, 1.9, waist + 1), (.3, 1.7, 2.2), 'wood_dark', turned(math.degrees(angle)) @ turned(22, 'Y'))
        s.box(on_ring(middle, angle, 2.6, waist + high * .17), (.08, .42, high * .36), 'tin', turned(math.degrees(angle)) @ turned(14, 'Y'), .3)
    for at, angle in enumerate(around(18)):
        s.rod([on_ring(middle, angle, 2.3 - at % 3 * .4, .5 + at % 3 * .9), on_ring(middle, angle, 3.2 - at % 3 * .4, 1 + at % 3 * .9)], [.13, .02], 'bone', 5)
    chest = high * .66
    for x in (-.62, .62):
        s.rod([(3.5 + x, 3.5, waist), (3.5 + x, 3.5, chest)], .55, 'steel_dark', 10)
        for z in (.35, .75):
            s.drum((3.5 + x, 3.5, waist + (chest - waist) * z), [(0, .6), (high * .05, .6)], 'steel', 10)
        s.skull((3.5 + x * .95, 3, chest + .6), 1.35)
    s.drum((*middle, chest), [(0, 1.2), (1.2, 1.15), (1.3, .75), (high * .12, .8)], 'wood_grey', 12)
    crown = chest + high * .13
    s.drum((*middle, crown), [(0, 1), (.3, 1.6), (.5, 1.6), (.6, .9), (1.6, .75), (1.7, .4), (high * .19, .36)], 'steel_rusty', 14)
    for angle in around(5, .3):
        s.skull(on_ring(middle, angle, 1.25, crown + .95), 1.1, turned(math.degrees(angle) + 90))
    for angle in around(8):
        s.box(on_ring(middle, angle, 2.6, crown + .9), (2.4, .4, .07), 'tin', turned(math.degrees(angle)) @ turned(-18, 'Y'), .7)


@model()
def rocket_shrine(s):
    """A rusted rocket stood on end and propped with beams, a spiked board before it: 5, 4 and 18."""
    s.drum((2.5, 2.4, 0), [(0, 1.5), (3.6, 1), (3.7, 1.25), (12.6, 1.25), (12.8, 1.4), (13.3, 1.4), (13.5, 1), (15.8, .95), (18, .12)], 'rust_dark', 16)
    for angle in around(3, .5):
        s.box(on_ring((2.5, 2.4), angle, 1.55, 5.6), (.5, .6, 11), 'wood_dark', turned(math.degrees(angle)) @ turned(-3, 'Y'))
    chain(s, hanging((1.3, 1.4, 11), (3.6, 1.3, 7.6), 1.6), .12)
    chain(s, hanging((1.3, 1.4, 8), (3.7, 1.3, 10), 1.4), .12)
    s.box((2.5, .1, .5), (4.6, .7, .3), 'wood', turned(6))
    for at in range(6):
        s.rod([(.6 + at * .76, .1, .6), (.6 + at * .76, -.1, 1.6)], [.1, .01], 'steel', 5)
    s.box((2.5, 1.1, 10), (.9, .1, 1.5), 'card')


@model()
def branch_shrine(s):
    """Three branches leant together with a skull at their top, over a skin: 4, 4 and 7."""
    top = Vector((2, 2, 6))
    for angle in around(3, .3):
        branch(s, on_ring((2, 2), angle, 1.9), top + Vector((-math.cos(angle) * .5, -math.sin(angle) * .5, .9)), .2, 'rust_red', 4)
    branch(s, (.6, 1.6, 2.2), (3.2, 2.2, 3), .13, 'rust_red')
    s.skull((2, 1.7, 5.9), 1.05)
    s.skull((1.7, 1.7, 2.9), .8)
    hide(s, (2, 1.8, .14), 1.9)


def hide(s, middle, reach):
    """A skin with a pale edge, spread on the ground."""
    middle = Vector(middle)
    for size, high, stuff in ((1, 0, 'cloth_white'), (.8, .08, 'hide')):
        rows = [[middle + Vector((math.cos(a) * r * reach * size * (1 + .16 * math.sin(a * 4)), math.sin(a) * r * reach * size * .75 * (1 + .16 * math.sin(a * 4)), high + .08 * math.sin(a * 5) * r)) for a in around(20) + [math.tau]] for r in (.05, .5, 1)]
        s.sheet(rows[::-1], .06, stuff)


@model()
def skin_shrine(s):
    """A bark sheet hung in a frame of branches over a skin: 5, 4 and 6."""
    for x in (.5, 4.5):
        for y in (.6, 3.4):
            branch(s, (x, y, 0), (x + (.3 if x < 2 else -.3), 4 - y + (.5 if y < 2 else -.5), 5.9), .19, 'rust_red', 2)
    branch(s, (0, 2, 4.7), (5, 2, 5.1), .19, 'rust_red')
    s.sheet([[(1.2 + 2.6 * c / 6, 2 + .25 * math.sin(c * 1.4 + r), 4.7 - r * .5 - (.3 * (c % 2) if r == 5 else 0)) for c in range(7)] for r in range(6)], .06, 'leather_dark')
    hide(s, (2.5, 1.9, .14), 2)


@model()
def weapon_rack(s):
    """Clubs and a spear hung from a branch between two forked posts: 7, 1.5 and 6."""
    for x in (.6, 6.4):
        branch(s, (x, .8, 0), (x, .8, 5.6), .22, 'rust_red', 3)
        branch(s, (x + (.8 if x < 3 else -.8), .8, .1), (x, .8, 3), .13, 'rust_red', 0)
    branch(s, (0, .8, 5.2), (7, .8, 5), .2, 'rust_red')
    for x, long, stuff in ((2, 2.8, 'bone'), (3.2, 3.6, 'wood'), (4.4, 2.6, 'iron'), (5.3, 3.4, 'wood_dark')):
        s.rod([(x, .8, 5), (x, .7, 4.5)], .04, 'rope', 4)
        s.rod([(x, .7, 4.5), (x + .1, .7, 4.5 - long)], [.1, .2], stuff, 6)


@model()
def drying_rack(s):
    """A crooked tree with a skin and a dead goat hung up to dry: 13, 2 and 10."""
    branch(s, (6.5, 1, 0), (6.7, 1, 8.6), .42, 'rust_red', 5)
    branch(s, (6.6, 1, 7.4), (.2, 1, 9.6), .3, 'rust_red', 5)
    branch(s, (6.6, 1, 7.2), (12.8, 1, 7.4), .3, 'rust_red', 6)
    s.sheet([[(1.8 + 3 * c / 6 + (.35 * math.sin(r * 1.8) if c in (0, 6) else 0), 1 + .16 * math.sin(c + r * .7), 8.2 - r * .85 - (.7 * (c % 3) if r == 7 else 0)) for c in range(7)] for r in range(8)], .08, 'hide')
    for x in (1.9, 4.7):
        s.rod([(x, 1, 8.2), (x, 1, 9)], .05, 'rope', 4)
    turn = turned(35, 'Y')
    s.stone((9.2, 1, 5), (4, 1.7, 2), 'hide', .12, 3)
    s.stone((7.6, 1, 6.3), (1.2, .8, 1), 'hide', .1, 2)
    for x in (8, 8.5, 10.1, 10.6):
        s.rod([(x, .9, 4.6), Vector((x, .9, 4.6)) + turn @ Vector((.5, 0, -1.4)), Vector((x, .9, 4.6)) + turn @ Vector((.3, 0, -2.6))], [.22, .13, .1], 'hide', 5)
    s.rod([(9.2, 1, 6), (9.4, 1, 7.4)], .06, 'rope', 4)


@model()
def old_throne(s):
    """A tall chair of blackened boards: 3, 3 and 6."""
    for x in (.3, 2.7):
        s.box((x, 2.6, 2.9), (.35, .35, 5.8), 'wood_dark')
        s.box((x, .4, 1.6), (.35, .35, 3.2), 'wood_dark')
        s.box((x, 1.5, 3.1), (.45, 2.5, .22), 'wood_dark')
        s.box((x, 1.5, 1.5), (.14, 2.2, 2.6), 'wood_dark')
    for at in range(5):
        s.box((.68 + at * .41, 2.65, 4 - abs(at - 2) * .12), (.36, .2, 4), 'wood_dark')
    for at in range(4):
        s.box((1.5, .7 + at * .55, 1.95), (2.2, .5, .18), 'wood')
    s.box((1.5, .35, 1), (2.1, .16, 1.6), 'wood_dark')


@model()
def bone_throne(s):
    """The beast lord's seat: bones and ribs bound round a chair, its arms the forelegs of a beast: 6, 5 and 11."""
    s.box((3, 2.7, 2.2), (3.4, 2.8, .4), 'wood_dark')
    for angle in around(16):
        spot = on_ring((3, 2.8), angle, 1.75)
        s.rod([spot, spot + Vector((0, 0, 1.3)), spot + Vector((0, 0, 2.3))], [.2, .11, .2], 'bone', 6)
    for at in range(6):
        x = 1.6 + at * .56
        s.rod([(x, 4.2, 2.2), (x, 4.5, 4.4), (x, 4.2, 6.4)], [.16, .1, .15], 'bone', 6)
    s.box((3, 4.2, 6.8), (3.4, .4, .9), 'wood')
    s.box((3, 4.2, 8.1), (3, .3, .8), 'wood', turned(4, 'Y'))
    s.skull((3, 3.7, 9.3), 1.9)
    for side in (-1, 1):
        s.rod([(3 + side * .5, 4, 9.8), (3 + side * 1.6, 4, 10.1), (3 + side * 2.3, 3.8, 10.9)], [.2, .14, .03], 'bone', 6)
        s.rod([(3 + side * 1.9, 3.6, 3.7), (3 + side * 2, 1.4, 4), (3 + side * 2, .5, 3.4)], [.42, .4, .4], 'hide', 8)
        s.rod([(3 + side * 2, .6, 3.6), (3 + side * 2, .4, 1.6), (3 + side * 2, .2, .4)], [.42, .28, .34], 'hide', 8)
        for toe in (-.35, 0, .35):
            s.rod([(3 + side * 2 + toe, .2, .3), (3 + side * 2 + toe * 1.5, -.6, .15)], [.2, .1], 'bone', 5)
        s.skull((3 + side * 1.9, 2.4, 4.5), .9)


@model()
def beast_banner(s):
    """A torn cloth on a crossed pole: 3, 3 and 11."""
    s.rod([(1.5, 1.5, 0), (1.55, 1.5, 11)], .16, 'wood_dark', 7)
    s.rod([(.1, 1.4, 10), (2.9, 1.4, 10.1)], .11, 'wood_dark', 6)
    s.sheet([[(.25 + 2.5 * c / 6, 1.2 + .14 * math.sin(c * 1.7 + r * .5), 10 - r * .7 - (.5 * (c % 2) if r == 8 else 0)) for c in range(7)] for r in range(9)], .05, 'cloth_red')
    s.skull((1.55, 1.2, 10.9), .9)


# ---- hooks ---------------------------------------------------------------------------------------------------------

def meat(s, spot, long):
    """A side of meat on its hook."""
    spot = Vector(spot)
    s.rod([spot, spot - Vector((0, 0, .5))], .05, 'iron', 4)
    s.stone(spot - Vector((0, 0, .5 + long / 2)), (.85, .7, long), 'flesh', .3, 2)
    s.rod([spot - Vector((.1, .2, .7)), spot - Vector((.15, .25, .4 + long))], .09, 'bone', 5)


@model(('hook_post', 10, 2), ('hook_post_low', 6, 1), ('hook_post_full', 10, 3))
def hook_post(s, high, pieces):
    """An iron post with meat hung on it, set in a stained plate."""
    s.drum((1.5, 1.5, 0), [(0, 1.4), (.12, 1.35), (.14, .3), (.5, .22)], 'rust_dark', 14)
    s.rod([(1.5, 1.5, 0), (1.5, 1.5, high)], .15, 'iron', 7)
    for at in range(pieces):
        angle, z = at * 2.4 + .4, high * (.72 - at * .16)
        spot = on_ring((1.5, 1.5), angle, .75, z)
        s.rod([(1.5, 1.5, z), spot], .08, 'iron', 5)
        meat(s, spot, 2.6 if high < 8 or pieces == 3 else 1.7)


def hook_board(s, high):
    s.box((1.5, .9, high - .5), (2.7, .3, .9), 'wood_olive')
    for x in (.8, 2.2):
        s.rod([(x, .7, high - .5), (x, .4, high - .8), (x, .4, high - 1.7), (x, .1, high - 2), (x, -.1, high - 1.6)], .09, 'iron', 5)


@model(('hook_board', 3, 'bare'), ('hook_board_meat', 6, 'meat'), ('hook_board_bones', 10, 'bones'))
def wall_hooks(s, high, load):
    """A board with two hooks that is nailed to a wall."""
    hook_board(s, high)
    if load == 'meat':
        meat(s, (.8, .1, high - 1.9), 1.9)
        meat(s, (2.2, .1, high - 1.9), 2.6)
    if load == 'bones':
        bones(s, Vector((1.5, .2, high - 3)))


def bones(s, neck):
    """The bones of somebody who hangs by the arms."""
    s.skull(neck + Vector((.1, -.25, .2)), .95)
    s.rod([neck, neck - Vector((0, 0, 1.4)), neck - Vector((.05, -.1, 2.6))], .11, 'bone', 5)
    for at in range(5):
        z = neck.z - .5 - at * .3
        s.rod([(neck.x + math.cos(a) * (.55 - at * .03), neck.y - .15 + math.sin(a) * .32, z - .1 * math.sin(a)) for a in around(10) + [math.tau]], .045, 'bone', 4, False)
    s.box(neck - Vector((.05, -.05, 2.7)), (.85, .4, .4), 'bone')
    for side in (-1, 1):
        shoulder = neck + Vector((side * .6, 0, -.3))
        s.rod([shoulder, shoulder + Vector((side * .2, 0, 1)), Vector((neck.x + side * .7, neck.y, neck.z + 1.9))], .08, 'bone', 5)
        hip = neck - Vector((side * .35, 0, 2.8))
        s.rod([hip, hip - Vector((0, .25, 1.6)), hip - Vector((.05, -.1, 3.1)), hip - Vector((0, .35, 3.2))], [.12, .1, .07, .07], 'bone', 5)


@model(('wall_chains', False), ('wall_chains_bones', True))
def wall_chains(s, held):
    """Chains hung from rings in a wall: 5, 1 and 5. In one of them somebody was left."""
    high = 9 if held else 5
    for x in (.4, 4.6):
        s.drum((x, 1, high - .4), [(0, .3), (.3, .3)], 'iron', 10, turned(90, 'X'))
    chain(s, hanging((.4, .8, high - .4), (4.6, .8, high - .4), 1.4), .13)
    chain(s, hanging((.4, .8, high - .4), (4.6, .8, high - .4), 2.4), .13)
    chain(s, [(4.6, .8, high - .4), (4.6, .8, high - 3.6)], .13)
    if held:
        bones(s, Vector((3.6, .4, 4)))


# ---- the mine ------------------------------------------------------------------------------------------------------

@model()
def mine_boards(s):
    """The mouth of a mine shut with boards and broken stone, a warning sign on it: 10, 6 and 12."""
    for x in (.6, 9.4):
        s.box((x, 2, 5.6), (1.2, 1.6, 11.2), 'wood_grey')
    s.box((5, 2, 11.3), (10, 1.8, 1.3), 'wood_grey')
    s.box((5, 4.4, 5.4), (9.6, 2.8, 10.8), 'stone_cave')
    for row in range(12):
        z, x = .6 + row * .88, 1.3
        while x < 8.6:
            size = s.chance.uniform(.7, 1.3)
            s.stone((x, 2.8, z), (size * 1.2, 1.3, .9), 'stone_cave', .3, 1)
            x += size
    for z in (1.4, 3.2, 5, 6.9, 8.4, 9.9):
        s.box((5, 1.4, z), (8.6, .3, s.chance.uniform(.6, 1)), 'wood_dark', turned(s.chance.uniform(-7, 7), 'Y'))
    corners = [(3.3, 1.1, 3.9), (7, 1.1, 3.9), (5.15, 1.1, 8.4)]
    first = s.add(corners + [(x, y - .12, z) for x, y, z in corners])
    s.face((first + 3, first + 4, first + 5), 'sign_yellow', [(0, 0), (.9, 0), (.45, 1.1)])
    for a, b in ((0, 1), (1, 2), (2, 0)):
        s.face((first + a, first + b, first + 3 + b, first + 3 + a), 'rust_dark')
        s.rod([Vector(corners[a]) - Vector((0, .14, 0)), Vector(corners[b]) - Vector((0, .14, 0))], .14, 'black', 4)
    for angle in around(3, math.pi / 2):
        fan = [Vector((5.15, .94, 5.4))] + [Vector((5.15 + math.cos(angle + d) * .95, .94, 5.4 + math.sin(angle + d) * .95)) for d in (-.5, 0, .5)]
        at = s.add(fan)
        s.face((at, at + 1, at + 2, at + 3), 'black')


@model()
def mine_sign_tall(s):
    """Boards on two posts, painted by hand to keep people out: 5, 1 and 13."""
    for x in (.9, 3.9):
        s.box((x, .7, 6), (.4, .4, 12), 'wood_dark')
    for at in range(6):
        s.box((.6 + at * .76, .4, 7.6 + s.chance.uniform(-.4, .4)), (.7, .18, 9 + s.chance.uniform(-.8, .8)), 'wood', turned(s.chance.uniform(-1.5, 1.5), 'Y'))
    for z, text in ((10.4, 'KEEP'), (8.8, 'OUT'), (6.6, 'MINE'), (5, 'GAS')):
        lettering(s, text, (2.5, .26, z), 1.7, 'paint_red', .06)


@model()
def mine_sign(s):
    """A square of boards on one post that points to the mine: 6, 2 and 10."""
    s.drum((3, 1, 0), [(0, .5), (.3, .4)], 'rust_dark', 8)
    s.rod([(3, 1, 0), (3, 1, 9)], .22, 'wood_dark', 7)
    for at in range(5):
        s.box((3, .7, 5.1 + at * 1.05), (5.8 + s.chance.uniform(-.3, .2), .2, 1), 'wood')
    s.box((3, .56, 7.2), (4.8, .06, 2.4), 'wood_dark')
    lettering(s, 'MINES', (3, .5, 7.2), 1.9, 'bone', .06)


@model()
def stop_sign(s):
    """A shot-up stop sign on a bent pipe: 2, 1 and 9."""
    s.rod([(1, .5, 0), (1, .5, 4), (1.12, .5, 9)], .1, 'steel_rusty', 6)
    turn = turned(90, 'X') @ turned(22.5)
    s.drum((1.1, .42, 7.9), [(0, 1.12), (.08, 1.12)], 'paint_white', 8, turn)
    s.drum((1.1, .33, 7.9), [(0, 1), (.03, 1)], 'paint_red', 8, turn)
    lettering(s, 'STOP', (1.1, .28, 7.9), .78, 'paint_white', .04)


# ---- the water works -----------------------------------------------------------------------------------------------

def board_wall(s, start, end, low, high, gaps=()):
    """Upright boards between two corners. Gaps are pairs of a place along it and a width, open above the middle."""
    start, end = Vector(start), Vector(end)
    way, long = (end - start).normalized(), (end - start).length
    turn = turned(math.degrees(math.atan2(way.y, way.x)))
    boards = round(long / .78)
    for at in range(boards):
        t = (at + .5) / boards * long
        spot = start + way * t
        opened = any(abs(t - place) < width / 2 for place, width in gaps)
        for bottom, top in ((low, low + (high - low) * .52), (low + (high - low) * .8, high)) if opened else ((low, high),):
            s.box((spot.x, spot.y, (bottom + top) / 2), (long / boards * .95, .16, top - bottom), 'boards_violet' if s.chance.random() < .4 else 'wood_dark', turn)


@model()
def pump_house(s):
    """A house of dark boards with two windows. Its flat iron roof has fallen in: 14, 9 and 11."""
    corners = [(.6, .6), (13.4, .6), (13.4, 8.4), (.6, 8.4)]
    for (x0, y0), (x1, y1) in zip(corners, corners[1:] + corners[:1]):
        board_wall(s, (x0, y0, 0), (x1, y1, 0), 0, 10, ((4, 2.2), (9, 2.2)) if y0 == y1 else ())
        s.box((x0, y0, 5), (.5, .5, 10), 'rust_dark')
    s.box((7, 4.5, .15), (12.4, 7.6, .3), 'wood_dark')
    holes = {(r, c) for r in range(8) for c in range(14) if ((r - 3.5) / 2.4) ** 2 + ((c - 7) / 4.2) ** 2 < s.chance.uniform(.6, 1.2)}
    s.sheet([[(14 * c / 14, 9 * r / 8, 10.5 + .05 * math.sin(c * 2 + r)) for c in range(15)] for r in range(9)], .3, 'rust', holes)
    for at in range(8):
        s.box((2.4 + at * 1.3, 4.5, 10.2), (.16, 8.4, .2), 'rust_dark')
    for at in range(3):
        s.box((7, 2.4 + at * 2.1, 10.2), (12.6, .16, .2), 'rust_dark')


@model()
def drill_tower(s):
    """A tower of beams over a drill, a railed deck on its top: 9, 7 and 22."""
    legs = [(1, 1), (8, 1), (8, 6), (1, 6)]
    for x, y in legs:
        s.box((x, y, 9.8), (.6, .6, 19.6), 'wood_grey')
    for (x0, y0), (x1, y1) in zip(legs, legs[1:] + legs[:1]):
        long = math.hypot(x1 - x0, y1 - y0)
        turn = turned(math.degrees(math.atan2(y1 - y0, x1 - x0)))
        for z in (6, 12, 18):
            s.box(((x0 + x1) / 2, (y0 + y1) / 2, z), (long, .35, .5), 'wood_grey', turn)
        for z, lean in ((3, 1), (9, -1), (15, 1)):
            s.box(((x0 + x1) / 2, (y0 + y1) / 2, z), (math.hypot(long, 5.6), .25, .45), 'wood', turn @ turned(lean * math.degrees(math.atan2(5.6, long)), 'Y'))
    for at in range(10):
        if at not in (3, 4, 7):
            s.box((.9 + at * .8, 3.5, 18.5), (.72, 6.6, .2), 'wood')
    for x in (.3, 8.7):
        for y in (.3, 6.7):
            s.box((x, y, 20.1), (.35, .35, 3.4), 'wood_grey')
        s.box((x, 3.5, 21.6), (.3, 6.6, .4), 'wood_grey')
    for y in (.3, 6.7):
        for z in (20, 21.6):
            s.box((4.5, y, z), (8.6, .3, .4), 'wood_grey')
    s.box((5.4, 2.4, 22), (9.4, .3, .3), 'wood_grey', turned(24))
    s.drum((4.5, 3.5, 0), [(0, .9), (1.6, .8), (4, .35), (4.4, .9), (5, 1.15), (9.6, 1.15), (10, .5), (18, .2)], 'rust_dark', 14)


@model()
def long_pump_hut(s):
    """A long open hut, its ribbed iron roof sagging over the engine: 22, 7 and 11."""
    for x in (.6, 7.6, 14.6, 21.4):
        for y in (.6, 6.4):
            s.box((x, y, 4 if x > 14 else 4.8), (.45, .45, 8 if x > 14 else 9.6), 'wood_dark')
    board_wall(s, (.6, 6.4, 0), (21.4, 6.4, 0), 0, 7.6)
    board_wall(s, (.6, .6, 0), (.6, 6.4, 0), 0, 8.6)
    board_wall(s, (21.4, .6, 0), (21.4, 6.4, 0), 0, 7.2, ((2.9, 3),))
    board_wall(s, (17.6, .6, 0), (21.4, .6, 0), 0, 7.4)
    s.box((11, 3.5, .15), (21, 6, .3), 'rust_dark')
    columns = 78
    holes = {(r, c) for r in range(6) for c in range(columns) if s.chance.random() < .02}
    s.sheet([[(-.2 + 22.4 * c / columns, -.4 + 7.8 * r / 6, 10.6 - 3 * (c / columns) ** 1.6 + .5 * r / 6 + (.1 if c % 2 else -.1)) for c in range(columns + 1)] for r in range(7)], .07, 'tin', holes)
    s.box((8, 3.8, 3.2), (3.6, 2.2, 5.8), 'steel_rusty')
    s.box((8, 2.65, 4.4), (2.2, .2, 2), 'paint_red')
    s.box((13.2, 3, 1.8), (4.2, 2.6, 2.4), 'rust', turned(6))
    s.drum((13.2, 3, 3), [(0, .9), (.8, .9), (1, .5)], 'rust_dark', 14)
    s.rod([(9.8, 4, 1.4), (11.4, 3.8, 1.2)], .3, 'rust_dark', 8)


@model()
def rusty_valve(s):
    """A capped pipe with a hand wheel: 2, 2 and 4."""
    s.drum((1, 1, 0), [(0, .85), (.3, .85), (.35, .5), (1.5, .5), (1.55, .8), (1.9, .8), (2, .55), (2.6, .4), (2.7, .14), (3.4, .12)], 'rust', 14)
    s.rod([on_ring((1, 1), angle, .72, 3.4) for angle in around(16) + [math.tau]], .1, 'rust_red', 6, False)
    for angle in around(4):
        s.rod([(1, 1, 3.4), on_ring((1, 1), angle, .72, 3.4)], .07, 'rust_red', 5)


@model()
def water_pump(s):
    """A hand pump on a box beside two bottles of gas: 5, 4 and 3."""
    s.box((1.2, 2, .8), (1.8, 1.8, 1.6), 'steel_rusty')
    s.drum((1.2, 2, 1.6), [(0, .4), (.9, .4), (1.1, .15)], 'rust_dark', 10)
    s.rod([(1.2, 2, 2.6), (.6, 1.5, 3), (0, 1, 2.6)], .1, 'iron', 6)
    for y in (.9, 2.6):
        s.drum((2.4, y, .75), [(0, .3), (.3, .7), (2.1, .7), (2.4, .3)], 'paint_white', 12, turned(90, 'Y'))


# ---- found things --------------------------------------------------------------------------------------------------

@model()
def relic_canister(s):
    """A sealed vessel of dull metal with a cage on its lid: 2, 2 and 2.4."""
    s.drum((1, 1, 0), [(0, .7), (.15, .9), (1.4, .95), (1.55, .8), (1.7, .6)], 'gunmetal', 16)
    for angle in around(8):
        s.box(on_ring((1, 1), angle, .94, .8), (.12, .3, .9), 'steel', turned(math.degrees(angle)))
    s.drum((1, 1, 1.7), [(0, .55), (.12, .55), (.3, .2), (.5, .16)], 'brass_dark', 12)
    for angle in around(4):
        s.rod([on_ring((1, 1), angle, .5, 1.7), on_ring((1, 1), angle, .5, 2.1), (1, 1, 2.3)], .06, 'brass_dark', 5)


@model()
def relic_roll(s):
    """A bundle rolled in hide and tied: 2, 1.4 and 1."""
    s.drum((.1, .7, .55), [(0, .3), (.2, .5), (1.6, .52), (1.8, .28)], 'hide', 12, turned(90, 'Y'))
    for x in (.5, 1, 1.5):
        s.rod([(x, .7 + math.cos(a) * .55, .55 + math.sin(a) * .55) for a in around(12) + [math.tau]], .06, 'rope', 5, False)


@model()
def relic_head(s):
    """A clay head broken from a statue, lying on its side: 2, 1.4 and 1.2."""
    turn = turned(80, 'Y')
    s.skull((1.3, .7, .6), 1.25, turn, 'stone_tan', 'stone_dark')
    s.drum((.9, .7, .55), [(0, .42), (.5, .36), (.9, .5)], 'stone_tan', 10, turned(-90, 'Y'))


@model()
def relic_figure(s):
    """A small squat figure with raised arms: 1, 1 and 1.3."""
    s.drum((.5, .5, 0), [(0, .32), (.15, .34), (.5, .22), (.7, .3), (.85, .14)], 'bone', 10)
    s.stone((.5, .5, 1.05), (.42, .4, .45), 'bone', .1, 2)
    for side in (-1, 1):
        s.rod([(.5 + side * .22, .5, .7), (.5 + side * .45, .45, .85), (.5 + side * .36, .45, 1.15)], [.09, .08, .07], 'bone', 6)
        s.rod([(.5 + side * .15, .45, .25), (.5 + side * .3, .2, .1)], .1, 'bone', 6)
