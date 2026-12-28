"""The body of a flamingo that something has gone very wrong with, and the drawing of its skin.

Its legs are three metres long and have one joint too many. Two necks have grown together and part half way up, so it has two heads. It
is not pink from feathers any more: its skin peels like after a sunburn, below is raw meat, and light comes out where it bends.
"""
import numpy as np

from kit.sculpt import Limb, Shape, Swell, ease, mix, noise, patchwork, pebbles, rough

BIG, LOW, HIGH = 1.5, .960, 2.900         # how much larger than it should be; the hips of the old bird, and where they are now
GAPE = 10.                                # degrees the bills stand open in the model


def up(p, off=(0, 0, 0)):
    """A place or a row on the old bird, on the new one: larger, and on top of its legs."""
    x, y, z, *rest = p
    return (x * BIG + off[0], y * BIG + off[1], (z - LOW) * BIG + HIGH + off[2], *(r * BIG for r in rest))


# The old bird, in its own metres.
BODY = [(0, -.420, 1.010, .010, .008, .008), (0, -.360, 1.020, .034, .026, .026), (0, -.260, 1.042, .078, .064, .066), (0, -.130, 1.062, .112, .096, .108), (0, .010, 1.066, .122, .104, .132),
        (0, .130, 1.068, .106, .092, .116), (0, .215, 1.080, .072, .066, .078), (0, .265, 1.100, .044, .040, .046)]
TRUNK = [(0, .185, 1.080, .060, .056, .062), (0, .270, 1.115, .043, .040, .044), (0, .345, 1.190, .036, .032, .034), (.004, .360, 1.280, .042, .029, .032), (0, .338, 1.365, .046, .026, .028), (0, .322, 1.400, .040, .020, .022)]
NECK_A = [(-.016, .340, 1.350, .025, .024, .026), (-.052, .372, 1.420, .0230, .022, .024), (-.094, .438, 1.475, .0215, .021, .022), (-.120, .515, 1.490, .0220, .021, .023), (-.122, .585, 1.470, .0230, .022, .024), (-.115, .640, 1.455, .0255, .024, .026)]      # hangs ahead, low and crooked
NECK_B = [(.018, .338, 1.350, .024, .023, .025), (.056, .336, 1.440, .0215, .021, .023), (.092, .300, 1.530, .0205, .020, .022), (.106, .262, 1.625, .0210, .021, .022), (.098, .285, 1.720, .0225, .022, .023), (.080, .350, 1.780, .0250, .024, .026)]
HEAD = [(0, .245, 1.722, .016, .018, .016), (0, .285, 1.742, .029, .028, .026), (0, .335, 1.752, .034, .031, .029), (0, .385, 1.744, .029, .026, .020), (0, .420, 1.733, .024, .019, .010)]
BILL = [(0, .395, 1.738, .0240, .0180, .0050), (0, .440, 1.722, .0215, .0140, .0040), (0, .480, 1.696, .0205, .0110, .0040), (0, .506, 1.655, .0190, .0095, .0040), (0, .512, 1.615, .0145, .0080, .0040), (0, .505, 1.585, .0075, .0055, .0035), (0, .500, 1.575, .0025, .0025, .0020)]
LOWER = [(0, .385, 1.716, .0210, .0060, .0120), (0, .428, 1.702, .0215, .0060, .0200), (0, .462, 1.676, .0205, .0050, .0260), (0, .484, 1.640, .0180, .0040, .0230), (0, .490, 1.604, .0125, .0035, .0130), (0, .486, 1.584, .0040, .0025, .0030)]
OFF_A, OFF_B = np.array((-.115, .365, -.275)), np.array((.080, .055, .045))      # where each head sits, from the middle of the old one
OLD_HINGE = np.array((0, .418, 1.722))
HINGE_A, HINGE_B = (np.array(up(OLD_HINGE + off)) for off in (OFF_A, OFF_B))      # where the lower bills turn
EYE = np.array((.0300, .345, 1.760))
# (place, size, way it looks, head): one head has an eye on each side, the other has three on one side and none on the other.
EYES = [(np.array(up(EYE * (-1, 1, 1) + OFF_A)), .0150, (-1, .18, .10), 'A'), (np.array(up(EYE + OFF_A)), .0150, (1, .18, .10), 'A'),
        (np.array(up(EYE + OFF_B)), .0165, (1, .18, .10), 'B'), (np.array(up(EYE + OFF_B + (-.004, -.024, .013))), .0110, (.8, -.2, .6), 'B'), (np.array(up(EYE + OFF_B + (.002, -.021, -.012))), .0080, (1, -.3, -.2), 'B')]
