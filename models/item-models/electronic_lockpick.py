"""The electronic lock pick: an upright grey box with a round red-brown head and a gauge, two lamps, a knob, and an orange coil lead that ends in a probe."""
from radio_parts import *
W, D = 4.1, 2.9                                                               # half its width and depth
box_ = lambda w, d, z, r=.8: np.c_[rounded(2 * w, 2 * d, r, 4), np.full(20, z)]
with At((0, 0, 0)):
    loft([box_(W - .1, D - .1, .5), box_(W, D, .65), box_(W, D, 9.2), box_(W - .10, D - .10, 9.35)], 'case', True, True, 32)
    loft([box_(W + .10, D + .10, .0, .9), box_(W + .28, D + .28, .15, 1.0), box_(W + .28, D + .28, 1.0, 1.0), box_(W + .05, D + .05, 1.15, .85)], 'rubber', True, False, 32)
    # the head: a drum lying across, swelling out of the box
    sides = 30
    prof = [(3.7, -D - .2), (4.15, -D - .12), (4.42, -D + .2), (4.5, -D + .7), (4.5, D - .7), (4.42, D - .2), (4.1, D + .15), (3.6, D + .3), (.01, D + .36)]
    with At((0, 0, 12.4), np.stack([[1., 0, 0], [0, 0, 1.], [0, -1., 0]], 1)):
        lathe([(r, -y) for r, y in prof[::-1]], 'head', 34, 32, False, False)
        # the gauge
        f = D + .2
        lathe([(3.72, f - .1), (3.72, f + .30), (3.55, f + .48), (3.2, f + .50), (3.02, f + .36), (2.95, f - .25)], 'rim', 34, 32, False, False)
        lathe([(3.0, f - .22), (.01, f - .20)], 'gauge', 34, 60, False, False, weight=1.8)
        PARTS[-1]['own'] = (PARTS[-1]['v'] - FRAME[-1][0]) @ FRAME[-1][1]
        lathe([(3.02, f + .30), (2.2, f + .44), (1.1, f + .54), (.01, f + .57)], 'glass', 28, 80, False, False)
        with At((0, 0, f - .1), turned(z=-52)):
            block((0, 1.05, 0), (.06, 1.25, .025), 'red', .01, 0)
            block((0, -.45, 0), (.12, .35, .025), 'red', .01, 0)
            lathe([(.34, -.08), (.34, .1), (.22, .16), (.01, .17)], 'bakelite', 12, 35, False, False)
        for k in range(4):
            q = k * np.pi / 2 + .7
            screw((3.92 * math.cos(q), 3.92 * math.sin(q), D + .14), r=.2, high=.12)
    for x in (-1, 1):                                                         # a clamp holds the head on the box
        block((x * 3.95, 0, 9.5), (.42, 2.2, .55), 'steel', .12, 1)
        for y in (-1.4, 1.4):
            screw((x * 4.36, y, 9.5), (x, 0, 0), .26, .14)
    # what sits on the front of the box: lamps on a block, a plate, the round socket below
    with At((-1.75, -D, 7.2), upon((0, -1, 0))):
        slab([rounded(3.6, 2.5, .35, 3)], -.05, .75, 'dark', .12, bottom=False)
        for x, c in ((-.8, 'jewel_amber'), (.85, 'lamp_yellow')):
            with At((x, .1, .72)):
                lathe([(.68, 0), (.68, .25), (.56, .36), (.5, .36)], 'tin', 16, 30, False, False)
                lathe([(.52, .3), (.50, .55), (.36, .78), (.01, .88)], c, 14, 60, False, False)
    with At((-1.75, -D, 4.5), upon((0, -1, 0))):
        slab([rounded(4.0, 1.35, .15, 2)], -.02, .09, 'plate', .03, bottom=False, weight=1.9)
        for p in PARTS[-2:]:
            p['own'] = (p['v'] - FRAME[-1][0]) @ FRAME[-1][1]
    for k, x in enumerate((-3.0, -1.75, -.5)):                                # three switches
        with At((x, -D, 2.55), upon((0, -1, 0))):
            lathe([(.42, 0), (.42, .22), (.3, .28)], 'tin', 6, 20, False, True)
            s = (-1, 1, 1)[k]
            tube([(0, 0, .2), (0, .26 * s, .8), (0, .40 * s, 1.2)], [.12, .13, .19], 'tin', 7)
    jack = np.array([2.2, -D, 3.2])
    with At(jack, upon((0, -1, 0))):
        lathe([(1.35, 0), (1.35, .22), (1.2, .32), (1.02, .34), (1.02, 1.0), (.95, 1.1), (.8, 1.1)], 'steel', 22, 32, False, False)
        lathe([(.95, .9), (1.12, 1.0), (1.12, 1.9), (1.02, 2.05), (.62, 2.15), (.56, 2.9), (.45, 3.0)], 'bakelite', 20, 32, False, False)
        for k in range(12):
            q = k * np.pi / 6
            block((1.11 * math.cos(q), 1.11 * math.sin(q), 1.45), (.07, .08, .38), 'bakelite', .04, 0, turned(z=math.degrees(q)))
    with At((2.3, -D, 7.2), upon((0, -1, 0))):                                # a small loudspeaker grille
        lathe([(1.25, 0), (1.25, .14), (1.12, .2), (.01, .2)], 'grille', 22, 32, False, False, weight=1.3)
        PARTS[-1]['own'] = (PARTS[-1]['v'] - FRAME[-1][0]) @ FRAME[-1][1]
    # the knob at the right side of the head, a carrying loop on top, a hatch behind
    with At((-4.35, 0, 12.6), upon((-1, 0, 0))):
        lathe([(1.35, -.3), (1.35, .3), (1.2, .4)], 'tin', 22, 32, False, True)
        lathe([(1.05, .35), (1.05, .7), (.92, .8), (.9, 2.1), (.78, 2.25), (.01, 2.27)], 'bakelite', 22, 32, False, False)
        for k in range(14):
            q = k * 2 * np.pi / 14
            block((.90 * math.cos(q), .90 * math.sin(q), 1.45), (.07, .07, .58), 'bakelite', .04, 0, turned(z=math.degrees(q)))
        block((0, .5, 2.28), (.06, .32, .03), 'ivory', .015, 0)
    wire([(-4.9, -.9, 11.6), (-6.0, -1.5, 11.0), (-6.2, -1.9, 9.0), (-5.2, -1.7, 7.9), (-4.1, -1.6, 7.7)], 'cord', .17, 6)
    with At((-4.1, -1.6, 7.7), upon((-1, 0, 0))):
        lathe([(.42, 0), (.42, .2), (.3, .28), (.3, .7), (.2, .75)], 'bakelite', 12, 32, False, False)
    with At((0, D + .34, 12.4), upon((0, 1, 0))):                             # the cap that closes the head behind
        lathe([(3.3, -.05), (3.3, .12), (3.18, .2), (2.2, .2), (2.1, .1), (1.0, .1), (.9, .2), (.01, .2)], 'head', 30, 32, False, False)
        for k in range(6):
            q = k * np.pi / 3
            screw((2.75 * math.cos(q), 2.75 * math.sin(q), .19), r=.22, high=.12)
            block((1.55 * math.cos(q + .5), 1.55 * math.sin(q + .5), .1), (.42, .11, .04), 'hole', .03, 0, turned(z=math.degrees(q + .5)))
    arch = curve([(0, -1.9, 16.7), (0, -1.95, 17.8), (0, -1.1, 18.7), (0, 1.1, 18.7), (0, 1.95, 17.8), (0, 1.9, 16.7)], .6)
    tube(arch, .30, 'rubber', 9)
    for y in (-1.9, 1.9):
        with At((0, y, 16.7)):
            lathe([(.62, -.2), (.62, .35), (.45, .5)], 'steel', 12, 32, False, True)
    with At((0, D, 5.0), upon((0, 1, 0))):
        slab([rounded(6.4, 6.0, .4, 3)], -.02, .16, 'case', .05, bottom=False)
        for x in (-2.8, 2.8):
            for y in (-2.6, 2.6):
                screw((x, y, .16), r=.26, high=.14)
        for y in (-1.2, -.4, .4, 1.2):
            block((0, y, .16), (1.7, .13, .05), 'hole', .04, 0)
    for z in (4.0, 7.0):                                                      # ribs on both sides
        for x in (-1, 1):
            block((x * W, 0, z), (.14, 1.9, .16), 'case', .08, 1)
