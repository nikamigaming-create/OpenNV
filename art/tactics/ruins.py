"""The buildings of Fallout Tactics that fell down. The front of each looks along -Y."""
import math

from mathutils import Matrix, Vector, noise

from landmarks import around, on_ring, rubble
from machines import hose
from scenery import model, thorn_bush
from sections import lengthwise, loft, ragged, recast
from shapes import turned
from vehicles import drift
from wrecks import bags, put

DARK = 'rust_dark'


# ---- walls that broke ------------------------------------------------------------------------------------------------

def spread(start, end, step, *musts):
    """Places from start to end no further apart than a step, with the ones that must be among them."""
    fixed = sorted({start, end, *(m for m in musts if start < m < end)})
    out = [start]
    for a, b in zip(fixed, fixed[1:]):
        many = max(1, round((b - a) / step))
        out += [a + (b - a) * at / many for at in range(1, many + 1)]
    return out


def broken_wall(s, corner, along, up, long, top, thick, stuff, holes=(), bumpy=.13, step=1.0):
    """A thick plate with real openings whose far edge broke off: top says how high it still stands at each place along it.

    It looks where along x up points. A hole is where it starts and ends along and up."""
    corner, along, up = Vector(corner), Vector(along).normalized(), Vector(up).normalized()
    out = along.cross(up)
    lefts = spread(0, long, step, *(h[i] for h in holes for i in (0, 1)))
    tops = [top(t) for t in lefts]
    lows = spread(0, max(tops), step * 1.4, *(h[i] for h in holes for i in (2, 3)))
    front = {}

    def spot(t, z, side):
        key = round(t, 4), round(z, 4), side
        if key not in front:
            p = corner + along * t + up * z - out * (thick if side else 0)
            front[key] = s.add([p + out * noise.noise(p * .9) * bumpy * (-1 if side else 1)])
        return front[key]

    def stands(i, j):
        if not (0 <= i < len(lefts) - 1 and 0 <= j < len(lows) - 1) or lows[j] >= min(tops[i], tops[i + 1]) - .05:
            return False
        t, z = (lefts[i] + lefts[i + 1]) / 2, (lows[j] + lows[j + 1]) / 2
        return not any(h[0] < t < h[1] and h[2] < z < h[3] for h in holes)

    for i in range(len(lefts) - 1):
        a, b = lefts[i], lefts[i + 1]
        for j in range(len(lows) - 1):
            if not stands(i, j):
                continue
            low, left, right = lows[j], min(lows[j + 1], tops[i]), min(lows[j + 1], tops[i + 1])
            corners = (a, low), (b, low), (b, right), (a, left)
            uv = [(t * .25, z * .25) for t, z in corners]
            s.face([spot(*c, 0) for c in corners], stuff, uv, True)
            s.face([spot(*c, 1) for c in reversed(corners)], stuff, uv[::-1], True)
            for near, one, two in (((i, j - 1), 0, 1), ((i + 1, j), 1, 2), ((i, j + 1), 2, 3), ((i - 1, j), 3, 0)):
                if not stands(*near):
                    # Corners of its own, or the broken edge would be shaded like the face.
                    rim = [s.points[spot(*corners[c], side)] for c, side in ((two, 0), (one, 0), (one, 1), (two, 1))]
                    first = s.add(rim)
                    s.face(range(first, first + 4), stuff, [(0, 0), (.25, 0), (.25, thick * .25), (0, thick * .25)])


def jagged(s, high, deep, seed, slope=0.0):
    """How high a broken wall stands at each place along it."""
    return lambda t: high + slope * t - deep * (.5 + noise.noise(Vector((t * .55, seed, 0))) * .8 + noise.noise(Vector((t * 1.9, seed, 3))) * .5)


def bars(s, spots, way, low, high, thick=.13, stuff='rust_brown'):
    """Steel that sticks out of broken concrete, each bar bent a little."""
    way = Vector(way)
    for spot in spots:
        long, bend = s.chance.uniform(low, high), Vector([s.chance.uniform(-.16, .16) for _ in range(3)])
        spot = Vector(spot)
        s.rod([spot, spot + way * long * .5 + bend * long * .3, spot + way * long + bend * long], thick, stuff, 4)


