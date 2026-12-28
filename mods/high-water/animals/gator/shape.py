"""The body of an alligator, 3.4 metres long, and the drawing of its skin.

Plain American alligator: broad round snout, two rows of high scales on the tail that meet in one, six to eight rows of keeled plates
on the back, a small shield of plates on the neck, a pale smooth belly. It stands in its high walk, mouth a little open.
"""
import numpy as np

from kit.sculpt import Limb, Shape, Swell, chance, ease, mix, noise, patchwork, pebbles, rough, tiles

GAPE = 20.                                # degrees the mouth stands open in the model
HINGE = np.array((0, .80, .315))          # where the lower jaw turns
BACK = [(0, .88, .345, .118, .072, .070), (0, .78, .338, .128, .085, .085), (0, .66, .326, .134, .092, .098), (0, .50, .318, .165, .112, .112),
        (0, .28, .312, .215, .132, .138), (0, .02, .306, .238, .138, .150), (0, -.24, .300, .212, .132, .140), (0, -.44, .294, .165, .128, .124),
        (0, -.68, .272, .118, .124, .108), (0, -.98, .228, .086, .112, .095), (0, -1.32, .160, .058, .092, .076), (0, -1.66, .092, .036, .070, .052),
        (0, -1.96, .052, .018, .046, .030), (0, -2.16, .034, .007, .016, .012)]
SKULL = [(0, .74, .350, .112, .062, .050, 2.4), (0, .84, .356, .128, .066, .042, 2.8), (0, .94, .358, .124, .058, .036, 3.), (0, 1.03, .352, .123, .044, .032, 3.),
         (0, 1.13, .347, .121, .036, .029, 3.), (0, 1.21, .347, .120, .036, .027, 2.8), (0, 1.255, .349, .106, .036, .026, 2.5), (0, 1.285, .346, .074, .026, .020, 2.2), (0, 1.297, .344, .030, .010, .010, 2.)]
JAW = [(0, -.05, -.010, .108, .028, .052, 2.4), (0, .05, -.012, .116, .020, .050, 2.6), (0, .16, -.012, .117, .016, .044, 2.8), (0, .27, -.010, .114, .015, .036, 2.8),
       (0, .37, -.008, .112, .015, .031, 2.6), (0, .425, -.007, .096, .014, .027, 2.4), (0, .455, -.007, .066, .011, .020, 2.2), (0, .468, -.007, .026, .006, .008, 2.)]
ROWS = .057                               # metres between two rows of plates on the back
CREST_MEETS = -1.38                       # where the two rows on the tail become one
EYE = np.array((.067, .930, .4195))
EYE_SIZE = .0180
TEETH_APART = .0245
LIPS = (.06, .108, .0095), (.13, .112, .0085), (.20, .112, .0070), (.27, .110, .0055), (.34, .110, .0045), (.41, .098, .0040)   # along the jaw, aside, how full
LIP = .006                                # how far the teeth stand out for it

OLIVE, BLACK, WORN = (.205, .205, .150), (.095, .098, .080), (.36, .35, .275)
FLANK, CREAM, MUD = (.33, .325, .225), (.74, .69, .53), (.15, .13, .095)
ALGAE = (.20, .27, .13)
SHELL, SCAR, WEED = (.62, .60, .53), (.50, .44, .38), (.095, .135, .065)
MOUTH, GUM = (.74, .56, .47), (.60, .38, .33)


def turned(rows, degrees, at):
    """Rows of a limb that lies along +Y, tipped down and brought to its place."""
    c, s = np.cos(np.radians(degrees)), np.sin(np.radians(degrees))
    return [(x + at[0], y * c + z * s + at[1], -y * s + z * c + at[2], *rest) for x, y, z, *rest in rows]


