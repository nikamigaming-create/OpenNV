"""What things are made of. Every function paints the dots of one stuff: colour, roughness, metal and relief (centimetres), and
lets wear follow the edges and dirt the hollows."""
import numpy as np
from item_kit import ramp, rgb


def dirt(d, much=.6, colour=rgb('2a221a'), seed=50, rough=.9):
    """Old dirt in the hollows, thinner on what lies open."""
    lumps = d.fuzz(1.2, seed, 3) * .5 + .5
    share = np.clip(ramp(d.deep, .10, .75) * (.55 + .6 * lumps) + ramp(d.open, .62, .12) * .55 * lumps, 0, 1) * much
    share = np.maximum(share, ramp(lumps, .62, .95) * .30 * much)
    d.lay(colour * (.8 + .5 * lumps[:, None]), share, rough, 0)
    return share


def dust(d, much=.25, colour=rgb('8d8069'), seed=70):
    share = ramp(d.n[:, 2], .35, .95) * ramp(d.fuzz(1.6, seed, 4), -.5, .8) * ramp(d.open, .3, .8) * much
    d.lay(colour, share, .95, 0)


def metal(colour, rough=.38, dull=.5, seed=0, grime=.6, worn=1.35, fine=.0012, spots=None, spot_share=0.):
    """Bare metal: cloudy, scratched, brighter on its edges."""
    def paint(d):
        d.c[:] = colour
        cloudy = d.fuzz(1.8, seed + 1, 4)
        d.tone(cloudy * .16 + (d.seed - .5) * .12)
        d.r[:] = rough + dull * .22 * cloudy + .05
        d.k[:] = 1.
        grit = d.noise(.09, seed + 2)
        d.h += grit * fine
        s = d.scratches(2.2, seed + 3, many=.42)
        d.lay(np.minimum(colour * 1.35, 1), s * .5, rough * .8)
        d.h -= s * .0015
        d.lay(colour * .55, ramp(d.fuzz(2.6, seed + 5, 4), .15, .85) * .55 * dull, rough + .25, .8)
        if spot_share:
            r = ramp(d.fuzz(.9, seed + 7, 4) + d.deep * .5 - d.edge * .2, 1 - spot_share * 1.5, 1.25 - spot_share * 1.3)
            d.lay(spots * (.75 + .5 * (d.noise(.12, seed + 9)[:, None] * .5 + .5)), r, .9, .1)
            d.h += r * .002 * d.noise(.1, seed + 8)
        dirt(d, grime, seed=seed + 50)
        e = ramp(d.edge, .35, .85) * ramp(d.noise(.5, seed + 4), -.7, .3)
        d.lay(np.minimum(colour * worn, 1), e * .75, rough * .75, 1)
    return paint


def painted(colour, under=rgb('8c8a85'), rust=rgb('5a3726'), seed=0, chips=.5, gloss=.42, grime=.6, fade=.5, crackle=0., texture=.0008):
    """Paint on metal: rubbed off at the edges, knocked off in flakes, with rust beneath."""
    def paint(d):
        cloudy = d.fuzz(3., seed + 1, 4)
        d.c[:] = colour
        d.tone(cloudy * .13 + (d.seed - .5) * .06)
        grey = d.c.mean(1, keepdims=True)
        d.c += (grey * 1.12 + .04 - d.c) * (ramp(cloudy, -.2, 1.) * .35 * fade)[:, None]
        d.r[:] = gloss + .14 * cloudy
        d.h += d.noise(.16, seed + 2) * texture + d.noise(.05, seed + 2.5) * texture * .4
        s = d.scratches(2.6, seed + 3, many=.38)
        d.lay(np.minimum(colour * 1.3 + .08, 1), s * .55, gloss + .15)
        d.h -= s * .001
        if crackle:
            q = np.abs(d.noise(.5, seed + 13)) + .5 * np.abs(d.noise(.22, seed + 14))
            d.lay(colour * .45, ramp(q, .10, .02) * crackle, .8)
        dirt(d, grime, seed=seed + 50)
        ragged = d.fuzz(.55, seed + 5, 4)
        knocks = ramp(d.fuzz(1.5, seed + 6, 4) + ragged * .35, 1.12 - chips * .45, 1.17 - chips * .45)
        off = np.maximum(ramp(d.edge + ragged * .42, .92 - chips * .5, 1.0 - chips * .5), knocks)
        off = np.maximum(off, ramp(s + ragged * .3, .95, 1.05) * .8)
        rim = np.clip(ramp(d.edge + ragged * .42, .80 - chips * .5, .92 - chips * .5) - off, 0, 1)
        d.lay(np.minimum(colour * .7 + .16, 1), rim * .5, .7)
        d.h -= off * .006
        d.lay(under * (.85 + .2 * d.noise(.3, seed + 8)[:, None]), off, .40, .95)
        red = off * ramp(d.fuzz(.5, seed + 9, 3) - d.edge * .5, -.35, .45)
        d.lay(rust * (.7 + .6 * (d.noise(.13, seed + 10)[:, None] * .5 + .5)), red, .92, .05)
        d.h += red * .003 * d.noise(.08, seed + 11)
    return paint


