"""A round arch of hewn blocks at the entrance of the temple's last hall, with a carved inner rim whose teeth stand toward whoever passes.

    blender -b -P stone_arch.py [-- look]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from props_base import *
from kit import *
from surfaces import *

NAME = 'film_stone_arch'
OPENS, SPRINGS, DEEP = 1.65, .95, .62          # half the width of the passage, where the round part begins, and how thick the wall is
RANDOM = np.random.default_rng(12)


def ring_block(a0, a1, r0, r1, y0, y1, seed, size, tris, rough=1.):
    """A block between two angles of the arch, worn round at its edges."""
    middle, half = (a0 + a1) / 2, (a1 - a0) / 2
    centre = np.array([math.cos(middle), 0, math.sin(middle)]) * (r0 + r1) / 2
    def shape(p):
        away = np.hypot(p[:, 0], p[:, 2])
        turn = (np.arctan2(p[:, 2], p[:, 0]) - middle + math.pi) % (2 * math.pi) - math.pi
        d = np.stack([np.maximum(r0 - away, away - r1), (np.abs(turn) - half) * away, np.maximum(y0 - p[:, 1], p[:, 1] - y1)])
        outside = np.sqrt((np.maximum(d + .018, 0) ** 2).sum(0)) + np.minimum(d.max(0) + .018, 0) - .018
        return outside + rough * (.012 * noise(p * 5 + seed, seed) + .006 * noise(p * 17, seed + 1) + .0025 * noise(p * 55, seed + 2))
    reach = max((r1 - r0) / 2, half * r1) + .06
    low = (centre[0] - reach, y0 - .04, centre[2] - reach)
    high = (centre[0] + reach, y1 + .04, centre[2] + reach)
    return sculpt(shape, low, high, size, tris, STONE, keep=True)


def box_block(at, half, seed, size, tris):
    def shape(p): return block(p, at, half, .02) + .012 * noise(p * 5 + seed, seed) + .006 * noise(p * 17, seed + 1) + .0025 * noise(p * 55, seed + 2)
    low, high = np.array(at) - np.array(half) - .04, np.array(at) + np.array(half) + .04
    return sculpt(shape, tuple(low), tuple(high), size, tris, STONE, keep=True)


def arch():
    """The arch round (0, 0, 0): wedges, the rim before them with its teeth, and the wall about it."""
    made = []
    wedges = 15
    for i in range(wedges):
        a, b = math.pi * i / wedges, math.pi * (i + 1) / wedges
        made.append(ring_block(a + .004, b - .004, OPENS + .10, OPENS + .52 + RANDOM.uniform(-.03, .05), -DEEP / 2, DEEP / 2, i, .016, 700))
    for i in range(9):
        a, b = math.pi * i / 9, math.pi * (i + 1) / 9
        made.append(ring_block(a + .002, b - .002, OPENS, OPENS + .15, -DEEP / 2 - .09, -DEEP / 2 + .10, i + 40, .010, 700, .5))
    for i in range(19):
        a = math.pi * (i + .5) / 19
        made.append(ring_block(a - .022, a + .022, OPENS + .13, OPENS + .25, -DEEP / 2 - .12, -DEEP / 2 + .02, i + 60, .009, 200, .5))
    for side in (-1, 1):
        for k in range(3):
            high = (SPRINGS + .4) / 3
            made.append(box_block((side * (OPENS + .31), 0, -high * (k + .5)), (.225 + RANDOM.uniform(0, .02), DEEP / 2, high / 2 - .004), 80 + k + side * 5, .016, 700))
            made.append(box_block((side * (OPENS + .075), -DEEP / 2, -high * (k + .5)), (.075, .10, high / 2 - .003), 95 + k + side * 5, .011, 400))
    # The wall about the arch: rows of blocks, left out where the arch is.
    for row in range(8):
        z0 = -SPRINGS - .4 + row * .46
        x = -3.9 + RANDOM.uniform(0, .4)
        while x < 3.9:
            wide = RANDOM.uniform(.55, 1.0)
            corners = [math.hypot(px, max(pz, 0)) for px in (x, x + wide) for pz in (z0, z0 + .46)] + [0 if x < 0 < x + wide else 9]
            nearest = min(math.hypot(min(max(0, x), x + wide), max(z0 + .46, 0) if z0 < 0 else z0), *corners)
            if min(corners) > OPENS + .48 or (nearest > OPENS + .48): made.append(box_block((x + wide / 2, .06, z0 + .23), (wide / 2 - .005, DEEP / 2, .225), 120 + row * 20 + int(x * 3), .022, 420))
            x += wide
    # What shows between the blocks is a dark core of rubble.
    n = 40
    g = np.linspace(0, math.pi, n)
    inner = np.stack([(OPENS + .30) * np.cos(g), np.full(n, .05), (OPENS + .30) * np.sin(g)], 1)
    outer = np.stack([4.2 * np.clip(1.6 * np.cos(g), -1, 1), np.full(n, .05), np.minimum(4.2 * np.sin(g) * 1.6, 2.2)], 1)
    made.append((Part(np.concatenate([inner, outer]), [[i, i + 1, n + i + 1, n + i] for i in range(n - 1)], STONE),) * 2)
    return made


if not ARGS or ARGS[0] != 'look':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    STONE = rock('hewn', srgb('8a7a60'), srgb('40372b'), srgb('75593a'))
    pairs = arch()
    print('blocks', len(pairs), 'triangles', sum(len(a.f) for a, _ in pairs), flush=True)
    for part, full in pairs:
        for p in {id(part): part, id(full): full}.values(): p.move((0, 0, SPRINGS))
    low, high = [a for a, _ in pairs], [b for _, b in pairs]
    fine = together('arch_full', high)
    wall = together('arch', low)
    unwrap(wall, 60, .002)
    bake(wall, 'stone_arch', 2048, [fine], .012, small={'orm': 1024}, two_sided=True)
    export(NAME, [wall], 88)
look(NAME, {'front': ((0, 0, 1.6), (.3, -4.6, 1.7), 30, (1280, 720))}, [('SPOT', (-3, -4.5, 3.5), (0, 0, 1.4), 300, (1, .85, .66), 60)], samples=32, world=(.05, .055, .065), power=.4)