def dry_grass(s, spots, high=2.6, blades=7):
    for x, y in spots:
        for _ in range(blades):
            foot = Vector((x + s.chance.uniform(-.6, .6), y + s.chance.uniform(-.6, .6), 0))
            tip = Vector((s.chance.uniform(-.5, .5), s.chance.uniform(-.5, .5), 1)) * high * s.chance.uniform(.5, 1)
            s.rod([foot, foot + tip * .6, foot + tip + Vector((tip.x, tip.y, 0)) * .3], [.06, .04, .008], 'straw', 3, False)


# ---- the tower block -------------------------------------------------------------------------------------------------

@model()
def fallen_building(s):
    """What is left of a block of flats, sunk into the ground on one corner: four floors between two broad piers. 50, 44 and 36."""
    wall, floor = 'ruin_grey', 'stone_olive'
    pier, storey, wide, deep = 'ruin_brown', 9, 42, 12
    for left, right, top in ((0, 13, 40), (32, wide, 40)):
        broken_wall(s, (left, 0, -3), (1, 0, 0), (0, 0, 1), right - left, jagged(s, top, 1.6, left), 2, pier, bumpy=.32)
    windows = [(2.6, 7.8, 3 + storey * n + 4.4, 3 + storey * n + 7.9) for n in range(4)]
    broken_wall(s, (0, deep, -3), (0, -1, 0), (0, 0, 1), deep - 2, jagged(s, 38, 3.4, 5, .2), 1.4, wall, windows, .26)
    broken_wall(s, (wide, 2, -3), (0, 1, 0), (0, 0, 1), deep - 2, jagged(s, 39, 3.4, 9, -.2), 1.4, wall, windows, .26)
    for n in range(4):
        high = 1 + storey * n
        broken_wall(s, (1.4, 1.2, high), (1, 0, 0), (0, 1, 0), wide - 2.8, jagged(s, 11.4, 2.6, n * 3 + 1), 1.3, floor, bumpy=.18, step=1.5)
        # Its front edge lost its plaster.
        broken_wall(s, (13, .7, high - 1.7), (1, 0, 0), (0, 0, 1), 19, jagged(s, 1.9, .5, n + 20), .8, wall, bumpy=.25)
        for x in (14.5, 27.5):
            s.box((x, 11, high + 4), (1.8, 1.4, 7.6), pier, turned(s.chance.uniform(-2, 2)))
        for x in (3.4, 38.4):
            broken_wall(s, (x - 2.2, 11.4, high), (1, 0, 0), (0, 0, 1), 4.6, jagged(s, 7, 4, n + 40), 1, wall, bumpy=.2)
    broken_wall(s, (13, .4, 32), (1, 0, 0), (0, 0, 1), 19, jagged(s, 4.4, 2.6, 50), 1.6, wall, bumpy=.3)
    # Steel where the walls and the roof tore off.
    for x in (.7, wide - .7):
        bars(s, [(x, 2.5 + at * 1.05, 34) for at in range(9)], (0, 0, 1), 2.5, 6)
        for y in (13.4, 14.8):
            bars(s, [(x, y, -1)], (0, 0, 1), 35, 38, .15)
        bars(s, [(x, 11, 2 + at * 2.3) for at in range(15)], (0, 1, 0), 2.6, 5)
    bars(s, [(3 + at * 1.25, 1, 34.6) for at in range(8)], (0, 0, 1), 2.4, 4.6)
    bars(s, [(33.4 + at * 1.05, 1, 34.6) for at in range(8)], (0, 0, 1), 2.4, 4.6)
    # It leans back and to its right.
    up = Vector((8, 11.4, 34.7)).normalized()
    along = Vector((42, -2, -7.6))
    along = (along - up * along.dot(up)).normalized()
    lean = Matrix((along, up.cross(along), up)).transposed()
    recast(s, lambda p: Vector((1.2, 9, 1.4)) + lean @ p)
    first = len(s.points)
    drift(s, 44, 36, .7, 'dirt')
    s.points[first:] = [p + Vector((4, 4, 0)) for p in s.points[first:]]
    for x, y, wide, turn in ((15, 5, 4.6, 20), (19.5, 5.4, 4.2, -35), (23, 4.6, 3, 50), (30, 4, 3.6, 10), (6, 26, 4, 70), (3.4, 21, 3, 15)):
        s.stone((x, y, .7), (wide * 1.2, wide * .8, wide * .62), 'rock', .5, 2, foot=0)
        s.box((x + 1.4, y + .6, .9), (wide * .8, wide * .5, .8), wall, turned(turn) @ turned(18, 'X'))
    dry_grass(s, [(s.chance.uniform(1, 13), 7.4 + s.chance.uniform(-1.2, .4)) for _ in range(9)] + [(s.chance.uniform(32, 45), 5 + s.chance.uniform(-1, 1)) for _ in range(12)]
              + [(s.chance.uniform(-1, 1), s.chance.uniform(10, 24)) for _ in range(9)] + [(s.chance.uniform(45, 48), s.chance.uniform(7, 24)) for _ in range(18)] + [(s.chance.uniform(14, 32), s.chance.uniform(4, 9)) for _ in range(6)])
    s.foot = (25, 22)


