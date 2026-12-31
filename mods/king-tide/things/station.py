"""The Low Road and the station at its end: a dam road from the north that has sunk until the water stands at the doors, and two sisters
on stilts, one with a pump for trucks and one with a pump for boats, who have not spoken since the flood.

Metres. The road is built where it lies in the swamp; the station round its own middle, which is MIDDLE. Up there, x is east and y is north.
"""
import numpy as np

from carpentry import boards, lantern
from kit.building import Build, turn

STEP = 128 / 70                                           # one walkable square. The floors end on its lines, so that people can be led over them
MIDDLE = np.array((-34 * STEP, 12 * STEP))
DECK, DOCK = 1.5, .30                                     # heights of the two floors
WEST, EAST, SOUTH, NORTH = -3 * STEP, 4 * STEP, -3 * STEP, 4 * STEP                       # the deck
RAMP, FOOT, RAMP_HALF = 11 * STEP, -.35, 2 * STEP          # how far north the ramp goes, how low it ends, half its width
DOCK_NORTH, DOCK_SOUTH, DOCK_HALF = SOUTH - .55, -6 * STEP, 3 * STEP
HOUSE, HUT = (2.7, -4.9, 7.1, 3.0), (2.3, -10.7, 5.2, -7.5)                              # west, south, east, north

ALONG = np.linspace(MIDDLE[1] + RAMP - .5, 172, 60)
ROAD = np.c_[MIDDLE[0] + .0042 * np.maximum(ALONG - 70, 0) ** 2, ALONG]                  # it bends behind the trees, so that nobody sees its other end
HALF_ROAD = 3.4


def crown(y):
    """Height of the asphalt. The dam is dry where one arrives and sinks from there."""
    return np.interp(y, (42, 50, 60, 74, 86, 98, 110, 125, 172), (FOOT, -.57, -.62, -.60, -.38, .0, .35, .6, .75))


def covers(x, y, room=0.):
    """Whether a place in the swamp lies under the station or within ``room`` of it."""
    x, y = x - MIDDLE[0], y - MIDDLE[1]
    return WEST - room < x < EAST + room and DOCK_SOUTH - 5 - room < y < NORTH + room or abs(x) < RAMP_HALF + room and NORTH <= y < RAMP + room


def spot(y, aside=0., over=0.):
    """A place on the road: how far north, how far east of its middle, how high over the asphalt."""
    slope = .0084 * max(y - 70, 0)
    long = np.hypot(slope, 1)
    return np.array((MIDDLE[0] + .0042 * max(y - 70, 0) ** 2 + aside / long, y - aside * slope / long, float(crown(y)) + over))


# ---- the road ----

# Lamps along it: how far north, which side, how they stand, whether they burn. Nobody has found the switch, so those that still have
# their glass go on burning, two of them under water.
STREET_LAMPS = (124, 1, 'up', False), (108, -1, 'up', True), (92, 1, 'leans', True), (77, -1, 'drowned', True), (63, 1, 'drowned', True), (49, -1, 'leans', False)


def street_lamp(b, y, side, stands, burns):
    """One lamp. Gives the place of its light."""
    foot, tall = spot(y, side * 4.5, -1.2), 7.4
    inward = (spot(y) - spot(y, side))[:2]
    out = lambda along, high: np.array((*(foot[:2] + inward * along), foot[2] + high))
    if stands == 'drowned':                               # it has buckled at the knee and laid its head on the road
        line = [out(0, 0), out(.02, 1.5), out(.12, 2.35), out(.42, 2.75), out(.85, 2.62), out(1.55, 1.75), out(2.05, 1.0)]
        head = np.array((*out(2.3, 0)[:2], float(crown(y)) + .24))
    else:
        lean = .9 if stands == 'leans' else .12
        line = [out(0, 0), out(lean * .3, tall * .35), out(lean * .75, tall * .8), out(lean + .15, tall - .25), out(lean + .55, tall), out(lean + 1.6, tall + .06)]
        head = out(lean + 1.85, tall)
    line = np.array(line)
    t = np.linspace(0, len(line) - 1, 4 * len(line))
    smooth = np.array([line[int(v)] if v >= len(line) - 1 else line[int(v)] * (1 - v % 1) + line[int(v) + 1] * (v % 1) for v in t])
    for _ in range(2): smooth[1:-1] = (smooth[:-2] + 2 * smooth[1:-1] + smooth[2:]) / 4
    b.rod('steel', smooth, np.linspace(.095, .045, len(smooth)), 12, .85)
    b.turned('concrete', [(.26, 0), (.26, 1.25), (.20, 1.38), (0, 1.38)], foot, sides=12, shade=.8)
    b.turned('turquoise', [(0, .16), (.12, .15), (.27, .02), (.29, -.05), (.25, -.05)][::-1], head, sides=18), b.rod('steel', [smooth[-1], head + (0, 0, .10)], .045, 8)
    b.turned('lamplight' if burns else 'glass', [(0, -.20), (.12, -.17), (.22, -.10), (.25, -.04)], head, sides=18)
    b.solid_box((foot[0] - .15, foot[1] - .15, foot[2]), (foot[0] + .15, foot[1] + .15, foot[2] + (2.4 if stands == 'drowned' else tall)))
    return head


