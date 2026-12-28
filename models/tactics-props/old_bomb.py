"""The bomb: a cone of grey green steel with a brass nose and a yellow sign, a hatch with counters in its side, lying on two cradles over a steel plate."""
from prop_kit import *
UNIT[0] = 5.                                                                  # 1.5 x 2 x 3 m is 30 x 40 x 60; the nose to the front
slab([rounded(28, 60, 1.0, 2)], 0, 1.8, 'plate', .4)
slab([rounded(24.4, 56, .8, 2)], 1.6, 2.2, 'plate', .15)
rivets([(s * 12.9, y, 1.8) for s in (-1, 1) for y in np.linspace(-27, 27, 11)], (0, 0, 1), .5)
AXIS = np.stack([(1., 0, 0), (0, 0, 1.), (0, -1., 0)], 1)                     # local z to the front
Z = 21.6
nose = [(8.0 * math.cos(a), 22.0 + 7.2 * math.sin(a)) for a in np.linspace(0, 1.5, 9)]
with At((0, 0, Z), AXIS):
    body = [(12.0, -29.4), (13.4, -28.6), (14.2, -27.0), (14.2, -14.8), (14.5, -14.6), (14.5, -13.0), (14.1, -12.8), (12.9, -1.4), (13.2, -1.2), (13.2, .2), (12.8, .4)]
    for k in range(7):                                                        # rings toward the nose
        z = 1.2 + k * 2.4
        r = 12.6 - k * .56
        body += [(r + .25, z), (r + .25, z + 1.5), (r - .15, z + 1.7), (r - .15, z + 2.1)]
    body += [(8.5, 18.6), (8.9, 18.9), (8.9, 21.0), (8.2, 21.4), (8.0, 22.0)]
    lathe(body, 'body', 56, 26, False, False)
    lathe([(.02, -28.2), (6.0, -28.4), (6.4, -29.6), (10.6, -29.8), (11.0, -28.6), (12.0, -29.4)], 'dark', 56, 30, False, False)
    lathe([(8.05, 21.8)] + nose + [(.9, 29.2), (.9, 29.9), (.02, 30.0)], 'brass', 40, 60, False, False)
    rivets([(math.cos(t) * 14.5, math.sin(t) * 14.5, -13.8) for t in np.arange(24) * .2618], (0, 0, 1), .42)
    for t in np.arange(12) * .5236:
        with At((math.cos(t) * 8.9, math.sin(t) * 8.9, 20.0), upon((math.cos(t), math.sin(t), 0))):
            lathe([(.7, -.3), (.7, .3), (.4, .5), (.02, .5)], 'steel', 10, 35, False, False)
    for t in np.arange(8) * .785 + .39:                                       # bolts and pipes on its flat back
        with At((math.cos(t) * 8.5, math.sin(t) * 8.5, -29.6), upon((0, 0, -1))):
            lathe([(1.0, -.2), (1.0, .6), (.02, .7)], 'steel', 6, 30, False, False)
    pipe([(-3.4, 2, -28), (-3.4, 2, -30.4), (3.0, -3, -30.4), (3.0, -3, -28)], .8, 'steel', 9, 1.4, 4)
    for s in (-1, 1):                                                         # lifting eyes on top
        slab_ = At((0, 13.8 if s < 0 else 13.0, -20 if s < 0 else -6), RIGHT)
        with slab_:
            slab([rounded(5, 4, 1.8, 5, (0, 1.2)), ring_(1.0, 14, (0, 1.6))], -.7, .7, 'steel', .25)
