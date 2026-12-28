"""Builds the freighter the films know as the tanker: a heavy, tired old cargo ship of about 190 m.

    blender -b --python film_tanker.py -- [final] [cut names] [renders [names]]

Drawn in kit directions: x across, -s along her (the bow looks to -Y), z up. The waterline lies at height 0.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ship_skin import *                                                       # noqa: E402,F403

TITLE = 'film_tanker'
COVERS_AT, TIMBER, STRIPES = (10.3, 22.9), (23.3, 35.9, 0, 9.9), (23.3, 35.9, 10.2, 11.2)           # fields of the sheet with funnel and covers
DARK, OLD, RUST, PALE, GREY, BLACK = 'steel_dark', 'gun_rust', 'rust_dark', 'hilt_cream', 'steel_rusty', 'gun_black'
FLOOR, FORE = 15.22, 18.0                                                     # the main deck and the forecastle deck
LIFT = 2.                                                                     # everything is drawn from a waterline two metres higher up her side than the one she floats on


def raised(name, origin=(0, 0, -LIFT), tint=None):
    """Makes a node of all that was drawn, lifted to where she floats."""
    chart_rest()
    for i, (p, *rest) in enumerate(PARTS):
        PARTS[i] = (p + (0, 0, LIFT), *rest)
    keep(name, tuple(np.asarray(origin, float) + (0, 0, LIFT)), tint=tint)


def solid(x0, x1, s0, s1, h0, h1, material, chamfer=.04):
    held, half_ = LEVEL[0], (abs(x1 - x0) / 2, abs(s1 - s0) / 2, abs(h1 - h0) / 2)
    LEVEL[0] = 2 if min(half_) < .08 else held                                # thin things need no bevels
    box(((x0 + x1) / 2, -(s0 + s1) / 2, (h0 + h1) / 2), half_, material, chamfer=chamfer)
    LEVEL[0] = held


# ---------------------------------------------------------------------------------------------------------------------
# The hull.
# ---------------------------------------------------------------------------------------------------------------------

ROWS = np.r_[np.array([KEEL, -9.6, -9.0, -8.2, -7.4, -6.6, -6.2, CHINE, -5.4, -4, -2.5, -1, .6, 2.2, HEAD]), np.linspace(5.4, KNUCKLE, 4), 12.2, FASCIA, DECK]
ALONG = np.unique(np.r_[np.linspace(0, .16, 17), np.linspace(.16, .72, 26), np.linspace(.72, 1, 26)])


def plating(p, s, h, m, toward, shift=0.):
    net(p, on_side(s, h, m, shift), 'plating', toward=toward, crease=24)


def hull():
    for m in (-1, 1):
        out = (m * 900, 0, 0)
        s = np.array([float(chine_from(h)) + (float(stem(h)) - float(chine_from(h))) * ALONG for h in ROWS])
        h = np.repeat(ROWS[:, None], len(ALONG), 1)
        plating(at(m * half(s, h), s, h), s, h, m, out)
        rows = []                                                             # the forecastle's side
        for r in np.linspace(0, 1, 5):
            q = BREAK + (STEM - BREAK) * ALONG
            for _ in range(6):
                v = DECK + (top(q) - DECK) * r
                q = BREAK + (stem(v) - BREAK) * ALONG
            rows.append((q, v))
        s, h = np.array(rows).transpose(1, 0, 2)
        plating(at(m * half(s, h), s, h), s, h, m, out)
        put([at(m * half(BREAK, v), BREAK, v) for v in (DECK, 17, float(top(BREAK)))] + [at(m * (float(half(BREAK, v)) - .2), BREAK, v) for v in (float(top(BREAK)), 17, DECK)], [(0, 1, 2, 3, 4, 5)], RUST, toward=(0, 900, 17))
        # the counter: one flat wedge from the deck's edge down to a hard line
        s = np.unique(np.r_[np.linspace(TIP, HEEL, 12), np.linspace(HEEL, CORNER, 13)])
        hs = np.where(s <= HEEL, counter(s), np.interp(s, (HEEL, CORNER), (HEAD, FASCIA)))
        inner = at(np.where(s <= HEEL, 0, m * half(np.maximum(s, HEEL), hs)), s, hs)
        outer = at(m * deck_half(s), s, FASCIA)
        t = np.linspace(0, 1, 6)[None, :, None]
        p = inner[:, None] + (outer - inner)[:, None] * t
        far = np.linalg.norm(p - outer[:, None], axis=2)
        uv = np.stack([np.repeat((s / SIDE_LONG * (1 if m > 0 else -1))[:, None], 6, 1), (17.5 - far - SIDE_LOW) / (SIDE_TOP - SIDE_LOW)], -1)
        net(p, uv, 'plating', toward=(m * 300, 300, -900), crease=24)
        h = np.array([FASCIA, (FASCIA + DECK) / 2, DECK])[:, None] + 0 * s
        plating(at(m * deck_half(s), s, h), s + 0 * h, h, m, (m * 900, 300, 5))
        ledge(CORNER, BREAK - 1, 13.7, m, .15, .26)
        ledge(CORNER + 4, 58, 8.6, m, .20, .34)
        taken = [(q - 1.2, q + 7.8, 8.8, 13.6) for q in (-41.5, -8.5, 21.5)] + [(45, 49, 3.5, 7), (-27, -23, 3.3, 6.7), (4.5, 7.5, 2, 4.4)]
        for _ in range(130):                                                  # plates put over holes, none over another
            wide, high = PICK.uniform(.8, 4.6), PICK.uniform(.7, 2.3)
            a, b = PICK.uniform(-56, 70), PICK.choice((PICK.uniform(-.5, 8.3 - high), PICK.uniform(9., 13.4 - high)))
            if all(a > t[1] or a + wide < t[0] or b > t[3] or b + high < t[2] for t in taken) and len(taken) < 52:
                taken.append((a - .1, a + wide + .1, b - .1, b + high + .1))
                doubler(a, a + wide, b, b + high, m, PICK.uniform(.03, .07), .03)
        for q in (-41.5, -8.5, 21.5):
            niche(q, 11.0, m)
            rosette(q + 6.4, 10.4, m)
        for q, v in ((-52, 3.4), (-47, 6.2), (-33, 2.6), (-19.5, 4.9), (-4, 3.2), (14, 6.6), (30, 2.9), (39, 5.1), (55, 3.6)):
            outlet(q, v, m, PICK.uniform(.12, .22))
        for q in np.arange(-54, 57, 9.25):                                    # scuppers under the deck's edge
            with side_frame(q, 14.8, m):
                box((0, 0, 0), (.34, .11, .05), RUST, chamfer=.03)
                box((0, 0, .03), (.26, .05, .03), 'char', chamfer=.01)
        cast_mouth(47., 5.21, m)                                              # where the films' mooring ropes come out of her
        cast_mouth(-25., 4.98, m)
        cast_mouth(66., 16.9, m, .5, .34, .22)
        for d in range(7):                                                    # how deep she lies, at her bow and before her screw
            painted(str(6 + d), 73.5 - .3 * d, -3.4 + 1.1 * d, m, .42, 'ad_white', .05)
            painted(str(6 + d), -56, -3.4 + 1.1 * d, m, .42, 'ad_white', .05)
        painted('MARROW HILL', 71.4, 17.2, m, 1.25, 'ad_white', .045, out=.075, each=.5)
        painted('MARROW HILL', -84., (FASCIA + DECK) / 2, m, .95, 'ad_white', .045, out=.09, breadth_=lambda a, b: float(np.interp(a, (TIP, -88, -79, -70, CORNER), (1.5, 7.7, 11.9, 13.15, 13.3))))
        with side_frame(6., 3.2, m, .02):                                     # her load line
            a = np.linspace(0, 2 * np.pi, 24, endpoint=False)
            loft([np.c_[k * np.cos(a), k * np.sin(a), 0 * a + z] for k, z in ((.62, -.03), (.62, .0), (.50, .0), (.50, -.03))], 'ad_white', False, False, crease=20)
            put([(-1., -.06, .004), (1., -.06, .004), (1., .06, .004), (-1., .06, .004)], [(0, 1, 2, 3)], 'ad_white', toward=(0, 0, 50))
    put([(-1.5, -TIP, FASCIA), (1.5, -TIP, FASCIA), (1.5, -TIP, DECK), (-1.5, -TIP, DECK)], [(0, 1, 2, 3)], 'plating', toward=(0, 900, 12))
    keel = np.array([[at(m * .45, s, KEEL) for m in (-1, 1)] for s in np.linspace(-62, 73, 12)])
    net(keel, np.zeros((12, 2, 2)), 'plating', toward=(0, 0, -900))


def decks():
    def floor_(s, w, h, low):
        p = np.array([[at(x * b, q, h + .22 * (1 - x * x)) for x in np.linspace(-1, 1, 9)] for q, b in zip(s, w)])
        net(p, np.stack([-p[..., 1] / DECK_LONG, p[..., 0] / DECK_WIDE + .5], -1), 'deck_', toward=(0, 0, 900))
    s = np.unique(np.r_[np.linspace(TIP, CORNER, 14), np.linspace(CORNER, BREAK, 30)])
    floor_(s, deck_half(s) - .12, FLOOR, 0)
    s = np.linspace(BREAK, 90.4, 18)
    floor_(s, np.maximum(half(s, FORE) - .12, .05), FORE, 0)
    p = np.array([[at(x * (half(BREAK, h) - .1), BREAK, h) for x in np.linspace(-1, 1, 9)] for h in (FLOOR, FORE + .2)])
    net(p, np.stack([p[..., 0] / HOUSE_LONG, p[..., 2] / HOUSE_HIGH], -1), 'house_', toward=(0, 900, 14))
    for m in (-1, 1):                                                         # the forecastle's bulwark, seen from its deck
        s = np.linspace(BREAK, 90.8, 20)
        t = top(s)
        p = np.array([at(m * np.maximum(half(s, t) - .14, .0), s, t), at(m * np.maximum(half(s, FORE) - .14, .0), s, FORE)])
        net(p, np.stack([-p[..., 1] / HOUSE_LONG, p[..., 2] / HOUSE_HIGH], -1), 'house_', toward=(0, 0, 17.5))
        edge_ = [at(m * float(half(q, top(q))), q, top(q) + .03) for q in np.linspace(BREAK, 91.3, 30)]
        tube(edge_, .13, DARK, 6)
        s = np.linspace(CORNER, BREAK, 24)
        rail = np.concatenate([at(m * deck_half(np.linspace(TIP, CORNER, 16)), np.linspace(TIP, CORNER, 16), DECK), at(m * half(s, DECK), s, DECK)[1:]])
        tube(rail, .10, DARK, 6)
        q = rail * (.985, 1, 1)
        railing(q[2:], 1.15, 3, 3.1, DARK, .036, m + 3, .06, sides=3)
        for a in np.linspace(BREAK + 3, 88, 11):                              # knees that hold the bulwark
            w0, w1 = float(half(a, FORE)) - .1, float(half(a, top(a))) - .15
            if w0 > 1.2:
                put([at(m * w0, a, FORE), at(m * (w0 - .8), a, FORE), at(m * (w1 - .1), a, float(top(a)) - .1)], [(0, 1, 2)], DARK, toward=(0, 900, 18))
                put([at(m * w0, a, FORE), at(m * (w0 - .8), a, FORE), at(m * (w1 - .1), a, float(top(a)) - .1)], [(0, 1, 2)], DARK, toward=(0, -900, 18))
    railing([at(-1.4, TIP + .2, DECK), at(1.4, TIP + .2, DECK)], 1.15, 3, 1., DARK, .034)


# ---------------------------------------------------------------------------------------------------------------------
# The house.
# ---------------------------------------------------------------------------------------------------------------------

def storey(loop, h0, h1, lip=.35, top_=DARK):
    """A block with upright walls over a ground plan (x, s), and the deck that lies on it and sticks out."""
    loop = np.asarray(loop, float)
    c = loop.mean(0)
    for a, b in zip(loop, np.roll(loop, -1, 0)):
        wall(a, b, h0, h1, h0, toward=at(*((a + b) / 2 + ((a + b) / 2 - c) * 90), (h0 + h1) / 2))
    wide = c + (loop - c) * (1 + lip / np.abs(loop - c).max(0))
    rings = [at(wide[:, 0], wide[:, 1], h) for h in (h1, h1 + .22)]
    skin(rings, top_, away=(c[0], -c[1], h1 + .1), crease=20)
    for h, w in ((h1 + .22, 900), (h1, -900)):
        put(at(wide[:, 0], wide[:, 1], h), [tuple(range(len(wide)))], 'deck_' if w > 0 else top_, toward=(c[0], -c[1], w))
    return wide


def oblong(x, s0, s1, cut=0.):
    """A ground plan, its after corners cut off."""
    return [(-x, s1), (x, s1), (x, s0 + cut * 1.7), (x - cut, s0), (-x + cut, s0), (-x, s0 + cut * 1.7)] if cut else [(-x, s1), (x, s1), (x, s0), (-x, s0)]


def rail_round(loop, h, skip=(), high=1.05):
    p = [at(x, s, h) for x, s in loop]
    n = len(p)
    for i in range(n):
        if i not in skip:
            railing([p[i], p[(i + 1) % n]], high, 3, 2.3, DARK, .034, i, sides=3)


POOP, UPPER, STEP, BLOCK, BRIDGE = 21.3, 29.5, 22.0, 27.8, 35.2                # the heights of the house's five decks
FUNNEL = 47.


def house():
    w = storey(oblong(11.2, -74, -48, 4.4), FLOOR, POOP, lip=.55)             # low and wide aft
    storey(oblong(11.5, -74.3, -48, 4.4), FLOOR - .1, FLOOR + .3, lip=.35)
    rail_round(w * (.985, .995), POOP + .22, skip=(0,))
    w = storey(oblong(7.2, -60, -44), POOP, UPPER, lip=.45)
    rail_round(w * (.985, .997), UPPER + .22, skip=(0,))
    solid(-7.7, 7.7, -60.4, -44, 25.6, 25.8, DARK)                            # a gallery round it, halfway up
    rail_round([(-7.65, -44.2), (7.65, -44.2), (7.65, -60.35), (-7.65, -60.35)], 25.8, skip=(0,))
    w = storey(oblong(11.6, -49, -36), FLOOR, STEP)
    rail_round(w * (.985, .997), STEP + .22, skip=(0,))
    w = storey(oblong(11.4, -37, -20), FLOOR, BLOCK)
    rail_round(w * (.985, .997), BLOCK + .22)
    w = storey(oblong(6.8, -35.5, -18.8), BLOCK, BRIDGE, lip=.6)
    rail_round(w * (.97, .99), BRIDGE + .22)
    for m in (-1, 1):                                                         # the bridge's wings
        solid(m * 6.6, m * 14.4, -25.4, -21, BLOCK + 1.7, BLOCK + 2.0, DARK)
        for q in (-25.3, -21.1):
            solid(m * 9.6, m * 14.4, q - .04, q + .04, BLOCK + 2.0, BLOCK + 3.2, 'house_')
            beam(at(m * 14, q, BLOCK + 1.7), at(m * 11.4, q, BLOCK - 1.6), .18, .22, DARK, kind='box')
        solid(m * 14.32, m * 14.4, -25.3, -21.1, BLOCK + 2.0, BLOCK + 3.2, 'house_')
        for a, b in (((-31.5, FLOOR), (-36.5, FLOOR + 6.2)), ((-37.6, FLOOR + 6.2), (-32.4, BLOCK + .2))):                # stairs outside
            stairs(at(m * 12.35, *a), at(m * 12.35, *b), .85, DARK)
        solid(m * 11.4, m * 13.0, -38.4, -36.4, FLOOR + 6.05, FLOOR + 6.2, DARK)
        stairs(at(m * 8.3, -52, POOP + .2), at(m * 8.3, -56.2, 25.8), .8, DARK)
        stairs(at(m * 8.3, -56.8, 25.8), at(m * 8.3, -52.8, UPPER + .2), .8, DARK)
        stairs(at(m * 7.6, -30.6, BLOCK + .2), at(m * 7.6, -35, BRIDGE + .2), .75, DARK)
    # what stands on the poop's deck aft
    turned_shaft((-5.2, 66.5), [(1.7, POOP + .2), (1.75, POOP + .5), (1.75, POOP + 2.7), (1.4, POOP + 3.1), (.3, POOP + 3.3)], 24, 'house_')
    for x in (2.6, 7.0):
        davit(x)
    for m in (-1, 1):
        boat(m * 9.75, -55.0, POOP + .2, m)
    openings()
    funnel()
    # the lattice mast with its bars, and the whip aerial
    foot, head = at(0, -40.2, STEP), at(0, -40.2, 52)
    lattice(foot, head, 1.6, 1.6, 16, .085, .045, DARK, up=(1, 0, 0), end=(.5, .5), sides=4)
    for h, wide in ((38.5, 1.7), (42.2, 1.9), (46.0, 2.0), (48.8, 2.9), (51.4, 4.0)):
        tube([at(-wide, -40.2, h), at(wide, -40.2, h)], .13, DARK, 6)
        for m in (-1, 1):
            box(at(m * wide, -40.2, h), (.10, .10, .24), DARK, chamfer=.02)
    tube([head, head + (0, 0, 1.8)], .08, DARK, 6)
    tube([at(4.2, -59.4, UPPER), at(4.2, -59.4, 38), at(4.2, -59.4, 54)], [.16, .11, .045], DARK, 6)
    # over the bridge: a post, a gate of thick beams, compass and lockers
    post(-3.2, -23.6, BRIDGE, 53.4, .28)
    for q in (-22.6, -18.9):
        girder([at(np.array((-3.7, -2.7, -2.7, -3.7)), q + np.array((-.5, -.5, .5, .5)), h) for h in (BRIDGE, 46)])
    solid(-3.7, -2.7, -23.8, -18.4, 45.2, 46.4, GREY, .06)
    solid(1.6, 3.9, -33.6, -30.6, BRIDGE + .2, BRIDGE + 2.2, 'house_')
    turned_shaft((1.5, 21.5), [(.42, BRIDGE + .2), (.34, BRIDGE + 1.2), (.4, BRIDGE + 1.3), (.3, BRIDGE + 1.75), (.05, BRIDGE + 1.9)], 14, DARK)
    for x, q, h, size in ((5.2, -41.8, STEP + .2, .7), (-5.2, -41.8, STEP + .2, .7), (4.6, -27.6, BRIDGE + .2, .5), (8.9, -30, BLOCK + .2, .6), (-8.9, -30, BLOCK + .2, .6)):
        cowl(x, q, h, size)


def funnel():
    """Very tall, square, tapering, its top black; rungs up one side, a gallery under the black, pipes in its mouth."""
    corner = lambda t: np.array([(-(2.75 - .45 * t), -45.8 - 1.5 * t), (2.75 - .45 * t, -45.8 - 1.5 * t), (2.75 - .45 * t, -55.6 + .8 * t), (-(2.75 - .45 * t), -55.6 + .8 * t)])
    ring_ = lambda t: at(*corner(t).T, POOP + (FUNNEL - POOP) * t)
    ts = np.linspace(0, .8, 7)
    for k in range(4):
        rows = np.array([ring_(t)[[k, (k + 1) % 4]] for t in ts])
        n = 4
        q = np.linspace(0, 1, n)[None, :, None]
        p = rows[:, :1] * (1 - q) + rows[:, 1:] * q
        wide = np.linalg.norm(rows[:, 1] - rows[:, 0], axis=1)[:, None]
        u = 5 + (q[..., 0] - .5) * wide
        uv = np.stack([u / GEAR_LONG, np.repeat((ts / .8)[:, None], n, 1)], -1)
        net(p, uv, 'gear_', away=(0, 50, 30), crease=20)
    skin([ring_(t) for t in (.8, .9, 1)], BLACK, away=(0, 50, 40), crease=20)
    c = ring_(1).mean(0)
    skin([ring_(1), c + (ring_(1) - c) * .90, c + (ring_(.97) - ring_(1).mean(0)) * (.90, .90, 1)], BLACK, toward=(0, 50, 900), crease=20)
    put(c + (ring_(.97) - c) * (.92, .92, 1), [(0, 1, 2, 3)], 'char', toward=(0, 50, 900))
    for t, d in ((.8, .16), (.40, .10), (.985, .12)):                         # hoops round it
        a = ring_(t)
        m = a.mean(0)
        wide = m + (a - m) * (1 + d / np.abs(a - m)[:, :2].min())
        loft([wide - (0, 0, .13), wide + (0, 0, .13)], DARK, crease=20)
    a = ring_(.74)
    m = a.mean(0)
    wide = m + (a - m) * (1.42, 1.22, 1)
    loft([wide - (0, 0, .06), wide + (0, 0, .06)], DARK, crease=20)           # the gallery
    railing([*wide, wide[0]], 1.05, 3, 1.4, DARK, .03)
    for x, q, h, k in ((-.9, -49.4, 1.6, .42), (.9, -49.4, 1.1, .42), (0, -52.4, 1.9, .55), (.2, -47.9, .8, .22)):
        turned_shaft((x, -q), [(k, FUNNEL - 1), (k, FUNNEL + h), (k * .84, FUNNEL + h), (k * .8, FUNNEL)], 14, 'char', end=False, crease=30)
    foot, head = (ring_(t)[[1, 2]].mean(0) + (.16, 0, 0) for t in (0, .74))
    ladder(foot, head, (1, 0, .02), DARK, .5, .36, .02)
    for v in (-1, 1):                                                         # grilles low on its sides
        with On(at(v * 2.72, -50.6, POOP + 11.0), (0, v, 0), (0, 0, 1)):
            for i in range(9):
                box((0, -.9 + i * .22, .02), (1.5, .07, .07), DARK, turned(x=35), .01)
    for x in (-1.5, 1.5):                                                     # steam pipes up its after side
        a, b = at(x, -55.75, UPPER), at(x * .8, -55.2, FUNNEL - .4)
        pipe([a, b, b + (0, 0, 1.6)], .13, OLD, 8, .1)


def openings():
    """Windows and doors in the walls that stand free."""
    blocks = [(11.2, -74, -48, FLOOR, POOP, 4.4), (7.2, -60, -44, POOP, UPPER, 0), (11.6, -49, -36, FLOOR, STEP, 0), (11.4, -37, -20, FLOOR, BLOCK, 0), (6.8, -35.5, -18.8, BLOCK, BRIDGE, 0)]
    rows = (((17.0, 3.3), (19.75, 1.55)), ((23.1, 2.6), (27.5, 2.0)), ((17.0, 2.9), (20.1, 1.9)), ((17.0, 2.6), (20.1, 1.7), (23.1, 1.7), (26.1, 1.7)), ((29.7, 2.3),))
    held = LEVEL[0]
    for k, (x, s0, s1, h0, h1, cut) in enumerate(blocks):
        loop = np.array(oblong(x, s0, s1, cut), float)
        hidden = lambda p, h: any(i != k and abs(p[0]) < b[0] + .1 and b[1] - .1 < p[1] < b[2] + .1 and b[3] - .3 < h < b[4] + .3 for i, b in enumerate(blocks)) or (abs(p[0]) < 3.2 and -57 < p[1] < -44.5 and h > POOP and k != 4)
        for a, b in zip(loop, np.roll(loop, -1, 0)):
            long = np.linalg.norm(b - a)
            way = (b - a) / long
            for h, each in rows[k]:
                n = int((long - 1.4) / each)
                for i in range(n):
                    t = long / 2 + (i - (n - 1) / 2) * each
                    if not hidden(a + way * t, h) and PICK.random() < .94:
                        with on_wall(a, b, t, h):
                            if k == 0 and h < 18:
                                porthole((0, 0), .24)
                            else:
                                pane(.66, .72, glass='glass_dark' if PICK.random() < .9 else 'rust_brown')
            for t, h in ((long * .28, h0 + .32), (long * .72, h0 + .32)) if long > 8 else ():
                if not hidden(a + way * t, h + 1) and not hidden(a + way * (t + 1), h + 1):
                    with on_wall(a, b, t + .83, h):
                        door_((0, 1.02), 'steel_rusty' if PICK.random() < .6 else RUST)
            if k == 4:                                                        # the band of windows of the bridge
                n = int((long - .8) / 1.42)
                for i in range(n):
                    with on_wall(a, b, long / 2 + (i - (n - 1) / 2) * 1.42, 33.2):
                        big_window(1.12, 1.25, 0)()
    LEVEL[0] = held


def boat(x, s, h, m):
    """A lifeboat under its cover, held by two bent arms over her side."""
    mark, long = len(PARTS), 3.9
    outer, cover = [], []
    for t in np.linspace(-1, 1, 15):
        w = 1.12 * (1 - abs(t) ** 2.6) + .03
        keel, gun = -.02 + .22 * abs(t) ** 3, 1.02 + .26 * t * t
        a = np.linspace(-math.pi / 2, math.pi / 2, 11)
        outer.append([(w * np.sign(q) * abs(math.sin(q)) ** .8, t * long, keel + (gun - keel) * (1 - math.cos(q)) ** .85) for q in a])
        cover.append([(w * u * 1.02, t * long, gun + .02 + .34 * (1 - u * u) * (1 - abs(t) ** 4)) for u in np.linspace(-1, 1, 7)])
    outer, cover = np.array(outer), np.array(cover)
    skin(outer, PALE, away=(0, 0, .75), around=False, crease=50)
    skin(cover, 'cloth_dark', toward=(0, 0, 60), around=False, crease=60)
    for e in (0, -1):
        tube(outer[:, e] + (0, 0, .02), .045, 'wood_dark', 6)
    for k in (3, 5, 7, 9, 11):
        tube(cover[k] + (0, 0, .015), .014, 'rope', 4)
    tilt = turned(x=3 * m, y=-4 * m)
    for i in range(mark, len(PARTS)):
        p, *rest = PARTS[i]
        PARTS[i] = (p @ tilt.T + at(x, s, h + 1.0), *rest)
    for e in (-1, 1):
        q = s + e * 2.9
        arm = [at(x - m * 1.5, q, h), at(x - m * 1.5, q, h + 2.6), at(x - m * 1.1, q, h + 3.5), at(x, q, h + 3.8)]
        tube(curve(arm, .3), .12, DARK, 8)
        solid(x - m * 1.5 - .25, x - m * 1.5 + .25, q - .25, q + .25, h - .05, h + .25, DARK, .03)
        tube([arm[-1], at(x, q, h + 2.35)], .03, 'rope', 5)
        solid(x - .5, x + .5, q - .1, q + .1, h - .02, h + .95, 'wood_dark', .03)


def davit(x):
    """One of the two bent arms that hold the boat over the stern."""
    q = [at(x, -69.0, POOP + .2), at(x, -69.0, POOP + 4.3), at(x, -73.6, POOP + 6.0), at(x, -73.7, POOP + 3.9)]
    pipe(q, .19, DARK, 8, .22)
    beam(at(x, -66.0, POOP + .2), at(x, -69.0, POOP + 3.4), .24, .24, DARK, kind='box')
    beam(at(x, -69, POOP + 2.6), at(x, -73.6, POOP + 1.6), .2, .2, DARK, kind='box')


def cowl(x, s, h, r):
    """A ventilator with its mouth to the bow."""
    turned_shaft((x, -s), [(r * 1.15, h), (r, h + .1), (r, h + 1.7)], 14, 'house_', end=False)
    a = np.radians(np.linspace(0, 88, 7))
    pts = [at(x, s + r * 1.5 * (1 - math.cos(q)), h + 1.7 + r * 1.5 * math.sin(q)) for q in a]
    tube([pts[0] - (0, 0, .1), *pts, pts[-1] + (0, -r * .9, 0)], [r] * 5 + [r * 1.1, r * 1.3, r * 1.5, r * 1.6], 'house_', 14)


# ---------------------------------------------------------------------------------------------------------------------
# The cargo gear.
# ---------------------------------------------------------------------------------------------------------------------

def post(x, s, h0, h1, r, material=GREY, cap=True):
    """A kingpost: a steel tube in lengths, with a cap like an arrow's head."""
    top_ = h1 - .9 if cap else h1
    turned_shaft((x, -s), [(r * 1.5, h0), (r * 1.5, h0 + .25), (r * 1.08, h0 + .4), (r, h0 + (top_ - h0) * .5), (r * .98, h0 + (top_ - h0) * .5 + .02), (r * .8, top_)], 14, material, crease=30)
    if cap:
        turned_shaft((x, -s), [(.10, top_), (.80, top_ + .06), (.80, top_ + .14), (.12, top_ + .62), (.05, h1)], 12, material, crease=30)


