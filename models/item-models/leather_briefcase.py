"""A tan leather case lying on its back, its handle to the front: two dark straps with buckles, two locks, stitched all round."""
from item_kit import *
from stuffs import *
BREAK[0] = 48.
W, D, H, CUT = 44.0, 31.0, 10.6, 6.4

ring = lambda w, d, r, z, n=5: np.c_[rounded(w, d, r, n), np.full(4 * (n + 1), z)]


def sag(q):
    """Old leather: the lid has sunk a little, the sides belly out."""
    x, y, z = q.T
    q = q.copy()
    mid = np.clip(1 - (np.abs(x) / (W / 2)) ** 2.4, 0, 1) * np.clip(1 - (np.abs(y) / (D / 2)) ** 2.4, 0, 1)
    top = np.clip((z - H + 1.4) / 1.0, 0, 1)
    q[:, 2] += top * mid * (.55 + .28 * np.sin(x * .33 + 1) * np.cos(y * .28)) * 1.
    side = np.clip(z / 2, 0, 1) * np.clip((H - z) / 2, 0, 1)
    q[:, 1] += np.sign(y) * side * (np.abs(y) > D / 2 - 1.5) * np.clip(1 - (np.abs(x) / (W / 2)) ** 2, 0, 1) * .35
    q[:, 0] += np.sign(x) * side * (np.abs(x) > W / 2 - 1.5) * np.clip(1 - (np.abs(y) / (D / 2)) ** 2, 0, 1) * .25
    return q


def skin_(rows, mat, cap=None):
    mark = len(PARTS)
    loft(rows, mat, False, False, 40)
    for p in PARTS[mark:]:
        p['own'] = p['v'].copy()
        p['v'] = sag(p['v'])


# straight sides need points along them to bend
def fine(w, d, r, z):
    c = rounded(w, d, r, 4)
    out = []
    for a, b in zip(c, np.roll(c, -1, 0)):
        n = max(1, int(np.linalg.norm(b - a) / 4))
        out += [a + (b - a) * k / n for k in range(n)]
    return np.c_[np.array(out), np.full(len(out), z)]


skin_([fine(W - 1.6, D - 1.6, .9, .02), fine(W - .5, D - .5, 1.4, .22), fine(W, D, 1.7, .8), fine(W, D, 1.7, 3.4), fine(W, D, 1.7, CUT - .75), fine(W + .25, D + .25, 1.8, CUT - .65), fine(W + .25, D + .25, 1.8, CUT - .12), fine(W - .1, D - .1, 1.7, CUT)], 'hide')
skin_([fine(W - .1, D - .1, 1.7, CUT + .04), fine(W + .35, D + .35, 1.85, CUT + .16), fine(W + .35, D + .35, 1.85, CUT + .80), fine(W + .1, D + .1, 1.7, CUT + .9), fine(W + .1, D + .1, 1.7, H - 1.2), fine(W - .3, D - .3, 1.6, H - .42), fine(W - 1.3, D - 1.3, 1.3, H), fine(W - 2.6, D - 2.6, .6, H - .05)], 'hide')
xs, ys = np.linspace(-(W - 1.3) / 2, (W - 1.3) / 2, 19), np.linspace(-(D - 1.3) / 2, (D - 1.3) / 2, 14)
g = np.array([[(x, y, H) for x in xs] for y in ys])
c = 1.3 * .3
for i, j, sx, sy in ((0, 0, 1, 1), (0, -1, -1, 1), (-1, 0, 1, -1), (-1, -1, -1, -1)):
    g[i, j] += (c * sx, c * sy, 0)
