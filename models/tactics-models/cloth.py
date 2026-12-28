"""Cloth, hide and leather drawn from nothing but numbers: heights in metres, colours in linear light, on charts whose pixels all have one size."""
import numpy as np

def rng(seed): return np.random.default_rng(seed)
def smooth(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def mix(a, b, t): t = t[..., None] if np.ndim(a) and np.shape(a)[-1:] == (3,) or np.ndim(b) and np.shape(b)[-1:] == (3,) else t; return a + (b - a) * t
def srgb(h): c = np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]); return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)

def blur(a, sx, sy=None):
    """Gaussian in pixels, mirrored at the edges."""
    sy = sx if sy is None else sy
    for axis, s in ((1, sx), (0, sy)):
        if s < .3: continue
        n = a.shape[axis]; pad = min(n - 1, int(4 * s) + 1); w = [(0, 0)] * a.ndim; w[axis] = (pad, pad); b = np.pad(a, w, mode='symmetric')
        f = np.fft.rfftfreq(b.shape[axis]); k = np.exp(-2 * (np.pi * f * s) ** 2); shape = [1] * a.ndim; shape[axis] = -1
        b = np.fft.irfft(np.fft.rfft(b, axis=axis) * k.reshape(shape), n=b.shape[axis], axis=axis); a = np.take(b, range(pad, pad + n), axis=axis)
    return a

def noise(shape, size, seed, angle=0., stretch=1., wrap=False):
    """Smooth noise around 0 with a spread of 1; size is that of a spot in pixels, stretch how much longer it is along the angle (degrees from across)."""
    h, w = shape; ph, pw = (h, w) if wrap else (h + int(3 * size * stretch), w + int(3 * size * stretch)); a = rng(seed).standard_normal((ph, pw)); fy, fx = np.fft.fftfreq(ph)[:, None], np.fft.rfftfreq(pw)[None]
    c, s = np.cos(np.radians(angle)), np.sin(np.radians(angle)); al, ac = fx * c + fy * s, -fx * s + fy * c; sig = size / 2.2
    b = np.fft.irfft2(np.fft.rfft2(a) * np.exp(-2 * np.pi ** 2 * sig ** 2 * (ac ** 2 + (al * stretch) ** 2)), s=(ph, pw))[:h, :w]; return (b - b.mean()) / (b.std() + 1e-12)

def fbm(shape, size, seed, octaves=5, gain=.5, **k): return sum(noise(shape, max(size / 2 ** i, 1.), seed + i, **k) * gain ** i for i in range(octaves)) / sum(gain ** (2 * i) for i in range(octaves)) ** .5

def sample(a, y, x):
    h, w = a.shape[:2]; y = np.clip(y, 0, h - 1.001); x = np.clip(x, 0, w - 1.001); j, i = y.astype(int), x.astype(int); v, u = y - j, x - i
    if a.ndim == 3: u, v = u[..., None], v[..., None]
    return (a[j, i] * (1 - u) + a[j, i + 1] * u) * (1 - v) + (a[j + 1, i] * (1 - u) + a[j + 1, i + 1] * u) * v

def ridge(p, sharp=1.6): return 1 - np.abs(2 * (p - np.floor(p)) - 1) ** sharp   # round backs, narrow valleys

def folds(shape, size, seed, angle, wander=.8, sharp=1.5):
    """Folds that run along the angle, wander, join and die out. Between 0 and 1."""
    h, w = shape; y, x = np.mgrid[:h, :w].astype(float); c, s = np.cos(np.radians(angle)), np.sin(np.radians(angle))
    across = (-x * s + y * c) / size + wander * noise(shape, size * 3, seed, angle, 2.5) * .5 + .16 * noise(shape, size * 1.1, seed + 1, angle, 3)
    alive = smooth(-.9, .7, noise(shape, size * 2.2, seed + 2, angle, 2.6)); return ridge(across, sharp) * alive

def grain(shape, px, seed, size=.0016):
    """Leather skin: little cells with creases between them. px is the size of a pixel in metres."""
    h, w = shape; step = max(size / px, 2.2); gh, gw = int(h / step) + 3, int(w / step) + 3; r = rng(seed); jy, jx = r.random((gh, gw)), r.random((gh, gw)); y, x = np.mgrid[:h, :w] / step; j, i = y.astype(int), x.astype(int); a = np.full(shape, 9.); b = a.copy()
    for dj in (-1, 0, 1):
        for di in (-1, 0, 1):
            q, p = np.clip(j + dj, 0, gh - 1), np.clip(i + di, 0, gw - 1); d = (y - j - dj - jy[q, p]) ** 2 + (x - i - di - jx[q, p]) ** 2; b = np.where(d < a, a, np.minimum(b, d)); a = np.minimum(a, d)
    return np.clip((np.sqrt(b) - np.sqrt(a)) * 1.6, 0, 1)

