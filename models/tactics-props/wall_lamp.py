"""The robots' lamp on the wall: a ball of dark steel in a cage of hoops, with a window that is green, or red when it is off."""
from prop_kit import *
UNIT[0] = 2.
C, R = np.array([0, 0, 15.5]), 10.6
prof = [(R * math.sin(t), R * 1.08 * -math.cos(t)) for t in np.radians(np.linspace(14, 166, 17))]
with At(C):
    lathe(prof, 'shell', 40, 40, True, True)
    for turn, r in ((0, 1.), (58, 1.), (-58, 1.)):                            # the cage
        with At((0, 0, 0), turned(z=turn)):
            a = np.linspace(0, 2 * np.pi, 49)[:-1]
            p = np.c_[0 * a, np.sin(a) * (R + .55), np.cos(a) * (R * 1.08 + .55)]
            p = p if turn else p[(np.degrees(a) < 200) | (np.degrees(a) > 340)]
            strap(p, 1.5, .8, 'hoop', p / np.linalg.norm(p, axis=1, keepdims=True), closed=bool(turn))
    a = np.linspace(0, 2 * np.pi, 57)[:-1]
    p = np.c_[np.sin(a) * (R + .6), np.cos(a) * (R + .6), 0 * a - .4]
    q = np.abs(np.degrees((a - np.pi + np.pi) % (2 * np.pi) - np.pi)) > 38
    strap(p[q], 1.7, .9, 'hoop', np.c_[p[q][:, :2], 0 * p[q][:, 2]])
    for turn in (58, -58, 122, -122, 0):
        w = np.array([math.sin(math.radians(turn)), math.cos(math.radians(turn)), 0])
        rivets([w * (R + 1.0) + (0, 0, -.4)], w, .55)

    def patch(wide, high, out, n=36):
        """A place on the ball seen from the front: rings from its middle to its edge."""
        t = np.linspace(0, 2 * np.pi, n + 1)[:-1]
        rows = []
        for f in (1, .9, .72, .5, .26, .001):
            az, el = np.radians(wide) * f * np.cos(t), np.radians(high) * f * np.sin(t)
            w = np.c_[np.sin(az) * np.cos(el), -np.cos(az) * np.cos(el), np.sin(el) * 1.06]
            rows.append(w * (R + out + .7 * (1 - f * f)))
        return rows
    edge = patch(35, 46, .5)[0]
    tube(edge, .95, 'hoop', 8, True)
    tube(patch(31, 41.5, .75)[0], .42, 'dark', 6, True)
    for k in range(0, 36, 6):
        w = edge[k] / np.linalg.norm(edge[k])
        rivets([edge[k] + w * .8], w, .42)
    rows = patch(33, 44, .35)
    with Node('on'):
        loft(rows, 'green', False, False, 60)
    with Node('off'):
        loft([q * .9985 for q in rows], 'red', False, False, 60)
    for s in (-1, 0, 1):                                                      # wires before the window
        az = np.radians(33.6 * np.linspace(-1, 1, 11) * math.sqrt(1 - (s * .5) ** 2))
        el = np.radians(46 * .5 * s)
        tube(np.c_[np.sin(az) * math.cos(el), -np.cos(az) * math.cos(el), 0 * az + math.sin(el) * 1.06] * (R + 1.35), .22, 'hoop', 6)
    # cap above, a lip and the claws below
    lathe([(4.4, 9.8), (4.6, 10.6), (3.8, 11.4), (2.4, 11.7), (2.2, 12.8), (1.4, 13.6), (.3, 13.8)], 'hoop', 24, 35, True, False)
    lathe([(.3, -13.0), (3.0, -12.8), (4.4, -11.6), (4.8, -10.4), (4.4, -9.6)], 'hoop', 24, 35, False, False)
for s in (-1, 1):
    pipe([(s * 2.0, 1, 3.6), (s * 3.8, -1.5, 2.2), (s * 6.2, -3.4, .7)], .7, 'dark', 8)
    with At((s * 6.2, -3.4, .7)):
        block((0, 0, 0), (.9, 1.3, .7), 'dark', .3, 1)
# held to the wall by a plate and a bent pipe with the wire
with At((0, 12.4, 15.5), BACK):
    slab([rounded(13, 17, 2.0, 4)], -.6, .6, 'hoop', .25)
for x in (-4.6, 4.6):
    for z in (-6.4, 6.4):
        rivets([(x, 11.8, 15.5 + z)], (0, -1, 0), .7)
with At((0, 9.0, 15.5), upon((0, 1., 0))):
    lathe([(6.0, -2), (5.2, .4), (4.0, 1.6), (4.0, 3.2)], 'dark', 24, 35, False, False)
pipe([(3.4, 11.5, 22), (3.4, 9.0, 24.5), (2.6, 5.0, 28.2), (.6, 1.0, 28.4)], .55, 'cable', 8)


def lens(colour, seed):
    """Pressed glass with rings and a hot lamp behind its middle; own y runs from the rim to the middle."""
    def go(d):
        far = d.q[:, 1].max() - d.q[:, 1]
        ring = .5 + .5 * np.cos(far * 2 * np.pi / 1.05)
        d.c[:], d.r[:] = colour * .3, .10
        d.h += ring * .05
        core = np.exp(-(far / 2.6) ** 2)
        bright = (.30 + .42 * ring ** 2 + .25 * np.exp(-(far / 6.) ** 2)) * (1 - ramp(far, 5.5, 9) * .45) * (.92 + .08 * d.fuzz(2., seed, 3))
        d.shine(np.minimum(colour * bright[:, None] + core[:, None] * .55, 1))
        dirt(d, .3, seed=seed + 3)
    return go


CLEAR['dummy'] = ((0, 0, 0), 1, .5, 0, 0)
STUFF = dict(shell=steel_of(rgb('6f5a4c'), 1, .34, .75, share=.12), hoop=steel_of(rgb('4b423b'), 3, .42, .8, share=.18, worn=1.9), dark=steel_of(rgb('2f2b28'), 5, .5, .8, worn=2.),
             rivet=metal(rgb('9a8d80'), .4, .7, 7), cable=rubber(seed=9), green=lens(rgb('22f418'), 11), red=lens(rgb('ff160c'), 13))
LOOSE.update(('on', 'off'))
finish('wall_lamp', STUFF, 1024, sight=(6., .9, .4))
V = SIZE
photograph('wall_lamp', {'a': ((-34, -62, 34), (0, 0, 15), 32, V), 'b': ((40, 40, 30), (0, 0, 15), 34, V), 'c': ((0, -60, 16), (0, 0, 15), 32, V), 'n': ((14, -26, 24), (0, -4, 17), 42, V)})
