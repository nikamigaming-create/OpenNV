"""Builds the inner door between the vault and its entrance: two thick leaves whose edges lock into each other, the 1 on
one and the 3 on the other, in a deep frame with two warning lamps on its head.

    blender -b --python film_slide_door.py -- [deliver] [renders [film,open,behind]]

The origin lies on the floor in the middle of the door. The leaves are nodes that slide along x, 1.1 metres each.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vault_kit import *                                                       # noqa: E402,F403

TITLE = 'film_slide_door'
HALF, HIGH = 1.12, 2.42                                                       # of the opening
THICK = .17
# Where the leaves meet, from the head down: ours steps like a key.
SEAM = [(.05, HIGH + .1), (.05, 1.98), (-.13, 1.80), (-.13, 1.47), (.13, 1.26), (.13, .82), (-.06, .63), (-.06, -.02)]


def chamfered(loop, material, low, high, edge=.014):
    """A plate whose front edge has been taken off."""
    inner = inset(loop, edge)
    n = len(loop)
    sheet([inner], high - .004, high, material)
    hoop([np.c_[loop, np.full(n, low)], np.c_[loop, np.full(n, high - edge)], np.c_[inner, np.full(n, high)]], 'steel', 25)
    sheet([loop], low, low + .004, material)


def leaf(side):
    seam = np.array(SEAM)
    outer = side * (HALF + .16)
    loop = np.concatenate([seam, [(outer, -.02), (outer, HIGH + .1)]])
    if side < 0:
        loop = loop[::-1]
    area = np.sum(loop[:, 0] * np.roll(loop[:, 1], -1) - np.roll(loop[:, 0], -1) * loop[:, 1])
    if area < 0:
        loop = loop[::-1]
    chamfered(loop, 'steel_dark', -THICK / 2, THICK / 2)
    front = THICK / 2
    # A raised skin that keeps clear of the seam, painted once.
    skin_ = inset(loop, .075)
    chamfered(skin_, 'blue_steel', front - .002, front + .020, .010)
    for q in inset(loop, .040):
        if abs(q[0]) < HALF and .02 < q[1] < HIGH:
            bolt(q, .015, .011, 'steel', base=front)
    # The figure stands out of the plate, as thick as a thumb.
    digit, x = ('1', -.56) if side < 0 else ('3', .60)
    for k, stroke in enumerate(numeral(digit, 1.12)):
        points = stroke + (x, 1.06)
        area = np.sum(points[:, 0] * np.roll(points[:, 1], -1) - np.roll(points[:, 0], -1) * points[:, 1])
        sheet([points if area > 0 else points[::-1]], front + .018, front + .046 + .0006 * k, 'yellow_faded')
    low, high = (min(side * .2, side * 1.05), .08), (max(side * .2, side * 1.05), 2.3)
    chips(70, low, high, front + .0205, 'steel', .022, False, 5 + side)
    chips(40, (low[0], .06), (high[0], .5), front + .0205, 'steel', .034, False, 8 + side)
    scratches(34, (low[0], .15), (high[0], 1.5), front + .0205, 'steel', .5, seed=12 + side)
    # Hazard stripes along the foot, and hand rails to pull it by.
    for k in range(6):
        a = side * (.26 + k * .145)
        q = np.array([(a, .10), (a + .07, .10), (a + .13, .22), (a + .06, .22)])
        sheet([q], front + .0202, front + .0216, 'paint_yellow')
    x = side * .27
    pipe([(x, 1.40, front + .01), (x, 1.40, front + .075), (x, .92, front + .075), (x, .92, front + .01)], .014, 'steel', 9, .03)


def frame():
    """A cast frame as deep as a hand is long, in a wall of plates."""
    hole = rounded(2 * HALF, HIGH + .30, .30, 8, (0, HIGH / 2 - .15))
    outer = rounded(2 * HALF + .62, HIGH + .92, .46, 8, (0, HIGH / 2 - .15))
    n = len(hole)
    at = lambda loop, z: np.c_[loop, np.full(n, z)]
    mid = rounded(2 * HALF + .16, HIGH + .46, .36, 8, (0, HIGH / 2 - .15))
    brow = rounded(2 * HALF + .48, HIGH + .78, .44, 8, (0, HIGH / 2 - .15))
    hoop([at(outer, .10), at(outer, .27), at(brow, .33), at(mid, .33), at(hole, .25), at(hole, .11)], 'iron', 30)
    sheet([np.array([(-3.4, HIGH + .12), (3.4, HIGH + .12), (3.4, 3.6), (-3.4, 3.6)])], .10, .14, 'steel_dark')
    for s in (-1, 1):
        q = np.array([(s * (HALF + .05), -.05), (s * 3.4, -.05), (s * 3.4, HIGH + .13), (s * (HALF + .05), HIGH + .13)])
        sheet([q if s > 0 else q[::-1]], .10, .14, 'steel_dark')
        for k in range(3):                                                    # ribs of the wall
            box((s * (1.72 + k * .52), 1.8, .165), (.035, 1.85, .03), 'steel_dark', chamfer=.008)
        for y in (.35, 1.05, 1.75, 2.35):
            bolt((s * (HALF + .165), y), .030, .020, 'steel', base=.33)
        pipe([(s * 1.60, -.1, .22), (s * 1.60, 2.62, .22), (s * 1.10, 3.04, .22), (s * .34, 3.04, .22)], .036, 'rust', 12, .10)
        for y in (.5, 1.6, 2.4):
            ring_on((s * 1.60, y, .22), (0, 1, 0), .036, .052, .05, 'steel', 12)
    chips(50, (-1.35, .1), (1.35, HIGH + .1), .331, 'steel_rusty', .03, True, 21)


def head_lamps():
    """A cast box with two red glasses in cages, and the cables that feed it."""
    pressed((0, 3.00), .74, .34, ((0, .13), (0, .33), (.02, .36), (.06, .36)), 'iron', .08)
    for x in (-.09, -.03, .03, .09):
        tube([(x, 2.86, .34), (x, 2.76, .37), (x, 2.66, .345)], .012, 'rubber', 7)
    for s in (-1, 1):
        c = (s * .235, 3.00)
        turned_shaft(c, [(.135, .355), (.135, .385), (.115, .395), (.112, .380)], 24, 'steel')
        for k in range(4):
            a = math.pi * k / 4 + .4
            u = np.array([math.cos(a), math.sin(a)]) * .120
            t = np.linspace(-1, 1, 11)
            tube(np.c_[c[0] + u[0] * t, c[1] + u[1] * t, .39 + .135 * np.sqrt(np.clip(1 - t * t * .98, 0, 1))], .0065, 'steel', 6)


def glasses():
    for s in (-1, 1):
        turned_shaft((s * .235, 3.00), [(.104, .380), (.102, .415), (.086, .460), (.055, .492), (.0, .503)], 24, 'lamp_glow', crease=80)


def sill():
    """The rail the leaves run on, and the floor before it."""
    box((0, -.03, .0), (3.4, .03, .34), 'steel_dark', chamfer=.006)
    for z in (-.05, .05):
        box((0, .006, z), (3.3, .012, .010), 'steel', chamfer=.003)


def rubbed(corners, n, kind, shade, worn, light):
    x, y, z = corners[..., 0], corners[..., 1], corners[..., 2]
    run = np.clip(ruinkit.noise3(corners * (1, 1, .12) + 90, .10) * 1.5 - .15, 0, 1)
    cloud = np.clip(ruinkit.noise3(corners + 5, .8) * 1.6, 0, 1)
    foot = np.clip(1 - z / .35, 0, 1)
    return shade * (1 - .40 * run) * (1 - .32 * cloud) * (1 - .25 * foot), worn + .5 * foot + .3 * np.clip(ruinkit.noise3(corners + 60, .3) * 1.4 - .3, 0, 1)


def main():
    begin()
    upright = dict(along=(1, 0, 0), up=(0, 0, 1))
    with On((0, 0, 0), **upright):
        frame()
        head_lamps()
        sill()
    keep('frame')
    for side, name in ((-1, 'leaf_left'), (1, 'leaf_right')):
        with On((0, 0, 0), **upright):
            leaf(side)
        keep(name)
    with On((0, 0, 0), **upright):
        glasses()
    keep('warnings', tint=lambda p: np.broadcast_to(np.array([1., .10, .05]), p.shape))
    finish(TITLE, 1.1, [(0, -4, 1.6), (.8, -3, 1.3), (-.8, -3, 1.9)], ((-1.2, 1.2), (-.2, .2), (.1, 3.0)), .012, rubbed, stray=.3)
    deliver(TITLE)
    GLOWS['lamp_glow'] = ((1., .06, .03), 7.)
    lights = [((-1.6, 3.3, 1.9), 400, (1, .10, .05), .06), ((1.8, 2.2, 2.6), 170, (.62, .74, .78), .15)]
    if any(wish in ARGUMENTS[-1] for wish in ('open', 'behind')):
        bpy.data.objects['leaf_left'].location.x -= .34
        bpy.data.objects['leaf_right'].location.x += .34
        lights += [((0, 1.8, -3.), 700, (.9, 1, .97), .1)]
    photograph(TITLE, {'film': ((-.25, 1.75, 2.9), (.05, 1.95, 0), 44, HD), 'open': ((-.25, 1.75, 2.9), (.05, 1.95, 0), 44, HD), 'behind': ((.3, 1.6, -2.4), (0, 1.5, 0), 50, HD)}, lights, (.3, .35, .4), .04)


main()
