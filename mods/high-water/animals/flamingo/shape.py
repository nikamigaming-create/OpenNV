"""The body of a flamingo that has eaten something it should not have, and the drawing of its feathers.

Taller than a man when it stretches, on legs like canes. The colour has gone from pink to something hotter, the down on its breast is
thin, and light comes through the skin of its throat and from between the feathers. The eyes are blind and shine too.
"""
import numpy as np

from kit.plumage import barbs, shingles
from kit.sculpt import Limb, Shape, Swell, ease, mix, noise, patchwork, pebbles, rough

GAPE = 10.                                # degrees the bill stands open in the model
HINGE = np.array((0, .418, 1.722))        # where the lower bill turns
BODY = [(0, -.420, 1.010, .010, .008, .008), (0, -.360, 1.020, .034, .026, .026), (0, -.260, 1.042, .078, .064, .066), (0, -.130, 1.062, .112, .096, .108), (0, .010, 1.066, .122, .104, .132),
        (0, .130, 1.068, .106, .092, .116), (0, .215, 1.080, .072, .066, .078), (0, .265, 1.100, .044, .040, .046)]
NECK = [(0, .185, 1.080, .060, .056, .062), (0, .270, 1.115, .040, .038, .042), (0, .345, 1.190, .0285, .028, .030), (0, .358, 1.290, .0245, .024, .026), (0, .300, 1.390, .0230, .022, .024),
        (0, .222, 1.480, .0225, .021, .023), (0, .195, 1.580, .0225, .021, .023), (0, .225, 1.675, .0235, .022, .024), (0, .295, 1.735, .0255, .024, .026)]
HEAD = [(0, .245, 1.722, .016, .018, .016), (0, .285, 1.742, .029, .028, .026), (0, .335, 1.752, .034, .031, .029), (0, .385, 1.744, .029, .026, .020), (0, .420, 1.733, .024, .019, .010)]
BILL = [(0, .395, 1.738, .0240, .0180, .0050), (0, .440, 1.722, .0215, .0140, .0040), (0, .480, 1.696, .0205, .0110, .0040), (0, .506, 1.655, .0190, .0095, .0040), (0, .512, 1.615, .0145, .0080, .0040), (0, .505, 1.585, .0075, .0055, .0035), (0, .500, 1.575, .0025, .0025, .0020)]
LOWER = [(0, .385, 1.716, .0210, .0060, .0120), (0, .428, 1.702, .0215, .0060, .0200), (0, .462, 1.676, .0205, .0050, .0260), (0, .484, 1.640, .0180, .0040, .0230), (0, .490, 1.604, .0125, .0035, .0130), (0, .486, 1.584, .0040, .0025, .0030)]
EYE, EYE_SIZE = np.array((.0300, .345, 1.760)), .0092
HIP, KNEE, HEEL = (.062, -.010, .960), (.066, -.175, .520), (.066, .000, .040)

ROSE, HOT, DEEP, PALE = (.80, .33, .36), (.86, .20, .24), (.42, .070, .105), (.90, .62, .60)
BLACK, IVORY, SKIN = (.050, .045, .050), (.80, .72, .62), (.62, .27, .27)
LIGHT = np.float32((1., .20, .42))        # what shines out of it