def board(rows, wide, high, material='cream', ink='rubber', posts=(1.2, 3.), boards_=3):
    """A painted board on two posts, looking to -Y, its foot at 0. ``rows``: (words, height of their foot, size, how thick the brush was)."""
    from street import lettering
    b = Build(len(rows) * 7 + int(wide * 10))
    for n in range(boards_):
        z = high * n / boards_
        b.box(material, (-wide / 2, 0, z), (wide / 2, .035, z + high / boards_ - .012), .008, b.chance.uniform(.8, 1.), turned=turn('y', b.chance.normal(0, .25)))
    for x in (-wide * .36, wide * .36): b.box('planks', (x - .05, .036, -posts[1]), (x + .05, .12, high * .9), .01, .7)
    for word, foot, size, thick in rows:
        for _, line in lettering(word, size): b.rod(ink, np.c_[line[:, 0], np.full(len(line), -.004), line[:, 1] + foot], thick, 6)
    b.solid_box((-wide / 2, -.02, -posts[1]), (wide / 2, .12, high))
    return b


def low_road():
    """Asphalt with broken edges, what is left of the middle line, posts that show the way under water, lamps and boards. Gives also where lamps burn."""
    b, chance = Build(161), np.random.default_rng(161)
    line, across = np.arange(ALONG[0], 171, .9), np.array((-1, -.93, -.62, -.3, 0, .3, .62, .93, 1))
    ragged = chance.normal(0, 1, (len(line), 2))
    ragged = (ragged + np.roll(ragged, 1, 0) + np.roll(ragged, -1, 0)) * .11
    grid = np.array([[spot(y, a * (HALF_ROAD + (ragged[k, int(a > 0)] if abs(a) > .9 else 0)), -.05 * a * a - (.10 if abs(a) == 1 else 0) + .035 * np.sin(y * .9 + 2 * a) * np.sin(y * .37)) for a in across] for k, y in enumerate(line)])
    b.sheet('asphalt', grid, .95, thick=.22)
    rows = len(line)
    b.solids.append((grid[:, [0, 4, 8]].reshape(-1, 3), np.array([t for k in range(rows - 1) for n in (0, 1) for q in (k * 3 + n,) for t in ((q, q + 1, q + 4), (q, q + 4, q + 3))])))
    for y in np.arange(46, 168, 8.4):                      # the middle line, worn away in places
        for n in range(4):
            if chance.random() < .22: continue
            a, c = y + n * .8, y + n * .8 + .78
            over = lambda v: .022 + .035 * np.sin(v * .9) * np.sin(v * .37)
            b.faces('yolk', [spot(a, -.07, over(a)), spot(a, .07, over(a)), spot(c, .07, over(c)), spot(c, -.07, over(c))], .85)
    for side in (-1, 1):                                   # white posts with a cable. Their heads look out where the road does not
        for low, top in ((48, 71), (81, 118), (126, 168)) if side > 0 else ((46, 88), (99, 168)):
            heads = []
            for y in np.arange(low, top, 2.6):
                foot, lean = spot(y, side * 4.05), chance.normal(0, .05, 2)
                head = foot + (*lean, .86 + chance.normal(0, .02))
                b.rod('planks', [foot - (0, 0, 1.1), head], .075, 8, chance.uniform(.8, 1.05)), b.rod('red', [head - (0, 0, .20), head - (0, 0, .10)], .081, 8, .9)
                heads.append(head - (0, 0, .28) - np.r_[(foot - spot(y))[:2] * .02, 0])
            sag = [p for a, c in zip(heads, heads[1:]) for p in (a, (a + c) / 2 - (0, 0, .07))] + heads[-1:]
            b.rod('rust', sag, .012, 5)
    lights = [head for head, lamp in ((street_lamp(b, *lamp), lamp) for lamp in STREET_LAMPS) if lamp[3]]
    around = turn('z', 180)
    county = board((('LOW ROAD', .86, .46, .030), ('STATE OF FLORIDA', .42, .19, .014)), 4.0, 1.5)      # what the state put up, and what somebody nailed under it
    county.add(board((('LOWER NOW', .10, .26, .022),), 2.5, .46, 'planks', 'red', (0, .1), 2), (.15, -.03, -.55), turn('y', -3))
    b.add(county, spot(115, -5.4, 1.35), around @ turn('z', 14))
    marks = board((('HATS', 1.62, .20, .016), ('DOORS', .74, .20, .016), ('BOOTS', .26, .20, .016)), 1.15, 2.1, 'cream', 'rubber', (.4, 1.6), 5)      # how deep one is in
    for z in np.arange(.1, 2.0, .1): marks.box('red', (-.56, -.008, z), (-.56 + (.16 if round(z * 10) % 5 == 0 else .08), .0, z + .018), .002)
    b.add(marks, spot(70, -4.6, 0), around @ turn('z', 10))
    return b, lights


