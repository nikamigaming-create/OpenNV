"""A mechanic's chest: red steel with a domed lid and a black handle, five grey drawers in front, a mark pressed into each end."""
from item_kit import *
from stuffs import *
BREAK[0] = 40.
W, D = 22.5, 12.0                                                             # half its width and depth
HIGH = 21.0                                                                   # where the lid begins

# ----- the box: back, ends and a frame round the drawers
r = .55
side = lambda g, z: np.c_[rounded(2 * (W + g), 2 * (D + g), r + g, 3), np.full(16, z)]
loft([side(-.4, .5), side(0, .8), side(0, 1.6), side(.12, 1.7), side(.12, 2.1), side(0, 2.2)], 'red', True, False, 30)          # the foot with a bead
back = [(-W, -D), (-W, D), (W, D), (W, -D)]
outline = rounded(2 * W, 2 * D, r, 3)
# walls without the front: a strip that runs from the front left round the back to the front right
loop = [(-W + 1.4, -D), (-W + r, -D)] + [tuple(q) for q in outline[8:12][::1]] + [tuple(q) for q in outline[4:8][::-1]]
front = 2.2
wall = [(-W + 1.5, -D), (-W + .5, -D), (-W + .12, -D + .12), (-W, -D + .5), *[(-W, y) for y in np.linspace(-D + 2.5, D - 2.5, 5)], (-W, D - .5), (-W + .12, D - .12), (-W + .5, D),
        *[(x, D) for x in np.linspace(-W + 3, W - 3, 7)], (W - .5, D), (W - .12, D - .12), (W, D - .5), *[(W, y) for y in np.linspace(D - 2.5, -D + 2.5, 5)], (W, -D + .5), (W - .12, -D + .12), (W - .5, -D), (W - 1.5, -D)]
wall = np.array(wall)
loft([np.c_[wall, np.full(len(wall), z)] for z in (2.2, 7, 12, 17, HIGH)], 'red', False, False, 30, around=False, flip=False)
slab([np.array([(-W + .3, 0), (W - .3, 0), (W - .3, 1.3), (-W + .3, 1.3)])], -.0, .1, 'red', .02) if False else None
with At((0, -D, 0), upon((0, -1, 0)) @ turned(z=0)):
    pass
block((0, -D + .3, HIGH - .55), (W - 1.3, .3, .55), 'red', .06, 1)            # rails above and below the drawers
block((0, -D + .3, 2.7), (W - 1.3, .3, .5), 'red', .06, 1)
for s in (-1, 1):
    block((s * (W - 1.45), -D + .8, 11.5), (.12, .8, 9.2), 'red', .05, 1)
block((0, -D + 2.4, 11.5), (W - 1.2, .1, 9.4), 'dark', .04, 0)                # the dark behind them
# ----- five drawers, the third pulled out a little
zs = np.linspace(3.35, HIGH - 1.25, 6)
for k in range(5):
    lo, hi = zs[k] + .10, zs[k + 1] - .10
    out = -D - .05 - (.0, .0, 1.6, .0, .25)[k]
    x0 = W - 1.72
    # the front rolls over at the top into a grip that runs the whole width
    prof = [(0.30, lo), (.02, lo + .05), (-.06, lo + .25), (-.06, hi - 1.55), (.02, hi - 1.42), (.62, hi - 1.25), (.74, hi - 1.02), (.70, hi - .58), (.52, hi - .44), (-.02, hi - .52), (-.34, hi - .42), (-.42, hi - .20), (-.30, hi - .02), (.10, hi), (1.5, hi)]
    xs = np.linspace(-x0, x0, 6)
    rows = [np.array([(x, out + y, z) for y, z in prof]) for x in xs]
    loft(rows, 'grey', False, False, 30, around=False, flip=False)
    for s in (-1, 1):                                                         # caps that close the grip at both ends
        block((s * (x0 - .22), out + .22, hi - .80), (.24, .55, .78), 'grey', .10, 1)
        block((s * (x0 + .02), out + 1.0 + .9, (lo + hi) / 2), (.05, 1.9, (hi - lo) / 2 - .05), 'grey', .02, 0)
    if k == 2:
        lid([np.array([(-x0, out + .1), (x0, out + .1), (x0, -D + 2.3), (-x0, -D + 2.3)])], lo + .5, 'dark')
        for x, l_, r_ in ((-13, 9, .30), (-3.5, 7, .22), (5.5, 10, .34)):       # shanks of tools lie in it
            tube([(x, out + .9, hi - .55), (x + l_, out + 1.1, hi - .5)], r_, 'chrome', 8)
    screw((-x0 + 1.3, out - .06, lo + 1.0), (0, -1, 0), .22, .10)
    screw((x0 - 1.3, out - .06, lo + 1.0), (0, -1, 0), .22, .10)
    with At((x0 - 5.2, out - .07, lo + .92), upon((0, -1, 0))):              # a holder for a card
        slab([rounded(4.4, 1.15, .1, 1), rounded(3.8, .7, .05, 1)[::-1]], 0, .10, 'chrome', .025, bottom=False)
        slab([rounded(3.9, .8, .05, 1)], 0, .03, 'card', .01, bottom=False)
