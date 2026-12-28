"""The body of the mad pelican, and the drawing of its skin.

It was a brown pelican once. Now it stands as tall as a man and is nearly bald: sick wrinkled skin over ribs and a crooked spine, with
patches of feathers that never fell out. Its bag hangs down like a sack, thin enough to see that something in it still moves. One eye
is far too large, the other nearly gone. A third, small wing grows out of its back. In the model its wings are spread; bones fold them.
"""
import numpy as np

from kit.plumage import barbs, shingles
from kit.sculpt import Limb, Shape, Swell, ease, mix, noise, patchwork, pebbles, rough

GAPE = 14.                                # degrees the bill stands open in the model
HINGE = np.array((0, .285, 1.105))        # where the lower bill turns
BODY = [(0, -.50, .405, .020, .016, .016), (0, -.42, .420, .060, .040, .038), (0, -.30, .440, .108, .078, .074), (0, -.13, .470, .146, .112, .116),
        (0, .05, .505, .164, .132, .150), (0, .19, .540, .150, .126, .150), (0, .280, .585, .104, .096, .108), (0, .335, .625, .065, .060, .065)]
NECK = [(0, .250, .590, .082, .072, .082), (0, .300, .680, .060, .054, .060), (.012, .265, .780, .044, .042, .044), (.016, .215, .880, .038, .038, .038),
        (.004, .180, .970, .036, .037, .037), (0, .182, 1.050, .039, .041, .039), (0, .218, 1.110, .044, .045, .041)]
HEAD = [(0, .165, 1.120, .024, .026, .024), (0, .205, 1.132, .045, .040, .040), (0, .255, 1.140, .050, .042, .038), (0, .310, 1.135, .042, .034, .026),
        (0, .360, 1.123, .029, .022, .014)]
BILL = [(0, .315, 1.130, .034, .022, .009), (0, .400, 1.112, .027, .015, .006), (0, .520, 1.078, .023, .011, .005), (0, .660, 1.036, .026, .009, .005),
        (0, .745, 1.010, .025, .009, .006), (0, .785, .994, .017, .009, .008), (0, .800, .974, .008, .008, .008), (0, .797, .958, .003, .003, .003)]
BAG = [(0, -.012, .000, .018, .008, .022), (0, .040, .011, .038, .007, .080), (0, .130, .008, .070, .005, .150), (0, .230, .003, .094, .005, .215),
       (0, .325, -.002, .092, .005, .232), (0, .400, -.005, .062, .005, .165), (0, .455, -.006, .026, .005, .050), (0, .492, -.006, .007, .004, .006)]
SHOULDER, ELBOW, WRIST, FINGER = (.125, .175, .600), (.440, .040, .625), (.860, .215, .640), (1.130, .150, .640)
EYE, EYE_SIZE = np.array((.058, .268, 1.166)), .0400                       # the one that sees
BLIND, BLIND_SIZE = np.array((-.0415, .262, 1.146)), .0090                 # and the one that has nearly gone
SPARE = [(-.055, -.030, .600), (-.120, -.070, .700), (-.215, -.010, .790), (-.310, -.095, .775), (-.375, -.150, .735)]      # the third wing: root, shoulder, elbow, wrist, tip
HIP, KNEE, HEEL = (.075, -.060, .420), (.085, .030, .250), (.085, -.045, .055)

BROWN, DARK, PALE = (.335, .300, .262), (.150, .135, .125), (.545, .515, .470)
CHESTNUT, STRAW, WHITE = (.315, .150, .085), (.860, .760, .480), (.865, .845, .790)
HORN, PINK, BAGSKIN, GREY = (.520, .450, .320), (.600, .370, .305), (.560, .330, .190), (.205, .190, .180)
FLESH, COLD, SORE, VEIN = (.560, .390, .325), (.390, .330, .335), (.400, .085, .060), (.215, .085, .110)
LIGHT = np.float32((.78, .90, .16))       # the sick light of everything that has changed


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


def spare():
    """The wing that should not be there: thin, crooked, with two fingers that still have claws."""
    root, shoulder, elbow, wrist, tip = SPARE
    limbs = [Limb('spare', [(*root, .040, .040, .040), (*shoulder, .030, .028, .028), (-.168, -.030, .752, .019, .017, .017), (*elbow, .021, .019, .019), (-.262, -.052, .786, .013, .012, .012), (*wrist, .015, .013, .013), (*tip, .005, .005, .005)], up=(0, 1, 0), blend=.030),
             Limb('spare web', [(-.105, -.030, .685, .010, .004, .004), (-.175, .000, .735, .030, .004, .004), (-.235, -.030, .752, .034, .003, .003), (-.300, -.095, .752, .014, .003, .003)], up=(0, 1, 0), blend=.016)]
    return limbs + [Limb('spare finger', [(*wrist, .010, .010, .010), (-.352, -.070, .792, .007, .007, .007), (-.385, -.055, .775, .005, .005, .005)], up=(0, 1, 0), blend=.010)]