# ---- the memorial ----------------------------------------------------------------------------------------------------

def fluted(s, spot, high, radius=1.7, turn=None, broken=0.0, stuff='stone_tan'):
    """A column with real grooves. Broken says how deep its torn top reaches."""
    spot, turn, grooves = Vector(spot), turn or turned(0), 14
    ring = [(a + shift * math.tau / grooves, radius * share) for a in around(grooves) for shift, share in ((0, 1), (.42, 1), (.52, .86), (.9, .86))]
    rings = []
    for z in spread(0, high, 3):
        last = z == high
        rings.append([spot + turn @ on_ring((0, 0), a, r * (1 - z * .003), z - (broken * (.5 + noise.noise(on_ring((spot.x, spot.y), a, 1.5)) * 1.1) if last else 0)) for a, r in ring])
    loft(s, rings, stuff, False)


def girder(s, start, end, stuff='wood_orange', wide=.9):
    """A beam with a web between two flanges."""
    start, end = Vector(start), Vector(end)
    way = end - start
    turn = way.to_track_quat('Z', 'Y').to_matrix()
    for side in (-1, 1):
        s.box((start + end) / 2 + turn @ Vector((side * wide * .42, 0, 0)), (.14, wide * .8, way.length), stuff, turn)
    s.box((start + end) / 2, (wide * .8, .14, way.length), stuff, turn)


