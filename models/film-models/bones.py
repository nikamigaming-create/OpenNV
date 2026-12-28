"""Bones by our own hand: long bones, ribs, back bones and the skull of a horned beast."""
from kit import *
from surfaces import bone


def along_rest(part, path):
    """Rest places that follow the bone, so that its grain does."""
    t, a, b = frames(path); run = np.r_[0, np.cumsum(length(np.diff(path, axis=0)))]; i = np.argmin(((part.v[:, None] - path[None]) ** 2).sum(-1), 1); q = part.v - path[i]
    part.rest = (np.stack([(q * a[i]).sum(1), (q * b[i]).sum(1), run[i] + (q * t[i]).sum(1)], 1) + CHANCE.random(3) * 5).astype(np.float32); return part


def long_bone(size, triangles, mat=None, bend=.03, seed=0, keep=False):
    """A thigh bone standing on its knuckles, its ball above; size is its length."""
    def shape(p):
        q = p / size; x = q[:, 0] - bend * np.sin(np.clip(q[:, 2], 0, 1) * math.pi); q = np.stack([x, q[:, 1], q[:, 2]], 1)
        d = limb(q, (0, 0, .14), (0, 0, .84), .043, .040); d = blend(d, limb(q, (0, .016, .2), (0, .022, .75), .026, .024), .03)
        for s in (-1, 1): d = blend(d, ellipsoid(q, (s * .052, .012, .055), (.048, .070, .056)), .035)
        d = blend(d, ellipsoid(q, (0, -.02, .10), (.062, .05, .07)), .06); d = carve(d, ellipsoid(q, (0, .055, .02), (.018, .05, .06)), .02); d = carve(d, ellipsoid(q, (0, -.065, .075), (.022, .018, .07)), .03)
        d = blend(d, limb(q, (0, 0, .84), (-.075, 0, .925), .046, .034), .04); d = blend(d, ellipsoid(q, (-.098, 0, .945), (.052, .052, .050)), .018); d = blend(d, ellipsoid(q, (.045, .01, .915), (.040, .046, .060)), .05); d = blend(d, ellipsoid(q, (-.03, .03, .80), (.022, .025, .03)), .03)
        return (d + .0022 * noise(q * 18, seed) + .0016 * noise(q * 45, seed + 3)) * size
    got = sculpt(shape, (-.19 * size, -.12 * size, -.03 * size), (.14 * size, .12 * size, 1.03 * size), size / 130, triangles, mat or bone(), keep=keep); path = np.stack([bend * size * np.sin(np.linspace(0, math.pi, 40)), np.zeros(40), np.linspace(0, size, 40)], 1)
    [along_rest(g, path) for g in (got if keep else (got,))]; return got


def rib(path, wide, thick, triangles, mat=None, seed=0):
    """A flat curved bone along a path, thick where it joined the back, thin at the end."""
    path = smooth_path(path, 48); t, a, b = frames(path, (0, 1, 0)); u = np.linspace(0, 1, 48); w = wide * np.interp(u, [0, .04, .10, .5, .9, 1], [.75, .85, .62, 1, .85, .35]); h = thick * np.interp(u, [0, .04, .10, .5, .95, 1], [1.6, 1.7, 1.15, 1, .7, .35]); sides = max(6, int(triangles / 94 / 1))
    n = max(12, int(triangles / (2 * sides))); k = np.linspace(0, 47, n); at = lambda x: np.stack([np.interp(k, np.arange(48), x[:, j]) for j in range(3)], 1); p, a, b = at(path), at(a), at(b); w, h = np.interp(k, np.arange(48), w), np.interp(k, np.arange(48), h); g = np.arange(sides) / sides * 2 * math.pi
    c, s = np.cos(g), np.sin(g); groove = 1 - .28 * np.exp(-((g - 1.5 * math.pi) / .5) ** 2); lump = 1 + .06 * noise(np.stack([k * .4 + seed * 9, k * 0, k * 0], 1), seed); r = np.stack([(w * lump)[:, None] * c, h[:, None] * s * groove], -1)
    v = (p[:, None] + r[..., :1] * a[:, None] + r[..., 1:] * b[:, None]).reshape(-1, 3); f = grid_faces(n, sides, True).tolist() + [list(range(sides))[::-1], [(n - 1) * sides + i for i in range(sides)]]; run = np.r_[0, np.cumsum(length(np.diff(p, axis=0)))]
    return Part(v, f, mat or bone(), np.stack([np.repeat(run, sides) * 0 + r[..., 0].ravel(), r[..., 1].ravel(), np.repeat(run, sides)], 1) + CHANCE.random(3) * 5)


