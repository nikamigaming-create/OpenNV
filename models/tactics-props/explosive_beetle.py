"""An exploding beetle: a fat red belly with a pale blaze that glows through, a furrowed dark breast, violet eyes, six thorny legs. Thrown: middle at the origin."""
from prop_kit import *
sys.path.insert(1, os.path.join(os.path.dirname(HERE), 'sea-models'))
from nave_kit import blend, carve, overlap, limb, ellipsoid, vec, length      # noqa: E402
from ruinkit import noise3                                                    # noqa: E402
UNIT[0] = 1.45                                                                # it looks toward -Y; about 40 long with its legs


def belly(p):
    d = ellipsoid(p, (0, 5.6, 5.4), (4.7, 6.4, 4.2))
    d = blend(d, ellipsoid(p, (0, 10.4, 4.4), (2.8, 2.6, 2.4)), 2.0)
    s = (p[:, 1] + .22 * (p[:, 2] - 5)) / 1.75                                # its rings
    d = d + .20 * np.exp(-(((s % 1) - .5) / .11) ** 2) - .05 * noise3(p, 1.3)
    return d + .26 * np.exp(-(p[:, 0] / .16) ** 2) * (p[:, 2] > 5)            # the seam down its back


def breast(p):
    q = p * (1, 1, 1)
    q[:, 0] = np.abs(q[:, 0])
    d = blend(ellipsoid(q, (0, -2.6, 5.0), (3.9, 3.5, 3.3)), ellipsoid(q, (0, -.2, 5.0), (3.0, 2.4, 2.6)), 1.2)
    d = blend(d, ellipsoid(q, (1.9, -2.6, 6.6), (1.6, 2.4, 1.6)), .8)         # two swellings beside the middle line
    head = ellipsoid(q, (0, -7.6, 4.0), (2.5, 2.5, 2.1))
    head = blend(head, ellipsoid(q, (0, -9.4, 3.2), (1.6, 1.5, 1.3)), .9)
    head = blend(head, limb(q, (.9, -10.0, 3.0), (.35, -12.3, 2.1), .62, .22), .5)
    d = blend(d, head, .55)
    d = blend(d, limb(q, (2.3, -7.6, 5.0), (2.0, -9.0, 5.6), .8, .4), .5)     # a brow over each eye
    for y, z in ((-4.4, 3.2), (-1.8, 2.9), (.4, 3.1)):                        # hips
        d = blend(d, ellipsoid(q, (2.9, y, z), (1.5, 1.1, 1.2)), .7)
    return d - .26 * noise3(p, 1.9) - .15 * noise3(p, .8) - .07 * noise3(p, .38)


solid(belly, (-6, -2.5, 0), (6, 14.5, 11), .24, 3000, 'belly')
solid(breast, (-6, -13.5, .5), (6, 3.5, 10), .20, 6500, 'shell')
for s in (-1, 1):
    with At((s * 2.25, -8.3, 4.5), turned(z=s * 30)):                         # eyes with facets
        k = np.radians(np.linspace(-89, 89, 9))
        lathe([(max(.02, math.cos(u) * 1.12), math.sin(u) * 1.30) for u in k], 'eye', 16, 180, False, False)
    # legs: hip, thigh, shin, foot with two claws; not one like another
    for (hx, hy, hz), knee, ankle, toe in (((3.2, -4.4, 3.2), (6.4, -7.0, 6.4), (8.6, -11.6, 2.2), (10.0, -14.4, .5)),
                                           ((3.6, -1.8, 2.9), (8.2, -2.6, 6.9), (11.4, -3.6, 1.8), (14.0, -4.4, .5)),
                                           ((3.3, .4, 3.1), (7.6, 3.4, 8.0), (10.8, 8.4, 2.4), (13.0, 12.0, .5))):
        j = np.array([1, 1, 1]) + (s > 0) * np.array([.04, .05, -.03])
        a, b, c, e = (np.array(q) * (s, 1, 1) for q in ((hx, hy, hz), np.array(knee) * j, np.array(ankle) * j, toe))
        mid = (a + b) / 2 + (0, 0, .7)
        tube(curve([a, mid, b], .9), np.interp(np.linspace(0, 1, len(curve([a, mid, b], .9))), [0, .5, .9, 1], [.72, .82, .50, .55]), 'leg', 9)
        q = curve([b, (b + c) / 2 + (0, 0, .35), c], .9)
        tube(q, np.interp(np.linspace(0, 1, len(q)), [0, .1, .6, 1], [.56, .44, .38, .30]), 'leg', 8)
        q = curve([c, (c + e) / 2 + (0, 0, -.2), e], .7)
        tube(q, np.interp(np.linspace(0, 1, len(q)), [0, .3, .5, .7, 1], [.34, .24, .30, .22, .26]), 'leg', 7)
        w = (e - c) / np.linalg.norm(e - c)
        o = np.cross(w, (0, 0, 1))
        for t in (-1, 1):                                                     # claws
            tube([e, e + w * .8 + o * t * .6, e + w * 1.5 + o * t * .75 - (0, 0, .35)], [.22, .15, .03], 'claw', 5)
        for t in (.22, .42, .62, .82):                                        # thorns along the shin
            z = b + (c - b) * t + (0, 0, .15)
            tube([z, z + o * .75 * (1 if int(t * 10) % 4 else -1) - (0, 0, .55)], [.16, .03], 'claw', 5)
    q = curve([(s * .9, -9.4, 4.6), (s * 2.4, -12.0, 6.6), (s * 4.6, -14.4, 6.2), (s * 6.2, -16.4, 4.8)], 1.1)
    tube(q, np.interp(np.linspace(0, 1, len(q)), [0, 1], [.26, .10]), 'leg', 6)