HIP, KNEE, HOCK, HEEL = (.095, -.015, 2.900), (.150, .270, 2.060), (.140, -.320, 1.060), (.140, .010, .060)      # it has a knee that bends ahead and one that bends back
GOITRE = np.array(up((.014, .425, 1.190)))

BURNT, FRESH, MEAT, DEEP = (.66, .30, .27), (.84, .52, .45), (.36, .055, .050), (.14, .016, .024)
FLAKE, BLACK, IVORY, SINEW = (.86, .74, .62), (.050, .045, .050), (.72, .62, .50), (.70, .48, .40)
LIGHT = np.float32((1., .20, .42))        # what shines out of it


def leg(side):
    name, s = f"leg {'R' if side > 0 else 'L'}", side
    at = lambda p, *half: (s * p[0], *p[1:], *half)
    between = lambda a, b, t: np.asarray(a) + (np.asarray(b) - np.asarray(a)) * t
    limbs = [Limb(name, [at((.075, -.015, 2.98), .070, .078, .078), at(HIP, .054, .062, .060), at(between(HIP, KNEE, .30), .036, .042, .040), at(between(HIP, KNEE, .75), .020, .023, .022), at(KNEE, .056, .058, .064),
                         at(between(KNEE, HOCK, .10), .027, .029, .030), at(between(KNEE, HOCK, .5), .0150, .0165, .0165), at(between(KNEE, HOCK, .88), .0185, .0195, .0195), at(HOCK, .050, .056, .056),
                         at(between(HOCK, HEEL, .10), .0240, .0260, .0260), at(between(HOCK, HEEL, .55), .0135, .0145, .0145), at(between(HOCK, HEEL, .90), .0160, .0170, .0165), at(HEEL, .0200, .0200, .0200), at((.140, .020, .036), .0190, .0160, .0140)], up=(0, 1, 0), blend=.020)]
    ends = [(s * (HEEL[0] + np.sin(np.radians(a)) * far), .020 + np.cos(np.radians(a)) * far) for a, far in ((-30, .200), (6, .260), (44, .210), (176, .110))]
    root = s * HEEL[0], .020
    for n, (x, y) in enumerate(ends):
        half = (root[0] + x) / 2, (root[1] + y) / 2
        limbs.append(Limb(f'{name} toe {n}', [(*root, .028, .0165, .0155, .0150), (*half, .024, .0125, .0120, .0110), ((half[0] + x) / 2, (half[1] + y) / 2, .021, .0135, .0135, .0115), (x, y, .016, .0095, .0095, .0090), (x + (x - half[0]) * .10, y + (y - half[1]) * .10, .013, .004, .004, .004)], blend=.010))
    for n, (one, other) in enumerate(zip(ends[:3], ends[1:3])):            # torn web between them
        tip = (one[0] + other[0]) / 2, (one[1] + other[1]) / 2
        wide = np.hypot(one[0] - other[0], one[1] - other[1]) / 2
        way = lambda t: (root[0] + (tip[0] - root[0]) * t, root[1] + (tip[1] - root[1]) * t)
        limbs.append(Limb(f'{name} web {n}', [(*way(0), .020, .010, .005, .005), (*way(.40), .017, wide * .40, .0045, .0045), (*way(.66), .013, wide * .62, .0042, .0042), (*way(.74), .012, wide * .3, .004, .004)], blend=.010))
    return limbs


def wing(side):
    """What is left of a wing lies on the side of the body."""
    s = side
    rows = [(s * .080, .165, 1.110, .020, .036, .040), (s * .108, .110, 1.105, .026, .060, .066), (s * .116, -.020, 1.092, .022, .060, .062), (s * .098, -.160, 1.066, .016, .036, .036), (s * .070, -.250, 1.045, .008, .012, .012)]
    return Limb(f"wing {'R' if s > 0 else 'L'}", [up(r) for r in rows], up=(0, 0, 1), blend=.016)