def leg(side, front):
    """A leg and its toes. Front feet have five toes, hind feet four."""
    name, s = f"{'front' if front else 'hind'} {'R' if side > 0 else 'L'}", side
    if front:
        line = [(.10, .42, .285, .060, .060, .060), (.175, .40, .255, .058, .058, .056), (.238, .345, .190, .045, .047, .045), (.262, .345, .135, .037, .040, .038),
                (.258, .40, .070, .032, .032, .030), (.262, .455, .034, .036, .024, .024), (.268, .495, .023, .036, .017, .018)]
        toes = [(-38, .062, .0100), (-16, .078, .0110), (4, .084, .0115), (24, .074, .0105), (46, .058, .0095)]
        root = (.267, .488, .022)
    else:
        line = [(.09, -.40, .290, .085, .085, .080), (.170, -.375, .262, .082, .082, .076), (.250, -.300, .205, .062, .064, .060), (.278, -.300, .150, .046, .050, .048),
                (.266, -.395, .085, .035, .040, .036), (.266, -.425, .050, .034, .036, .034), (.272, -.370, .030, .038, .024, .024), (.280, -.290, .023, .040, .017, .018)]
        toes = [(-26, .092, .0115), (-7, .112, .0125), (11, .110, .0120), (31, .090, .0105)]
        root = (.279, -.300, .022)
    limbs = [Limb(name, [(s * x, *rest) for x, *rest in line], up=(s * .7, 0, .7), blend=.045)]
    for n, (way, far, thick) in enumerate(toes):
        c, d = np.cos(np.radians(way)), np.sin(np.radians(way))
        spread = lambda u, z, r: (s * (root[0] + d * u), root[1] + c * u, z, r, r * .95, r * .8)
        limbs.append(Limb(f'{name} toe {n}', [spread(-.02, .022, thick * 1.2), spread(far * .35, .021, thick * 1.12), spread(far * .7, .016, thick), spread(far, .011, thick * .72), spread(far + .008, .010, thick * .3)], blend=.014))
    for n, (one, other) in enumerate(zip(toes, toes[1:])):               # skin between the toes
        way, far = (one[0] + other[0]) / 2, min(one[1], other[1]) * (.30 if front else .62)
        c, d = np.cos(np.radians(way)), np.sin(np.radians(way))
        limbs.append(Limb(f'{name} web {n}', [(s * (root[0] + d * u), root[1] + c * u, .014, w, .0045, .0045) for u, w in ((0, .012), (far * .6, .014), (far, .016), (far + .008, .008))], blend=.012))
    return limbs


def claws(front):
    """Where the claws stand, for the horn that is made apart: only the three inner toes have them."""
    limbs = {l.name: l for side in (-1, 1) for l in leg(side, front) if ' toe ' in l.name and int(l.name[-1]) < 3}
    return limbs


def drawing(w):
    """The skin at each place: how far it stands out, its colour, its gloss."""
    head = np.maximum(w.of('skull')[0], w.of('jaw')[0])
    legs = np.clip((w.among('front') + w.among('hind')) * 1.15, 0, 1)
    head = ease(head, .25, .75)
    return patchwork(w, ((head, head_skin), ((1 - head) * legs, leg_skin), ((1 - head) * (1 - legs), body_skin)))


def plain(w, lump, dark):
    """The ground colour, olive with black clouds."""
    return mix(np.tile(np.float32(OLIVE), (len(w.p), 1)), BLACK, np.clip(dark + .5 * lump, 0, 1))