f = [(i * 19 + k, i * 19 + k + 1, (i + 1) * 19 + k + 1, (i + 1) * 19 + k) for i in range(13) for k in range(18)]
put(sag(g.reshape(-1, 3)), f, 'hide', 60, g.reshape(-1, 3))
lid([rounded(W - 1.6, D - 1.6, .9, 4)], .02, 'hide', -1, weight=.45)
for x in (-1, 1):                                                             # studs under it, and sewn corners
    for y in (-1, 1):
        with At((x * (W / 2 - 3), y * (D / 2 - 3), .04), upon((0, 0, -1))):
            lathe([(.7, 0), (.55, .22), (.01, .34)], 'brass', 12, 60, False, False)
        for z0, z1 in ((.0, 3.0), (H - 3.0, H)):
            a = np.radians(np.linspace(-8, 98, 7))
            r = 1.95
            cx, cy = x * (W / 2 - 1.7), y * (D / 2 - 1.7)
            rows = []
            for z, e in ((z0 + (.35 if z0 == 0 else 0), 0), (z0 + .5 if z0 == 0 else z0 + .1, .05), (z1 - .1 if z0 == 0 else z1 - .45, .05), (z1 if z0 == 0 else z1 - .2, 0 if z0 == 0 else -.25)):
                rows.append([(cx + x * (r + e) * math.cos(t), cy + y * (r + e) * math.sin(t), z) for t in a])
            loft(rows, 'corner', False, False, 50, around=False, flip=False)
# ----- the straps
for x in (-10.6, 10.6):
    y0 = D / 2
    way = [(-y0 - .42, .9), (-y0 - .62, 3.0), (-y0 - .66, CUT), (-y0 - .52, H - 1.0), (-y0 - .12, H - .12), (-y0 + .9, H + .28)]
    line = [(y, z) for y, z in way] + [(y, H + .33) for y in np.linspace(-y0 + 3, y0 - 3, 9)] + [(-y, z) for y, z in way[::-1]]
    pts = np.array([(x, y, z) for y, z in line])
    own = pts.copy()
    lift = sag(np.c_[pts[:, 0], pts[:, 1], np.full(len(pts), H)])[:, 2] - H
    pts[:, 2] += np.where(pts[:, 2] > H, lift, 0)
    ups = np.gradient(pts, axis=0)[:, [0, 2, 1]] * (1, 1, -1)
    ups = np.where((ups @ np.array([0, 0, 1.]) < 0)[:, None], -ups, ups)
    mid = np.array([x, 0, H / 2])
    ups = np.where((((pts - mid) * ups).sum(1) < 0)[:, None], -ups, ups)
    strap(pts, 2.3, .26, 'dark', ups)
    PARTS[-1]['own'] = np.c_[PARTS[-1]['v'][:, 0] - x, PARTS[-1]['v'][:, 1], PARTS[-1]['v'][:, 2]]
    by = -4.6                                                                 # the buckle on the lid, the strap's end run through it
    bz = H + .52 + sag(np.array([[x, by, H]]))[0, 2] - H
    with At((x, by, bz)):
        q = rounded(3.5, 2.7, .45, 3)
        tube(np.c_[q, np.full(len(q), .16)], .17, 'steel', 7, True)
        tube([(-1.75, .0, .10), (1.75, .0, .10)], .13, 'steel', 7)
        tube([(0, .05, .12), (0, -.7, .34), (0, -1.36, .34)], .11, 'steel', 6)
        strap(np.array([(0, 1.5, .02), (0, .4, .06), (0, -.6, .10), (0, -1.7, .16), (0, -3.6, .06), (0, -6.6, .02), (0, -7.4, .0)]), np.array([2.2, 2.2, 2.2, 2.2, 2.2, 2.1, .9]), .24, 'dark', (0, 0, 1))
        PARTS[-1]['own'] = np.c_[(PARTS[-1]['v'] - FRAME[-1][0])[:, :2] + (0, 40), PARTS[-1]['v'][:, 2]]
        strap(np.array([(-1.4, -3.3, -.1), (-1.36, -3.3, .16), (-1.1, -3.3, .27), (1.1, -3.3, .27), (1.36, -3.3, .16), (1.4, -3.3, -.1)]), .9, .16, 'dark', np.array([(-1, 0, .1), (-1, 0, .6), (-.3, 0, 1), (.3, 0, 1), (1, 0, .6), (1, 0, .1)]))
