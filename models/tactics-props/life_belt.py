"""A life belt of a great ship: cork under painted canvas, cream with four red bands, a grab line in loops round it, the ship's name in black, cracked by the years."""
from prop_kit import *
UNIT[0] = 2.                                                                  # 1.25 m is 62.5
R, r0 = 23.6, 7.0
WORDS = np.load(os.path.join(WORK, 'belt_words.npy')).astype(float)
n, m = 72, 20
rows = []
for a in np.linspace(0, 2 * np.pi, n + 1)[:-1]:
    b = np.linspace(0, 2 * np.pi, m + 1)[:-1]
    squash = np.where(np.sin(b) < 0, .80, .86)
    dent = 1 + .018 * math.sin(3 * a + 1) + .012 * math.sin(7 * a)
    r = r0 * dent
    x = R + np.cos(b) * r
    rows.append(np.c_[np.cos(a) * x, np.sin(a) * x, np.sin(b) * r * squash + 5.7])
rows.append(rows[0])
loft(rows, 'canvas', False, False, 80)
for k in range(4):                                                            # canvas bands sewn round, with eyelets for the line
    a0 = k * math.pi / 2 + math.pi / 4
    for d, w in ((-.10, .7), (.10, .7)):
        a = a0 + d
        b = np.linspace(0, 2 * np.pi, 25)[:-1]
        c, s = math.cos(a), math.sin(a)
        x = R + np.cos(b) * (r0 + .12)
        q = np.c_[c * x, s * x, np.sin(b) * (r0 + .12) * np.where(np.sin(b) < 0, .80, .86) + 5.7]
        strap(q, w, .3, 'band', np.c_[c * np.cos(b), s * np.cos(b), np.sin(b)], closed=True)
for k in range(4):                                                            # the grab line sags between the bands
    a0, a1 = k * math.pi / 2 + math.pi / 4, (k + 1) * math.pi / 2 + math.pi / 4
    q = []
    for u in np.linspace(0, 1, 13):
        a = a0 + (a1 - a0) * u
        out = R + r0 + .5 + 1.6 * math.sin(math.pi * u) * (1 if k % 2 else .7)
        q.append((math.cos(a) * out, math.sin(a) * out, 5.9 - 5.0 * math.sin(math.pi * u) ** .8))
    q = np.array(q)
    tube(q, .55, 'rope', 7)
    for a in (a0,):
        with At((math.cos(a) * (R + r0 + .3), math.sin(a) * (R + r0 + .3), 5.9), upon((math.cos(a), math.sin(a), 0))):
            lathe([(1.2, -.3), (1.2, .4), (.7, .6)], 'brass', 14, 40, False, True)
            tube([(0, -1.3, .6), (0, 0, 1.1), (0, 1.3, .6)], .55, 'rope', 7)


def canvas(d):
    a, b, c = d.fuzz(6., 1, 5), d.fuzz(1.4, 3, 5), d.fuzz(.35, 5, 3)
    x, y, z = d.p.T
    q, t = np.hypot(x, y), np.degrees(np.arctan2(y, x))
    d.c[:], d.r[:] = rgb('c9bd93'), .55
    d.tone(a * .16 + c * .06)
    red = np.abs(((t - 45 + 45) % 90) - 45) < 11.5
    paint = ramp(b + .5 * a + .3 * c, .62, .54)
    d.c[red] = (rgb('9c1d1a') * (1 + .15 * a[:, None]))[red]
    S_ = len(WORDS)
    u, v = x / 62.5 + .5, .5 - y / 62.5
    w = WORDS[np.clip((v * S_).astype(int), 0, S_ - 1), np.clip((u * S_).astype(int), 0, S_ - 1)] * (z > 6)
    d.lay(rgb('1d1c1c'), w * .9 * ramp(c + b, .8, .5), .5)
    d.lay(rgb('8a7650'), 1 - paint, .95)                                      # bare canvas where the paint has gone
    d.h += paint * .035
    crack = ramp(np.abs(d.fuzz(1.1, 9, 4)), .035, .012) * paint
    d.h -= crack * .03
    d.lay(rgb('5b4b30'), crack * .8, .9)
    d.lay(rgb('6d5a38'), ramp(a - .5 * b, .3, .95) * .5, .8)
    dirt(d, .8, seed=11)


STUFF = dict(canvas=canvas, band=cloth_(rgb('b8aa7e')) if 'cloth_' in globals() else plastic(rgb('b3a57a'), .85, 13), rope=plastic(rgb('9a8557'), .92, 15), brass=metal(rgb('9a7c40'), .4, .8, 17))
finish('life_belt', STUFF, 2048, sight=(6., .8, .35))
photograph('life_belt', {'a': ((-46, -82, 66), (0, 0, 4), 40, SIZE), 'n': ((-6, -48, 30), (0, -22, 6), 40, SIZE)})
