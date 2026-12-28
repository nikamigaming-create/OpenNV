"""One steel drum to be seen close: yellow paint over older green over rust, a faded sign, its rim knocked in."""
import item_kit
from item_kit import *
from stuffs import *

item_kit.BLENDS = os.path.join(ROOT, 'art', 'classic', 'props')
R, H = 28.6, 88.
KNOCKS = [(-.62, 88, .16, 3.2, 3.4), (.25, 88, .10, 2.4, 1.6), (2.4, 88, .22, 4., 2.8), (-1.5, 1, .20, 3.5, 2.6), (.75, 34, .26, 7., 1.9), (-.95, 66, .20, 5., 1.3), (1.9, 52, .5, 13., 3.0), (-2.4, 24, .35, 9., 2.2), (.1, 14, .20, 4., 1.0),
          (-.25, 73, .09, 2.2, .6), (3.0, 70, .3, 8, 1.6)]      # where round it, how high, how wide, how tall, how deep


def knocked(p):
    """Dents: round it the angle counts from the front."""
    r, a = np.hypot(p[:, 0], p[:, 1]), np.arctan2(p[:, 0], -p[:, 1])
    pull, sink = np.zeros(len(p)), np.zeros(len(p))
    for a0, z0, wa, wz, deep in KNOCKS:
        d = (a - a0 + np.pi) % (2 * np.pi) - np.pi
        g = np.exp(-(d / wa) ** 2 - ((p[:, 2] - z0) / wz) ** 2) * deep
        pull += g
        if z0 > 80:
            sink += g * .45
    pull += .35 * np.sin(a * 3 + 1) * np.sin(p[:, 2] / H * np.pi)
    near = np.clip((r - R * .72) / (R * .28), 0, 1)
    k = 1 - pull * near / np.maximum(r, 1)
    return np.c_[p[:, 0] * k, p[:, 1] * k, p[:, 2] - sink * near]


SIDES = 72
STRIP[0] = 48.
BREAK[0] = 66.
prof = [(R - .9, 1.5), (R + .15, .25), (R + .55, 0.), (R + .85, .35), (R + .80, 1.2), (R + .25, 1.7), (R, 2.4)]
z = 5.
while z < H - 4.4:
    near = min(abs(z - H * .335), abs(z - H * .665))
    hoop = 1.35 * math.exp(-(near / 1.0) ** 2)
    corr = .22 * math.sin((z - 3) * 1.25) if near > 3.2 and (z < 24 or z > 64) else 0
    prof.append((R + hoop + corr, z))
    z += .75 if near < 2.6 else 1.25 if corr or near < 4 else 3.0
