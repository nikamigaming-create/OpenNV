"""Paints the sixteen surfaces the towns of Fallout 1 and 2 are built of, all by calculation and none from a picture.

Every surface covers 3 x 3 metres in 2048 x 2048 points (1.5 mm each) and repeats without a seam. Two sheets of 4 x 4 come out:
  town_colour.webp   RGB colour, A roughness
  town_relief.webp   RG slope of the surface, B how open it lies (1 open, 0 deep in a joint), A how much of it is bare metal
Usage: python town_surfaces.py <output folder> [name ...]     with names, only a lit preview of those is written.
"""
import sys
import numpy as np
from PIL import Image

SIZE = 2048
METRES = 3.0
POINT = METRES / SIZE

rows, columns = np.mgrid[0:SIZE, 0:SIZE].astype(np.float32)
across = (columns + .5) * POINT          # metres to the right
up = METRES - (rows + .5) * POINT        # metres above the lower edge


# ---------------------------------------------------------------- building blocks

def noise(seed, wide, tall=None, octaves=5, keep=.5):
    """Clouds that repeat with the sheet, 0 to 1. Their largest shapes are so many metres wide and tall."""
    tall = tall or wide
    draw = np.random.default_rng(seed)
    total, weight, result = 0, 1, np.zeros((SIZE, SIZE), np.float32)
    for octave in range(octaves):
        across_cells = max(1, round(METRES / wide * 2 ** octave))
        up_cells = max(1, round(METRES / tall * 2 ** octave))
        if max(across_cells, up_cells) > SIZE // 2:
            break
        grid = draw.random((up_cells, across_cells)).astype(np.float32)
        result += weight * enlarge(grid)
        total += weight
        weight *= keep
    result /= total
    low, high = np.percentile(result, (.5, 99.5))
    return np.clip((result - low) / (high - low), 0, 1)


def enlarge(grid):
    """A small repeating grid drawn smoothly over the whole sheet."""
    tall, wide = grid.shape
    y = (np.arange(SIZE) + .5) / SIZE * tall - .5
    x = (np.arange(SIZE) + .5) / SIZE * wide - .5

    def weave(at, count):
        first = np.floor(at).astype(int)
        part = at - first
        part = part * part * part * (part * (part * 6 - 15) + 10)
        return first % count, (first + 1) % count, part.astype(np.float32)
    top, bottom, down = weave(y, tall)
    left, right, side = weave(x, wide)
    first = grid[top][:, left] * (1 - side) + grid[top][:, right] * side
    second = grid[bottom][:, left] * (1 - side) + grid[bottom][:, right] * side
    return first * (1 - down[:, None]) + second * down[:, None]


def step(low, high, value):
    share = np.clip((value - low) / (high - low), 0, 1)
    return share * share * (3 - 2 * share)


def mix(first, second, share):
    share = np.asarray(share, np.float32)
    if np.ndim(first) == 3 or np.ndim(second) in (1, 3):
        share = share[..., None]
    return first * (1 - share) + second * share


def rgb(red, green, blue):
    return np.array([red, green, blue], np.float32) / 255


def flat(colour):
    return np.broadcast_to(colour, (SIZE, SIZE, 3)).astype(np.float32).copy()


def soft(field, metres):
    """The field blurred over so many metres, round the edges of the sheet."""
    wave = np.exp(-2 * (np.pi * np.fft.fftfreq(SIZE) * metres / POINT) ** 2)
    half = np.exp(-2 * (np.pi * np.fft.rfftfreq(SIZE) * metres / POINT) ** 2)
    return np.fft.irfft2(np.fft.rfft2(field) * wave[:, None] * half, (SIZE, SIZE)).astype(np.float32)


def bend(field, right, down):
    """The field with every point fetched from a little way off, both in metres."""
    y, x = rows + down / POINT, columns + right / POINT
    top, left = np.floor(y).astype(int), np.floor(x).astype(int)
    low, side = y - top, x - left
    top, left, below, beside = top % SIZE, left % SIZE, (top + 1) % SIZE, (left + 1) % SIZE
    first = field[top, left] * (1 - side) + field[top, beside] * side
    second = field[below, left] * (1 - side) + field[below, beside] * side
    return first * (1 - low) + second * low


