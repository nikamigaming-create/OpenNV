"""A lump of the stone monument: dark, rounded, crusted all over with small crystals that glitter, golden where the light falls on them."""
from item_kit import *
from stuffs import *
sys.path.insert(1, os.path.join(os.path.dirname(HERE), 'sea-models'))
from nave_kit import blend, carve, overlap, limb, ellipsoid, vec, length      # noqa: E402
from ruinkit import noise3                                                    # noqa: E402

LIT = np.array([.42, -.55, .72])                                              # the side where the golden crystals sit thickest
LIT = LIT / np.linalg.norm(LIT)
MIDDLE = np.float32((0, 0, 8.6))


def crystals(p, size, seed=0):
    """Scattered points: how far the border of its cell is, three numbers of its own and the way to its middle."""
    q = np.asarray(p, np.float32) / size + seed * 3.3 + 200
    i = np.floor(q).astype(np.int32)
    f1, f2 = np.full(len(q), 9., np.float32), np.full(len(q), 9., np.float32)
    own, way = np.zeros_like(q), np.zeros_like(q)
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            for c in (-1, 0, 1):
                j = i + (a, b, c)
                h = (j[:, 0] * 73856093 ^ j[:, 1] * 19349663 ^ j[:, 2] * 83492791) & 0x7fffffff
                r = np.stack([(h * k % 9973) / 9973. for k in (1, 7, 31)], 1).astype(np.float32)
                w = q - (j + r)
                e = np.sqrt((w ** 2).sum(1))
                near = e < f1
                f2 = np.where(near, f1, np.minimum(f2, e))
                f1 = np.where(near, e, f1)
                own[near], way[near] = r[near], w[near]
    return f2 - f1, own, way * size


def facet(p, size, seed):
    """Height of a crust of crystals, each cut off by a slanting plane."""
    border, own, way = crystals(p, size, seed)
    lean = (own - .5) * 2
    return border, own, (way * lean).sum(1) * .75 + (own[:, 0] - .4) * size * .45


def stone(p):
    d = ellipsoid(p, MIDDLE, (11.6, 10.2, 9.6))
    d = d - 1.5 * noise3(p, 8.5) - .60 * noise3(p, 3.4)
    where = np.clip(noise3(p + 17, 5.) * 1.6 + .55, .15, 1)
    big = facet(p, 2.1, 3)[2]
    return d - .9 * noise3(p + 5, 6.) - big * .45 * where - facet(p, 1.05, 5)[2] * .35


solid(stone, (-15, -13.5, -1.5), (15, 13.5, 20), .27, 11000, 'stone')


def without_shards(part, times=14):
    """Points that stand far out from their neighbours go back among them: thin splinters shrink, lumps stay."""
    v = part['v']
    pairs = np.array([(f[k], f[(k + 1) % len(f)]) for f in part['f'] for k in range(len(f))])
    pairs = np.unique(np.sort(pairs, 1), axis=0)
    for _ in range(times):
        s, n = np.zeros_like(v), np.zeros(len(v))
        for a, b in ((0, 1), (1, 0)):
            np.add.at(s, pairs[:, a], v[pairs[:, b]])
            np.add.at(n, pairs[:, a], 1)
        off = s / np.maximum(n, 1)[:, None] - v
        far = np.linalg.norm(off, axis=1)
        v += off * np.clip((far - .18) / .15, 0, 1)[:, None] * .8


without_shards(PARTS[-1])
for p in PARTS:                                                               # it stands on a broken side: flat below
    p['v'][:, 2] = np.maximum(p['v'][:, 2], .9)


def paint(d):
    p = d.p + MOVED
    big, mid_, fine = d.fuzz(8., 701, 5), d.fuzz(2.2, 703, 4), d.fuzz(.45, 705, 3)
    d.c[:] = rgb('2a2019')
    d.tone(big * .30 + mid_ * .22 + fine * .18)
    d.lay(rgb('4c3624'), ramp(mid_ - big * .3, .1, .9) * .6)
    d.lay(rgb('14100e'), ramp(mid_ * .7 - big, .2, 1.) * .7)
    d.r[:] = .82 + .08 * fine
    d.h += d.noise(.13, 723) * .014
    gold = ramp((p - MIDDLE) @ LIT / 10. + big * .42 + mid_ * .22, .38, 1.45)   # clusters, never an even spread
    d.lay(rgb('5e4222'), gold * .45)
    crust = ramp(d.fuzz(3.4, 707, 4) + gold * .7, -1.0, -.2)
    for size, seed, many, high in ((.80, 5, .20, .10), (.42, 9, .30, .09), (.21, 13, .34, .05)):
        border, own, tall = facet(p, size, seed)
        body = ramp(border, .03, .12)
        lit = (own[:, 1] < many * (.30 + 1.0 * gold)) * body * crust
        tone = own[:, 2]
        colour = np.where((tone < .45)[:, None], rgb('8a5a1f'), np.where((tone < .90)[:, None], rgb('b8842e'), rgb('ffe7a6')))
        cold = tone * (1 - gold)                                              # away from the light they are smoky, white, a few red and green
        colour = np.where((gold < .16 + .2 * tone)[:, None], np.where((tone < .55)[:, None], rgb('6b5847'), np.where((tone < .86)[:, None], rgb('cfc8bb'), np.where((tone < .93)[:, None], rgb('8f2f22'), rgb('3f7a45')))), colour)
        d.lay(colour * (.75 + .5 * own[:, :1]), lit * .92, .10 + .16 * own[:, 0], .55)
        dull = body * crust * (1 - lit)                                        # the rest are dark and only shine
        d.tone(dull * (own[:, 0] - .5) * .5)
        d.r += (.30 + .4 * own[:, 2] - d.r) * dull * .6
        d.h += tall * .35 * dull * high / .10 * .5
        d.h += (tall * .55 * lit + body * lit * .3 * size) * high / .10 * .5
        d.lay(rgb('0f0b09'), (1 - body) * crust * .55, .85, 0)
    dirt(d, .55, rgb('120d0a'), 717)


every = PARTS[0]['v']
MOVED = np.array([*(every.min(0) + every.max(0))[:2] / 2, every[:, 2].min()])
finish('monument_chunk', dict(stone=paint), 1024, sight=(5., .9, .4))
V = (900, 720)
photograph('monument_chunk', {'a': ((16, -46, 32), (0, 0, 7), 34, V), 'b': ((-36, -30, 18), (0, 0, 8), 34, V), 'c': ((26, 40, 26), (0, 0, 8), 34, V), 'n': ((14, -24, 24), (1, -3, 9), 38, V)})