def scratches(shape, px, seed, count, longest=.05, wide=.0006, angle=None):
    """Thin cuts. 1 in the middle of one."""
    h, w = shape; out = np.zeros(shape); r = rng(seed)
    for _ in range(count):
        n = int(r.uniform(.2, 1) * longest / px) + 4; a = r.uniform(0, np.pi) if angle is None else np.radians(angle + r.normal(0, 14)); bend = r.normal(0, .5) / n; t = np.arange(n); q = a + bend * t; y, x = r.uniform(0, h) + np.cumsum(np.sin(q)), r.uniform(0, w) + np.cumsum(np.cos(q)); k = np.sin(np.pi * (t + .5) / n) * r.uniform(.3, 1); ok = (y >= 0) & (y < h - 1) & (x >= 0) & (x < w - 1); np.maximum.at(out, (y[ok].astype(int), x[ok].astype(int)), k[ok])
    return np.clip(blur(out, max(wide / px, .6)) * 2.2 * max(wide / px, .6), 0, 1)

class Chart:
    """One flat piece of a garment: a height in metres, a colour, how rough it is and how much metal shows."""
    def __init__(s, high, wide, px, seed):
        s.px, s.seed = px, seed; s.shape = (max(int(round(high / px)), 8), max(int(round(wide / px)), 8)); h, w = s.shape; s.y, s.x = np.mgrid[:h, :w] * px; s.high, s.wide = h * px, w * px; s.height = np.zeros(s.shape); s.colour = np.zeros((h, w, 3)); s.rough = np.full(s.shape, .8); s.metal = np.zeros(s.shape); s.occ = np.ones(s.shape); s.shaped = np.zeros(s.shape)
    def hollow(s, size): d = blur(s.height, size / s.px) - s.height; return d / (np.abs(d).std() * 2.5 + 1e-9)    # above 0 in creases, below on backs
    def normal(s, strength=1.):
        gy, gx = np.gradient(s.height, s.px); n = np.dstack([-gx * strength, gy * strength, np.ones(s.shape)]); return n / np.linalg.norm(n, axis=2, keepdims=True)
    def shade(s):
        """How much of the sky a point sees, from its own hollows, near and wide."""
        out = np.ones(s.shape)
        for size, k in ((.0025, 60), (.008, 24), (.025, 9)): out *= 1 - np.clip((blur(s.height, size / s.px) - s.height) * k * 1.1, 0, .5)
        return out * s.occ

def hide(c, tone, dark, pale, seed, worn=1., dirt=None, age=1.):
    """Tanned hide: blotched colour, darker where it creases, paler where it rubs, soft nap, scars."""
    px = c.px; sh = c.shape; big = fbm(sh, .16 / px, seed, 4); mid = fbm(sh, .03 / px, seed + 10, 5); fine = noise(sh, .0022 / px, seed + 20); cells = grain(sh, px, seed + 30, .0021); cuts = scratches(sh, px, seed + 40, int(c.high * c.wide * 260 * age), .06, .0007)
    c.height += -.00016 * (1 - cells) + .00010 * fine + .00022 * mid * .5 - .00035 * cuts
    deep = np.clip(c.hollow(.012), -1.6, 1.6); near = np.clip(c.hollow(.003), -1.6, 1.6)
    col = np.broadcast_to(tone, (*sh, 3)).copy(); col = mix(col, np.broadcast_to(dark, col.shape), np.clip(.36 + .13 * big + .13 * mid, 0, .85)); col = mix(col, np.broadcast_to(pale, col.shape), np.clip(.08 - .06 * big + .14 * mid, 0, .5))
    col = mix(col, np.broadcast_to(dark * .45, col.shape), np.clip(deep, 0, 1) * .62); col = mix(col, np.broadcast_to(pale, col.shape), np.clip(-deep - .25, 0, 1) * .42 * worn); col *= (1 + .07 * fine - .10 * np.clip(near, 0, 1) - .06 * (1 - cells))[..., None]
    col = mix(col, np.broadcast_to(pale * 1.05, col.shape), cuts * .5)
    if dirt is not None: col = mix(col, np.broadcast_to(srgb('4a3a28') * (.8 + .2 * 1), col.shape) * (1 + .25 * mid[..., None] * .5), np.clip(dirt * (.75 + .35 * mid + .2 * big), 0, .85))
    c.colour[:] = np.clip(col, .004, .9); c.rough[:] = np.clip(.86 + .05 * fine * .4 - .10 * np.clip(-deep, 0, 1) * worn + .04 * np.clip(deep, 0, 1), .5, 1)

