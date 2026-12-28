"""What stands between the houses of Fallout Tactics: sandbags, track, fences, plants, stones, lamps, wrecks and huts."""
import math

from mathutils import Vector

from shapes import turned

MODELS = {}


def model(*variants):
    """Registers a maker under its own name, or once for each variant: a name and what the maker is given."""
    def register(make):
        for name, *given in variants or [(make.__name__,)]:
            MODELS[name] = (make, given)
        return make
    return register


# ---- sandbags ------------------------------------------------------------------------------------------------------

BAG = 'sackcloth'


def bag_stack(s, middle, courses, long=3.1, leaning=False):
    for course in range(courses):
        slip = s.chance.uniform(-.12, .12)
        turn = turned(s.chance.uniform(-3, 3)) @ turned(s.chance.uniform(-2, 2), 'Y')
        s.bag((middle + slip, 1 + s.chance.uniform(-.06, .06), course * .98 + .53), long, 2.05, 1.16, BAG, turn, s.chance.uniform(0, .05))
    if leaning:
        s.bag((middle + .5, 1, courses * .98 + .75), long, 1.95, 1.05, BAG, turned(-34, 'Y'))


@model(('sandbags_1', 4, 4), ('sandbags_3', 3, 4), ('sandbags_4', 4, 4), ('sandbags_5', 4, 4), ('sandbags_6', 4, 4), ('sandbags_7', 2, 4, True), ('sandbags_8', 3, 2))
def sandbags(s, left, right, leaning=False):
    bag_stack(s, 1.5, left, leaning=leaning)
    bag_stack(s, 4.5, right)


@model()
def sandbags_post(s):
    bag_stack(s, 1.25, 4, 2.7)
    plank_post(s, 3.05, 1)


@model()
def sandbag_post(s):
    plank_post(s, 1, 1)


def plank_post(s, x, y):
    s.box((x, y, 2), (1.5, 1.5, 3.9), 'wood')
    for side in (0, 90):
        turn = turned(side)
        for front in (-1, 1):
            for edge in (-1, 1):
                s.box(Vector((x, y, 2)) + turn @ Vector((edge * .72, front * .8, 0)), (.26, .16, 4), 'wood', turn)
            for height in (.2, 3.8):
                s.box(Vector((x, y, height)) + turn @ Vector((0, front * .8, 0)), (1.3, .16, .3), 'wood', turn)
            s.box(Vector((x, y, 2)) + turn @ Vector((0, front * .8, 0)), (.24, .12, 3.7), 'wood', turn @ turned(20, 'Y'))
    s.box((x, y, 4.02), (1.9, 1.9, .14), 'wood')


@model(('sandbags_wire_1', 3), ('sandbags_wire_2', 2), ('sandbags_wire_3', 2))
def sandbags_wire(s, bags):
    for at in range(bags):
        s.bag((1.2 + at * 3.6 / (bags - 1) * .98, 1, .5 + s.chance.uniform(-.05, .05)), 3.0, 1.8, 1.0, BAG, turned(s.chance.uniform(-8, 8)))
    s.bag((3 + s.chance.uniform(-.7, .7), 1, 1.3), 2.8, 1.6, .9, BAG, turned(s.chance.uniform(-10, 10)))
    for x in (.15, 5.85):
        s.box((x, 1, 2.05), (.22, .22, 4.1), 'rust_dark', turned(s.chance.uniform(-3, 3), 'Y'))
    for height in (2.35, 3.15, 3.9):
        strand(s, (.15, 1, height), (5.85, 1, height - .1), 9)
    coil(s, (.3, 1, 2.9), (5.7, 1, 2.8), .72, 6)
    for _ in range(14):
        blade(s, (s.chance.uniform(.2, 5.8), s.chance.choice((-.1, 2.1)), 0), .6, 'dry_leaf')


def strand(s, start, end, barbs, sag=.12):
    start, end = Vector(start), Vector(end)
    path = [start.lerp(end, t / 6) + Vector((0, s.chance.uniform(-.03, .03), -sag * math.sin(math.pi * t / 6))) for t in range(7)]
    s.rod(path, .028, 'rust_dark', 3, False)
    for at in range(barbs):
        spot = start.lerp(end, (at + .5) / barbs) + Vector((0, 0, -sag * math.sin(math.pi * (at + .5) / barbs)))
        lean = Vector((s.chance.uniform(-1, 1), s.chance.uniform(-1, 1), 1)).normalized() * .13
        s.rod([spot - lean, spot + lean], .022, 'rust_dark', 3, False)


def coil(s, start, end, radius, loops, steps=11):
    start, end = Vector(start), Vector(end)
    along = (end - start).normalized()
    side = along.cross(Vector((0, 0, 1))).normalized()
    up = side.cross(along)
    path = []
    for at in range(loops * steps + 1):
        angle = math.tau * at / steps
        wide = radius * (1 + .12 * math.sin(at * 1.7) + s.chance.uniform(-.05, .05))
        path.append(start.lerp(end, at / (loops * steps)) + (side * math.cos(angle) + up * math.sin(angle)) * wide)
        if at % 4 == 0:
            lean = (side * math.sin(angle) - up * math.cos(angle) + along * .6).normalized() * .12
            s.rod([path[-1] - lean, path[-1] + lean], .02, 'iron', 3, False)
    s.rod(path, .03, 'iron', 3, False)


def blade(s, foot, height, stuff):
    foot = Vector(foot)
    lean = Vector((s.chance.uniform(-.4, .4), s.chance.uniform(-.4, .4), 1)) * height
    s.rod([foot, foot + lean * .55, foot + lean + Vector((lean.x * .3, lean.y * .3, -.06))], [.05, .04, .006], stuff, 3, False)


@model()
def sandbag_heap(s):
    """A wall that comes down in steps to one side: 2 deep, 17 long, 5 high."""
    for course in range(5):
        length = 17 - course * 2.6
        count = round(length / 2.8)
        for at in range(count):
            s.bag(((at + .5) * length / count, 1 + s.chance.uniform(-.08, .08), course + .52), length / count * 1.08, 2, 1.12, BAG, turned(s.chance.uniform(-4, 4)))


# ---- barbed wire ---------------------------------------------------------------------------------------------------

@model(('wire_drum_a',), ('wire_drum_b',))
def wire_drum(s):
    """A wooden cask standing up with barbed wire wound about it: 3, 3 and 4."""
    s.drum((1.5, 1.5, 0), [(0, 1.12), (.06, 1.2), (1.6, 1.3), (3.1, 1.2), (3.16, 1.1)], 'wood', 16)
    for high in (.3, 1.05, 1.95, 2.7):
        s.drum((1.5, 1.5, high), [(0, 1.22), (.03, 1.31), (.16, 1.31), (.19, 1.22)], 'rust_dark', 16)
    for ring in range(5):
        high, lean = s.chance.uniform(.7, 3.1), s.chance.uniform(-.5, .5)
        radius = s.chance.uniform(1.4, 1.65)
        path = []
        for t in range(19):
            angle = math.tau * t / 18
            wide = radius * s.chance.uniform(.95, 1.05)
            path.append(Vector((1.5 + math.cos(angle) * wide, 1.5 + math.sin(angle) * wide, max(.05, high + math.cos(angle + ring) * lean))))
        s.rod(path, .03, 'iron', 3, False)
        for spot in path[::2]:
            lift = Vector((s.chance.uniform(-1, 1), s.chance.uniform(-1, 1), 1)).normalized() * .14
            s.rod([spot - lift, spot + lift], .022, 'iron', 3, False)