SIDE = np.stack([(0, -1., 0), (0, 0, 1.), (-1., 0, 0)], 1)                    # its left flank, where the hatch and sign are seen
with At((-12.9, 5.0, Z - 1.2), SIDE):
    slab([rounded(15, 10.4, .8, 3), rounded(12.6, 8.0, .5, 3)], -2.6, 1.2, 'steel', .35)
    slab([rounded(12.8, 8.2, .5, 3)], -2.6, -.6, 'black', .1)
    for j in range(3):                                                        # counters with lit figures
        slab([rounded(4.0, 1.9, .3, 2, (3.3, 2.5 - j * 2.4))], -.8, .3, 'dark', .1)
        for i in range(3):
            block((2.1 + i * 1.2, 2.5 - j * 2.4, .33), (.42, .6, .08), 'red' if j != 1 else 'green', .04, 0)
    slab([rounded(4.4, 6.6, .4, 2, (-3.2, 0))], -.8, .2, 'dark', .15)
    for k in range(4):
        with At((-4.4 + (k % 2) * 2.4, 1.6 - (k // 2) * 3.0, .2)):
            lathe([(.7, 0), (.7, .3), (.3, .4), (.22, 1.4), (.34, 1.7), (.02, 1.8)], 'brass', 10, 40, False, False)
    for k in range(4):
        pipe([(-.6 + k * .5, 3.4, -.3), (-.4 + k * .5, 1.0, .5), (-.7 + k * .4, -1.6, .4), (-.2 + k * .5, -3.6, -.3)], .2, 'red_wire' if k % 2 else 'black', 6, 1, 3)
    rivets([(s * 6.9, t * 4.6, 1.2) for s in (-1, 0, 1) for t in (-1, 1)], (0, 0, 1), .35)
for y, r in ((-14.5, 11.0), (13.5, 14.8)):                                    # cradles
    a = np.linspace(-2.62, -.52, 17)
    ring = np.r_[np.c_[np.cos(a) * r, np.sin(a) * r], np.c_[np.cos(a[::-1]) * (r + 2.6), np.sin(a[::-1]) * (r + 2.6)]]
    with At((0, y, Z), FRONT):
        slab([ring], -1.7, 1.7, 'rust', .35, crease=30)
        for s in (-1, 1):
            with At((s * (r + 1.0) * math.cos(.52), -(r + 1.0) * math.sin(.52) + .4, 0)):
                block((0, .4, 0), (1.7, 1.3, 2.3), 'rust', .4, 1)
    low = Z - r - 2.4
    for s in (-1, 1):
        block((s * 6.2, y, (low + 3.4) / 2 + .6), (1.7, 1.5, (low + 3.4) / 2 - .4), 'rust', .25, 1)
        block((s * 6.2, y, 2.5), (3.4, 3.0, .5), 'rust', .2, 1)
        rivets([(s * 6.2 + p * 2.5, y + q * 2.1, 3.0) for p in (-1, 1) for q in (-1, 1)], (0, 0, 1), .45)
    block((0, y, 5.0), (5.2, .8, .9), 'rust', .2, 1)


def body(d):
    y, x, z = -d.p[:, 1], d.p[:, 0], d.p[:, 2] - Z
    steel_of(rgb('4f554f'), 1, .42, .9, rgb('4a3323'), .10, 8)(d)
    a, b = d.fuzz(7., 3, 5), d.fuzz(1.6, 5, 4)
    moss = ramp(-y + 5 * a + 3 * b, 8, 15)                                    # old green paint, peeling, toward the back
    d.lay(rgb('5f6a44') * (1 + .2 * b[:, None]), moss * ramp(b + .3 * a, -.35, -.05), .8, 0)
    d.lay(rgb('83806a'), moss * ramp(b - .3 * a, .3, .5) * .7, .8, 0)
    # the sign, on the left flank above the hatch and on the right one
    t = np.degrees(np.arctan2(z, np.abs(x)))
    u, v = -(y - 7.0), (t - 38) * .218
    r, w = np.hypot(u, v), np.degrees(np.arctan2(v, u))
    on = ramp(b + .5 * d.fuzz(.6, 9, 3), .62, .45)
    d.lay(rgb('d1b321'), ramp(r, 6.2, 6.05) * on, .55, 0)
    blades = (np.abs(((w - 90 + 60) % 120) - 60) < 30) * ramp(r, 5.4, 5.25) * ramp(r, 1.75, 1.9)
    d.lay(rgb('15140f'), np.maximum(blades, ramp(r, 1.25, 1.1)) * on, .55, 0)
    s = d.scratches(8., 11, many=.6)
    d.lay(rgb('8d918a'), s * .5, .4, .7)
    dirt(d, .8, seed=13)


STUFF = dict(body=body, plate=steel_of(rgb('3f433f'), 15, .5, .95, rgb('4d3424'), .16, 9), dark=steel_of(rgb('2b2d2b'), 17, .5, .9), brass=steel_of(rgb('a98a55'), 19, .28, .8), steel=steel_of(rgb('767a76'), 21, .36, .8), rust=rusted(rgb('6b5a4c'), .5, 23, .8, .5, big=5.), black=plastic(rgb('0d0d0d'), .5, 25), red=glows(rgb('ff2616'), 27, 0, 1.), green=glows(rgb('30ff48'), 29, 0, 1.), red_wire=plastic(rgb('8a1c14'), .45, 31), rivet=metal(rgb('8f8a80'), .4, .7, 33))
finish('old_bomb', STUFF, 2048, sight=(6., .9, .4), centre=False)
V = SIZE
photograph('old_bomb', {'a': ((-110, -110, 80), (0, 0, 19), 34, V), 'b': ((90, 120, 70), (0, 0, 19), 34, V), 'n': ((-54, -30, 40), (-6, -4, 22), 44, V)})
