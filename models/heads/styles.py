"""What many people share: the lines of age, and ways of wearing hair. Each person still has their own amounts."""
from kit import *
from hair import *
from skin import blob

def lines(s, h, nose_fold=0., mouth_fold=0., crow=0., under=0., forehead=0., frown=0., cheek=0., chin=0., lips=0., neck=0., rough=.06, fine=.02, rows=4, vee=False, seed=5, small=.35):
    """Every amount is the depth of that fold in centimetres; ``small`` weakens the lesser ones, 1 only for the very old."""
    crow *= small; lips *= small; lesser = under * small; cheek *= .4 + .6 * small; mouth_fold *= .5 + .5 * small; rough *= .5 + .5 * small; fine *= .5 + .5 * small
    K = s.stroke; D = fbm(s.p, 3., seed, 3) * rough + fbm(s.p, .9, seed + 1, 3) * fine; ex, bz, mz, mw, br, cz = h.eye_x, h.base_z, h.mouth_z, h.mouth_w, 2. + h.brow_z, h.chin_z
    for k in (1, -1):
        j = 1 + .12 * k * np.sin(seed)                                                                  # no two halves alike
        if nose_fold: D += K([(k * (1.55 * h.nose_wide + .15), bz + .75), (k * (mw * .5 + 1.35), bz - .5), (k * (mw + .75), mz + .1), (k * (mw + .95), mz - 1.1)], .26, nose_fold * j, .6)
        if mouth_fold: D += K([(k * (mw + .15), mz - .2), (k * (mw + .35), mz - 1.2), (k * (mw + .1), cz + .6)], .20, mouth_fold * j, .5)
        if crow:
            for i in range(4): D += K([(k * (ex + 1.7), .30 - .32 * i), (k * (ex + 2.3), .52 - .5 * i), (k * (ex + 2.9), .75 - .74 * i)], .08, crow * (1 - .12 * i))
        if under: D += K([(k * (ex - 1.25), -1.2), (k * ex, -1.8), (k * (ex + 1.6), -1.3)], .16, under * j, .45); D += K([(k * (ex - 1.), -1.9), (k * (ex + .4), -2.6), (k * (ex + 1.9), -2.1)], .14, lesser * .55, .4); D += K([(k * (ex - .9), -.95), (k * ex, -1.25), (k * (ex + 1.2), -.9)], .08, lesser * .35)
        if frown: D += K([(k * .42, br + 1.7), (k * .58, br + .6), (k * .48, br - .55)], .15, frown * j); D += K([(k * 1.0, br + 1.9), (k * 1.25, br + 1.0), (k * 1.1, br + .3)], .13, frown * .5)
        if cheek: D += K([(k * 5.4, -2.6), (k * 5.05, -4.6), (k * 5.3, -6.6)], .28, cheek); D += K([(k * 4.55, -4.2), (k * 4.3, -6.1), (k * 4.6, -7.9)], .20, cheek * .8)
        if forehead and vee:
            for i in range(rows): z = br + 1.75 + .95 * i; D += K([(k * .35, z - .45), (k * 1.7, z + .35), (k * 3.6, z + .5), (k * 5.0, z - .2)], .18, forehead * max(1 - (.16 + .5 * (1 - small)) * i, .1) * j, .55)
        if lips:
            for i in range(5): x = k * (.25 + .5 * i); D += K([(x, h.lip_top(x) + .75), (x * .96, h.lip_top(x) + .12)], .07, lips); D += K([(x * 1.02, h.lip_bottom(x) - .12), (x * 1.06, h.lip_bottom(x) - .6)], .07, lips * .7)
        if neck: D += K([(k * 1.4, -11.5), (k * 1.6, -14.5), (k * 1.3, -17.5)], .30, -neck, .3)
    if forehead and not vee:
        rng = np.random.default_rng(seed)
        for i in range(rows): z = br + 1.6 + .95 * i; w = rng.uniform(-.15, .15, 5); D += K([(-4.5, z - .25 + w[0]), (-2.2, z + .2 + w[1]), (0, z - .05 + w[2]), (2.2, z + .2 + w[3]), (4.5, z - .25 + w[4])], .17, forehead * max(1 - (.15 + .5 * (1 - small)) * i, .1), .5)
    if chin: D += K([(-1.7, mz - 1.75), (0, mz - 1.95), (1.7, mz - 1.75)], .26, chin)
    if neck:
        for z, w in ((-12.6, 5), (-14.6, 5.2), (-16.6, 5)): D += K([(-w * .8, z + .5), (0, z), (w * .8, z + .5)], .24, neck * .8, .4)
    return D