@model(('wire_cross_a',), ('wire_cross_b',))
def wire_cross(s):
    for lean in (-1, 1):
        for depth in (-1, 1):
            foot = Vector((1.5 + lean * 1.15, 1.5 + depth * .75, 0))
            head = Vector((1.5 - lean * 1.05, 1.5 + depth * .2 * lean, 4.0 + s.chance.uniform(-.2, .2)))
            if depth * lean > 0 or s.chance.random() < .8:
                s.rod([foot, foot.lerp(head, .5), head], .15, 'wood', 6)
    s.rod([(1.5, .3, 2.05), (1.5, 2.7, 2.1)], .13, 'wood', 6)
    s.rod([Vector((1.5 + math.cos(t * 1.1) * .32, .9 + t * .13, 2.1 + math.sin(t * 1.1) * .32)) for t in range(10)], .03, 'rust_dark', 3, False)


# ---- rails ---------------------------------------------------------------------------------------------------------

# Rough ground swells a little. The track lies that much higher, or its sleepers would drown in it.
BED = .28


def rail(s, x, path):
    """An iron rail along Y at one side of the track. The path tells how far each point is moved sideways and up."""
    def beam(low, high, wide):
        rings = [s.add([(x + aside - wide, y, lift + low), (x + aside + wide, y, lift + low), (x + aside + wide, y, lift + high), (x + aside - wide, y, lift + high)]) for y, aside, lift in path]
        for one, two in zip(rings, rings[1:]):
            for a in range(4):
                b = (a + 1) % 4
                s.face((one + a, two + a, two + b, one + b), 'rust', [(0, 0), (.2, 0), (.2, .1), (0, .1)])
        s.face([rings[0] + a for a in range(4)], 'rust')
        s.face([rings[-1] + a for a in reversed(range(4))], 'rust')
    beam(BED + .24, BED + .33, .42)
    beam(BED + .33, BED + .86, .11)
    beam(BED + .86, BED + 1.08, .24)


def sleeper(s, y, start=0, end=8, tilt=0):
    middle = (start + end) / 2
    s.box((middle, y, (BED + .26) / 2 + abs(tilt) * .01), (end - start, 1.25, BED + .26), 'wood_grey', turned(tilt * .3) @ turned(tilt, 'Y'))
    for _ in range(3):
        s.box((middle + s.chance.uniform(-1, 1), y + s.chance.uniform(-.4, .4), BED + .27), ((end - start) * .7, .1, .06), 'wood_grey', turned(s.chance.uniform(-2, 2)))
    for broken in ([end] if end < 7.5 else []) + ([start] if start > .5 else []):
        for splinter in range(4):
            s.box((broken + s.chance.uniform(-.1, .5), y - .45 + splinter * .3, BED + .12), (1.1, .2, .13), 'wood_grey', turned(s.chance.uniform(-9, 9)))


STRAIGHT = [(0, 0, 0), (4, 0, 0), (8, 0, 0)]
LIFTED = [(0, 0, 0), (4.6, 0, 0), (6, .05, .12), (7.2, .2, .45), (8, .35, .85)]
BUCKLED = [(0, -.55, .1), (1.6, -.3, .05), (3, .1, 0), (4.6, .25, 0), (6.4, .1, 0), (8, 0, 0)]
KINKED = [(0, .9, .15), (1.6, .5, .05), (3.1, .2, 0), (4.6, 0, 0), (6.4, -.05, .1), (8, -.2, .5)]


@model(('tram_track_1', LIFTED, LIFTED, True), ('tram_track_2', BUCKLED, STRAIGHT, False), ('tram_track_3', STRAIGHT, KINKED, False), ('tram_track_4', STRAIGHT, STRAIGHT, False))
def tram_track(s, near, far, torn):
    rail(s, 1.15, near)
    rail(s, 6.85, far)
    sleeper(s, 1.7)
    if torn:
        sleeper(s, 5.9, 0, 3, 2)
        sleeper(s, 5.7, 5.2, 8, -2)
    else:
        sleeper(s, 5.9, 0, 8, s.chance.uniform(-1, 1))


@model()
def tram_track_broken(s):
    rail(s, 1.15, STRAIGHT)
    rail(s, 6.85, [(6.6, .1, 0), (8, .2, .06)])
    sleeper(s, 1.7, 0, 6.6, 1)
    sleeper(s, 5.9)


# ---- fences --------------------------------------------------------------------------------------------------------

def pipe_frame(s, length, height, stuff, radius, corner=1.1):
    def bend(x, way):
        return [Vector((x + way * corner * (1 - math.cos(a)), .5, height - corner + corner * math.sin(a))) for a in (math.radians(d) for d in (0, 30, 60, 90))]
    s.rod([(radius, .5, 0), *bend(radius, 1), *reversed(bend(length - radius, -1)), (length - radius, .5, 0)], radius, stuff, 8)


def mesh_wires(s, x0, x1, z0, z1, step=.85):
    for at in range(1, round((x1 - x0) / step)):
        x = x0 + at * step
        s.rod([(x, .5, z0), (x + s.chance.uniform(-.06, .06), .5 + s.chance.uniform(-.05, .05), (z0 + z1) / 2), (x, .5, z1)], .022, 'rust_dark', 3, False)
    for at in range(1, round((z1 - z0) / step)):
        z = z0 + at * step
        s.rod([(x0, .5, z), ((x0 + x1) / 2, .5, z + s.chance.uniform(-.06, .06)), (x1, .5, z)], .022, 'rust_dark', 3, False)


def corrugated(s, x, width, foot, heads, stuff, y=.5, fold=None, gone=()):
    """A sheet of ribbed iron with a torn top edge. A fold bends everything above a height backwards."""
    ribs = max(2, round(width / .34))
    rows = 8
    grid = []
    for r in range(rows + 1):
        row = []
        for c in range(ribs * 2 + 1):
            share = c / (ribs * 2)
            place = share * (len(heads) - 1)
            at = min(int(place), len(heads) - 2)
            head = heads[at] + (heads[at + 1] - heads[at]) * (place - at)
            z, back = foot + (head - foot) * r / rows, y + (.07 if c % 2 else -.07)
            if fold and z > fold:
                over = z - fold
                back += over * .82
                z = fold + over * .5 - over * over * .03
            row.append((x + share * width, back, z))
        grid.append(row)
    s.sheet(grid, .05, stuff, gone)


@model(('iron_fence_1', 'patched'), ('iron_fence_2', 'whole'), ('iron_fence_3', 'whole'), ('iron_fence_5', 'bare'), ('iron_fence_6', 'torn'), ('iron_fence_7', 'bent'))
def iron_fence(s, state):
    """A gate of pipe, 7 long and 8 high, closed with rusted strips of iron and topped with wire."""
    pipe_frame(s, 7, 8, 'iron_pale', .19)
    mesh_wires(s, .3, 6.7, .2, 7.7)
    strips = 8
    for at in range(strips):
        x = .32 + at * 6.4 / strips
        tops = {'whole': 6.7, 'patched': 6.3, 'torn': (6.4, 6, 2.3, 1.6, 2, 5.6, 6.6, 6.7)[at], 'bare': (5.4, 1.6, .9, .7, .8, 1, 4.6, 5.3)[at], 'bent': 6.9}[state]
        heads = [tops + s.chance.uniform(-.45, .35) for _ in range(3)]
        if state == 'bent' and at in (4, 5):
            corrugated(s, x, .84, 5.2, heads, 'rust_red', .42 + s.chance.uniform(-.04, .04), fold=4.4)
            corrugated(s, x, .84, .1, [2.1 + s.chance.uniform(-.6, .6) for _ in range(3)], 'rust_red', .42)
            continue
        gone = {(r, c) for r in range(1, 7) for c in range(4) if s.chance.random() < .16} if state == 'patched' else ()
        corrugated(s, x, .84, .05 + s.chance.uniform(0, .25), heads, s.chance.choice(('rust_red', 'rust_red', 'rust', 'rust_dark')), .42 + s.chance.uniform(-.05, .05), 4.4 if state == 'bent' else None, gone)
        if state in ('torn', 'bare') and tops < 3:
            corrugated(s, x, .84, 6.4, [7.2 + s.chance.uniform(-.2, .3) for _ in range(3)], 'rust', .42) if s.chance.random() < .3 else None
    coil(s, (.5, .5, 8.0), (6.5, .5, 8.0), .42, 5, 9)