# ---- the station ----

DRUM = (0, 0), (.285, 0), (.292, .03), (.285, .29), (.297, .30), (.285, .31), (.285, .58), (.297, .59), (.285, .60), (.292, .86), (.285, .88), (.27, .87), (0, .86)


def pump(paint, worn=1.):
    """A pump with a round face, a hose and a lit globe on its head. Looks to -Y."""
    b = Build(17)
    b.box('concrete', (-.55, -.40, 0), (.55, .40, .13), .03, .85, solid=True)
    b.box('steel', (-.33, -.24, .13), (.33, .24, .24), .02, .8), b.box(paint, (-.30, -.22, .24), (.30, .22, 1.52), .055, worn), b.box('cream', (-.25, -.232, .34), (.25, -.21, .86), .012, .9 * worn)
    b.turned('steel', [(.27, 0), (.27, .035), (.235, .045)], (0, -.21, 1.18), turn('x', 90), 32), b.turned('bone', [(.236, .02), (0, .02)][::-1], (0, -.21, 1.18), turn('x', 90), 32)
    for n in range(12):
        a = n * np.pi / 6
        b.rod('rubber', [(r * np.sin(a), -.234, 1.18 + r * np.cos(a)) for r in ((.17 if n % 3 else .15), .21)], .006, 5)
    b.rod('red', [(0, -.243, 1.18), (.10, -.243, 1.30)], .008, 6), b.turned('steel', [(.02, 0), (.02, .02), (0, .022)], (0, -.232, 1.18), turn('x', 90), 12)
    b.box(paint, (-.20, -.15, 1.52), (.20, .15, 1.62), .03, .9 * worn), b.turned('steel', [(.10, 0), (.13, .03), (.10, .05)], (0, 0, 1.62), sides=20)
    b.turned('lamplight', [(.21 * np.sin(v), .21 * (1 - np.cos(v))) for v in np.linspace(.35, np.pi, 11)], (0, 0, 1.65), sides=24)
    hose = np.array([(.30, .02, 1.25), (.42, -.02, 1.22), (.52, -.10, .85), (.50, -.16, .38), (.43, -.18, .34), (.40, -.14, .60), (.36, -.10, .95)])
    t = np.linspace(0, len(hose) - 1, 40)
    b.rod('rubber', np.stack([np.interp(t, np.arange(len(hose)), hose[:, k]) for k in range(3)], 1), .021, 9)
    b.rod('steel', [(.36, -.10, .92), (.35, -.10, 1.06), (.37, -.19, 1.16), (.38, -.28, 1.14)], (.026, .028, .016, .013), 9), b.box('steel', (.30, -.13, .98), (.36, -.05, 1.05), .008)
    b.solid_box((-.33, -.24, .13), (.33, .24, 1.7))
    return b


def rail(b, a, c, floor):
    """Posts with two rails between two corners."""
    a, c = np.array((*a, floor)), np.array((*c, floor))
    many = max(1, round(np.linalg.norm(c - a) / 1.7))
    for k in range(many + 1):
        p = a + (c - a) * k / many
        b.box('planks', p - (.045, .045, .25), p + (.045, .045, 1.02), .008, b.chance.uniform(.7, .95))
    for z in (.52, .97): b.rod('planks', [a + (c - a) * k / many + (0, 0, z + b.chance.normal(0, .012)) for k in range(many + 1)], .034, 7, .85)
    low, high = np.minimum(a, c) - (.05, .05, 0), np.maximum(a, c) + (.05, .05, 1.)
    b.solid_box(low, high)


def tin_roof(b, west, east, south, north, high, fall):
    """Sheets of tin in waves on beams, lower in the south. ``fall``: how much of a metre for each metre."""
    x, y = np.linspace(west, east, max(2, round((east - west) / .031))), np.linspace(south, north, 7)
    height = lambda x, y: high + fall * (y - south) + .021 * np.sin(2 * np.pi * x / .125) + .02 * np.sin(1.3 * y + 2.1 * x)
    b.sheet('tin', np.stack([np.repeat(x[None], 7, 0), np.repeat(y[:, None], len(x), 1), height(x[None], y[:, None])], -1), .95)
    for v in (south + .25, (south + north) / 2, north - .25): b.box('planks', (west + .06, v - .05, high + fall * (v - south) - .17), (east - .06, v + .05, high + fall * (v - south) - .035), .01, .6)
    middle = high + fall * (north - south) / 2
    b.solid_box((west, south, middle - .1), (east, north, middle + .05))


