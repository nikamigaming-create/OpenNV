"""The squad's airboat: a flat aluminium hull, a seat on a stand, an aircraft engine and a caged propeller that blows it over the water.

It looks along +Y; the water stands at z = 0. Metres. Propeller and rudders are parts of their own that Drive.txt turns.
"""
import numpy as np

from kit.building import Build, turn

LONG, WIDE = 5.6, 2.36                    # of the hull
FAN, FAN_REACH = np.array((0, -1.86, 1.52)), .98
RUDDERS = {'RudderL': (-.46, -2.42, .62), 'RudderR': (.46, -2.42, .62)}
SEATS = {'Seat': (0, -.62, .92), 'Mate1': (-.44, .78, .10), 'Mate2': (.44, .78, .10), 'Mate3': (.72, -.62, .10)}       # where people sit and stand
LAMP = np.array((0, 1.02, 1.10))


def hull(b):
    """Bottom, sides and floor, with a bow that is bent up."""
    y = np.r_[np.linspace(-2.75, 1.2, 9), np.linspace(1.45, 2.85, 9)]
    up = np.clip((y - 1.2) / 1.65, 0, 1) ** 1.8 * .60
    narrow = 1 - .10 * np.clip((y - 1.5) / 1.35, 0, 1) ** 2
    half = WIDE / 2 * narrow
    low, top = -.13 + up, np.full_like(y, .40) + up * .45
    line = lambda x, z: np.stack([x, y, z], 1)
    b.sheet('hull', np.stack([line(-half * .93, low), line(-half, top)]), .8, thick=.02)
    b.sheet('hull', np.stack([line(half, top), line(half * .93, low)]), .8, thick=.02)
    b.sheet('hull', np.stack([line(half * .93, low), line(half * 0, low - .012), line(-half * .93, low)]), .6, both=False)
    b.sheet('steel', np.stack([line(-half * .95, low + .16), line(half * .95, low + .16)]), .75, both=False)
    b.box('hull', (-half[0], -2.79, -.13), (half[0], -2.74, .40), .008)
    nose = [(-half[-1] * .95, y[-1], low[-1]), (half[-1] * .95, y[-1], low[-1]), (half[-1], y[-1], top[-1]), (-half[-1], y[-1], top[-1])]
    b.faces('hull', nose[::-1], .9)
    b.faces('hull', nose, .6)
    rail = np.r_[line(-half, top), line(half, top)[::-1]]
    b.rod('hull', rail, .026, 8, closed=True)
    for s in (-1, 1):                                                      # pressed ribs along the sides, and rivets on a band
        b.rod('hull', line(s * (half * .97 + .010), low + (top - low) * .55), .016, 6, .9)
        for k in np.linspace(0, len(y) - 1.01, 46):
            n, f = int(k), k % 1
            p = line(s * (half + .014), top - .055)
            b.turned('steel', [(.011, 0), (.007, .006), (0, .008)], p[n] * (1 - f) + p[n + 1] * f, turn('y', s * 90), 6)
    for k in range(5): b.box('steel', (-1.06, -2.2 + k * .72, .02), (1.06, -2.15 + k * .72, .052), .006, .8)      # ribs across the floor
    for s, at in ((-1, .3), (1, -1.35)):                                  # patches, riveted over holes
        b.box('rust', (s * 1.19 - .012, at - .22, .02), (s * 1.19 + .012, at + .22, .31), .005, .9, turned=turn('x', s * 4))
    for a, c in ((-.7, 2.25), (.7, 2.25)): b.rod('steel', [(a, c - .10, .30 + .10), (a, c - .08, .47), (a, c + .08, .50), (a, c + .10, .40)], .014, 8)     # cleats
    solid = [(-1.18, -2.79, -.13), (1.18, 1.9, .04)], [(-1.2, -2.79, 0), (-1.1, 2.3, .42)], [(1.1, -2.79, 0), (1.2, 2.3, .42)], [(-1.1, 1.9, 0), (1.1, 2.85, .45)], [(-1.2, -2.85, 0), (1.2, -2.7, .42)]
    for low_, high_ in solid: b.solid_box(low_, high_)


