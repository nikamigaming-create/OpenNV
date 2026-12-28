"""The body of a pelican that is too big and not quite right in the head, and the drawing of its feathers.

A brown pelican of the Florida coast, half as large again as it should be: grey-brown shingled body, chestnut neck, pale straw-coloured
head, a long hooked bill with a bag under it, thick grey legs with webbed feet. In the model its wings are spread; bones fold them.
"""
import numpy as np

from kit.plumage import barbs, shingles
from kit.sculpt import Limb, Shape, Swell, ease, mix, noise, patchwork, pebbles, rough

GAPE = 14.                                # degrees the bill stands open in the model
HINGE = np.array((0, .285, 1.105))        # where the lower bill turns
BODY = [(0, -.50, .405, .020, .016, .016), (0, -.42, .420, .060, .040, .038), (0, -.30, .440, .108, .078, .074), (0, -.13, .470, .146, .112, .116),
        (0, .05, .505, .164, .132, .150), (0, .19, .540, .150, .126, .150), (0, .30, .585, .108, .100, .112), (0, .365, .630, .070, .064, .070)]
NECK = [(0, .270, .590, .085, .075, .085), (0, .350, .680, .066, .060, .066), (0, .340, .780, .050, .048, .050), (0, .275, .880, .044, .044, .044),
        (0, .215, .970, .041, .042, .042), (0, .200, 1.050, .042, .044, .042), (0, .225, 1.110, .045, .046, .042)]
HEAD = [(0, .165, 1.120, .024, .026, .024), (0, .205, 1.132, .045, .040, .040), (0, .255, 1.140, .050, .042, .038), (0, .310, 1.135, .042, .034, .026),
        (0, .360, 1.123, .029, .022, .014)]
BILL = [(0, .315, 1.130, .034, .022, .009), (0, .400, 1.112, .027, .015, .006), (0, .520, 1.078, .023, .011, .005), (0, .660, 1.036, .026, .009, .005),
        (0, .745, 1.010, .025, .009, .006), (0, .785, .994, .017, .009, .008), (0, .800, .974, .008, .008, .008), (0, .797, .958, .003, .003, .003)]
BAG = [(0, -.012, .000, .018, .008, .022), (0, .040, .011, .035, .007, .066), (0, .140, .008, .033, .005, .088), (0, .260, .001, .029, .005, .070),
       (0, .380, -.005, .024, .005, .036), (0, .460, -.006, .017, .005, .015), (0, .492, -.006, .007, .004, .006)]
SHOULDER, ELBOW, WRIST, FINGER = (.125, .175, .600), (.440, .040, .625), (.860, .215, .640), (1.130, .150, .640)
EYE, EYE_SIZE = np.array((.0445, .262, 1.150)), .0150
HIP, KNEE, HEEL = (.075, -.060, .420), (.085, .030, .250), (.085, -.045, .055)

BROWN, DARK, PALE = (.335, .300, .262), (.150, .135, .125), (.545, .515, .470)
CHESTNUT, STRAW, WHITE = (.315, .150, .085), (.860, .760, .480), (.865, .845, .790)
HORN, PINK, BAGSKIN, GREY = (.600, .540, .420), (.600, .370, .305), (.250, .235, .195), (.205, .215, .215)


def tipped(rows, degrees, at):
    c, s = np.cos(np.radians(degrees)), np.sin(np.radians(degrees))
    return [(x + at[0], y * c + z * s + at[1], -y * s + z * c + at[2], *rest) for x, y, z, *rest in rows]


def wing(side):
    """The arm of a wing and the skin in front of its elbow."""
    name, s = f"wing {'R' if side > 0 else 'L'}", side
    at = lambda p, *half: (s * p[0], *p[1:], *half)
    arm = [(s * .05, .13, .560, .060, .070, .080), at(SHOULDER, .056, .050, .056), (s * .280, .110, .618, .046, .032, .034), at(ELBOW, .040, .026, .028), (s * .640, .120, .634, .035, .021, .022),
           at(WRIST, .030, .018, .018), (s * 1.000, .190, .641, .022, .012, .012), at(FINGER, .008, .006, .006)]
    web = [(s * .10, .235, .600, .020, .012, .014), (s * .280, .190, .622, .050, .010, .011), (s * .420, .150, .628, .078, .009, .010), (s * .520, .150, .631, .078, .008, .009), (s * .720, .195, .637, .036, .008, .008), (s * .870, .232, .640, .012, .008, .008)]
    return [Limb(name, arm, blend=.035), Limb(name + ' skin', web, blend=.025)]