def leather(c, tone, dark, pale, seed, shine=.35, crack=1.):
    """Thick dressed leather: grain, cracks across the bend, polish on the backs, pale broken edges."""
    px = c.px; sh = c.shape; big = fbm(sh, .07 / px, seed, 4); mid = fbm(sh, .012 / px, seed + 10, 4); cells = grain(sh, px, seed + 30, .0015); cuts = scratches(sh, px, seed + 40, int(c.high * c.wide * 700), .035, .0005); crease = np.clip(1 - np.abs(noise(sh, .010 / px, seed + 50, 80, 2.2)) * 7, 0, 1) * smooth(-.2, 1.2, noise(sh, .05 / px, seed + 60)) * crack
    c.height += -.00013 * (1 - cells) + .00018 * mid - .0004 * crease - .0003 * cuts; deep = np.clip(c.hollow(.006), -1.6, 1.6)
    col = np.broadcast_to(tone, (*sh, 3)).copy(); col = mix(col, np.broadcast_to(dark, col.shape), np.clip(.34 + .22 * big + .14 * mid, 0, .9)); col = mix(col, np.broadcast_to(dark * .4, col.shape), np.clip(np.clip(deep, 0, 1) * .6 + crease * .5, 0, .9)); col = mix(col, np.broadcast_to(pale, col.shape), np.clip(np.clip(-deep - .2, 0, 1) * .45 + cuts * .55, 0, .8))
    c.colour[:] = np.clip(col, .004, .9); c.rough[:] = np.clip(.72 - shine * .4 * np.clip(.5 + .5 * -deep, 0, 1) + .08 * mid * .4 + .15 * crease, .3, 1)

class Atlas:
    """Lays charts side by side on one square picture."""
    def __init__(s, size): s.size = size; s.places = []; s.shelf = [0, 0, 0]; s.colour = np.zeros((size, size, 3)); s.normal = np.dstack([np.zeros((size, size)), np.zeros((size, size)), np.ones((size, size))]); s.orm = np.dstack([np.ones((size, size)), np.full((size, size), .9), np.zeros((size, size))]); s.used = np.zeros((size, size), bool)
    def put(s, c, gap=5, strength=1.):
        h, w = c.shape; x, y, tall = s.shelf
        if x + w + 2 * gap > s.size: x, y, tall = 0, y + tall, 0
        if y + h + 2 * gap > s.size: raise ValueError(f'the picture is full: {c.shape} at {x},{y}')
        s.shelf = [x + w + 2 * gap, y, max(tall, h + 2 * gap)]; x += gap; y += gap
        def edge(a): return np.pad(a, ((gap, gap), (gap, gap)) + ((0, 0),) * (a.ndim - 2), mode='edge')
        at = np.s_[y - gap:y + h + gap, x - gap:x + w + gap]; s.colour[at] = edge(c.colour); s.normal[at] = edge(c.normal(strength)); s.orm[at] = edge(np.dstack([c.shade(), c.rough, c.metal])); s.used[at] = True
        c.place = (x, y); return c
    def uv(s, c, u, v):
        if hasattr(c, "c"): c, u, v = c.c, v, u
        """u across and v down the chart, 0 to 1, in the picture's own terms (0 at the bottom, as Blender has it)."""
        h, w = c.shape; x, y = c.place; return (x + .5 + u * (w - 1)) / s.size, 1 - (y + .5 + v * (h - 1)) / s.size

def kept(name, build, *sources):
    """Pictures take minutes to draw: keep them until the code that draws them changes."""
    import pickle, hashlib, inspect, os
    here = os.path.dirname(os.path.abspath(__file__)); key = hashlib.sha1((open(os.path.join(here, 'cloth.py')).read() + ''.join(s if isinstance(s, str) else inspect.getsource(s) for s in sources)).encode()).hexdigest()[:12]; folder = os.path.join(here, 'kept'); path = os.path.join(folder, name + '.pkl'); os.makedirs(folder, exist_ok=True)
    if os.path.exists(path):
        with open(path, 'rb') as f: old, value = pickle.load(f)
        if old == key: return value
    value = build(); atlas, charts = value
    for c in {id(c): c for c in charts.values() if c is not None}.values():
        for part in ('x', 'y', 'height', 'colour', 'rough', 'metal', 'occ', 'shaped'):
            if hasattr(c, part): delattr(c, part)
    for part in ('colour', 'normal', 'orm'): setattr(atlas, part, getattr(atlas, part).astype(np.float16))
    with open(path, 'wb') as f: pickle.dump((key, value), f)
    return value