def frame_of(a, b, up=(0, 0, 1)):
    """A frame at a whose z runs to b."""
    way = np.asarray(b, float) - a
    way /= np.linalg.norm(way)
    side_ = np.cross(up, way)
    if np.linalg.norm(side_) < .05:
        side_ = np.cross((0, 1., 0), way)
    side_ /= np.linalg.norm(side_)
    return On(np.asarray(a, float), side_, np.cross(way, side_))


def tackle(centre, toward, size, material=DARK):
    """A big square block with its flanges and wheels, the ropes running to the given side."""
    held, LEVEL[0] = LEVEL[0], 0 if size > 1.5 else 3
    with frame_of(centre, toward):
        k = size
        box((0, 0, 0), (.34 * k, .42 * k, .50 * k), material, chamfer=.04 * k)
        for v in (-1, 1):
            box((0, v * .47 * k, .10 * k), (.46 * k, .05 * k, .82 * k), material, chamfer=.02 * k)
            box((0, v * .40 * k, .84 * k), (.46 * k, .12 * k, .06 * k), material, chamfer=.02 * k)
        with On((-.0, 0, .28 * k), (0, 1, 0), (0, 0, 1)):
            turned_shaft((0, 0), [(.12 * k, -.44 * k), (.12 * k, .44 * k)], 10 if size > 1.5 else 6, 'steel_rusty', start=True)
        tube([(0, 0, -.5 * k), (0, 0, -.95 * k)], .08 * k, material, 6)
    LEVEL[0] = held


