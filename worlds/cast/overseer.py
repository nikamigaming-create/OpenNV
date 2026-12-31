"""The Overseer of Vault 13: a broad old man with a grey fringe, a full beard, brows like a roof and a nose that likes a drink.

All places are centimetres on the sculpt, seen from the front: x to his left hand, z up from the floor.
"""
from dataclasses import replace

import numpy as np

from .chart import Chart, curved, dots, hollows, line, noise
from .expressions import complete
from .hair import STEPS, Ground, Lock, carried, comb, roots, strands, strips
from .inside import eye_picture, eyeball, flesh_picture, level, middle, sorted_out, teeth_picture
from .piece import joined, loaded, smooth, unit

LAND, FORM = 'FCFallout1.esp', 0x043001f8        # whom the land has standing in his place
TITLE, HEIGHT, HAIR_COLOUR = 'Overseer', .98, (70, 69, 66)
CELL = 'FCF1vault13L2'
LEFT_IN_CHAIR = 0x433f, 0x6b53d                  # the minigun and its rounds: his chair fires them, he does not wear them
SUIT, NUMBER, UNDRESS = 'Overseer\'s Vault 13 Jumpsuit', '13', (0x431e,)      # what he wears now, and instead of what
MOUTH = 164.8

# Lines that a life of saying no has cut: corners, width, depth in millimetres.
CREASES = (
    (((-5.6, 175.2), (-3, 176.1), (0, 175.6), (3, 176.2), (5.4, 175.3)), .10, .55),
    (((-5.2, 176.6), (-2.5, 177.2), (.4, 176.8), (3.2, 177.3), (5.6, 176.5)), .11, .60),
    (((-4.1, 178.1), (-1, 178.4), (2, 178.2), (4.4, 178.0)), .12, .45),
    (((-.75, 172.6), (-.6, 173.8), (-.85, 175.0)), .09, .60),
    (((.7, 172.6), (.55, 173.9), (.75, 174.8)), .09, .60),
    (((-1.7, 170.7), (-3.2, 169.7), (-4.8, 170.1), (-5.5, 170.8)), .10, .50),
    (((1.7, 170.7), (3.2, 169.7), (4.8, 170.1), (5.5, 170.8)), .10, .50),
    (((-2.0, 169.9), (-3.6, 168.8), (-5.3, 169.2)), .11, .40),
    (((2.0, 169.9), (3.6, 168.8), (5.3, 169.2)), .11, .40),
    *((((s * 5.5, 171.1), (s * 6.3, 171.1 + rise * .5), (s * 7.3, 171.1 + rise)), .07, .40) for s in (-1, 1) for rise in (1.1, .3, -.5, -1.2)),
    *((((s * 2.2, 168.2), (s * 3.3, 166.9), (s * 4.1, 165.3), (s * 4.3, 163.9)), .12, .65) for s in (-1, 1)),
    *((((s * 5.2, 167.8), (s * 5.9, 166.6), (s * 5.8, 165.3)), .12, .35) for s in (-1, 1)),
)
SKIN = np.array([171, 127, 98]) / 255


def mixed(colour, other, share):
    return colour + (np.asarray(other) - colour) * np.asarray(share)[:, None]


def around(x, z, middle, size):
    return np.exp(-((x - middle[0]) / size[0]) ** 2 - ((z - middle[1]) / size[1]) ** 2)


def lips(x, z):
    """1 on the red of the lips."""
    line_of = MOUTH - .10 * np.cos(x * 1.9) + .02 * np.abs(x)
    wide = np.clip(1 - (np.abs(x) / 3.05) ** 2, 0, 1) ** .5
    return smooth((line_of + .72 * wide - z) / .18) * smooth((z - line_of + .85 * wide) / .2) * (np.abs(x) < 3.05)


def bearded(x, y, z):
    """1 where his beard grows: jaw, chin and the lower cheeks. No whiskers over the lip and none before the ears."""
    edge = 163.1 + 2.3 * smooth((np.abs(x) - 2.6) / 1.6) + .25 * np.sin(x * 5) * np.sin(x * 2.3)
    return smooth((edge - z) / .9) * smooth((z - 158.4) / 1.) * smooth((y - 3.5) / 1.8) * smooth((6.6 - np.abs(x)) / 1.2)


def haired(x, y, z):
    """1 where the hair of his head grows."""
    front = 178.6 - .35 * np.cos(x * 1.3)
    ear = 171.5 + 8 * smooth((y - 3.2) / 5.5)
    ears = smooth((np.abs(x) - 8.1) / .3) * smooth((174.5 - z) / .5)
    return smooth((z - np.where(y > 3, np.minimum(ear, front), 166.5 + .5 * (y + 6))) / 1.) * (1 - ears)


