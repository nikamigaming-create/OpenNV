"""The water chip: a card in a steel frame, its valves and condensers, gold contacts at the front edge and two leads."""
from radio_parts import *
from chip_plan import *

W, D = WIDE / 2, DEEP / 2                                                     # half the card
Z = 1.75                                                                      # the card's upper side

# ----- the frame: a rolled channel round the card, on four feet
outer, inner = rounded(2 * W + 2.2, 2 * D + 2.2, 1.0, 4), rounded(2 * W - .5, 2 * D - .5, .5, 4)
slab([outer, inner], .45, .75, 'frame', .06)
front = [(-W - 1.1, -D - 1.1), (-W - 1.1, -D + .2)]
walls = rounded(2 * W + 2.2, 2 * D + 2.2, 1.0, 4)
rim = rounded(2 * W + 1.6, 2 * D + 1.6, .8, 4)
n = len(walls)
# The wall stands on the plate, and is cut away in front where the contacts come out.
ring = [(walls, .6), (walls, 2.35), (walls * .998, 2.52), (rim, 2.55), (rim * .998, 2.35), (rim, .7)]
low_front = lambda q, z: 1.32 if (q[1] < -D and abs(q[0]) < 8.4 and z > 1.3) else z
dense = lambda loop: np.concatenate([loop[i] + (loop[(i + 1) % len(loop)] - loop[i]) * np.linspace(0, 1, 1 + (14 if np.linalg.norm(loop[(i + 1) % len(loop)] - loop[i]) > 8 else 1))[:-1, None] for i in range(len(loop))])


def along_front(loop):
    """Adds the four corners of the cut to the front side."""
    out = []
    for a, b in zip(loop, np.roll(loop, -1, 0)):
        out.append(a)
        if a[1] < -D and b[1] < -D and abs(a[0] - b[0]) > 8:
            s = np.sign(b[0] - a[0])
            for x in (-8.7, -8.3, 8.3, 8.7):
                out.append((x * s, a[1]))
    return np.array(out)


rows = []
for loop, z in ring:
    q = along_front(loop)
    h = np.full(len(q), z)
    if z > 1.3:
        cut = (q[:, 1] < -D) & (np.abs(q[:, 0]) < 8.5)
        h[cut] = 1.30 - (2.55 - z) * .1
    rows.append(np.c_[q, h])
loft(rows, 'frame', False, False, 30)
for x in (-1, 1):
    for y in (-1, 1):
        with At((x * (W - .1), y * (D - .1), 0)):
            lathe([(.75, 0), (.85, .12), (.85, .5)], 'rubber', 16, 35, True, False)
        with At((x * (W + .25), y * (D + .25), 0)):
            slab([np.array([(-1.6 * x, .0), (-1.6 * x, -.55 * y), (-.0, -1.6 * y), (.75 * x, -1.6 * y), (.75 * x, .75 * y), (-1.6 * x, .75 * y)])], 2.52, 2.68, 'steel', .04, bottom=False)
            screw((-.55 * x, .05 * y, 2.68), r=.40, high=.2)
for x in (-W - 1.1, W + 1.1):                                                 # rivets and slots along the sides
    for y in (-6, -2, 2, 6):
        with At((x, y, 1.5), upon((np.sign(x), 0, 0))):
            lathe([(.24, 0), (.2, .1), (.01, .15)], 'steel', 10, 60, False, False)
for x in (-8, -4, 0, 4, 8):
    with At((x, D + 1.1, 1.5), upon((0, 1, 0))):
        lathe([(.24, 0), (.2, .1), (.01, .15)], 'steel', 10, 60, False, False)

# ----- the card and its contacts
slab([rounded(2 * W + .8, 2 * D + .8, .4, 2)], Z - .16, Z, 'card', .02, weight=1.15)
for x0 in FINGERS:
    slab([np.array([(x0, -D - 2.5), (x0 + 4.8, -D - 2.5), (x0 + 4.8, -D), (x0, -D)])], Z - .16, Z, 'card', .02, weight=1.15)
    for i in range(9):
        x = x0 + .25 + i * .52
        contact(x + .12, -D - 1.15, 1.25, .17, Z + .002)
        contact(x + .12, -D - 1.15, 1.25, .17, Z - .162, -1)