def leg(side):
    name, s = f"leg {'R' if side > 0 else 'L'}", side
    limbs = [Limb(name, [(s * .052, -.010, 1.010, .044, .050, .050), (s * HIP[0], *HIP[1:], .032, .037, .036), (s * .064, -.052, .850, .0175, .0195, .0190), (s * .066, -.115, .680, .0115, .0125, .0125), (s * .066, -.158, .565, .0125, .0140, .0140),
                         (s * KNEE[0], *KNEE[1:], .0185, .0195, .0200), (s * .066, -.158, .470, .0125, .0130, .0135), (s * .066, -.085, .270, .0095, .0100, .0100), (s * .066, -.025, .110, .0098, .0105, .0100), (s * HEEL[0], *HEEL[1:], .0125, .0130, .0130), (s * .066, .006, .022, .0125, .0100, .0100)], up=(0, 1, 0), blend=.018)]
    ends = [(s * (.066 + np.sin(np.radians(a)) * far), .006 + np.cos(np.radians(a)) * far) for a, far in ((-24, .096), (8, .118), (42, .098), (178, .034))]
    root = s * .066, .006
    for n, (x, y) in enumerate(ends):
        half = (root[0] + x) / 2, (root[1] + y) / 2
        limbs.append(Limb(f'{name} toe {n}', [(*root, .015, .0090, .0085, .0080), (*half, .0125, .0078, .0076, .0070), (x, y, .0095, .0056, .0056, .0052), (x + (x - half[0]) * .10, y + (y - half[1]) * .10, .008, .0025, .0025, .0025)], blend=.008))
    for n, (one, other) in enumerate(zip(ends[:3], ends[1:3])):
        tip = (one[0] + other[0]) / 2, (one[1] + other[1]) / 2
        wide = np.hypot(one[0] - other[0], one[1] - other[1]) / 2
        way = lambda t: (root[0] + (tip[0] - root[0]) * t, root[1] + (tip[1] - root[1]) * t)
        limbs.append(Limb(f'{name} web {n}', [(*way(0), .012, .007, .0036, .0036), (*way(.45), .010, wide * .46, .0032, .0032), (*way(.82), .0075, wide * .82, .0030, .0030), (*way(.90), .007, wide * .5, .0028, .0028)], blend=.007))
    return limbs


def wing(side):
    """A folded wing that lies on the side of the body."""
    s = side
    return Limb(f"wing {'R' if s > 0 else 'L'}", [(s * .080, .165, 1.110, .020, .040, .044), (s * .108, .110, 1.105, .028, .072, .078), (s * .118, -.020, 1.092, .026, .082, .086), (s * .098, -.170, 1.066, .022, .064, .066), (s * .064, -.300, 1.040, .016, .040, .040), (s * .032, -.400, 1.016, .009, .018, .018), (s * .022, -.430, 1.008, .003, .005, .005)],
                up=(0, 0, 1), blend=.012)


def drawing(w):
    bill, legs, wings = w.among('bill') + w.among('lower'), w.among('leg'), w.among('wing')
    top = w.among('neck') + w.among('head')
    bill = ease(bill, .3, .7)
    shank = legs * (1 - ease(w.p[:, 2], .850, .905))
    rest = np.clip(1 - bill - shank, 0, 1)
    return patchwork(w, ((bill, bill_skin), (shank, leg_skin), (rest * top, neck_skin), (rest * (1 - top) * wings, wing_skin), (rest * (1 - top) * (1 - wings), body_skin)))


def steps(length, first):
    """Feathers grow longer towards the tail."""
    s = np.linspace(0, length, 80)
    return s, np.cumsum(np.gradient(s) / (first * (.70 + .65 * s / length)))


def feathers(along, across, high, seed):
    up, edge, side, length, number = shingles(along, across, seed)
    lines = barbs(side, length, 9)
    shaft = np.exp(-(side / .09) ** 2) * (length < .93)
    return high * (.75 * up + .10 * lines + .16 * shaft - .35 * side ** 2), ease(edge, 0, .10), length, number, shaft, lines


def coloured(w, rim, length, number, shaft, lines, base):
    """Hot pink with pale edges, dark blood red where a feather goes under the next one."""
    tone = mix(np.tile(np.float32(base), (len(w.p), 1)), HOT, number * .6)
    tone = mix(tone, PALE, (1 - rim) * .40 + shaft * .18)
    tone = mix(tone, DEEP, (1 - ease(length, .22, .62)) * .72)
    soiled = ease(rough(w.p, .06, 3, 41), .1, .8) * .35
    return mix(tone, (.30, .17, .15), soiled) * (.88 + .12 * lines)[:, None]


def body_skin(w):
    _, s, arc, _ = w.of('body')
    way = w.shape.limbs[w.shape.index['body']].length - s
    along = np.interp(way, *steps(w.shape.limbs[w.shape.index['body']].length, .024)).astype('f4')
    size = np.interp(way, (0, .3, .7), (.020, .027, .030)).astype('f4')
    lift, rim, length, number, shaft, lines = feathers(along, arc / size, .0034, 3)
    return lift, coloured(w, rim, length, number, shaft, lines, ROSE), .15 + .06 * number


