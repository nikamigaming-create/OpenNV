"""The vault suit: blue cloth with a broad yellow strip, a high yellow collar, a belt, boots, and the number of the vault on its back."""
import numpy as np

from . import body
from .chart import Chart, curved, hollows, line, noise
from .hair import Ground
from .piece import Piece, smooth

SIDE = 2048
BLUE, YELLOW, LEATHER, BRASS = (.105, .165, .335), (.70, .50, .115), (.215, .145, .09), (.52, .40, .20)
BELT, BELT_WIDE = 1.035, .042
NECK = .092                                      # how wide the hole for his neck is, as suit_shape.py cuts it
# The figures as strokes: places across and up, in heights of the figure.
FIGURES = {'1': (((-.16, .30), (.02, .47), (.02, -.5)),),
           '3': (((-.24, .36), (-.02, .49), (.22, .34), (.16, .08), (-.04, .02)), ((-.04, .02), (.20, -.06), (.26, -.32), (0, -.5), (-.27, -.34)))}


def loaded(path):
    store = np.load(path)
    return {name: Piece(*(store[f'{name}/{what}'] for what in ('points', 'uv', 'faces', 'own'))).shaded() for name in ('suit', 'boots')}


def hold(piece):
    """The bones that move the cloth: those of the skin below it."""
    points, _, names, weights = body.measured()
    ground = Ground(Piece(points, points[:, :2], np.zeros((0, 3), int), np.arange(len(points)), normals=points))
    piece.weights = ground.said(weights, ground.near(piece.points, 8))
    return names


def ring(rows, across=96, start=0.):
    """A closed band from its rows of rims: each a function of the angle, giving places. The picture runs once around."""
    turn = np.linspace(0, 2 * np.pi, across + 1) + start
    points = np.stack([row(turn) for row in rows], 0)
    high = len(rows)
    uv = np.stack(np.meshgrid(np.linspace(0, 1, across + 1), np.linspace(.99, .01, high)), -1)
    cell = np.arange(high * (across + 1)).reshape(high, across + 1)
    own = cell.copy()
    own[:, -1] = own[:, 0]
    a, b, c, d = cell[:-1, :-1], cell[:-1, 1:], cell[1:, :-1], cell[1:, 1:]
    faces = np.concatenate([np.stack([a, b, c], -1).reshape(-1, 3), np.stack([b, d, c], -1).reshape(-1, 3)])
    return Piece(points.reshape(-1, 3), uv.reshape(-1, 2), faces, own.ravel()).shaded()


def around(cloth, near, what, most):
    """Something about the marked points in each direction: ``most`` picks one number out of many."""
    angle = np.arctan2(cloth.points[near, 0], cloth.points[near, 1])
    turn = np.linspace(-np.pi, np.pi, 73)
    found = np.array([most(what[near][np.abs((angle - t + np.pi) % (2 * np.pi) - np.pi) < .13]) for t in turn])
    even = np.array([found[np.arange(k - 2, k + 3) % 72].mean() for k in range(72)])
    return lambda at: np.interp((at + np.pi) % (2 * np.pi) - np.pi, turn, np.r_[even, even[0]])


def collar(cloth):
    """A low band on the rim of the neck, higher behind than in front. It leans in towards the neck."""
    out_there, tall = np.hypot(cloth.points[:, 0], cloth.points[:, 1]), cloth.points[:, 2]
    near = (out_there < NECK + .03) & (tall > 1.4)
    far, high = around(cloth, near, out_there, np.min), around(cloth, near, tall, np.max)

    def rim(out, up):
        return lambda turn: np.c_[np.sin(turn) * (far(turn) + out), np.cos(turn) * (far(turn) + out), high(turn) + up]
    return ring([rim(o, u) for o, u in ((.013, -.008), (.0135, -.003), (.010, .001), (.005, .006), (.0005, .014), (-.0025, .0205), (-.0050, .0215), (-.0070, .018), (-.0060, .006), (-.0045, -.010))])


def waist(cloth):
    return around(cloth, np.abs(cloth.points[:, 2] - BELT) < BELT_WIDE * .8, np.hypot(cloth.points[:, 0], cloth.points[:, 1]), np.max)