def plastic(colour, rough=.38, seed=0, grime=.5, worn=1.7):
    """Bakelite and hard rubber."""
    def paint(d):
        d.c[:] = colour
        swirl = d.fuzz(1.6, seed + 1, 4, (1, 1, 2.5))
        d.tone(swirl * .18)
        d.r[:] = rough + .10 * swirl
        d.h += d.noise(.07, seed + 2) * .0006
        s = d.scratches(1.6, seed + 3, many=.36)
        d.lay(np.minimum(colour * 1.5 + .07, 1), s * .5, .55)
        dirt(d, grime, rgb('352c22'), seed + 50)
        e = ramp(d.edge + d.noise(.4, seed + 4) * .3, .45, .95)
        d.lay(np.minimum(colour * worn + .05, 1), e * .6, .5)
    return paint


def rubber(colour=rgb('1f1e1d'), seed=0, grime=.7):
    def paint(d):
        d.c[:] = colour
        d.tone(d.fuzz(1., seed + 1, 4) * .2)
        d.r[:] = .72
        d.h += d.noise(.06, seed + 2) * .0012
        crack = ramp(np.abs(d.noise(.35, seed + 4, (3, .6, 1), True)), .07, .01) * ramp(d.noise(1.6, seed + 5), .1, .6)
        d.h -= crack * .005
        d.lay(colour * .5, crack * .7)
        dirt(d, grime * .5, seed=seed + 50)
        dust(d, .35, seed=seed + 60)
        d.lay(np.minimum(colour * 2.2 + .03, 1), ramp(d.edge, .5, .95) * .35, .8)
    return paint


def braid(colour, second=None, pitch=.16, seed=0, grime=.6, deep=.012):
    """Cloth woven round a wire: own x runs round it, own y along."""
    second = colour * .72 if second is None else second

    def paint(d):
        u, v = d.q[:, 0] / pitch, d.q[:, 1] / pitch
        a, b = (u + v * .8), (u - v * .8)
        over = (np.floor(a) + np.floor(b)) % 2
        fa, fb = np.abs(a % 1 - .5) * 2, np.abs(b % 1 - .5) * 2
        thread = np.where(over > .5, 1 - fa ** 2, 1 - fb ** 2)
        d.c[:] = np.where((np.floor(b) % 4 < 1)[:, None], second, colour)
        d.tone((thread - .6) * .35 + d.fuzz(1.4, seed, 3) * .18)
        d.r[:] = .85
        d.h += thread * deep * min(1, pitch / .16)
        dirt(d, grime, seed=seed + 50)
        d.lay(np.minimum(colour * 1.25 + .06, 1), ramp(d.fuzz(1., seed + 7, 3), .4, 1.) * .35, .9)
    return paint


def leather(colour, seed=0, grime=.6, pebble=.16, relief=.010, worn=None, stitch=None, crease_=0.):
    """Leather: pebbled, darkened by hands, rubbed pale and suede-like on its edges."""
    worn = np.minimum(colour * 1.45 + .06, 1) if worn is None else worn

    def paint(d):
        # Pebbles: the nearest of scattered points in space.
        cell = cells(d.p, pebble, seed)
        d.h -= ramp(cell, .20, .0) * relief
        cloudy = d.fuzz(5., seed + 1, 5)
        d.c[:] = colour
        d.tone(cloudy * .24)
        d.lay(colour * .62, ramp(cell, .16, .0) * .5)
        d.r[:] = .50 + .12 * cloudy
        d.lay(colour * .48, ramp(d.fuzz(3.4, seed + 3, 4), .25, 1.) * .55, .42)
        line = np.abs(d.fuzz(2.2, seed + 5, 3, (1, 2.6, 1)))
        cr = ramp(line, .05, .0) * ramp(d.noise(4., seed + 6), -.1, .6)
        d.h -= cr * .012
        d.lay(colour * .5, cr * .55, .7)
        s = d.scratches(3.5, seed + 8, many=.42)
        d.lay(worn, s * .5, .75)
        d.h -= s * .003
        dirt(d, grime, rgb('24170e'), seed + 50)
        e = ramp(d.edge + d.fuzz(.7, seed + 9, 3) * .30, .42, .95)
        d.lay(worn, e * .75, .88)
        d.lay(worn * 1.1, ramp(d.edge + d.fuzz(.35, seed + 10, 3) * .4, .95, 1.2) * .7, .95)
    return paint