@model()
def iron_fence_post(s):
    s.box((.5, .5, 4.7), (.62, .62, 9.4), 'rust')
    for x, y in ((0, 0), (1, 0), (0, 1), (1, 1)):
        s.box((.2 + x * .6, .2 + y * .6, 4.7), (.18, .18, 9.5), 'rust_dark')
    for height in (.25, 3.2, 6.3, 8.6):
        s.box((.5, .5, height), (.95, .95, .22), 'rust_dark')
    s.drum((.5, .5, 9.45), [(0, .55), (.3, .42), (.55, .1)], 'rust', 4, turned(45))


@model(('wire_fence_1', 'whole'), ('wire_fence_2', 'low'), ('wire_fence_3', 'eaten'), ('wire_fence_4', 'gone'))
def wire_fence(s, state):
    """A frame of rusty pipe, 6 long and 12 high, whose mesh is torn and whose lower half is closed with ribbed iron."""
    for x in (.12, 5.88):
        s.rod([(x, .5, 0), (x, .5, 11.9)], .13, 'rust', 7)
    s.rod([(.12, .5, 11.9), (5.88, .5, 11.9)], .13, 'rust', 7)
    heads = {'whole': [8.4, 7.6, 7.9, 7.3, 8.2], 'low': [7.7, 5.9, 5.6, 6.4, 7], 'eaten': [8.6, 7.7, 7, 7.2, 6.4], 'gone': [7.6, 7.8, 7.7, 7.4, 6.9]}[state]
    gone = {(r, c) for r in range(1, 7) for c in range(4, 24) if math.hypot(r - 3.6, (c - 13) / 3) < 1.7 + s.chance.uniform(-.6, .6)} if state == 'eaten' else ()
    corrugated(s, .2 if state != 'gone' else 0, 5.6 if state != 'gone' else 4.6, .1, heads, 'rust_red' if state != 'low' else 'rust', .5, None, gone)
    rags = {'whole': (1.4, 9.4), 'low': (4, 9.2), 'eaten': (.4, 9.8), 'gone': (3, 8.6)}[state]
    diamond_mesh(s, rags[0], rags[0] + 1.9, rags[1], 11.85)


def diamond_mesh(s, x0, x1, z0, z1, step=.36):
    count = int((x1 - x0 + z1 - z0) / step)
    for way in (1, -1):
        for at in range(count):
            reach = at * step
            a = Vector((min(x1, x0 + reach), .5, z1 - max(0, reach - (x1 - x0))))
            b = Vector((max(x0, x0 + reach - (z1 - z0)), .5, z1 - min(z1 - z0, reach)))
            if s.chance.random() < .22:
                b = a.lerp(b, s.chance.uniform(.3, .8))
            if way < 0:
                a.x, b.x = x0 + x1 - a.x, x0 + x1 - b.x
            if (a - b).length > .1:
                s.rod([a, b], .02, 'rust_dark', 3, False)


@model()
def wire_fence_post(s):
    s.rod([(.5, .5, 0), (.5, .5, 11.9)], .2, 'rust', 8)
    s.stone((.5, .5, 11.9), (.6, .6, .5), 'rust', .1, 1)


# ---- trees and bushes ----------------------------------------------------------------------------------------------

def bough(s, start, way, length, thick, depth, stuff, twigs, leaves=0, leaf='leaf_brown', droop=0.0, sides=4):
    steps = 4 if depth else 3
    path, radii, way = [Vector(start)], [thick], way.normalized()
    for step in range(steps):
        way = (way + Vector((s.chance.uniform(-.2, .2), s.chance.uniform(-.2, .2), s.chance.uniform(-.05, .2) - droop))).normalized()
        path.append(path[-1] + way * length / steps)
        radii.append(thick * (1 - (step + 1) / steps * .82))
    s.rod(path, radii, stuff, sides if depth else 3, False)
    if depth:
        for twig in range(twigs):
            at = s.chance.uniform(.3, 1)
            place = at * steps
            i = min(int(place), steps - 1)
            root = path[i].lerp(path[i + 1], place - i)
            ahead = (path[i + 1] - path[i]).normalized()
            side = Vector((s.chance.uniform(-1, 1), s.chance.uniform(-1, 1), s.chance.uniform(-.1, .9))).normalized()
            bough(s, root, ahead * .9 + side * .75, length * s.chance.uniform(.3, .5), max(.022, thick * .42), depth - 1, stuff, max(2, twigs - 1), leaves, leaf, droop)
    for _ in range(leaves if not depth else 0):
        spot = path[-1].lerp(path[1], s.chance.random()) + Vector((s.chance.uniform(-.12, .12), s.chance.uniform(-.12, .12), s.chance.uniform(-.12, .05)))
        leaflet(s, spot, s.chance.uniform(.28, .48), leaf)


def leaflet(s, spot, size, stuff, way=None):
    way = (way or Vector((s.chance.uniform(-1, 1), s.chance.uniform(-1, 1), s.chance.uniform(-.7, .3)))).normalized()
    side = way.cross(Vector((s.chance.uniform(-.4, .4), s.chance.uniform(-.4, .4), 1))).normalized() * size * .3
    lift = way.cross(side).normalized() * size * .08
    first = s.add([spot, spot + way * size * .5 + side + lift, spot + way * size, spot + way * size * .5 - side + lift])
    uv = [(0, 0), (size * .12, size * .07), (size * .25, 0), (size * .12, -size * .07)]
    s.face(range(first, first + 4), stuff, uv)
    s.face([first + 3, first + 2, first + 1, first], stuff, uv[::-1])


@model(('sapling_1', 17.6, 15, 0), ('sapling_2', 15.5, 12, 0), ('sapling_3', 10.6, 13, 0), ('sapling_4', 18.7, 15, 1), ('sapling_5', 13, 14, 2), ('sapling_6', 10.4, 14, 2))
def sapling(s, height, boughs, leaves):
    """A young tree with one straight trunk and thin boughs that reach up, bare or with a few brown leaves."""
    trunk = [Vector((math.sin(t * .9) * .09, math.cos(t * 1.3) * .08, height * t / 9 - .4 * (t == 0))) for t in range(10)]
    s.rod(trunk, [.42 * height / 17.6 ** .5 / 4.2 * (1 - t / 9 * .93) + .02 for t in range(10)], 'bark_pale', 7, False)
    for at in range(boughs):
        share = .16 + .8 * at / boughs
        angle = at * 2.4 + s.chance.uniform(-.4, .4)
        root = Vector((0, 0, height * share))
        length = height * (.34 - .27 * share) * s.chance.uniform(.8, 1.15)
        bough(s, root, Vector((math.cos(angle), math.sin(angle), .75 + share * .7)), length, .15 * (1.15 - share) + .03, 1, 'bark_pale', 5, leaves)


