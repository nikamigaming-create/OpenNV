"""How things go from one moment to the next in a scene."""
import numpy as np
from rig import about, matrix, quaternion, unit

def soft(t, begins, ends):
    share = float(np.clip((t - begins) / (ends - begins), 0, 1))
    return share * share * (3 - 2 * share)

def along(t, keys):
    """The value of a smooth line through (moment, value); it rests at both ends."""
    times, values = [k[0] for k in keys], [np.asarray(k[1], float) for k in keys]
    if t <= times[0]: return values[0]
    if t >= times[-1]: return values[-1]
    k = int(np.searchsorted(times, t, 'right')) - 1
    long = times[k + 1] - times[k]
    slope = lambda i: (values[i + 1] - values[i - 1]) / (times[i + 1] - times[i - 1]) if 0 < i < len(times) - 1 else 0 * values[0]
    s = (t - times[k]) / long
    return ((2 * s ** 3 - 3 * s * s + 1) * values[k] + (s ** 3 - 2 * s * s + s) * long * slope(k)
            + (3 * s * s - 2 * s ** 3) * values[k + 1] + (s ** 3 - s * s) * long * slope(k + 1))

def straight(t, keys):
    """The same without any softness, as a ball rolls from cushion to cushion."""
    return np.array([np.interp(t, [k[0] for k in keys], [k[1][n] for k in keys]) for n in range(len(keys[0][1]))])

def between(one, other, share):
    """A turn between two turns."""
    other = other if one @ other >= 0 else -other
    return unit(one * (1 - share) + other * share)

def product(a, b):
    """First b, then a."""
    w, x, y, z = a
    return np.array([w * b[0] - x * b[1] - y * b[2] - z * b[3], w * b[1] + x * b[0] + y * b[3] - z * b[2],
                     w * b[2] - x * b[3] + y * b[0] + z * b[1], w * b[3] + x * b[2] - y * b[1] + z * b[0]])

def facing(degrees):
    """How somebody is turned who looks that way: 0 is +y, 90 is +x, as the game counts."""
    return matrix(about((0, 0, 1), -degrees))

def pointing(way, up=(0, 0, 1)):
    """The turn that brings a thing's own y along ``way``."""
    y = unit(np.asarray(way, float))
    x = unit(np.cross(y, up))
    return quaternion(np.stack([x, y, np.cross(x, y)], axis=1))