# ----- the locks
for x in (-15.6, 15.6):
    with At((x, -D / 2 - .16, CUT + .1), turned(x=90)):
        slab([rounded(3.4, 2.4, .35, 3, (0, -1.5))], 0, .22, 'steel', .07)
        slab([rounded(3.0, 1.9, .3, 3, (0, 1.05))], 0, .22, 'steel', .07)
        slab([rounded(1.8, 3.3, .3, 3, (0, -.2))], .2, .46, 'steel', .08)
        block((0, -1.4, .50), (.55, .55, .12), 'steel', .08, 1)
        with At((0, -2.25, .2)):
            lathe([(.42, 0), (.42, .16), (.32, .2), (.01, .2)], 'brass', 14, 35, False, False)
            block((0, -.02, .2), (.05, .16, .02), 'hole', .01, 0)
        for u, v in ((-1.4, -2.4), (1.4, -2.4), (-1.2, 1.7), (1.2, 1.7)):
            with At((u, v, .2)):
                lathe([(.17, 0), (.13, .09), (.01, .12)], 'steel', 8, 60, False, False)
# ----- the handle, its rings, and black tape round the grip
for x in (-5.0, 5.0):
    with At((x, -D / 2 - .2, 4.2), turned(x=90)):
        slab([rounded(2.6, 2.4, .5, 3)], 0, .24, 'steel', .07)
        for u, v in ((-.9, -.8), (.9, -.8), (-.9, .8), (.9, .8)):
            with At((u, v, .22)):
                lathe([(.17, 0), (.13, .09), (.01, .12)], 'steel', 8, 60, False, False)
        tube([(-.8, 0, .1), (-.7, 0, .75), (0, 0, 1.0), (.7, 0, .75), (.8, 0, .1)], .19, 'steel', 7)
arc = curve([(-5.0, -D / 2 - .9, 4.2), (-5.1, -D / 2 - 2.2, 4.0), (-4.5, -D / 2 - 4.0, 3.6), (-2.6, -D / 2 - 5.0, 3.3), (0, -D / 2 - 5.2, 3.2), (2.6, -D / 2 - 5.0, 3.3), (4.5, -D / 2 - 4.0, 3.6), (5.1, -D / 2 - 2.2, 4.0), (5.0, -D / 2 - .9, 4.2)], .55)
s = np.linspace(-1, 1, len(arc))
tube(arc, np.interp(np.abs(s), [0, .5, .8, .93, 1], [.98, .92, .72, .62, .70]), 'grip', 12)
inner = arc[np.abs(s) < .47]
k = np.arange(len(inner))
thick = np.interp(np.abs(np.linspace(-1, 1, len(inner))), [0, 1], [1.10, 1.03])
rows, rad = [], []
for i in range(len(inner) - 1):                                               # lap over lap
    rows += [inner[i], inner[i] + (inner[i + 1] - inner[i]) * .9]
    rad += [thick[i] + .09, thick[i] + .02]
tube(np.array(rows), np.array(rad), 'tape', 12, crease=30)
tube(curve([inner[-2] + (0, -.6, -1.0), inner[-2] + (.3, -1.2, -1.7), inner[-2] + (.2, -1.9, -2.3), inner[-2] + (-.6, -2.6, -2.75)], .5), .12, 'tape', 6, flat=3.)
# a paper tag on a string
end = np.array([3.4, -D / 2 - 6.6, .42])
tube(curve([arc[-8] + (0, 0, -.7), arc[-8] + (-.2, -.7, -1.8), end + (.5, .8, .9), end + (0, .5, .1)], .5), .06, 'string', 5)
with At(end, turned(z=28)):
    slab([np.array([(-1.5, -3.6), (1.5, -3.6), (1.5, -.2), (.8, .6), (-.8, .6), (-1.5, -.2)]), ring_(.22, 8, (0, .1))], -.06, .0, 'tag', .015)


