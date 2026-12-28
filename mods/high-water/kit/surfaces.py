"""Our own materials for things that people built: pictures that repeat without a seam.

Every material is a drawing of height first. Colour, dirt and gloss come out of the height, so wear sits where it belongs.
A picture covers ``METRES`` of the real thing.
"""
import sys
from pathlib import Path

import numpy as np

from .painting import save
from .sculpt import ease

SIZE = 1024
AGAIN = np.random.default_rng(271).random((256, 64, 64)).astype('f4')      # chances for every seed


def soft(u, v, across, down=None, seed=0):
    """Soft noise, -1 to 1, that repeats after one picture. ``across`` and ``down``: how many lumps lie on it."""
    down = down or across
    x, y = u * across, v * down
    i, j = np.floor(x).astype(int), np.floor(y).astype(int)
    f, g = x - i, y - j
    f, g = f * f * (3 - 2 * f), g * g * (3 - 2 * g)
    at = lambda a, b: AGAIN[seed % 256, (b % down) % 64, (a % across + 7 * ((b % down) // 64) + 13 * ((a % across) // 64)) % 64]
    return 2 * ((at(i, j) * (1 - f) + at(i + 1, j) * f) * (1 - g) + (at(i, j + 1) * (1 - f) + at(i + 1, j + 1) * f) * g) - 1


def rough(u, v, lumps, octaves=5, seed=0, stretch=1):
    return sum(soft(u, v, lumps * 2 ** n, max(1, lumps * 2 ** n // stretch), seed + n) / 2 ** n for n in range(octaves)) / 1.7


def cracks(u, v, lumps, seed=0, bend=.012):
    """Thin jagged lines that begin and end somewhere: 1 on a line, 0 away from it."""
    u, v = u + bend * rough(u, v, 14, 4, seed + 3), v + bend * rough(u, v, 14, 4, seed + 9)
    return np.exp(-(np.abs(rough(u, v, lumps, 2, seed)) / .013) ** 1.2) * ease(rough(u, v, 5, 2, seed + 15), .02, .25)


def grains(u, v, across, seed=0):
    """Pebbles: height 0 to 1 and a number for each."""
    x, y = u * across, v * across
    i, j = np.floor(x).astype(int), np.floor(y).astype(int)
    best, number = np.full(u.shape, 9., 'f4'), np.zeros(u.shape, 'f4')
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            p, q = (i + a) % across % 64, (j + b) % across % 64
            d = np.hypot(x - i - a - AGAIN[seed, q, p], y - j - b - AGAIN[seed + 1, q, p])
            closer = d < best
            best, number = np.where(closer, d, best), np.where(closer, AGAIN[seed + 2, q, p], number)
    return np.clip(1 - best * 1.5, 0, 1) ** .6, number


def tint(colour): return np.float32(colour)[None, None]


def blend(a, b, t): return a * (1 - t[..., None]) + b * t[..., None]


def stucco(paint, seed, whole=.22):
    """Painted plaster of a beach hotel after a very long time: blisters, bare patches with an edge, streaks from above."""
    def draw(u, v):
        trowel = rough(u, v, 10, 5, seed) * .8 + rough(u, v, 90, 2, seed + 20) * .35
        patch = rough(u, v, 3, 6, seed + 40)
        bare = ease(patch, whole, whole + .05)
        lip = np.exp(-((patch - whole + .015) / .022) ** 2)
        split = cracks(u, v, 4, seed + 60) * (1 - bare)
        streak = ease(soft(u, v, 34, 2, seed + 70) + .5 * soft(u, v, 90, 3, seed + 71), .15, .95)
        height = .30 * trowel * (1 - bare) + bare * (-1.5 + .8 * rough(u, v, 40, 3, seed + 80)) + lip * .55 - split * .22
        tone = tint(paint) * (1 + .10 * rough(u, v, 5, 4, seed + 90))[..., None]
        tone = blend(tone, tint(paint) * .55 + .28, ease(rough(u, v, 4, 4, seed + 95), .0, .8) * .5)
        tone = blend(tone, tint((.46, .43, .38)) * (1 + .22 * rough(u, v, 40, 3, seed + 81))[..., None], bare)
        tone = blend(tone, tint((.17, .155, .12)), np.clip(streak * .42 + split * .12 + (1 - ease(trowel, -.9, -.2)) * .25, 0, 1))
        return height, tone, .16 - .08 * bare
    return draw


def concrete(u, v):
    pores = ease(soft(u, v, 110, 110, 5) * .6 + soft(u, v, 220, 220, 6) * .5, .55, .8)
    split = cracks(u, v, 3, 8)
    height = .35 * rough(u, v, 14, 5, 1) - pores * .8 - split * 1.4
    tone = tint((.43, .415, .38)) * (1 + .16 * rough(u, v, 4, 5, 2))[..., None]
    tone = blend(tone, tint((.20, .19, .155)), np.clip(ease(rough(u, v, 6, 5, 3), .1, .8) * .35 + pores * .5 + split * .7, 0, 1))
    return height, tone, .14 + .05 * rough(u, v, 6, 3, 4)


def slime(u, v):
    """What the sea leaves on a wall: green growth hanging down, black below it, and barnacles."""
    hang = ease(soft(u, v, 42, 3, 11) + .6 * soft(u, v, 100, 5, 12), -.3, .9)
    lump, number = grains(u, v, 46, 14)
    crowd = ease(rough(u, v, 5, 4, 17), .05, .35)
    shell = crowd * (number > .35) * ease(lump, .15, .5)
    hole = crowd * (number > .35) * ease(lump, .72, .85)
    height = hang * .8 + .5 * rough(u, v, 26, 4, 18) + shell * 2.6 - hole * 2.4
    tone = blend(np.broadcast_to(tint((.055, .070, .045)), (*u.shape, 3)), tint((.13, .19, .065)), hang)
    tone = blend(tone, tint((.40, .38, .31)) * (.7 + .6 * number)[..., None], np.clip(shell - hole, 0, 1))
    return height, tone, .62 - .3 * shell


def tar(u, v):
    """A flat roof: gravel in tar, bald where water stands."""
    lump, number = grains(u, v, 128, 24)
    bald = ease(rough(u, v, 9, 6, 27), .05, .70) * .55
    seam = np.exp(-((((v * 4) % 1) - .5) / .02) ** 2)
    height = lump * 1.5 * (1 - bald) + bald * (-.4 + .3 * rough(u, v, 12, 3, 28)) + seam * .9
    tone = blend(np.broadcast_to(tint((.075, .072, .068)), (*u.shape, 3)), tint((.34, .32, .285)) * (.55 + .8 * number)[..., None], ease(lump, .1, .45) * (1 - bald))
    tone = blend(tone, tint((.16, .20, .10)), ease(rough(u, v, 11, 5, 29), .1, .8) * .3)
    return height, tone, .18 + .55 * bald


def asphalt(u, v):
    """An old road: fine grit, tar poured into its cracks, grass that came through, long worn wheel tracks."""
    grit, number = grains(u, v, 230, 111)
    split = np.maximum(cracks(u, v, 5, 321, .02), .7 * cracks(u, v, 9, 331, .02))
    poured = ease(cracks(u, v, 3, 341, .03), .02, .3)
    tone = tint((.215, .21, .20)) * (.78 + .30 * number + .12 * rough(u, v, 13, 4, 351))[..., None]
    tone = blend(tone, tint((.045, .045, .048)), np.maximum(split, poured * .9))
    tone = blend(tone, tint((.13, .16, .07)), split * ease(rough(u, v, 11, 3, 355), .1, .5) * .8)
    return .5 * grit - 1.6 * split + .5 * poured, tone, .10 + .35 * poured


def rooms(u, v):
    """Four lit rooms behind four windows, two by two: a lamp and a plant; an empty chair before the wall; a coat on its hook under a bare
    bulb; and somebody's plastic flamingo looking out."""
    k, l = u >= .5, v >= .5
    x, y = (u * 2) % 1, (v * 2) % 1                                        # across and down in one room
    r = np.where(l, 2, 0) + k
    lamp = np.choose(r, [np.hypot((x - .24) * 1.1, y - .42), np.hypot((x - .80) * 1.1, y - .30), np.hypot(x - .52, y - .16), np.hypot((x - .10) * 1.1, y - .55)])
    glow = np.exp(-lamp * 2.4) * 1.15 + .16
    paper = .86 + .14 * (np.abs((x * 9) % 1 - .5) > .32) * (y < .74) + .05 * rough(u, v, 8, 4, 361)
    wall = np.choose(r, [0, 1, 2, 3])[..., None] * 0. + np.float32(((.95, .62, .30), (.90, .55, .32), (.88, .66, .36), (.98, .52, .34)))[r]
    tone = wall * (glow * paper)[..., None]
    tone = np.where((y > .74)[..., None], tone * .55, tone)                # wainscot
    tone = np.where((np.abs(y - .74) < .012)[..., None], tone * .5, tone)
    dark = np.zeros(u.shape, bool)
    def ball(cx, cy, a, b=None): return ((x - cx) / a) ** 2 + ((y - cy) / (b or a)) ** 2 < 1
    def bar(x0, y0, x1, y1, w):
        t = np.clip(((x - x0) * (x1 - x0) + (y - y0) * (y1 - y0)) / ((x1 - x0) ** 2 + (y1 - y0) ** 2), 0, 1)
        return np.hypot(x - x0 - t * (x1 - x0), y - y0 - t * (y1 - y0)) < w
    first = r == 0                                                         # the plant, a picture that hangs askew
    for a in np.linspace(-1.5, 1.5, 9):                                    # fronds that bend over, narrow at both ends
        t = np.clip((.80 - y) / (.42 - .10 * abs(a)) if abs(a) < .7 else np.abs(x - .72) / .24, 0, 1)
        far = np.abs(x - .72 - .20 * np.sin(a) * t ** 1.4) if abs(a) < .7 else np.abs(y - .80 + np.abs(1.25 - .45 * abs(a)) * .55 * np.sin(2.3 * t))
        dark |= first & (far < .030 * np.sin(np.pi * np.clip(t, 0, 1)) + .004) & (t < 1) & (t > 0) & ((x - .72) * a >= -.01) & (y < .82)
    dark |= first & ((np.abs(x - .72) < .07) & (y > .80)) | first & bar(.24, .50, .24, 1., .012)
    askew = np.maximum(np.abs(x - .50 + .10 * (y - .26)) / .105, np.abs(y - .26 - .10 * (x - .50)) / .080)
    dark |= first & (np.abs(askew - 1) < .10)
    second = r == 1                                                        # a high-backed chair, a bottle on the table
    dark |= second & (((np.abs(x - .34) < .15) & (y > .50)) | ball(.34, .52, .15, .10) | ((np.abs(x - .34) < .21) & (y > .74))) | second & ((np.abs(x - .72) < .15) & (np.abs(y - .80) < .018) | bar(.72, .8, .72, 1., .014) | (np.abs(x - .69) < .018) & (y > .69) & (y < .8) | bar(.80, .36, .80, .79, .010))
    third = r == 2                                                         # coat and hat
    dark |= third & (bar(.52, 0., .52, .13, .006) | ball(.24, .36, .075, .028) | ball(.24, .335, .045, .045) | ((np.abs(x - .24) < .06 + .13 * (y - .40)) & (y > .40) & (y < .86)))
    fourth = r == 3                                                        # the flamingo
    dark |= fourth & (ball(.56, .62, .155, .095) | bar(.45, .57, .40, .40, .022) | bar(.40, .40, .44, .27, .020) | ball(.455, .27, .045, .036) | bar(.47, .28, .52, .335, .014) | bar(.56, .70, .56, 1., .009) | bar(.62, .70, .63, 1., .009))
    tone = np.where(dark[..., None], np.float32((.10, .045, .03)), tone)
    bulb = np.choose(r, [(np.abs(x - .24) < .05 + .16 * np.clip(y - .34, 0, 1)) & (y > .34) & (y < .49), (np.abs(x - .80) < .05 + .13 * np.clip(y - .24, 0, 1)) & (y > .24) & (y < .37), ball(.52, .16, .028, .036), (np.abs(x - .10) < .07) & (y > .48) & (y < .62)])
    tone = np.where(bulb[..., None], np.float32((1., .90, .62)), tone)
    return np.zeros(u.shape, 'f4'), np.clip(tone, 0, 1), np.full(u.shape, .2, 'f4')


def planks(u, v):
    """Grey wet boards, six across."""
    n = np.floor(u * 6)
    x = u * 6 - n
    luck = AGAIN[33, 0, n.astype(int) % 64]
    grain = soft((u + luck) % 1, v, 210, 3, 34) + .6 * soft((u + luck) % 1, v, 420, 5, 35)
    gap = 1 - ease(np.minimum(x, 1 - x), .015, .05)
    end = np.exp(-((((v + luck) % 1) - .5) / .003) ** 2)
    nail = sum(np.exp(-(((x - a) / .035) ** 2 + ((((v + luck) % 1 - b) * 6) / .035) ** 2)) for a in (.22, .78) for b in (.475, .525))
    height = .7 * grain - gap * 4 - end * 3 + nail * .8 + .5 * rough(u, v, 5, 3, 36)
    tone = tint((.33, .295, .25)) * (.72 + .5 * luck + .14 * grain)[..., None]
    tone = blend(tone, tint((.05, .045, .035)), np.clip(gap + end * .8, 0, 1))
    tone = blend(tone, tint((.27, .12, .06)), np.clip(nail * .8, 0, 1))
    tone = blend(tone, tint((.13, .17, .08)), ease(rough(u, v, 4, 4, 37), .2, .8) * .4)
    return height, tone, .28 - .1 * np.clip(grain, 0, 1)


def metal(paint, rust, shine, seed):
    """Sheet metal. ``rust``: 0 none, 1 mostly eaten."""
    def draw(u, v):
        field = rough(u, v, 4, 6, seed)
        eaten = ease(field, .75 - rust * .9, .82 - rust * .9)
        lip = np.exp(-((field - (.735 - rust * .9)) / .02) ** 2)
        scratch = ease(soft(u, v, 5, 330, seed + 10) * soft(u, v, 9, 60, seed + 11), .32, .5)
        dents = rough(u, v, 7, 2, seed + 12)
        pits = rough(u, v, 60, 3, seed + 13)
        height = .5 * dents + eaten * (-.7 + .7 * pits) + lip * .4 - scratch * .25
        tone = tint(paint) * (1 + .07 * rough(u, v, 6, 4, seed + 14))[..., None]
        tone = blend(tone, tint(paint) * .5 + .33, scratch * .7)
        brown = blend(np.broadcast_to(tint((.30, .125, .05)), (*u.shape, 3)), tint((.13, .06, .035)), ease(pits, -.3, .5))
        tone = blend(tone, brown, eaten)
        run = ease(soft(u, v, 40, 2, seed + 15), .25, .9) * rust
        tone = blend(tone, tint((.25, .12, .06)), run * .45)
        return height, tone, shine * (1 - .8 * eaten) + .1 * scratch
    return draw


def tiles(u, v):
    """Small sea-green pool tiles, some gone."""
    n = 16
    i, j = np.floor(u * n).astype(int), np.floor(v * n).astype(int)
    x, y = u * n - i, v * n - j
    luck = AGAIN[44, j % 64, i % 64]
    edge = np.minimum(np.minimum(x, 1 - x), np.minimum(y, 1 - y))
    there = ease(edge, .035, .075) * (luck > .07)
    height = there * (1.4 + .5 * (luck - .5) * (x - .5)) + .25 * rough(u, v, 40, 3, 45) * (1 - there)
    tone = blend(tint((.44, .42, .37)) * (1 + .2 * rough(u, v, 30, 3, 46))[..., None], blend(np.broadcast_to(tint((.24, .50, .48)), (*u.shape, 3)), tint((.62, .72, .66)), (luck > .72) * 1.) * (.82 + .3 * luck)[..., None], there)
    tone = blend(tone, tint((.12, .14, .08)), ease(rough(u, v, 4, 5, 47), .1, .7) * .5)
    return height, tone, .12 + .65 * there


def glass(u, v):
    """Dark windows with nobody behind them: salt, runs, and a crack here and there."""
    split = cracks(u, v, 2, 52, .06)
    salt = ease(rough(u, v, 5, 6, 53), .05, .8)
    height = .10 * rough(u, v, 5, 2, 54) - split * 1.2
    tone = blend(np.broadcast_to(tint((.030, .042, .045)), (*u.shape, 3)), tint((.33, .35, .33)), np.clip(salt * .45 + split * .7, 0, 1))
    return height, tone, .95 - .55 * salt


def cloth(paint, seed):
    """Sun-bleached woven cloth with broad stripes."""
    def draw(u, v):
        weave = np.sin(u * np.pi * 2 * 128) * np.sin(v * np.pi * 2 * 128)
        stripe = ((np.floor(u * 8) % 2) > 0) * 1.
        height = .25 * weave + .9 * rough(u, v, 4, 3, seed)
        tone = blend(np.broadcast_to(tint((.68, .64, .55)), (*u.shape, 3)), tint(paint), stripe) * (.92 + .06 * weave)[..., None]
        return height, blend(tone, tint((.17, .16, .11)), ease(rough(u, v, 4, 5, seed + 5), .0, .8) * .55), .08 + 0 * u
    return draw


def plain(colour, gloss, seed, roughness=.3):
    """One stuff all through, such as rubber or plastic, only scuffed."""
    def draw(u, v):
        scuff = ease(rough(u, v, 9, 5, seed), .15, .8)
        height = roughness * rough(u, v, 30, 4, seed + 7)
        return height, blend(tint(colour) * (1 + .10 * rough(u, v, 5, 4, seed + 9))[..., None], tint(colour) * .6 + .16, scuff * .5), gloss * (1 - .5 * scuff)
    return draw


def faded(colour, seed):
    """Old garden plastic: bleached in patches, scratched, dirty in what is low, hair cracks where the sun has eaten it."""
    def draw(u, v):
        sun = ease(rough(u, v, 2, 5, seed), -.4, .6)
        split = cracks(u, v, 6, seed + 20, .02)
        scratch = ease(soft(u, v, 200, 9, seed + 30) * soft(u, v, 30, 6, seed + 31), .35, .6)
        height = .22 * rough(u, v, 24, 3, seed + 40) - split * .8 - scratch * .3
        tone = blend(np.broadcast_to(tint(colour), (*u.shape, 3)), tint(colour) * .45 + .47, sun * .75)
        tone = blend(tone, tint((.27, .22, .18)), np.clip(split * .6 + ease(rough(u, v, 5, 5, seed + 50), .1, .8) * .5, 0, 1))
        return height, blend(tone, tint((.86, .72, .70)), scratch * .5), .55 - .3 * sun
    return draw


def bark(u, v):
    """Cypress: long grey strips that peel off a red trunk, with moss in the cracks and pale lichen."""
    x = u + .035 * rough(u, v, 3, 3, 211)
    strip = np.abs(soft(x % 1, v, 26, 3, 212)) + .45 * np.abs(soft(x % 1, v, 58, 7, 213))
    ridge, fibre = ease(strip, .06, .55), soft(x % 1, v, 200, 9, 214)
    lichen = ease(rough(u, v, 23, 4, 216), .34, .5) * .8
    height = ridge * 1.9 + .35 * fibre * ridge + .25 * rough(u, v, 40, 3, 217) + lichen * .25
    tone = blend(np.broadcast_to(tint((.115, .062, .040)), (*u.shape, 3)), tint((.33, .295, .255)) * (1 + .18 * fibre)[..., None], ridge)
    tone = blend(tone, tint((.42, .45, .37)), lichen * ridge * .8)
    tone = blend(tone, tint((.12, .16, .055)), ease(rough(u, v, 17, 4, 219), .0, .7) * (1 - .6 * ridge) * .75)
    return height, tone, .10 + .10 * (1 - ridge)


def mud(u, v):
    """Black wet peat: soft lumps with water between them, roots and rotting needles."""
    lump = rough(u, v, 24, 4, 221)                                         # nothing large: whatever stands out here is seen again every few steps
    wet = ease(-lump, .05, .7)
    root = np.exp(-(np.abs(rough(u, v, 9, 3, 226)) / .030) ** 2) * ease(rough(u, v, 21, 2, 227), 0, .4) * (1 - wet)
    # Rotting needles lie across each other: thin threads in four directions, thick in some places and gone in others.
    threads = [ease(soft((a * u + b * v) % 1, (c * u + d * v) % 1, 230, 34, 229 + n), .45, .8) for n, (a, b, c, d) in enumerate(((1, 0, 0, 1), (0, 1, 1, 0), (1, 1, -1, 1), (1, -1, 1, 1)))]
    leaf = np.max(threads, 0) * ease(rough(u, v, 11, 4, 235), -.4, .4) * (1 - wet)
    number = .5 + .5 * soft(u, v, 120, 120, 236)
    height = 1.5 * np.maximum(lump, -.2) + root * .9 + leaf * .35 + .3 * rough(u, v, 60, 3, 232) * (1 - wet)
    tone = blend(np.broadcast_to(tint((.19, .145, .095)), (*u.shape, 3)) * (1 + .16 * lump)[..., None], tint((.140, .110, .074)), wet)
    tone = blend(tone, tint((.27, .17, .095)) * (.6 + .6 * number)[..., None], leaf * .8)
    tone = blend(tone, tint((.23, .17, .12)), root * .6)
    return height, tone, .16 + .5 * wet


def duff(u, v):
    """What lies under old cypresses: years of rusty needles, twigs, and black mould where they have rotted."""
    threads = [soft((a * u + b * v) % 1, (c * u + d * v) % 1, 250, 30, 281 + n) for n, (a, b, c, d) in enumerate(((1, 0, 0, 1), (0, 1, 1, 0), (1, 1, -1, 1), (1, -1, 1, 1), (2, 1, -1, 2)))]
    over = np.argmax(threads, 0)
    needle = ease(np.max(threads, 0), .25, .8)
    number = np.float32((.35, .8, .55, 1., .2))[over]
    twig = np.maximum(ease(soft((u + 3 * v) % 1, (3 * u - v) % 1, 60, 4, 291), .82, .93), ease(soft((2 * u - v) % 1, (u + 2 * v) % 1, 50, 5, 292), .84, .94))
    mould = ease(rough(u, v, 14, 4, 293), .05, .6)
    height = .9 * needle * (1 - .5 * mould) + 1.4 * twig + .5 * rough(u, v, 12, 4, 294)
    tone = blend(np.broadcast_to(tint((.085, .062, .040)), (*u.shape, 3)), tint((.30, .165, .075)) * (.55 + .6 * number)[..., None], needle * (1 - .55 * mould))
    return height, blend(tone, tint((.24, .20, .15)), twig * .8), .08 + .10 * mould


def tin(u, v):
    """Zinc roof that the salt has been at for two centuries: the rust runs down it, and no two of its sheets are the same."""
    run = soft(u, v, 70, 2, 301) * .5 + soft(u, v, 170, 5, 302) * .35
    field = rough(u, v, 3, 6, 303) + .30 * run
    eaten, first = ease(field, .06, .34), ease(field, -.28, .10)
    pits = rough(u, v, 90, 3, 304)
    tone = tint((.37, .385, .36)) * (1 + .16 * rough(u, v, 6, 5, 305) + .10 * run)[..., None]
    tone = blend(tone, tint((.36, .21, .115)) * (1 + .2 * pits)[..., None], first * .62)
    tone = blend(tone, blend(np.broadcast_to(tint((.235, .105, .05)), (*u.shape, 3)), tint((.12, .062, .040)), ease(pits, -.3, .5)), eaten)
    tone = blend(tone, tint((.13, .15, .07)), ease(rough(u, v, 5, 5, 306), .22, .5) * .6)       # algae
    return .25 * rough(u, v, 9, 3, 307) + eaten * (.35 * pits - .3), tone, .42 * (1 - .85 * np.maximum(eaten, first * .7))


def moss(u, v):
    """Ground that holds: a wet cushion of moss with needles on it."""
    x, y = (u + .012 * rough(u, v, 30, 3, 238)) % 1, (v + .012 * rough(u, v, 30, 3, 240)) % 1
    tuft, number = grains(x, y, 60, 241)
    fuzz = soft(u, v, 330, 330, 246) * .6 + soft(u, v, 170, 170, 247) * .6
    tuft = np.clip(.55 * tuft + .3 * fuzz + .2, 0, 1)
    lump = rough(u, v, 19, 4, 244)
    bare = ease(-lump, .22, .6) * .7
    height = tuft * 1.1 * (1 - bare) + lump * 1.1 + .5 * fuzz * (1 - bare)
    tone = tint((.105, .135, .045)) * (.5 + .7 * tuft + .3 * number)[..., None]
    tone = blend(tone, tint((.30, .30, .12)), ease(rough(u, v, 23, 3, 250), .1, .7) * .35)
    tone = blend(tone, tint((.115, .080, .050)), bare * .9)
    return height, tone, .10 + .12 * bare


# name: drawing, metres that one picture covers, how deep its heights are
MATERIALS = {
    'egg': (plain((.62, .50, .36), .35, 251, .5), .5, 2.), 'bone': (plain((.60, .55, .43), .18, 256, .9), .4, 3.), 'flame': (plain((1., .72, .34), .5, 261, 0.), 1., 0.), 'lamplight': (plain((1., .70, .36), .2, 276, .4), 1., 0.), 'letters': (plain((.78, .74, .62), .2, 266, .6), .3, 2.),
    'rooms': (rooms, 1., 0.), 'asphalt': (asphalt, 7.2, 2.4),
    'bark': (bark, 1.6, 3.4), 'mud': (mud, 3.2, 3.4), 'moss': (moss, 2.4, 3.), 'duff': (duff, 2.6, 3.), 'tin': (tin, 6.4, 2.4), 'foxfire': (plain((.34, .40, .20), .3, 271, .9), .4, 2.),
    'pink': (stucco((.70, .40, .40), 1, .50), 4.6, 3.), 'mint': (stucco((.40, .60, .52), 101, .50), 4.6, 3.), 'cream': (stucco((.70, .63, .48), 61, .52), 4.6, 3.), 'concrete': (concrete, 5., 3.),
    'slime': (slime, 2., 3.6), 'tar': (tar, 4.4, 3.), 'planks': (planks, 1.2, 2.6), 'tiles': (tiles, .8, 2.4), 'glass': (glass, 2., 1.5),
    'steel': (metal((.40, .41, .41), .42, .55, 31), 1.5, 2.6), 'rust': (metal((.33, .27, .22), .85, .4, 51), 1.5, 3.), 'hull': (metal((.52, .54, .54), .22, .75, 71), 1.6, 2.2),
    'turquoise': (metal((.16, .42, .42), .45, .5, 91), 1.5, 2.6), 'red': (metal((.50, .095, .07), .40, .6, 111), 1.2, 2.4),
    'plastic': (faded((.80, .27, .36), 161), .5, 1.2), 'yolk': (faded((.70, .47, .13), 181), .5, 1.2),
    'awning': (cloth((.22, .47, .45), 131), 2., 2.), 'neon': (plain((1., .30, .52), .5, 171, 0.), 1., 0.), 'rubber': (plain((.045, .045, .047), .30, 141), .6, 2.), 'leather': (plain((.19, .10, .065), .42, 151, .6), .5, 2.4)}


def picture(name):
    """Colour and relief of a material."""
    draw, metres, deep = MATERIALS[name]
    v, u = (np.indices((SIZE, SIZE)) + .5) / SIZE
    height, tone, gloss = draw(u.astype('f4'), v.astype('f4'))
    down = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) / 2 * deep
    right = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) / 2 * deep
    normal = np.stack([-right, -down, np.ones_like(down)], -1)
    normal /= np.linalg.norm(normal, axis=-1, keepdims=True)
    return np.uint8(np.clip(tone, 0, 1) * 255), np.uint8(np.clip(np.dstack([normal * .5 + .5, gloss]), 0, 1) * 255)


if __name__ == '__main__':                 # python -m kit.surfaces <folder for the pictures> [a sheet with all of them]
    from concurrent.futures import ProcessPoolExecutor
    from PIL import Image
    out = Path(sys.argv[1])
    with ProcessPoolExecutor(6) as hands: made = dict(zip(MATERIALS, hands.map(picture, MATERIALS)))
    for name, (tone, relief) in made.items(): save(out / f'{name}.dds', tone), save(out / f'{name}_n.dds', relief)
    if len(sys.argv) > 2:
        light = np.float32((-.5, -.55, .67))
        sheet = Image.new('RGB', (6 * 300, -(-len(made) // 6) * 300))
        for n, (tone, relief) in enumerate(made.values()):
            shade = .35 + .9 * np.clip((relief[..., :3] / 127.5 - 1) @ light, 0, 1)
            sheet.paste(Image.fromarray(np.uint8(np.clip(tone * shade[..., None], 0, 255))).resize((300, 300), Image.LANCZOS), (n % 6 * 300, n // 6 * 300))
        sheet.save(sys.argv[2], quality=88)
