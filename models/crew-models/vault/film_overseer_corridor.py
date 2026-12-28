"""Builds the long steel corridor behind the overseer for the opening film of Fallout.

    blender -b --python film_overseer_corridor.py -- [final] [renders [film,near,left,floor,end]]

The origin lies on the floor where the speaker stands. The corridor runs from there away from the viewer to a closed
door with a painted 13, 26 metres behind.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vault_kit import *                                                       # noqa: E402,F403

TITLE = 'film_overseer_corridor'
bpy.ops.wm.read_factory_settings(use_empty=True)
HALF, TOP, BAY = 1.55, 2.95, 2.4                                              # half the width, the height, and from frame to frame
FIRST, BAYS = -2.4, 12                                                        # where the first bay starts (toward the viewer), and how many
END = FIRST + BAY * BAYS                                                      # 26.4
LAMP, LONG = 2.235, .86                                                       # how high the wall lamps hang, and half their length
GRATE = .66                                                                   # half the width of the grating
CLEAR = BAY - .24                                                             # a bay between two frames
UPPER, LOWER, FRAME = 'rust_brown', 'steel_dark', 'iron'


def wall_panels(side, bay):
    """One bay of a side wall, drawn flat: x from -CLEAR/2 to CLEAR/2, y up, z into the corridor."""
    w = CLEAR / 2
    kind = LAYOUT[side][bay]
    box((0, 1.17, -.03), (w + .1, 1.25, .025), 'steel_dark', chamfer=.004)
    # the skirting, its top edge kicked bright
    box((0, .085, .03), (w, .085, .03), 'steel', chamfer=.010)
    for x in np.linspace(-w + .1, w - .1, 5):
        bolt((x, .10), .010, .007, 'steel_dark', base=.06)
    if kind == 'door':
        return side_door(w)
    # lower plates: pressed, with two long stiffening beads
    for i in range(2):
        c = (i - .5) * w
        pressed((c, .61), w - .025, .80, ((0, 0), (0, .012), (.006, .018), (.040, .018), (.052, .032), (.060, .034)), LOWER, .035)
        for y in (.42, .61, .80):
            pressed((c, y), w - .22, .055, ((0, .033), (.006, .042), (.016, .046)), LOWER, .027)
        for x in (-1, 1):
            for y in (.245, .61, .975):
                bolt((c + x * (w / 2 - .035), y), .0095, .007, 'steel', base=.018)
        a, b = (c - w / 2 + .014, .212), (c + w / 2 - .014, 1.005)
        near = 44
        chips(near, a, b, .018, 'steel', .020, seed=bay + 40 * side)
        chips(near // 2, (c - w / 2 + .1, .28), (c + w / 2 - .1, .50), .034, 'steel', .017, False, seed=bay)
        scratches(near // 2, (c - w / 2 + .09, .27), (c + w / 2 - .1, .94), .034, 'steel', .4, seed=bay + 9)
    # the rubbing rail
    section = np.array([(1.035, .0), (1.035, .030), (1.045, .052), (1.060, .066), (1.080, .071), (1.100, .066), (1.115, .052), (1.125, .030), (1.125, .0)])
    loft([[(x, y, z) for y, z in section] for x in (-w, -w * .33, w * .33, w)], 'steel', crease=50)
    box((0, 1.150, .012), (w, .018, .010), 'paint_yellow', chamfer=.004)
    chips(14, (-w, 1.133), (w, 1.167), .022, 'steel', .008, seed=bay + 5)
    # upper: ribbed sheets, or something set into them
    box((0, 1.180, .020), (w, .012, .022), FRAME, chamfer=.004)
    if kind == 'ribs':
        corrugated(-w, w, 1.185, 2.33, .030, 13, UPPER, 4)
        chips(max(2, 12 - bay), (-w, 1.19), (w, 1.32), .004, 'steel_dark', .012, seed=bay + 11)
    elif kind == 'plates':
        for i in range(3):
            c = (i - 1) * w * 2 / 3
            pressed((c, 1.757), w * 2 / 3 - .02, 1.13, ((0, 0), (0, .010), (.006, .016), (.05, .016), (.066, .034), (.076, .037)), UPPER, .05)
            for x in (-1, 1):
                for y in (1.23, 1.58, 1.94, 2.285):
                    bolt((c + x * (w / 3 - .034), y), .0085, .006, 'steel', base=.016)
            chips(max(2, 12 - bay), (c - w / 3 + .015, 1.2), (c + w / 3 - .015, 2.31), .016, 'steel_dark', .012, seed=bay + i * 3)
    elif kind == 'boxes':
        corrugated(-w, -.1, 1.185, 2.33, .030, 6, UPPER, 4)
        pressed((w / 2 - .05, 1.757), w - .1, 1.13, ((0, 0), (0, .010), (.006, .016)), UPPER, .05)
        switch_boxes((w / 2 - .05, 1.72))
    elif kind == 'vent':
        corrugated(-w, -.42, 1.185, 2.33, .030, 4, UPPER, 4)
        corrugated(.42, w, 1.185, 2.33, .030, 4, UPPER, 4)
        pressed((0, 1.757), .82, 1.13, ((0, 0), (0, .012), (.008, .020), (.05, .020)), UPPER, .05)
        louvre((0, 1.86), .62, .70)
        lettering(f'VENT {bay}', (0, 1.31), .075, .020, middle=True)
    elif kind == 'pipes':
        corrugated(-w, w, 1.185, 2.33, .030, 13, UPPER, 4)
        standpipes(bay)
    box((0, 2.365, .02), (w, .035, .035), FRAME, chamfer=.008)


def side_door(w):
    """A cabin door in a deep frame."""
    for x in (-1, 1):
        corrugated(*sorted((x * w, x * .64)), .19, 2.33, .030, 3, UPPER, 4)
    outer, inner = rounded(1.26, 2.2, .16, 5, (0, 1.24)), rounded(.98, 1.98, .12, 5, (0, 1.21))
    sheet([outer, inner], .0, .075, FRAME)
    along_ring = np.c_[rounded(1.10, 2.08, .14, 5, (0, 1.22)), np.full(24, .078)]
    tube(along_ring, .012, 'rubber', 6, closed=True)
    pressed((0, 1.21), .985, 1.985, ((0, -.02), (.0, -.005), (.06, -.004), (.075, .014), (.085, .017)), LOWER, .12, 5)
    pressed((0, 1.72), .52, .34, ((0, .016), (.006, .026), (.03, .026), (.036, .018)), 'steel', .05)
    pressed((0, 1.72), .43, .25, ((0, .010), (.004, .020)), 'ad_black', .03)
    for y in (.45, .72, .99):
        pressed((0, y), .66, .08, ((0, .016), (.008, .028), (.02, .031)), LOWER, .038)
    wheel((.33, 1.25), .085, 'paint_red', .009, 4, .016, .055)
    for a in rounded(1.18, 2.14, .15, 4, (0, 1.235))[::2]:
        bolt(a, .011, .008, 'steel', base=.075)
    chips(26, (-.47, .24), (.47, .62), .017, 'steel', .02, False, 7)
    chips(24, (-.48, .24), (.48, 2.18), .001, 'steel', .016, True, 8)
    box((0, 2.365, .02), (w, .035, .035), FRAME, chamfer=.008)
    lettering(f'{100 + 10 * DOORS.pop()}', (0, 1.98), .10, .017, 'ad_cream', middle=True)


def switch_boxes(at):
    x, y = at
    pressed((x - .2, y + .08), .42, .60, ((0, .016), (.0, .105), (.012, .118), (.02, .119)), 'lorry_grey', .03)
    pressed((x - .2, y + .08), .34, .50, ((0, .118), (.004, .124), (.01, .125)), 'lorry_grey', .02)
    for v in (-.13, .29):
        box((x - .415, y + v, .09), (.012, .035, .022), 'steel', chamfer=.004)
    box((x - .04, y + .08, .132), (.014, .045, .010), 'steel', chamfer=.004)
    lettering('LIGHTS', (x - .2, y + .20), .055, .125, 'paint_red', middle=True)
    pressed((x + .24, y + .2), .26, .34, ((0, .016), (.0, .075), (.010, .085)), 'steel', .03)
    for i, m in enumerate(('paint_red', 'paint_green', 'ad_black')):
        turned_shaft((x + .24, y + .3 - i * .095), [(.030, .084), (.030, .094), (.020, .096), (.020, .112), (.015, .116)], 12, m)
    turned_shaft((x + .24, y - .16), [(.085, .016), (.085, .05), (.075, .06), (.070, .056)], 18, 'steel')
    turned_shaft((x + .24, y - .16), [(.071, .0555)] * 1 + [(.001, .0556)], 18, 'ad_cream')
    box((x + .255, y - .145, .058), (.030, .002, .0012), 'ad_black', turned(z=38), .0005)
    for a, b in (((x - .26, y + .37, .06), (x - .26, 2.42, .06)), ((x - .14, y + .37, .05), (x - .14, 2.42, .05)), ((x + .24, y + .36, .045), (x + .24, 2.42, .045))):
        pipe([a, b], .014, 'steel_dark', 8)
        for t in (.25, .75):
            c = np.array(a) + (np.array(b) - a) * t
            box((c[0], c[1], .035), (.028, .010, .024), 'steel', chamfer=.003)
    pipe([(x - .01, y - .1, .06), (x + .06, y - .1, .06), (x + .06, y - .16, .035), (x + .165, y - .16, .035)], .010, 'copper', 7, .05)


def turned_shaft_on_floor(x, out, r):
    ring_on((x, .008, out), (0, 1, 0), r, r + .03, .016, 'steel', 12)


def louvre(at, wide, high):
    x, y = at
    outer, inner = rounded(wide, high, .04, 3, at), rounded(wide - .10, high - .10, .025, 3, at)
    sheet([outer, inner], .018, .045, FRAME)
    box((x, y, .012), (wide / 2 - .05, high / 2 - .05, .010), 'ad_black', chamfer=.001)
    n = 11
    for i in range(n):
        v = y - high / 2 + .075 + i * (high - .15) / (n - 1)
        box((x, v, .032), (wide / 2 - .052, .024, .0022), 'steel', turned(x=-38), .001)
    for q in rounded(wide - .05, high - .05, .03, 1, at):
        bolt(q, .009, .007, 'steel', base=.045)


def standpipes(bay):
    """Pipes that come up from the gutter and go into the tray, with a valve."""
    for x, r, m, out, top in ((-.42, .048, 'paint_red', .345, 2.62), (-.18, .026, 'tin', .12, 2.655), (.0, .032, 'copper', .46, 2.72)):
        pipe([(x, -.02, .11), (x, 2.34, .11), (x, top, out)], r, m, 12, .10)
        turned_shaft_on_floor(x, .11, r)
        for y in (.55, 1.55, 2.2):
            box((x, y, .05), (r + .025, .016, .06), 'steel_dark', chamfer=.004)
            ring_on((x, y, .10), (0, 1, 0), r, r + .008, .034, 'steel_dark', 12)
    for y in (1.15, 1.42):
        ring_on((-.42, y, .10), (0, 1, 0), .05, .095, .022, 'steel', 14, 6)
    ring_on((-.42, 1.285, .10), (0, 1, 0), .05, .078, .13, 'paint_red', 14)
    wheel((-.42, 1.285), .10, 'steel', .010, 4, .17, .07)
    ring_on((-.18, 1.72, .10), (0, 1, 0), .03, .052, .06, 'brass', 10)
    turned_shaft((-.18, 1.72), [(.018, .14), (.018, .165), (.055, .17), (.055, .195), (.048, .202)], 14, 'brass')
    turned_shaft((-.18, 1.72), [(.046, .1955), (.001, .1956)], 14, 'ad_cream')


def tray(side):
    """What runs along the slope between wall and ceiling through the whole length: cables on the left, pipes on the right."""
    n = 2 * BAYS + 1
    y = np.linspace(FIRST, END, n)
    s = -1 if side == 0 else 1
    at = lambda out, z: s * (HALF - out)
    if side == 0:
        for z, out in ((2.42, .10), (2.42, .42)):
            box((at(out, z), (FIRST + END) / 2, z + .015), (.006, (END - FIRST) / 2, .035), 'lorry_grey', chamfer=.002)
        for i in range(int((END - FIRST) / .30)):
            box((at(.26, 0), FIRST + .15 + i * .30, 2.40), (.16, .014, .010), 'steel_dark', chamfer=.002, floor=True)
        for k, (out, r, m) in enumerate(((.14, .017, 'rubber'), (.175, .013, 'ad_black'), (.21, .020, 'rubber'), (.255, .015, 'glove_red'), (.295, .021, 'rubber'), (.34, .014, 'ad_grey'), (.375, .017, 'ad_black'))):
            wave = CHANCE.normal(0, .010, n)
            tube(np.c_[s * (HALF - out - wave), y, 2.413 + r + CHANCE.uniform(0, .010, n)], r, m, 6)
        for k, (out, r, m) in enumerate(((.19, .016, 'ad_black'), (.24, .014, 'yellow_faded'), (.32, .016, 'rubber'))):
            tube(np.c_[s * (HALF - out - CHANCE.normal(0, .012, n)), y, 2.452 + r + CHANCE.uniform(0, .008, n)], r, m, 6)
    else:
        for out, z, r, m, sides in ((.17, 2.50, .070, 'tin', 14), (.345, 2.62, .048, 'paint_red', 12), (.46, 2.72, .032, 'copper', 10), (.12, 2.655, .026, 'tin', 8)):
            tube([(s * (HALF - out), a, z) for a in (FIRST, (FIRST + END) / 2, END)], r, m, sides)
            for i in range(BAYS):
                LEVEL[0] = level(i)
                c = FIRST + BAY * i + (.75 if r > .06 else 1.55 if r > .04 else 1.1)
                if r > .04:
                    for d in (-.014, .014):
                        ring_on((s * (HALF - out), c + d, z), (0, 1, 0), r - .004, r + .028, .020, 'steel', max(7, sides - 3 * LEVEL[0]), 6 if i in (1, 2, 3) and d > 0 else 0)
                elif i % 2 == 0:
                    ring_on((s * (HALF - out), c, z), (0, 1, 0), r - .004, r + .010, .05, 'brass' if m == 'copper' else 'steel', 6)
    LEVEL[0] = 0


def portal(y, wide=.10):
    """A frame that carries the walls: a channel section bent round the corridor, with gussets in its corners."""
    path = np.array([(HALF + .02, -.02), (HALF + .02, 2.38), (HALF - .52, TOP + .02), (-HALF + .52, TOP + .02), (-HALF - .02, 2.38), (-HALF - .02, -.02)])
    way = np.diff(path, axis=0)
    way /= np.linalg.norm(way, axis=1, keepdims=True)
    inward = np.stack([-way[:, 1], way[:, 0]], 1)
    lean = [inward[0]] + [(a + b) / (1 + a @ b) for a, b in zip(inward[:-1], inward[1:])] + [inward[-1]]
    section = ((-wide, 0), (-wide, .120), (-wide + .008, .130), (-wide * .55, .130), (-wide * .45, .100), (wide * .45, .100), (wide * .55, .130), (wide - .008, .130), (wide, .120), (wide, 0))
    loft([[(p[0] + q[0] * d, y + a, p[1] + q[1] * d) for a, d in section] for p, q in zip(path, lean)], FRAME, False, False, crease=25)
    for i, (a, b) in enumerate(zip(path[:-1], path[1:])):
        long = np.linalg.norm(b - a)
        for t in np.arange(.16, long - .10, .27 if LEVEL[0] == 0 else .54):
            p = a + way[i] * t + inward[i] * .130
            for k in (-1, 1):
                u, v = np.array([0, 1., 0]), np.array([way[i][0], 0, way[i][1]])
                if np.cross(u, v) @ np.array([inward[i][0], 0, inward[i][1]]) < 0:
                    u = -u
                with On((p[0], y + k * wide * .77, p[1]), u, v):
                    bolt((0, 0), .0125, .009, 'steel')
    for k, c in ((1, path[1]), (-1, path[4])):                                # gussets
        for face_ in (-1, 1):
            outline = [(c[0] - k * .0, c[1] - .30), (c[0] - k * .12, c[1] - .30), (c[0] - k * .20, c[1] - .02), (c[0] - k * .42, c[1] + .255), (c[0] - k * .36, c[1] + .33)]
            plate([outline], y + face_ * (wide + .004) - .006, y + face_ * (wide + .004) + .006, FRAME)
    for s in (-1, 1):                                                         # yellow bands at the height of the hand
        inner = HALF + .02 - .130
        for z0 in (1.02, 1.12, 1.22):
            with On((s * inner, y, z0), (0, -s, 0), (0, 0, 1)):
                for a, b in ((-wide + .008, -wide * .56), (wide * .56, wide - .008)):
                    pressed(((a + b) / 2, .02), b - a, .05, ((0, .0008), (.001, .0016)), 'paint_yellow', .003, 1)
        with On((s * inner, y, .1), (0, -s, 0), (0, 0, 1)):
            chips(18, (-wide + .006, 0), (wide - .006, 1.6), .0, 'steel', .013, True, int(y * 10) + s)


def ceiling(bay):
    y = FIRST + BAY * (bay + .5)
    box((0, y, TOP + .05), (HALF - .4, CLEAR / 2 + .1, .03), 'steel_dark', chamfer=.004)
    with On((0, y, TOP), (1, 0, 0), (0, -1, 0)):
        for s in (-1, 1):
            corrugated(*sorted((s * .20, s * (HALF - .50))), -CLEAR / 2, CLEAR / 2, .028, 5, UPPER, 3)
        box((0, 0, .005), (.20, CLEAR / 2, .02), FRAME, chamfer=.004)


def wall_lamp(side, bay):
    """A narrow tin trough on the wall under the tray, with two bare tubes one over the other."""
    s = -1 if side == 0 else 1
    with On((s * (HALF - .035), FIRST + BAY * (bay + .5), LAMP), (0, -s, 0), (0, 0, 1)):
        section = [(-.085, .0), (-.085, .030), (-.070, .048), (.070, .048), (.085, .030), (.085, .0)]
        loft([[(u, a, b) for a, b in section] for u in (-LONG - .05, LONG + .05)], 'tin', crease=20)
        for u in (-LONG - .02, LONG + .02):
            box((u, 0, .075), (.022, .072, .030), 'gun_plastic', chamfer=.006)
        for u in np.linspace(-LONG * .8, LONG * .8, 3):
            box((u, 0, .053), (.012, .080, .006), 'steel', chamfer=.002)


def tubes(side, bay):
    s = -1 if side == 0 else 1
    x, y = s * (HALF - .035 - .085), FIRST + BAY * (bay + .5)
    for z in (LAMP - .038, LAMP + .038):
        tube([(x, y + d, z) for d in np.linspace(-LONG, LONG, 5)], .017, 'lamp_glow', max(6, 12 - 2 * LEVEL[0]))
    return np.array([x, y, LAMP])


def floor(bay):
    y0, y1 = FIRST + BAY * bay, FIRST + BAY * (bay + 1)
    m = (y0 + y1) / 2
    for s in (-1, 1):
        x = s * (GRATE + HALF) / 2
        wide = (HALF - GRATE) / 2
        for k in range(2):
            c, half = y0 + BAY * (k + .5) / 2, BAY / 4 - .004
            box((x, c, -.012), (wide, half, .012), 'steel', turned(*CHANCE.normal(0, .05, 2), 0), .004)
            for a in (-1, 1):
                for b in (-1, 1):
                    with On((x + a * (wide - .05), c + b * (half - .06), 0), **FLOOR):
                        turned_shaft((0, 0), [(.012, -.001), (.009, .003)], max(4, 8 - 2 * LEVEL[0]), 'steel_dark')
        box((s * (GRATE + .012), m, -.018), (.012, BAY / 2, .021), 'steel_dark', chamfer=.004)
        # tread marks, worn away where people walk and thinned out in the distance
        if y0 < 9:
            for i in range(int((HALF - GRATE - .1) / .075)):
                for j in range(int(BAY / .075)):
                    px, py = s * (GRATE + .07 + (i + .5) * .075), y0 + (j + .5) * .075
                    fade = np.clip((py - 3.5) / 6, 0, 1)
                    rubbed = .30 * math.exp(-((px * s - .86) / .16) ** 2)
                    if py < .6 or CHANCE.random() < fade + rubbed or min(abs(py - y0), abs(py - m), abs(py - y1)) < .02:
                        continue
                    way = np.array([1, 1]) if (i + j) % 2 else np.array([1, -1])
                    way = way / 2 ** .5
                    a, b = way * .021, np.array([-way[1], way[0]]) * .0055
                    c = np.array([px, py])
                    q = [(*(c + a), .0), (*(c + b), .0), (*(c - a), .0), (*(c - b), .0), (*(c + a * .45), .0024), (*(c - a * .45), .0024)]
                    put(q, [(0, 1, 4), (1, 2, 5, 4), (2, 3, 5), (3, 0, 4, 5)], 'steel', toward=(px, py, 50), crease=10)
    # the grating
    for x in np.arange(-GRATE + .016, GRATE, .0335):
        a, h = .0022, .030
        p = [(x - a, v, z) for v in (y0 + .02, y1 - .02) for z in (0, -h)] + [(x + a, v, z) for v in (y0 + .02, y1 - .02) for z in (0, -h)]
        put(p, [(0, 4, 6, 2), (0, 2, 3, 1), (4, 5, 7, 6)], 'steel_dark', away=(x, m, -.02), crease=20)
    for v in np.arange(y0 + .07, y1 - .03, .10):
        put([(-GRATE, v - .003, -.002), (GRATE, v - .003, -.002), (GRATE, v + .003, -.002), (-GRATE, v + .003, -.002), (-GRATE, v - .003, -.012), (GRATE, v - .003, -.012)], [(0, 1, 2, 3), (4, 5, 1, 0)], 'steel_dark', away=(0, v, -.05), crease=20)
    for v in (y0 + .012, y1 - .012, m):
        box((0, v, -.018), (GRATE, .010, .018), 'steel_dark', chamfer=.003)
    # what lies below
    box((0, m, -.47), (GRATE + .12, BAY / 2, .02), 'stone_dark', chamfer=.002)
    for s in (-1, 1):
        box((s * (GRATE + .10), m, -.24), (.03, BAY / 2, .20), 'stone_dark', chamfer=.002)
    box((0, m, -.13), (GRATE + .08, .035, .05), 'rust_dark', chamfer=.006)


def gutter():
    for x, z, r, mat in ((-.38, -.28, .075, 'tin'), (-.16, -.33, .05, 'rust'), (.20, -.30, .09, 'steel_dark'), (.45, -.24, .035, 'copper')):
        tube([(x, a, z) for a in (FIRST, (FIRST + END) / 2, END)], r, mat, 10)


def far_end():
    """The bulkhead with the closed door and its number."""
    with On((0, END - .02, 0), (1, 0, 0), (0, 0, 1)):
        wall = [(-HALF - .1, -.03), (HALF + .1, -.03), (HALF + .1, 2.4), (HALF - .5, TOP + .1), (-HALF + .5, TOP + .1), (-HALF - .1, 2.4)]
        hole = rounded(1.90, 2.30, .34, 6, (0, 1.20))
        sheet([np.array(wall), hole], 0, .10, LOWER)
        sheet([rounded(2.26, 2.62, .46, 7, (0, 1.22)), hole], .08, .20, FRAME)
        for i, a in enumerate(rounded(2.08, 2.46, .40, 6, (0, 1.21))[::2]):
            bolt(a, .024, .016, 'steel', base=.20)
        tube(np.c_[rounded(1.96, 2.36, .36, 7, (0, 1.205)), np.full(32, .20)], .016, 'steel', 6, closed=True)
        # hazard stripes round the opening's foot
        for s in (-1, 1):
            for k in range(7):
                y = .16 + k * .145
                sheet([np.array([(s * 1.01, y), (s * 1.10, y + .05), (s * 1.10, y + .12), (s * 1.01, y + .07)])[::s]], .2008, .2022, 'paint_yellow')
        leaf = lambda i, z: np.c_[rounded(1.90 - 2 * i, 2.30 - 2 * i, .34 - i * .6, 6, (0, 1.20)), np.full(28, z)]
        loft([leaf(.0, .0), leaf(.0, .06), leaf(.012, .072), leaf(.10, .074), leaf(.115, .095), leaf(.16, .098), leaf(.175, .082), leaf(.20, .080)], LOWER, False, True, crease=30)
        for y in (.42, 2.02):
            pressed((0, y), 1.36, .10, ((0, .078), (.012, .100), (.03, .106)), LOWER, .048)
        for s in (-1, 1):                                                     # locking bars that run into the frame
            for y in (.62, 1.80):
                box((s * .74, y, .11), (.20, .040, .022), 'steel', chamfer=.008)
                box((s * .66, y, .115), (.055, .068, .035), FRAME, chamfer=.008)
        for d, x in (('1', -.215), ('3', .20)):
            for k, stroke in enumerate(numeral(d, .80)):
                sheet([stroke + (x, 1.30)], .0795, .0828 + k * .0002, 'paint_yellow')
        chips(26, (-.52, .90), (.50, 1.70), .0830, LOWER, .020, False, 3)
        chips(60, (-.90, .10), (.90, 2.30), .0745, 'steel', .020, True, 4)
        chips(30, (-.7, .12), (.7, .40), .0805, 'steel', .022, False, 5)
        wheel((0, .66), .13, 'paint_red', .013, 5, .08, .09)
        pressed((0, 2.67), .34, .13, ((0, .10), (.0, .15), (.01, .16)), FRAME, .03)
        turned_shaft((-.08, 2.67), [(.036, .16), (.036, .175), (.026, .19), (.008, .197)], 12, 'glove_red')
        turned_shaft((.08, 2.67), [(.036, .16), (.036, .175), (.026, .19), (.008, .197)], 12, 'eye_green')


DOORS = [3, 7, 4]
LAYOUT = (('ribs', 'ribs', 'boxes', 'ribs', 'door', 'plates', 'ribs', 'vent', 'ribs', 'door', 'plates', 'ribs'),
          ('ribs', 'plates', 'ribs', 'pipes', 'ribs', 'vent', 'door', 'ribs', 'plates', 'ribs', 'boxes', 'ribs'))


def rubbed(corners, n, kind, shade, worn, light):
    """Hands along the rail, boots along the skirting, a clean middle and dirt in the corners of eighty years."""
    x, y, z = corners[..., 0], corners[..., 1], corners[..., 2]
    noise = lambda size, k: ruinkit.noise3(corners + k, size)
    paint = np.isin(kind, (UPPER, LOWER, FRAME))[:, None]
    foot = np.clip(1 - z / .30, 0, 1) * (np.abs(x) > GRATE)
    hand = np.exp(-((z - 1.08) / .10) ** 2)
    worn = worn + .45 * foot * (.6 + noise(.3, 0)) + .5 * hand * np.isin(kind, ('steel',))[:, None]
    shade = np.where(paint, shade * (1 - .34 * np.clip(noise(.9, 40) * 1.6, 0, 1)), shade)
    shade = shade * (1 - .30 * np.clip(1 - np.abs(z - .02) / .10, 0, 1) * (np.abs(x) > 1.2))
    streak = np.clip(ruinkit.noise3(corners * (1, 1, .12) + 90, .10) * 1.4 - .2, 0, 1) * (np.abs(n[..., 2]) < .5)
    shade = np.where(paint, shade * (1 - .30 * streak), shade)
    path = np.exp(-((np.abs(x) - .86) / .20) ** 2) * (np.abs(z) < .02)
    return shade * (1 + .15 * path), worn + .55 * path


def level(bay):
    return 1 if bay == 0 else 0 if bay < 3 else 1 if bay < 5 else 2 if bay < 7 else 3


def main():
    for bay in range(BAYS):
        middle = FIRST + BAY * (bay + .5)
        LEVEL[0] = level(bay)
        for side in (0, 1):
            s = -1 if side == 0 else 1
            with On((s * HALF, middle, 0), (0, -s, 0), (0, 0, 1)):
                wall_panels(side, bay)
            a, b = np.array([s * (HALF + .04), middle, 2.36]), np.array([s * (HALF - .54), middle, TOP + .05])
            with On((a + b) / 2, (0, -s, 0), (b - a) / np.linalg.norm(b - a)):
                box((0, 0, -.02), (CLEAR / 2 + .1, .42, .014), 'steel_dark', chamfer=.003)
        ceiling(bay)
        floor(bay)
        wall_lamp(0, bay)
        wall_lamp(1, bay)
    for i in range(BAYS + 1):
        LEVEL[0] = level(i)
        portal(FIRST + BAY * i)
    LEVEL[0] = 0
    tray(0)
    tray(1)
    gutter()
    far_end()
    keep('corridor')
    for bay in range(BAYS):
        for side in (0, 1):
            LEVEL[0] = level(bay)
            middle = tubes(side, bay)
            keep(f'lamp_{bay + 1}{"lr"[side]}', middle, tint=lambda p: np.broadcast_to(np.array([.92, .96, 1.]), p.shape))
    finish(TITLE, 1.1, [(0, -1.3, 1.6), (.6, 4, 1.2), (-.6, 10, 1.7), (0, 0, 2.2)], ((-1.5, 1.5), (0, 26), (-.05, 2.9)), .012, rubbed, stray=.12)
    deliver(TITLE)
    GLOWS['lamp_glow'] = ((.92, .96, 1.), 14.)
    lamps = [((s * (HALF - .32), LAMP, -(FIRST + BAY * (b + .5))), 26, (.92, .96, 1.), .10) for b in range(BAYS) for s in (-1, 1)]
    hd = HD
    photograph(TITLE, {'film': ((0, 1.6, 1.3), (0, 1.5, -10), 28, hd), 'near': ((0, 1.5, -.6), (-1.5, 1.35, -3.6), 40, hd), 'right': ((-.5, 1.6, -3.2), (1.5, 1.5, -6.6), 44, hd),
                       'floor': ((.2, 1.5, -.5), (.3, 0, -3.2), 36, hd), 'end': ((0, 1.5, -20.5), (0, 1.3, -26), 34, hd), 'top': ((.1, 1.3, -1), (-.2, 2.8, -5), 46, hd)}, lamps, power=.01)


if __name__ == '__main__':
    main()
