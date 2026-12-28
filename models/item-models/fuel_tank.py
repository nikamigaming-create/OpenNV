"""Fuel for a flame thrower: a bright steel bottle and a smaller red one below it in a red cradle, joined at a valve with a black wheel and a red lever."""
from item_kit import *
from stuffs import *
BREAK[0] = 28.
X = np.array([1., 0, 0])
lying = lambda y, z: At((0, y, z), np.stack([(0, 1., 0), (0, 0, 1.), (1., 0, 0)], 1))      # local z runs along the bottle
# ----- the steel bottle: narrow at its foot, swelling to a round shoulder
R = 8.6
prof = [(5.0, -25.6), (5.9, -25.3), (6.15, -24.6), (6.3, -22.0), (6.9, -14), (7.7, -4), (8.35, 5), (8.6, 11), (8.45, 14.5), (7.75, 17.6), (6.4, 20.2), (4.6, 22.0), (3.0, 22.9), (2.5, 23.2)]
fine_ = curve([(r, z, 0) for r, z in prof], 2.4)[:, :2]
with lying(-1.2, 13.4), At((0, 0, 0), turned(x=0)):
    lathe([(3.6, -24.6), (4.4, -25.4)] + [tuple(q) for q in fine_], 'steel', 40, 50, True, False)
    for z, r in ((-14.0, 6.98), (4.6, 8.42)):                                 # welds round it
        a = np.linspace(0, 2 * np.pi, 73)[:-1]
        tube(np.c_[np.cos(a) * r, np.sin(a) * r, z + .05 * np.sin(a * 40)], .22 + .05 * np.sin(a * 31), 'weld', 5, True)
    lathe([(2.9, 22.6), (2.9, 23.5), (2.6, 23.8), (2.1, 23.8), (2.1, 24.6)], 'brass', 6, 20, False, True)
# ----- the red one
with lying(2.6, 5.4):
    lathe([(3.2, -22.6), (4.4, -22.2), (5.0, -21.0), (5.1, -19), (5.1, 12), (4.9, 14.6), (4.1, 16.8), (2.8, 18.0), (1.7, 18.4), (1.7, 19.4), (1.5, 19.6)], 'red', 30, 45, True, True)
    a = np.linspace(0, 2 * np.pi, 49)[:-1]
    tube(np.c_[np.cos(a) * 5.1, np.sin(a) * 5.1, np.full(48, -3.)], .18, 'red', 5, True)
    lathe([(2.0, 19.0), (2.0, 20.2), (1.7, 20.4)], 'brass', 6, 20, False, True)
# ----- the cradle: two runners, cross pieces, bands with a bolt
for y in (-7.6, 8.0):
    tube(curve([(-29.4, y, 4.4), (-28.8, y, 2.5), (-27.2, y, 1.15), (-24.6, y, .75), (18, y, .75), (20.8, y, 1.15), (22.6, y, 2.5), (23.2, y, 4.4)], 2.0), .75, 'red', 9)
for x in (-24.4, -9.5, 6.0, 17.6):
    tube([(x, -7.6, .85), (x, 8.0, .85)], .62, 'red', 8)
for x, r, dz in ((-18.0, 6.62, .0), (8.2, 8.55, .0)):                         # each band goes round the bottle and down to the runners
    a = np.radians(np.linspace(-18, 198, 25))
    top = [(x, -1.2 + math.cos(q) * (r + .16), 13.4 + math.sin(q) * (r + .16)) for q in a]
    line = [(x, 8.3, 1.4), (x, 8.3, 4.0), (x, 8.25, 6.4), (x, 7.7, 8.6)] + top + [(x, -7.9, 5.0), (x, -7.9, 1.4)]
    line = np.array(line)
    mid = np.array([x, -1.2, 11.])
    n = line - mid
    strap(line, 2.4, .26, 'red', n)
    for y in (-8.1, 8.3):
        nut((x, y + np.sign(y) * .1, 2.6), (0, np.sign(y), 0), .62, .42, 'bolt')
    with At((x, -1.2 - .0, 13.4 + r + .30)):                                  # where its ends are drawn together
        for s in (-1, 1):
            block((0, s * .75, .75), (1.0, .16, .85), 'red', .08, 1)
        tube([(0, -1.7, .9), (0, 1.7, .9)], .26, 'bolt', 8)
        nut((0, -1.0, .9), (0, -1, 0), .55, .4, 'bolt')
        nut((0, 1.0, .9), (0, 1, 0), .55, .4, 'bolt')