def wing_skin(w):
    """Small coverts in front, longer ones behind them."""
    name = 'wing R' if w.of('wing R')[0].sum() > w.of('wing L')[0].sum() else 'wing L'
    k = np.where(w.of('wing R')[0] > w.of('wing L')[0], w.shape.index['wing R'], w.shape.index['wing L'])
    pick = np.arange(len(w.p))
    s = w.s[k, pick]
    up = w.p[:, 2] - np.interp(-w.p[:, 1], (-.165, .02, .43), (1.11, 1.09, 1.008))
    along = np.interp(s + .25 * np.abs(up), *steps(w.shape.limbs[w.shape.index[name]].length, .027)).astype('f4')
    lift, rim, length, number, shaft, lines = feathers(along, (up / np.interp(s, (0, .5), (.020, .030))).astype('f4'), .0042, 17)
    return lift, coloured(w, rim, length, number, shaft, lines, np.float32(HOT) * .92), .17 + .06 * number


def neck_skin(w):
    """Fine down in rows round the neck, thin on the throat, where the skin shows and is tight over the rings of the windpipe."""
    p = w.p
    _, s, arc, girth = w.of('neck')
    head = w.of('head')[0] > w.of('neck')[0]
    _, hs, harc, hgirth = w.of('head')
    along = np.where(head, 1.02 + hs, s) * -1. + 2
    across, over = np.where(head, harc, arc), np.where(head, np.abs(harc) / hgirth, np.abs(arc) / girth)
    ragged = rough(p, .028, 3, 7)
    lift, rim, length, number, shaft, lines = feathers((along / .0095).astype('f4'), (across / .0092).astype('f4'), .0015, 23)
    tone = coloured(w, rim, length, number, shaft, lines, np.float32(ROSE) * 1.04)
    throat = throat_of(over, s, head, ragged)
    rings = .5 + .5 * np.sin(s * 520)
    veins = np.exp(-(noise(np.stack([s / .024, arc / .010], 1).astype('f4'), 1., 9) / .13) ** 2)
    tone = mix(tone, mix(np.tile(np.float32(SKIN), (len(p), 1)), DEEP, veins * .8), throat)
    lift = mix(lift, .0011 * rings + .0006 * veins, throat)
    side = np.where(p[:, 0] < 0, -1., 1.)
    around = np.linalg.norm(p - EYE * np.stack([side, 0 * side + 1, 0 * side + 1], 1), axis=1) / EYE_SIZE
    bare = 1 - ease(around + .3 * ragged, 1.6, 2.4)
    tone = mix(tone, np.float32(DEEP) * .7, bare * .9)
    lift = lift + .0026 * np.exp(-((around - 1.18) / .2) ** 2)
    return lift, tone, mix(.15 + .05 * number, .5 + 0 * number, np.maximum(throat, bare))


def throat_of(over, s, head, ragged):
    """How bare the front of the neck is."""
    return ease(over + .10 * ragged, .66, .80) * ease(s, .16, .30) * np.where(head, .4, 1.)


def bill_skin(w):
    """Ivory at the root, black from the bend to the tip, with cracks, and a comb of fine plates along the lips."""
    p = w.p
    upper = w.of('bill')[0] > w.of('lower')[0]
    s = np.where(upper, w.of('bill')[1], w.of('lower')[1])
    over = np.where(upper, np.abs(w.of('bill')[2]) / w.of('bill')[3], np.abs(w.of('lower')[2]) / w.of('lower')[3])
    chips = ease(rough(p, .008, 3, 9), .4, .7)
    lip = np.exp(-((over - np.where(upper, .66, .34)) / .07) ** 2)
    comb = lip * (.5 + .5 * np.sin(s * 1500))
    line = noise((p / (.002, .002, .03)).astype('f4'), 1., 3)
    black = ease(s + .012 * noise(p, .012, 5), .112, .128)
    tone = mix(np.tile(np.float32(IVORY), (len(p), 1)), SKIN, (1 - ease(s, .01, .07)) * .7)
    tone = mix(mix(tone, BLACK, black * .96), DEEP, chips * .3) * (1 + .08 * line)[:, None]
    tone = mix(tone, IVORY, comb * .5)
    return .0006 * line - .0006 * chips + .0014 * comb, tone, .60 - .2 * chips