def skin(head, side=2048):
    """His face as two pictures: the colour, and the pores and lines as bumps with their shine in the fourth channel."""
    chart = Chart(head, side)
    x, y, z = (chart.place * 100).T
    face = smooth((chart.normal[:, 1] + .1) / .5) * smooth((y - 2) / 2)
    flat = np.c_[x, z]
    wander = np.c_[noise(chart.place, .009, 14), noise(chart.place, .007, 15)] * .13
    broken = .55 + .45 * noise(chart.place, .012, 16)
    cut = [(line(flat + wander, curved(corners), width) * broken + .55 * line(flat + wander, curved(corners), 3.4 * width)) * face * depth for corners, width, depth in CREASES]
    creases = np.max(cut, 0)
    pores = dots(chart.place, .0016, 1, .42) * (.45 + .55 * noise(chart.place, .02, 2))
    grain = noise(chart.place, .0011, 3) * .5 + noise(chart.place, .0028, 4)
    leather = noise(chart.place * [1, 1, 2.2], .006, 5)
    nose = around(x, z, (0, 168.0), (2.3, 1.7)) * smooth((y - 9.5) / 1.5)
    beard, hair, mouth = bearded(x, y, z), haired(x, y, z), lips(x, z) * smooth((y - 8) / 1)
    split = mouth * np.sin(x * 23 + 2 * noise(chart.place, .004, 6))

    height = -creases * 1e-3 - np.maximum(pores, 0) * (.05e-3 + .09e-3 * nose) + grain * .018e-3 + leather * .05e-3 + split * .05e-3

    deep = chart.spread(np.clip(hollows(head, 3) / .0006, -1, 1)) * .55 + chart.spread(np.clip(hollows(head, 14) / .003, -1, 1)) * .45
    blotch = noise(chart.place, .018, 7) * .6 + noise(chart.place, .007, 8) * .4
    colour = np.tile(SKIN, (len(x), 1)) * (1 + .055 * blotch + .03 * grain)[:, None]
    colour = mixed(colour, (.76, .60, .43), .35 * face * smooth((z - 174) / 2))                         # the forehead is sallow
    cheeks = around(np.abs(x), z, (5.2, 168.6), (2.2, 1.7)) * face
    colour = mixed(colour, (.63, .30, .24), np.clip(.80 * nose + .50 * cheeks * (1 + .5 * blotch), 0, .85))
    ears = smooth((np.abs(x) - 8.2) / .6) * smooth((z - 165) / 1)
    colour = mixed(colour, (.62, .33, .26), .45 * ears)
    veins = smooth(1 - np.abs(noise(chart.place, .0048, 9)) / .05) * smooth(noise(chart.place, .012, 10) + .35)
    colour = mixed(colour, (.50, .16, .17), .38 * veins * np.clip(nose * 1.2 + cheeks, 0, 1))
    pits = around(np.abs(x), z, (3.5, 170.6), (2.2, 1.0)) * face
    colour = mixed(colour, (.36, .20, .19), .62 * pits)                                                    # he has not slept
    spots = dots(chart.place, .011, 11, .22) * smooth(noise(chart.place, .03, 12) + .5)
    colour = mixed(colour, (.40, .24, .16), .55 * spots * (1 - mouth))
    colour = mixed(colour, (.55, .28, .23), .75 * mouth)
    chin = around(x, z, (0, 166.0), (3.6, .9)) * (1 - mouth) * face
    bristles = dots(chart.place, .0011, 13, .34)
    colour = mixed(colour, (.42, .39, .37), .30 * chin)
    colour = mixed(colour, (.72, .70, .66), .55 * bristles * np.clip(chin * 1.3, 0, 1))
    colour = mixed(colour, (.40, .37, .335), .78 * beard)
    colour = mixed(colour, (.44, .42, .385), .88 * hair)
    colour *= (1 - .42 * np.clip(deep, 0, 1) + .10 * np.clip(-deep, 0, 1))[:, None]
    colour *= (1 - .30 * creases / .65 - .18 * np.maximum(pores, 0))[:, None]

    shine = np.clip(.055 + .05 * nose + .035 * around(x, z, (0, 176), (5, 2)) * face + .10 * mouth - .05 * beard - .05 * hair, .005, 1)
    bumps = chart.bumps(height)
    return np.dstack([np.clip(chart.picture(colour), 0, 1), np.ones((side, side))]), np.dstack([bumps, chart.picture(shine)])


def fringe(places):
    """His hair falls from the crown to all sides, and in front straight over the forehead."""
    way = unit(places - np.array([0, -.012, 1.835]))
    way[:, 0] *= 1 - .45 * smooth((places[:, 1] - .02) / .06)
    return unit(way + np.array([0, .12, -.45]))


def outward(places):
    """A beard grows down and out from the jaw."""
    return unit(unit(places - np.array([0, .03, 1.69])) * [.45, .35, 0] + np.array([0, .02, -1]))


def hedge(places):
    """The hairs of a brow lean outwards over the eye, and up at the outer end."""
    side = np.abs(places[:, 0])
    return unit(np.c_[np.sign(places[:, 0]) * (.5 + 8 * side), np.full(len(places), .8), 10 * (side - .042)])