def nearest(w):
    """Of every place, which limb it lies on, metres along that and round it, and to its underside."""
    k, here = w.share.argmax(0), np.arange(len(w.p))
    s, angle, girth = w.s[k, here], w.angle[k, here], np.zeros(len(w.p), 'f4')
    for n in np.unique(k): girth[k == n] = w.shape.limbs[n].girth(s[k == n])
    girth = np.maximum(girth, .004)
    return k, s, angle / np.pi * girth, girth


def drawing(w):
    bill = ease(w.among('bill') + w.among('lower'), .3, .7)
    shank = np.clip(w.among('leg'), 0, 1) * (1 - ease(w.p[:, 2], 2.62, 2.80))
    return patchwork(w, ((bill, bill_skin), ((1 - bill) * shank, leg_skin), ((1 - bill) * (1 - shank), peeling)))


def bends(p):
    """Where it bends: the joints of the legs, the fork of the necks and the goitre. 1 there, 0 away from it."""
    side = np.stack([np.where(p[:, 0] < 0, -1., 1.), 0 * p[:, 0] + 1, 0 * p[:, 0] + 1], 1)
    near = lambda at, wide: np.exp(-(((p - np.float32(at)) ** 2).sum(1)) / wide ** 2)
    joint = lambda at, wide: np.exp(-(((p - np.float32(at) * side) ** 2).sum(1)) / wide ** 2)
    return np.clip(joint(KNEE, .070) + joint(HOCK, .066) + .8 * joint(HEEL, .050) + .8 * joint(HIP, .10) + near(up((0, .335, 1.385)), .090) + near(GOITRE, .170), 0, 1)


def layers(w):
    """How much of the burnt skin is still there, and of the thin new skin below it. What has neither is meat."""
    p = w.p
    hold = rough(p, .36, 5, 1) + .07 * noise(p, .022, 9) - .60 * bends(p) + .02
    return ease(hold, .000, .010), ease(hold, -.085, -.060), hold


def meat(w):
    """Muscle: strings that run along the limb, wet, with white sinew between them."""
    k, s, arc, _ = nearest(w)
    grid = np.stack([arc / .0085, s / .12, k * 7.3], 1).astype('f4')
    strings = noise(grid, 1., 13) + .5 * noise(grid * np.float32((2.1, 1.4, 1)), 1., 14)
    cords = ease(noise(np.stack([arc / .030, s / .30, k * 3.1], 1).astype('f4'), 1., 15), .25, .6)
    gaps = 1 - ease(np.abs(noise(np.stack([arc / .024, s / .16, k * 5.7], 1).astype('f4'), 1., 16)), 0, .12)
    tone = mix(np.tile(np.float32(MEAT), (len(w.p), 1)), (.62, .19, .15), np.clip(.5 + .6 * strings, 0, 1) * .8)
    tone = mix(mix(tone, SINEW, cords * .55), DEEP, gaps * .85)
    return .0022 * strings + .0030 * cords - .0050 * gaps, tone, .80 - .2 * cords, gaps