@model()
def fallen_memorial(s):
    """A marble temple whose gable slid off its columns: 52, 35 and 37."""
    marble, dark = 'marble_brown', 'stone_cave'
    # The floor with its steps, of which some broke away.
    broken_wall(s, (0, 13, 2.8), (1, 0, 0), (0, 1, 0), 52, jagged(s, 19.5, 5, 3), 2.8, marble, bumpy=.06, step=2)
    for at in range(4):
        y, high = 11.6 - at * 1.5, 2.2 - at * .6
        for x0, x1 in ((0, 21 - at * 1.6), (31 + at * 2.4, 52.5)):
            broken_wall(s, (x0, y, high), (1, 0, 0), (0, 1, 0), x1 - x0, lambda t: 1.6, high, marble, bumpy=.05, step=1.6)
        if at < 2:
            broken_wall(s, (20 - at, y, high), (1, 0, 0), (0, 1, 0), 13, lambda t: 1.6, high, marble, bumpy=.16, step=1.2)
    columns = ((4, 24.8, 25.8, 0), (2.6, 14.7, 27.3, 0), (12, 14.7, 20, 2.6), (20.6, 14.6, 16, 3), (29.3, 14.5, 12.4, 3.4), (39, 14.5, 10, 2.4), (48.4, 14.7, 8, 3), (46, 22, 10, 3), (30, 26, 5, 3))
    for x, y, high, broken in columns:
        s.drum((x, y, 2.7), [(0, 2), (1.1, 2), (1.3, 1.8)], marble, 24)
        fluted(s, (x, y, 3.6), high - .9, broken=broken, stuff=marble if y < 20 else dark)
    # Two that fell down the steps.
    fluted(s, (20.5, 5.4, 2.3), 23, 1.6, Vector((22, 4.6, 1.6)).to_track_quat('Z', 'Y').to_matrix(), 2, marble)
    fluted(s, (26, -.4, 1.7), 21, 1.6, Vector((16.7, 13.4, 1.5)).to_track_quat('Z', 'Y').to_matrix(), 2, marble)
    # The gable, still in one piece.
    first = len(s.points)
    outline = [(0, 0), (35, 0), (35, .9), (17.4, 10.6), (.2, 6)]
    loft(s, [[(x, y, z) for x, z in outline] for y in (1, 6, 12, 17)], marble, False, gone=ragged(4, .52, 4), edge=(.8, dark))
    s.face([s.add([(x, 16.8, z)]) for x, z in outline[::-1]], dark)
    s.box((17.5, .5, .55), (35.6, 1.2, 1.1), marble)
    s.box((17.5, .2, 1.3), (35.8, 1.8, .4), marble)
    for (x0, z0), (x1, z1) in (((.2, 6), (17.4, 10.6)), ((17.4, 10.6), (35, .9))):
        way = Vector((x1 - x0, 0, z1 - z0))
        turn = turned(-math.degrees(math.atan2(z1 - z0, x1 - x0)), 'Y')
        s.box(((x0 + x1) / 2, .5, (z0 + z1) / 2 - .4), (way.length, 1.2, 1), marble, turn)
        s.box(((x0 + x1) / 2, .2, (z0 + z1) / 2 + .2), (way.length, 1.8, .4), marble, turn)
    for y in (4.5, 8, 11.5, 15):
        s.box((17, y, -.35), (32, .9, .7), DARK)
    tilt = turned(25.4, 'Y')
    s.points[first:] = [Vector((5.8, 12.4, 30.4)) + tilt @ p for p in s.points[first:]]
    # What came down with the roof.
    put(s, rubble, (26, 12, 4.4, 'stone_cave', 1.2), (16, 17, 2.4))
    for a, b in (((2, 5, 5), (17, 2.6, 1)), ((13, 3.6, 7.5), (17.4, 1.6, 1)), ((30, 15.5, 7), (40, 16, 6.6)), ((9, 19, 4), (15, 28, 10)), ((20, 18, 4), (33, 27, 9)), ((27, 20, 4), (30, 28, 11)), ((6, 28, 4), (18, 20, 6)), ((8, 17.6, 4), (15, 18, 9))):
        girder(s, a, b)
    # A window that kept some of its panes.
    pane = turned(24) @ turned(-28, 'X')
    s.box((6.4, 11, 5.6), (5.6, .3, 4.6), 'iron_brown', pane)
    for x in (-1.3, 1.3):
        for z in (-1, 1):
            s.box(Vector((6.4, 11, 5.6)) + pane @ Vector((x, -.1, z)), (2.3, .22, 1.8), 'silver_worn', pane)
    for at in range(9):
        x, y = s.chance.uniform(5, 42), s.chance.uniform(16, 26)
        hose(s, [(x, y, 4), (x + s.chance.uniform(-2, 2), y + 1, 7), (x + s.chance.uniform(-4, 4), y - 1, 4.4)], .07, 'twig_dry')
    s.foot = (26, 17.5)


# ---- the columns before the library ----------------------------------------------------------------------------------

@model(('column_drum', 4), ('column_ring', 2))
def column_part(s, high):
    """A piece of a fluted column that others stand on: 4 wide."""
    fluted(s, (2, 2, 0), high, 1.05, stuff='stone_pale')
    s.foot = (2, 2)


@model()
def column_foot(s):
    """The square base of a column with its two rolls: 4, 4 and 4."""
    s.box((2, 2, .5), (4, 4, 1), 'stone_pale')
    s.drum((2, 2, 1), [(0, 1.5)] + [(.35 + math.sin(a) * .35, 1.5 + math.cos(a) * .2) for a in (-1.2, -.6, 0, .6, 1.2)] + [(.75, 1.25)] + [(1 + math.sin(a) * .22, 1.22 + math.cos(a) * .14) for a in (-1.2, 0, 1.2)] + [(1.3, 1.05)], 'stone_pale', 28)
    fluted(s, (2, 2, 2.2), 1.8, 1.05, stuff='stone_pale')
    s.foot = (2, 2)