@model()
def gum_tree(s):
    """A tall bare trunk with a small crown of narrow leaves and grass at its foot."""
    height = 19
    s.rod([(math.sin(t) * .06, math.cos(t * 1.4) * .06, height * t / 9 - .4 * (t == 0)) for t in range(10)], [.34 - .026 * t for t in range(10)], 'bark_tan', 8, False)
    for at in range(8):
        angle, share = at * 2.4, .6 + at * .05
        s_way = Vector((math.cos(angle), math.sin(angle), .8))
        bough(s, (0, 0, height * share), s_way, 3.9 - at * .22, .12, 1, 'bark_tan', 4, 4, 'leaf')
    for _ in range(26):
        angle = s.chance.uniform(0, math.tau)
        blade(s, (math.cos(angle) * .4, math.sin(angle) * .4, 0), s.chance.uniform(1.2, 2.4), 'dry_leaf')


@model(('dead_tree_1', 25, 'spire'), ('dead_tree_4', 20, 'fork'), ('dead_tree_5', 19, 'fork'))
def dead_tree(s, height, form):
    trunk = height * (.95 if form == 'spire' else .42)
    s.rod([(math.sin(t * 1.1) * .16, math.cos(t * .8) * .14, trunk * t / 7 - .5 * (t == 0)) for t in range(8)], [.95 - (.12 if form == 'spire' else .045) * t for t in range(8)], 'bark_grey', 9, False)
    if form == 'spire':
        for at in range(20):
            share, angle = .22 + at * .036, at * 2.4
            bough(s, (0, 0, height * share), Vector((math.cos(angle), math.sin(angle), .35 + share * .6)), height * (.36 - share * .26), .32 * (1.1 - share) + .05, 2, 'bark_grey', 3)
    else:
        for at in range(5):
            angle = at * 2.4 + s.chance.uniform(-.3, .3)
            bough(s, (0, 0, trunk - .2 - at * .35), Vector((math.cos(angle), math.sin(angle), 1.15)), height * s.chance.uniform(.55, .72), .42, 2, 'bark_grey', 4, sides=6)


@model(('weeping_tree', 'bark_pale'), ('weeping_tree_snow', 'bark_frost'))
def weeping_tree(s, bark):
    height = 22
    for lean in (-1, 1):
        path = [Vector((lean * .12, 0, -.5)), Vector((lean * .2, 0, 6)), Vector((lean * .8, .1, 10)), Vector((lean * 2.4, .2, 15)), Vector((lean * 3.6, .2, height * .86))]
        s.rod(path, [.5, .42, .33, .22, .1], bark, 8, False)
        for at in range(15):
            root = path[2].lerp(path[4], at / 15)
            angle = s.chance.uniform(-1.7, 1.7) + (0 if lean > 0 else math.pi)
            reach, fall = s.chance.uniform(3, 6.5), s.chance.uniform(5, 11)
            out = Vector((math.cos(angle), math.sin(angle), 0))
            for strand_ in range(3):
                bend = turned(s.chance.uniform(-16, 16)) @ out
                s.rod([root, root + bend * reach * .4 + Vector((0, 0, 1.8)), root + bend * reach * .8 + Vector((0, 0, 1.2)), root + bend * reach + Vector((0, 0, -fall * .4)), root + bend * reach * 1.04 + Vector((0, 0, -fall))],
                      [.09, .06, .04, .03, .012], bark, 3, False)
    if bark == 'bark_frost':
        s.stone((0, 0, 0), (3.2, 2.8, 1), 'snow', .25, 3, foot=0)


@model(('thorn_bush_a', 46, 6.2, 5.2), ('thorn_bush_b', 42, 5.6, 4.6), ('thorn_bush_c', 15, 5.8, 3.4), ('thorn_small_a', 18, 2.7, 2.3), ('thorn_small_b', 15, 2.4, 2.0))
def thorn_bush(s, stems, reach, height):
    """Thin arching stems from one root, with narrow yellow leaves towards their ends."""
    for at in range(stems):
        angle, out = at * 2.4, s.chance.uniform(.25, 1)
        way = Vector((math.cos(angle), math.sin(angle), 0)) * reach * out
        high = height * (1.1 - out * .55) * s.chance.uniform(.8, 1.05)
        path = [Vector((s.chance.uniform(-.15, .15), s.chance.uniform(-.15, .15), -.1)), way * .3 + Vector((0, 0, high * .62)), way * .66 + Vector((0, 0, high)), way + Vector((0, 0, high * s.chance.uniform(.7, 1)))]
        s.rod(path, [.07, .05, .035, .01], 'twig_dry', 3, False)
        for leaf in range(7 if reach > 4 else 4):
            place = s.chance.uniform(1.1, 3)
            i = min(int(place), 2)
            spot = path[i].lerp(path[i + 1], place - i)
            leaflet(s, spot, s.chance.uniform(.32, .72) * (1 if reach > 4 else .6), 'leaf_yellow', way.normalized() + Vector((s.chance.uniform(-.7, .7), s.chance.uniform(-.7, .7), s.chance.uniform(-.8, .4))))


@model(('low_scrub_a',), ('low_scrub_b',))
def low_scrub(s):
    """The small upright tufts that dot the open ground: knee high and no wider than a hand."""
    for at in range(26):
        angle, out = at * 2.4, s.chance.uniform(.1, 1)
        foot = Vector((math.cos(angle), math.sin(angle), 0)) * .3 * out
        head = foot * 2.1 + Vector((0, 0, s.chance.uniform(1.5, 2.9) * (1.15 - out * .5)))
        s.rod([foot, foot.lerp(head, .6), head], [.03, .025, .008], 'twig_dry', 3, False)
        for _ in range(5):
            leaflet(s, foot.lerp(head, s.chance.uniform(.3, 1)), s.chance.uniform(.28, .5), 'leaf_olive')


# ---- stones --------------------------------------------------------------------------------------------------------

@model(('field_stones_a', 13, 11, 8), ('field_stones_b', 9, 8, 6), ('field_stones_c', 12, 10, 9), ('field_stones_d', 7, 4, 5), ('field_stone', 7, 6, 1))
def field_stones(s, wide, deep, count):
    """Smooth round boulders of the plains, big ones with small ones between them."""
    if count == 1:
        s.stone((wide / 2, deep / 2, 1.5), (wide, deep, 4.2), 'stone_olive', .1, 3, foot=0)
        return
    for at in range(count):
        size = (3.1 if at < 2 else 2.1 if at < 5 else 1.2) * min(1, deep / 9 + .1) * s.chance.uniform(.85, 1.15)
        x = wide / 2 + math.cos(at * 2.4) * (wide / 2 - size * .6) * (at + .6) / count
        y = deep / 2 + math.sin(at * 2.4) * (deep / 2 - size * .6) * (at + .6) / count
        s.stone((x, y, size * .33), (size * 1.35, size * 1.15, size * .95), 'stone_olive', .1, 2, foot=0)