def falls(a, b, count, gap, r=.035, material='steel_dark'):
    """Ropes that run side by side between two blocks."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    way = (b - a) / np.linalg.norm(b - a)
    side_ = np.cross(way, (0, 1., 0) if abs(way[1]) < .8 else (1., 0, 0))
    side_ /= np.linalg.norm(side_)
    for i in range(count):
        o = side_ * (i - (count - 1) / 2) * gap
        tube([a + o, b + o], r, material, 4)


def stay(a, b, size=.7, near=.2, far=.72, r=.035):
    """A stay with a block near each end and the falls between them."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    p, q = a + (b - a) * near, a + (b - a) * far
    tube([a, p], r * 1.3, DARK, 5)
    tube([q, b], r * 1.3, DARK, 5)
    tackle(p, q, size)
    tackle(q, p, size)
    falls(p, q, 3, .16 * size, r)


def boom(heel, head, r, claw=True, material=GREY):
    """A derrick boom, thickest in its middle, with a goose neck at its heel and a fitting at its head."""
    heel, head = np.asarray(heel, float), np.asarray(head, float)
    ts = (0, .08, .35, .65, .93, 1)
    tube([heel + (head - heel) * t for t in ts], [r * k for k in (.55, .75, 1, 1, .72, .6)], material, 10)
    with frame_of(head, head + (head - heel)):
        box((0, 0, -.1), (r * 1.1, r * 1.5, r * 1.3), DARK, chamfer=.03)
        if claw:
            for v in (-1, 1):
                box((0, v * r * 1.3, r * 1.6), (r * .35, r * .3, r * 1.6), DARK, turned(x=-16 * v), .02)