@model()
def column_head(s):
    """The top of a column, whose slab rolls up into a scroll on either side: 4, 4 and 4."""
    fluted(s, (2, 2, 0), 2.6, 1.05, stuff='stone_pale')
    s.drum((2, 2, 2.4), [(0, 1.1), (.15, 1.3), (.35, 1.3)], 'stone_pale', 28)
    s.box((2, 2, 3.4), (2.7, 3.9, 1.1), 'stone_pale')
    for x, way in ((.65, 1), (3.35, -1)):
        s.rod([(x, .05, 3.15), (x, 3.95, 3.15)], .8, 'stone_pale', 20)
        for y in (.03, 3.97):
            s.rod([(x + way * math.cos(t * .5) * (.72 - t * .026), y, 3.15 + math.sin(t * .5) * (.72 - t * .026)) for t in range(26)], .07, 'stone_tan', 5)
    s.foot = (2, 2)


# ---- the way down to the subway --------------------------------------------------------------------------------------

def crumbled(s, path, radius, stuff):
    """What is left of a rounded kerb: a bar of concrete with lumps knocked off it."""
    path = [Vector(p) for p in path]
    fine = [a.lerp(b, t / 3) for a, b in zip(path, path[1:]) for t in range(3)] + [path[-1]]
    first = len(s.points)
    s.rod(fine, [radius * (.7 if at in (0, len(fine) - 1) else 1) for at in range(len(fine))], stuff, 10)
    for i in range(first, len(s.points)):
        p = s.points[i]
        near = min(fine, key=lambda q: (q - p).length)
        s.points[i] = p + (p - near) * (noise.noise(p * .8) * .5 + noise.noise(p * 2.3) * .45) - Vector((0, 0, max(0, p.z - near.z) * .3))