def body_skin(w):
    """Plates with keels on the back, blades on the tail, round scales on the sides, smooth plates on the belly."""
    p, y = w.p, w.p[:, 1]
    _, s, arc, girth = w.of('back')
    over = np.abs(arc)
    lump = rough(p, .09, 3, 3)
    small = np.interp(y, (-2.1, -.5, .5, .8), (.46, .86, 1., .8)).astype('f4')
    rows = np.interp(y, *row_table()).astype('f4')
    wide = .047 * np.interp(y, (-2.1, -1.4, -.5, .3), (.35, .55, .9, 1.)).astype('f4')

    # Bony plates are rounded and lie apart in softer skin. Each has its own size, and a keel that rises towards its back end.
    wobble = .10 * noise(p, .05, 6)
    _, x, along, cell = tiles(rows + wobble * .5, arc / wide + wobble, 0.)
    luck, more = chance(cell, 5), chance(cell, 8)
    reach = ((np.abs(x) / (.40 + .07 * more)) ** 2.6 + (np.abs(along) / (.43 + .04 * luck)) ** 3.2)
    column = np.floor(over / wide)
    ends = np.interp(y, (-2.2, -1.3, -.6, .1, .46, .50, .54, .58, .70, .74), (.03, .05, .115, .172, .125, .02, .02, .092, .092, 0)).astype('f4')
    plated = 1 - ease(over + .016 * luck, ends - .008, ends + .010)
    plate = 1 - ease(reach, .55, 1.15)
    ridge = np.clip(1 - np.abs(x + .05 * (more - .5)) * 3.6, 0, 1) ** 1.15
    keel = ridge * (.30 + .70 * ease(-along, -.40, .34)) * (1 - ease(np.abs(along), .36, .47))
    high = np.interp(column, (0, 1, 2, 3, 4), (.013, .019, .022, .016, .010)).astype('f4') * (.7 + .6 * luck) * small
    between, seed = pebbles(np.stack([s, arc], 1), .009, 4)
    back = plate * (.0052 + .0012 * rough(p, .012, 2, 15)) + keel * high + (1 - plate) * ease(between, .1, .7) * .0014

    # The crest: a row of blades on each side of the tail's top that meet in one.
    apart = np.interp(y, (CREST_MEETS - .06, CREST_MEETS + .10, -.75, -.40), (0, .015, .054, .100)).astype('f4')
    blade = np.interp(y, (-2.14, -1.95, -1.45, -1.0, -.62, -.34), (.012, .036, .060, .054, .034, .004)).astype('f4') * (.85 + .3 * chance(cell[:, :1], 2))
    off = np.abs(over - apart) / (.0080 + .009 * ease(y, -1.3, -.4))
    saw = ease(-along, -.50, .36) * ease(.5 - np.abs(along), 0, .10)
    crest = np.clip(1 - off, 0, 1) ** .7 * blade * (.16 + .84 * saw)

    # The sides: oval scales, large ones scattered between small ones.
    q = np.stack([s * .8, arc], 1)
    big, number = pebbles(q, .030, 2)
    fine, other = pebbles(q, .0125, 7)
    large = number > .60
    side_scale = np.where(large, ease(big, .12, .80) * .0062, ease(fine, .05, .7) * .0024)
    belly = ease(over, girth * .66, girth * .76)
    flat_edge, _, by, _ = tiles(rows, arc / .036, 0.)
    belly_scale = ease(flat_edge, .01, .07) * .0022 + .0004 * by
    # Skin hangs in folds on the neck and along the flank.
    folds = .0050 * np.sin(y * 58 + 2.4 * lump + over * 9) * ease(over, .07, .15) * ease(y, .42, .60) + .0035 * np.sin(over * 85 + 3 * lump) * ease(over, .16, .21) * (1 - ease(np.abs(y), .30, .45))
    lift = mix(mix(side_scale, belly_scale, belly), back, plated) + crest + folds * (1 - belly) + .003 * lump * (1 - belly)

    tone = plain(w, lump, .42)
    tone = mix(tone, FLANK, ease(over, girth * .42, girth * .68) * .85 * (1 - plated))
    bands = ease(np.sin(y * 17.5 + lump * 1.6), .35, .95) * ease(over, .06, .13) * (1 - ease(y, .2, .45))
    tone = mix(tone, FLANK, bands * .5)
    tone = mix(tone, CREAM, belly * .92)
    worn = np.clip(plated * keel * 1.3 + np.clip(crest / .03, 0, 1) * .8, 0, 1)
    tone = mix(tone, WORN, worn * (.35 + .45 * luck) * .8)
    low = np.where(plated > .5, 1 - plate, np.where(belly > .5, 1 - ease(flat_edge, 0, .05), 1 - ease(np.where(large, big, fine), 0, .3)))
    tone = mix(tone, MUD, low * .6)
    tone = tone * (1 + .20 * (np.where(plated > .5, luck, other) - .5))[:, None]
    algae = ease(rough(p, .05, 3, 77), .15, .7) * (1 - belly) * (1 - worn)
    tone = mix(tone, ALGAE, algae * .35)
    gloss = .42 + .22 * worn - .20 * low + .10 * belly - .1 * algae
    return lift + noise(p, .004, 9) * .0002, tone, gloss


def leg_skin(w):
    """Small round scales, rings on the toes, pale undersides."""
    p = w.p
    lump = rough(p, .09, 3, 3)
    scale, number = pebbles((p * (1, 1, 1.25)).astype('f4'), .0165, 21)
    best, up, toe, ring = (np.zeros(len(p), 'f4') for _ in range(4))
    for name, k in w.shape.index.items():
        if not name.startswith(('front', 'hind')): continue
        more = w.share[k] > best
        up, best = np.where(more, np.cos(w.angle[k]), up), np.maximum(best, w.share[k])
        if ' toe ' in name:
            toe += w.share[k]
            ring += w.share[k] * np.abs(((w.s[k] / .0125) % 1) - .5) * 2
    toe = np.clip(toe * 1.5, 0, 1)
    lift = mix(ease(scale, .08, .7) * (.0026 + .0022 * number), ease(ring, .08, .5) * .0014 + .0002, toe)
    groove = mix(1 - ease(scale, 0, .28), 1 - ease(ring, 0, .3), toe)
    tone = mix(plain(w, lump, .5), CREAM, ease(-up, .1, .8) * .55)
    tone = mix(tone, MUD, groove * .6) * (1 + .25 * (number - .5))[:, None]
    return lift + noise(p, .004, 9) * .0002, tone, .40 - .15 * groove