@model(('cliff_rock_a', 16, 15, 9), ('cliff_rock_b', 10, 12, 6), ('cliff_rock_c', 18, 11, 6))
def cliff_rock(s, wide, deep, high):
    """A lump of weathered rock with rubble at its foot."""
    s.stone((wide / 2, deep / 2, high * .38), (wide * .8, deep * .8, high * 1.25), 'stone_tan', .42, 4, foot=0)
    s.stone((wide * .28, deep * .34, high * .2), (wide * .42, deep * .46, high * .7), 'stone_tan', .4, 3, foot=0)
    for at in range(12):
        size, angle = s.chance.uniform(.7, 1.9), at * 2.4
        s.stone((wide / 2 + math.cos(angle) * wide * .43, deep / 2 + math.sin(angle) * deep * .43, size * .3), (size * 1.2, size, size * .8), 'stone_tan', .3, 2, foot=0)


@model()
def cliff_pillar(s):
    """A block of standing rock with a tall splinter beside it, dry grass and rubble at its foot: 24, 13 and 20."""
    s.stone((9, 6.5, 4), (12, 9, 14), 'stone_tan', .34, 4, foot=0)
    s.stone((19.5, 7.5, 8), (4.4, 4.2, 24), 'stone_tan', .2, 4, foot=0)
    for at in range(16):
        size, angle = s.chance.uniform(.8, 2.4), at * 2.4
        s.stone((12 + math.cos(angle) * 10.4, 6.5 + math.sin(angle) * 5.2, size * .3), (size * 1.2, size, size * .8), 'stone_tan', .3, 2, foot=0)
    for _ in range(90):
        angle = s.chance.uniform(0, math.tau)
        blade(s, (12 + math.cos(angle) * 10.5, 6.5 + math.sin(angle) * 5.4, 0), s.chance.uniform(1.4, 2.6), 'dry_leaf')


@model(('cave_rock_a', 10, 11, 9), ('cave_rock_b', 4, 5, 5), ('cave_rock_c', 8, 8, 7), ('cave_stone', 6, 6, 1))
def cave_rock(s, wide, deep, count):
    if count == 1:
        s.stone((wide / 2, deep / 2, 1.5), (wide, deep, 4.2), 'stone_cave', .24, 3, foot=0)
        return
    for at in range(count):
        size = (.44 if at < 2 else .32 if at < 5 else .2) * min(wide, deep) * s.chance.uniform(.85, 1.15)
        x = wide / 2 + math.cos(at * 2.4) * (wide / 2 - size * .5) * (at + .5) / count
        y = deep / 2 + math.sin(at * 2.4) * (deep / 2 - size * .5) * (at + .5) / count
        s.stone((x, y, size * .33), (size * 1.3, size * 1.15, size * .95), 'stone_cave', .3, 2, foot=0)


@model()
def gravel_pit(s):
    """A ring of pale stones, 7 across, with the bare ground inside."""
    for ring, reach in enumerate((2.7, 3.05)):
        for at in range(30):
            angle = math.tau * (at + ring * .5) / 30
            size = s.chance.uniform(.45, .8)
            s.stone((3.5 + math.cos(angle) * reach, 3.5 + math.sin(angle) * reach * .97, .16 + (.12 if ring == 0 else 0)), (size * 1.2, size, size * .8), 'stone_tan' if at % 3 else 'soil', .3, 1, foot=0)


@model()
def ringed_grave(s):
    """A sunken grave with a ring of pale stones: 5 wide and 9 long."""
    s.stone((2.5, 4.5, -.2), (3.9, 7.8, 1), 'soil', .12, 3, foot=0)
    for at in range(34):
        angle = math.tau * at / 34
        size = s.chance.uniform(.55, .85)
        s.stone((2.5 + math.cos(angle) * 2.05, 4.5 + math.sin(angle) * 4.05, .16), (size, size * 1.15, size * .7), 'stone_pale', .25, 1, foot=0)


@model()
def stone_coffin(s):
    """A pale sarcophagus on a step, with a cracked lid: 4 wide, 10 long and 2 high."""
    s.box((2, 5, .18), (4, 10, .36), 'stone_pale')
    s.box((2, 5, .95), (3.1, 9.1, 1.2), 'stone_pale')
    s.box((2, 5, 1.62), (3.4, 9.4, .16), 'stone_pale')
    s.box((2, 5, 1.8), (3.3, 9.3, .34), 'stone_pale', None, .86)
    crack = [(1.9 + math.sin(t * 2.3) * .35, 1.4 + t * .8, 1.985) for t in range(10)]
    s.rod(crack, [.03, .09, .06, .11, .07, .1, .05, .08, .06, .02], 'black', 4, False, .3)
    for x in (.5, 3.5):
        for y in (.9, 5, 9.1):
            s.box((x, y, .95), (.22, .4, 1.15), 'stone_pale')


# ---- fire and light ------------------------------------------------------------------------------------------------

def flame(s, foot, height, wide):
    foot = Vector(foot)
    for stuff, count, share in (('flame_core', 5, .62), ('flame_edge', 8, 1)):
        for at in range(count):
            angle = at * 2.4
            out = Vector((math.cos(angle), math.sin(angle), 0)) * wide * (.12 if stuff == 'flame_core' else .3)
            tall = height * share * s.chance.uniform(.65, 1)
            s.rod([foot + out, foot + out * 1.25 + Vector((0, 0, tall * .25)), foot + out * .8 + Vector((s.chance.uniform(-.1, .1), s.chance.uniform(-.1, .1), tall * .6)), foot + out * s.chance.uniform(-.2, .9) + Vector((0, 0, tall))],
                  [wide * .17, wide * .2, wide * .12, .01], stuff, 5, False)


@model()
def skull_brazier(s):
    """A bowl of fire on an iron rod that stands in a heap of skulls: 4 wide and 8 high."""
    for layer, (count, radius) in enumerate(((9, 1.4), (6, .95), (4, .55), (2, .25))):
        for at in range(count):
            angle = math.tau * (at + layer * .5) / count
            spot = Vector((2 + math.cos(angle) * radius, 2 + math.sin(angle) * radius, .43 + layer * .78))
            s.skull(spot, 1.02, turned(math.degrees(angle) + 90 + s.chance.uniform(-25, 25)) @ turned(s.chance.uniform(-12, 12), 'Y'))
    s.stone((2, 2, .9), (2, 2, 2.4), 'bone', .1, 2, foot=0)
    s.rod([(2, 2, 0), (2, 2, 5.6)], .11, 'iron', 7)
    s.drum((2, 2, 5.5), [(0, .15), (.12, .55), (.42, .98), (.5, 1.02), (.5, .94), (.28, .6), (.2, .1)], 'iron', 16)
    flame(s, (2, 2, 5.75), 2.5, 1.25)


@model()
def skull_lamp(s):
    """A skull on a bracket with fire in it: 2 wide and 3 high."""
    s.skull((1, .9, 1.0), 1.7)
    s.box((1, 1.75, .9), (.5, .25, 1.2), 'iron')
    s.rod([(1, 1.7, .4), (1, 1.1, .15), (1, .9, .3)], .07, 'iron', 6)
    flame(s, (1, .95, 1.55), 1.5, .9)


@model(('wall_lamp_lit', True), ('wall_lamp', False))
def wall_lamp(s, lit):
    """Two small lamps on one bracket: 4 long, 2 deep, 3 high."""
    s.box((2, 1.85, 1.2), (.7, .2, 1), 'iron')
    for x in (1, 3):
        s.rod([(2, 1.75, 1), (2 + (x - 2) * .5, 1.35, .45), (x, 1.05, .55), (x, 1, 1.05)], .06, 'iron', 6)
        s.drum((x, 1, 1.0), [(0, .28), (.12, .32), (.2, .2)], 'iron', 10)
        s.drum((x, 1, 1.2), [(0, .2), (.35, .3), (.75, .24), (.95, .12)], 'lamp_lit' if lit else 'porcelain', 10)
        s.drum((x, 1, 2.0), [(0, .42), (.1, .36), (.5, .1), (.62, .05)], 'iron', 10)