def slab(b, material, top, thick, shade=1., solid=True):
    """A thick plate under four corners that run against the clock."""
    top = np.array(top, float)
    low = top - (0, 0, thick)
    b.faces(material, [top], shade), b.faces(material, [low[::-1]], .5)
    b.faces(material, [(low[k], low[(k + 1) % 4], top[(k + 1) % 4], top[k]) for k in range(4)], shade * .75)
    if solid: b.solids.append((np.r_[low, top], np.array([(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), *(t for k in range(4) for n in ((k + 1) % 4,) for t in ((k, n, n + 4), (k, n + 4, k + 4)))])))


def pumps():
    """Everything of the older sister: the deck of concrete, its ramp, the roof over the pump, her house, the tank, and the ladder nobody uses."""
    b, chance = Build(171), np.random.default_rng(171)
    for i in range(7):                                     # plates with a joint between them, each settled a little on its own
        for j in range(7):
            x, y = WEST + i * STEP, SOUTH + j * STEP
            b.box('concrete', (x + .012, y + .012, DECK - .22), (x + STEP - .012, y + STEP - .012, DECK + chance.uniform(-.012, 0)), .012, chance.uniform(.82, 1.))
    b.box('tar', (WEST + .03, SOUTH + .03, DECK - .20), (EAST - .03, NORTH - .03, DECK - .03), .01, .6), b.solid_box((WEST, SOUTH, DECK - .22), (EAST, NORTH, DECK))
    for x in (WEST + .3, -1.2, 2.6, EAST - .3):
        b.box('concrete', (x - .16, SOUTH + .05, DECK - .52), (x + .16, NORTH - .05, DECK - .21), .02, .6)
        for y in (SOUTH + .4, .9, NORTH - .4): pile(b, x, y, DECK - .5)
    for k in range(7):                                     # the ramp
        y, on = NORTH + k * STEP, lambda y: DECK + (FOOT - DECK) * (y - NORTH) / (RAMP - NORTH)
        slab(b, 'concrete', [(-RAMP_HALF, y + .01, on(y)), (RAMP_HALF, y + .01, on(y)), (RAMP_HALF, y + STEP - .01, on(y + STEP)), (-RAMP_HALF, y + STEP - .01, on(y + STEP))], .24, chance.uniform(.8, .98), solid=False)
        for r in (.45, .9, 1.35): b.box('tar', (-RAMP_HALF + .3, -.03, 0), (RAMP_HALF - .3, .03, .012), .003, .8, turned=turn('x', np.degrees(np.arctan((FOOT - DECK) / (RAMP - NORTH)))), at=(0, y + r, on(y + r)))      # for wet tyres
        for side in (-1, 1):
            if k in (2, 4): pile(b, side * (RAMP_HALF - .4), y, on(y) - .22)
            b.rod('steel', [(side * (RAMP_HALF - .1), y + .1, on(y) - .1), (side * (RAMP_HALF - .1), y + .1, on(y) + .55)], .045, 9, .9)
    whole = Build()                                        # under the feet it is one piece, without the joints
    slab(whole, 'concrete', [(-RAMP_HALF, NORTH - .1, DECK), (RAMP_HALF, NORTH - .1, DECK), (RAMP_HALF, RAMP, FOOT), (-RAMP_HALF, RAMP, FOOT)], .24)
    b.solids += whole.solids
    for side in (-1, 1): b.rod('red' if side < 0 else 'yolk', [(side * (RAMP_HALF - .1), NORTH + .1, DECK + .5), (side * (RAMP_HALF - .1), NORTH + 6 * STEP + .1, DECK + (FOOT - DECK) * 6 / 7 + .5)], .05, 9)

    # The roof over the pump: two sheets of steel with a round nose, in the taste of the year in which the road was new.
    top, west, east, south, north = DECK + 4.35, -5.35, 2.3, -3.3, 5.0
    for x in (-4.9, 1.85):
        for y in (-1.5, 4.2):
            b.rod('steel', [(x, y, DECK), (x + .18 * np.sign(x), y, top + .02)], (.085, .065), 14, .95), b.turned('steel', [(.17, 0), (.17, .03), (.09, .06)], (x, y, DECK), sides=14), b.solid_box((x - .1, y - .1, DECK), (x + .1, y + .1, top))
    b.box('cream', (west, south, top), (east, north, top + .26), .05, .95), b.solid_box((west, south, top), (east, north, top + .3))
    for z, paint, out in ((.03, 'red', .07), (.13, 'turquoise', .10), (.23, 'red', .07)): b.box(paint, (west - out, south - out, top + z - .035), (east + out, north + out, top + z + .035), .03, .95)
    for x in (-3.4, -.1): b.turned('lamplight', [(0, -.07), (.20, -.055), (.27, 0)], (x, .8, top), sides=26), b.turned('steel', [(.27, -.02), (.31, -.03), (.33, 0)], (x, .8, top), sides=26)
    name = board((('HOBBS AND HOBBS', .78, .50, .034), ('LAST DRY PUMP', .22, .34, .022)), 7.0, 1.5, 'cream', 'red', (1.2, .2), 4)
    for z in (.95, 1.08): name.rod('rubber', [(-.86, -.03, z), (-.1, -.034, z + .05), (.62, -.03, z - .01)], .030, 7)      # the AND has been struck out, twice
    b.add(name, (-1.5, north - .15, top + .30), turn('z', 180))
    for x in (-4.3, 1.3): b.rod('steel', [(x, north - .35, top + .28), (x, north - .35, top + 1.6)], .035, 8), b.rod('steel', [(x, north - 1.6, top + .28), (x, north - .36, top + 1.4)], .025, 7)
    b.add(pump('red'), (-3.7, .6, DECK), turn('z', 90))
    b.box('concrete', (-4.35, -.9, DECK), (-3.05, 2.1, DECK + .12), .04, .9, solid=True)
    for y in (-.75, 1.95): b.rod('yolk', [(-3.7, y, DECK), (-3.7, y, DECK + .95)], .07, 12), b.turned('yolk', [(.07, 0), (.05, .04), (0, .055)], (-3.7, y, DECK + .95), sides=12)

    house(b, chance)
    turned = turn('y', 90)                                 # the one tank, from which both pumps drink
    for x in (3.6, 6.1): b.box('concrete', (x - .14, 4.5, DECK), (x + .14, 6.1, DECK + .42), .02, .85)
    shell = [(0, 0), (.40, .02), (.62, .14), (.70, .34), (.70, 2.9), (.62, 3.10), (.40, 3.22), (0, 3.24)]
    b.turned('turquoise', shell, (3.2, 5.3, DECK + 1.0), turned, 30, .95), b.solid_box((3.2, 4.6, DECK), (6.45, 6.0, DECK + 1.7))
    for x in (3.75, 5.0, 6.0): b.turned('rust', [(.702, 0), (.715, .01), (.715, .05), (.702, .06)], (x, 5.3, DECK + 1.0), turned, 30)
    b.rod('steel', [(3.2, 5.3, DECK + .7), (2.75, 5.3, DECK + .7), (2.75, 5.3, DECK + .09), (2.4, 5.3, DECK + .06), (2.4, .4, DECK + .06), (-3.1, .4, DECK + .06)], .032, 8)
    b.rod('steel', [(2.4, .4, DECK + .06), (2.4, SOUTH - .08, DECK + .06), (2.4, SOUTH - .12, DOCK + .15), (-1.5, SOUTH - .85, DOCK + .05)], .028, 8)

    rail(b, (WEST + .08, SOUTH + 1.75), (WEST + .08, NORTH - .1), DECK), rail(b, (WEST + .1, NORTH - .08), (-RAMP_HALF - .05, NORTH - .08), DECK), rail(b, (RAMP_HALF + .05, NORTH - .08), (EAST - .1, NORTH - .08), DECK)
    rail(b, (EAST - .08, HOUSE[3] + .1), (EAST - .08, NORTH - .1), DECK), rail(b, (WEST + 1.75, SOUTH + .08), (-.55, SOUTH + .08), DECK), rail(b, (.45, SOUTH + .08), (EAST - .1, SOUTH + .08), DECK)
    for x in (-.28, .28): b.rod('steel', [(x, SOUTH - .10, DOCK - .1), (x, SOUTH - .10, DECK + .95), (x, SOUTH + .12, DECK + 1.05), (x, SOUTH + .20, DECK + .9)], .024, 8)
    for z in np.arange(DOCK + .15, DECK, .28): b.rod('steel', [(-.28, SOUTH - .10, z), (.28, SOUTH - .10, z)], .016, 7)
    b.rod('rust', [(-.5, SOUTH + .08, DECK + .86), (0, SOUTH + .08, DECK + .74), (.45, SOUTH + .08, DECK + .86)], .012, 6)      # a chain across the top. Neither has moved it
    cash_box(b)
    b.add(board((('ASK HER', .36, .22, .018), ('YOURSELF', .07, .19, .016)), 1.5, .68, 'planks', 'red', (.3, .75), 3), (-2.2, SOUTH + .2, DECK + .82), turn('z', 180))
    gangway(b, chance)
    return b