def grown(head, way, layers, seed):
    """Layers of locks, the lowest first. A layer: how many, where on the head, and what kind."""
    chance, ground = np.random.default_rng(seed), Ground(head)
    laid = [strips(*comb(ground, roots(head, where, many, chance), way, lock, chance), lock, chance) for many, where, lock in layers]
    return carried(joined(laid), ground, 3 * STEPS)


def hair(head, x, y, z):
    """The mop on his head, in three layers from the ears up. The lowest hides the skin."""
    grows, top = haired(x, y, z), smooth((z - 175) / 2)
    return grown(head, fringe, (
        (520, grows, Lock((.024, .036), (.011, .016), .003, .002, .15)),
        (560, grows, Lock((.030, .046), (.008, .013), .007, .005, .28)),
        (420, grows * top, Lock((.040, .060), (.007, .011), .011, .008, .38))), 13)


def beard(head, x, y, z):
    """Full and round under the chin, short on the cheeks."""
    grows = bearded(x, y, z)
    chin = grows * smooth((5.8 - np.abs(x)) / 3) * smooth((y - 5) / 3)
    return grown(head, outward, (
        (460, grows, Lock((.009, .015), (.006, .009), .002, .002, .35)),
        (420, grows, Lock((.014, .024), (.005, .008), .004, .005, .35, True)),
        (380, chin, Lock((.024, .042), (.005, .0085), .006, .010, .30, True))), 33)


def brows(head, x, y, z):
    """Two hedges that hang over the eyes and rise at their outer ends."""
    side = np.abs(x)
    middle = 172.75 + .05 * side + .5 * smooth((side - 4) / 2)
    grows = smooth(1.2 - np.abs(z - middle) / .7) * smooth((side - .7) / .5) * smooth((6.4 - side) / .8) * smooth((y - 6) / 2)
    return grown(head, hedge, ((230, grows, Lock((.010, .018), (.0035, .006), .003, .007, .35, True)),), 7)


BROW_HEIGHT = 1.7285                             # metres from the floor
IRON, GREY = (.36, .43, .50), (.96, .95, .90)   # his eyes, his hair


def broad(places):
    """From the sculpt to the man: wider everywhere, flatter on top, a thicker nose, and never quite the same on both sides."""
    x, y, z = places.T
    nose = np.exp(-(x / .021) ** 2 - ((z - 1.681) / .013) ** 2) * smooth((y - .098) / .02)
    out = places.copy()
    out[:, 0] = x * (1 + .075 * smooth((z - 1.50) / .10) + .20 * nose)
    out[:, 1] = y + .003 * nose
    out[:, 2] = z - .07 * np.maximum(z - 1.745, 0) + .0012 * smooth((y - .06) / .04) * np.sin(x * 34) * smooth((z - 1.62) / .05)
    return out


def woken(head):
    """The sculpt sleeps a little. His lids go up by a quarter, and close all the way from there."""
    lift = -.28 * (head.moves['BlinkLeft'] + head.moves['BlinkRight'])
    moves = {k: v * 1.28 if k.startswith('Blink') else v for k, v in head.moves.items()}
    return replace(head, points=head.points + lift, moves=moves)


def person(sculpt):
    """Everything of him that is not clothes: for each part its piece, its colour and its bumps, and what kind of part it is."""
    raw, things = loaded(sculpt)
    raw = woken(raw).shaded()
    face, bumps = skin(raw)
    head = complete(raw.changed(broad), BROW_HEIGHT).shaded()
    x, y, z = (raw.points * 100).T
    light, solid, combed = strands(5)
    locks = np.dstack([light[..., None] * GREY, solid]), np.dstack([combed, np.full(light.shape, .10)])
    out = {'head': (head, face, bumps, 'head'), 'hair': (hair(head, x, y, z), *locks, 'hair'), 'beard': (beard(head, x, y, z), *locks, 'beard'), 'brows': (brows(head, x, y, z), *locks, 'beard')}
    within = sorted_out(things)
    for side in ('left', 'right'):
        at = middle(within[side])
        eye, half = eyeball(replace(within[side], points=within[side].points + broad(at[None])[0] - at).shaded())
        picture = eye_picture(half, IRON, 3)
        out[side] = eye, picture, level(picture.shape), 'eye'
    painted = {'gums': flesh_picture(within['gums'], (.40, .15, .14), .3, 21), 'tongue': flesh_picture(within['tongue'], (.50, .21, .20), .35, 23),
               'upper': teeth_picture(within['upper'], (.74, .66, .49), 1, 25), 'lower': teeth_picture(within['lower'], (.72, .63, .46), -1, 27)}
    for name, (colour, wet) in painted.items():
        out[name] = complete(within[name].changed(broad), BROW_HEIGHT).shaded(), colour, wet, 'flesh'
    return out