def drawing(w):
    bill, bag = w.among('bill'), w.among('bag')
    wings, legs = np.clip(w.among('wing') + w.among('spare'), 0, 1), w.among('leg')
    head, neck = w.among('head'), w.among('neck')
    bare = np.clip(bill + bag, 0, 1)
    bare = ease(bare, .3, .7)
    shank = legs * (1 - ease(w.p[:, 2], .235, .275))
    rest = np.clip(1 - bare - shank, 0, 1)
    top = np.clip(head + neck, 0, 1)
    return patchwork(w, ((bare * (bill >= bag), bill_skin), (bare * (bill < bag), bag_skin), (shank, leg_skin), (rest * top, lambda w: plucked(w, neck_skin)), (rest * (1 - top) * wings, lambda w: plucked(w, wing_skin)), (rest * (1 - top) * (1 - wings), lambda w: plucked(w, body_skin))))


def kept(p):
    """Where feathers are left: 0 bald, 1 covered. Patches with a hard, torn edge."""
    x = np.abs(p[:, 0])
    likes = .34 * np.exp(-((p[:, 2] - .66) / .07) ** 2) * (p[:, 1] > .12) - .40 * ease(p[:, 2], .80, .95) + .24 * ease(-p[:, 1], .24, .40) - .22 * ease(x, .30, .55)
    return ease(rough(p, .17, 4, 301) + .16 * rough(p, .022, 3, 303) + likes, .10, .24)


def plucked(w, feathered):
    """Skin like that of a plucked bird, and here and there what grew on it."""
    p = w.p
    left = kept(p)
    lift, tone, gloss = bald(w)
    here = np.nonzero(left > .01)[0]
    if len(here):
        up, colour, shine = feathered(w.only(here))
        t = left[here]
        lift[here], tone[here], gloss[here] = mix(lift[here], up + .0045, t), mix(tone[here], colour * .85, t), mix(gloss[here], shine, t)
    return lift, tone, gloss


def bald(w):
    """Goose bumps, folds, ribs, veins and sores."""
    p = w.p
    x, y, z = p.T
    bump, number = pebbles(p, .0125, 311)
    pore = ease(bump, .62, .9)
    folds = np.abs(noise((p * (1., .45, 1.)).astype('f4'), .034, 313) + .5 * noise(p, .015, 314))
    crease = 1 - ease(folds, .0, .11)
    share, s, arc, girth = w.of('body')
    over = np.abs(arc) / np.maximum(girth, .01)
    rib = np.sin((s + .35 * np.abs(arc)) / .046 * 2 * np.pi)
    thin = share * ease(over, .20, .34) * (1 - ease(over, .60, .78)) * ease(y, -.20, -.08) * (1 - ease(y, .16, .26))
    knots = share * np.exp(-(arc / .020) ** 2) * (.5 + .5 * np.sin(s / .040 * 2 * np.pi)) * (1 - ease(y, .12, .24))
    sore = ease(rough(p, .11, 4, 317), .30, .40)
    rim = np.exp(-((rough(p, .11, 4, 317) - .29) / .045) ** 2)
    veins = 1 - ease(np.abs(noise(p, .060, 321) + .4 * noise(p, .024, 322)), .0, .075)
    lift = .0017 * pore * (.4 + number) - .0024 * crease + .0066 * rib * thin + .013 * knots + .0020 * veins - .0045 * sore + .0035 * rim + .0035 * rough(p, .05, 2, 323)
    blotch = rough(p, .13, 4, 325)
    tone = mix(np.tile(np.float32(FLESH), (len(p), 1)), COLD, np.clip(.5 + 1.1 * blotch, 0, 1) * .85)
    tone = mix(tone, (.62, .53, .36), ease(rough(p, .08, 3, 327), .05, .5) * .45)
    tone = mix(tone, SORE, ease(rough(p, .22, 3, 329), .05, .45) * .40 + .22 * ease(z, .95, 1.10) + .3 * thin * (.5 - .5 * rib))
    tone = mix(tone, VEIN, veins * .55)
    tone = mix(tone, (.30, .16, .13), crease * .65)
    tone = mix(mix(tone, (.70, .56, .42), pore * .30), VEIN, np.exp(-((bump - .97) / .05) ** 2) * .5)       # an empty pore in every bump
    tone = mix(mix(tone, SORE, sore * .9), (.16, .070, .050), rim * .7)
    # Lids round both eyes: the large one pushes its own out.
    for at, size, wide in ((EYE, EYE_SIZE, .34), (BLIND, BLIND_SIZE, .6)):
        around = np.linalg.norm(p - np.float32(at), axis=1) / size
        lift = lift + (.0050 if size > .02 else .003) * np.exp(-((around - 1.12) / .10) ** 2) + .0025 * np.exp(-((around - 1.40) / .09) ** 2)
        tone = mix(tone, SORE, (1 - ease(around, 1.0, 1.0 + wide * 1.7)) * .85)
    return lift, tone, .34 + .10 * number + .42 * sore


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
    soiled = np.clip(.45 + 1.1 * rough(p, .06, 3, 43) + .5 * ease(p[:, 2], .70, .82), 0, 1)       # what runs out of the bag has dried on it
    tone = mix(tone, (.27, .22, .11), soiled * .85)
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