def cells(p, size, seed=0):
    """Distance between the nearest and the next of scattered points, for pebbles, scales and cobbles; 0 on the border."""
    q = np.asarray(p, np.float32) / size + seed * 3.3 + 200
    i = np.floor(q).astype(np.int32)
    f1, f2 = np.full(len(q), 9., np.float32), np.full(len(q), 9., np.float32)
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            for c in (-1, 0, 1):
                j = i + (a, b, c)
                h = (j[:, 0] * 73856093 ^ j[:, 1] * 19349663 ^ j[:, 2] * 83492791) & 0x7fffffff
                r = np.stack([(h * k % 9973) / 9973. for k in (1, 7, 31)], 1).astype(np.float32)
                e = np.sqrt((((j + r) - q) ** 2).sum(1))
                f2 = np.where(e < f1, f1, np.minimum(f2, e))
                f1 = np.minimum(f1, e)
    return f2 - f1


def screw_head(colour=rgb('8b8780'), slot=.07, seed=0):
    """A head with a slot, or a cross when seed is odd: own x and y lie across the head."""
    base = metal(colour, .35, .6, seed + 20, .8)

    def paint(d):
        base(d)
        x, y = d.q[:, 0], d.q[:, 1]
        top = ramp(d.q[:, 2], .02, .06)
        cut = ramp(np.abs(y), slot * .75, slot * .45) * top
        d.lay(rgb('17130f'), cut, .9, .2)
        d.h -= cut * .04
        d.lay(np.minimum(colour * 1.4, 1), ramp(np.abs(np.abs(y) - slot), .035, .0) * top * .6, .3, 1)
    return paint


def wood(colour, seed=0, grain=(1, 9, 1), gloss=.35, grime=.5, dark=None):
    dark = colour * .5 if dark is None else dark

    def paint(d):
        ring = d.fuzz(1.1, seed, 3, grain)
        lines = np.abs((ring * 4.5) % 1 - .5) * 2
        d.c[:] = colour
        d.lay(dark, ramp(lines, .3, 1.) * .55)
        pore = ramp(d.noise(.09, seed + 2, (1, 14, 1)), .35, .75)
        d.lay(dark * .6, pore * .5)
        d.h -= pore * .003
        d.tone(d.fuzz(4, seed + 4, 3) * .15)
        d.r[:] = gloss + .12 * d.fuzz(2, seed + 5, 3)
        dirt(d, grime, seed=seed + 50)
        e = ramp(d.edge + d.fuzz(.5, seed + 6, 3) * .35, .55, .95)
        d.lay(np.minimum(colour * 1.5 + .08, 1), e * .7, .75)
        s = d.scratches(2.5, seed + 7, many=.4)
        d.lay(np.minimum(colour * 1.5 + .05, 1), s * .5, .7)
    return paint


class Label:
    """A drawing of our own on a flat piece: 0 to 1 over its width and height, first row at the top."""

    def __init__(self, path):
        self.a = np.load(path).astype(np.float32)

    def at(self, x, y):
        h, w = self.a.shape[:2]
        u, v = np.clip(x, 0, 1) * (w - 1), np.clip(1 - y, 0, 1) * (h - 1)
        i, j = np.minimum(u.astype(int), w - 2), np.minimum(v.astype(int), h - 2)
        fu, fv = (u - i)[:, None], (v - j)[:, None]
        a = self.a if self.a.ndim == 3 else self.a[..., None]
        out = (a[j, i] * (1 - fu) + a[j, i + 1] * fu) * (1 - fv) + (a[j + 1, i] * (1 - fu) + a[j + 1, i + 1] * fu) * fv
        return out if self.a.ndim == 3 else out[:, 0]
