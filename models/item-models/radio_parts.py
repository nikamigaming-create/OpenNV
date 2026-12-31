"""Valves, condensers, resistors and what else sits on an old circuit card. Everything stands on the local xy, z up."""
from item_kit import *
from stuffs import *

CLEAR.update(valve_glass=((.80, .88, .86), .20, .05, 0., 0.), valve_glass_amber=((.95, .55, .22), .34, .06, 0., 0.),
             heater=((1., .50, .16), 1., .5, 0., 2.6), heater_bright=((1., .82, .52), 1., .5, 0., 5.),
             jewel_red=((.85, .06, .04), .85, .08, 0., .25), jewel_green=((.10, .62, .22), .85, .08, 0., .2), jewel_amber=((1., .52, .06), .9, .1, 0., 1.4))


def socket(r, high=.7):
    lathe([(r * 1.22, 0), (r * 1.22, high * .7), (r * 1.12, high), (r * .8, high)], 'bakelite', 18, 35, False, False)
    for s in (-1, 1):
        slab([rounded(r * .9, r * .7, r * .25, 2, (s * r * 1.45, 0))], 0, .14, 'tin', .03, bottom=False)
        screw((s * r * 1.62, 0, .14), r=r * .14 + .05, high=.1, sides=8)


def contact(x, y, long, wide, z, up=1):
    """A flat strip of gold on the card's edge."""
    c, h = .03, .035 * up
    a = np.array([(-wide, -long, 0), (wide, -long, 0), (wide, long, 0), (-wide, long, 0), (-wide + c, -long + c, h), (wide - c, -long + c, h), (wide - c, long - c, h), (-wide + c, long - c, h)]) + (x, y, z)
    f = [(4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    put(a, f if up > 0 else [(7, 6, 5, 4)], 'gold', 20)


def valve(r, high, glow='heater', glass='valve_glass', cap=False, base='bakelite', getter=.30, sides=20, inside='anode', shoulder=.0):
    """A radio valve: base, glass, and inside it the grey anode between two mica discs, and the silver mirror at the top."""
    socket(r)
    foot = high * .24
    lathe([(r * 1.0, .5), (r * 1.02, .7), (r * 1.02, foot), (r * .94, foot + .12), (r * .86, foot + .12)], base, sides, 35, False, False)
    lathe([(r * 1.05, foot * .80), (r * 1.05, foot * .88)], base, sides, 35, False, False)
    top = high
    dome = [(math.cos(t), math.sin(t)) for t in np.radians(np.linspace(0, 90, 6))]
    body = [(r * .82, foot + .05), (r * .97, foot + r * .5), (r * .97, top - r * .95)]
    lathe(body + [(r * .97 * max(c, .16), top - r * .95 + r * .8 * s) for c, s in dome[1:]] + [(r * .12, top + r * .08), (.01, top + r * .16)], glass, sides, 60, False, False)
    if getter:                                                                # the mirror inside the glass
        a = np.linspace(0, 1, 5)
        lathe([(r * .955, top - r * (.95 + getter * .8)), (r * .955, top - r * .95)] + [(r * .95 * max(c, .1), top - r * .95 + r * .78 * s) for c, s in dome[1:5]], 'getter', sides, 60, False, False)
    low, up = foot + .5, top - r * 1.25
    c = round_(10) * (r * .62, r * .42)
    if inside == 'anode':
        loft([np.c_[c, np.full(10, z)] for z in (low + .35, up - .35)], 'anode', True, True, 30)
        for s in (-1, 1):
            block((s * r * .70, 0, (low + up) / 2), (r * .10, r * .05, (up - low) / 2 - .4), 'anode', .02, 1)
        for z in np.linspace(low + .9, up - .9, 2):
            loft([np.c_[c * 1.05, np.full(10, q)] for q in (z - .06, z + .06)], 'anode', True, True, 30)
    else:                                                                     # a bare coil that shines
        for s in (-1, 0, 1):
            tube([(s * r * .30, 0, low), (s * r * .30, 0, up)], .07 * r + .02, glow, 5)
        for s in (-1, 1):
            tube([(s * r * .55, 0, low - .3), (s * r * .55, 0, up + .1)], .05, 'tin', 5)
    for z in (low + .15, up - .15):
        lathe([(r * .84, z - .03), (r * .84, z + .03)], 'mica', 14, 30, True, True)
    if inside == 'anode' and glow:
        lathe([(r * .16, up - .4), (r * .13, up + .12), (.01, up + .16)], glow, 6, 50, False, False)
        lathe([(r * .24, low - .1), (r * .24, low + .2)], glow, 6, 50, True, False)
    for q in (0, 2.1, 4.2):
        tube([(r * .4 * math.cos(q), r * .4 * math.sin(q), foot + .1), (r * .5 * math.cos(q), r * .5 * math.sin(q), low + .2)], .045, 'tin', 5)
    if cap:
        lathe([(r * .34, top - .02), (r * .34, top + r * .42), (r * .26, top + r * .52), (.01, top + r * .54)], 'tin', 12, 35, False, False)


def can(r, high, top='can_top', body='can_black', sides=28):
    """An electrolytic condenser with a crimped rim."""
    lathe([(r * 1.10, 0), (r * 1.10, .22), (r * 1.0, .3)], 'bakelite', sides, 30, False, False)
    lathe([(r * .97, .2), (r, .35), (r, .75), (r * .95, .85), (r * .95, .98), (r, 1.08), (r, high - .15), (r * .97, high), (r * .86, high), (r * .84, high - .12)], body, sides, 40, False, False)
    lathe([(r * .85, high - .10), (.001, high - .08)], top, sides, 30, False, False)
    PARTS[-1]['own'] = PARTS[-1]['v'] @ FRAME[-1][1] - FRAME[-1][0] @ FRAME[-1][1]
    PARTS[-1]['own'][:, 2] = r


def resistor(a, b, r=.20, lift=.35, long=1.1, kind='resistor', sides=10):
    """Lies between two holes."""
    a, b = np.asarray((*a, 0), float), np.asarray((*b, 0), float)
    way = (b - a) / np.linalg.norm(b - a)
    mid = (a + b) / 2 + (0, 0, lift)
    p, q = mid - way * long / 2, mid + way * long / 2
    with At(mid - way * long / 2, upon(way)):
        lathe([(r * .55, 0), (r, long * .06), (r * 1.06, long * .16), (r * .96, long * .24), (r * .96, long * .76), (r * 1.06, long * .84), (r, long * .94), (r * .55, long)], kind, sides, 45, True, True)
    for near, far, s in ((p, a, -1), (q, b, 1)):
        tube([near - way * s * .05, far + (0, 0, lift) - way * s * .14, far + (0, 0, lift - .14), far], .045, 'tin', 4, start=False, end=False)
        dot(far[:2])


def dot(at, r=.16):
    """A drop of solder."""
    lathe_at = At((at[0], at[1], 0))
    with lathe_at:
        lathe([(r, 0), (r * .8, r * .45), (.01, r * .8)], 'solder', 6, 80, False, False)


def disc(at, r=.5, turn=0., kind='ceramic'):
    """A ceramic disc condenser on two legs."""
    with At((*at, 0), turned(z=turn)):
        with At((0, 0, r + .35), turned(x=90)):
            lathe([(.01, -.15), (r * .7, -.14), (r, -.05), (r, .05), (r * .7, .14), (.01, .15)], kind, 14, 60, False, False)
        for s in (-1, 1):
            tube([(s * .28, 0, r * .4 + .2), (s * .28, 0, 0)], .04, 'tin', 4, start=False, end=False)
            dot((s * .28, 0), .13)


def mica_can(at, size=(1.5, .5, 1.0), turn=0., kind='mould'):
    """A flat moulded condenser with colour dots."""
    with At((*at, 0), turned(z=turn)):
        block((0, 0, size[2] / 2 + .18), np.array(size) / 2, kind, .12, 1)
        for s in (-1, 1):
            tube([(s * (size[0] / 2 - .1), 0, .5), (s * (size[0] / 2 + .22), 0, .45), (s * (size[0] / 2 + .25), 0, 0)], .045, 'tin', 4, start=False, end=False)
            dot((s * (size[0] / 2 + .25), 0), .13)


def toroid(at, r=1.7, thick=.62, turns=34):
    """A ring wound with copper."""
    with At((*at, thick + .12)):
        q = np.linspace(0, 2 * np.pi, 25)[:-1]
        tube(np.c_[r * np.cos(q), r * np.sin(q), 0 * q], thick * .8, 'bakelite', 7, True)
        a = np.linspace(.3, 2 * np.pi - .3, turns * 5 + 1)
        w = a * turns
        d = r + thick * np.cos(w)
        tube(np.c_[d * np.cos(a), d * np.sin(a), thick * np.sin(w)], .11, 'lacquer', 4, weight=.6)
        slab([rounded(.6, .6, .1, 2)], thick * .3, thick * .75, 'tin', .05)
        tube([(0, 0, -thick), (0, 0, thick * .9)], .16, 'tin', 8)
        nut((0, 0, thick * .72), r=.32, high=.22, material='tin')
        slab([rounded(2 * r, .7, .2, 2)], thick * .42, thick * .58, 'fibre', .04)


def transformer(at, size=(3.2, 2.6, 2.6), turn=0.):
    """Iron sheets round a wrapped coil, held by a bracket."""
    w, d, h = size
    with At((*at, 0), turned(z=turn)):
        block((0, 0, h / 2 + .1), (w / 2, d * .30, h / 2), 'sheets', .05, 1)
        block((0, 0, h / 2 + .1), (w * .30, d / 2, h * .34), 'wrap', .25, 1)
        for s in (-1, 1):
            slab([rounded(.9, d * .5, .15, 2, (s * (w / 2 + .3), 0))], 0, .12, 'tin', .03, bottom=False)
            screw((s * (w / 2 + .4), 0, .12), r=.24, high=.14)
            screw((s * w * .40, -d * .30, h * .85), (0, -1, 0), .18, .1)
            screw((s * w * .40, -d * .30, h * .28), (0, -1, 0), .18, .1)
        strap(np.array([(-w / 2 - .02, 0, .1), (-w / 2 - .02, 0, h + .12), (w / 2 + .02, 0, h + .12), (w / 2 + .02, 0, .1)]), .7, .08, 'tin', np.array([(-1, 0, .3), (-1, 0, 1.), (1, 0, 1.), (1, 0, .3)]))


def trimmer(at, r=1.0, turn=30., pointer=True):
    """A round adjuster with a scale and a pointer knob."""
    with At((*at, 0), turned(z=turn)):
        lathe([(r * 1.25, 0), (r * 1.25, .35), (r * 1.18, .42), (r * .6, .42)], 'dial', 28, 30, False, False)
        PARTS[-1]['own'] = PARTS[-1]['v'] @ FRAME[-1][1] - FRAME[-1][0] @ FRAME[-1][1]
        lathe([(r * .72, .4), (r * .72, .62), (r * .58, .72), (r * .55, 1.25), (r * .48, 1.35), (.01, 1.36)], 'bakelite', 18, 30, False, False)
        block((0, r * .34, 1.38), (.06, r * .20, .03), 'ivory', .02, 1)
        for k in range(10):
            q = k * 2 * np.pi / 10
            block((r * .57 * math.cos(q), r * .57 * math.sin(q), .98), (.08, .08, .26), 'bakelite', .04, 0, turned(z=math.degrees(q)))


def relay(at, turn=0.):
    """Coil, armature and contact springs under no cover."""
    with At((*at, 0), turned(z=turn)):
        block((0, 0, .15), (1.9, 1.05, .15), 'fibre', .05, 1)
        with At((-.55, 0, .35)):
            lathe([(.85, 0), (.85, .12), (.68, .14), (.68, 1.5), (.85, 1.52), (.85, 1.66), (.3, 1.68), (.3, 1.8)], 'coil', 18, 30, False, True)
        slab([rounded(2.6, 1.1, .1, 1, (.15, 0))], 2.18, 2.30, 'tin', .03)
        block((1.35, 0, 1.25), (.08, .5, 1.0), 'tin', .03, 1)
        for k in range(3):
            y = (k - 1) * .5
            block((1.0, y, 1.95 - .12 * k), (.75, .13, .03), 'brass', .015, 1)
            block((1.75, y, 1.1), (.06, .13, .85), 'brass', .02, 1)
            lathe_ = At((.45, y, 1.98 - .12 * k))
            with lathe_:
                lathe([(.12, 0), (.12, .14)], 'tin', 8, 30, False, True)


def flex(points, r=.42, rib=.09, pitch=.46, material='conduit', sides=7):
    """A ribbed armoured hose."""
    p = curve(points, .06)
    long = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    n = int(long[-1] / pitch)
    marks = np.concatenate([[(k + .0) * pitch, (k + .55) * pitch, (k + .78) * pitch] for k in range(n)])
    q = np.stack([np.interp(marks, long, p[:, i]) for i in range(3)], 1)
    rad = np.tile([r + rib, r + rib, r - rib * .4], n)
    way, a, b = frames(q)
    c = round_(sides)
    loft([q[i] + rad[i] * (c[:, :1] * a[i] + c[:, 1:] * b[i]) for i in range(len(q))], material, True, True, 28, weight=.8)


def lamp(at, colour='jewel_amber', r=.42, way=(0, 0, 1)):
    with At(at, upon(way)):
        lathe([(r * 1.35, 0), (r * 1.35, .22), (r * 1.15, .34), (r * .9, .34)], 'tin', 16, 30, False, False)
        lathe([(r, .25), (r * .95, .5), (r * .7, .72), (r * .35, .84), (.01, .87)], colour, 12, 50, False, False)


def wire(points, material='wire_red', r=.11, sides=5, each=.45):
    tube(curve(points, each), r, material, sides)


# ----- what they are painted with

BANDS = [rgb(q) for q in ('1c1a18', '6b3a1e', 'b02a1e', 'd0701e', 'd8b52a', '3f7a3a', '2f4f8a', '6b4a8a', '7a7a78', 'e0dcd0')]


def resistor_paint(body=rgb('a8794c')):
    base = plastic(body, .45, 31, .4)

    def paint(d):
        base(d)
        y = d.q[:, 1]
        for t in np.unique(d.part):
            s = d.part == t
            u = (y[s] - y[s].min()) / max(1e-6, np.ptp(y[s]))
            pick = np.random.default_rng(int(d.seed[s][0] * 9973))
            for k, at in enumerate((.22, .36, .50, .74)):
                band = ramp(np.abs(u - at), .055, .035)
                colour = rgb('b08a3a') if k == 3 else BANDS[pick.integers(0, 10)]
                d.c[s] += (colour * .92 - d.c[s]) * band[:, None]
        dirt(d, .4, seed=81)
    return paint


def getter_paint(d):
    metal(rgb('8f9298'), .08, .2, 33, .1)(d)
    low = ramp(d.fuzz(.8, 35, 3) * .25 + d.n[:, 2], .25, -.1)
    d.lay(rgb('2a2420'), low * .85, .2, .6)


def sheets_paint(d):
    metal(rgb('6b665f'), .5, .8, 37, .8, spots=rgb('5b3524'), spot_share=.35)(d)
    v = np.sin(d.q[:, 1] * 2 * np.pi / .10)
    d.h += v * .006
    d.tone(v * .15)


def coil_paint(d):
    metal(rgb('8c3f22'), .36, .5, 39, .5)(d)
    v = np.sin(d.q[:, 1] * 2 * np.pi / .11)
    d.h += v * .010
    d.tone(v * .22)


def dial_paint(d):
    plastic(rgb('cfc9b6'), .4, 41, .5, 1.1)(d)
    x, y = d.q[:, 0], d.q[:, 1]
    r, a = np.hypot(x, y), np.degrees(np.arctan2(x, y))
    top = ramp(d.n[:, 2], .6, .9)
    rim = r.max()
    for each, inner, wide in ((30, .74, 1.6), (6, .86, .8)):
        m = ramp(np.abs((a + each / 2) % each - each / 2), wide * 1.5, wide * .6) * ramp(r / rim, inner - .02, inner + .02) * ramp(r / rim, .98, .95) * (np.abs(a) < 151)
        d.lay(rgb('241f1b'), m * top * .9)


def can_top_paint(d):
    metal(rgb('b8b6b0'), .36, .5, 43, .6)(d)
    x, y, r = d.q[:, 0], d.q[:, 1], d.q[:, 2]
    k, a = np.hypot(x, y) / r, np.degrees(np.arctan2(y, x)) % 120
    groove = np.minimum(np.abs(a), np.abs(a - 120)) * k
    cut = ramp(groove, 7, 3) * ramp(k, .15, .2) * ramp(k, .72, .68)
    d.h -= cut * .06
    d.lay(rgb('4a4844'), cut * .6)
    d.h += ramp(np.abs(k - .45), .05, .02) * .02


def card_paint(label, wide, deep, colour=rgb('2f4a30')):
    """The circuit card: painted laminate over copper tracks drawn by ourselves. Own x, y in centimetres from its middle."""
    def paint(d):
        u, v = d.q[:, 0] / wide + .5, d.q[:, 1] / deep + .5
        m = label.at(u, v)
        track, pad, ink = m[:, 0], m[:, 1], m[:, 2]
        d.c[:] = colour
        d.tone(d.fuzz(3., 61, 4) * .16)
        weave = np.sin(d.q[:, 0] * 2 * np.pi / .13) * np.sin(d.q[:, 1] * 2 * np.pi / .13)
        d.h += weave * .0012
        d.r[:] = .34 + .1 * d.fuzz(1.5, 63, 3)
        up = ramp(np.abs(d.n[:, 2]), .5, .9)
        d.lay(np.minimum(colour * 1.55 + (.03, .05, .02), 1), track * up * .85)
        d.h += track * up * .010
        d.lay(rgb('b9b3a4'), pad * up, .35, .9)
        d.h += pad * up * .012
        d.lay(rgb('d6d2c0'), ink * up * .85, .6)
        burnt = ramp(d.fuzz(2.6, 67, 4), .55, 1.1)
        d.lay(rgb('2a1d12'), burnt * .55, .6)
        dirt(d, .8, seed=69)
        dust(d, .22, seed=71)
        e = 1 - up
        d.lay(rgb('8d7a4e'), e * .7, .8)
    return paint


def gold_paint(d):
    metal(rgb('c98f45'), .28, .4, 73, .5)(d)
    d.lay(rgb('7a4526'), ramp(d.fuzz(.9, 75, 4), .1, .9) * .45, .5, .8)


RADIO = dict(bakelite=plastic(rgb('2b211c'), .34, 11), bakelite_red=plastic(rgb('5a2318'), .34, 12), tin=metal(rgb('a3a19b'), .36, .7, 13, .6), anode=metal(rgb('55565a'), .6, .5, 14, .2),
             mica=plastic(rgb('b7a27a'), .3, 15, .2), getter=getter_paint, can_black=painted(rgb('1d1e22'), rgb('a3a19b'), seed=16, chips=.40, gloss=.32), can_top=can_top_paint,
             can_blue=painted(rgb('2f4152'), rgb('a3a19b'), seed=17, chips=.42), solder=metal(rgb('b9b9b6'), .28, .4, 18, .4), resistor=resistor_paint(), ceramic=plastic(rgb('b8763a'), .5, 19),
             ceramic_blue=plastic(rgb('4a6a86'), .45, 20), mould=plastic(rgb('4e2a1c'), .35, 21), lacquer=coil_paint, fibre=plastic(rgb('7a5a34'), .6, 22), sheets=sheets_paint,
             wrap=leather(rgb('b08a48'), 23, .6, .05, .001), dial=dial_paint, ivory=plastic(rgb('dcd6c4'), .4, 24), coil=coil_paint, brass=metal(rgb('b0893f'), .32, .6, 25), gold=gold_paint,
             conduit=metal(rgb('55524e'), .45, .8, 26, .9, 1.7), wire_red=plastic(rgb('8a2a1c'), .5, 27), wire_green=plastic(rgb('41603a'), .5, 28), wire_yellow=plastic(rgb('b8902f'), .5, 29),
             wire_black=plastic(rgb('1f1e1e'), .5, 30), cable=braid(rgb('2c2a28'), rgb('55483a'), .17, 32), cable_ochre=braid(rgb('a87a35'), rgb('6e4a20'), .17, 34), rubber=rubber(), screw=screw_head(),
             steel=metal(rgb('8f8c86'), .40, .8, 36, .7, 1.4, .0012, rgb('5b3a2a'), .14))