def seat(b, at, wide, back=.50):
    """A cushion with a leaning back, in cracked leather with piping, on a frame of tubes."""
    x, y, z = at
    b.cushion('leather', (x - wide / 2, y - .23, z - .12), (x + wide / 2, y + .25, z + .01), 4)
    b.cushion('leather', (-wide / 2, -.06, 0), (wide / 2, .06, back), 4, at=(x, y - .245, z - .02), turned=turn('x', 11))
    for s in (-1, 1):
        b.rod('steel', [(x + s * (wide / 2 - .02), y + .20, z - .115), (x + s * (wide / 2 - .02), y - .26, z - .115), (x + s * (wide / 2 - .02), y - .30, z + back * .5)], .014, 8)
        b.rod('rubber', [(x + s * (wide / 2 + .03), y - .24, z + .17), (x + s * (wide / 2 + .03), y + .12, z + .18)], .022, 8)
        b.rod('steel', [(x + s * (wide / 2 + .03), y - .16, z + .17), (x + s * (wide / 2 + .015), y - .14, z - .10)], .010, 6)


def stand(b):
    """The driver sits high to see over the grass. Tubes carry him, his footrest and the stick for the rudders."""
    x, y, z = SEATS['Seat']
    seat(b, (x, y, z), .56, .58)
    for s in (-1, 1):
        b.rod('red', [(s * .26, y + .20, z - .11), (s * .40, y + .34, .06)], .021)
        b.rod('red', [(s * .26, y - .24, z - .11), (s * .40, y - .42, .06)], .021)
        b.rod('red', [(s * .33, y + .28, .46), (s * .33, y - .34, .46)], .016)
        b.box('steel', (s * .40 - .05, y + .28, .03), (s * .40 + .05, y + .40, .062), .005)
        b.box('steel', (s * .40 - .05, y - .48, .03), (s * .40 + .05, y - .36, .062), .005)
    b.rod('red', [(-.33, y + .28, .46), (.33, y + .28, .46)], .016)
    b.rod('steel', [(-.30, y + .50, .40), (.30, y + .50, .40)], .020)
    b.box('steel', (-.30, y + .36, .385), (.30, y + .62, .40), .004, turned=None)
    # The stick, its rod to the back, and the pedal with its cable.
    b.rod('steel', [(-.42, y + .06, .34), (-.42, y + .10, z + .16), (-.40, y + .13, z + .36)], .014)
    b.rod('rubber', [(-.402, y + .125, z + .32), (-.395, y + .14, z + .48)], .022)
    b.rod('steel', [(-.42, y + .05, .42), (-.46, -2.36, .72)], .008, 6)
    b.box('steel', (.10, y + .46, .41), (.22, y + .60, .43), .004, turned=None)
    b.rod('rubber', [(.16, y + .46, .42), (.24, y + .1, .30), (.30, -1.0, .70), (.20, -1.25, 1.30)], .007, 6)
    b.solid_box((-.30, y - .30, .04), (.30, y + .28, z))


def cylinder(b, at, out):
    """One air-cooled cylinder with its fins. ``out``: 1 right, -1 left."""
    m = turn('y', out * 90)
    b.turned('steel', [(.050, 0), (.050, .05)], at, m, 14, .7)
    for k in range(8): b.turned('steel', [(.050, .05 + k * .018), (.076, .053 + k * .018), (.076, .059 + k * .018), (.050, .062 + k * .018)], at, m, 14, .72 + .03 * k)
    b.turned('hull', [(.078, .20), (.080, .235), (.055, .262), (0, .266)], at, m, 14)
    b.rod('rubber', [np.add(at, (out * .245, .03, .02)), np.add(at, (out * .27, .06, .12)), np.add(at, (out * .12, .02, .19))], .007, 6)


