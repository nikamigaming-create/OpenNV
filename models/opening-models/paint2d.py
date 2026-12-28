"""Pictures painted by numbers: rows from the top, colours as they are seen (0 to 1)."""
from setkit import *


def rgb(h):
    return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])


def field(wide, high, per_metre):
    """Places in metres for every dot: x to the right, y up."""
    x, y = np.meshgrid((np.arange(int(wide * per_metre)) + .5) / per_metre, high - (np.arange(int(high * per_metre)) + .5) / per_metre)
    return x, y


_GRID = dice(77).random((512, 512)).astype(np.float32)


def cloud(x, y, size, octaves=4, seed=0, gain=.55):
    """Smooth unevenness from 0 to 1."""
    out, total, weight = 0., 0., 1.
    for k in range(octaves):
        u, v = x / size * 2 ** k + seed * 17.13 + k * 31.7, y / size * 2 ** k + seed * 9.71 + k * 11.3
        i, j = np.floor(u).astype(np.int32), np.floor(v).astype(np.int32)
        f, g = (u - i).astype(np.float32), (v - j).astype(np.float32)
        f, g = f * f * (3 - 2 * f), g * g * (3 - 2 * g)
        a = _GRID[i & 511, j & 511] * (1 - f) + _GRID[(i + 1) & 511, j & 511] * f
        b = _GRID[i & 511, (j + 1) & 511] * (1 - f) + _GRID[(i + 1) & 511, (j + 1) & 511] * f
        out = out + (a * (1 - g) + b * g) * weight
        total += weight
        weight *= gain
    return out / total


def over(base, colour, cover):
    """Lays a colour on where it covers."""
    c = np.clip(cover, 0, 1)[..., None]
    return base * (1 - c) + np.asarray(colour) * c


def fill(d, dot):
    """How far a shape covers a dot, from its distance to the shape's edge (negative inside)."""
    return np.clip(.5 - d / dot, 0, 1)


def stroke(x, y, a, b, r0, r1=None):
    """Distance to a stroke between two points that may taper."""
    r1 = r0 if r1 is None else r1
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = np.clip(((x - a[0]) * dx + (y - a[1]) * dy) / (dx * dx + dy * dy + 1e-12), 0, 1)
    return np.hypot(x - a[0] - dx * t, y - a[1] - dy * t) - (r0 + (r1 - r0) * t)


def oval(x, y, c, r, turn=0.):
    u, v = x - c[0], y - c[1]
    if turn:
        k, s = math.cos(turn), math.sin(turn)
        u, v = u * k + v * s, v * k - u * s
    k0 = np.hypot(u / r[0], v / r[1])
    k1 = np.hypot(u / r[0] ** 2, v / r[1] ** 2)
    return k0 * (k0 - 1) / np.maximum(k1, 1e-6)