with At((0, 0, Z)):
    with At((*VALVES['big'], 0), turned(z=40)):
        valve(2.3, 11.4, cap=True, getter=.42, sides=22)
        lathe([(2.35, 8.55), (2.40, 8.65), (2.40, 9.7), (2.28, 9.8)], 'can_black', 24, 35, False, False)
    with At((*VALVES['back'], 0), turned(z=80)):
        valve(1.5, 8.6, getter=.5, sides=18)
    with At((*VALVES['left'], 0), turned(z=140)):
        valve(1.45, 6.8, getter=.42, sides=18)
        lathe([(1.62, 0), (1.68, .1), (1.68, 2.5), (1.60, 2.6), (1.52, 2.6)], 'tin', 20, 35, False, False)       # a screening can cut short
    with At((*VALVES['right'], 0), turned(z=20)):
        valve(1.45, 7.4, getter=.38, base='bakelite_red', sides=18)
    with At((*CAN, 0)):
        can(2.5, 8.8)
        strap(np.c_[round_(24) * 2.57, np.full(24, 3.0)], .8, .09, 'tin', np.c_[round_(24), np.zeros(24)], True)
        with At((0, -2.65, 3.0)):
            block((0, -.25, 0), (.12, .4, .4), 'tin', .04, 1)
            block((.34, -.25, 0), (.12, .4, .4), 'tin', .04, 1)
            nut((.46, -.32, 0), (1, 0, 0), .26, .2, 'tin')
    toroid(COIL)
    transformer(IRON, (3.4, 2.7, 2.7), 90)
    relay(RELAY, 0)
    trimmer(KNOB, .95, 40)
    for n, (a, b) in enumerate(RESISTORS):
        long = float(np.linalg.norm(np.subtract(b, a)))
        resistor(a, b, .27 if long > 2.3 else .2, .36, min(1.35, long * .62), sides=8)
    for n, (at, turn) in enumerate(DISCS):
        disc(at, .55, turn, 'ceramic' if n % 2 else 'ceramic_blue')
    for at, turn in MICAS:
        mica_can(at, (1.5, .55, 1.05), turn)
    lamp((8.6, -7.3, 0), 'jewel_amber', .42)
    lamp((-9.1, -7.2, 0), 'jewel_red', .34)
    # leads that run over the card
    wire([(-6.6, 4.9, 12.45), (-5.7, 5.5, 13.0), (-4.0, 7.0, 11.0), (-3.2, 8.1, 5.0), (-2.5, 8.2, 1.2), (-2.3, 7.9, 0)], 'wire_red', .13)
    wire([(-4.0, -3.4, .3), (-5.0, -2.6, 1.3), (-5.5, -.8, 1.3), (-5.6, 1.4, .9), (-4.6, 2.6, .1)], 'wire_yellow')
    wire([(-.6, -3.4, .4), (-.1, -1.9, 1.7), (.6, -.7, 1.0), (3.3, -.4, 1.6), (3.9, 1.6, 1.0), (3.4, 3.2, .1)], 'wire_green')
    wire([(7.7, -3.9, .2), (7.6, -2.9, 1.1), (8.5, -.6, 1.2), (8.7, 1.4, .5), (8.9, 2.2, .1)], 'wire_red')
    wire([(-6.2, -1.7, .8), (-5.6, -4.3, 1.3), (-6.1, -5.5, .9), (-8.6, -6.2, .7), (-9.1, -6.8, .15)], 'wire_black')
    wire([(1.2, 2.9, .2), (1.0, 3.9, 1.2), (1.4, 6.0, 1.2), (1.2, 7.6, .8), (.4, 8.1, .1)], 'wire_yellow')
    wire([(4.7, .6, 1.9), (3.6, 2.1, 2.3), (3.2, 4.4, 1.0), (3.7, 7.4, .4), (3.4, 8.1, .1)], 'wire_black')
    for k in range(3):                                                        # a bundle tied together along the back
        wire([(5.0, 7.9, .15 + k * .2), (2.4, 8.15, .3 + k * .1), (-1.0, 8.15 - k * .22, .2), (-6.0, 8.25 - k * .2, .25), (-9.2, 7.6 - k * .1, .3), (-9.7 + k * .22, 4.6, .15)], ('wire_red', 'wire_green', 'wire_black')[k], .10)