def belt(cloth):
    far = waist(cloth)

    def rim(out, up):
        return lambda turn: np.c_[np.sin(turn) * (far(turn) + out), np.cos(turn) * (far(turn) + out), np.full(len(turn), BELT + up * BELT_WIDE / 2) - .006 * np.cos(turn)]
    return ring([rim(o, u) for o, u in ((-.004, 1.), (.003, 1.), (.0048, .9), (.0052, 0), (.0048, -.9), (.003, -1.), (-.004, -1.))], 128, np.pi)


def buckle(cloth):
    """A plate with a rim in the middle of the belt."""
    far = float(waist(cloth)(np.zeros(1))[0])
    steps = np.linspace(-1, 1, 9)
    x, up = np.meshgrid(steps, steps)
    edge = np.maximum(np.abs(x), np.abs(up))
    deep = np.where(edge > .99, -.004, np.where(edge > .74, .0085, .0062))
    points = np.stack([x * .029, far + deep - .9 * x ** 2 * .0035, BELT - .006 + up * .0255], -1).reshape(-1, 3)
    cell = np.arange(81).reshape(9, 9)
    a, b, c, d = cell[:-1, :-1], cell[:-1, 1:], cell[1:, :-1], cell[1:, 1:]
    faces = np.concatenate([np.stack([a, c, b], -1).reshape(-1, 3), np.stack([b, c, d], -1).reshape(-1, 3)])
    return Piece(points, np.stack([x * .49 + .5, up * .49 + .5], -1).reshape(-1, 2), faces, np.arange(81)).shaded()


def figure(flat, number, at, tall):
    """1 on the painted number."""
    out = np.zeros(len(flat))
    for k, sign in enumerate(number):
        middle = at[0] + (k - (len(number) - 1) / 2) * tall * .62, at[1]
        for stroke in FIGURES[sign]:
            corners = np.array(stroke) * tall + middle
            out = np.maximum(out, line(flat, corners if sign == '1' else curved(corners), tall * .115, taper=False))
    return smooth((out - .30) / .08)


def mixed(colour, other, share):
    return colour + (np.asarray(other) - colour) * np.asarray(share)[:, None]


def cloth_picture(cloth, number):
    chart = Chart(cloth, SIDE)
    x, y, z = chart.place.T
    front = smooth(chart.normal[:, 1] / .25)
    back = smooth(-chart.normal[:, 1] / .25)
    torso = np.abs(x) < .3
    strip = smooth((.0245 - np.abs(x)) / .0015) * front * smooth((z - .93) / .01) * torso
    side = np.abs(x)
    seams = np.max([line(np.c_[y, z], [(.012, .2), (.012, 1.02)], .0016, False) * (side < .3),                                        # outer legs
                    line(np.c_[side, z], curved([(.20, 1.26), (.185, 1.36), (.18, 1.45), (.19, 1.55)]), .0016, False),                  # sleeves
                    line(np.c_[side, z], [(.10, 1.05), (.115, 1.25), (.13, 1.44)], .0014, False) * front,                                 # long darts
                    line(np.c_[x, z], [(0, .75), (0, 1.03)], .0016, False) * back,
                    line(np.c_[side, z], [(.03, 1.47), (.20, 1.43)], .0014, False) * back,                                               # the yoke
                    smooth(1 - np.abs(side - .0245) / .0016) * front * (z > .93) * torso], 0)
    zip_ = smooth(1 - side / .0016) * front * torso * (z > .93)
    print_ = figure(np.c_[x, z], number, (0, 1.325), .15) * back
    grain = noise(chart.place, .0017, 1) * .6 + noise(chart.place, .004, 2) * .4
    ripple = noise(chart.place * [1, 1, .45], .012, 3)
    height = strip * .0007 + print_ * .0002 - seams * .0011 - zip_ * .0012 + grain * .00006 + ripple * .0004

    deep = chart.spread(np.clip(hollows(cloth, 2) / .0009, -1, 1)) * .6 + chart.spread(np.clip(hollows(cloth, 8) / .004, -1, 1)) * .4
    fade = noise(chart.place, .06, 4) * .5 + noise(chart.place, .017, 5) * .5
    colour = np.tile(BLUE, (len(x), 1)) * (1 + .13 * fade + .07 * grain)[:, None]
    rubbed = np.clip(-deep, 0, 1) * .45 + .35 * np.exp(-((z - .52) / .07) ** 2) * front + .3 * np.exp(-((side - .42) / .06) ** 2) * back
    colour = mixed(colour, (.24, .31, .45), np.clip(rubbed, 0, .7))                                     # knees, elbows and folds are worn pale
    gold = np.tile(YELLOW, (len(x), 1)) * (1 + .10 * fade)[:, None]
    chipped = smooth((noise(chart.place, .006, 6) + .72 - .3 * np.clip(-deep, 0, 1)) / .14)
    colour = mixed(colour, gold, strip * .97)
    colour = mixed(colour, gold, print_ * chipped * .95)
    colour = mixed(colour, (.12, .10, .08), .30 * smooth(noise(chart.place, .05, 7) + .1) * smooth((.55 - z) / .3))
    colour = mixed(colour, (.10, .085, .07), .8 * zip_)
    colour *= (1 - .55 * np.clip(deep, 0, 1) - .45 * seams)[:, None]
    shine = np.clip(.04 + .05 * strip, 0, 1)
    return np.clip(chart.picture(colour), 0, 1), np.dstack([chart.bumps(height), chart.picture(shine)])