# ----- the lead: straight out, coiled like a spring on the ground, then the probe
start = jack + (0, -2.9, 0)
lead = curve([start, start + (.1, -1.2, -.5), start + (.7, -2.4, -2.0), (4.6, -9.3, .45), (4.95, -9.36, .5)], .6)
tube(lead, .27, 'cord', 7)
axis = curve([(4.6, -9.3, .45), (7.4, -9.6, 1.0), (10.6, -7.6, 1.05), (12.2, -3.6, 1.05), (11.6, .6, 1.0), (10.3, 3.0, .7)], .2)
t = np.linspace(0, 1, 15 * 11 + 1)
s = np.linspace(0, 1, len(axis))
mid = np.stack([np.interp(t, s, axis[:, k]) for k in range(3)], 1)
w_, a_, b_ = frames(mid, up=(0, 0, 1))
big = np.minimum(1, np.minimum(t, 1 - t) * 9) * .74
q = t * 15 * 2 * np.pi
coil = mid + a_ * (big * -np.cos(q))[:, None] + b_ * (big * np.sin(q))[:, None]
coil[:, 2] = np.maximum(coil[:, 2], .27)
tube(coil, .25, 'cord', 6)
foot = np.array([8.6, 5.6, .72])
tube(curve([coil[-1] + (.25, -.35, .02), coil[-1], (9.7, 4.3, .5), foot + (.5, -.5, .1)], .5), .27, 'cord', 7)
way = np.array([-.72, .60, -.02])
way = way / np.linalg.norm(way)
with At(foot + (.4, -.4, 0), upon(way)):
    lathe([(.36, 0), (.5, .15), (.55, 1.0), (.72, 1.3), (.72, 1.6), (.62, 1.7), (.62, 2.1), (.72, 2.2), (.72, 2.5), (.62, 2.6), (.62, 3.0), (.72, 3.1), (.72, 5.6), (.6, 5.8), (.42, 5.95), (.42, 6.3), (.30, 6.4)], 'bakelite', 16, 30, True, False)
    lathe([(.30, 6.3), (.30, 7.2), (.22, 7.35), (.20, 9.4), (.12, 9.7), (.10, 11.2), (.02, 11.4)], 'steel', 12, 30, False, False)
    block((.68, 0, 4.2), (.10, .16, .5), 'red', .05, 1)