def heavy(m, s):
    """One of the two heavy booms: a tapering box girder that stands at an angle over the ship's side."""
    foot, head = at(m * 3.2, s, 20.2), at(m * 12.5, s + .2, 41.4)
    way = (head - foot) / np.linalg.norm(head - foot)
    side_ = np.array([0, -1., 0])
    n = np.cross(way, side_)
    size = lambda t: float(line(t, (0, .6), (.12, 1.0), (.6, .95), (1, .6)))
    girder([[foot + (head - foot) * t + side_ * u * size(t) * .62 + n * v * size(t) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for t in (0, .12, .6, 1)])
    solid(m * 3.2 - 1, m * 3.2 + 1, s - 1.2, s + 1.2, 18.0, 20.4, DARK, .1)
    with On(foot, side_, n):                                                  # bands with lugs, and the claw at its head; out of this frame runs up the boom
        long = np.linalg.norm(head - foot) * (1 if np.cross(side_, n) @ way > 0 else -1)
        for t in (.24, .46, .82):
            box((0, 0, long * t), (size(t) * .72, size(t) * 1.12, .2), DARK, chamfer=.04)
        k = np.sign(long)
        box((0, 0, long + .2 * k), (.6, 1.0, .5), DARK, chamfer=.05)
        for v in (-1, 1):
            box((0, v * .85, long + 1.3 * k), (.5, .22, .95), DARK, turned(x=-12 * v * k), .05)
            box((0, v * 1.15, long + 2.2 * k), (.45, .55, .2), DARK, turned(x=-20 * v * k), .05)
    # its short arm, which leans inward and holds the topping blocks away from it
    for t, reach, rise in ((.70, 3.4, 3.2), (.52, 2.8, 1.9)):
        q = foot + (head - foot) * t
        e = q + np.array([-m * reach, 0, rise])
        strut(q, e, .5, .5)
        box(e + np.array([0, 0, .15]), (1.35, .55, .20), DARK, turned(y=m * 10), .05)
        box(e + np.array([-m * .95, 0, .5]), (.42, .45, .22), DARK, turned(y=m * 30), .05)
    return head


def main_mast(s=12.):
    """The great post amidships: twin horns on its top, a yoke with a square block to each side, and the falls to the heavy booms."""
    solid(-5.2, 5.2, s - 4.4, s + 7.4, FLOOR, 18.6, 'house_', .06)            # the winch house it stands in
    solid(-5.6, 5.6, s - 4.8, s + 7.8, 18.6, 18.85, 'deck_', .05)
    size = lambda h: float(line(h, (19, 1.1), (50, .72)))
    girder([at(np.array((-1, 1, 1, -1)) * size(h), s + np.array((-1, -1, 1, 1)) * size(h), h) for h in (18.6, 28, 40, 49.6)])
    for h in (21.5, 26.2, 31.0, 36.0, 41.0):
        w = size(h) + .13
        solid(-w, w, s - w, s + w, h - .22, h + .22, DARK, .05)
    solid(-1.1, 1.1, s - 1, s + 1, 43.4, 47.0, DARK, .08)
    solid(-1.7, 1.7, s - .55, s + .55, 47.4, 48.6, DARK, .08)
    for m in (-1, 1):
        solid(m * .62, m * 1.05, s - .45, s + .45, 48.5, 51.6, DARK, .05)     # the horns
        solid(m * .52, m * 1.10, s - .6, s + .6, 51.4, 54.2, DARK, .08)
        yoke = [at(m * 1.6, s, 48.8), at(m * 5.6, s, 47.6), at(m * 5.6, s, 44.6), at(m * 1.6, s, 45.6)]
        for a, b in zip(yoke, yoke[1:] + yoke[:1]):
            tube([a, b], .12, DARK, 6)
        near, far = at(m * 6.2, s, 46.1), at(m * 13.4, s + 4.2, 43.6)
        tackle(near, far, 2.6)
        tackle(far, near, 2.6)
        for y, z in ((-.42, .2), (.42, .2), (-.16, -.2), (.16, -.2)):
            tube([near + (0, y, z), far + (0, y, z)], .06, DARK, 5)
        heavy(m, s + 5.)
        strut(at(m * 1, s, 27.6), at(m * 8.2, s, 27.6), .7, .7)                                # the cross trees
        box(at(m * 8.2, s, 27.6), (.5, .6, .7), DARK, chamfer=.05)
        strut(at(m * 8.0, s, 27.4), at(m * 4.8, s, 18.8), .42, .42)
        tube([at(m * .9, s, 41), at(m * 8.2, s, 28.3)], .055, DARK, 5)
        tube([at(m * .8, s, 47), at(m * 12.9, s - 14, DECK)], .05, DARK, 5)
        tube([at(m * .8, s, 47), at(m * 12.9, s + 13, DECK)], .05, DARK, 5)


def cargo_gear():
    main_mast()
    for m, tall in ((-1, 44.), (1, 41.5)):                                    # before the house
        post(m * 7.4, -15.6, FLOOR, tall, .42)
        head = at(m * 5.6, 2.5, 30 + m)
        boom(at(m * 7.4, -15.0, 18.4), head, .27)
        stay(at(m * 7.4, -15.4, tall - 1.6), head, .65)
    post(0, 27.6, FLOOR, 47., .46)                                            # before the heavy booms
    boom(at(0, 28.3, 18.8), at(0, 41, 33.5), .27)
    stay(at(0, 27.9, 45.2), at(0, 41, 33.5), .65)
    solid(-2.6, 2.6, 25.8, 29.4, FLOOR, 18.0, 'house_', .06)
    for m, tall in ((-1, 37.0), (1, 39.4)):                                   # between the forward hatches
        post(m * 8.2, 40, FLOOR, tall, .36)
        for way, reach, high in ((1, 12, 31), (-1, 10, 27.5)):
            head = at(m * 6.4, 40 + way * reach, high)
            boom(at(m * 8.2, 40 + way * .55, 18.0), head, .23)
            stay(at(m * 8.2, 40 + way * .3, tall - 1.4), head, .55)
    solid(-9.6, 9.6, 38.2, 41.8, FLOOR, 17.8, 'house_', .06)
    solid(-9.9, 9.9, 37.9, 42.1, 17.8, 18.0, 'deck_', .05)
    gantry()


def gantry(s=67.):
    """The mast on the forecastle: a square post with a cross head, two tall poles through its ends, splayed legs and side davits."""
    solid(-4.4, 4.4, s - 2.4, s + 2.4, FORE, 20.8, 'house_', .06)
    solid(-4.7, 4.7, s - 2.7, s + 2.7, 20.8, 21.0, 'deck_', .05)
    girder([at(np.array((-1, 1, 1, -1)) * w, s + np.array((-1, -1, 1, 1)) * w, h) for h, w in ((20.8, 1.1), (32, .95), (42.0, .85))])
    loft([at(x, s + np.array((-1, 1, 1, -1)) * d, np.array((41.0, 41.0, h + 3.6, h + 3.6)) - (abs(x) > 4) * np.array((-.35, -.35, 0, 0))) for x, d, h in ((-5.4, .5, 38.4), (-4.4, .55, 38.6), (-1.1, .85, 39.1), (1.1, .85, 39.1), (4.4, .55, 38.6), (5.4, .5, 38.4))], DARK, crease=20)
    solid(-5.2, 5.2, s - .8, s + .8, 29.4, 30.5, DARK, .08)
    for m in (-1, 1):
        tube([at(m * 4.7, s, 29.4), at(m * 4.7, s, 40), at(m * 4.7, s, 55)], [.40, .35, .18], GREY, 12)
        turned_shaft((m * 4.7, -s), [(.12, 54.9), (.62, 55.0), (.12, 55.7), (.03, 56.4)], 10, DARK)
        strut(at(m * 4.4, s, 29.8), at(m * 8.4, s, FORE + .1), .75, .75)
        strut(at(m * 1.3, s, 23.8), at(m * 4.5, s, 29.6), .5, .5)
        stay(at(m * .9, s, 37.6), at(m * 9.8, s, 29.4), .85, .28, .70, .06)
        strut(at(m * 9.0, s, FORE), at(m * 9.8, s, 29.0), .55, .55)
        for v in (-1, 1):
            box(at(m * 9.8 + v * .62, s, 29.7), (.18, .4, .75), DARK, turned(y=14 * v), .04)
        box(at(m * 9.8, s, 29.0), (.85, .45, .22), DARK, chamfer=.04)
        post(m * 2.9, s + 6, FORE, 31.5, .16, DARK)
    solid(.8, 3.8, s - .22, s + .22, 38.2, 38.6, DARK, .04)
    solid(10.2, 12.4, s + 1.0, s + 1.5, FORE, 26.0, DARK, .05)
    for h in (33.0, 36.5):
        solid(-1.12, 1.12, s - 1.12, s + 1.12, h - .2, h + .2, DARK, .05)


def hatches():
    """The cargo hatches: a high coaming with ribs and cleats, and covers: steel panels with stencils, or planks."""
    for k, (s0, s1) in enumerate(((-12.5, -2.2), (-1.2, 6.6), (30.6, 37.2), (43, 56))):
        solid(-6.4, 6.4, s0, s1, FLOOR, 16.8, 'house_', .06)
        solid(-6.65, 6.65, s0 - .25, s1 + .25, 16.62, 16.84, RUST, .05)
        for m in (-1, 1):
            for q in np.arange(s0 + .6, s1 - .3, 1.3):
                solid(m * 6.4, m * 6.62, q - .05, q + .05, FLOOR, 16.65, DARK, .02)
        for q in (s0 - .11, s1 + .11):
            for x in np.arange(-5.6, 5.7, 1.4):
                solid(x - .05, x + .05, q - .11, q + .11, FLOOR, 16.65, DARK, .02)
        lift, rim = 17.12, 6.2
        box_ = TIMBER if k % 2 else (COVERS_AT[0] + .02, COVERS_AT[1] - .02, 10.26 * (k // 2) + .02, 10.24 * (k // 2) + 10.2)
        a, b = s0 + .15, s1 - .15
        on_sheet([at(rim, a, lift), at(rim, b, lift), at(-rim, b, lift), at(-rim, a, lift)] if k % 2 else [at(rim, a, lift), at(-rim, a, lift), at(-rim, b, lift), at(rim, b, lift)], box_, toward=(0, -(a + b) / 2, 900))
        rim_ = [at(-rim, a, 0), at(rim, a, 0), at(rim, b, 0), at(-rim, b, 0)]
        skin([np.array(rim_) + (0, 0, h) for h in (16.8, lift)], 'wood_dark' if k % 2 else OLD, away=(0, -(a + b) / 2, 16.9), crease=20)
        if k % 2:                                                             # battens across the planks, one plank lifted off
            for q in np.linspace(a + .8, b - .8, 5):
                solid(-6.3, 6.3, q - .07, q + .07, lift - .01, lift + .05, DARK, .015)
            for x, q, t in ((3.4, a + 2.3, 14), (3.0, a + 2.7, -4)):
                box(at(x, q, lift + .10 + .07 * (t < 0)), (2.1, .15, .045), 'wood', turned(z=t), .012)
        else:                                                                 # lifting eyes and the joints between the panels
            for x in np.linspace(-rim, rim, 6)[1:-1]:
                solid(x - .09, x + .09, a, b, lift - .01, lift + .07, OLD, .02)
            for x in np.linspace(-rim, rim, 6)[:-1] + 1.24:
                for q in (a + .7, b - .7):
                    t = np.linspace(0, np.pi, 6)
                    tube(at(x + .16 * np.cos(t), q, lift + .18 * np.sin(t)), .03, DARK, 5)
    for m in (-1, 1):                                                         # warning paint along the ways
        for a, b in ((-13, 7), (30, 57)):
            for q in np.arange(a, b, 6.3):
                on_sheet([at(m * 9.2, q, 15.36), at(m * 9.2, min(q + 6.3, b), 15.36), at(m * 9.55, min(q + 6.3, b), 15.36), at(m * 9.55, q, 15.36)], (STRIPES[0], STRIPES[0] + min(6.3, b - q), STRIPES[2] + .1, STRIPES[2] + .45), toward=(0, -q, 900))


def deck_things():
    """What makes a deck a place of work: winches, bollards, ropes, ventilators, lockers, pipes."""
    f = FLOOR + .16
    for m in (-1, 1):
        for q in (8.6, 18.4):
            winch(m * 7.6, -q, f, math.pi / 2 * (1 if q < 10 else -1), 1.15)
        winch(m * 3.0, -27.6, FLOOR + .2, math.pi / 2, .95) if m > 0 else winch(-4.6, -27.6, FLOOR + .2, math.pi / 2, .95)
        winch(m * 5.6, -40., 18.0, 0, .95)
        winch(m * 5.4, 15.6, f, 0, 1.0)
        for q in (-44, -24, -3, 24.5, 48, 57):
            if q > -20 or q == -44:
                bollards(m * 11.8, -q, f - .12, math.pi / 2, 1.05)
        for q in (-88, -80.5):
            bollards(m * (5.4 if q < -85 else 8.6), -q, f - .12, math.pi / 2 - .5 * m, 1.1)
        for q in (-15, 9, 28.5, 41):
            fairlead(m * 12.75, -q, f - .1)
        for q, k in ((5.0, .5), (24, .42), (38.6, .5), (-17.2, .55)):
            cowl(m * 10.4, q, FLOOR + .2, k)
        for q, w in ((-8.8, .8), (34., .7), (52, .9)):
            solid(m * 10.9, m * 12.0, q - w, q + w, f - .05, f + .95, OLD if q > 0 else RUST, .05)
            solid(m * 10.85, m * 12.05, q - w - .05, q + w + .05, f + .95, f + 1.02, DARK, .03)
        for r_, x, colour in ((.16, 8.35, 'rust_brown'), (.11, 8.75, OLD)):                 # pipes along her deck
            pipe([at(m * x, -13, f + .45), at(m * x, 6.2, f + .45), at(m * x, 6.2, f + 1.6), at(m * x, 21, f + 1.6), at(m * x, 21, f + .45), at(m * x, 58, f + .45)], r_, colour, 8, .4, 3)
            for q in np.arange(-11, 58, 4.6):
                if not 5 < q < 22:
                    solid(m * x - .24, m * x + .24, q - .06, q + .06, f - .1, f + .45 - r_, DARK, .02)
                    flange(at(m * x, q + 1.7, f + .45), (0, 1, 0), r_ - .01, r_ + .09, .09, DARK, 10, 0)
        coil_of_rope((m * 10.4, -21), f - .08, .85)
        coil_of_rope((m * 7.4, 84.5), f - .08, .8)
        ladder(at(m * 8.2, 39.6, 18), at(m * 8.2, 39.55, 35), at(0, -1, 0), DARK, .45, .36, .02)
    for x, q, t, paint_ in ((9.9, 1.2, 0, 'gun_red'), (10.5, 1.5, 0, OLD), (10.1, 2.0, 0, 'rust_brown'), (-9.9, 55.0, 0, OLD), (-10.5, 54.6, 0, 'gun_red'), (-10.9, -10.4, 0, 'rust_brown')):
        drum((x, -q, f - .08), paint_)
    ladder(at(0, 13.2, 18.8), at(0, 13.0, 46), at(0, 1, 0), DARK, .5, .36, .02)
    ladder(at(0, 65.9, 21), at(0, 66.05, 41), at(0, -1, 0), DARK, .5, .36, .02)
    # hooks and slings under the booms
    for head, low in (((-5.6, 2.5, 29), 20.5), ((5.6, 2.5, 31), 18.8), ((0, 41, 33.5), 21.5), ((-6.4, 52, 31), 19.0), ((6.4, 52, 31), 22.4), ((12.5, 17.2, 41.4), 24.0), ((-12.5, 17.2, 41.4), 27.0)):
        big = abs(head[0]) > 10
        a, b = at(*head), at(head[0], head[1], low)
        falls(a, b, 4 if big else 2, .22, .04 if big else .03)
        solid(head[0] - .28, head[0] + .28, head[1] - .16, head[1] + .16, low - .7, low, DARK, .05)
        t = np.linspace(-.5, 3.9, 10)
        tube(at(head[0] + .26 * np.sin(t), head[1], low - 1.0 + .26 * np.cos(t)), .07, DARK, 6)


def forecastle():
    """The windlass with the chains, rollers for the ropes, and the holes in the bulwark that ropes go through."""
    q, f = 75.2, FORE + .18
    winch(0, -q, f, 0, 1.5)
    for m in (-1, 1):
        x = m * 2.4
        turned_part(at(m * 2.05, q, f + 1.08), (m, 0, 0), [(.74, 0), (.74, .12), (.48, .22), (.43, .34), (.48, .46), (.74, .55), (.74, .67)], 'steel_rusty', 20)
        run_ = [at(x, q - 1.1, f + .06), at(x, q - .5, f + .7), at(x, q + .06, f + 1.60), at(x, q + .9, f + 1.2), at(x * 1.02, q + 1.7, f + .45), at(x * 1.1, q + 2.6, f + .12)]
        chain(curve(run_, .08), .27, 'rust_dark')
        for k in (q - 1.3, q + 2.8):
            turned_shaft((x * (1.1 if k > q else 1), -k), [(.55, f - .1), (.55, f + .10), (.42, f + .16), (.33, f + .08)], 18, DARK, end=False)
            turned_shaft((x * (1.1 if k > q else 1), -k), [(.36, f + .05), (.1, f + .052)], 16, 'char')
        bollards(m * 9.6, -69.5, f - .1, .9 * m, 1.2)
        bollards(m * 5.0, -80.5, f - .1, .6 * m, 1.1)
        cowl(m * 5.6, 71, f - .05, .45)
        coil_of_rope((m * 7.3, -72.6), f - .1, .8)
        for a in (70.5, 74.5, 79.0, 84.0):                                    # holes in the bulwark, seen from ahead
            h = float(top(a)) - .75
            with side_frame(a, h, m):
                loft([np.c_[rounded(1.15 + d, .62 + d, .28 + d / 2, 4), np.full(20, z)] for d, z in ((.34, -.03), (.28, .10), (.06, .12), (0, .02))], 'steel', False, False, crease=40)
                put(np.c_[rounded(1.15, .62, .28, 4), np.full(20, .022)], [tuple(range(20))], 'char', toward=(0, 0, 60))
    solid(-1.2, 1.2, 79.4, 81.2, FORE, FORE + 1.1, OLD, .06)
    tube([at(0, 88.6, FORE), at(0, 89.0, 26.4)], [.09, .05], DARK, 8)
    put([at(x, q, h) for back, x in ((.9, .42), (.9, -.42), (.12, 0)) for h in (FORE - .1, 21.98) for q in (float(stem(h)) - back,)], [(0, 1, 3, 2), (1, 5, 3), (0, 2, 4)], OLD, toward=(0, 0, 19))
    put([at(.5, 90.5, 22.04), at(-.5, 90.5, 22.04), at(0, 91.5, 22.04)], [(0, 1, 2)], DARK, toward=(0, -90, 900))


def lights():
    """Her lamps, most of them still burning."""
    red, green = (1., .10, .06), (.12, 1., .35)
    tube([at(0, 67, 42.4), at(0, 67, 45.62)], [.16, .10], DARK, 8)
    ships_light('mast_light_1', at(0, 67, 45.6), size=1.8)
    ships_light('mast_light_2', at(0, 12, 48.65), size=1.8)
    ships_light('mast_light_3', at(0, -40.2, 53.9), size=1.6)
    ships_light('mast_light_4', at(-3.2, -23.6, 53.4), size=1.4)
    for m, name, colour, tint in ((-1, 'side_light_starboard', 'lamp_glow.green', green), (1, 'side_light_port', 'lamp_glow.red', red)):
        solid(m * 13.3, m * 14.1, -21.1, -20.2, BLOCK + 1.95, BLOCK + 2.05, DARK, .02)
        solid(m * 13.3, m * 13.36, -21.1, -20.0, BLOCK + 2.0, BLOCK + 2.9, BLACK, .01)
        ships_light(name, at(m * 13.75, -20.6, BLOCK + 2.07), colour, tint, 1.5)
    tube([at(0, TIP + .7, FLOOR), at(0, TIP + .7, DECK + 2.6)], .06, DARK, 8)
    ships_light('stern_light', at(0, TIP + .7, DECK + 2.6), size=1.5)
    for x, q, h in ((-5.0, 7.7, 18.85), (5.0, 7.7, 18.85), (-7.2, -19.2, BRIDGE + .3), (7.2, -19.2, BRIDGE + .3)):
        lamp_stand(at(x, q, h))


# ---------------------------------------------------------------------------------------------------------------------
# Under the counter.
# ---------------------------------------------------------------------------------------------------------------------

SCREW, SHAFT = -71.0, -8.0


def screw(radius=4.5):
    """Four broad paddles on a boss, each a twisted sheet with thickness."""
    with On(at(0, SCREW, SHAFT), (1, 0, 0), (0, 0, 1)):                       # out of this frame runs toward the bow
        turned_shaft((0, 0), [(.62, .95), (.70, .8), (.74, 0), (.62, -.7), (.36, -1.15), (.05, -1.35)][::-1], 28, 'copper_worn', crease=50)
        rs = .5 + (radius - .5) * np.sin(np.linspace(0, np.pi / 2, 16))
        for k in range(4):
            a0 = math.radians(90 * k + 20)
            faces = []
            for side_ in (1, -1):
                rows = []
                for r in rs:
                    t = (r - .5) / (radius - .5)
                    chord = line(t, (0, .6), (.2, 1.0), (.45, 1.75), (.7, 2.1), (.86, 1.85), (.95, 1.25), (1, .45))
                    pitch = math.radians(line(t, (0, 58), (1, 24)))
                    row = []
                    for u in np.linspace(-1, 1, 9):
                        c = u * chord + .5 * t * t
                        thick = side_ * (.13 * (1 - t) + .035) * math.sqrt(max(0, 1 - u * u) + .02)
                        arc, ahead = c * math.cos(pitch) - thick * math.sin(pitch), c * math.sin(pitch) + thick * math.cos(pitch)
                        a = a0 + arc / r if r > .9 else a0 + arc / .9
                        row.append((r * math.cos(a), r * math.sin(a), ahead - .15))
                    rows.append(row)
                faces.append(np.array(rows))
            for f, q in zip(faces, (1, -1)):
                p = f.reshape(-1, 3)
                n, m = f.shape[:2]
                quads = [(i * m + j, i * m + j + 1, (i + 1) * m + j + 1, (i + 1) * m + j) for i in range(n - 1) for j in range(m - 1)]
                put(p, quads if q > 0 else [g[::-1] for g in quads], 'copper_worn', crease=50)
            edge_ = np.concatenate([np.stack([faces[0][:, 0], faces[1][:, 0]], 1)[::1], np.stack([faces[0][-1], faces[1][-1]], 1)[1:], np.stack([faces[0][::-1, -1], faces[1][::-1, -1]], 1)[1:]])
            skin(edge_, 'copper_worn', away=tuple(rs.mean() * np.array((math.cos(a0), math.sin(a0), 0))), around=False)
    raised('screw', tuple(at(0, SCREW, SHAFT)))


def shaft_housing():
    """The boss of the hull that carries the shaft."""
    with On(at(0, SCREW, SHAFT), (1, 0, 0), (0, 0, 1)):
        turned_shaft((0, 0), [(.78, 1.0), (.86, 1.1), (.95, 2.6), (1.25, 5.2), (1.5, 9.5), (1.1, 14.)], 28, 'plating', start=True, crease=50)


def rudder():
    """A tall plate rudder on a heavy stock, seen under the counter."""
    turned_shaft((0, 76.6), [(.6, 5.4), (.6, 1.8), (.8, 1.7), (.8, .9), (.6, .8), (.55, -10.4)][::-1], 20, RUST, crease=30)
    outline = [(-76.6, 1.5), (-79.8, .9), (-81.2, -3.0), (-81.4, -9.8), (-80.4, -11.0), (-76.4, -11.0)]
    q = np.array(outline)
    for m in (-1, 1):
        c = q.mean(0)
        p = np.concatenate([[at(m * .42, *c)], [at(m * (.40 if a > -77 else .08), a, h) for a, h in outline]])
        n = len(outline)
        put(p, [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)], RUST, toward=(m * 900, 80, 0), crease=35)
    skin([[at(m * (.40 if a > -77 else .08), a, h) for a, h in outline] for m in (-1, 1)], RUST, away=tuple(at(0, *q.mean(0))), crease=30)
    raised('rudder', tuple(at(0, -76.6, -4)))


# ---------------------------------------------------------------------------------------------------------------------
# The cut-out: outline first.
# ---------------------------------------------------------------------------------------------------------------------

def cut_out(views, asked):
    """Draws the ship in plain black before white, straight from the parts."""
    black = bpy.data.materials.new('black')
    black.use_nodes = True
    tree = black.node_tree
    glow = tree.nodes.new('ShaderNodeEmission')
    glow.inputs[0].default_value = (0, 0, 0, 1)
    tree.links.new(glow.outputs[0], tree.nodes['Material Output'].inputs[0])
    count = 0
    for node in NODES:
        for p, f, *_ in node['parts']:
            mesh = bpy.data.meshes.new('part')
            mesh.from_pydata(np.asarray(p).tolist(), [], f)
            mesh.materials.append(black)
            count += sum(len(q) - 2 for q in f)
            bpy.context.collection.objects.link(bpy.data.objects.new('part', mesh))
    print('TRIANGLES', count, flush=True)
    if 'under' not in asked:                                                  # the sea, a little darker than the sky
        mesh = bpy.data.meshes.new('sea')
        mesh.from_pydata([(-3e3, -3e3, 0), (3e3, -3e3, 0), (3e3, 3e3, 0), (-3e3, 3e3, 0)], [], [(0, 1, 2, 3)])
        grey = black.copy()
        next(n for n in grey.node_tree.nodes if n.type == 'EMISSION').inputs[0].default_value = (.55, .55, .55, 1)
        mesh.materials.append(grey)
        bpy.context.collection.objects.link(bpy.data.objects.new('sea', mesh))
    scene = bpy.context.scene
    scene.world = bpy.data.worlds.new('w')
    scene.world.use_nodes = True
    back = scene.world.node_tree.nodes['Background']
    back.inputs[0].default_value, back.inputs[1].default_value = (1, 1, 1, 1), 1
    scene.render.engine, scene.eevee.taa_render_samples = 'BLENDER_EEVEE', 16
    scene.view_settings.view_transform = 'Standard'
    scene.render.image_settings.file_format = 'JPEG'
    camera = bpy.data.objects.new('camera', bpy.data.cameras.new('camera'))
    bpy.context.collection.objects.link(camera)
    scene.camera = camera
    camera.data.sensor_fit, camera.data.clip_end = 'VERTICAL', 3000
    game = lambda p: Vector((p[0], -p[2], p[1]))
    for name in asked:
        eye, look, angle, size, *_ = views[name]
        camera.data.angle, camera.location = math.radians(angle), game(eye)
        camera.rotation_euler = (game(look) - game(eye)).to_track_quat('-Z', 'Y').to_euler()
        scene.render.resolution_x, scene.render.resolution_y = size
        scene.render.filepath = os.path.join(PICTURES, f'{TITLE}_{name}.jpg')
        bpy.ops.render.render(write_still=True)


VIEWS = {                                                                     # quarter: as the film's own camera must have stood
    'quarter': ((-106.9, 9.3, -252.), (-76.05, 9.8, -156.9), 21.5, (1706, 960), 'low'),
    'bow': ((1.0, 2.0, 205), (0, 26, 90), 25, (1706, 960), 'moon'),
    'deck': ((0, 21.0, 3.6), (0, 47.0, 12.5), 64, (1706, 960), 'moon'),
    'side': ((-330, 18, 0), (0, 18, 0), 20, WIDE, 'day'),
    'under': ((1.5, -11.6, -44), (0, -5.5, -74), 50, (1706, 960), 'deep'),
    'stern': ((-48, 8, -150), (0, 18, -70), 38, HD, 'west'),
    'plate': ((-34, 5, 30), (-13, 8.5, 8), 48, HD, 'west'),
    'house': ((-46, 34, -2), (0, 26, -45), 42, HD, 'west'),
    'over': ((-26, 46, 66), (0, 17, 20), 46, HD, 'day'),
    'fore': ((-13, 27, 50), (2, 19, 78), 55, HD, 'day'),
    'above': ((-4, 66, 28), (-4, 0, 28.01), 40, HD, 'day', (0, 0, 1)),
    'bowday': ((-36, 6, 128), (0, 16, 76), 40, HD, 'west'),
}


def weather(corners, n, kind, shade, worn, light):
    """Her side is darker in some places than in others, so that no field of plates repeats; soot lies behind the funnel."""
    s, h = -corners[..., 1], corners[..., 2]
    side_ = np.isin(kind, ('plating', 'house_', 'deck_'))[:, None]
    slow = noise3(corners * (1, 1, .7), 17.) * .8 + noise3(corners + 90, 6.) * .45
    streak = np.clip(noise3(np.stack([corners[..., 0], corners[..., 1], h * .10], -1), .9) * 1.3, 0, 1) * (np.abs(n[..., 2]) < .5)
    shade = np.where(side_, shade * np.clip(.86 + .42 * slow, .45, 1.) * (1 - .30 * streak), shade * (1 - .2 * streak))
    soot = np.clip(1 - np.abs(corners[..., 0]) / 7, 0, 1) * np.clip((-s - 50) / 12, 0, 1) * np.clip((h - 21) / 6, 0, 1)
    return shade * (1 - .3 * soot), worn


def main_():
    pipes_ = {}
    hull()
    shaft_housing()
    for m, name, drop in ((1, 'port', 2.6), (-1, 'starboard', 0.)):
        mark = len(PARTS)
        pipe_, foot = anchor(name, m, drop=drop)
        pipes_[name] = pipe_, PARTS[mark:], foot
        del PARTS[mark:]
    raised('hull')
    for name, (pipe_, iron, foot) in pipes_.items():
        PARTS.extend(pipe_)
        raised(f'hull_{name}_pipe')
        PARTS.extend(iron)
        raised(f'anchor_{name}', foot)
    decks()
    cargo_gear()
    hatches()
    deck_things()
    forecastle()
    for m in (-1, 1):                                                         # the wall below the forecastle
        with On(at(m * 5.4, BREAK - .01, FLOOR + .3), (-1, 0, 0), (0, 0, 1)):
            door_((0, 1.02), RUST)
            for x in (-3.4, -2.2, 2.2, 3.4):
                porthole((x, 1.55), .2)
            for x in (-6.2, 6.4):
                box((x, .7, .12), (.55, .62, .12), OLD, chamfer=.03)
        stairs(at(m * 10.6, BREAK - 2.2, FLOOR + .1), at(m * 10.6, BREAK - .1, FORE + .15), .9, DARK)
        railing([at(m * 9.8, BREAK + .15, FORE + .2), at(m * .4, BREAK + .15, FORE + .2)], 1.1, 3, 2.2, DARK, .034, 4, sides=3)
    raised('deck')
    house()
    lights()
    raised('house')
    raised('radar', radar(31.6, BRIDGE + .2))
    for name, place, glass, tint in LIGHTS:
        PARTS.extend(glass)
        raised(name, place, tint=lambda p, t=tint: np.broadcast_to(np.array(t), p.shape))
    screw()
    rudder()
    if 'cut' in ARGUMENTS:
        return cut_out(VIEWS, ARGUMENTS[ARGUMENTS.index('cut') + 1].split(','))
    finish(TITLE, 4.5, .16, weather, 20)
    GLOWS.update({'lamp_glow': ((1., .9, .7), 14.), 'lamp_glow.red': ((1., .06, .03), 9.), 'lamp_glow.green': ((.05, 1., .3), 6.)})
    SKIES.update({'low': ((2.4, .95, .22), (.80, .36, .16), (.16, .17, .26), .75, (.36, .055, 1.), (1., .55, .22), 5.0, .0),
                  'west': ((1.1, .55, .24), (.55, .36, .28), (.18, .22, .32), .8, (-.75, .30, .35), (1., .66, .38), 4.0, .1),
                  'moon': ((.10, .11, .30), (.07, .06, .22), (.03, .03, .10), 1.3, (-.5, .45, .8), (.45, .5, 1.), .5, 1.2)})
    photograph(TITLE, VIEWS)


main_()
