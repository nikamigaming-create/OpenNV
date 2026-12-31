"""The digger's control module: a closed grey box with two cans, two valves, a cement block, and an ochre cable with a three-bladed plug."""
from radio_parts import *

W, D, H = 11.5, 9.0, 3.2
box_ = lambda g, z, r=.7: np.c_[rounded(2 * (W + g), 2 * (D + g), r + max(g, 0), 4), np.full(20, z)]
slab([rounded(2 * W + 2.6, 2 * D + 1.6, .9, 4)], .55, .75, 'case', .05)
loft([box_(0, .7), box_(0, H - .35), box_(-.12, H - .1), box_(-.36, H)], 'case', False, False, 32)
lid([rounded(2 * W - .72, 2 * D - .72, .7, 4)], H, 'case', weight=1.2)
for x in (-1, 1):
    for y in (-1, 1):
        with At((x * (W + .1), y * (D - .6), 0)):
            lathe([(.8, 0), (.95, .1), (.9, .58)], 'rubber', 14, 35, True, False)
        screw((x * (W + .72), y * (D - 1.2), .75), r=.36, high=.2)
        screw((x * (W - .75), y * (D - .75), H), r=.30, high=.16)
slab([rounded(2 * W - 2.6, 2 * D - .8, .4, 3)], H - .02, H + .16, 'case', .05, bottom=False, weight=1.2)       # the cover plate
T = H + .16
for k in range(8):                                                            # louvres on the front, ribs on the left
    x = -8.4 + k * 1.5
    loft([[(x - .52, -D - .01, z), (x + .52, -D - .01, z), (x + .44, -D - o, z), (x - .44, -D - o, z)] for z, o in ((1.05, .30), (1.12, .34), (2.35, .02))], 'case', True, False, 30)
    block((x, -D - .02, 1.02), (.42, .03, .05), 'hole', .01, 0)
for y in np.linspace(-3.6, 3.6, 7):
    block((-W - .10, y, 1.95), (.22, .16, .95), 'case', .08, 1)
for y in np.linspace(-6, 6, 5):
    with At((W, y, 1.9), upon((1, 0, 0))):
        lathe([(.22, 0), (.18, .09), (.01, .13)], 'steel', 9, 60, False, False)

