"""Plates of armour: how they are shaped, drawn and set on both sides of a body."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tailor import *

def rect(u, v, cx, cy, w, h, r=.004):
    """How far outside a rectangle with round corners a place is."""
    a, b = np.abs(u - cx) - w / 2 + r, np.abs(v - cy) - h / 2 + r
    return np.hypot(np.maximum(a, 0), np.maximum(b, 0)) + np.minimum(np.maximum(a, b), 0) - r
def groove(c, d, wide=.0022, deep=.0018): c.height -= deep * np.exp(-(d / wide) ** 2)
def raised(c, d, high, soft=.0014): c.height += high * smooth(soft, -soft, d)
def rivet(c, u, v, r=.0045, high=.0022):
    j, i = int(v / c.px), int(u / c.px); n = int(r / c.px * 1.7) + 2; h, w = c.shape; box = np.s_[max(j - n, 0):min(j + n, h), max(i - n, 0):min(i + n, w)]
    if c.x[box].size == 0: return
    d = np.hypot(c.x[box] - u, c.y[box] - v) / r; c.height[box] += high * np.sqrt(np.clip(1 - d ** 2, 0, 1)) - .0006 * np.exp(-((d - 1.15) / .14) ** 2)
def rivets(c, a, b, step=.03, **k):
    a, b = np.array(a, float), np.array(b, float); n = max(int(np.linalg.norm(b - a) / step), 1)
    for t in np.linspace(0, 1, n + 1): rivet(c, *(a + (b - a) * t), **k)
def rim(c, wide=.007, high=.0022, left=True, right=True, top=True, bottom=True):
    """A bead rolled along the named edges."""
    d = np.full(c.shape, 9.)
    for on, q in ((left, c.x), (right, c.wide - c.x), (top, c.y), (bottom, c.high - c.y)):
        if on: d = np.minimum(d, q)
    c.height += high * smooth(wide, wide * .75, d); groove(c, d - wide * 1.12, .0015, .0010)
def slots(c, cx, cy, w, h, n, deep=.004):
    """A row of level slots, black inside."""
    for k in range(n):
        d = rect(c.x, c.y, cx, cy + (k - (n - 1) / 2) * h * 1.9, w, h, h * .48); q = smooth(.0009, -.0009, d); c.height -= deep * q; c.height += .0010 * np.exp(-((d - .0018) / .0016) ** 2); c.occ *= 1 - .8 * q

GUN = dict(tone=srgb('57544b'), dark=srgb('2c2b27'), bright=srgb('a19c8f'))
def steel(c, seed, look=GUN, wear=1., dirt=.5, metal=.78):
    """Blackened plate: polished where it is knocked, brown where water stood, scored and dented."""
    sh, px = c.shape, c.px; big = fbm(sh, .11 / px, seed, 4); mid = fbm(sh, .018 / px, seed + 7, 5); fine = noise(sh, max(.0016 / px, 1.6), seed + 9); drip = noise(sh, .006 / px, seed + 11, 90, 9)
    dents = smooth(1.5, 2.8, noise(sh, .020 / px, seed + 13)); cuts = scratches(sh, px, seed + 17, int(c.high * c.wide * 900 * wear), .07, max(.0006, px * .7)); c.height += -.0011 * dents - .00018 * cuts + .000035 * fine + .00010 * mid
    near, wide = np.clip(c.hollow(max(.0018, px * 1.8)), -2, 2), np.clip(c.hollow(.006), -2, 2); high = np.clip(-near, 0, 2) * .7 + np.clip(-wide, 0, 2) * .5; low = np.clip(near, 0, 2) * .5 + np.clip(wide, 0, 2) * .6
    rub = smooth(.75, 1.7, high * wear + .32 * mid + .12 * fine); chips = smooth(1.95, 2.25, mid + .35 * big + .25 * fine + .55 * np.clip(high, 0, 1)) * wear; bare = np.clip(np.maximum(rub, chips * .6) + cuts * .55, 0, 1)
    grime = np.clip(smooth(.35, 1.7, low + .25 * mid) * .85 + dirt * smooth(.2, 1.8, big + .6 * drip) * .5, 0, .92); rust = smooth(.9, 1.9, low * .7 + mid * .7 + drip * .4) * dirt
    col = mix(np.broadcast_to(look['tone'], (*sh, 3)).copy(), np.broadcast_to(look['dark'], (*sh, 3)), np.clip(.40 + .18 * big + .12 * mid, 0, .9)); col = mix(col, np.broadcast_to(look['bright'], col.shape), bare * .85); col = mix(col, np.broadcast_to(srgb('1d1812'), col.shape), grime * (1 - bare * .6)); col = mix(col, np.broadcast_to(srgb('5e3a20'), col.shape), rust * .45 * (1 - bare * .5))
    c.colour[:] = np.clip(col * (1 + .05 * fine)[..., None], .004, .9); c.rough[:] = np.clip(.46 + .06 * mid - .13 * bare + .32 * grime + .15 * rust, .24, .95); c.metal[:] = np.clip(metal * (1 - .75 * grime) * (1 - .5 * rust), 0, 1)

def canvas(c, seed, tone='7a6647', dark='3e3222', bands=None):
    """Heavy woven stuff over padding, oily where it folds. bands gives ribs a height and a width."""
    sh, px = c.shape, c.px; f = .0045 * folds(sh, .035 / px, seed, 8, .9) + .0025 * folds(sh, .06 / px, seed + 5, 62)
    if bands: f = f * .35 + bands[0] * ridge(c.y / bands[1], 2.2)
    slow = blur(f, .002 / px); c.height += slow; c.height += .00013 * np.sin(c.x * 2 * np.pi / (px * 3.1)) * np.sin(c.y * 2 * np.pi / (px * 3.1)); big = fbm(sh, .07 / px, seed + 20, 5); deep = np.clip(c.hollow(.007), -2, 2); fine = noise(sh, 1.8, seed + 30)
    col = mix(np.broadcast_to(srgb(tone), (*sh, 3)).copy(), np.broadcast_to(srgb(dark), (*sh, 3)), np.clip(.30 + .16 * big + .45 * np.clip(deep, 0, 1), 0, .95)); col = mix(col, np.broadcast_to(srgb('a8946e'), col.shape), np.clip(-deep - .3, 0, 1) * .35); c.colour[:] = np.clip(col * (1 + .07 * fine)[..., None], .004, .9); c.rough[:] = .88; return slow

def rubber(c, seed, ring=.011, high=.003):
    """A ribbed hose: ribs run across it."""
    q = ridge(c.y / ring, 2.6); c.height += high * q; mid = fbm(c.shape, .012 / c.px, seed, 4); col = np.broadcast_to(srgb('35312b'), (*c.shape, 3)) * (.35 + .75 * q + .10 * mid)[..., None]; dust = smooth(.2, 1.4, mid) * (1 - q) * .5 + .25 * smooth(.85, 1, q); c.colour[:] = mix(col, np.broadcast_to(srgb('8a7a60'), col.shape), dust * .5); c.rough[:] = .62 + .1 * mid; c.metal[:] = .15

SWAP = lambda b: b.replace(' R ', ' ~ ').replace(' L ', ' R ').replace(' ~ ', ' L ') if ' R ' in b or ' L ' in b else b.replace(' RU', ' ~U').replace(' LU', ' RU').replace(' ~U', ' LU')
def both(piece, make):
    """What make puts on the right side is put on the left as well."""
    q = Piece('half', piece.skin); make(q); at = 0; counts = np.cumsum([0] + [len(v) for v in q.v]); faces = [[] for _ in q.v]
    for f in q.f: k = np.searchsorted(counts, f[0], 'right') - 1; faces[k].append(tuple(i - counts[k] for i in f))
    for v, f, uv, w in zip(q.v, faces, q.uv, q.w): piece.add(v, f, uv, w); piece.add(v * [-1, 1, 1], [g[::-1] for g in f], uv, {SWAP(b): x for b, x in w.items()})

ALL = ('top', 'bottom', 'left', 'right')
class Plate:
    """A sheet of steel: where every place of its chart lies on the body, and what is drawn there."""
    def __init__(s, name, shape, high, wide, draw, rows, cols, weights, centre, rolled=ALL, thick=.007, puff=1.): s.name, s.shape, s.high, s.wide, s.draw, s.rows, s.cols, s.weights, s.centre, s.rolled, s.thick, s.puff = name, shape, high, wide, draw, rows, cols, weights, np.array(centre, float), rolled, thick, puff
    def chart(s, px, seed):
        c = Chart(s.high, s.wide, px, seed); P = s.shape(c.y / c.high, c.x / c.wide); s.draw(c, P); c.slow = blur(c.height, .0022 / px).astype(np.float32); return c
    def cut(s, piece, atlas, c):
        T, S = np.meshgrid(np.linspace(0, 1, s.rows), np.linspace(0, 1, s.cols), indexing='ij'); P = s.shape(T, S); N = grid_normals(P); flip = ((P - s.centre) * N).sum() < 0; N = -N if flip else N; P = P + N * (s.puff * sample(c.slow, T * (c.shape[0] - 1), S * (c.shape[1] - 1)))[..., None]
        piece.sheet(P, atlas, c, s.weights, flip=flip, rolled=s.rolled, thick=s.thick, plain=True)

def packed(size, charts, gap=5):
    """All charts on one picture, the tall ones first and low ones on top of each other in what is left beside them."""
    a = Atlas(size); free = [(0, 0, size, size)]
    for c in sorted({id(c): c for c in charts.values()}.values(), key=lambda c: -max(c.shape)):
        h, w = c.shape[0] + 2 * gap, c.shape[1] + 2 * gap; fits = [(min(W - w, H - h), max(W - w, H - h), i) for i, (x, y, W, H) in enumerate(free) if W >= w and H >= h]
        if not fits: raise ValueError(f'the picture is full: {c.shape}; left {free}')
        x, y, W, H = free.pop(min(fits)[2]); a.shelf = [x, y, 0]; a.size = 10 ** 6; a.put(c, gap); a.size = size
        free += [(x + w, y, W - w, H), (x, y + h, w, H - h)] if W - w > H - h else [(x + w, y, W - w, h), (x, y + h, W, H - h)]
    return a