@model()
def broken_subway(s):
    """The house over a subway stair, broken open at its front: 16, 22 and 12. Its roof slopes down to the back."""
    tan, trim, bend = 'concrete_cream', 'bronze_worn', 13
    slope = lambda y: 8.9 if y < bend else max(.3, 8.9 - (y - bend) * .97)
    window = [(4.2, 9, 3.6, 7)]
    # Both flanks: -X looks left, +X right.
    broken_wall(s, (.4, 22, 0), (0, -1, 0), (0, 0, 1), 21.4, lambda t: slope(22 - t) - (noise.noise(Vector((t, 0, 0))) + .4 if t > 20 else 0), 1.1, tan, [(12.6, 17.4, 3.6, 7)], .06)
    broken_wall(s, (15.6, .8, 0), (0, 1, 0), (0, 0, 1), 21.2, lambda t: slope(t + .8) - (1.6 * noise.noise(Vector((t * 1.4, 7, 0))) + 1.2 if t < 2.4 else 0), 1.1, tan, window, .06)
    for x, way in ((.4, -1), (15.6, 1)):
        for at, z in enumerate((.3, .95, 1.6)):
            s.box((x + way * (.3 - at * .07), 11, z), (.5, 22, .5), trim)
        for y in (9.6, 10.3, 11):
            s.box((x + way * .2, y, 4.6), (.5, .5, 9), trim)
        for y in (14.4, 15.1, 15.8):
            s.rod([(x + way * .12, y, 3.2), (x + way * .16, y, 7.6 - (y - 13) * .5)], .12, 'brass_dark', 5)
        # The sill of the window, with torn blinds behind it.
        for z in (3.5, 7.1):
            s.box((x + way * .1, 6.8 if way < 0 else 7.4, z), (.5, 5.2, .3), trim)
        for y in (5.6, 7.4, 8.6):
            s.box((x - way * .5, y, 5 + s.chance.uniform(-.4, .4)), (.08, 1.3, 2.2), 'cloth_white', turned(s.chance.uniform(-16, 16), 'X'))
        s.box((x - way * .8, 7, 5.3), (.1, 5, 3.6), 'mortar')
        # A rounded kerb runs along the top. It broke in places.
        for start, end in (((2.4, 7.2), (8.6, 12.8)) if way < 0 else ((1.6, 11.2), (11.8, 13))):
            crumbled(s, [(x - way * .5, y, 9) for y in spread(start, end, 1)], .85, tan)
        crumbled(s, [(x - way * .5, 13 + t * 8.6, 9 - t * 8.3) for t in (0, .2, .4, .6, .8, 1)], .6, tan)
    # The slab that covers the stair.
    broken_wall(s, (.8, 13.2, 9.3), (1, 0, 0), (0, 8.8, -8.6), 14.4, lambda t: 12.2, .7, tan, bumpy=.05, step=1.6)
    broken_wall(s, (.8, 13.6, 7.6), (1, 0, 0), (0, 0, 1), 14.4, jagged(s, 2, .8, 4), .9, tan, bumpy=.2)
    # Ribs of the roof that is gone, and the steel that carried it.
    for y in (8.4, 12):
        girder(s, (1, y, 8.7), (15, y, 8.9), 'wood_orange', 1.2)
    for y, reach in ((4, 2.6), (7.6, 4), (11.6, 5)):
        for x, way in ((.9, 1), (15.1, -1)):
            if way > 0 or y > 7:
                crumbled(s, [(x + way * reach * t, y, 9 + math.sin(t * 2.4) * .7) for t in (0, .35, .7, 1)], .75, tan)
    girder(s, (8.6, .6, .4), (13.6, 2.4, 9.8), 'wood_orange', 1.1)
    # Floor, a landslide and what hangs out of the walls.
    broken_wall(s, (0, .3, .5), (1, 0, 0), (0, 1, 0), 16, lambda t: 13, .5, 'stone_pale', bumpy=.05, step=2)
    put(s, rubble, (12, 9, 5, 'rubble_pale', 2.4), (2.6, 3.4, .4))
    for x, y in ((3, 1.4), (6.6, 1.2), (13.4, 1.4), (11, 2)):
        s.stone((x, y, .7), (1.5, 1.2, 1.1), 'rubble_pale', .5, 1)
    for x, way in ((1, 1), (15, -1)):
        for z in (2.2, 3.4, 5.6, 6.6):
            s.box((x, 1.2, z), (.7, 2.6, .9), 'wood_grey', turned(s.chance.uniform(-6, 6)))
        bars(s, [(x, 1.4, 2 + at * .8) for at in range(6)], (way * -.2, -1, .1), 1, 2.4, .08, 'copper_bright' if way > 0 else 'paint_green')
    s.foot = (8, 11)


# ---- the clock of the library ----------------------------------------------------------------------------------------