def head_skin(w):
    """Bone with skin grown to it: pits and ridges on top, small scales on the cheeks, a pale rim along the lips, and the mouth."""
    p = w.p
    x, lump = np.abs(p[:, 0]), rough(p, .09, 3, 3)
    skull, s, arc, girth = w.of('skull')
    jaw, js, jarc, jgirth = w.of('jaw')
    lower = jaw > skull
    over = np.where(lower, np.abs(jarc) / jgirth, np.abs(arc) / girth)
    # Inside the mouth: the underside of the skull and the top of the jaw, within the lips.
    inside = np.clip((~lower) * ease(over, .70, .76) * ease(s, .10, .16) + lower * (1 - ease(over, .20, .27)) * ease(js, .10, .15), 0, 1)
    pits, _ = pebbles(p, .013, 31)
    cracks = np.abs(noise(p, .034, 41))
    cheek, number = pebbles(p, .011, 51)
    bony = (~lower) * (1 - ease(over, .42, .56))
    top = .0030 * rough(p, .024, 3, 61) - .0016 * (1 - ease(cracks, .0, .09)) - .0016 * ease(pits, .45, .95)
    flank = .0021 * ease(cheek, .06, .6) + .0014 * rough(p, .02, 2, 71)
    under = .0012 * ease(tiles(js / .021, jarc / .026)[0], .02, .10)
    lift = np.where(lower & (over > .62), under, mix(flank, top, bony))
    tooth = np.abs(((np.where(lower, js, s) / TEETH_APART + .5 * lower) % 1) - .5) * 2
    lip = np.exp(-((over - np.where(lower, .33, .66)) / .06) ** 2)
    lift = lift + lip * (.0045 + .0025 * tooth)                       # the lip swells over every tooth
    ridges = .0011 * np.sin(p[:, 1] * 260 + 9 * noise(p, .03, 81)) * ease(x, .012, .05)
    lift = mix(lift, ridges, inside)

    tone = mix(plain(w, lump, .52), WORN, bony * ease(rough(p, .03, 3, 91), .0, .7) * .45)
    tone = mix(tone, FLANK, (1 - bony) * .45)
    pale = np.where(lower, ease(over, .36, .52), 0.) + np.clip(lip * 1.1, 0, 1) * .8 * (.45 + .55 * ease(noise(p, .035, 13), -.35, .35))
    tone = mix(tone, CREAM, np.clip(pale, 0, 1) * .85)
    tone = mix(tone, MUD, np.where(bony > .5, 1 - ease(cracks, 0, .07), 1 - ease(cheek, 0, .25)) * .5)
    flesh = mix(np.tile(np.float32(MOUTH), (len(p), 1)), GUM, np.clip(ease(x, .055, .085) + .3 * noise(p, .02, 17), 0, 1))
    tone = mix(tone, flesh * (.55 + .45 * ease(p[:, 1], .84, 1.05))[:, None], inside)
    side = np.where(p[:, 0] < 0, -1, 1)
    around = np.linalg.norm((p - EYE * np.stack([side, 0 * side + 1, 0 * side + 1], 1)) / (1, 1.25, 1), axis=1) / EYE_SIZE
    lids = np.exp(-((around - 1.35) / .22) ** 2)
    lift = lift + lids * .0035 + .0018 * np.exp(-((around - 2.1) / .2) ** 2)
    tone = mix(tone, BLACK, (1 - ease(around, 1.0, 1.7)) * .8)
    return lift, tone, .40 + .12 * bony + .42 * inside