# a cup that holds the bottle's foot, red as the cradle
with lying(-1.2, 13.4):
    lathe([(4.4, -26.6), (6.2, -26.5), (6.9, -26.0), (7.05, -25.0), (7.05, -20.4), (6.85, -20.1), (6.4, -20.1), (6.4, -22)], 'red', 36, 40, True, False)
tube([(-26.0, -1.2, 7.2), (-26.2, -1.2, 3.6), (-24.6, -1.2, 1.0)], .8, 'red', 9)
# ----- the valve: a block between the two, a pipe down to the red one, wheel, lever, gauge, outlet
V = np.array([25.0, -1.2, 13.4])
block(V + (.8, 0, 0), (2.2, 2.0, 2.0), 'brass', .5, 2)
with At(V + (.8, 0, 2.0)):
    lathe([(1.25, -.1), (1.25, 1.2), (.95, 1.4), (.6, 1.4), (.6, 2.6)], 'brass', 14, 32, False, True)
    a = np.arange(48) * 2 * np.pi / 48                                        # the wheel, scalloped for the hand
    for z, k in ((2.4, 0),):
        rr = 2.75 + .22 * np.cos(a * 8)
        loft([np.c_[np.cos(a) * rr * f, np.sin(a) * rr * f, np.full(48, z + h)] for f, h in ((.80, 0), (.97, .12), (1.0, .42), (.97, .78), (.80, .92), (.62, .74), (.40, .70))], 'black', True, True, 40)
    nut((0, 0, 3.1), r=.5, high=.36, material='bolt')
with At(V + (.8, -2.0, 0), upon((0, -1, 0))):                                 # the outlet with its cap on a chain
    lathe([(1.2, 0), (1.2, .5), (.95, .6), (.95, 1.0), (1.25, 1.05), (1.35, 1.2), (1.35, 2.5), (1.2, 2.7), (.01, 2.75)], 'brass', 16, 32, False, False)
    for k in range(10):
        q = k * 2 * np.pi / 10
        block((1.34 * math.cos(q), 1.34 * math.sin(q), 1.85), (.08, .13, .5), 'brass', .05, 0, turned(z=math.degrees(q)))
with At(V + (-1.2, -.6, 2.0), upon((-.4, -.55, 1))):                          # a small gauge
    lathe([(.5, -.4), (.5, 1.0), (1.55, 1.3), (1.65, 1.5), (1.65, 2.2), (1.5, 2.35), (1.38, 2.3), (1.36, 2.1)], 'chrome', 20, 32, False, False)
    lathe([(1.38, 2.12), (.01, 2.14)], 'dial', 20, 50, False, False, weight=1.5)
    PARTS[-1]['own'] = (PARTS[-1]['v'] - FRAME[-1][0]) @ FRAME[-1][1]
tube(curve([V + (.8, 1.8, -.4), V + (1.2, 3.6, -1.2), V + (.8, 4.4, -4.6), V + (-1.8, 3.8, -7.9), (20.0, 2.6, 5.4)], .9), .55, 'brass', 9)
# the lever: two red cheeks and a grip that stands up from the block
for y in (-1.9, 1.9):
    slab_ = np.array([(-1.0, -1.2), (1.1, -1.3), (2.6, 2.6), (2.7, 6.2), (1.5, 6.3), (1.0, 3.2), (-1.0, 1.0)])
    with At(V + (3.0, y, 0), np.stack([(1., 0, 0), (0, 0, 1.), (0, -1., 0)], 1)):
        slab([slab_], -.17, .17, 'red', .06)
        with At((0, -.2, .17 if y < 0 else -.17), np.eye(3) if y < 0 else turned(x=180)):
            lathe([(.55, 0), (.55, .28), (.4, .4), (.01, .42)], 'bolt', 6, 25, False, False)
