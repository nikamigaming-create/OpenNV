"""Chains that lie on the ground along a line."""
from prop_kit import *


def link(c, along_, up, long, wide, r, material, sides=6, around=12):
    a = np.linspace(0, 2 * np.pi, around + 1)[:-1]
    t = np.asarray(along_, float) / np.linalg.norm(along_)
    s = np.cross(up, t)
    s /= np.linalg.norm(s)
    e = (long - wide) / 2
    q = np.asarray(c) + np.outer(np.cos(a) * wide / 2 + np.sign(np.cos(a)) * e, t) + np.outer(np.sin(a) * wide / 2, s)
    tube(q, r, material, sides, closed=True)


def chain(line, long, wide, r, material, seed=1, **k):
    """Every second link stands on edge, a little fallen over."""
    pick = np.random.default_rng(seed)
    q = curve(line, long * .15)
    run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
    pitch = long - 2.6 * r
    n = int(run[-1] / pitch)
    at = np.array([[np.interp(i * pitch + .5 * pitch, run, q[:, j]) for j in range(3)] for i in range(n)])
    for i, p in enumerate(at):
        d = at[min(i + 1, n - 1)] - at[max(i - 1, 0)]
        side = np.cross((0, 0, 1.), d)
        side /= np.linalg.norm(side)
        tilt = math.radians((62 if i % 2 else 8) + pick.uniform(-10, 10))
        up = np.array([0, 0, 1.]) * math.cos(tilt) + side * math.sin(tilt)
        lift = r + wide / 2 * abs(math.sin(tilt)) * .9
        link(p + (0, 0, lift), d, up, long, wide, r, material, **k)