def leg(side):
    name, s = f"leg {'R' if side > 0 else 'L'}", side
    limbs = [Limb(name, [(s * .070, -.070, .470, .062, .070, .066), (s * HIP[0], *HIP[1:], .052, .058, .054), (s * .082, .000, .310, .034, .038, .036), (s * KNEE[0], *KNEE[1:], .020, .022, .021),
                         (s * .085, .000, .165, .0140, .0150, .0150), (s * HEEL[0], *HEEL[1:], .0150, .0165, .0165), (s * .087, .000, .028, .0170, .0130, .0130)], up=(0, 1, 0), blend=.022)]
    toes = [(-34, .115), (-4, .150), (24, .135), (74, .085)]
    ends = [(s * (.086 + np.sin(np.radians(a)) * far), -.022 + np.cos(np.radians(a)) * far) for a, far in toes]
    for n, (x, y) in enumerate(ends):
        half = (s * .086 + x) / 2, (-.022 + y) / 2
        limbs.append(Limb(f'{name} toe {n}', [(s * .086, -.022, .020, .0120, .0110, .0100), (*half, .015, .0100, .0095, .0085), (x, y, .011, .0072, .0070, .0065), (x * 1.0 + (x - half[0]) * .10, y + (y - half[1]) * .10, .009, .003, .003, .003)], blend=.010))
    for n, (one, other) in enumerate(zip(ends, ends[1:])):                # the web joins all four toes
        tip = (one[0] + other[0]) / 2, (one[1] + other[1]) / 2
        wide = np.hypot(one[0] - other[0], one[1] - other[1]) / 2
        root = s * .086, -.022
        way = lambda t: (root[0] + (tip[0] - root[0]) * t, root[1] + (tip[1] - root[1]) * t)
        limbs.append(Limb(f'{name} web {n}', [(*way(0), .014, .008, .004, .004), (*way(.45), .011, wide * .48, .0035, .0035), (*way(.86), .008, wide * .90, .0032, .0032), (*way(.94), .0075, wide * .55, .003, .003)], blend=.008))
    return limbs


def drawing(w):
    bill, bag = w.among('bill'), w.among('bag')
    wings, legs = w.among('wing'), w.among('leg')
    head, neck = w.among('head'), w.among('neck')
    bare = np.clip(bill + bag, 0, 1)
    bare = ease(bare, .3, .7)
    shank = legs * (1 - ease(w.p[:, 2], .235, .275))
    rest = np.clip(1 - bare - shank, 0, 1)
    top = np.clip(head + neck, 0, 1)
    return patchwork(w, ((bare * (bill >= bag), bill_skin), (bare * (bill < bag), bag_skin), (shank, leg_skin), (rest * top, neck_skin), (rest * (1 - top) * wings, wing_skin), (rest * (1 - top) * (1 - wings), body_skin)))


def feathers(along, across, high, seed):
    """The relief of small feathers, and how to shade them."""
    up, edge, side, length, number = shingles(along, across, seed)
    lines = barbs(side, length, 9)
    shaft = np.exp(-(side / .09) ** 2) * (length < .93)
    return high * (.75 * up + .10 * lines + .16 * shaft - .35 * side ** 2), ease(edge, 0, .10), length, number, shaft, lines


def body_skin(w):
    """Grey-brown shingles, each with a paler edge, darker and streaked below."""
    _, s, arc, girth = w.of('body')
    p, limb = w.p, w.shape.limbs[w.shape.index['body']]
    way = limb.length - s                                                 # from the chest to the tail
    size = np.interp(way, (0, .3, .6, .9), (.026, .032, .038, .040)).astype('f4')
    along = np.interp(way, *steps(limb.length, .030)).astype('f4')
    lift, rim, length, number, shaft, lines = feathers(along, arc / size, .0040, 3)
    over = np.abs(arc) / girth
    tone = mix(np.tile(np.float32(BROWN), (len(p), 1)), DARK, ease(over, .55, .85) * .75)
    tone = tone * (.80 + .40 * number)[:, None]
    tone = mix(tone, PALE, (1 - rim) * .55 * (1 - ease(over, .6, .85) * .5) + shaft * .25)
    tone = mix(tone, DARK, (1 - ease(length, .25, .60)) * .5)
    tone = mix(tone, WHITE, ease(rough(p, .02, 2, 8), .55, .8) * .35 * ease(over, .5, .8))
    return lift + .004 * rough(p, .09, 2, 5), tone * (.92 + .08 * lines)[:, None], .16 + .06 * number


