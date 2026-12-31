"""A pen that writes: our own letters as strokes, clean like a draughtsman's or hurried like a note's."""
import math

import numpy as np
from PIL import Image, ImageDraw

# Every letter stands on a field one high. A stroke is a run of points; one that starts with '~' is drawn as a smooth curve.
LETTERS = {
    'A': (.62, ['0,0 .31,1 .62,0', '.11,.36 .51,.36']), 'B': (.56, ['0,0 0,1', '~0,1 .36,.98 .48,.77 .33,.55 0,.53', '~0,.53 .40,.50 .55,.27 .40,.02 0,0']),
    'C': (.60, ['~.58,.82 .36,1 .10,.86 0,.5 .10,.14 .36,0 .58,.18']), 'D': (.60, ['0,0 0,1', '~0,1 .38,.94 .58,.5 .38,.06 0,0']), 'E': (.50, ['.50,1 0,1 0,0 .50,0', '0,.52 .40,.52']),
    'F': (.48, ['.48,1 0,1 0,0', '0,.52 .38,.52']), 'G': (.62, ['~.58,.84 .36,1 .10,.86 0,.5 .10,.14 .36,0 .60,.14', '.60,.14 .60,.44 .36,.44']), 'H': (.56, ['0,0 0,1', '.56,0 .56,1', '0,.52 .56,.52']),
    'I': (.08, ['.04,0 .04,1']), 'J': (.44, ['~.42,1 .42,.3 .30,.02 .08,.04 0,.24']), 'K': (.56, ['0,0 0,1', '.52,1 0,.44', '.16,.60 .56,0']), 'L': (.46, ['0,1 0,0 .46,0']),
    'M': (.72, ['0,0 .06,1 .36,.3 .66,1 .72,0']), 'N': (.58, ['0,0 0,1 .58,0 .58,1']), 'O': (.64, ['~.32,1 .06,.80 0,.5 .06,.20 .32,0 .58,.20 .64,.5 .58,.80 .32,1']),
    'P': (.52, ['0,0 0,1', '~0,1 .40,.98 .52,.74 .40,.48 0,.46']), 'Q': (.64, ['~.32,1 .06,.80 0,.5 .06,.20 .32,0 .58,.20 .64,.5 .58,.80 .32,1', '.38,.24 .66,-.06']),
    'R': (.56, ['0,0 0,1', '~0,1 .40,.98 .52,.75 .40,.51 0,.48', '.24,.48 .56,0']), 'S': (.52, ['~.50,.84 .28,1 .05,.88 .06,.64 .28,.52 .48,.38 .50,.14 .26,0 0,.14']), 'T': (.58, ['0,1 .58,1', '.29,1 .29,0']),
    'U': (.58, ['~0,1 0,.34 .10,.04 .29,0 .48,.04 .58,.34 .58,1']), 'V': (.60, ['0,1 .30,0 .60,1']), 'W': (.82, ['0,1 .20,0 .41,.72 .62,0 .82,1']), 'X': (.58, ['0,0 .58,1', '0,1 .58,0']),
    'Y': (.58, ['0,1 .29,.5 .58,1', '.29,.5 .29,0']), 'Z': (.56, ['0,1 .56,1 0,0 .56,0']),
    '0': (.54, ['~.27,1 .05,.80 0,.5 .05,.20 .27,0 .49,.20 .54,.5 .49,.80 .27,1']), '1': (.26, ['0,.78 .20,1 .20,0']), '2': (.52, ['~0,.80 .16,1 .42,.94 .48,.70 .30,.40 0,0', '0,0 .52,0']),
    '3': (.50, ['~0,.90 .26,1 .46,.80 .36,.56 .16,.54', '~.16,.54 .44,.48 .50,.22 .28,0 0,.10']), '4': (.56, ['.40,0 .40,1 0,.32 .56,.32']), '5': (.50, ['.46,1 .06,1 .03,.56', '~.03,.56 .30,.64 .50,.42 .44,.10 .20,0 0,.10']),
    '6': (.52, ['~.44,.96 .16,.78 0,.36 .10,.04 .32,0 .50,.16 .48,.44 .28,.54 .02,.36']), '7': (.52, ['0,1 .52,1 .18,0']), '8': (.52, ['~.26,.54 .06,.68 .08,.92 .26,1 .44,.92 .46,.68 .26,.54 .02,.38 .04,.08 .26,0 .48,.08 .50,.38 .26,.54']),
    '9': (.52, ['~.48,.62 .28,.44 .04,.54 .04,.86 .24,1 .46,.90 .50,.58 .36,.14 .16,0']), '-': (.36, ['0,.46 .36,.46']), '.': (.06, ['.02,0 .05,.03']), ',': (.08, ['.06,.05 0,-.14']), ':': (.06, ['.02,.1 .05,.13', '.02,.6 .05,.63']),
    '/': (.44, ['0,-.05 .44,1.05']), '!': (.08, ['.04,1 .04,.30', '.03,.0 .06,.03']), "'": (.06, ['.04,1 .02,.78']), '(': (.20, ['~.20,1.05 .02,.76 0,.5 .02,.24 .20,-.05']), ')': (.20, ['~0,1.05 .18,.76 .20,.5 .18,.24 0,-.05']),
    '+': (.44, ['0,.46 .44,.46', '.22,.24 .22,.68']), '%': (.6, ['0,0 .6,1', '~.12,1 .02,.86 .12,.7 .22,.86 .12,1', '~.48,.3 .38,.16 .48,0 .58,.16 .48,.3']), ' ': (.34, []),
}


