"""Loose things for the vat hall: the stand that holds somebody's slings, a chain with a hook, and what comes down when the hall breaks.

    blender -b -t 3 --python rigging.py -- final renders

stand: its foot at the origin, its fork over (0, 2.02, 0) in the game's axes, the post behind (-Z). chain: hangs down from the origin. The others turn about their middle.
"""
import os, sys
sys.path.insert(0, 'D:/code/OpenNV/local/people-models')
from steel_kit import *                                                       # noqa: E402,F403

TITLE = 'film_vat_rigging'
bpy.ops.wm.read_factory_settings(use_empty=True)
RING = 2.03
APART = 6.                                                                    # the things stand so far from each other while they are painted


def stand():
    post = .36                                                                # how far behind the ring the post stands
    box((0, post, .95), (.035, .035, .93), 'paint_yellow', chamfer=.006)
    for z in (.55, 1.10, 1.55):
        box((0, post, z), (.043, .043, .030), 'gunmetal', chamfer=.005)
    tube([(0, post, 1.82), (0, post, 2.10), (0, post - .03, 2.15), (0, post - .10, 2.16), (0, .13, 2.10)], .024, 'steel_dark', 10)
    for s in (-1, 1):                                                         # the fork from which the ring is lifted
        tube([(0, .15, 2.108), (s * .035, .11, 2.09), (s * .040, .0, 2.045), (s * .040, -.05, 2.050), (s * .040, -.075, 2.085)], .011, 'steel', 8)
    for k in range(3):
        a = math.radians(90 + 120 * k)
        foot = np.array([.62 * math.cos(a), post + .42 * math.sin(a), 0])
        foot[1] = min(foot[1], post + .34)
        top = np.array([0, post, .62])
        way = foot + (0, 0, .03) - top
        tube([top, top + way * .5, foot + (0, 0, .03)], .021, 'paint_yellow', 8)
        turned_shaft(foot[:2], [(.060, 0), (.060, .012), (.036, .022), (.030, .045)], 14, 'steel_dark', start=True)
    for z in (.62, 1.30):
        with On((0, post - .0365, z), (1, 0, 0), (0, 0, 1)):
            for t in (-.05, .02, .09):
                put([(-.034, t, .0008), (.034, t + .03, .0008), (.034, t + .065, .0008), (-.034, t + .035, .0008)], [(0, 1, 2, 3)], 'ad_black', toward=(0, 0, 9))
    keep('stand', (0, 0, 0))


def link(centre, flat, r=.0085, wide=.026, high=.040):
    a = 2 * np.pi * np.arange(14) / 14
    x, z = wide * np.cos(a), high * np.sin(a) + np.sign(np.sin(a)) * .012
    p = np.stack([x, 0 * x, z], 1) if flat else np.stack([0 * x, x, z], 1)
    tube(p + centre, r, 'steel_rusty', 6, closed=True)


def chain(x, count=34):
    for k in range(count):
        link(np.array([x, 0, -.05 - .084 * k]), k % 2 == 0)
    end = -.05 - .084 * count
    tube([(x, 0, end + .02), (x, 0, end - .06), (x + .05, 0, end - .10), (x + .075, 0, end - .16), (x + .05, 0, end - .22), (x - .01, 0, end - .235), (x - .05, 0, end - .20), (x - .055, 0, end - .165)], .017, 'steel_dark', 9)
    keep('chain', (x, 0, 0))


def beam(x, name, long, holes):
    """A broken length of roof beam."""
    section = [(-.09, -.15), (.09, -.15), (.09, -.135), (.010, -.125), (.010, .125), (.09, .135), (.09, .15), (-.09, .15), (-.09, .135), (-.010, .125), (-.010, -.125), (-.09, -.135)]
    ends = np.linspace(-long / 2, long / 2, 9)
    bend = .10 * (ends / long * 2) ** 2
    loft([[(x + a, y, b + c) for a, b in section] for y, c in zip(ends, bend)], 'steel_rusty', True, True, crease=20)
    for y in np.linspace(-long / 2 + .2, long / 2 - .2, holes):
        box((x, y, .1 * (y / long * 2) ** 2), (.075, .008, .12), 'steel_dark', chamfer=.003)
    keep(name, (x, 0, 0))


def tin(x):
    """A sheet of the roof, torn and bent."""
    line = np.linspace(-.55, .55, 45)
    rows = []
    for y in np.linspace(-1., 1., 9):
        wave = .028 * np.sign(np.sin(line * 2 * np.pi / .16)) * np.minimum(1, np.abs(np.sin(line * 2 * np.pi / .16)) * 2)
        rows.append([(x + a, y + .06 * math.sin(a * 9), b + .22 * (y + .2) ** 2 + .10 * a * y) for a, b in zip(line, wave)])
    skin(rows, 'steel_rusty', toward=(x, 0, 50), around=False, crease=60)
    skin([[(p[0], p[1], p[2] - .004) for p in row] for row in rows], 'steel_rusty', toward=(x, 0, -50), around=False, crease=60)
    keep('tin', (x, 0, 0))


def broken_pipe(x):
    pipe([(x, -1.3, 0), (x, .7, 0), (x, .7, .62)], .10, 'copper_worn', 14, .22, 5)
    for at, way in (((x, -1.25, 0), (0, 1, 0)), ((x, .1, 0), (0, 1, 0)), ((x, .7, .55), (0, 0, 1))):
        ring_on(at, way, .098, .150, .05, 'gunmetal', 14)
    keep('pipe', (x, 0, 0))


stand()
chain(APART)
beam(2 * APART, 'beam_1', 4.6, 6)
beam(3 * APART, 'beam_2', 3.0, 4)
tin(4 * APART)
broken_pipe(5 * APART)
finish(TITLE, 1.2, narrow=.02)
hd = (1100, 800)
lamps = [((2, 4, 3), 300, (1., .92, .8), .4), ((-2, 1, -2), 120, (.4, 1., .3), .6)]
photograph(TITLE, {'stand': ((1.6, 1.9, 2.3), (0, 1.1, 0), 45, hd), 'chain': ((APART, -1.2, 4.5), (APART, -1.5, 0), 45, hd), 'loose': ((3 * APART + 1, 5, 12), (3.4 * APART, 0, 0), 55, hd)}, lamps + [((3 * APART, 6, 5), 900, (1, .9, .8), 1)], (.4, .5, .5), .1)