with At((0, 0, T)):
    for (x, y), r, h, body in (((-7.4, 4.9), 2.15, 7.6, 'can_black'), ((-2.5, 5.2), 2.15, 6.9, 'can_black')):
        with At((x, y, 0), turned(z=25)):
            can(r, h, body=body, sides=26)
            strap(np.c_[round_(20) * (r + .06), np.full(20, 2.4)], .7, .08, 'tin', np.c_[round_(20), np.zeros(20)], True)
            block((0, -r - .25, 2.4), (.28, .22, .34), 'tin', .05, 1)
            screw((.28, -r - .28, 2.4), (1, 0, 0), .18, .12)
    with At((3.2, 5.6, 0), turned(z=10)):                                     # an amber one, and one whose bare coil is alight
        valve(1.55, 7.6, glow='heater', glass='valve_glass_amber', getter=.35, base='bakelite_red', sides=18)
    with At((7.7, 5.2, 0), turned(z=65)):
        valve(1.75, 7.0, glow='heater_bright', getter=0, sides=20, inside='coil')
        for z in (2.3, 5.4):
            tube(np.c_[round_(16) * 1.95, np.full(16, z)], .08, 'tin', 5, True)
        for k in range(4):
            q = k * np.pi / 2 + .5
            tube([(1.95 * math.cos(q), 1.95 * math.sin(q), .1), (1.95 * math.cos(q), 1.95 * math.sin(q), 5.5), (1.2 * math.cos(q), 1.2 * math.sin(q), 7.1), (0, 0, 7.55)], .08, 'tin', 5)
    with At((3.7, 1.0, 0), turned(z=40)):
        valve(.95, 4.4, getter=.45, sides=14)
    # the cement block with its strap
    block((-.4, .4, 1.0), (1.9, 1.05, .98), 'cement', .16, 2)
    strap(np.array([(-.4, -1.05, .06), (-.4, -.72, .08), (-.4, -.70, 2.02), (-.4, 1.5, 2.02), (-.4, 1.52, .08), (-.4, 1.85, .06)]), .8, .08, 'tin', np.array([(0, 0, 1), (0, -.7, 1), (0, -.7, 1), (0, .7, 1), (0, .7, 1), (0, 0, 1)]))
    for y in (-1.0, 1.8):
        screw((-.4, y - .0, .10), r=.2, high=.12)
    for s in (-1, 1):
        tube([(-.4 + s * 1.85, .4, 1.0), (-.4 + s * 2.25, .4, 1.0), (-.4 + s * 2.3, .4, 0)], .09, 'tin', 5, end=False)
    transformer((-7.3, -1.2), (3.8, 3.0, 3.0), 0)
    trimmer((-2.9, -5.6), 1.05, -35)
    trimmer((.6, -5.6), 1.05, 60)
    lamp((-5.0, -5.6, 0), 'jewel_red', .42)
    lamp((2.8, -5.6, 0), 'jewel_amber', .42)
    lamp((4.3, -5.6, 0), 'jewel_green', .42)
    relay((3.6, -2.4), 0)
    for k in range(3):                                                        # valve-shaped fuses in clips
        with At((-3.4 + 0, -3.2 + k * .85, .42), upon((1, 0, 0))):
            lathe([(.27, 0), (.27, .5)], 'brass', 10, 40, True, True)
            lathe([(.27, 2.0), (.27, 2.5)], 'brass', 10, 40, True, True)
            lathe([(.24, .5), (.24, 2.0)], 'ceramic', 10, 40, False, False)
        for x in (-3.15, -1.15):
            block((x, -3.2 + k * .85, .18), (.16, .3, .18), 'tin', .03, 0)
    block((-2.15, -2.35, .05), (1.7, 1.35, .06), 'fibre', .03, 1)
    # a strip of terminals down the right side
    block((8.3, -2.6, .55), (1.0, 4.4, .55), 'bakelite', .12, 1)
    for k in range(6):
        y = -6.3 + k * 1.48
        block((8.3, y, 1.12), (.62, .42, .05), 'brass', .03, 1)
        screw((8.3, y, 1.16), r=.33, high=.18, material='brass_screw')
        block((8.3, y + .74, 1.22), (.95, .08, .22), 'bakelite', .04, 0)
        a = np.array([7.7, y, 1.2])
        wire([a + (.2, 0, 0), a + (-.5, 0, .2), a + (-1.0, (.2, -.1)[k % 2], -.3), a + (-1.25, (.3, -.2)[k % 2], -1.2)], ('wire_red', 'wire_yellow', 'wire_black', 'wire_green')[k % 4], .12)
    for k, (a, b) in enumerate((((-4.9, 1.9), (-2.9, 1.9)), ((-5.0, -7.3), (-3.2, -7.3)), ((1.3, -.9), (1.3, 1.2)))):
        resistor(a, b, .26, .36, 1.3)
    disc((1.9, 2.6), .6, 30, 'ceramic_blue')
    disc((5.6, .6), .5, 100)
    wire([(-9.0, -1.2, 1.8), (-9.9, -1.0, 1.0), (-9.8, 1.4, .3), (-9.5, 2.3, .15)], 'wire_red', .13)
    wire([(-5.4, -.6, 1.9), (-4.6, .2, 1.9), (-3.4, 1.2, .7), (-3.0, 1.9, .15)], 'wire_yellow', .13)
    wire([(4.6, -2.0, .4), (5.2, -.8, .9), (4.6, 2.4, .5), (3.6, 3.4, .3)], 'wire_black', .13)
    # the badge lies in front on the right of the cover
    with At((4.3, -7.75, 0)):
        slab([rounded(4.4, 1.9, .2, 3)], -.01, .10, 'badge', .03, bottom=False, weight=1.9)
        for p in PARTS[-2:]:
            p['own'] = p['v'] @ FRAME[-1][1] - FRAME[-1][0] @ FRAME[-1][1]

