"""Things of Fallout Tactics, with the kit of the small items: drawn in units of UNIT[0] centimetres, Z up, front -Y."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'item-models')); sys.path.insert(0, HERE)
import item_kit
from item_kit import *
from stuffs import *
HERE = os.path.dirname(os.path.abspath(__file__))
item_kit.PROPS = os.path.join(ROOT, 'runtime', 'assets', 'tactics', 'props')
item_kit.BLENDS = os.path.join(ROOT, 'art', 'tactics', 'props')
item_kit.WORK, item_kit.PICTURES = WORK, PICTURES = os.path.join(HERE, 'work'), os.path.join(HERE, 'renders')
for _d in (WORK, PICTURES, item_kit.PROPS, item_kit.BLENDS):
    os.makedirs(_d, exist_ok=True)
SIZE = (900, 720)
FRONT = np.stack([(1., 0, 0), (0, 0, 1.), (0, -1., 0)], 1)                     # local x to the right, y up, z out to the front
BACK = np.stack([(-1., 0, 0), (0, 0, 1.), (0, 1., 0)], 1)
RIGHT = np.stack([(0, 1., 0), (0, 0, 1.), (1., 0, 0)], 1)                      # local x to the back, y up, z to the right: profiles seen from the side
LEFT = np.stack([(0, -1., 0), (0, 0, 1.), (-1., 0, 0)], 1)


class Node:
    """Parts inside get an object of their own with this name."""

    def __init__(self, name, pivot=None):
        self.name, self.pivot = name, pivot

    def __enter__(self):
        self.was, NODE[0] = NODE[0], self.name
        if self.pivot is not None:
            PIVOT[self.name] = self.pivot

    def __exit__(self, *_):
        NODE[0] = self.was


def bent(points, r, steps=4):
    """A line with its corners rounded."""
    p = np.asarray(points, float)
    out = [p[0]]
    for a, b, c in zip(p, p[1:], p[2:]):
        u, w = a - b, c - b
        k = min(r, np.linalg.norm(u) * .48, np.linalg.norm(w) * .48)
        u, w = b + u / np.linalg.norm(u) * k, b + w / np.linalg.norm(w) * k
        for t in np.linspace(0, 1, steps + 1):
            out.append((1 - t) ** 2 * u + 2 * t * (1 - t) * b + t * t * w)
    return np.array(out + [p[-1]])


def pipe(points, r, material, sides=10, bend=None, steps=4, **k):
    tube(bent(points, r * 3 if bend is None else bend, steps), r, material, sides, **k)


def rivets(points, way, r=.3, material='rivet', sides=7, high=.6):
    for q in points:
        with At(q, upon(way)):
            lathe([(r, 0), (r * .82, r * high * .7), (r * .3, r * high)], material, sides, 70, False, True)


def row(a, b, n):
    return [np.asarray(a, float) + (np.asarray(b, float) - a) * t for t in np.linspace(0, 1, n)]


def owned(count=1):
    """The last parts take their pattern from their own axes."""
    for p in PARTS[-count:]:
        p['own'] = (p['v'] - FRAME[-1][0]) @ FRAME[-1][1]


def rusted(paint, share=.5, seed=0, grime=.6, gloss=.55, dark=rgb('3a2114'), rust=rgb('65381d'), light=rgb('8c5229'), big=7., run=.6, metal_=0.):
    """Old paint on iron that rust has eaten from the edges, with runs below it."""
    def go(d):
        a, b, c = d.fuzz(big, seed + 1, 5), d.fuzz(big * .3, seed + 3, 5), d.fuzz(big * .06, seed + 5, 3)
        d.c[:] = rust
        d.lay(light, ramp(b + c * .5, .0, .9) * .75)
        d.lay(dark, ramp(a * .6 - b * .7, .1, .9) * .8)
        d.tone(c * .22)
        d.r[:] = .88 + .06 * c
        d.h += c * .02 + d.noise(.12, seed + 6) * .006
        eaten = a * .75 + b * .55 + c * .28 + d.edge * .75 + d.deep * .25
        t = 1.25 - share * 1.9
        coat = 1 - ramp(eaten, t - .035, t + .035)
        rim = ramp(eaten, t - .30, t) * coat
        d.lay(paint * (1 + .16 * a[:, None] + .08 * c[:, None]), coat)
        d.r += (gloss + .1 * b - d.r) * coat
        d.k += (metal_ - d.k) * coat
        d.lay(paint * .5 + rust * .5, rim * .65, .8, 0)
        d.h += coat * .035
        streak = ramp(d.fuzz(big * .35, seed + 7, 4, (1, 1, 9)), .10, .75) * ramp(1 - np.abs(d.n[:, 2]), .2, .7)
        d.lay(rust * .85, streak * coat * run, .8, 0)
        s = d.scratches(big * .8, seed + 8, many=.3)
        d.lay(np.minimum(paint * 1.3 + .05, 1), s * coat * .45, .6)
        dirt(d, grime, seed=seed + 50)
        d.lay(np.minimum(light * 1.15, 1), ramp(d.edge + c * .2, .75, 1.1) * .35, .7, .3)
    return go


def steel_of(colour, seed=0, rough=.40, grime=.7, spots=None, share=.0, big=6., worn=1.5, plates=.14):
    """The robots' metal: every plate a little different, clouded, streaked with oil, bright where it rubs."""
    def go(d):
        a, b, c = d.fuzz(big, seed + 1, 5), d.fuzz(big * .25, seed + 3, 4), d.noise(.12, seed + 4)
        d.c[:] = colour
        d.tone(a * .20 + b * .10 + (d.seed - .5) * plates * 2)
        d.k[:], d.r[:] = .92, np.clip(rough + .12 * a + .06 * b, .2, .9)
        d.h += c * .003
        d.lay(colour * .45, ramp(d.fuzz(big * .4, seed + 6, 4, (1, 1, 7)), .15, .95) * .55, rough + .2, .6)
        s = d.scratches(big * .55, seed + 7, many=.4)
        d.lay(np.minimum(colour * 1.5, 1), s * .55, rough * .8)
        d.h -= s * .003
        if share:
            r = ramp(b + d.deep * .7 + a * .4, 1.05 - share * 1.3, 1.25 - share * 1.3)
            d.lay((spots if spots is not None else rgb('6b3a1d')) * (.8 + .5 * (c[:, None] * .5 + .5)), r, .9, .05)
            d.h += r * .006 * c
        dirt(d, grime, rgb('1a1511'), seed + 50)
        d.lay(np.minimum(colour * worn + .04, 1), ramp(d.edge + b * .3, .35, .9) * .8, rough * .7, 1)
    return go


def glows(colour, seed=0, lines=0., power=1.):
    """A lit surface; lines makes a screen with rows of writing on it: own x across, own y up."""
    def go(d):
        d.c[:] = colour * .25
        d.r[:] = .12
        bright = .8 + .2 * d.fuzz(3., seed, 3)
        if lines:
            x, y = d.q[:, 0], d.q[:, 1]
            r = np.floor(y / lines)
            t = y / lines - r
            word = np.sin(np.floor(x / lines * 2.2) * 12.9898 + r * 78.233 + seed) * 43758.5453 % 1
            on = (word > .38) * (t > .28) * (t < .78) * ((x / lines * 2.2) % 1 > .16)
            end = np.sin(r * 37.7 + seed) * 4375.85 % 1
            wide = np.abs(x).max()
            on = on * (x < -wide + wide * 2 * (.35 + .6 * end))
            bright = .20 + .85 * on - .10 * (np.floor(y / lines * 4) % 2)
        d.shine(np.minimum(colour * np.clip(bright, 0, 2)[:, None] * power, 1))
    return go