def engine(b):
    """A flat six out of a small aircraft, on a frame."""
    x, y, z = 0, -1.38, FAN[2]
    b.box('hull', (-.13, y - .26, z - .13), (.13, y + .26, z + .10), .03)
    b.box('steel', (-.10, y - .22, z - .23), (.10, y + .20, z - .13), .03, .7)
    for n in range(3):
        for s in (-1, 1): cylinder(b, (s * .10, y + .17 - n * .165, z - .01), s)
    b.turned('steel', [(.10, 0), (.10, .10), (.06, .13), (.06, .24)], (0, y - .24, z), turn('x', 90), 18)
    b.turned('red', [(.0, 0), (.085, .01), (.095, .06), (.095, .10), (.02, .13), (0, .13)], (0, y, z + .10), sides=18)
    for s in (-1, 1):                                                      # exhausts run together and out to the side
        for n in range(3): b.rod('rust', [(s * .22, y + .17 - n * .165, z - .07), (s * .24, y + .15 - n * .165, z - .17), (s * .25, y - .05 - n * .05, z - .24)], .022, 8)
        b.rod('rust', [(s * .25, y + .02, z - .24), (s * .26, y - .20, z - .25), (s * .44, y - .30, z - .22)], .034, 10)
    b.rod('rubber', [(.05, y + .10, z + .20), (.12, y + .24, z + .12), (.10, y + .34, z - .30), (.0, y + .30, .55)], .014, 8)
    for s in (-1, 1):
        b.rod('red', [(s * .15, y + .20, z - .16), (s * .52, y + .34, .06)], .024)
        b.rod('red', [(s * .15, y - .20, z - .16), (s * .52, y - .56, .06)], .024)
        b.rod('red', [(s * .36, y + .27, .58), (s * .36, y - .40, .58)], .016)
        b.box('steel', (s * .52 - .06, y + .27, .03), (s * .52 + .06, y + .41, .06), .005)
        b.box('steel', (s * .52 - .06, y - .63, .03), (s * .52 + .06, y - .49, .06), .005)
    for a in (y + .27, y - .30): b.rod('red', [(-.36, a, .58), (.36, a, .58)], .016)
    b.turned('red', [(0, 0), (.20, .01), (.215, .04), (.215, .62), (.20, .65), (0, .66)], (-.33, y + .28, .27), turn('y', 90), 20)          # fuel
    b.turned('steel', [(.03, 0), (.03, .03), (0, .032)], (0, y + .28, .485), sides=10)
    b.box('rubber', (.50, y + .10, .04), (.78, y + .30, .26), .012)
    b.solid_box((-.55, y - .6, .04), (.55, y + .4, z + .1))


def cage(b):
    """Rings and bars round the propeller, so that nobody puts an arm into it."""
    middle, r = FAN, FAN_REACH + .12
    ring = lambda far, y: [middle + (far * np.cos(a), y, far * np.sin(a)) for a in np.linspace(0, 2 * np.pi, 41)[:-1]]
    for y in (.30, .04, -.24): b.rod('steel', ring(r, y), .015, 8, closed=True)
    for y, inner in ((.30, (.86, .60, .34)), (-.24, (.86, .60, .34))):
        for far in inner: b.rod('steel', ring(far, y), .006, 6, closed=True)
        for a in np.arange(0, 180, 22.5) * np.pi / 180:
            out = np.array((np.cos(a), 0, np.sin(a)))
            b.rod('steel', [middle + (0, y, 0) - out * r, middle + (0, y, 0) + out * r], .007, 6)
    for a in np.arange(0, 360, 15) * np.pi / 180:
        out = np.array((np.cos(a), 0, np.sin(a)))
        b.rod('steel', [middle + out * r + (0, .30, 0), middle + out * r + (0, -.24, 0)], .008, 6)
    for s in (-1, 1):
        b.rod('red', [(s * .98, middle[1] + .30, .06), (s * 1.06, middle[1] + .30, middle[2] - .30)], .020)
        b.rod('red', [(s * .98, middle[1] - .24, .06), (s * 1.06, middle[1] - .24, middle[2] - .30)], .020)
        b.rod('red', [(s * .46, middle[1] - .24, middle[2] + 1.0), (s * .46, -2.42, 2.30), (s * .46, -2.42, .30), (s * .46, -2.75, .30)], .018)
    b.solid_box((-1.1, middle[1] - .3, .3), (1.1, middle[1] + .3, middle[2] + r))


def fan():
    """Two blades that twist towards their tips, and their nose."""
    b = Build()
    for s in (-1, 1):
        rows = []
        for t in np.linspace(.08, 1, 9):
            pitch, chord = np.radians(62 - 44 * t), .135 * (1 - .45 * t ** 3) * (.55 + .45 * min(1, t * 3))
            along = np.array((0, np.sin(pitch), s * np.cos(pitch))) * chord / 2
            rows.append([np.array((s * t * FAN_REACH, 0, 0)) - along, np.array((s * t * FAN_REACH, .018 * (1 - t), 0)), np.array((s * t * FAN_REACH, 0, 0)) + along])
        b.sheet('red', np.array(rows), 1., thick=.016)
    b.turned('hull', [(.10, -.05), (.10, .03), (.07, .12), (0, .17)], (0, 0, 0), turn('x', 90), 18)
    return b