def peeling(w):
    """Burnt skin that comes off in sheets with curled, dry edges, thin shining skin below it, and meat."""
    p = w.p
    burnt, fresh, hold = layers(w)
    low, tone, gloss, _ = meat(w)
    bump, number = pebbles(p, .011, 21)
    wrinkle = 1 - ease(np.abs(noise((p * (1, 1, .4)).astype('f4'), .022, 23)), 0, .14)
    curl = np.exp(-((hold - .010) / .012) ** 2)
    thin = mix(np.tile(np.float32(FRESH), (len(p), 1)), (.88, .62, .54), np.clip(.5 + .8 * rough(p, .05, 3, 25), 0, 1))
    veins = 1 - ease(np.abs(noise(p, .045, 27) + .4 * noise(p, .018, 28)), 0, .08)
    thin = mix(thin, (.45, .10, .20), veins * .55)
    dry = ease(rough(p, .035, 4, 29), .10, .5)
    burn = mix(np.tile(np.float32(BURNT), (len(p), 1)), (.33, .13, .12), np.clip(.45 + 1.3 * rough(p, .12, 3, 31), 0, 1) * .9)
    burn = mix(burn, FLAKE, np.clip(dry * .45 + curl * .8 + ease(bump, .6, .95) * .16, 0, 1))
    burn = mix(burn, DEEP, wrinkle * .45)
    tone = mix(mix(tone, thin, fresh), burn, burnt)
    # Hunger: ribs under the skin of the flanks.
    share, s, arc, girth = w.of('body')
    over = np.abs(arc) / np.maximum(girth, .02)
    rib = np.sin((s + .30 * np.abs(arc)) / .062 * 2 * np.pi) * share * ease(over, .22, .36) * (1 - ease(over, .66, .85))
    tone = mix(tone, DEEP, np.clip(-rib, 0, 1) * .5)
    lift = .0095 * rib + mix(mix(low, .0022 + .0010 * veins, fresh), .0062 + .0075 * curl + .0010 * ease(bump, .3, .9) - .0024 * wrinkle + .0016 * dry * number, burnt)
    under = np.exp(-((hold + .012) / .016) ** 2) * (1 - burnt)            # the shadow below a loose edge
    tone = mix(tone, DEEP, under * .65)
    for at, size, _, _ in EYES:
        around = np.linalg.norm(p - np.float32(at), axis=1) / size
        tone, lift = mix(tone, DEEP, (1 - ease(around, 1., 2.)) * .9), lift + .0036 * np.exp(-((around - 1.18) / .2) ** 2)
    return lift, tone, mix(mix(gloss, .72 + 0 * gloss, fresh), .20 + .08 * number, burnt)


def bill_skin(w):
    """Ivory at the root, black from the bend to the tip, chipped, with a comb of plates along the lips that has become a saw."""
    p = w.p
    k, s, arc, girth = nearest(w)
    names = [l.name for l in w.shape.limbs]
    upper = np.array([n.startswith('bill') for n in names])[k]
    over = np.abs(arc) / girth
    chips = ease(rough(p, .014, 3, 9), .35, .6)
    lip = np.exp(-((over - np.where(upper, .66, .34)) / .08) ** 2)
    comb = lip * np.abs(((s / .0125) % 1) - .5) * 2
    line = noise((p / (.003, .003, .045)).astype('f4'), 1., 3)
    black = ease(s + .02 * noise(p, .018, 5), .165, .190)
    crack = 1 - ease(np.abs(noise(p, .05, 11)), 0, .05)
    tone = mix(np.tile(np.float32(IVORY), (len(p), 1)), MEAT, (1 - ease(s, .015, .10)) * .8)
    tone = mix(mix(tone, BLACK, black * .95), DEEP, chips * .4 + crack * .5) * (1 + .08 * line)[:, None]
    tone = mix(tone, IVORY, comb * .75)
    return .0009 * line - .0016 * chips - .0020 * crack + .0052 * comb, tone, .60 - .2 * chips


def leg_skin(w):
    """Scales in rings where the leg is whole; at the joints they have burst, and the meat in them shines."""
    p = w.p
    _, s, arc, _ = nearest(w)
    burnt, fresh, hold = layers(w)
    raw = 1 - ease(hold + .16, -.05, .02)
    ring = np.abs(((s / .0150) % 1) - .5) * 2
    net, number = pebbles(p, .0110, 5)
    low, flesh, wet, _ = meat(w)
    groove = np.clip(1 - ease(ring, 0, .24), 0, 1) * .7 + (1 - ease(net, 0, .2)) * .5
    curl = np.exp(-((hold + .145) / .03) ** 2)
    tone = mix(np.tile(np.float32((.60, .23, .22)), (len(p), 1)), (.36, .12, .13), np.clip(.4 + rough(p, .10, 3, 3), 0, 1))
    tone = mix(mix(tone, FLAKE, np.clip(ease(rough(p, .03, 3, 7), .15, .5) * .45 + curl * .6, 0, 1)), DEEP, np.clip(groove, 0, 1) * .6) * (.86 + .28 * number)[:, None]
    lift = .0035 + ease(ring, .06, .4) * .0015 + ease(net, .05, .5) * .0008 + .0045 * curl
    return mix(lift, low, raw), mix(tone, flesh, raw), mix(.34 - .1 * np.clip(groove, 0, 1), wet, raw)