def skin(d):
    a, c = d.fuzz(2.2, 1, 5), d.fuzz(.5, 3, 4)
    d.c[:] = rgb('8e0c06')
    d.tone(a * .22 + c * .10)
    x, y, z = d.p.T
    blaze = np.exp(-((x - 1.4 + .5 * a) / 1.5) ** 2) * ramp(d.n[:, 2] + .3 * a, -.1, .5) + .8 * np.exp(-((x + 2.6 - .4 * a) / .8) ** 2) * ramp(z, 3, 6)
    d.lay(rgb('d8300c'), ramp(blaze, .15, .55) * .9)
    d.lay(rgb('f0b02a'), ramp(blaze + c * .2, .45, .8) * .9)
    d.lay(rgb('fbefc0'), ramp(blaze + c * .2, .75, 1.05) * .95)
    d.r[:] = .20 + .06 * c
    d.lay(rgb('2a0504'), ramp(d.deep, .2, .8) * .75, .5)
    d.shine(rgb('ff5a14'), ramp(blaze, .45, 1.1) * .45)
    d.h += d.noise(.12, 5) * .004


def hull(d):
    a, b, c = d.fuzz(2., 11, 5), d.fuzz(.7, 13, 4), d.fuzz(.2, 15, 3)
    d.c[:] = rgb('2b2114')
    d.tone(a * .25 + b * .2)
    d.lay(rgb('6b5324'), ramp(b + c * .5 + d.edge * .5, .1, .9) * .75)
    d.lay(rgb('a88a48'), ramp(c + d.edge * .8, .55, 1.1) * .6)
    d.lay(rgb('100c08'), ramp(-b + d.deep, .2, .9) * .7)
    d.r[:] = .42 + .12 * c
    d.h += c * .035 + b * .03


def eye(d):
    d.c[:], d.r[:] = rgb('6a1fae'), .12
    f = cells(d.p, .26, 3)
    d.lay(rgb('b46af0'), ramp(f, .15, .5) * .6)
    d.lay(rgb('1b0730'), ramp(f, .10, .02) * .8)
    d.h += ramp(f, 0, .3) * .02
    d.shine(rgb('9a3cf0'), ramp(f, .1, .5) * .22)


STUFF = dict(belly=skin, shell=hull, leg=hull, eye=eye, claw=plastic(rgb('1a140d'), .3, 21))
finish('explosive_beetle', STUFF, 1024, sight=(1.6, .5, .25), centre=False)
P = SIZE
photograph('explosive_beetle', {'a': ((-26, -36, 20), (0, 0, 4), 36, P), 'b': ((30, 30, 24), (0, 0, 4), 36, P), 'n': ((-12, -22, 12), (0, -4, 4.5), 40, P)})