tube([V + (5.0, -2.3, 5.6), V + (5.0, 2.3, 5.6)], .95, 'red', 12)
tube([V + (4.0, -1.9, 2.0), V + (4.0, 1.9, 2.0)], .38, 'bolt', 8)
tube([V + (2.8, 0, 0), V + (4.4, 0, .6)], .5, 'chrome', 9)

words = Label(os.path.join(WORK, 'tank_stencil.npy'))


def steel(d):
    metal(rgb('b9b7b0'), .30, .8, 601, .7, 1.25, .001, rgb('6a3a22'), .20)(d)
    n = d.n
    # stencilled on the side that looks to the front and up
    y, z = d.p[:, 1] - (-1.2 - SHIFT[1]), d.p[:, 2] - 13.4 + SHIFT[2]
    a = np.arctan2(-y, z)
    r = np.hypot(y, z)
    m = words.at((d.p[:, 0] + SHIFT[0] + 4.8) / 16.0 + .5, (a - .95) * -7.8 / 11.2 + .5) * (np.abs(a - .95) < .70) * (np.abs(d.p[:, 0] + SHIFT[0] + 4.8) < 7.9)
    keeps = ramp(d.fuzz(1.4, 603, 4) + .4 * d.fuzz(6, 605, 3), 1.25, .55)
    d.lay(rgb('2a2523'), m * keeps * .85, .6, .1)
    dent = d.noise(6., 607)
    d.h += dent * .10
    streak = ramp(d.fuzz(1.2, 609, 4, (1, 5, 5)), .4, 1.1)
    d.lay(rgb('6f6a62'), streak * .4, .5)
    d.lay(rgb('5a3a26'), ramp(np.abs(d.p[:, 0] + SHIFT[0] + 19.8), 1.0, .1) * .6, .7, .4)


def dial(d):
    d.c[:] = rgb('d8d0b8')
    x, y = d.q[:, 0], d.q[:, 1]
    r, a = np.hypot(x, y), np.degrees(np.arctan2(x, y))
    tick = ramp(np.abs((a + 13.5) % 27 - 13.5), 4, 2) * (r > .9) * (r < 1.22) * (np.abs(a) < 140)
    needle = ramp(np.abs(x * math.cos(.7) - y * math.sin(.7)), .10, .05) * (x * math.sin(.7) + y * math.cos(.7) > -.3) * (r < 1.05)
    d.lay(rgb('1c1916'), np.maximum(tick, needle) * .92)
    d.lay(rgb('a02a18'), ramp(np.abs(r - 1.05), .10, .06) * (a > 70) * (a < 140) * .85)
    d.lay(rgb('5a4026'), ramp(r + d.fuzz(.8, 611, 3) * .3, .9, 1.7) * .6)


STUFF = dict(steel=steel, weld=metal(rgb('8a857c'), .45, .8, 621, .9, 1.5), red=painted(rgb('7d2217'), rgb('9c978e'), seed=623, chips=.76, gloss=.38, grime=.85, texture=.0014), brass=metal(rgb('97703a'), .36, .7, 625, .9, 1.4), black=plastic(rgb('1c1b1c'), .4, 627, .6),
             bolt=metal(rgb('87837b'), .4, .7, 629, .9), chrome=metal(rgb('aeaba4'), .28, .6, 631), dial=dial)
every = np.concatenate([p['v'] for p in PARTS])
SHIFT = np.array([*(every.min(0) + every.max(0))[:2] / 2, every[:, 2].min()])
finish('fuel_tank', STUFF, 1024, sight=(8., 1.2, .5))
P = (900, 720)
photograph('fuel_tank', {'a': ((-34, -100, 70), (0, 0, 10), 32, P), 'b': ((62, -50, 40), (10, 0, 11), 38, P), 'c': ((-40, 90, 50), (0, 0, 10), 36, P), 'n': ((-14, -52, 36), (-6, 0, 13), 42, P)})