def bag_lines(w):
    """The thin skin of the bag: how far round, its folds, its veins, and the bones of the lower bill along its upper rim."""
    _, s, arc, girth = w.of('bag')
    over, side = np.abs(arc) / np.maximum(girth, .01), np.sign(arc)
    lump = rough(w.p, .07, 3, 5)
    folds = np.sin((over * 13 + 1.7 * lump + .7 * np.sin(s * 19)) * np.pi)
    net = np.abs(noise(np.stack([s / .055, arc / .060, side], 1).astype('f4'), 1., 7) + .42 * noise(np.stack([s / .022, arc / .024, side], 1).astype('f4'), 1., 8))
    return over, lump, folds, 1 - ease(net, .0, .13), np.exp(-((over - .28) / .045) ** 2), 1 - ease(over, .16, .22)


def bag_skin(w):
    """Skin stretched until light comes through it."""
    over, lump, folds, veins, rim, inside = bag_lines(w)
    deep = ease(over, .30, .42)
    lift = .0024 * folds * deep * (1 - ease(over, .7, .95)) + .0034 * veins * deep + .0060 * rim - .0035 * inside + .0008 * pebbles(w.p, .006, 3)[0]
    tone = mix(np.tile(np.float32(BAGSKIN), (len(w.p), 1)), (.62, .22, .13), np.clip(.45 + .8 * lump, 0, 1) * deep)
    tone = mix(tone, VEIN, veins * deep * .85)
    tone = mix(mix(tone, HORN, rim * .85), PINK, inside * .85)
    return lift, tone * (1 - .20 * deep * (.5 - .5 * folds))[:, None], .72 + .1 * inside


def glow(w):
    """Light in the bag, dark where veins cross it, and a little of it in the sores."""
    over, lump, folds, veins, rim, _ = bag_lines(w)
    light = ease(w.of('bag')[0], .5, .9) * ease(over, .34, .60) * (1 - .92 * veins) * (.20 + .30 * ease(lump, -.4, .5) + .10 * folds) * (1 - .6 * rim)
    skin = np.clip(1 - w.among('bill') - w.among('bag') - w.among('leg'), 0, 1) * (1 - kept(w.p))
    light = light + skin * .30 * ease(rough(w.p, .11, 4, 317), .42, .60)
    light = np.clip(light, 0, 1)[:, None]
    return light * (LIGHT * (1 - light) + np.float32((1., .95, .5)) * light)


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
    out = [Swell(tuple(EYE - (.022, 0, .004)), (.052, .054, .054), .022),   # the head swells round the large eye
           Swell((.034, .205, 1.175), (.040, .050, .040), .014), Swell((-.040, .262, 1.160), (.024, .034, .016), .010), Swell(tuple(BLIND), (.016, .018, .016), -.007),
           Swell((-.030, .185, 1.090), (.034, .040, .034), .016),          # growths on the head and the neck
           Swell((.045, .235, .860), (.036, .040, .044), .020), Swell((-.030, .300, .735), (.030, .034, .034), .014), Swell((.012, .150, 1.000), (.030, .034, .036), .012),
           Swell((-.120, .080, .560), (.070, .090, .070), .030), Swell((.060, -.100, .600), (.080, .120, .060), .026),            # a hump beside the spine
           Swell((.110, -.200, .430), (.070, .080, .060), .018), Swell((0, .060, .335), (.050, .200, .050), .022),                # the keel of the breast
           Swell((0, -.080, .370), (.110, .090, .060), -.018)]             # an empty belly behind it
    return out


def shape():
    limbs = [Limb('body', BODY, blend=.05), Limb('neck', NECK, up=(0, -1, 0), blend=.05), Limb('head', HEAD, blend=.025), Limb('bill', BILL, blend=.008), Limb('bag', tipped(BAG, GAPE + 18, HINGE), blend=.010)]
    for side in (-1, 1): limbs += wing(side) + leg(side)
    whole = Shape(limbs + spare(), swells(), drawing)
    whole.glow = glow
    return whole


# How it is cast: the size of the finest cubes in metres and how many triangles are kept, the space it fills, where the skin is cut
# round, and what is drawn finer than the rest.
FINISHED = .0028, 34000
BOX = (-1.17, -.54, -.01), (1.17, .84, 1.26)
CUTS = {'neck': (.32,)}
LARGER = {'head': 1.9, 'bill': 1.5, 'bag': 1.4, 'neck': 1.4, 'body': 1.2} | {f'wing {side}{part}': .8 for side in 'LR' for part in ('', ' skin')}


def wanted(p):
    """The head, the bag and the feet need their points most."""
    head, feet = ease(p[:, 2], 1.02, 1.10), 1 - ease(p[:, 2], .03, .08)
    bill = ease(p[:, 1], .30, .40) * ease(p[:, 2], .72, .80)
    trunk = .45 * (np.abs(p[:, 0]) < .22)
    return np.clip(np.maximum.reduce([head, bill, feet * .8, trunk]) + .14, 0, 1)