CLEAR.update(lamp_yellow=((1., .86, .22), .95, .1, 0., 1.5), glass=((.90, .95, .92), .10, .04, 0., 0.))
gauge = Label(os.path.join(WORK, 'pick_dial.npy'))
plate = Label(os.path.join(WORK, 'pick_plate.npy'))


def gauge_paint(d):
    d.c[:] = rgb('d8d2bb')
    x, y = d.q[:, 0] / 3.0, d.q[:, 1] / 3.0
    r, a = np.hypot(x, y), np.degrees(np.arctan2(x, y)) % 360
    d.lay(rgb('b0301c'), ramp(np.abs(r - .67), .06, .05) * (a > 240) * (a < 320) * .85)
    d.lay(rgb('38693c'), ramp(np.abs(r - .67), .06, .05) * (a < 80) * .8)
    d.lay(rgb('1d1916'), gauge.at(x / 1.94 + .5, y / 1.94 + .5) * .94)
    d.lay(rgb('6a4a26'), np.clip(ramp(d.fuzz(1.2, 121, 4) + r * .7, .9, 1.7), 0, 1) * .6)
    d.r[:] = .6


def plate_paint(d):
    metal(rgb('b8ad90'), .34, .5, 123, .6)(d)
    m = plate.at(d.q[:, 0] / 4.0 + .5, d.q[:, 1] / 1.35 + .5) * ramp(np.abs(d.n[:, 1]), .6, .9)
    d.lay(rgb('1d1a18'), m, .6, .1)
    d.h -= m * .005


def grille(d):
    metal(rgb('6b6964'), .45, .6, 125, .8)(d)
    x, y = d.q[:, 0], d.q[:, 1]
    hole = ramp(np.abs((y / .32) % 1 - .5), .30, .22) * (np.hypot(x, y) < 1.0)
    d.lay(rgb('080808'), hole, .95, 0)
    d.h -= hole * .04


STUFF = dict(RADIO, case=painted(rgb('6c706c'), rgb('a5a19a'), seed=127, chips=.66, gloss=.42, grime=.8), head=painted(rgb('6b2f22'), rgb('a5a19a'), seed=129, chips=.62, gloss=.38, grime=.8),
             rim=metal(rgb('9a968d'), .32, .6, 131), gauge=gauge_paint, plate=plate_paint, grille=grille, red=plastic(rgb('a02416'), .4, 133, .2), dark=painted(rgb('2b2c2e'), rgb('a5a19a'), seed=135, chips=.55),
             hole=metal(rgb('0b0b0b'), .9, .1, 3, .1), cord=plastic(rgb('c4541a'), .45, 137, .8))
finish('electronic_lockpick', STUFF, 1024, sight=(5., .7, .3))
V = (900, 720)
photograph('electronic_lockpick', {'d': ((-10, -40, 22), (2, 0, 8), 36, V), 'a': ((-26, -46, 30), (2, 0, 8), 34, V), 'b': ((26, -34, 22), (3, 0, 7), 38, V), 'c': ((22, 40, 28), (3, 1, 8), 36, V), 'n': ((-8, -26, 16), (0, -3, 9), 40, V)})