def pile(b, x, y, top):
    """A pile of concrete that wears green up to where the water has stood."""
    b.turned('concrete', [(.21, -3.6), (.20, top)], (x, y, 0), sides=12, shade=.75), b.turned('slime', [(.222, -.9), (.226, .02), (.212, .16)], (x, y, 0), sides=12, shade=.85)
    b.solid_box((x - .19, y - .19, -3.6), (x + .19, y + .19, top))


def house(b, chance):
    """One room with a window to sell through, a bed that is made, and a roof that keeps the rain off."""
    x0, y0, x1, y1 = HOUSE
    top = DECK + 2.45
    boards(b, chance, (x0, y0), (x1, y0), DECK, top, [(1.6, 2.7, DECK + 1., DECK + 1.8)]), boards(b, chance, (x1, y0), (x1, y1), DECK, top, [(4.6, 5.8, DECK + 1., DECK + 1.8)]), boards(b, chance, (x1, y1), (x0, y1), DECK, top)
    boards(b, chance, (x0, y1), (x0, y0), DECK, top, [(.8, 3.0, DECK + .98, DECK + 1.95), (5.55, 6.8, DECK, DECK + 2.1)])
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)): b.box('planks', (x - .07, y - .07, DECK), (x + .07, y + .07, top + .12), .01, .8)
    b.box('planks', (x0 - .42, y1 - 3.05, DECK + .92), (x0 + .16, y1 - .75, DECK + .975), .012, .95, solid=True)                 # the counter
    for y in (y1 - 2.8, y1 - 1.0): b.rod('planks', [(x0 - .36, y, DECK + .92), (x0 - .03, y, DECK + .5)], .028, 6)
    shutter = turn('y', -62)
    for n in range(12): b.box('turquoise', (-.95, n * .185, 0), (0, n * .185 + .175, .022), .004, chance.uniform(.75, 1.), turned=shutter @ turn('x', 0), at=(x0 - .03, y1 - 3.0, DECK + 1.97))
    for y in (y0 + 1.12, y0 + 2.36): b.box('cream', (x0 - .05, y - .06, DECK), (x0 + .05, y + .06, DECK + 2.14), .01, .9)
    b.box('cream', (x0 - .05, y0 + 1.06, DECK + 2.08), (x0 + .05, y0 + 2.42, DECK + 2.2), .01, .9)
    door = turn('z', 118)                                  # it stands open, always
    for n in range(5): b.box('red', (.02 + n * .215, -.02, .03), (.225 + n * .215, .02, 2.03), .006, chance.uniform(.8, .95), turned=door, at=(x0 - .04, y0 + 2.28, DECK))
    for z in (.35, 1.6): b.box('red', (.05, .021, z), (1.04, .05, z + .12), .008, .75, turned=door, at=(x0 - .04, y0 + 2.28, DECK))
    tin_roof(b, x0 - .75, x1 + .22, y0 - .35, y1 + .35, top + .32, .055)
    b.rod('rust', [(6.4, -4.2, DECK + .9), (6.4, -4.2, top + 1.2)], .07, 12), b.turned('rust', [(.075, 0), (.16, .02), (.02, .16), (0, .16)], (6.4, -4.2, top + 1.3), sides=14)
    lantern(b, (x0 - .55, y0 + 1.7, top - .05))