def clock_gable(s):
    """A gable of brick between stone ledges, with a clock in its peak: 40 wide, 10 deep and 13 high."""
    stone, brick, half = 'stone_pale', 'bronze_old', 20
    # The ledge under it, in ribs.
    for at, (z, out) in enumerate(((.5, 0), (1.3, .25), (2, .1), (2.7, .4), (3.3, .75))):
        s.box((half, 5, z), (40 + out, 9.6 + out, .8), stone)
    peak, eaves = 12.2, 3.6
    first = s.add([(1, 2.6, 3), (39, 2.6, 3), (39, 2.6, eaves), (half, 2.6, peak), (1, 2.6, eaves), (1, 8.6, 3), (39, 8.6, 3), (39, 8.6, eaves), (half, 8.6, peak), (1, 8.6, eaves)])
    s.face([first + c for c in range(5)], brick, [(x * .25, z * .25) for x, z in ((1, 3), (39, 3), (39, eaves), (half, peak), (1, eaves))])
    s.face([first + c for c in (9, 8, 7, 6, 5)], brick, [(x * .25, z * .25) for x, z in ((1, eaves), (half, peak), (39, eaves), (39, 3), (1, 3))])
    for row in range(14):
        z = 3.9 + row * .56
        reach = (peak - z) / (peak - eaves) * 19 - 1
        for y in (2.54, 8.66):
            s.box((half, y, z), (reach * 2, .1, .08), 'mortar')
    for way in (-1, 1):
        slant = turned(math.degrees(math.atan2(peak - eaves, 19)) * way, 'Y')
        for at, (wide, thick, lift) in enumerate(((10, .5, .2), (10.6, .45, .65), (11.2, .4, 1.05))):
            s.box(Vector((half + way * 10.3, 5, (peak + eaves) / 2)) + slant @ Vector((0, 0, lift)), (22.6 + at * .3, wide, thick), stone, slant)
        # A window on each side of the clock, bricked up long ago.
        x = half + way * 5.6
        s.box((x, 2.4, 5.7), (3.4, .6, 4.4), stone)
        for side in (-.75, .75):
            s.box((x + side, 2.06, 5.8), (1.2, .16, 3.5), 'clay_red')
            for row in range(6):
                s.box((x + side, 1.97, 4.4 + row * .56), (1.2, .06, .07), 'mortar')
        s.box((x, 1.9, 3.7), (4, 1, .35), stone)
    face = Vector((half, 1.7, 7.4))
    s.drum(face, [(-.9, 3.5), (.1, 3.5), (.3, 3.3), (.3, 2.9), (0, 2.85)], 'gun_black', 32, turned(90, 'X'))
    s.drum(face, [(0, 2.9), (.05, 2.9)], 'porcelain', 32, turned(90, 'X'))
    for a in around(12):
        s.box(face + Vector((math.sin(a) * 2.4, -.1, math.cos(a) * 2.4)), (.24, .08, .7), 'gun_black', turned(math.degrees(a), 'Y'))
    for a, long, wide in ((4.1, 1.7, .3), (5.6, 2.3, .22)):
        s.box(face + Vector((math.sin(a) * long / 2, -.16, math.cos(a) * long / 2)), (wide, .08, long), 'gun_black', turned(math.degrees(a), 'Y'))
    s.drum(face + Vector((0, -.1, 0)), [(0, .32), (.16, .26)], 'gun_black', 12, turned(90, 'X'))


lengthwise(clock_gable, (), 10, [('clock_gable_left', 0, 20), ('clock_gable_right', 20, 40)], 0)


# ---- the bunker ------------------------------------------------------------------------------------------------------

def wire_coil(s, start, end, radius=1.5, turns=9):
    """Barbed wire rolled out along the ground."""
    start, end = Vector(start), Vector(end)
    side = (end - start).cross(Vector((0, 0, 1))).normalized()
    path = []
    for at in range(turns * 9 + 1):
        t, a = at / (turns * 9), math.tau * at / 9
        reach = radius * (1 + noise.noise(Vector((t * 7, start.x, 0))) * .4)
        path.append(start.lerp(end, t) + side * math.cos(a) * reach * .55 + Vector((0, 0, reach + math.sin(a) * reach)))
    s.rod(path, .05, 'rust_brown', 3, False)
    for at in range(4, len(path), 4):
        way = Vector((s.chance.uniform(-1, 1), s.chance.uniform(-1, 1), s.chance.uniform(-1, 1))).normalized() * .16
        s.rod([path[at] - way, path[at] + way], .03, 'rust_brown', 3, False)


def stake_cross(s, x, y, turn):
    for lean in (-32, 32):
        s.box((x, y, 1.9), (.45, .3, 4.6), 'wood_dark', turned(turn) @ turned(lean, 'Y'))