def steps(length, first):
    """Feathers grow longer from the chest towards the tail."""
    s = np.linspace(0, length, 80)
    return s, np.cumsum(np.gradient(s) / (first * (.72 + .55 * s / length)))


def wing_skin(w):
    """Rows of small coverts across the arm, from its leading edge backwards."""
    p = w.p
    x = np.abs(p[:, 0])
    front = np.interp(x, (.1, .3, .5, .72, .88, 1.13), (.255, .235, .222, .232, .245, .165))
    back = front - p[:, 1] + (p[:, 2] < .62) * .013
    lift, rim, length, number, shaft, lines = feathers((back / .021).astype('f4'), (x / .027).astype('f4'), .0032, 13)
    tone = mix(np.tile(np.float32(BROWN), (len(p), 1)), PALE, (1 - rim) * .6 + shaft * .2 + ease(p[:, 2], .62, .64) * .12)
    tone = mix(tone * (.78 + .44 * number)[:, None], DARK, (1 - ease(length, .2, .6)) * .5)
    return lift, tone * (.92 + .08 * lines)[:, None], .16 + .05 * number


def neck_skin(w):
    """Short soft feathers, hairlike on the nape: chestnut behind, white down the sides, straw yellow on the crown."""
    p = w.p
    _, s, arc, girth = w.of('neck')
    _, hs, harc, hgirth = w.of('head')
    head = w.of('head')[0] > w.of('neck')[0]
    along = np.where(head, .52 + (.20 - hs), s * -1. + .55)
    across, over = np.where(head, harc, arc), np.where(head, np.abs(harc) / hgirth, np.abs(arc) / girth)
    ragged = rough(p, .030, 3, 7)
    lift, rim, length, number, shaft, lines = feathers((along / .0135).astype('f4'), (across / .0125).astype('f4'), .0020, 23)
    streak = noise(np.stack([across / .003, along / .035], 1), 1., 31)
    nape = (1 - ease(over + .10 * ragged, .26, .40)) * (1 - ease(p[:, 2], 1.10, 1.135))
    crown = ease(p[:, 2] + .012 * ragged, 1.085, 1.125)
    tone = mix(np.tile(np.float32(WHITE), (len(p), 1)), CHESTNUT, np.clip(nape + (1 - ease(p[:, 2] + .03 * ragged, .66, .76)) * .8, 0, 1))
    tone = mix(tone, STRAW, crown * .85 * (.6 + .4 * number))
    tone = mix(tone, BROWN, (1 - ease(p[:, 2] + .04 * ragged, .58, .68)) * .9)
    tone = tone * (.84 + .20 * number + .10 * streak)[:, None]
    # The skin round the eye is bare, pink and wrinkled.
    side = np.where(p[:, 0] < 0, -1., 1.)
    around = np.linalg.norm(p - EYE * np.stack([side, 0 * side + 1, 0 * side + 1], 1), axis=1) / EYE_SIZE
    bare = 1 - ease(around + .25 * ragged, 1.9, 2.5)
    rings = .5 + .5 * np.cos(around * 13 + 2 * ragged)
    tone = mix(tone, np.float32(PINK), bare * .9) * (1 - .35 * bare * (1 - rings))[:, None]
    lift = mix(lift + .0011 * streak, .0010 * rings + .0040 * np.exp(-((around - 1.22) / .20) ** 2), bare)
    return lift, tone, mix(.14 + .05 * number, .5 + 0 * number, bare)


def bill_skin(w):
    """Horn in long plates with scratches, a red ridge, and a hooked yellow nail."""
    p = w.p
    _, s, arc, girth = w.of('bill')
    over = np.abs(arc) / girth
    length = w.shape.limbs[w.shape.index['bill']].length
    t = s / length
    line = noise(np.stack([arc / .004, s / .10], 1).astype('f4'), 1., 3)
    chips = ease(rough(p, .010, 3, 9), .45, .7)
    groove = np.exp(-((over - .36) / .045) ** 2) * ease(t, .04, .12) * (1 - ease(t, .80, .88))
    lift = .0012 * line - .0032 * groove - .0009 * chips + .0014 * np.exp(-(over / .12) ** 2) - .0010 * np.exp(-((t - .86) / .012) ** 2)
    tone = mix(np.tile(np.float32(HORN), (len(p), 1)), PINK, np.clip(np.exp(-((over - .20) / .16) ** 2) * (1 - ease(t, .4, .85)) + ease(over, .7, .9) * .5, 0, 1) * .65)
    tone = mix(tone, (.72, .58, .26), ease(t, .85, .89) * .8)
    tone = mix(tone * (1 + .10 * line)[:, None], DARK, np.clip(groove * .8 + chips * .35 + ease(rough(p, .05, 3, 19), .2, .8) * .4, 0, 1))
    return lift, tone, .55 - .2 * chips