def aged(w):
    """The same skin after sixty years more, for Old Glory: plates worn down, barnacles in clusters, long scars and a coat of weed."""
    lift, tone, gloss = drawing(w)
    p = w.p
    _, s, arc, girth = w.of('back')
    trunk = np.clip(w.of('back')[0] + w.of('skull')[0], 0, 1)
    top = trunk * (1 - ease(np.abs(arc) / girth, .50, .72))
    lift = mix(lift, np.minimum(lift, .012 + .25 * lift), top * .7)

    # Three claws once went over her right side, and something with a propeller over her back.
    scars = np.zeros(len(p), 'f4')
    for start, slope, deep in ((.30, .55, 1.), (.24, .55, .8), (.18, .55, .9)):
        off = (p[:, 1] - start - slope * (arc - .12) + .012 * noise(p, .06, 41)) / .009
        scars = np.maximum(scars, np.exp(-off ** 2) * ease(arc, .02, .06) * (1 - ease(arc, .24, .30)) * deep)
    for start in (-.62, -.70, -.78, -.86, -.94):
        off = (p[:, 1] - start - .9 * arc + .010 * noise(p, .05, 43)) / .008
        scars = np.maximum(scars, np.exp(-off ** 2) * (1 - ease(np.abs(arc + .02), .07, .10)))
    scars *= trunk
    lift, tone = lift - .006 * scars, mix(tone, SCAR, scars * .75)

    weed = ease(rough(p, .07, 4, 51), -.10, .45) * top
    strands = noise(np.stack([s / .05, arc / .006, 0 * s], 1).astype('f4'), 1., 53)
    lift, tone = lift + weed * (.0016 + .0014 * strands), mix(tone, WEED, weed * (.62 + .2 * strands))

    where = ease(rough(p, .055, 3, 61), .22, .50) * trunk * (1 - ease(np.abs(arc) / girth, .66, .80)) * (1 - scars)
    for size, seed in ((.0150, 63), (.0085, 67)):
        cone, number = pebbles(np.stack([s, arc], 1).astype('f4'), size, seed)
        grown = where * (number > .45)
        shell = ease(cone, .04, .34) * grown
        crater = ease(cone, .70, .90) * grown
        lift = lift + size * (.42 * shell - .34 * crater)
        tone = mix(mix(tone, SHELL, shell * (.75 + .25 * number)), BLACK, crater * .8)
        gloss = gloss * (1 - .5 * shell)
    return lift, tone, np.clip(gloss - .16 * weed, .05, 1)


def row_table():
    """Which row of plates lies at which place along the body: they stand closer towards the tip of the tail."""
    y = np.linspace(-2.25, .95, 200)
    apart = ROWS * np.interp(y, (-2.2, -1.5, -.5, .4, .9), (.52, .74, .97, 1., .85))
    return y, np.cumsum(np.gradient(y) / apart)


def swells():
    """Lumps and hollows that no limb gives."""
    out = []
    for s in (-1, 1):
        out += [Swell((s * .054, .920, .408), (.042, .058, .044), .038),        # the bony roof over the eye
                Swell((s * .058, .868, .412), (.050, .050, .030), .010),        # the corners of the skull behind it
                Swell((s * .024, 1.246, .386), (.020, .024, .016), .010),       # nostrils on their cushion
                Swell((s * .023, 1.250, .397), (.0075, .012, .010), -.012),
                Swell((s * .114, 1.195, .352), (.030, .036, .030), .008),       # the snout widens over the great teeth
                Swell((s * .114, 1.055, .345), (.030, .050, .030), .005),
                Swell((s * .110, .80, .318), (.050, .070, .060), .016),         # the muscle of the jaw
                Swell((s * .088, .838, .372), (.012, .034, .008), -.006)]       # the slit of the ear
    out.append(Swell((0, .985, .392), (.030, .050, .020), -.006))
    # Both lips are full, so that the closed mouth is a line. Towards the corner they need more.
    for y, wide, much in LIPS:
        for s in (-1, 1):
            out.append(Swell((s * wide, HINGE[1] + y, HINGE[2] + .010), (.020, .050, .017), much))
            low, = turned([(s * wide * .97, y, .002)], GAPE, HINGE)
            out.append(Swell(low, (.020, .050, .015), much))
    return out


def shape(skin=drawing):
    limbs = [Limb('back', BACK, blend=.05), Limb('skull', SKULL, blend=.035), Limb('jaw', turned(JAW, GAPE, HINGE), blend=.028)]
    for front in (True, False):
        for side in (-1, 1): limbs += leg(side, front)
    return Shape(limbs, swells(), skin)


# How it is cast: the size of the finest cubes in metres and how many triangles are kept, the space it fills, where the skin is cut
# round, and what is drawn finer than the rest.
FINISHED = .004, 34000
BOX = (-.42, -2.25, -.02), (.42, 1.36, .56)
CUTS = {'back': (1.05, 2.1)}
LARGER = {'skull': 1.7, 'jaw': 1.5}


def wanted(p):
    """The head and the feet need their points, the belly does not."""
    head = ease(p[:, 1], .70, .90)
    feet = (1 - ease(p[:, 2], .05, .12)) * ((np.abs(p[:, 0]) > .15) & (p[:, 1] > -.7))
    top = ease(p[:, 2], .33, .42) * .5
    return np.clip(np.maximum(np.maximum(head, feet * .9), top + .15), 0, 1)