@model()
def open_flame(s):
    flame(s, (1, 1, 0), 4.6, 1.7)


# ---- seats ---------------------------------------------------------------------------------------------------------

@model()
def garden_seat(s):
    """What is left of an iron garden bench: 4 wide, 2 deep, 3 high."""
    for x in (.2, 3.8):
        s.rod([(x, .1, 0), (x, .25, .5), (x, .05, 1), (x, .5, 1.35), (x, 1.5, 1.35), (x, 1.75, 2.1), (x, 1.95, 3)], .07, 'iron', 6)
        s.rod([(x, 1.95, 0), (x, 1.6, .5), (x, 1.5, 1.35)], .07, 'iron', 6)
        s.rod([Vector((x, 1 + math.cos(t * .7) * (.42 - t * .035), .75 + math.sin(t * .7) * (.42 - t * .035))) for t in range(10)], .04, 'iron', 5)
    s.rod([(.2, .3, 1.35), (3.8, .3, 1.35)], .06, 'iron', 6)
    s.rod([(.2, 1.95, 2.95), (3.8, 1.95, 2.95)], .06, 'iron', 6)
    for at, y in enumerate((.45, .85, 1.3)):
        s.box((2 + (at - 1) * .15, y, 1.45), (3.7 - at * .5, .28, .1), 'wood_dark', turned(at * 3 - 3))
    s.box((1.6, 1.8, 2.35), (2.6, .1, .3), 'wood_dark', turned(4, 'Y'))


@model()
def plank_bench(s):
    """A long plank on two trestles: 9 long, 2 deep, 2 high."""
    s.box((4.5, 1, 1.75), (9, 1.35, .2), 'wood_orange')
    for x in (1.3, 7.7):
        for lean in (-1, 1):
            s.box((x, 1 + lean * .42, .85), (.8, .2, 1.75), 'wood_orange', turned(lean * -14, 'X'))
        s.box((x, 1, .55), (.25, 1.1, .3), 'wood_orange')
    s.box((4.5, 1, .55), (6.6, .22, .3), 'wood_orange')


# ---- wrecks --------------------------------------------------------------------------------------------------------

def wheel(s, centre, radius, wide, tyre=True, turn=90):
    turn_ = turned(turn) @ turned(90, 'X')
    foot = Vector(centre) - turn_ @ Vector((0, 0, wide / 2))
    if tyre:
        s.drum(foot, [(0, radius * .62), (.02, radius * .93), (wide * .15, radius), (wide * .85, radius), (wide * .98, radius * .93), (wide, radius * .62)], 'rubber', 20, turn_)
        s.drum(foot - turn_ @ Vector((0, 0, .03)), [(0, radius * .6), (wide + .06, radius * .6)], 'rust', 14, turn_)
    else:
        s.drum(foot, [(0, radius), (.1, radius), (.18, radius * .82), (wide * .8, radius * .82), (wide * .9, radius), (wide, radius)], 'rust', 16, turn_)
    s.drum(foot - turn_ @ Vector((0, 0, .12)), [(0, radius * .22), (wide + .24, radius * .22)], 'rust_dark', 8, turn_)


@model()
def truck_cab(s):
    """The tractor of a big lorry, stripped: its cab stands at the back (+Y), its bare frame reaches forward. 12, 26 and 12."""
    # The frame and what hangs on it.
    for x in (4.1, 7.9):
        s.box((x, 12.4, 2.7), (.45, 23.6, 1), 'rust')
        s.box((x, 12.4, 3.2), (.75, 23.6, .1), 'rust')
    for y in (1.2, 4.6, 8, 11.6, 15.5):
        s.box((6, y, 2.65), (3.6, .5, .55), 'rust_dark')
    s.box((6, .5, 2.6), (8.6, .4, .7), 'rust')
    # The coupling plate, the tank and the gearbox.
    s.drum((6, 5, 3.3), [(0, 1.7), (.35, 1.75), (.45, 1.5)], 'steel_dark', 18)
    s.box((9.9, 12, 2.5), (2.4, 4, 2.1), 'rust', turned(3, 'Y'))
    s.drum((2.2, 9.7, 2.3), [(0, .8), (.1, .95), (3.7, .95), (3.8, .8)], 'copper_worn', 14, turned(90, 'X'))
    s.box((6, 14.2, 3.7), (3, 3.6, 1.7), 'rust_dark')
    for at in range(5):
        s.rod([(4.6 + at * .7, 12.4, 3.6), (5 + at * .5, 11, 4.3 - at * .15), (5.4, 9, 3.5), (5.2 + at * .3, 7.2, 3.4)], .1, 'rust_dark' if at % 2 else 'rubber', 5)
    # Axles: a double tyre behind on one side, bare hubs elsewhere.
    s.rod([(1.6, 4.4, 1.9), (10.4, 4.4, 1.9)], .38, 'rust_dark', 8)
    s.rod([(1.4, 21.6, 1.7), (10.6, 21.6, 1.7)], .34, 'rust_dark', 8)
    wheel(s, (10, 4.4, 2), 2.05, 1.2)
    wheel(s, (11.4, 4.4, 2), 2.05, 1.2)
    wheel(s, (1.9, 4.4, 1.4), 1.35, 2.3, False)
    wheel(s, (1.1, 21.6, 1.6), 1.45, 1, False)
    wheel(s, (10.9, 21.6, 1.6), 1.45, 1, False)
    # The cab, hollow, with its windows out.
    cab_x, cab_y0, cab_y1, low, high = 5.7, 16.6, 25.2, 3.1, 11.9
    paint = 'lorry_olive'
    s.box((6, cab_y0, 7.6), (cab_x * 2, .3, 8.8), paint)
    for x in (1.7, 3.8, 6, 8.2, 10.3):
        s.box((x, cab_y0 - .2, 7.4), (.35, .16, 8), paint)
    for y in (5, 7.4, 9.8):
        s.box((6, cab_y0 - .2, y), (11, .12, .28), paint)
    s.box((6, (cab_y0 + cab_y1) / 2, low), (11.2, cab_y1 - cab_y0, .3), 'rust')
    s.box((6, (cab_y0 + cab_y1) / 2 + .1, high), (11.6, cab_y1 - cab_y0 + .5, .5), 'lorry_olive', None, .93)
    s.box((6, 21.2, high + .25), (6.5, 4.5, .12), 'rust')
    s.box((6, cab_y1, 4.7), (11.2, .3, 3.3), paint)
    s.box((6, cab_y1, 11.1), (11.2, .3, 1.2), paint)
    for x in (.55, 6, 11.45):
        s.box((x, cab_y1, 8.6), (.4, .32, 5), paint)
    s.box((6, cab_y1 + .25, 4.4), (8.4, .2, 1.9), 'rust_dark')
    for row in range(5):
        s.box((6, cab_y1 + .4, 3.6 + row * .4), (8, .16, .14), 'steel_dark')
    s.box((6, cab_y1 + .6, 2.1), (11.4, .9, 1.3), 'iron')
    for side in (0, 1):
        x = .35 + side * 11.3
        s.box((x, 18.6, 7.5), (.3, 4.1, 8.6), paint)
        s.box((x, 23, 5), (.3, 4.6, 3.6), paint)
        s.box((x, 23, 10.9), (.3, 4.6, 1.5), paint)
        s.box((x, 20.8, 7.5), (.42, .3, 8.4), 'rust')
        s.box((x, 25, 8.4), (.34, .4, 5), paint)
        s.box((x + (side * 2 - 1) * .2, 22, 6.4), (.14, 1.1, .22), 'steel_dark')
        for step, height in enumerate((1.4, 2.5)):
            s.box((x + (side * 2 - 1) * .3, 23.4, height), (1, 2.6, .2), 'iron')
        s.box((x + (side * 2 - 1) * .1, 24.5, 2), (.8, .25, 2), 'iron')
        s.rod([(x + (side * 2 - 1) * .3, 25.2, 10), (x + (side * 2 - 1) * 1, 25.7, 9.8), (x + (side * 2 - 1) * 1, 25.7, 7)], .08, 'rust', 5)
        s.box((x + (side * 2 - 1) * 1, 25.6, 8.2), (.7, .15, 2.1), 'rust')
        arch = [Vector((x + (side * 2 - 1) * .1, 21.6 + math.cos(math.radians(a)) * 2.2, 1.9 + math.sin(math.radians(a)) * 2.2)) for a in range(0, 181, 20)]
        s.rod(arch, .28, 'lorry_olive', 6)
    # Seats, the wheel, and the exhausts behind.
    for x in (3.2, 8.8):
        s.box((x, 20.6, 4.6), (2.5, 2.4, .9), 'leather_dark')
        s.box((x, 19.2, 6.6), (2.5, .7, 3.6), 'leather_dark', turned(8, 'X'))
    s.rod([Vector((8.8 + math.cos(math.tau * t / 14) * .95, 22.9 + math.sin(math.tau * t / 14) * .5, 6.7 + math.sin(math.tau * t / 14) * .8)) for t in range(15)], .09, 'black', 5)
    s.rod([(1.7, 15.9, 2.8), (1.5, 15.7, 7), (1.8, 15.3, 10.2), (2.3, 14.3, 11.2)], .34, 'tin', 9)
    s.rod([(10.4, 15.8, 3), (10.4, 15.8, 12.3)], .5, 'rust', 9)
    # A torn-off mudguard on the ground.
    s.box((1.9, 1.4, 1.5), (2.9, .3, 2.6), 'lorry_olive', turned(18) @ turned(-14, 'X'))
    s.box((1.6, 1.15, 1), (1, .1, .5), 'paint_red', turned(18) @ turned(-14, 'X'))