def leg_skin(w):
    """Red scaly canes, swollen joints, net on the web."""
    p = w.p
    best, ring, web = (np.zeros(len(p), 'f4') for _ in range(3))
    for name, k in w.shape.index.items():
        if not name.startswith('leg'): continue
        ring, best = np.where(w.share[k] > best, np.abs(((w.s[k] / .0085) % 1) - .5) * 2, ring), np.maximum(best, w.share[k])
        if ' web ' in name: web += w.share[k]
    net, number = pebbles(p, .0065, 5)
    knot = np.exp(-((p[:, 2] - KNEE[2]) / .035) ** 2)
    web = np.clip(web * 1.3 + knot, 0, 1)
    groove = mix(1 - ease(ring, 0, .25), 1 - ease(net, 0, .22), web)
    tone = mix(np.tile(np.float32(SKIN), (len(p), 1)), HOT, np.clip(knot * .8 + .4 * rough(p, .03, 3, 3), 0, 1))
    return mix(ease(ring, .06, .4) * .0009, ease(net, .05, .5) * .0007, web), mix(tone, DEEP, groove * .75) * (.86 + .28 * number)[:, None], .40 - .1 * groove


def glow(w):
    """What shines by itself: the throat, the gaps between the feathers of breast and wing, and the joints a little."""
    p = w.p
    _, s, arc, girth = w.of('neck')
    neck = w.among('neck')
    ragged = rough(p, .028, 3, 7)
    head = w.of('head')[0] > w.of('neck')[0]
    veins = np.exp(-(noise(np.stack([s / .024, arc / .010], 1).astype('f4'), 1., 9) / .13) ** 2)
    light = neck * throat_of(np.abs(arc) / girth, s, head, ragged) * (.55 + .45 * np.sin(s * 520)) * (1 - .6 * veins) * 1.0
    _, bs, barc, bgirth = w.of('body')
    limb = w.shape.limbs[w.shape.index['body']]
    way = limb.length - bs
    along = np.interp(way, *steps(limb.length, .024)).astype('f4')
    _, edge, _, length, _ = shingles(along, barc / np.interp(way, (0, .3, .7), (.020, .027, .030)).astype('f4'), 3)
    under = 1 - ease(length, .20, .55)
    breast = w.among('body') * ease(np.abs(barc) / bgirth, .35, .8) * (1 - ease(way, .25, .55))
    light = light + breast * under * (.5 + .5 * ease(rough(p, .05, 2, 77), -.3, .6)) * 1.6
    light = light + w.among('leg') * np.exp(-((p[:, 2] - KNEE[2]) / .022) ** 2) * .6
    return light[:, None] * LIGHT


def swells():
    out = []
    for s in (-1, 1):
        out += [Swell((s * .026, .340, 1.773), (.014, .022, .010), .005), Swell((s * .030, .345, 1.760), (.011, .012, .011), -.003), Swell((s * .020, .300, 1.728), (.016, .022, .016), .004)]
    # Lumps under the skin of the neck, where something grows.
    for y, z, rise in ((.366, 1.245, .010), (.338, 1.335, .007), (.206, 1.545, .009), (.214, 1.640, .006)): out.append(Swell((.004, y, z), (.020, .022, .026), rise))
    return out


def shape():
    limbs = [Limb('body', BODY, blend=.04), Limb('neck', NECK, up=(0, -1, 0), blend=.045), Limb('head', HEAD, blend=.018), Limb('bill', BILL, up=(0, 1, .3), blend=.006), Limb('lower', LOWER, up=(0, 1, .3), blend=.004)]
    for side in (-1, 1): limbs += [wing(side)] + leg(side)
    whole = Shape(limbs, swells(), drawing)
    whole.glow = glow
    return whole


# How it is cast: the size of the finest cubes in metres and how many triangles are kept, the space it fills, where the skin is cut
# round, and what is drawn finer than the rest.
FINISHED = .0025, 9000
BOX = (-.18, -.46, -.01), (.18, .54, 1.82)
CUTS = {'neck': (.45,)}
LARGER = {'head': 2., 'bill': 1.7, 'lower': 1.7, 'neck': 1.3}


def wanted(p):
    """The head, the joints and the feet need their points."""
    head, feet, joint = ease(p[:, 2], 1.65, 1.72), 1 - ease(p[:, 2], .02, .06), np.exp(-((p[:, 2] - KNEE[2]) / .05) ** 2)
    bill = ease(p[:, 1], .39, .42) * ease(p[:, 2], 1.5, 1.55)
    thin = (p[:, 2] < .85) * .55
    return np.clip(np.maximum.reduce([head, bill, feet * .8, joint * .7, thin]) + .12, 0, 1)