# ----- the badge on the front of the frame, beside the contacts it is too narrow: it sits on the left side
wide, tall = 6.4, 1.55
with At((-W - 1.1, 0, 1.48), np.array([[0, 0, -1.], [-1., 0, 0], [0, 1., 0]])):
    block((0, 0, .05), (wide / 2, tall / 2 - .02, .06), 'badge', .04, 1, weight=2.)
    PARTS[-1]['own'] = PARTS[-1]['v'] @ FRAME[-1][1] - FRAME[-1][0] @ FRAME[-1][1]
    for x in (-1, 1):
        screw((x * (wide / 2 + .32), 0, .0), r=.2, high=.12)

# ----- leads: an armoured loop on the left, and on the right a cable that ends in a plug on the ground
with At((-W - 1.1, 5.0, 1.5), upon((-1, 0, 0))):
    lathe([(.8, 0), (.8, .25), (.62, .3), (.62, .8), (.5, .85)], 'brass', 6, 20, False, False)
with At((-W - 1.1, -5.6, 1.5), upon((-1, 0, 0))):
    lathe([(.8, 0), (.8, .25), (.62, .3), (.62, .8), (.5, .85)], 'brass', 6, 20, False, False)
flex([(-W - 1.4, 5.0, 1.5), (-W - 3.2, 5.1, 1.45), (-W - 6.4, 4.4, .95), (-W - 7.9, .6, .56), (-W - 6.6, -3.8, .85), (-W - 3.4, -6.0, 1.4), (-W - 1.4, -5.6, 1.5)], .40, .10, .36)
with At((W + 1.1, 4.2, 1.5), upon((1, 0, 0))):
    lathe([(.85, 0), (.85, .3), (.66, .4), (.60, 1.5), (.5, 1.7)], 'rubber', 14, 30, False, False)
end = np.array([W + 6.0, -11.4, 1.32])
way = np.array([.05, -1., -.0])
tube(curve([(W + 1.6, 4.2, 1.5), (W + 4.0, 4.3, 1.2), (W + 7.2, 3.0, .5), (W + 8.4, -.8, .46), (W + 7.0, -4.4, .46), (W + 5.8, -7.2, .7), end - way * 1.6], .8), .44, 'cable', 8)
with At(end - way * 2.2, upon(way)):
    lathe([(.52, 0), (.62, .2), (.70, 1.4), (1.05, 2.0), (1.28, 2.3), (1.30, 3.5), (1.22, 3.62), (1.05, 3.62), (1.0, 3.45), (.01, 3.45)], 'bakelite', 20, 32, True, False)
    for k in range(14):
        q = k * 2 * np.pi / 14
        block((1.29 * math.cos(q), 1.29 * math.sin(q), 2.95), (.09, .09, .45), 'bakelite', .05, 0, turned(z=math.degrees(q)))
    for k in range(8):
        q = k * 2 * np.pi / 8 + .2
        with At((.68 * math.cos(q), .68 * math.sin(q), 3.4)):
            lathe([(.12, 0), (.12, 1.0), (.05, 1.14)], 'brass', 6, 50, False, False)
    lathe([(.24, 3.4), (.24, 4.75), (.18, 4.85)], 'bakelite', 10, 40, False, True)

badge = Label(os.path.join(WORK, 'water_badge.npy'))


def badge_paint(d):
    metal(rgb('b18f4a'), .32, .5, 90, .6)(d)
    m = badge.at(d.q[:, 0] / wide + .5, d.q[:, 1] / tall + .5) * ramp(d.n[:, 0], -.6, -.9)
    d.lay(rgb('1c1714'), m * ramp(d.fuzz(.6, 93, 3), 1.2, .5), .6, .1)
    d.h -= m * .008


STUFF = dict(RADIO, card=card_paint(Label(os.path.join(WORK, 'water_card.npy')), WIDE, DEEP), badge=badge_paint,
             frame=painted(rgb('5d5a50'), rgb('96938c'), seed=95, chips=.62, gloss=.45, grime=.8, crackle=.25))
finish('water_chip', STUFF, 2048, sight=(6., .7, .25))
V = (900, 720)
photograph('water_chip', {'a': ((-26, -52, 44), (0, -1, 3.5), 32, V), 'b': ((22, -30, 20), (3, -3, 4), 40, V), 'c': ((-34, 26, 28), (-1, 1, 4), 36, V), 'n': ((-14, -24, 22), (-3, -2, 3), 40, V),
                          'm': ((2, -22, 10), (2, -8, 2), 40, V), 'k': ((8, -14, 22), (1, -3, 2), 40, V)})