def rudder():
    b = Build()
    z = np.linspace(0, 1.62, 5)
    y = np.array((.02, -.12, -.34, -.60))
    bulge = np.array((.004, .030, .020, .002))
    for s in (-1, 1):
        grid = np.array([[(s * w, a * (1 - .10 * (h / 1.62) ** 2), h) for a, w in zip(y, bulge)] for h in z])
        b.sheet('turquoise', grid if s > 0 else grid[:, ::-1], 1., both=False)
    b.box('turquoise', (-.02, -.58, 1.60), (.02, .01, 1.63), .004)
    b.rod('steel', [(0, 0, -.12), (0, 0, 1.75)], .012, 8)
    b.rod('steel', [(0, 0, .10), (0, .16, .10)], .010, 6)
    return b


def gear(b):
    """What a squad takes along: crates, a rope, cans, an anchor, a pole, and tyres against walls."""
    seat(b, (-.44, .62, .52), .50, .46), seat(b, (.44, .62, .52), .50, .46)
    b.box('steel', (-.74, .38, .04), (.74, .88, .41), .02, .75)
    for n, (x, y, a, material) in enumerate(((-.80, -.55, 8, 'turquoise'), (-.80, -1.05, -5, 'planks'), (.86, -1.72, 3, 'rust'))):
        b.box(material, (-.21, -.21, 0), (.21, .21, .30), .012, .9, turned=turn('z', a), at=(x, y, .045))
        b.box('steel', (-.215, -.02, .10), (.215, .02, .31), .004, .9, turned=turn('z', a), at=(x, y, .045))
        b.box('steel', (-.045, -.225, .20), (.045, -.205, .27), .004, .9, turned=turn('z', a), at=(x, y, .045))
    coil = np.linspace(0, 8 * np.pi, 97)
    b.rod('planks', np.stack([.62 + (.20 - coil * .0016) * np.cos(coil), 1.42 + (.20 - coil * .0016) * np.sin(coil), .10 + coil * .0042], 1), .015, 7)
    for x in (-.62, -.40):                                                 # two cans
        b.box('red', (x - .085, 1.30, .07), (x + .085, 1.62, .46), .025, .95)
        b.rod('red', [(x, 1.36, .46), (x, 1.40, .51), (x, 1.52, .51), (x, 1.56, .46)], .012, 8)
    b.rod('planks', [(1.03, -2.3, .43), (1.04, 1.9, .47)], .021, 8)         # a pole along the side
    for y, s in ((-1.9, -1), (.1, -1), (1.7, -1), (-.7, 1), (1.0, 1)):
        angle = np.linspace(0, 2 * np.pi, 25)[:-1]
        b.rod('rubber', np.stack([np.full(24, s * 1.27), y + .20 * np.cos(angle), .16 + .20 * np.sin(angle)], 1), .062, 10, closed=True)
        b.rod('planks', [(s * 1.19, y, .42), (s * 1.27, y, .36)], .010, 6)
    # The lamp on its bow frame, and a whip of an aerial with a rag on it.
    b.rod('red', [(-.80, .98, .40), (-.74, 1.02, .95), (.74, 1.02, .95), (.80, .98, .40)], .022)
    b.turned('steel', [(0, -.12), (.07, -.11), (.115, .0), (.125, .03), (.112, .03)], LAMP, turn('x', -90), 20)
    b.rod('steel', [(0, 1.02, .95), (0, 1.02, 1.02)], .016)
    whip = np.linspace(0, 1, 9)
    b.rod('steel', np.stack([-1.02 - .10 * whip ** 2, -2.3 - .45 * whip ** 2, .4 + 2.7 * whip], 1), np.linspace(.008, .0025, 9), 6)
    rag = np.array([[(-1.08 - .02 * v, -2.55 - .34 * v + .02 * np.sin(v * 9), 2.42 - .20 * h - .05 * v * (1 + h) + .02 * np.sin(v * 7 + h)) for v in np.linspace(0, 1, 7)] for h in (0, .5, 1)])
    b.sheet('awning', rag, .9)


def airboat():
    """The boat and its loose parts: (build, {name: (place, build)})."""
    b = Build()
    for part in (hull, stand, engine, cage, gear): part(b)
    loose = {'Fan': (FAN, fan()), **{name: (at, rudder()) for name, at in RUDDERS.items()}}
    return b, loose