def cells(seed, count, stretch=1.0):
    """Repeating cells: distance to the nearest heart and to the next one, in metres, and the number of the cell."""
    draw = np.random.default_rng(seed)
    hearts = draw.random((count, 2)) * SIZE
    nearest = np.full((SIZE, SIZE), np.inf, np.float32)
    second = nearest.copy()
    which = np.zeros((SIZE, SIZE), np.int32)
    # No point lies further from a heart than a few times the usual distance between them.
    usual = SIZE / np.sqrt(count)
    wide = min(SIZE // 2, int(3.6 * usual * np.sqrt(stretch)) + 2)
    tall = min(SIZE // 2, int(3.6 * usual / np.sqrt(stretch)) + 2)
    for number, (x, y) in enumerate(hearts):
        xs, ys = np.arange(int(x) - wide, int(x) + wide), np.arange(int(y) - tall, int(y) + tall)
        far = np.sqrt((xs - x) ** 2 + ((ys - y)[:, None] * stretch) ** 2).astype(np.float32)
        for part_y, part_x, place in windows(ys, xs):
            away = far[part_y, part_x]
            first, other, names = nearest[place], second[place], which[place]
            closer = away < first
            np.minimum(other, np.where(closer, first, away), out=other)
            names[closer] = number
            np.minimum(first, away, out=first)
    return nearest * POINT, second * POINT, which


def windows(ys, xs):
    """The up to four pieces of the sheet that a window over its edges falls into."""
    def parts(at):
        inside = at % SIZE
        cut = np.flatnonzero(np.diff(inside) < 0)
        edges = [0, *(cut + 1), len(at)]
        return [(slice(low, high), slice(int(inside[low]), int(inside[low]) + high - low)) for low, high in zip(edges, edges[1:])]
    for part_y, place_y in parts(ys):
        for part_x, place_x in parts(xs):
            yield part_y, part_x, (place_y, place_x)


def cracks(seed, count, width, reach):
    """Fine cracks along the borders of cells, wandering and only here and there."""
    near, next_, _ = cells(seed, count)
    border = next_ - near
    border = bend(border, (noise(seed + 1, .22) - .5) * .09, (noise(seed + 2, .22) - .5) * .09)
    return (1 - step(width * .4, width, border)) * step(1 - reach, 1 - reach + .12, noise(seed + 3, .9, octaves=3))


def lay(seed, tall, wide, joint, wander=0.0, bond=.5):
    """Courses of blocks: how far inside its block every point lies, the number of the block, and the place within it."""
    courses = round(METRES / tall)
    per_course = round(METRES / wide)
    y = up + (noise(seed, .35, octaves=3) - .5) * wander
    x = across + (noise(seed + 1, .35, octaves=3) - .5) * wander
    course = np.floor(y / METRES * courses).astype(int)
    shift = (course % 2) * bond
    along = x / METRES * per_course + shift
    block = np.floor(along).astype(int)
    from_side = np.minimum(along - block, 1 - along + block) * METRES / per_course
    from_bed = (y / METRES * courses - course)
    from_bed = np.minimum(from_bed, 1 - from_bed) * METRES / courses
    corner = .008
    a, b = np.maximum(corner - from_side + joint / 2, 0), np.maximum(corner - from_bed + joint / 2, 0)
    inside = corner - np.sqrt(a * a + b * b)
    inside = np.where((from_side > corner + joint / 2) & (from_bed > corner + joint / 2), np.minimum(from_side, from_bed) - joint / 2, inside)
    number = (course % courses) * per_course + block % per_course
    return inside, number, courses * per_course


def each(seed, number, count):
    """One dice throw for every block."""
    return np.random.default_rng(seed).random(count).astype(np.float32)[number]


def specks(seed, count, small, large):
    """Little round bumps strewn over the sheet, 0 to 1."""
    near, _, which = cells(seed, count)
    size = small + (large - small) * each(seed + 1, which, count) ** 3
    return np.sqrt(np.clip(1 - (near / size) ** 2, 0, 1)), each(seed + 2, which, count)


class Surface:
    def __init__(self, colour, height, rough, metal=0.0):
        self.colour = np.clip(colour, 0, 1)
        self.height = height.astype(np.float32)
        self.rough = np.broadcast_to(np.clip(rough, .04, 1), (SIZE, SIZE)).astype(np.float32)
        self.metal = np.broadcast_to(np.clip(metal, 0, 1), (SIZE, SIZE)).astype(np.float32)


# ---------------------------------------------------------------- the surfaces

def iron():
    """Roofing sheet: grey zinc that has rusted from its edges, its nails and wherever water runs. The folds themselves are built, not painted."""
    folds = across * 13
    crest = .5 + .5 * np.cos(folds * 2 * np.pi)
    near, _, which = cells(3, 26000)
    zinc = mix(flat(rgb(128, 131, 126)), rgb(158, 160, 153), each(4, which, 26000) * .55 + noise(5, .5) * .45)
    zinc = mix(zinc, rgb(96, 97, 92), .55 * noise(6, .06, 1.2) * (1 - crest * .5))
    sheet = np.floor(across + .5).astype(int) % 3
    worn = np.array([.10, .34, -.05], np.float32)[sheet]
    streak = noise(7, .035, 1.5, octaves=4)
    broad = noise(8, .7, 1.1, octaves=4)
    fine = noise(9, .05, .09, octaves=5)
    from_foot = np.minimum(up, METRES - up)
    ends = np.exp(-from_foot / .16)
    from_seam = np.abs((across + .5) % 1 - .5)
    from_seam = .5 - np.abs(((across + .5) % 1) - .5)
    seams = np.exp(-from_seam / .035)
    # Nails stand on every third crest at three heights, and each has wept.
    nail_height = np.array([.2, 1.4, 2.55])
    nail_across = (np.round(folds / 3) * 3) / 13
    nails, weeping, washers = np.zeros_like(up), np.zeros_like(up), np.zeros_like(up)
    for level in nail_height:
        away = np.hypot(across - nail_across, up - level)
        nails += np.sqrt(np.clip(1 - (away / .0065) ** 2, 0, 1))
        washers += (away < .012)
        below = np.clip(level - up, 0, None)
        weeping += np.exp(-np.abs(across - nail_across) / (.006 + .02 * np.minimum(below, .5))) * np.exp(-below / .33) * (up <= level + .01)
        weeping += np.exp(-(away / .025) ** 2)
    rust = .50 * broad + .30 * streak + .28 * fine + .55 * ends + .45 * seams + .45 * weeping * (.4 + streak) + worn - .10 * crest
    share = step(.60, .82, rust)
    deep = step(.86, 1.12, rust + .15 * noise(10, .02))
    brown = mix(flat(rgb(126, 78, 52)), rgb(94, 58, 42), noise(11, .09, .3))
    brown = mix(brown, rgb(164, 100, 58), step(.55, .95, noise(12, .05, .12)) * .75)
    colour = mix(mix(zinc, brown, share), mix(flat(rgb(66, 42, 34)), rgb(88, 52, 38), fine), deep)
    # Water has carried rust over sound metal in long thin tears.
    colour = mix(colour, colour * rgb(214, 158, 118) * 1.02, (1 - share) * step(.35, .9, streak * .6 + broad * .5) * .7)
    colour *= (.80 + .20 * crest)[..., None]
    colour = mix(colour, rgb(74, 56, 46), np.clip(washers, 0, 1) * .6)
    pits = noise(13, .012, octaves=3)
    dents = noise(14, .45, .6, octaves=2)
    height = dents * .006 + share * (.0004 * pits + .0002) - deep * .0010 * pits + nails * .003 + np.clip(washers, 0, 1) * .0008
    height -= .0016 * (1 - step(.0, .004, from_seam))
    rough = mix(np.full_like(up, .46) + .12 * noise(15, .1), .92, np.maximum(share, deep))
    return Surface(colour, height, rough, .85 * (1 - np.maximum(share, deep)) * (1 - .5 * streak))


def grain(seed, light, dark, knots=26):
    """Boards sawn along the sheet and left in the sun: silver on top, brown in the grain, split along it."""
    draw = np.random.default_rng(seed)
    y = up + (noise(seed, 1.2, .3, octaves=3) - .5) * .05
    pull = np.zeros_like(up)
    eye = np.zeros_like(up)
    for _ in range(knots):
        x0, y0, size = draw.random() * METRES, draw.random() * METRES, .008 + .014 * draw.random()
        dx = (across - x0 + METRES / 2) % METRES - METRES / 2
        dy = (up - y0 + METRES / 2) % METRES - METRES / 2
        away = np.hypot(dx / 2.2, dy)
        pull += np.sign(dy) * size * 1.6 * np.exp(-(away / (size * 2.6)) ** 2)
        eye = np.maximum(eye, 1 - step(size * .55, size, away))
    y = y - pull
    # The rings lie wide and narrow by turns.
    rings = y / .0085 + 2.3 * np.sin(y / METRES * 2 * np.pi * 11) + 1.3 * noise(seed + 3, .9, .05, octaves=3)
    ring = .5 + .5 * np.sin(rings * 2 * np.pi)
    fibre = noise(seed + 4, .5, .0035, octaves=3)
    broad = noise(seed + 5, 1.4, .12, octaves=3)
    split = step(.80, .93, noise(seed + 6, .8, .010, octaves=2)) * step(.52, .78, noise(seed + 7, .9, .25, octaves=2))
    tone = np.clip(.42 * ring + .38 * fibre + .35 * broad - .1, 0, 1)
    colour = mix(flat(dark), light, tone)
    colour = mix(colour, dark * .45, eye * .8)
    colour = mix(colour, dark * .28, split)
    height = .0011 * ring + .0008 * fibre - .0045 * split + .0012 * eye
    return colour, height, split


def timber():
    colour, height, split = grain(20, rgb(148, 124, 98), rgb(82, 58, 41))
    bleached = step(.45, .85, noise(28, .9, .3))
    colour = mix(colour, colour.mean(2, keepdims=True) * rgb(236, 226, 212) * 1.12, bleached * .55)
    return Surface(colour, height, .86 + .1 * split)


def ply():
    """Building board in three lengths, blown by damp, its skin lifting off in flakes."""
    colour, height, split = grain(30, rgb(170, 128, 86), rgb(122, 82, 52), knots=14)
    flake = step(.70, .73, noise(38, .32, .1, octaves=5) * .75 + .25 * noise(39, .05, .02))
    under, under_height, _ = grain(40, rgb(126, 98, 72), rgb(80, 56, 40), knots=0)
    under, under_height = np.rot90(under), np.rot90(under_height)
    stain = step(.45, .85, noise(41, .5, .8))
    colour = mix(colour, under, flake)
    colour = mix(colour, colour * rgb(150, 128, 112), stain * .7)
    return Surface(colour, mix(height * .5 + .0022, under_height * .6, flake) + .003 * noise(43, .4), .82 + .1 * flake)


def adobe():
    """Mud plaster laid on by hand: broad strokes, straw, fine cracks, and patches where the coat has come off."""
    hand = noise(50, .34, .16, octaves=4)
    lump = noise(51, .7, .5, octaves=3)
    grit = noise(52, .012, octaves=3)
    crack = cracks(53, 120, .0045, .62)
    lost = step(.655, .675, noise(57, .55, .42, octaves=6, keep=.55))
    colour = mix(flat(rgb(176, 142, 108)), rgb(200, 168, 132), hand * .6 + lump * .4)
    colour = mix(colour, rgb(150, 114, 84), .5 * noise(58, .16, .9))
    straw = specks_of_straw(59, 1500)
    colour = mix(colour, rgb(206, 178, 124), straw * .7)
    inside = mix(flat(rgb(136, 100, 72)), rgb(162, 122, 88), noise(60, .03))
    colour = mix(colour, inside, lost)
    colour = mix(colour, rgb(92, 66, 48), crack * .75)
    colour *= (.93 + .1 * grit)[..., None]
    height = .010 * hand + .012 * lump + .0009 * grit - .0045 * crack + .0008 * straw - lost * (.007 + .004 * noise(61, .03))
    return Surface(colour, height, .93 - .05 * hand)


def specks_of_straw(seed, count):
    draw = np.random.default_rng(seed)
    sheet = np.zeros((SIZE, SIZE), np.float32)
    for _ in range(count):
        x, y, turn = draw.random() * SIZE, draw.random() * SIZE, draw.random() * np.pi
        length = 8 + draw.random() * 22
        at = np.arange(-length / 2, length / 2, .5)
        sway = np.sin(at / length * 3) * draw.normal() * 1.5
        xs = (x + at * np.cos(turn) - sway * np.sin(turn)).astype(int) % SIZE
        ys = (y + at * np.sin(turn) + sway * np.cos(turn)).astype(int) % SIZE
        sheet[ys, xs] = .5 + .5 * draw.random()
    return np.clip(soft(sheet, .8 * POINT) * 2, 0, 1)


def concrete():
    """Poured between boards: their faint joints every half metre, blow holes, stains running down, spalls with gravel in them."""
    lift = np.abs((up / .5 + .5) % 1 - .5) * .5
    joint = 1 - step(.001, .005, lift + (noise(70, .3) - .5) * .004)
    cloud = noise(71, .8, octaves=6)
    run = noise(72, .06, 1.6, octaves=4)
    holes, _ = specks(73, 2600, .0008, .006)
    holes *= step(.35, .6, noise(74, .5))
    crack = cracks(75, 14, .005, .42)
    spall = step(.72, .735, noise(79, .4, octaves=6, keep=.55))
    stone, tint = specks(80, 9000, .008, .02)
    colour = mix(flat(rgb(128, 124, 116)), rgb(168, 163, 152), cloud * .7 + .3 * noise(82, .02))
    colour = mix(colour, rgb(94, 88, 79), step(.5, .95, run) * .5)
    colour = mix(colour, rgb(70, 66, 61), np.maximum(holes * .75, crack * .85))
    gravel = mix(flat(rgb(112, 104, 94)), rgb(152, 140, 124), tint)
    colour = mix(colour, mix(flat(rgb(126, 117, 104)), gravel, step(.1, .3, stone)), spall)
    colour = mix(colour, colour * .82, joint)
    height = .0025 * cloud + .0006 * noise(83, .008) - .004 * holes - .004 * crack + .0015 * joint + spall * (-.010 + .006 * stone)
    return Surface(colour, height, .88 - .08 * cloud * (1 - spall))


def brick():
    """Clay brick, 7.5 cm courses, each a little different, some spalled, the mortar washed out here and there."""
    inside, number, count = lay(90, .075, .25, .011, .006)
    tone, other = each(92, number, count), each(93, number, count)
    grit = noise(94, .01, octaves=3)
    colour = mix(flat(rgb(134, 74, 54)), rgb(168, 98, 70), tone)
    colour = mix(colour, rgb(106, 62, 52), step(.78, .92, other) * .8)
    colour = mix(colour, rgb(182, 128, 96), step(.88, .96, each(95, number, count)) * .6)
    colour *= (.84 + .28 * noise(96, .035, octaves=4))[..., None]
    lost = step(.62, .70, noise(97, .16, octaves=5) + .22 * step(.8, .85, each(98, number, count)))
    colour = mix(colour, mix(flat(rgb(150, 86, 62)), rgb(120, 66, 48), grit), lost * .8)
    lime = step(.55, .9, noise(99, .5, .8, octaves=5))
    colour = mix(colour, rgb(178, 162, 146), lime * .28)
    face = step(-.001, .004, inside + (noise(100, .02) - .5) * .004)
    mortar = mix(flat(rgb(140, 128, 112)), rgb(168, 156, 138), noise(101, .03))
    mortar = mix(mortar, rgb(92, 80, 68), step(.55, .8, noise(102, .3)) * .6)
    washed = step(.5, .8, noise(103, .4))
    height = mix(-.004 - .008 * washed + .001 * grit, .0012 * grit + .002 * (tone - .5) - .006 * lost, face)
    return Surface(mix(mortar, colour, face), height, .9 - .06 * face)


def rubble():
    """Field stone laid without courses, packed with small stones and mud."""
    near, next_, which = cells(110, 230, 1.55)
    border = (next_ - near) * .5 + (noise(111, .06) - .5) * .012
    tone, warm = each(112, which, 230), each(113, which, 230)
    face = step(.004, .013, border)
    dome = 1 - np.exp(-np.clip(border - .004, 0, None) / .022)
    rough_face = noise(114, .09, octaves=6)
    colour = mix(flat(rgb(126, 114, 100)), rgb(174, 158, 136), tone * .6 + .4 * rough_face)
    colour = mix(colour, rgb(158, 118, 90), step(.6, .9, warm) * .55)
    colour = mix(colour, rgb(104, 104, 104), step(.0, .25, .25 - warm) * .7)
    mud = mix(flat(rgb(116, 92, 70)), rgb(146, 118, 90), noise(115, .02))
    height = mix(-.02 + .004 * noise(116, .02), .024 * dome + .010 * rough_face - .024 + .006 * tone, face)
    return Surface(mix(mud, colour * (.82 + .2 * dome)[..., None], face), height, .92 - .05 * face)


def ashlar():
    """Large dressed blocks with tight joints, tooled faces and chipped edges."""
    inside, number, count = lay(120, .375, .75, .006, .002)
    chip = noise(121, .05, octaves=5)
    face = step(.0, .003, inside - .012 * step(.68, .9, chip))
    tooth = noise(122, .012, .05, octaves=3)
    colour = mix(flat(rgb(138, 130, 118)), rgb(166, 157, 142), each(123, number, count) * .7 + .3 * noise(124, .2))
    colour = mix(colour, rgb(98, 92, 84), step(.5, .95, noise(125, .08, 1.3)) * .45)
    height = mix(np.full_like(up, -.008), .0016 * tooth + .003 * noise(126, .3) + .002 * each(127, number, count), face)
    return Surface(mix(flat(rgb(96, 88, 78)), colour * (.9 + .14 * tooth)[..., None], face), height, .87)


def steel():
    """Painted plate: scuffed, scratched, dented, rusting where the paint has gone. Its colour is grey, so that a tint paints it."""
    scuff = noise(130, .3, .5, octaves=6)
    chips = step(.70, .72, noise(131, .12, octaves=6, keep=.6) * .7 + .3 * scuff)
    scratch = step(.86, .93, noise(132, .9, .004, octaves=2)) * step(.5, .8, noise(133, .4))
    run = noise(134, .04, 1.3, octaves=4)
    paint = mix(flat(rgb(150, 150, 146)), rgb(178, 178, 172), scuff)
    paint = mix(paint, rgb(108, 102, 94), step(.55, .95, run) * .45)
    rust = mix(flat(rgb(118, 74, 50)), rgb(80, 52, 40), noise(135, .03))
    around = soft(chips, .02)
    colour = mix(mix(paint, rgb(142, 104, 76), np.clip(around * 1.3, 0, .7)), rust, chips)
    colour = mix(colour, rgb(196, 196, 190), scratch * .5)
    height = .006 * noise(136, .5, octaves=2) - .0006 * chips + .0003 * noise(137, .01) - .0003 * scratch
    return Surface(colour, height, mix(np.full_like(up, .50) + .15 * scuff, .9, chips), .25 * (1 - chips) + .4 * scratch)


def hide():
    """Skins and old canvas sewn together: folds hanging down, stitched seams, stains."""
    fall = noise(140, .22, .75, octaves=3)
    weave = .5 + .25 * np.sin(across * 1000 / METRES * 2 * np.pi) + .25 * np.sin(up * 1000 / METRES * 2 * np.pi)
    near, next_, which = cells(142, 16)
    seam_way = next_ - near
    seam = 1 - step(.004, .014, seam_way)
    stitches = (1 - step(.018, .024, seam_way)) * (np.sin((across + up) / .018 * 2 * np.pi) > .1)
    colour = mix(flat(rgb(142, 112, 82)), rgb(184, 154, 118), each(143, which, 16) * .6 + .4 * noise(144, .4))
    colour = mix(colour, rgb(102, 74, 52), step(.45, .9, noise(145, .5, .7)) * .5)
    colour = mix(colour, rgb(74, 54, 40), np.maximum(seam * .7, stitches * .5))
    # Old leather is rubbed pale where it stands out.
    worn = noise(146, .05, octaves=4)
    colour *= (.80 + .14 * fall + .16 * worn)[..., None]
    height = .030 * fall + .0016 * worn + .0004 * weave - .006 * seam + .002 * stitches
    return Surface(colour, height, .94)


def lime():
    """Lime plaster over brick, once white: hairlines, damp from below, holes down to the courses."""
    inside, number, count = lay(90, .075, .25, .011, .006)
    lost = step(.690, .700, noise(151, .7, .55, octaves=6, keep=.55))
    edge = soft(lost, .006) * (1 - lost)
    cloud = noise(152, .6, octaves=5)
    crack = cracks(153, 46, .004, .55)
    colour = mix(flat(rgb(196, 188, 172)), rgb(222, 216, 202), cloud)
    colour = mix(colour, rgb(158, 142, 120), step(.45, .95, noise(157, .07, 1.4, octaves=4)) * .5)
    colour = mix(colour, rgb(104, 94, 82), crack * .8)
    colour = mix(colour, rgb(232, 228, 216), np.clip(edge * 1.6, 0, .6))
    below = brick()
    height = .0035 * cloud + .0005 * noise(158, .01) - .003 * crack
    return Surface(mix(colour, below.colour * .92, lost), mix(height, below.height - .014, lost), .9)


def felt():
    """Tarred felt in lapped strips a metre wide, patched, cracked by the sun, sand blown over it."""
    lap = across % 1.0
    seam = (1 - step(.0, .012, lap)) + step(.988, 1.0, lap)
    sand = step(.42, .85, noise(160, .7, octaves=6))
    crazed = cracks(161, 900, .003, .8)
    colour = mix(flat(rgb(66, 62, 58)), rgb(92, 86, 79), noise(165, .3, octaves=6))
    colour = mix(colour, rgb(40, 38, 36), np.maximum(crazed * .6, seam * .5))
    colour = mix(colour, rgb(156, 132, 104), sand * .62)
    colour *= (.86 + .26 * noise(166, .004, octaves=1))[..., None]
    height = .004 * step(.0, .02, lap) - .0012 * crazed + .0008 * noise(167, .005, octaves=2) + .006 * noise(168, .5, octaves=2)
    return Surface(colour, height, .9 - .12 * (1 - sand))


def gravel():
    """Roof gravel in tar."""
    big, tint = specks(170, 26000, .007, .017)
    small, other = specks(173, 60000, .003, .007)
    stone = np.maximum(big, small * .55)
    colour = mix(flat(rgb(92, 84, 74)), rgb(172, 158, 138), np.where(big > .1, tint, other))
    colour = mix(flat(rgb(60, 55, 49)), colour, step(.05, .4, stone))
    colour = mix(colour, rgb(160, 136, 108), step(.5, .9, noise(176, .6)) * .45)
    return Surface(colour, .009 * stone + .006 * noise(177, .4), .93)


def tiles():
    """Round clay tiles in rows; the tiles themselves are drawn in relief, a few slipped, a few broken."""
    course, wide = .30, .20
    row = np.floor(up / course).astype(int)
    column = np.floor(across / wide).astype(int)
    count = 10 * 15
    number = (row % 10) * 15 + column % 15
    slip = (each(180, number, count) > .93) * .05 * each(181, number, count)
    y = (up / course) % 1
    x = (across / wide) % 1
    barrel = np.where(x < .68, np.sin(np.clip(x / .68, 0, 1) * np.pi) ** .7, -.35 * np.sin((x - .68) / .32 * np.pi))
    tone = each(182, number, count)
    colour = mix(flat(rgb(134, 78, 56)), rgb(178, 112, 80), tone)
    colour = mix(colour, rgb(92, 68, 58), step(.72, .95, each(183, number, count)) * .7)
    colour *= (.78 + .3 * noise(184, .05, octaves=5))[..., None]
    colour = mix(colour, rgb(162, 146, 116), step(.55, .9, noise(185, .3, octaves=5)) * .35)
    shade = np.where(barrel < 0, .55, 1) * (.72 + .28 * step(.0, .12, 1 - y))
    height = .045 * barrel + .022 * (1 - y) - slip
    return Surface(colour * shade[..., None], height, .88)


def earth():
    """A roof of rammed mud: trodden smooth, cracked into plates, straw and pebbles showing."""
    near, next_, _ = cells(190, 420)
    border = bend(next_ - near, (noise(191, .2) - .5) * .05, (noise(192, .2) - .5) * .05)
    crack = (1 - step(.002, .008, border)) * step(.3, .6, noise(193, .8))
    stone, tint = specks(194, 5000, .003, .012)
    straw = specks_of_straw(197, 2600)
    colour = mix(flat(rgb(142, 110, 80)), rgb(184, 150, 114), noise(198, .6, octaves=6))
    colour = mix(colour, mix(flat(rgb(120, 104, 88)), rgb(176, 158, 134), tint), step(.2, .5, stone) * .8)
    colour = mix(colour, rgb(204, 176, 124), straw * .5)
    colour = mix(colour, rgb(88, 64, 46), crack * .8)
    height = .006 * noise(199, .4, octaves=4) - .006 * crack + .004 * stone + .0008 * noise(200, .01)
    return Surface(colour, height, .95)


def boards():
    """A floor of planks, 15 cm wide, trodden pale in the middle, dirt in the joints, nails at the ends."""
    colour, height, split = grain(210, rgb(140, 106, 76), rgb(78, 52, 36))
    line = up / .15
    plank = np.floor(line).astype(int) % 20
    colour *= (.74 + .42 * each(218, plank, 20))[..., None]
    ends = (across + 1.7 * each(219, plank, 20) * METRES) % METRES
    from_end = np.minimum(ends, METRES - ends)
    from_side = (.5 - np.abs(line % 1 - .5)) * .15
    gap = 1 - step(.0015, .004, np.minimum(from_side, from_end))
    nail = np.exp(-((np.hypot(from_end - .03, from_side - .035)) / .004) ** 4)
    colour = mix(colour, rgb(162, 138, 110), step(.5, .9, noise(220, .9)) * .3)
    colour = mix(colour, rgb(38, 28, 22), np.maximum(gap, nail * .8))
    return Surface(colour, height * .7 - .006 * gap - .001 * nail + .002 * each(221, plank, 20), .74 + .18 * gap)


ORDER = [iron, timber, ply, adobe, concrete, brick, rubble, ashlar, steel, hide, lime, felt, gravel, tiles, earth, boards]


# ---------------------------------------------------------------- output

def slopes(height):
    """How steep the surface rises to the right and upwards."""
    right = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) / (2 * POINT)
    above = (np.roll(height, 1, 0) - np.roll(height, -1, 0)) / (2 * POINT)
    return right, above


def relief(surface):
    right, above = slopes(surface.height)
    length = np.sqrt(right ** 2 + above ** 2 + 1)
    # A point lies open when it is no lower than what surrounds it.
    lower = np.clip(soft(surface.height, .012) - surface.height, 0, None) + .6 * np.clip(soft(surface.height, .05) - surface.height, 0, None)
    open_ = np.clip(1 - lower / .010, .25, 1)
    return np.dstack([.5 - .5 * right / length, .5 - .5 * above / length, open_, surface.metal])


def preview(surface, folder, name):
    normal = relief(surface)
    x, y = normal[..., 0] * 2 - 1, normal[..., 1] * 2 - 1
    z = np.sqrt(np.clip(1 - x * x - y * y, 0, 1))
    light = np.array([-.55, .6, .58])
    light /= np.linalg.norm(light)
    lit = np.clip(x * light[0] + y * light[1] + z * light[2], 0, 1)
    linear = surface.colour ** 2.2 * (lit * 1.5 + .28)[..., None] * normal[..., 2:3]
    image = Image.fromarray((np.clip(linear, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8))
    image.save(f'{folder}/{name}.jpg', quality=90)


def main():
    folder, wanted = sys.argv[1], sys.argv[2:]
    if wanted:
        for paint in ORDER:
            if paint.__name__ in wanted or wanted == ['all']:
                preview(paint(), folder, paint.__name__)
        return
    colours = np.zeros((SIZE * 4, SIZE * 4, 4), np.uint8)
    reliefs = np.zeros_like(colours)
    for index, paint in enumerate(ORDER):
        surface = paint()
        place = np.s_[index // 4 * SIZE:(index // 4 + 1) * SIZE, index % 4 * SIZE:(index % 4 + 1) * SIZE]
        colours[place] = (np.dstack([surface.colour, surface.rough]) * 255 + .5).astype(np.uint8)
        reliefs[place] = (np.clip(relief(surface), 0, 1) * 255 + .5).astype(np.uint8)
        print(paint.__name__, surface.colour.mean((0, 1)).round(3), flush=True)
    Image.fromarray(colours, 'RGBA').save(f'{folder}/town_colour.webp', quality=88, alpha_quality=80, method=4, exact=True)
    Image.fromarray(reliefs, 'RGBA').save(f'{folder}/town_relief.webp', quality=90, alpha_quality=80, method=4, exact=True)


if __name__ == '__main__':
    main()