def cash_box(b):
    """It hangs on a pulley halfway between the two floors, so that each can reach it and neither has to look."""
    x, y, z = 1.15, SOUTH - .42, 1.12
    b.box('planks', (x - .06, SOUTH + .02, DECK), (x + .06, SOUTH + .14, DECK + 2.35), .01, .85), b.box('planks', (x - .05, y - .15, DECK + 2.2), (x + .05, SOUTH + .3, DECK + 2.31), .01, .8), b.rod('planks', [(x, SOUTH + .08, DECK + 1.65), (x, y + .05, DECK + 2.2)], .035, 6)
    b.turned('steel', [(.10, -.025), (.075, -.008), (.075, .008), (.10, .025), (0, .025)], (x, y, DECK + 2.05), turn('y', 90), 20), b.turned('steel', [(0, -.025), (.10, -.025)], (x, y, DECK + 2.05), turn('y', 90), 20)
    for side, low in ((-1, z + .32), (1, DOCK + .35)): b.rod('planks', [(x, y + side * .078, DECK + 2.05), (x, y + side * .078, low)], .009, 6)
    b.rod('planks', [(x, y - .078, DOCK + 1.0), (x, y + .02, DOCK + .5), (x, y + .078, DOCK + .35)], .009, 6)
    b.box('steel', (x - .21, y - .23, z), (x + .21, y + .07, z + .20), .015, .9), b.box('red', (x - .22, y - .24, z + .205), (x + .22, y + .08, z + .275), .015, .95)
    b.rod('steel', [(x - .10, y - .08, z + .27), (x - .06, y - .08, z + .33), (x + .06, y - .08, z + .33), (x + .10, y - .08, z + .27)], .008, 6), b.box('yolk', (x - .03, y - .255, z + .12), (x + .03, y - .235, z + .21), .005)
    from street import lettering
    for _, line in lettering('OURS', .085): b.rod('cream', np.c_[line[:, 0], np.full(len(line), 0), line[:, 1]] + (x, y - .233, z + .02), .006, 5)
    b.turned('yolk', [(.085, 0), (.075, .02), (.05, .09), (.02, .13), (0, .135)], (x + .3, y + .3, DECK + 1.9), sides=18), b.rod('yolk', [(x + .3, y + .3, DECK + 2.03), (x + .06, SOUTH + .08, DECK + 2.12)], .010, 6)      # one rings, the other looks away