def lorry(s):
    """An open lorry burnt out to the frame: 11 wide, 28 long. The bed is at the back (+Y), the engine at the front."""
    for x in (4, 7):
        s.box((x, 14, 3), (.4, 27, .7), 'rust_dark')
    # The bed of planks.
    for at in range(12):
        s.box((.7 + at * .87, 19, 5.1), (.78, 17.6, .24), 'wood_grey', turned(s.chance.uniform(-.4, .4)))
    s.box((.25, 19, 4.6), (.3, 17.8, 1.4), 'wood_grey')
    s.box((10.75, 19, 4.6), (.3, 17.8, 1.4), 'wood_grey')
    for y in (10.2, 27.8):
        s.box((5.5, y, 4.6), (10.8, .3, 1.4), 'wood_grey')
    for at in range(4):
        s.box((9.2 + at * .42, 19 + at * .3, 6.6), (.3, 15.5, .16), 'wood_grey')
    for y in (12, 16, 20, 24, 27):
        s.box((5.5, y, 4.1), (10.4, .5, .6), 'rust_dark')
    # Hoops and rails.
    for y in (10.6, 15.4, 21, 27.4):
        s.rod([(.4, y, 5), (.4, y, 9.2), (1, y, 10.3), (2.4, y, 10.9), (8.6, y, 10.9), (10, y, 10.3), (10.6, y, 9.2), (10.6, y, 5)], .2, 'iron', 7)
    for x in (.4, 10.6):
        for height in (6.6, 7.5):
            s.rod([(x, 10.6, height), (x, 27.4, height)], .1, 'iron', 6)
        for y in (13, 18, 24.2):
            s.rod([(x, y, 5), (x, y, 7.5)], .12, 'iron', 6)
    # Bare axles.
    for y in (15.4, 22.8, 4.6):
        s.rod([(.7, y, 2), (10.3, y, 2)], .3, 'rust_dark', 8)
        for x in (1.1, 9.9):
            s.drum(Vector((x - .5, y, 2)), [(0, .9), (.25, .95), (.35, .5), (.9, .5), (1, .3)], 'rust', 12, turned(90, 'Y'))
    s.box((1.4, 26, 3), (1.7, .2, 2.6), 'rust_dark')
    s.box((9.6, 26, 3), (1.7, .2, 2.6), 'rust_dark')
    s.box((1.4, 13, 2.8), (1.6, 3, 1.5), 'rust')
    # What is left of the cab.
    s.box((5.5, 9.5, 5.6), (8.6, .22, 4.4), 'rust')
    s.box((5.5, 6.4, 4.5), (7.6, .22, 2.8), 'rust')
    for x in (1.3, 9.7):
        s.box((x, 8.1, 4.4), (.22, 3.2, 2.8), 'rust')
        s.box((x + (.5 if x > 5 else -.5), 8.2, 2.7), (1.7, 3.4, .16), 'rust_red', turned(6 if x > 5 else -6, 'Y'))
        s.rod([(x, 6.4, 5.8), (x, 6.7, 7.8), (x, 9.4, 7.8)], .1, 'rust_dark', 5)
    s.rod([(1.3, 6.7, 7.8), (9.7, 6.7, 7.8)], .1, 'rust_dark', 5)
    s.box((3.6, 8.3, 4), (2.6, 1.9, .7), 'rust_dark')
    s.rod([(7.2, 7, 5), (7.2, 7.9, 6.3)], .08, 'iron', 5)
    s.rod([Vector((7.2 + math.cos(math.tau * t / 12) * .8, 7.9 + math.sin(math.tau * t / 12) * .3, 6.4 + math.sin(math.tau * t / 12) * .6)) for t in range(13)], .07, 'iron', 5)
    s.rod([(1.3, 6.4, 6), (.1, 5, 7.6)], .07, 'iron', 5)
    # The engine, bare.
    s.box((5.5, 4, 3.9), (2.1, 4.4, 1.6), 'rust')
    for at in range(6):
        s.drum((5.5, 2.3 + at * .68, 4.7), [(0, .3), (.45, .3)], 'rust_dark', 8)
        s.rod([(6.4, 2.3 + at * .68, 4.2), (7.2, 2.4 + at * .6, 4), (7.4, 3, 3.5)], .12, 'rust', 6)
    s.drum((5.5, 1.5, 3.7), [(0, .75), (.2, .8), (.3, .4)], 'rust_dark', 12, turned(90, 'X'))
    for x in (2.6, 8.4):
        s.rod([(x + (1 if x < 5 else -1), 6, 3.1), (x, 3.5, 3), (x, .9, 2.8)], .22, 'rust', 6)
    s.box((5.5, .5, 2.9), (9.6, .5, .9), 'iron_pale')
    for x in (1, 4, 7, 10):
        s.box((x, .3, 2.9), (.7, .3, 1.3), 'rust')


@model()
def burnt_lorry(s):
    lorry(s)