def hide(d):
    leather(rgb('a4622c'), 231, .45, .17, .009, rgb('d09a5c'))(d)
    x, y, z = d.q.T
    # the threads: along the lid's edge, and along both sides of the joint
    top = ramp(z, H - .2, H - .05)
    e = np.minimum(W / 2 - np.abs(x), D / 2 - np.abs(y))
    run = np.where(W / 2 - np.abs(x) < D / 2 - np.abs(y), y, x)
    a = np.where(np.abs(np.abs(x) - W / 2) < np.abs(np.abs(y) - D / 2), y, x)
    for off, pos, on in ((e - 1.35, run, top), (z - (CUT + 1.25), a, 1 - top), (z - (CUT - 1.10), a, 1 - top)):
        dash = ramp(np.abs((pos / .62) % 1 - .5), .42, .34)
        near = ramp(np.abs(off), .11, .05)
        d.h += (-ramp(np.abs(off), .30, .10) * .016 + near * dash * .030) * on
        d.lay(rgb('5d3618'), ramp(np.abs(off), .26, .08) * on * .5)
        d.lay(rgb('d9c08c'), near * dash * on * .85, .8)
    d.lay(rgb('4b2a14'), ramp(np.abs(np.abs(x) - 10.6), 1.6, 1.15) * .28 * top)      # darker beside the straps
    stain = d.fuzz(7., 235, 5)
    d.lay(rgb('553016'), ramp(np.abs(stain - .55), .07, .01) * ramp(z, 3, 9) * .35)
    d.lay(rgb('6a3c1a'), ramp(z, 2.2, .1) * .5)


def dark(d):
    leather(rgb('43230f'), 241, .6, .10, .004, rgb('7e4e2a'))(d)
    u, v = d.q[:, 0], d.q[:, 1]
    for s in (-1, 1):
        near = ramp(np.abs(u - s * .88), .10, .04)
        dash = ramp(np.abs((v / .5) % 1 - .5), .42, .34)
        d.h += near * (dash * .022 - .010)
        d.lay(rgb('b08f5e'), near * dash * .7)
    hole = ramp(np.hypot(u, (v + .55) % 1.5 - .75), .19, .13) * (v > 32.8) * (v < 39)
    d.lay(rgb('0c0806'), hole, .9)
    d.h -= hole * .06


def tag(d):
    plastic(rgb('c9b48a'), .8, 243, .6, 1.)(d)
    x, y = d.q[:, 0], d.q[:, 1]
    lines = ramp(np.abs(((y + 3.6) / .55) % 1 - .5), .10, .04) * (np.abs(x) < 1.2) * (y < -.6) * (y > -3.3)
    d.lay(rgb('4a3a2c'), lines * .5)
    pen = ramp(np.abs(np.sin(x * 9 + np.floor((y + 3.6) / .55) * 2.1) * .13 + ((y + 3.6) / .55) % 1 - .72), .09, .03) * (np.abs(x) < 1.0) * (y < -.9) * (y > -2.9)
    d.lay(rgb('20284a'), pen * .8)
    d.lay(rgb('5a2a1c'), ramp(np.hypot(x, y - .1), .5, .42) * .8)


STUFF = dict(hide=hide, dark=dark, corner=leather(rgb('6a3a1a'), 245, .6, .12, .005), steel=metal(rgb('9b978f'), .33, .7, 247, .7, 1.35, .001, rgb('5b3a2a'), .20), brass=metal(rgb('a98645'), .34, .6, 249), hole=metal(rgb('0c0b0a'), .9, .1, 3, .1),
             grip=leather(rgb('8a4e22'), 251, .7, .10, .004), tape=rubber(rgb('1c1c1e'), 253, .5), string=braid(rgb('b8a37a'), pitch=.05), tag=tag, screw=screw_head())
finish('leather_briefcase', STUFF, 1024, sight=(6., .9, .4))
V = (900, 720)
photograph('leather_briefcase', {'a': ((-44, -66, 48), (0, -2, 4), 32, V), 'b': ((14, -46, 22), (2, -14, 5), 42, V), 'c': ((50, 52, 40), (0, 0, 4), 34, V), 'n': ((-20, -34, 30), (-9, -9, 8), 38, V)})