def gangway(b, chance):
    """Boards with cleats for customers, from the deck down to the dock."""
    high, low = np.array((WEST + .92, SOUTH - .02, DECK)), np.array((WEST + .92, SOUTH - 2.75, DOCK + .03))
    way = low - high
    m, long = turn('x', np.degrees(np.arctan2(-way[2], -way[1]))), np.linalg.norm(way)
    for n in range(5): b.box('planks', (-.62 + n * .25, -long, -.05), (-.385 + n * .25, 0, 0), .008, chance.uniform(.75, 1.), turned=m, at=high)
    for s in np.arange(.3, long, .38): b.box('planks', (-.60, -s - .03, 0), (.60, -s + .03, .025), .006, .65, turned=m, at=high)
    for x in (-.66, .66):
        for s in (.1, long - .15): b.rod('planks', [high + m @ np.array((x, -s, -.1)), high + m @ np.array((x, -s, 0)) + (0, 0, .95)], .035, 7)
        b.rod('planks', [high + m @ np.array((x, -.1, 0)) + (0, 0, .92), high + m @ np.array((x, -long / 2, 0)) + (0, 0, .82), high + m @ np.array((x, .15 - long, 0)) + (0, 0, .92)], .022, 7)
    b.solid_box((-.64, -long, -.06), (.64, 0, 0), m, high)


def dock():
    """Everything of the younger sister. It swims on drums, so the flood has never reached her floor, and she likes to say so."""
    b, chance = Build(181), np.random.default_rng(181)
    for x in np.arange(-DOCK_HALF, DOCK_HALF - .1, .2285):
        b.box('planks', (x, DOCK_SOUTH + chance.normal(0, .03), DOCK - .05), (x + .215, DOCK_NORTH, DOCK + chance.uniform(-.006, .008)), .008, chance.uniform(.72, 1.))
    for y in (DOCK_SOUTH + .35, (DOCK_SOUTH + DOCK_NORTH) / 2, DOCK_NORTH - .3): b.box('planks', (-DOCK_HALF, y - .06, DOCK - .19), (DOCK_HALF, y + .06, DOCK - .05), .01, .6)
    b.solid_box((-DOCK_HALF, DOCK_SOUTH, DOCK - .3), (DOCK_HALF, DOCK_NORTH, DOCK))
    paints = 'red', 'rust', 'turquoise', 'rust', 'yolk', 'red', 'rust'
    for row, y in enumerate((DOCK_SOUTH + .32, DOCK_NORTH - .34)):
        for n, x in enumerate(np.linspace(-DOCK_HALF + .25, DOCK_HALF - 1.15, 7)): b.turned(paints[(n + 3 * row) % 7], DRUM, (x, y, -.10), turn('y', 90) @ turn('z', chance.uniform(0, 360)), 24, .9)
    tyre = np.linspace(0, 2 * np.pi, 33)[:-1]
    for x in (-3.4, -1.0, 1.3): b.rod('rubber', np.c_[x + .27 * np.cos(tyre), np.full(32, DOCK_SOUTH - .09), DOCK - .22 + .27 * np.sin(tyre)], .085, 10, closed=True), b.rod('planks', [(x, DOCK_SOUTH - .02, DOCK), (x, DOCK_SOUTH - .10, DOCK + .02), (x, DOCK_SOUTH - .10, DOCK - .1)], .012, 5)
    slab(b, 'planks', [(-DOCK_HALF - 1.7, -9.2, -.45), (-DOCK_HALF, -9.2, DOCK - .01), (-DOCK_HALF, -7.9, DOCK - .01), (-DOCK_HALF - 1.7, -7.9, -.45)], .06, .85)      # for whoever comes swimming
    for s in np.arange(.2, 1.7, .3): b.box('planks', (-DOCK_HALF - s - .03, -9.15, DOCK - s * .441), (-DOCK_HALF - s + .03, -7.95, DOCK + .03 - s * .441), .005, .65)
    b.add(pump('turquoise', .85), (-1.6, DOCK_SOUTH + .75, DOCK))
    x0, y0, x1, y1 = HUT
    top = DOCK + 2.05
    boards(b, chance, (x0, y0), (x1, y0), DOCK, top, [(1.0, 2.0, DOCK + .95, DOCK + 1.55)]), boards(b, chance, (x1, y0), (x1, y1), DOCK, top), boards(b, chance, (x1, y1), (x0, y1), DOCK, top), boards(b, chance, (x0, y1), (x0, y0), DOCK, top, [(1.0, 2.1, DOCK, DOCK + 1.95)])
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)): b.box('planks', (x - .06, y - .06, DOCK), (x + .06, y + .06, top + .1), .01, .8)
    tin_roof(b, x0 - .25, x1 + .2, y0 - .3, y1 + .3, top + .28, .07)
    cloth, down = np.linspace(y0 - .1, y1 + .1, 25), np.linspace(0, 1, 7)      # an awning over the door
    b.sheet('awning', np.stack([np.repeat((x0 - 1.7 + 1.65 * down)[:, None], 25, 1), np.repeat(cloth[None], 7, 0), top - .30 + .42 * down[:, None] ** .8 - .05 * np.sin(np.pi * (cloth[None] - y0) / (y1 - y0)) - .03 * np.abs(np.sin(9 * cloth[None])) * (1 - down[:, None])], -1)[::-1], .95)
    for y in (y0, y1): b.rod('planks', [(x0 - 1.66, y, DOCK), (x0 - 1.66, y, top - .28)], .035, 8)
    lantern(b, (x0 - 1.45, y1 - .25, top - .66))
    b.add(board((('NO', .42, .24, .019), ('ASK HER', .08, .22, .018)), 1.45, .74, 'turquoise', 'letters', (.3, .78), 3), (-3.4, DOCK_NORTH - .16, DOCK + .82))
    for x in (-4.7, 1.6): b.turned('steel', [(.07, 0), (.045, .05), (.045, .16), (.09, .20), (.09, .23), (0, .24)], (x, DOCK_SOUTH + .22, DOCK), sides=16)
    b.rod('planks', [(-4.7, DOCK_SOUTH + .22, DOCK + .15), (-4.6, DOCK_SOUTH - .3, DOCK + .05), (-4.2, DOCK_SOUTH - .8, .38)], .014, 6)
    return b