@model()
def broken_bunker(s):
    """A gun bunker whose roof broke in two, among sandbags and wire: 29, 22 and 7."""
    top, block = 'concrete_grey', 'brick_grey'
    drift(s, 29, 21, 1.5, 'rock')
    for low, high, out in ((0, 1.9, .5), (1.9, 3.8, .25), (3.8, 5.3, 0)):
        for (x, y), long, along in (((5.4 - out, 5.2 - out), 19.6 + out * 2, (1, 0, 0)), ((25 + out, 5.2 - out), 9 + out * 2, (0, 1, 0)), ((25 + out, 14.2 + out), 19.6 + out * 2, (-1, 0, 0)), ((5.4 - out, 14.2 + out), 9 + out * 2, (0, -1, 0))):
            back = along == (-1, 0, 0)
            gaps = [(10.4, 13.8, -1, high - low + 1)] if back and low < 3 else []
            broken_wall(s, (x, y, low), along, (0, 0, 1), long, lambda t, h=high - low: h, 1.1, block, gaps, .1, 1.2)
    # Both halves of the roof. They sank where they broke, and part of each fell in.
    for corners, holes in ((((4.3, 4.5, 6.4), (17.2, 4.5, 3.9), (18.6, 15, 5.2), (4.5, 15, 6.3)), [(3.6, 7.8, 3.6, 7.6), (10.6, 14, 4.8, 9)]), (((17, 4.5, 4), (25.2, 4.5, 6.9), (26.3, 15, 5.9), (18.6, 15, 5)), [(-1, 1.8, 2.8, 8)])):
        a, b, c, d = (Vector(p) for p in corners)
        first = len(s.points)
        long = (b - a).length
        broken_wall(s, (0, 0, 0), (1, 0, 0), (0, 1, 0), long, jagged(s, 10.6, .5, 2), 1, top, holes, .14, .8)
        for i in range(first, len(s.points)):
            p = s.points[i]
            u, v = p.x / long, p.y / 10.5
            s.points[i] = a.lerp(b, u).lerp(d.lerp(c, u), v) + Vector((0, 0, p.z))
        for x0, x1, y0, y1 in holes:
            for at in range(6):
                u = (x0 + (x1 - x0) * at / 5) / long
                bars(s, [a.lerp(b, u).lerp(d.lerp(c, u), y0 / 10.5) - Vector((0, 0, .6))], (0, 1, -.15), y1 - y0 - .6, y1 - y0 + .4, .1)
            for at in range(5):
                v = (y0 + (y1 - y0) * at / 4) / 10.5
                bars(s, [a.lerp(b, x0 / long).lerp(d.lerp(c, x0 / long), v) - Vector((0, 0, .7))], (1, 0, -.2), x1 - x0 - .4, x1 - x0 + .4, .1)
    s.box((10, 10, 5.4), (1.1, 1.1, 9.6), 'wood_dark')
    for x, y, high in ((8.4, 17.4, 6.4), (13.8, 16, 4.6), (16.8, 15.6, 5.4)):
        s.box((x, y, high / 2), (.9, .9, high), 'wood_dark', turned(s.chance.uniform(-20, 20)) @ turned(s.chance.uniform(-5, 5), 'X'))
    for x, y, turn, dip in ((15.8, 8, 30, 24), (17.4, 10, -20, 18), (18.4, 7.4, 60, 30), (14.4, 11, 80, 12)):
        s.box((x, y, 4.3), (4.4, .9, .3), 'wood_orange', turned(turn) @ turned(dip, 'Y'))
    # The doorway at its back, blown out.
    for x, y, wide in ((12, 16.4, 2.4), (14.4, 17, 2), (13, 18.2, 2.2), (10.8, 18, 1.8), (15.6, 18, 1.6)):
        s.stone((x, y, .8), (wide, wide * .8, wide * .7), top, .5, 1)
    bars(s, [(10.6 + at * .7, 15, 4) for at in range(6)], (.1, .8, -.6), 2.6, 4.4, .09)
    bags(s, (9.6, 2.4, .5), (26.6, 2.2, .4), 2, 1.9)
    bags(s, (8.6, 19.6, .4), (17.6, 19.8, .3), 2, 1.9)
    for x, y, turn in ((1.2, 3.4, 30), (27.6, 1.6, 70), (27.4, 15.6, 10), (2, 18.6, 100), (22, 20, 40)):
        stake_cross(s, x, y, turn)
    wire_coil(s, (3, 20.6, 0), (24, 20.8, 0), 1.5, 9)
    wire_coil(s, (27.8, 3, 0), (28, 16, 0), 1.5, 6)
    wire_coil(s, (1, 6, 0), (1.4, 17, 0), 1.3, 5)
    for x, y in ((4.2, 3.4), (18.6, 18), (7.4, 17.4), (26.6, 11)):
        put(s, thorn_bush, (16, 1.9, 3.2), (x, y, .3))
    s.foot = (14.5, 11)
