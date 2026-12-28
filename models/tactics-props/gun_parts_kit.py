"""What the guns share: muzzle toward +x, the hand round the origin, up is +z."""
from prop_kit import *
AHEAD = (1, 0, 0)


def along(x, z, profile, material, sides=20, y=0, start=False, end=False, crease=35):
    """Turned about a line that runs forward: pairs of radius and distance ahead of x."""
    with At((x, y, z), upon(AHEAD)):
        lathe(profile, material, sides, crease, start, end)


def cut(outline, half, material, chamfer=.12, holes=(), crease=35, y=0):
    """A plate cut to a side view (x ahead, z up)."""
    with At((0, y, 0), FRONT):
        slab([np.asarray(outline, float)] + [np.asarray(h, float) for h in holes], -half, half, material, chamfer, crease)


def body(stations, material, start=True, end=True, crease=50, steps=4):
    """A shaped piece through cross-sections: (x, z, half width, half height, corner)."""
    loft([np.c_[np.full(4 * (steps + 1), x), rounded(2 * w, 2 * h, min(c, w * .98, h * .98), steps, (0, z))] for x, z, w, h, c in stations], material, start, end, crease)


def guard(x0, x1, z0, z1, material='steel', r=.22):
    """A trigger guard: a bent strip."""
    q = bent([(x0, 0, z0), (x0 + .1, 0, z1), (x1 - .3, 0, z1), (x1, 0, z0)], (x1 - x0) * .32, 5)
    d = np.gradient(np.asarray(q), axis=0)
    strap(q, .95, r, material, np.c_[d[:, 2], 0 * d[:, 0], -d[:, 0]])


def trigger(x, z, long=2.1):
    with Node('trigger', (x, 0, z)):
        q = curve([(x, 0, z + .3), (x + .28, 0, z - long * .45), (x + .1, 0, z - long * .8), (x + .5, 0, z - long)], .3)
        d = np.gradient(q, axis=0)
        strap(q, .6, .34, 'steel', np.c_[d[:, 2], 0 * d[:, 0], -d[:, 0]])


def screws(points, y, r=.3, material='steel'):
    for x, z in points:
        for s in (-1, 1):
            screw((x, s * y, z), (0, s, 0), r=r, high=.14, material=material)