# ----- the lid: vaulted, with pressed ribs, over a rim
n = 13
q = np.linspace(0, np.pi, n)
arch = np.c_[-np.cos(q) * (D + .15), 1.7 + np.sin(q) ** .80 * 7.0]
arch = np.r_[[(-D - .15, .15)], arch, [(D + .15, .15)]]
cols = []
xs = [-W - .15, -W + .05, -W + .9, -W + 1.1, -W + 1.5, -W + 1.7, -9.6, -9.35, -8.95, -8.7, 8.7, 8.95, 9.35, 9.6, W - 1.7, W - 1.5, W - 1.1, W - .9, W - .05, W + .15]
for i, x in enumerate(xs):
    raised = {3: .22, 4: .22, 7: .22, 8: .22, 11: .22, 12: .22, 15: .22, 16: .22}.get(i - 0, 0) if False else (.20 if i in (3, 4, 7, 8, 11, 12, 15, 16) else 0)
    edge = -.30 if i in (0, len(xs) - 1) else 0
    m = np.array([0, 3.2])
    way = (arch - m) / np.linalg.norm(arch - m, axis=1, keepdims=True)
    p = arch + way * (raised + edge)
    p[0, 1] = p[-1, 1] = .15
    cols.append(np.c_[np.full(len(p), x), p[:, 0], p[:, 1] + HIGH])
loft(cols, 'red', False, False, 32, around=False)
for s, c in ((-1, cols[0]), (1, cols[-1])):                                   # its ends
    f = tuple(range(len(c)))
    put(c, outward(c, [f], c.mean(0) - (s * 5, 0, 0)), 'red', 30)
band = [(-W - .1, -D - .1), (W + .1, -D - .1), (W + .1, D + .1), (-W - .1, D + .1)]
loft([np.c_[rounded(2 * (W + g), 2 * (D + g), .6, 3), np.full(16, HIGH + z)] for g, z in ((.05, .0), (.32, .06), (.32, .80), (.15, .92))], 'red', False, False, 30)
# ----- the handle
top = HIGH + 8.7
for s in (-1, 1):
    with At((s * 6.0, 0, top + .1)):
        slab([rounded(3.4, 3.0, .5, 3)], -.35, .16, 'steel', .06)
        for u, v in ((-1.2, -1), (1.2, -1), (-1.2, 1), (1.2, 1)):
            with At((u, v, .15)):
                lathe([(.28, 0), (.22, .13), (.01, .18)], 'steel', 9, 60, False, False)
        block((0, -.62, .8), (.55, .13, .8), 'steel', .08, 1)
        block((0, .62, .8), (.55, .13, .8), 'steel', .08, 1)
        tube([(0, -.9, 1.05), (0, .9, 1.05)], .24, 'steel', 9)
h = curve([(-6.0, 0, top + 1.1), (-6.1, 0, top + 2.3), (-5.2, 0, top + 3.6), (-3.0, 0, top + 4.0), (3.0, 0, top + 4.0), (5.2, 0, top + 3.6), (6.1, 0, top + 2.3), (6.0, 0, top + 1.1)], .7)
t = np.abs(np.linspace(-1, 1, len(h)))
tube(h, np.interp(t, [0, .5, .62, .8, 1], [.98, .95, .72, .52, .58]), 'grip', 12)
# ----- two latches in front, hinges behind
for x in (-14.5, 14.5):
    with At((x, -D - .34, HIGH), upon((0, -1, 0))):
        slab([rounded(2.8, 2.5, .3, 3, (0, 1.9))], -.02, .2, 'steel', .06, bottom=False)
        slab([rounded(2.0, 4.0, .4, 3, (0, .1))], .22, .46, 'steel', .08)
        tube([(-1.1, 1.75, .36), (1.1, 1.75, .36)], .26, 'steel', 9)
        block((0, -1.45, .55), (.8, .28, .22), 'steel', .1, 1)
        for u in (-.95, .95):
            screw((u, 2.8, .2), r=.2, high=.1)
for x in (-14, 0, 14):
    tube([(x - 2.4, D + .45, HIGH + .1), (x + 2.4, D + .45, HIGH + .1)], .38, 'steel', 9)
    for z in (-1.5, 1.6):
        with At((x, D + (.0 if z < 0 else .32), HIGH + z), upon((0, 1, 0))):
            slab([rounded(4.6, 2.2, .2, 2)], -.02, .14, 'steel', .04, bottom=False)
            for u in (-1.5, 1.5):
                screw((u, 0, .14), r=.22, high=.1)