@model()
def burnt_lorry_fallen(s):
    """The same lorry lying on its side, with the torn boarding of its roof."""
    lorry(s)
    def boarding(place):
        s.sheet([[place(r, c) for c in range(25)] for r in range(8)], .08, 'lorry_grey', {(r, c) for r in range(7) for c in range(24) if s.chance.random() < .12})
    boarding(lambda r, c: (-.2 - .16 * (c % 2), 10.4 + c * .72, 11 - r * .95))
    boarding(lambda r, c: (.3 + r * 1.5, 10.4 + c * .72, 11.1 + .16 * (c % 2)))
    turn = turned(90, 'Y')
    s.points = [turn @ p for p in s.points]
    low = min(p.z for p in s.points)
    s.points = [p - Vector((0, 0, low)) for p in s.points]


# ---- sheds of the power lines ----------------------------------------------------------------------------------------

def insulator(s, foot):
    s.drum(foot, [(at * .14, .95 if at % 2 else .62) for at in range(14)] + [(2.05, .3), (2.3, .25)], 'porcelain_grey', 14)


def tin_roof(s, x0, x1, y0, y1, eaves, ridge, stuff):
    """A roof of ribbed iron with its ridge along Y, torn here and there."""
    middle = (x0 + x1) / 2
    for low, high in ((x0, middle), (x1, middle)):
        columns = round((y1 - y0) / .22)
        grid = [[(low + (high - low) * r / 6, y0 + (y1 - y0) * c / columns, eaves + (ridge - eaves) * r / 6 + (.06 if c % 2 else -.06)) for c in range(columns + 1)] for r in range(7)]
        s.sheet(grid if low < high else [row[::-1] for row in grid], .05, stuff, {(r, c) for r in range(6) for c in range(columns) if s.chance.random() < .05})


@model()
def switch_house(s):
    """A house for switches: a concrete slab with insulators half way up and a roof of torn iron. 11, 10 and 14."""
    s.box((5, 5.5, 3), (7.6, 8.4, 6), 'boards_violet')
    s.box((5, 5.5, 6.4), (10, 11, .8), 'concrete_grey')
    s.box((5, 5.5, 5.8), (8.8, 9.6, .5), 'concrete_grey')
    s.box((5, 5.5, 8.6), (7.6, 8.4, 3.6), 'boards_violet')
    for y in (1.2, 9.8):
        first = s.add([(1.2, y, 10.4), (8.8, y, 10.4), (5, y, 13.6)])
        s.face((first, first + 1, first + 2) if y < 5 else (first + 2, first + 1, first), 'boards_violet')
    for x in (2.4, 4.1, 5.9, 7.6):
        for y in (1.22, 9.78):
            s.box((x, y, 8.6), (.14, .16, 3.6), 'iron_pale')
            s.box((x, y, 3), (.14, .16, 6), 'rust_dark')
    for y in (2.9, 5.5, 8.1):
        for x in (1.12, 8.88):
            s.box((x, y, 8.6), (.16, .14, 3.6), 'iron_pale')
            s.box((x, y, 3), (.16, .14, 6), 'rust_dark')
    s.box((1.05, 5.5, 2.3), (.2, 2.2, 4.4), 'steel_dark')
    s.box((.92, 5.5, 3), (.1, .7, .8), 'sign_yellow')
    tin_roof(s, .6, 9.4, .7, 10.3, 10.2, 13.9, 'tin')
    for x, y in ((.95, .95), (9.05, .95), (.95, 10.05), (9.05, 10.05)):
        insulator(s, (x, y, 6.8))
    face_front(s)


def face_front(s):
    """Turns what was built with its front to the left, so that it looks along -Y."""
    s.points = [turned(90) @ p for p in s.points]


@model()
def transformer_house(s):
    """A rusted box full of coils whose roof has blown open, with a steel cupboard in front and a mast: 12, 10 and 11."""
    for x, y, wide, deep in ((5, .7, 9.4, .3), (5, 11.3, 9.4, .3), (.5, 6, .3, 10.9), (9.5, 6, .3, 10.9)):
        s.box((x, y, 4), (wide, deep, 8), 'rust')
    for x, y, wide, deep in ((5, .6, 10, .5), (5, 11.4, 10, .5), (.4, 6, .5, 11.4), (9.6, 6, .5, 11.4)):
        s.box((x, y, 8.1), (wide, deep, .45), 'iron')
    s.box((5, 6, .3), (9, 10.6, .5), 'char')
    for at in range(9):
        y = 2 + at
        s.rod([(1.6, y, 6), (2, y, 8.1), (3.6, y + .2, 8.9 - (at % 3) * .3), (6, y, 8.2), (8, y - .2, 8.8), (8.5, y, 6)], .18, 'steel_dark', 6)
    s.box((5, 6, 5.4), (7, 9, 1.4), 'rust_dark')
    s.box((.1, 8.4, 2.8), (1.2, 5, 5.4), 'boards_violet')
    s.box((-.52, 8.4, 3.4), (.08, 1.6, 1.7), 'steel_dark')
    s.box((3, 11.5, 5.4), (1.3, .08, 1.2), 'sign_yellow', turned(45, 'Y'))
    s.drum((8.2, 10, 8.2), [(0, .7), (.5, .7), (.6, .3)], 'iron', 10)
    s.rod([(8.2, 10, 8.4), (8.2, 10, 16.5)], .2, 'iron', 7)
    for way in (-1, 1):
        s.rod([(8.2, 10, 15.4), (8.2 + way * 1.7, 10, 17), (8.2 + way * 2.8, 10, 17.4)], .11, 'iron', 6)
        s.rod([(8.2 + way * 2.7, 10, 17.4), (8.2 + way * 2.4, 9.8, 14.6), (8.2 + way * 2.6, 9.6, 13)], .03, 'black', 4)
    for at in range(5):
        s.rod([(1 + at * 1.6, 1, 8.2), (.8 + at * 1.5, .6, 9.5), (.2 + at * 1.6, .5, 10.4 + at % 2)], .06, 'rust_dark', 5)
    face_front(s)


@model()
def pump_hut(s):
    """A small hut of boards, open above the rail, under a roof of ribbed iron: 7, 7 and 10."""
    for x in (.7, 6.3):
        for y in (.7, 6.3):
            s.box((x, y, 4), (.4, .4, 8.2), 'rust_dark')
    for front, turn in ((-1, 0), (1, 0), (-1, 90), (1, 90)):
        way = turned(turn)
        for at in range(7):
            if turn:
                s.box(Vector((3.5, 3.5, .45 + at * .72)) + way @ Vector((0, front * 2.85, 0)), (5.6, .16, .66), 'wood_dark', way)
            else:
                s.box(Vector((3.5, 3.5, 2.5)) + way @ Vector((-2.4 + at * .8, front * 2.85, 0)), (.74, .16, 5), 'wood_dark', way)
        s.box(Vector((3.5, 3.5, 7.9)) + way @ Vector((0, front * 2.85, 0)), (5.8, .3, .4), 'wood_dark', way)
    s.box((3.5, 3.5, .2), (5.6, 5.6, .3), 'wood_dark')
    s.drum((3.5, 3.5, .3), [(0, .9), (3.6, .9), (3.9, .5), (4.8, .2)], 'rust_dark', 12)
    columns = 34
    s.sheet([[(-.2 + 7.4 * c / columns, -.3 + 7.6 * r / 4, 8.4 + 1.3 * r / 4 + (.09 if c % 2 else -.09)) for c in range(columns + 1)] for r in range(5)], .06, 'tin')