def bag_skin(w):
    """Loose leather with folds that run along it and veins across; the two thin bones of the lower bill along its upper rim."""
    p = w.p
    _, s, arc, girth = w.of('bag')
    over, side = np.abs(arc) / girth, np.sign(arc)
    lump = rough(p, .05, 3, 5)
    folds = np.sin((over * 15 + 1.6 * lump + .6 * np.sin(s * 23)) * np.pi)
    deep = ease(over, .34, .50)
    veins = np.exp(-(noise(np.stack([s / .030, arc / .05, side], 1).astype('f4'), 1., 7) / .10) ** 2)
    rim = np.exp(-((over - .28) / .07) ** 2)
    inside = 1 - ease(over, .16, .22)
    lift = .0026 * folds * deep + .0009 * veins * deep + .0050 * rim - .0035 * inside + .0008 * pebbles(p, .006, 3)[0]
    tone = mix(np.tile(np.float32(BAGSKIN), (len(p), 1)), (.36, .31, .20), np.clip(.5 + .7 * lump, 0, 1) * deep)
    tone = mix(tone, (.44, .22, .18), veins * deep * .5)
    tone = mix(tone, HORN, rim * .85)
    tone = mix(tone, PINK, inside * .85)
    return lift, tone * (1 - .22 * deep * (.5 - .5 * folds))[:, None], .42 + .2 * inside


def leg_skin(w):
    """Grey plates like tiles down the front of the shank, fine net on the web."""
    p = w.p
    best, ring, web = (np.zeros(len(p), 'f4') for _ in range(3))
    for name, k in w.shape.index.items():
        if not name.startswith('leg'): continue
        t = np.abs(((w.s[k] / .0095) % 1) - .5) * 2
        ring, best = np.where(w.share[k] > best, t, ring), np.maximum(best, w.share[k])
        if ' web ' in name: web += w.share[k]
    net, number = pebbles(p, .0085, 5)
    web = np.clip(web * 1.3, 0, 1)
    plate = mix(ease(ring, .06, .4) * .0014, ease(net, .05, .5) * .0007, web)
    groove = mix(1 - ease(ring, 0, .25), 1 - ease(net, 0, .22), web)
    tone = mix(np.tile(np.float32(GREY), (len(p), 1)), (.33, .33, .30), np.clip(.4 + .8 * rough(p, .03, 3, 3), 0, 1))
    return plate, mix(tone, (.09, .09, .085), groove * .7) * (.88 + .24 * number)[:, None], .38 - .1 * groove


def swells():
    out = []
    for s in (-1, 1):
        out += [Swell((s * .040, .255, 1.166), (.020, .032, .014), .010),    # the ridge over the eye that makes it glare
                Swell((s * .046, .262, 1.150), (.016, .018, .016), -.004),
                Swell((s * .034, .205, 1.118), (.022, .030, .024), .006)]
    # A tuft that stands off the back of the head.
    out.append(Swell((0, .160, 1.150), (.016, .026, .018), .014))
    return out


def shape():
    limbs = [Limb('body', BODY, blend=.05), Limb('neck', NECK, up=(0, -1, 0), blend=.05), Limb('head', HEAD, blend=.025), Limb('bill', BILL, blend=.008), Limb('bag', tipped(BAG, GAPE + 18, HINGE), blend=.010)]
    for side in (-1, 1): limbs += wing(side) + leg(side)
    return Shape(limbs, swells(), drawing)


# How it is cast: the size of the finest cubes in metres and how many triangles are kept, the space it fills, where the skin is cut
# round, and what is drawn finer than the rest.
FINISHED = .003, 16000
BOX = (-1.17, -.54, -.01), (1.17, .84, 1.22)
CUTS = {'neck': (.32,)}
LARGER = {'head': 1.9, 'bill': 1.5, 'bag': 1.2, 'neck': 1.2} | {f'wing {side}{part}': .7 for side in 'LR' for part in ('', ' skin')}


def wanted(p):
    """The head and the feet need their points. The wings lie under feathers."""
    head, feet = ease(p[:, 2], 1.02, 1.10), 1 - ease(p[:, 2], .03, .08)
    bill = ease(p[:, 1], .30, .40) * ease(p[:, 2], .72, .80)
    return np.clip(np.maximum(np.maximum(head, bill), feet * .8) + .12, 0, 1)