def belongings():
    """What lies about up and down there: (name, place in the station, way it looks)."""
    counter = DECK + .975
    return [('nuka machine', (2.3, -.55, DECK), 270), ('radio', (2.62, .55, counter), 250), ('cigarettes', (2.52, 1.35, counter), 40), ('beer', (2.56, 1.75, counter), 10), ('mattress', (6.2, 1.6, DECK), 0), ('chair', (4.6, -3.6, DECK), 140), ('locker', (6.7, -1.2, DECK), 90),
            ('first aid', (4.9, 2.86, DECK + 1.45), 180), ('ham radio', (4.4, 2.5, DECK), 170), ('toolbox', (-4.6, 2.9, DECK), 80), ('barrel', (-4.9, 6.6, DECK), 0), ('barrel', (-4.25, 6.75, DECK), 50), ('stool', (1.95, 2.0, DECK), 0),
            ('mattress', (4.5, -9.4, DOCK), 0), ('radaway', (2.9, -10.3, DOCK), 0), ('toolbox', (-.4, -10.5, DOCK), 20), ('stool', (1.6, -8.1, DOCK), 0), ('soda crate', (.9, -6.7, DOCK), 15), ('nuka-cola', (1.4, -6.65, DOCK), 0), ('wooden crate', (-4.9, -6.6, DOCK), 8), ('whiskey', (4.8, -7.9, DOCK), 0)]


def lead(x, y, heights, closed):
    """Where people walk here: puts the floors into the ``heights`` (metres) of the walkable ground, and closes the squares at their edges and under
    what stands on them. ``x`` and ``y``: places of the points; ``closed``: a mark for each square."""
    east, north = np.round((x - MIDDLE[0]) / STEP).astype(int), np.round((y - MIDDLE[1]) / STEP).astype(int)
    floor = np.zeros(x.shape, int)
    for number, (a, c, d, e) in enumerate(((-3, -3, 4, 4), (-2, 4, 2, 11), (-3, -6, 3, -4)), 1): floor[(east >= a) & (east <= d) & (north >= c) & (north <= e)] = number
    ramp = DECK + (FOOT - DECK) * (north - 4) / 7
    heights = np.where(floor == 1, DECK, np.where(floor == 2, ramp, np.where(floor == 3, DOCK, heights)))
    corners = np.stack([floor[:-1, :-1], floor[:-1, 1:], floor[1:, 1:], floor[1:, :-1]])
    i, j = east[:-1, :-1], north[:-1, :-1]
    on = (corners > 0).all(0) & ((corners < 3).all(0) | (corners == 3).all(0))
    foot = (j == 11) & (i >= -2) & (i < 2)                # from the ramp onto the road
    taken = (i >= 1) & (j >= -3) & (j < 2) | (i == -3) & (j >= -1) & (j < 1) | (i >= 1) & (j == 2) | (i >= 1) & (j >= -6) & (j < -4)      # the house, the pump, the tank, the hut
    return heights, closed | (corners > 0).any(0) & ~on & ~foot | on & taken


def everything():
    """All of it with the road, to look at."""
    b, _ = low_road()
    b.add(pumps(), (*MIDDLE, 0)), b.add(dock(), (*MIDDLE, 0))
    import swamp
    b.add(swamp.boat(), (MIDDLE[0] - 2.6, MIDDLE[1] + DOCK_SOUTH - 1.75, .0), turn('z', 90))
    line, up = np.linspace(-95, -30, 60), np.linspace(-5, 150, 120)
    x, y = np.meshgrid(line, up)
    b.sheet('mud', np.stack([x, y, swamp.ground(x, y)], -1), both=False)
    return b