def leather_picture(piece, side=1024, sole=False):
    chart = Chart(piece, side)
    z = chart.place[:, 2]
    grain = noise(chart.place, .0025, 11) * .5 + noise(chart.place, .007, 12) * .5
    creases = smooth(1 - np.abs(noise(chart.place * [1, .6, 1.8], .016, 13)) / .13)
    deep = chart.spread(np.clip(hollows(piece, 4) / .001, -1, 1))
    colour = np.tile(LEATHER, (len(z), 1)) * (1 + .16 * grain + .10 * noise(chart.place, .05, 14))[:, None]
    colour = mixed(colour, (.36, .27, .18), .5 * np.clip(-deep, 0, 1))
    colour *= (1 - .3 * creases - .5 * np.clip(deep, 0, 1))[:, None]
    height = grain * .0001 - creases * .0004
    if sole:
        under = smooth((.030 - z) / .003)
        colour = mixed(colour, (.055, .05, .047), under)
        height -= .0015 * smooth(1 - np.abs(z - .031) / .002)
    return np.clip(chart.picture(colour), 0, 1), np.dstack([chart.bumps(height), np.full((side, side), .22)])


def plain_picture(piece, colour, shine, side=512):
    """Cloth or metal of one colour, with stitches or scratches."""
    chart = Chart(piece, side)
    grain, fade = noise(chart.place, .0016, 21), noise(chart.place, .012, 22)
    deep = chart.spread(np.clip(hollows(piece, 2) / .0006, -1, 1))
    painted = np.tile(colour, (len(fade), 1)) * (1 + .12 * fade + .06 * grain - .45 * np.clip(deep, 0, 1) + .25 * np.clip(-deep, 0, 1))[:, None]
    return np.clip(chart.picture(painted), 0, 1), np.dstack([chart.bumps(grain * .00005), np.full((side, side), shine)])


def suit(path, number):
    """All of it: for each part its piece, its colour and its bumps, and the names of the bones."""
    out = loaded(path)
    cloth, shoes = out['suit'], out['boots']
    band, strap, plate = collar(cloth), belt(cloth), buckle(cloth)
    names = [hold(p) for p in (cloth, shoes, band, strap, plate)][0]
    band.weights = np.eye(len(names))[np.full(len(band.points), names.index('Bip01 Neck1'))] * .5 + band.weights * .5
    plate.weights = np.tile(plate.weights.mean(0), (len(plate.points), 1))
    return names, {'suit': (cloth, *cloth_picture(cloth, number)), 'boots': (shoes, *leather_picture(shoes, sole=True)), 'collar': (band, *plain_picture(band, YELLOW, .1)),
                   'belt': (strap, *leather_picture(strap)), 'buckle': (plate, *plain_picture(plate, BRASS, .8))}