prof += [(R, H - 2.4), (R + .25, H - 1.7), (R + .80, H - 1.2), (R + .85, H - .35), (R + .55, H), (R + .1, H - .1), (R - .45, H - .8), (R - .7, H - 2.0), (R - 1.4, H - 2.3)]
lathe(prof, 'skin', SIDES, 60, False, False)
lathe([(R - 1.4, H - 2.3), (R - 3.0, H - 2.25), (R - 3.6, H - 1.75), (R - 5.5, H - 1.75), (R - 6.1, H - 2.2), (12, H - 2.15), (.01, H - 2.05)], 'skin', SIDES // 2, 60, False, False)
lathe([(.01, 1.3), (12, 1.35), (R - 4, 1.4), (R - .9, 1.5)], 'skin', SIDES // 2, 60, False, False, weight=.5)
for x, y, r in ((13.5, -12.5, 3.3), (-15.5, 10., 1.9)):                       # the two plugs in the lid
    with At((x, y, H - 2.3)):
        lathe([(r * 1.35, 0), (r * 1.28, .35), (r * 1.05, .5), (r, .5), (r, .95), (r * .9, 1.1), (r * .55, 1.1), (r * .5, .6), (.01, .6)], 'plug', 24, 40, False, False)
        for k in range(2):
            block((0, 0, .75), (r * .52, .22, .16), 'plug', .06, 1, turned(z=90 * k + 20))
for p in PARTS:
    p['own'] = p['v'].copy()
    p['v'] = knocked(p['v'])

sign = Label(os.path.join(WORK, 'drum_sign.npy'))


def skin(d):
    p = d.q
    a = np.arctan2(p[:, 0], -p[:, 1])
    side = ramp(np.hypot(d.q[:, 0], d.q[:, 1]), R - 1.8, R - .6)
    up = p[:, 2]
    metal(rgb('77726b'), .5, .6, 1, .2)(d)
    d.k[:] = .85
    # older green, under the yellow
    fine, big = d.fuzz(1.6, 3, 5), d.fuzz(11., 5, 5)
    streak = d.fuzz(3.2, 7, 4, (1, 1, 9.))
    green = rgb('3f7a4c')
    d.lay(green * (1 + .22 * big[:, None]), 1, .55, 0, .012)
    d.lay(np.minimum(green * 1.5 + .06, 1), ramp(d.fuzz(4, 9, 4), .2, 1.) * .45, .7)
    # the yellow, gone where it was knocked and where water stood
    yellow = rgb('d9a520')
    dent = sum(np.exp(-(((a - q[0] + np.pi) % (2 * np.pi) - np.pi) / (q[2] * 1.2)) ** 2 - ((up - q[1]) / (q[3] * 1.2)) ** 2) * min(q[4], 2.4) / 2.4 for q in KNOCKS)
    lost = big * .50 + fine * .42 + dent * .8 + ramp(up, 58, 84) * .86 + d.edge * .35 - ramp(up, 40, 26) * .10
    keeps = ramp(lost + d.fuzz(.7, 12, 3) * .12, .76, .71)
    rim = ramp(lost, .60, .70) * keeps
    y = yellow * (1 + .10 * d.fuzz(6., 11, 4)[:, None])
    y = y + (rgb('e6c868') - y) * (ramp(d.fuzz(8., 13, 4), .0, 1.1) * .55)[:, None]             # bleached
    d.lay(y, keeps, .50, 0, .016)
    d.lay(np.minimum(yellow * 1.25 + .05, 1), rim * .45, .7)
    # the sign, painted on the yellow and lost with it
    s = a * R
    m = sign.at((s + 6. - 0.) / 33. + .5, (up - 57.5) / 40.9 + .5) * (np.abs(s + 6.) < 16.5) * (np.abs(up - 57.5) < 20.4) * side
    worn = ramp(d.fuzz(1.6, 15, 5) * .8 + .7 * d.fuzz(9., 17, 3), .70, -.15)
    d.lay(rgb('5e1f14') * (1 + .2 * fine[:, None]), m * keeps * (.10 + .74 * worn), .6, 0, .004)
    # rust: from the rims, the hoops and every scar, running down
    young, old = rgb('b85a1e'), rgb('5a2c18')
    source = d.fuzz(2.6, 19, 5) * .55 + d.deep * .35 + ramp(up, 9, 1) * .75 + ramp(np.abs(up - H), 3.5, .5) * .30 + ramp(lost, .80, 1.05) * .75 + ramp(np.abs(np.abs(up - H / 2) - H * .165), 2.6, .8) * .22
    share = ramp(source, .60, .78)
    grain = d.fuzz(.5, 21, 3) * .5 + .5
    colour = old + (young - old) * np.clip(grain * 1.1 + ramp(source, 1.05, .75) * .3 - .15, 0, 1)[:, None]
    d.lay(rgb('c8762c'), ramp(source, .34, .62) * (1 - share) * .60, .8)
    d.lay(colour, share, .93, .05)
    d.h += share * (d.fuzz(.30, 23, 3) * .022 + .008)
    down = ramp(streak + .45 * d.fuzz(16, 25, 3) + ramp(up, 88, 30) * .0, .22, 1.0) * side
    d.lay(rgb('9a4a1a'), down * .62, .8)
    d.lay(rgb('4a2a16'), ramp(d.fuzz(1.5, 27, 4, (1, 1, 14.)), .62, 1.15) * side * .55, .8)
    lid = 1 - side
    d.lay(rgb('6e3a1e') * (.8 + .5 * grain[:, None]), lid * ramp(up, 80, 86) * ramp(d.fuzz(6, 29, 4), -.5, .35) * .85, .92, .05)
    scr = d.scratches(9., 31, thin=.018, many=.36) * side
    d.lay(rgb('a49a86'), scr * .28, .5, .3)
    d.h -= scr * .006
    dirt(d, .55, rgb('2a2018'), 33)
    dust(d, .30)


STUFF = dict(skin=skin, plug=painted(rgb('6f6a5e'), seed=41, chips=.7, grime=.9))
finish('drum_yellow', STUFF, 2048, sight=(18., 2.2, .8), strength=1.)
V = (900, 720)
photograph('drum_yellow', {'a': ((-20, -168, 95), (0, 0, 44), 40, V), 'b': ((-40, -70, 118), (0, -6, 76), 40, V), 'c': ((120, 110, 100), (0, 0, 44), 42, V), 'n': ((-14, -62, 52), (-3, -26, 50), 42, V)})