def scowl(s, h, deep=.6, across=.4, soft=1.):
    """Upright folds pressed up between the brows, unevenly, and one across the root of the nose."""
    K = s.stroke; b = 2. + h.brow_z; D = np.zeros(len(s.p), F)
    for x, x2, top, f in ((-.62, -.95, 2.5, 1.), (.55, .80, 2.9, .85), (-.05, .06, 1.7, .55)): D += K([(x2, b + top), (x, b + .8), (x * .9, b - .5)], .15 * soft, deep * f, .45)
    D += K([(-1.15, b - .95), (-.2, b - 1.25), (1.1, b - .90)], .14, across, .5); D += K([(-.9, b - 1.6), (.1, b - 1.8), (.95, b - 1.5)], .11, across * .5, .5)
    for k in (1, -1): D += K([(k * 1.2, b + .1), (k * 2.3, b + .55), (k * 3.3, b + 1.35)], .55, -deep * .35, .4)                          # the flesh that is pushed together above them
    return D

def bushy(R, s, h, rng, line, high=1.2, stand=1., long=2.2, count=260, hang=0.):
    """Eyebrows like hedges: layers of single long hairs, each layer standing further out and wilder than the last."""
    count = int(np.clip(count * .075, 13, 18))
    for k in (1, -1):
        c = bez([(a * k, b, 0) for a, b in h.brow_line(line, k)], 40)[:, :2]; g = np.gradient(c, axis=0); u = np.linspace(0, 1, len(c))
        for out, size, wild, n in ((.30, .60, .16, 1.), (.62, .85, .24, 1.), (1., 1., .38, .75), (1.15, 1.25, .60, .22)):
            m = int(count * n); t = np.sort(rng.beta(1.05, 1.2, m)); body = np.interp(t, [0, .12, .6, 1], [.80, 1., .90, .40]); v = np.clip(rng.normal(0, .55, m), -1, 1); at = np.stack([np.interp(t, u, c[:, 0]), np.interp(t, u, c[:, 1]) + v * high * .5 * body], 1); way = np.stack([np.interp(t, u, g[:, 0]), np.zeros(m), np.interp(t, u, g[:, 1])], 1)
            p = s.on(at); i = np.array([np.argmin(((s.p - a) ** 2).sum(1)) for a in p]); p, n_ = s.p[i], s.n[i]; up = np.interp(t, [0, .15, .5, 1], [1.0, .55, .10, -.35])[:, None] - .5 * v[:, None] - hang
            d = unit(unit(way) + V3(0, 0, 1) * up + rng.normal(0, wild, (m, 3))); d = unit(d - n_ * (d * n_).sum(1, keepdims=True)) + n_ * (.55 + .75 * out); L = long * size * rng.uniform(.65, 1.25, m) * np.interp(t, [0, .2, 1], [.65, 1, .95])
            lay(R, grow(h.solid, p, n_, d, L, 4, fall=.30 + .8 * hang, clear=(.03, stand * out * .8), sink=.04), rng.uniform(.62, 1.15, m) * high ** .5, (0, 4, 1), rng.choice((0, 1, 2, 3, 1, 3), m), 1, rng, 22, soft=.75); R.keep()

def shuffle(rng, choice, n): return rng.choice(choice, n)