# ----- pressed into each end: a frame, a wrench across a cog
for s in (-1, 1):
    with At((s * W, 0, 11.6), np.stack([(0, s, 0), (0, 0, 1.), (s, 0, 0)], 1).astype(float)):
        slab([rounded(20.4, 16.2, 1.4, 4), rounded(18.8, 14.6, .9, 4)[::-1]], -.02, .30, 'red', .16, bottom=False)
        a = np.arange(48) * 2 * np.pi / 48
        rr = np.where((np.arange(48) // 3) % 2 == 0, 6.1, 5.0)
        slab([np.c_[np.cos(a) * rr, np.sin(a) * rr], ring_(3.6, 24)[::-1]], -.02, .34, 'red', .15, bottom=False)
        with At((0, 0, .30), turned(z=38)):
            w = np.array([(-7.2, -.75), (5.4, -.75), (6.3, -1.75), (7.8, -1.9), (8.9, -1.2), (7.4, -.65), (7.4, .65), (8.9, 1.2), (7.8, 1.9), (6.3, 1.75), (5.4, .75), (-7.2, .75), (-8.2, 1.5), (-9.0, .9), (-9.3, 0), (-9.0, -.9), (-8.2, -1.5)])
            slab([w], -.32, .34, 'red', .16, bottom=False)
        for u in (-9.3, 9.3):
            for v in (-7.2, 7.2):
                pass
    for y in (-D + 1.0, D - 1.0):                                             # rivets down the corners
        for z in (3.4, 8.0, 12.6, 17.2):
            with At((s * W, y, z), upon((s, 0, 0))):
                lathe([(.26, 0), (.2, .12), (.01, .17)], 'steel', 9, 60, False, False)
for x in (-1, 1):                                                             # corner shoes and rubber feet
    for y in (-1, 1):
        with At((x * (W - 2), y * (D - 2), 0)):
            lathe([(1.0, 0), (1.15, .15), (1.1, .7)], 'rubber', 14, 35, True, False)
        for z0 in (2.3, HIGH - 3.0):
            if y < 0 and z0 > 5:
                continue
            c = np.array([(x * (W + .14), y * (D - 2.6)), (x * (W + .14), y * (D - .4)), (x * (W - .0), y * (D + .04)), (x * (W - .4), y * (D + .14)), (x * (W - 2.6), y * (D + .14))])
            loft([np.c_[c, np.full(5, z)] for z in (z0, z0 + 2.7)], 'steel', False, False, 30, around=False)
# ----- the plate on the lid's front
way = np.array([0, -.80, .60])
with At((0, -D * .915, HIGH + 5.15), np.stack([(1., 0, 0), np.cross(way, (1., 0, 0)), way], 1)):
    slab([rounded(8.0, 3.05, .3, 3)], -.25, .14, 'plate', .05, weight=1.6)
    for p in PARTS[-3:]:
        p['own'] = (p['v'] - FRAME[-1][0]) @ FRAME[-1][1]
    for x in (-1, 1):
        screw((x * 3.75, 0, .13), r=.16, high=.08, sides=8)
name = Label(os.path.join(WORK, 'kit_plate.npy'))


def plate_paint(d):
    metal(rgb('c2bdae'), .3, .5, 501, .6)(d)
    m = name.at(d.q[:, 0] / 8.0 + .5, d.q[:, 1] / 3.05 + .5) * ramp(d.fuzz(.9, 503, 3), 1.2, .6)
    d.lay(rgb('8d1f12'), 1 - ramp(m, .3, .6), .5, 0)
    d.lay(rgb('cfcabb'), ramp(m, .3, .6), .4, .8)


def card(d):
    plastic(rgb('cfc29a'), .85, 505, .7, 1.)(d)
    x, y = d.q[:, 0], d.q[:, 1]
    d.lay(rgb('2a2622'), ramp(np.abs(np.sin(x * 8 + d.seed * 20) * np.sin(x * 3.1) * .22 + y), .10, .04) * (np.abs(x) < 1.6) * .8)


STUFF = dict(red=painted(rgb('9c2c16'), rgb('a19c93'), seed=511, chips=.80, gloss=.36, grime=.8, texture=.0014), grey=painted(rgb('6e716f'), rgb('a7a39b'), seed=513, chips=.70, gloss=.40, grime=.95), dark=metal(rgb('1a1918'), .8, .3, 515, .8, 1.1),
             steel=metal(rgb('8f8b83'), .38, .8, 517, .8, 1.4, .001, rgb('5b3a2a'), .22), chrome=metal(rgb('b6b4ae'), .22, .5, 519, .6), grip=rubber(rgb('1d1c1d'), 521), rubber=rubber(), card=card, plate=plate_paint, screw=screw_head())
finish('tool_kit', STUFF, 1024, sight=(8., 1., .45))
V = (900, 720)
photograph('tool_kit', {'a': ((52, -84, 62), (0, 0, 14), 34, V), 'b': ((-60, -60, 30), (-2, -2, 14), 36, V), 'c': ((60, 70, 50), (0, 0, 15), 34, V), 'n': ((14, -44, 34), (2, -10, 17), 42, V)})
