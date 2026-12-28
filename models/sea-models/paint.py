"""Paints old steel by numbers: how plates bulge between their frames, where paint has gone, how rust runs down from what
leaks, and what the sea leaves behind. Row 0 of a canvas is its top. Colours are as seen on a screen, 0 to 1.
"""
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, 'work')
rgb = lambda text: np.array([int(text[i:i + 2], 16) / 255 for i in (0, 2, 4)], np.float32)


def ramp(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def cloud(shape, size, seed, rough=1., stretch=(1., 1.)):
    """Clouds that repeat at the edges, evenly spread from 0 to 1. Size is that of the largest lumps in pixels; stretch makes them
    longer down or across; rough 1 is billowy, 0 is grit."""
    h, w = shape
    fy = np.fft.fftfreq(h)[:, None].astype(np.float32) * stretch[0]
    fx = np.fft.rfftfreq(w)[None].astype(np.float32) * stretch[1]
    k = (fy * fy + fx * fx) * (size * size)
    amp = (1 + k) ** (-(rough + 1) / 2)
    amp[0, 0] = 0
    grain = np.random.default_rng(seed).standard_normal((h, w), np.float32)
    f = np.fft.irfft2(np.fft.rfft2(grain) * amp, s=(h, w)).astype(np.float32)
    f /= f.std()
    return 1 / (1 + np.exp(-1.7 * f))


def soften(a, r):
    """Blurs over about r pixels."""
    h, w = a.shape
    fy, fx = np.fft.fftfreq(h)[:, None], np.fft.rfftfreq(w)[None]
    return np.fft.irfft2(np.fft.rfft2(a) * np.exp(-2 * (np.pi * r) ** 2 * (fy * fy + fx * fx)), s=(h, w)).astype(np.float32)


def run(source, long, seed, spread=.02, wander=None):
    """Lets what stands in the source run down, fading over about long pixels; every column has its own reach."""
    h, w = source.shape
    pick = np.random.default_rng(seed)
    fine = cloud((8, w), 5, seed + 1, .6)[0] * .7 + cloud((8, w), 40, seed + 2, .8)[0] * .3
    keep = np.exp(-1 / (long * (.15 + 1.9 * fine ** 2)))
    out, carry = np.empty_like(source), np.zeros(w, np.float32)
    for r in range(h):
        carry = np.maximum(carry * keep, source[r])
        if r % 6 == 0:
            carry = carry * (1 - 2 * spread) + spread * (np.roll(carry, 1) + np.roll(carry, -1))
        out[r] = carry
    return out


class Canvas:
    """A piece of steel so many metres wide and high. What is asked in metres counts from the left and from the top."""

    def __init__(self, wide, high, dots, seed=1):
        self.wide, self.high, self.dots, self.seed = wide, high, dots, seed
        self.shape = (int(round(high * dots)), int(round(wide * dots)))
        h, w = self.shape
        self.x = ((np.arange(w, dtype=np.float32) + .5) / dots)[None]
        self.y = ((np.arange(h, dtype=np.float32) + .5) / dots)[:, None]
        self.colour = np.zeros((h, w, 3), np.float32)
        self.height = np.zeros((h, w), np.float32)                            # metres
        self.rough = np.full((h, w), .6, np.float32)
        self.metal = np.zeros((h, w), np.float32)

    def cloud(self, metres, rough=1., stretch=(1., 1.)):
        self.seed += 1
        return cloud(self.shape, metres * self.dots, self.seed, rough, stretch)

    def lay(self, colour, share, rough=None, metal=None):
        share = np.broadcast_to(np.asarray(share, np.float32), self.shape)[..., None]
        self.colour += (np.asarray(colour, np.float32) - self.colour) * share
        if rough is not None:
            self.rough += (rough - self.rough) * share[..., 0]
        if metal is not None:
            self.metal += (metal - self.metal) * share[..., 0]

    def plates(self, high, long, offset=(0, 0), seam=.028, proud=.004, tones=.12, rows=None):
        """Courses of plates with staggered butts, welded. Gives how near each dot is to a seam in metres, and a number for its plate."""
        rows = np.asarray(rows if rows is not None else np.arange(offset[1] - high, self.high + 2 * high, high))
        y, x = self.y[:, 0], self.x[0]
        course = np.searchsorted(rows, y) - 1
        dy = np.minimum(np.abs(y - rows[np.clip(course, 0, len(rows) - 1)]), np.abs(rows[np.clip(course + 1, 0, len(rows) - 1)] - y))
        near, tone = np.empty(self.shape, np.float32), np.empty(self.shape, np.float32)
        pick = np.random.default_rng(self.seed + 77)
        for c in np.unique(course):
            shift = offset[0] + long * ((c % 2) * .5 + .08 * pick.uniform(-1, 1))
            q = (x - shift) / long
            i = np.floor(q)
            dx = np.minimum(q - i, 1 - q + i) * long
            tones_ = pick.random(400)[(i.astype(int) + 50) % 400]
            s = course == c
            near[s] = np.minimum(dx[None], dy[s][:, None])
            tone[s] = tones_[None]
        bead = np.clip(1 - (near / seam) ** 2, 0, 1) * (.75 + .5 * self.cloud(.05, .3))
        self.height += bead * proud
        return near, tone

    def bulge(self, each, high, deep, lower=0.):
        """Plates hang between their frames like the skin of a starved horse."""
        a = np.abs(np.sin(np.pi * self.x / each)) ** .8
        b = np.abs(np.sin(np.pi * (self.y - lower) / high)) ** .6
        much = .25 + 1.5 * self.cloud(7., 1.2)
        self.height -= a * b * much * deep

    def dents(self, count, size, deep):
        pick = np.random.default_rng(self.seed + 5)
        for _ in range(count):
            cx, cy = pick.uniform(0, self.wide), pick.uniform(0, self.high)
            rx, ry = size * pick.uniform(.5, 1.6), size * pick.uniform(.3, 1.)
            x0, x1 = np.searchsorted(self.x[0], (cx - 3 * rx, cx + 3 * rx))
            y0, y1 = np.searchsorted(self.y[:, 0], (cy - 3 * ry, cy + 3 * ry))
            d = ((self.x[:, x0:x1] - cx) / rx) ** 2 + ((self.y[y0:y1] - cy) / ry) ** 2
            self.height[y0:y1, x0:x1] -= deep * pick.uniform(.4, 1) * np.exp(-d)

    def spots(self, places, size, strength=1.):
        """A mask with a soft spot at each place."""
        out = np.zeros(self.shape, np.float32)
        size = np.broadcast_to(np.asarray(size, float), (len(places), 2)) if np.ndim(size) else np.full((len(places), 2), size)
        for (cx, cy), (rx, ry) in zip(places, size):
            x0, x1 = np.searchsorted(self.x[0], (cx - 2 * rx, cx + 2 * rx))
            y0, y1 = np.searchsorted(self.y[:, 0], (cy - 2 * ry, cy + 2 * ry))
            if x1 > x0 and y1 > y0:
                d = np.sqrt(((self.x[:, x0:x1] - cx) / rx) ** 2 + ((self.y[y0:y1] - cy) / ry) ** 2)
                out[y0:y1, x0:x1] = np.maximum(out[y0:y1, x0:x1], strength * ramp(d, 1.6, .7))
        return out

    def rust(self, share, thick=.0016, pale=rgb('8f5e42'), mid=rgb('5f3d2d'), dark=rgb('33241e')):
        """Rust where the share says so: scaly, orange where it is young at the rim, dark where it is old."""
        fine, grit, big = self.cloud(.10, .75), self.cloud(.02, .4), self.cloud(1.6, 1.)
        share = np.clip(share, 0, 1)
        tone = np.clip(.55 * fine + .45 * big, 0, 1)[..., None]
        c = np.where(tone < .5, dark + (mid - dark) * tone * 2, mid + (pale - mid) * (tone * 2 - 1))
        c = c * (.78 + .44 * grit[..., None])
        young = (ramp(share, .02, .35) * ramp(share, .95, .5))[..., None]
        c = c + (pale * 1.02 - c) * young * .55
        solid = ramp(share, .12, .45)
        self.colour += (c - self.colour) * solid[..., None]
        self.rough += (.90 - self.rough) * solid
        self.metal *= 1 - solid
        self.height += solid * thick * (fine * 1.6 + grit * .5 - .55)
        return solid

    def stain(self, share, colour=rgb('6b4430'), much=.8):
        """Thin rust water over whatever is there."""
        s = np.clip(share * much, 0, 1)[..., None]
        self.colour = self.colour * (1 - s) + self.colour * (1.25 * colour + .12) * s * .55 + colour * s * .45
        self.rough += (.82 - self.rough) * s[..., 0] * .6

    def write(self, stem, strength=1., half=True, quality=(74, 70, 68), flips=False):
        """Colour, normal and occlusion-roughness-metal as files."""
        dx = (np.roll(self.height, -1, 1) - np.roll(self.height, 1, 1)) * self.dots / 2 * strength
        dy = (np.roll(self.height, -1, 0) - np.roll(self.height, 1, 0)) * self.dots / 2 * strength
        n = np.stack([-dx, dy, np.ones_like(dx)], -1)
        n /= np.linalg.norm(n, axis=2, keepdims=True)
        low = np.clip(1 - np.clip(soften(self.height, 6) - self.height, 0, 1) * 90 * strength, .35, 1)
        orm = np.stack([low, np.clip(self.rough, .05, 1), np.clip(self.metal, 0, 1)], -1)
        save(stem + '_colour', np.clip(self.colour, 0, 1), quality[0])
        save(stem + '_normal', n * .5 + .5, quality[1])
        save(stem + '_orm', orm[::2, ::2] if half else orm, quality[2])


def save(name, a, quality):
    import bpy
    h, w = a.shape[:2]
    q = np.ones((h, w, 4), np.float32)
    q[..., :3] = a[::-1]
    i = bpy.data.images.new(name, w, h)
    i.pixels.foreach_set(q.ravel())
    i.file_format = 'JPEG'
    os.makedirs(WORK, exist_ok=True)
    path = os.path.join(WORK, name + '.jpg')
    i.save(filepath=path, quality=quality)
    bpy.data.images.remove(i)
    print('PAINTED', name, (w, h), round(os.path.getsize(path) / 1e6, 2), 'MB', flush=True)