def back_bone(size, triangles, mat=None, seed=0):
    """One bone of a spine: a drum with wings and a tall thorn (up, +Z); the spine runs along Y."""
    def shape(p):
        q = mirrored(p / size); d = np.maximum(length(q[:, [0, 2]] * vec(1, 1.1)) - .20 - .035 * (q[:, 1] / .17) ** 2, np.abs(q[:, 1]) - .17) - .02; d = blend(d, limb(q, (.08, .02, .16), (.16, .05, .30), .07, .06), .06); d = blend(d, limb(q, (0, .06, .32), (0, .16, .86), .062, .035) , .08); d = blend(d, limb(q, (.12, .02, .2), (.52, .10, .24), .065, .038), .07)
        d = carve(d, limb(q, (0, -.3, .27), (0, .3, .27), .065), .02); return (d + .008 * noise(q * 9, seed) + .004 * noise(q * 24, seed)) * size
    return sculpt(shape, (-.62 * size, -.26 * size, -.28 * size), (.62 * size, .32 * size, .95 * size), size / 62, triangles, mat or bone())


def mirrored(p): q = p.copy(); q[:, 0] = np.abs(q[:, 0]); return q


def horned_skull(size, triangles, mat=None, horns=True, keep=False):
    """Looks along -Y with its brow up; size is its length without the horns."""
    def shape(p):
        q = mirrored(p / size); d = ellipsoid(q, (0, .10, .02), (.205, .20, .17)); d = blend(d, ellipsoid(q, (0, -.12, .015), (.175, .28, .125)), .10); nose = limb(q * vec(1, 1, 1.18), (0, -.20, .01), (0, -.72, -.085), .135, .085); d = blend(d, nose, .10)
        d = blend(d, limb(q, (.135, -.02, -.04), (.115, -.40, -.13), .055, .045), .06); d = blend(d, limb(q, (.19, .04, .0), (.165, -.22, -.055), .038, .040), .05); d = blend(d, limb(q, (.05, -.74, -.10), (.075, -.62, -.12), .045, .05), .04)
        d = blend(d, ellipsoid(q, (.158, -.070, .070), (.070, .108, .088)), .045); d = carve(d, ellipsoid(q, (.215, -.088, .064), (.105, .070, .058)), .009); d = carve(d, ellipsoid(q, (.130, -.095, .040), (.060, .042, .038)), .015); d = carve(d, ellipsoid(q, (.03, -.66, .0), (.042, .15, .075)), .025); d = blend(d, limb(q, (0, -.48, .078), (0, -.60, .05), .016, .008), .02)
        d = carve(d, ellipsoid(q, (0, -.30, -.17), (.085, .36, .09)), .03); d = carve(d, limb(q, (.235, .10, -.01), (.20, -.02, -.02), .035), .03); d = blend(d, limb(q, (0, .13, .165), (.17, .14, .125), .058, .062), .05)
        for i in range(6): d = blend(d, block(q, (.112 - i * .004, -.17 - i * .052, -.165 + i * .004), (.020, .021, .035), .008), .006)
        seam = np.abs(q[:, 0] - .004 * np.sin(q[:, 1] * 90)) - .003; d = d + .006 * step(.006, 0, seam) * (q[:, 2] > .05); d = d + .004 * noise(q * 11, 3) + .0025 * noise(q * 32, 4)
        if horns: d = blend(d, limb(q, (.12, .135, .13), (.235, .135, .148), .066, .060) + .004 * noise(q * vec(9, 40, 40), 6), .04)
        return d * size
    wide = .32; got = sculpt(shape, (-wide * size, -.84 * size, -.26 * size), (wide * size, .36 * size, .30 * size), size / 105, triangles, mat or bone(), keep=keep)
    for g in (got if keep else (got,)): g.rest = g.rest[:, [0, 2, 1]].copy()
    return got


def horn_surface():
    def build(t):
        long = t.stretch(t.rest, (1, 1, .06)); hair = t.noise(420, 3, .6, long); flake = t.noise(60, 4, .6, long); ring = ((t.extra * 46 + flake * .8).sin() + 1) * .5; root = t.step(t.extra, .42, .0)
        c = t.mix(srgb('5b4a37'), srgb('231a13'), t.step(t.extra + (flake - .5) * .4, .25, .8)); c = t.mix(c, srgb('9a8464'), t.step(flake, .5, .72) * .5 * (1 - t.extra)); c = t.mix(c, srgb('1a120c'), ring * root * .45); t.done(t.times(c, .75 + hair * .5), (.42 + hair * .25), 0., hair * .0004 + ring * root * .0016 + flake * .0008)
    return surface('horn', build)


def horns(size, turns=1.):
    """The two horns that go with the skull: out, forward and up to a point."""
    out = []; line = smooth_path([(.225, .135, .147), (.33, .135, .155), (.47, .10, .175), (.60, .03, .25), (.665, -.03, .37), (.665, -.07, .50)], 26); u = np.linspace(0, 1, 26); w = np.interp(u, [0, .1, .4, .7, .9, 1], [.064, .062, .050, .032, .014, .002])
    for s in (-1, 1): t = tube(line * np.array([s, 1, 1]) * size, w * size * (1 + .02 * np.sin(u * 60) * (u < .45)), 14, horn_surface()); out.append(t)
    return out