def bend(points, steps=10):
    """A smooth line through the points."""
    p = np.asarray(points, float)
    p = np.concatenate([[2 * p[0] - p[1]], p, [2 * p[-1] - p[-2]]])
    out = []
    for a, b, c, d in zip(p[:-3], p[1:-2], p[2:-1], p[3:]):
        for t in np.linspace(0, 1, steps, endpoint=False):
            out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array(out + [p[-2]])


class Sheet:
    """A drawing in its own units, made three times as large as it is wanted and then brought down."""
    FINE = 3

    def __init__(self, wide, high, seed=1, ground=0):
        self.size, self.image = (wide, high), Image.new('L', (wide * self.FINE, high * self.FINE), ground)
        self.draw, self.chance = ImageDraw.Draw(self.image), np.random.default_rng(seed)

    def line(self, points, wide=3., tone=255, smooth=False, press=0.):
        """Press lets the pen bear down in the middle of a stroke and lift at its end."""
        p = bend(points) if smooth and len(points) > 2 else np.asarray(points, float)
        if press:
            fine = [p[0]]
            for a, b in zip(p[:-1], p[1:]):
                n = max(1, int(np.hypot(*(b - a)) / (wide * .4)))
                fine += [a + (b - a) * (k + 1) / n for k in range(n)]
            p = np.array(fine)
            along = np.linspace(0, 1, len(p))
            r = wide / 2 * (1 - press + press * np.sin(np.pi * np.clip(along * .86 + .10, 0, 1)) ** .6 + press * .25 * np.sin(along * 9 + self.chance.uniform(0, 6)))
            for (x, y), q in zip(p, r):
                self.dot((x, y), q, tone)
            return
        self.draw.line([tuple(q * self.FINE) for q in p], tone, max(1, round(wide * self.FINE)), joint='curve')
        for q in (p[0], p[-1]):
            self.dot(q, wide / 2, tone)

    def dot(self, at, r, tone=255):
        x, y, r = at[0] * self.FINE, at[1] * self.FINE, r * self.FINE
        self.draw.ellipse((x - r, y - r, x + r, y + r), tone)

    def ring(self, at, r, wide=3., tone=255):
        a = np.linspace(0, 2 * np.pi, 60)
        self.line(np.c_[at[0] + r * np.cos(a), at[1] + r * np.sin(a)], wide, tone)

    def write(self, words, at, high, wide=3., tone=255, hurry=0., slant=0., gap=.24, press=0., middle=False, climb=0.):
        """Writes from a place on the base line. Hurry is how far the hand strays."""
        if middle:
            at = (at[0] - self.length(words, high, gap) / 2, at[1])
        x = 0.
        for letter in words.upper():
            room, strokes = LETTERS[letter]
            grow, drop, lean = 1 + self.chance.normal(0, .07) * hurry, self.chance.normal(0, .045) * hurry, slant + self.chance.normal(0, .05) * hurry
            for stroke in strokes:
                p = np.array([[float(v) for v in q.split(',')] for q in stroke.lstrip('~').split()])
                p = p * grow + self.chance.normal(0, .026, p.shape) * hurry
                p[:, 0] += x + p[:, 1] * lean
                q = np.c_[at[0] + p[:, 0] * high, at[1] - (p[:, 1] + drop + climb * p[:, 0]) * high]
                self.line(q, wide, tone, stroke.startswith('~'), press)
            x += room * grow + gap * (1 + self.chance.normal(0, .16) * hurry)
        return at[0] + x * high

    @staticmethod
    def length(words, high, gap=.24):
        return sum(LETTERS[c][0] + gap for c in words.upper()) * high

    def done(self):
        return np.asarray(self.image.resize(self.size, Image.LANCZOS), np.float32) / 255


def cloud(wide, high, size, seed, rounds=5):
    """Soft noise around 0, about 1 strong."""
    chance = np.random.default_rng(seed)
    out = np.zeros((high, wide), np.float32)
    for k in range(rounds):
        s = max(2., size / 2 ** k)
        rough = chance.normal(0, 1, (int(high / s) + 3, int(wide / s) + 3)).astype(np.float32)
        out += np.asarray(Image.fromarray(rough).resize((int(rough.shape[1] * s), int(rough.shape[0] * s)), Image.BICUBIC))[:high, :wide] / 1.8 ** k
    return out / out.std()


def mix(a, b, t):
    return a + (np.asarray(b, np.float32) - a) * t[..., None]


def store(picture, path):
    Image.fromarray((np.clip(picture, 0, 1) * 255 + .5).astype(np.uint8)).save(path)