def glow(w):
    """What shines by itself: the meat in the joints, the goitre, and deep cracks in the meat everywhere."""
    p = w.p
    burnt, fresh, hold = layers(w)
    gaps = meat(w)[3]
    at = bends(p)
    soft = 1 - .85 * ease(w.among('bill') + w.among('lower'), .2, .6)
    light = ease(at, .18, .85) * (1 - burnt) * (.30 + .70 * gaps + .22 * noise(p, .03, 41)) + (1 - fresh) * gaps * .40
    veins = 1 - ease(np.abs(noise(p, .034, 43) + .4 * noise(p, .015, 44)), 0, .16)
    sac = np.exp(-(((p - np.float32(GOITRE)) ** 2).sum(1)) / .150 ** 2)
    light = np.clip(np.maximum(light, sac * (.62 - .52 * veins)) * soft, 0, 1)[:, None]
    return light * (LIGHT * (1 - light * .6) + np.float32((1., .80, .80)) * light * .6)


def swells():
    out = [Swell(tuple(GOITRE), (.130, .125, .150), .125), Swell(tuple(GOITRE + (.085, .010, .110)), (.062, .062, .070), .050), Swell(tuple(GOITRE + (-.080, .04, -.110)), (.064, .064, .066), .052), Swell(tuple(GOITRE + (.050, .06, -.130)), (.050, .050, .050), .036)]
    for y in np.arange(-.36, .16, .058): out.append(Swell(up((.006 * np.sin(y * 40), y, 1.162 - .55 * (y + .02) ** 2)), (.024, .030, .034), .026))       # the spine stands out like a saw
    for at, size, _, _ in EYES: out.append(Swell(tuple(at - np.array((np.sign(at[0] - (OFF_A[0] if at[0] < .02 else OFF_B[0]) * BIG) * .010, 0, 0))), (size * 1.6,) * 3, .006))
    for x, y, z, rise in ((-.074, .212, 1.560, .016), (.108, .280, 1.600, .015), (.060, .345, 1.470, .013), (-.030, .300, 1.440, .012)): out.append(Swell(up((x, y, z)), (.032, .034, .040), rise))
    for s in (-1, 1): out += [Swell(up((s * .075, -.10, .985)), (.060, .110, .060), -.022), Swell(up((s * .070, .10, .985)), (.060, .070, .050), .016)]      # hollow flanks
    return out


def shape():
    limbs = [Limb('body', [up(r) for r in BODY], blend=.05), Limb('neck', [up(r) for r in TRUNK], up=(0, -1, 0), blend=.055), Limb('neck A', [up(r) for r in NECK_A], up=(0, -1, 0), blend=.045), Limb('neck B', [up(r) for r in NECK_B], up=(0, -1, 0), blend=.045)]
    for mark, off in (('A', OFF_A), ('B', OFF_B)):
        moved = lambda rows, grow=1.: [up((r[0] + off[0], r[1] + off[1], r[2] + off[2], *r[3:])) for r in rows]
        limbs += [Limb(f'head {mark}', moved(HEAD), blend=.024), Limb(f'bill {mark}', moved(BILL), up=(0, 1, .3), blend=.008), Limb(f'lower {mark}', moved(LOWER), up=(0, 1, .3), blend=.005)]
    for side in (-1, 1): limbs += [wing(side)] + leg(side)
    whole = Shape(limbs, swells(), drawing)
    whole.glow = glow
    return whole


# How it is cast: the size of the finest cubes in metres and how many triangles are kept, the space it fills, where the skin is cut
# round, and what is drawn finer than the rest.
FINISHED = .0036, 20000      # there are thirty of them in one street
BOX = (-.40, -.70, -.01), (.36, 1.44, 4.28)
CUTS = {'neck': (.30,), 'leg R': (.95, 1.95), 'leg L': (.95, 1.95)}
LARGER = {f'{part} {mark}': size for mark in 'AB' for part, size in (('head', 1.9), ('bill', 1.6), ('lower', 1.6), ('neck', 1.2))}


def wanted(p):
    """The heads, the joints and the feet need their points."""
    head, feet = np.maximum(ease(p[:, 2], 4.00, 4.06), ease(p[:, 1], .84, .90)), 1 - ease(p[:, 2], .04, .10)
    bill = ease(p[:, 1], .56, .62) * ease(p[:, 2], 3.72, 3.80)
    thin = (p[:, 2] < 2.75) * .50
    return np.clip(np.maximum.reduce([head, bill, feet * .8, bends(p) * .8, thin]) + .16, 0, 1)