# ----- the cable: out at the left, round in a loop, to a plug before the box; another loop on the right
for at, way in (((-W, 5.6, 1.9), (-1, 0, 0)), ((W, 6.6, 1.9), (1, 0, 0)), ((W, -6.8, 1.9), (1, 0, 0))):
    with At(at, upon(way)):
        lathe([(1.0, 0), (1.0, .35), (.82, .45)], 'tin', 6, 20, False, True)
        lathe([(.76, .4), (.76, .7), (.62, .8), (.56, 1.9), (.48, 2.0)], 'rubber', 14, 32, False, False)
tube(curve([(-W - 1.7, 5.6, 1.9), (-W - 4.2, 5.4, 1.3), (-W - 6.6, 3.0, .5), (-W - 6.9, -1.8, .46), (-W - 5.0, -6.4, .46), (-W - 1.4, -9.6, .46), (-W + 3.2, -12.3, .5), (-W + 6.2, -13.4, 1.0)], .8), .44, 'cable_ochre', 9)
tube(curve([(W + 1.7, 6.6, 1.9), (W + 3.8, 6.0, 1.3), (W + 5.2, 2.6, .5), (W + 5.4, -1.8, .46), (W + 4.2, -5.6, 1.0), (W + 1.7, -6.8, 1.9)], .8), .44, 'cable_ochre', 9)
way = np.array([1., -.30, 0])
with At((-W + 5.6, -13.25, 1.22), upon(way) @ turned(z=20)):
    lathe([(.52, 0), (.66, .2), (.74, 1.5), (1.05, 2.2), (1.20, 2.6), (1.20, 4.0), (1.1, 4.14), (.01, 4.14)], 'bakelite', 20, 32, True, False)
    for k in range(10):
        q = k * 2 * np.pi / 10
        block((1.19 * math.cos(q), 1.19 * math.sin(q), 3.3), (.09, .12, .55), 'bakelite', .05, 0, turned(z=math.degrees(q)))
    for x, y, a in ((-.45, .25, 90), (.45, .25, 90), (0, -.48, 0)):
        block((x, y, 5.0), (.34, .08, .95), 'brass', .05, 1, turned(z=a))

badge = Label(os.path.join(WORK, 'dig_badge.npy'))


def badge_paint(d):
    metal(rgb('b9b1a0'), .34, .5, 90, .6)(d)
    m = badge.at(d.q[:, 0] / 4.4 + .5, d.q[:, 1] / 1.9 + .5) * ramp(d.n[:, 2], .6, .9)
    d.lay(rgb('7e2416'), m * ramp(d.fuzz(.5, 93, 3), 1.2, .5), .6, .1)
    d.h -= m * .006


def cement(d):
    plastic(rgb('cfcbbd'), .85, 95, .8, 1.)(d)
    d.h -= ramp(d.noise(.22, 96), .55, .8) * .02
    d.lay(rgb('8a7a62'), ramp(d.fuzz(1.4, 97, 4), .2, 1.) * .5)
    x, y = d.q[:, 0], d.q[:, 1]


STUFF = dict(RADIO, case=painted(rgb('6f7475'), rgb('a19d95'), seed=101, chips=.62, gloss=.42, grime=.85, texture=.0012), badge=badge_paint, cement=cement, hole=metal(rgb('0b0b0b'), .9, .1, 3, .1), brass_screw=screw_head(rgb('b0893f')))
finish('excavator_chip', STUFF, 2048, sight=(6., .7, .25))
V = (900, 720)
photograph('excavator_chip', {'a': ((-24, -52, 42), (0, -1, 3.5), 34, V), 'b': ((24, -34, 22), (2, -2, 3.5), 40, V), 'c': ((-34, 28, 28), (-1, 1, 4), 36, V), 'n': ((-6, -26, 20), (0, -4, 4), 40, V)})