def tufts(R, s, h, rng, mask, layers, comb, jitter=.3, fall=.12, clear=(.06, .5), centre=(0, -1, 3), roll=22, soft=.80, bend=None, wide=(.8, 1.35), cells_=(1, 2, 1, 6, 5, 2), row=0, segments=5, sink=.1, seed=3, scale=None, over_ears=False, edge=.45, fine=True, loose=.4, hug=None):
    """``layers``: (gap between roots, length, lift). ``comb(p, n)`` says which way the hair is combed."""
    mask = np.clip(mask, 0, 1); beard_ = row == 1; full = layers[-1]; plan = [(g * (1.15 if beard_ else 1.32), l, a, 1.3 if i == 0 else .85, cells_, mask ** 1.5) for i, (g, l, a) in enumerate(layers)]   # wide locks close to the skin, narrow ones over them
    if fine:                                                                                                    # loose single hairs over them, and short down where the hair begins
        plan.append((full[0] * 1.6, full[1] * 1.08, full[2] + .10 * loose, .75, (7,) if beard_ else (5, 4, 7), mask ** 2))
        if not beard_: plan.append((.40, max(full[1] * .30, .5), .10 * loose, .42, (4, 5, 7), np.clip(4 * mask * (1 - mask), 0, 1)))
    for j, (gap, long, lift, thin, cells_, mask) in enumerate(plan):
        i = scatter(s, mask * .6, gap, seed + j, row == 0)
        if not len(i): continue
        p, n = s.p[i], s.n[i]; c = comb(p, n); c = unit(c - n * (c * n).sum(1, keepdims=True)); d = c + n * lift + rng.normal(0, jitter, p.shape); L = long * rng.uniform(.65, 1.25, len(i)) * (scale(p) if scale else 1.) * (edge + (1 - edge) * smooth01(mask[i], .1, .95) if j < len(layers) else 1.)
        l = grow(h.solid, p, n, d, L, max(3, segments - (2 if j == 0 else 1)) if segments > 3 else segments, fall=fall(p) if callable(fall) else fall, bend=bend, clear=(clear[0], clear[1] * (1 + .3 * min(j, 2))), sink=sink, hug=hug); l = l if over_ears or beard_ else clear_of_ears(l, h); lay(R, l, thin * rng.uniform(*wide, len(i)), centre, shuffle(rng, cells_, len(i)), row, rng, roll, soft=soft)

def grows(P, h, edge, soft=.4, low=-5.): return smooth01(hairline(P, edge) + .3 * noise(P, .8, 3), -.05, soft) * (1 - on_ear(P, h)) * (P[:, 2] > low)

def beard(R, s, h, rng, mask, long=1.2, gap=.36, lift=.35, width=.6, curl=.0, cells_=(6, 7), fall=.25):
    """Hair on the jaw: it leaves the skin downwards."""
    tufts(R, s, h, rng, mask, ((gap, long * .55, lift), (gap * 1.1, long, lift * 1.15)), lambda p, n: np.tile(V3(0, .1, -1), (len(p), 1)), .25, fall, (.03, .25), (0, 0, -6), 24, .78, edge=.55, wide=(width * .8, width * 1.3), cells_=cells_, row=1, segments=3, sink=.05, seed=11)

def jaw_mask(P, h, high=0., low=-13.):
    """Where a man's beard grows, from the ears round the chin; ``high`` raises its upper edge on the cheeks."""
    x, y, z = P.T; ax = np.abs(x); edge = np.interp(ax, [0, 1.2, 2.6, 4.0, 5.4, 6.5], [h.mouth_z - 1.2, h.mouth_z - 1.35, h.mouth_z - .9, h.mouth_z + .1 + high, h.base_z + .6 + high, -1.6 + high]); return smooth01(edge + .35 * noise(P, .7, 19) - z, -.35, 1.5) * smooth01(z, low, low + 1.2) * smooth01(y + .9 * noise(P, 1.1, 23), -1.2, 1.9)

def lip_beard(P, h, thick=1.):
    x, y, z = P.T; top = h.lip_top(x) + .12; return smooth01(z, top[...] - .1, top + .1) * smooth01(h.base_z - .05 - .25 * np.abs(x) - z, -.2, .2) * smooth01(h.mouth_w + .5 - np.abs(x), 0, .5) * (y > 6) * thick
